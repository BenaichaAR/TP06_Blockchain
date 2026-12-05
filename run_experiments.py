"""Run every TP6 experiment and write the plots and tables to results/.

    python run_experiments.py              # 200 Monte Carlo runs per point (~1 min)
    python run_experiments.py --runs 30    # quick check
"""
import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

from tp6.attacks import catch_up, double_spend_exact, success_rate
from tp6.network import baseline
from tp6.selfish import profit_threshold, selfish_mining, selfish_theory
from tp6.sybil import build_registry, influence

OUT = Path(__file__).parent / "results"
Q = [round(0.10 + 0.05 * i, 2) for i in range(11)]   # 10% ... 60%
COLORS = ["tab:blue", "tab:orange", "tab:green", "tab:red"]


def run_baseline():
    rows = []
    for interval in (10.0, 2.0):
        runs = [baseline(n_blocks=200, block_interval=interval, seed=s) for s in range(20)]
        row = {k: sum(r[k] for r in runs) / len(runs) for k in runs[0]}
        rows.append({"block_interval": interval, **row})
    return rows


def majority_exact(q, z):
    return catch_up(q, z + 1)   # honest nodes only switch to a strictly longer chain


EXACT = {"majority": majority_exact, "double_spend": double_spend_exact}


def run_race(mode, zs, runs):
    """Monte Carlo success rate for every (q, z), next to the theory."""
    return {z: [{"q": q, "sim": success_rate(q, z, mode, runs), "exact": EXACT[mode](q, z),
                 "statement": catch_up(q, z)} for q in Q] for z in zs}


def plot_race(data, mode, title, exact_label, path):
    fig, ax = plt.subplots(figsize=(7, 4.5))
    fine = [0.10 + 0.005 * i for i in range(101)]
    for color, (z, rows) in zip(COLORS, data.items()):
        ax.plot([r["q"] for r in rows], [r["sim"] for r in rows], "o", color=color)
        ax.plot(fine, [EXACT[mode](q, z) for q in fine], "-", color=color)
        ax.plot(fine, [catch_up(q, z) for q in fine], ":", color=color)
    handles = [Line2D([], [], color=c, lw=6, label=f"z = {z}") for c, z in zip(COLORS, data)]
    handles += [Line2D([], [], marker="o", ls="", color="gray", label="simulation"),
                Line2D([], [], ls="-", color="gray", label=exact_label),
                Line2D([], [], ls=":", color="gray", label="statement: (q/p)^z")]
    ax.axvline(0.5, color="black", lw=0.8)
    ax.set(xlabel="attacker hash power share q", ylabel="success probability", title=title)
    ax.legend(handles=handles, fontsize=8)
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


def run_sybil():
    ks = [0, 1, 2, 5, 10, 15, 20, 30, 50]
    by_k = {d: [dict(zip(("k", "votes", "proposer"), (k, *influence(build_registry(k, d)))))
                for k in ks] for d in ("none", "certificates")}
    costs = [1, 2, 5, 10, 20, 50, 100]
    by_cost = [dict(zip(("cost", "votes", "proposer"),
                        (c, *influence(build_registry(1000, "cost", cost=c, budget=100)))))
               for c in costs]
    return {"by_k": by_k, "by_cost": by_cost, "budget": 100, "n_honest": 10}


def plot_sybil(data, path):
    fig, (a, b) = plt.subplots(1, 2, figsize=(10, 4))
    for (d, rows), color in zip(data["by_k"].items(), COLORS):
        k = [r["k"] for r in rows]
        a.plot(k, [r["votes"] for r in rows], "-", color=color, label=f"{d}: vote share")
        a.plot(k, [r["proposer"] for r in rows], "o", color=color, label=f"{d}: blocks proposed")
    a.set(xlabel="fake identities k", ylabel="attacker influence", title="Sybil: influence vs k")
    rows = data["by_cost"]
    c = [r["cost"] for r in rows]
    b.plot(c, [r["votes"] for r in rows], "-", color=COLORS[2], label="vote share")
    b.plot(c, [r["proposer"] for r in rows], "o", color=COLORS[2], label="blocks proposed")
    b.set(xscale="log", xlabel=f"cost per identity (attacker budget = {data['budget']})",
          title="Defense: stake / work per identity")
    for ax in (a, b):
        ax.axhline(0.5, color="black", lw=0.8, ls="--")
        ax.axhline(1 / 3, color="gray", lw=0.8, ls=":")
        ax.set_ylim(0, 1)
        ax.grid(alpha=0.3)
        ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


def run_selfish(runs):
    alphas = [round(0.05 * i, 2) for i in range(1, 10)]   # 5% ... 45%
    return {g: [{"alpha": a, "theory": selfish_theory(a, g),
                 "sim": sum(selfish_mining(a, g, 2000, seed=f"{a}-{g}-{i}") for i in range(runs)) / runs}
                for a in alphas] for g in (0.0, 0.5, 1.0)}


def plot_selfish(data, path):
    fig, ax = plt.subplots(figsize=(7, 4.5))
    for color, (g, rows) in zip(COLORS, data.items()):
        a = [r["alpha"] for r in rows]
        ax.plot(a, [r["sim"] for r in rows], "o", color=color)
        ax.plot(a, [r["theory"] for r in rows], "-", color=color,
                label=f"gamma = {g} (profitable above {profit_threshold(g):.0%})")
    ax.plot([0, 0.5], [0, 0.5], "k--", label="honest mining (share = alpha)")
    ax.set(xlabel="attacker hash power share alpha", ylabel="attacker share of main-chain blocks",
           title="Selfish mining: dots = simulation, lines = Eyal-Sirer formula")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


def write_summary(res, path):
    pct = lambda x: f"{100 * x:.1f}%"
    lines = ["# TP6 results\n", f"Monte Carlo runs per point: {res['runs']}\n",
             "## Baseline (honest network, 10 nodes, latency 50-300 ms, 200 blocks, 20 runs)\n",
             "| target interval | block time | fork rate | 6-conf latency |", "|---|---|---|---|"]
    for r in res["baseline"]:
        lines.append(f"| {r['block_interval']:.0f} s | {r['block_time']:.2f} s | "
                     f"{pct(r['fork_rate'])} | {r['confirm_latency']:.1f} s |")
    for name, key, exact in (("51% attack (rewrite the last z blocks)", "majority", "(q/p)^(z+1)"),
                             ("Double spend (merchant waits z confirmations)", "double_spend",
                              "exact model")):
        data = res[key]
        lines += [f"\n## {name}: simulation / {exact} / statement (q/p)^z\n",
                  "| q | " + " | ".join(f"z = {z}" for z in data) + " |",
                  "|---" * (len(data) + 1) + "|"]
        for i, q in enumerate(Q):
            cells = [f"{data[z][i]['sim']:.2f} / {data[z][i]['exact']:.2f} / "
                     f"{data[z][i]['statement']:.2f}" for z in data]
            lines.append(f"| {q:.2f} | " + " | ".join(cells) + " |")
    s = res["sybil"]
    lines += ["\n## Sybil (10 honest validators, attacker registers 1 + k identities)\n",
              "| k | no defense: votes | no defense: blocks | certificates: votes | certificates: blocks |",
              "|---|---|---|---|---|"]
    for n, c in zip(s["by_k"]["none"], s["by_k"]["certificates"]):
        lines.append(f"| {n['k']} | {pct(n['votes'])} | {pct(n['proposer'])} | "
                     f"{pct(c['votes'])} | {pct(c['proposer'])} |")
    lines += [f"\nCost per identity, attacker budget = {s['budget']}:\n",
              "| cost | identities | votes | blocks |", "|---|---|---|---|"]
    for r in s["by_cost"]:
        lines.append(f"| {r['cost']} | {int(s['budget'] // r['cost'])} | "
                     f"{pct(r['votes'])} | {pct(r['proposer'])} |")
    lines += ["\n## Selfish mining: attacker revenue share, simulation / theory\n",
              "| alpha | " + " | ".join(f"gamma = {g}" for g in res["selfish"]) + " |",
              "|---" * (len(res["selfish"]) + 1) + "|"]
    for i, r in enumerate(next(iter(res["selfish"].values()))):
        cells = [f"{rows[i]['sim']:.3f} / {rows[i]['theory']:.3f}" for rows in res["selfish"].values()]
        lines.append(f"| {r['alpha']:.2f} | " + " | ".join(cells) + " |")
    path.write_text("\n".join(lines) + "\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", type=int, default=200, help="Monte Carlo runs per point")
    runs = parser.parse_args().runs
    OUT.mkdir(exist_ok=True)

    print("baseline ...")
    res = {"runs": runs, "baseline": run_baseline()}
    print("51% attack ...")
    res["majority"] = run_race("majority", (1, 3, 6), runs)
    plot_race(res["majority"], "majority", "51% attack: rewrite the last z blocks",
              "theory: (q/p)^(z+1)", OUT / "majority.png")
    print("double spend ...")
    res["double_spend"] = run_race("double_spend", (1, 2, 4, 6), runs)
    plot_race(res["double_spend"], "double_spend", "Double spend: merchant waits z confirmations",
              "theory: exact model (pre-mining)", OUT / "double_spend.png")
    print("sybil ...")
    res["sybil"] = run_sybil()
    plot_sybil(res["sybil"], OUT / "sybil.png")
    print("selfish mining ...")
    res["selfish"] = run_selfish(runs)
    plot_selfish(res["selfish"], OUT / "selfish.png")

    (OUT / "results.json").write_text(json.dumps(res, indent=1))
    write_summary(res, OUT / "summary.md")
    print(f"done: see {OUT}/summary.md and the PNG plots")


if __name__ == "__main__":
    main()
