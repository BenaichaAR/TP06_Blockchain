# TP6 — Simulating common blockchain attacks

A small Proof-of-Work network simulated with SimPy (the TP3 base), plus an attacker node.
We measure how often each attack succeeds, compare with theory, and test defenses.
All attacks run only inside the simulation.

| Attack | Status | Key result |
|---|---|---|
| 51% (majority) | done | success ≈ (q/p)^(z+1) below 50%, ≈ 1 above |
| Double spending | done | q = 30%: 30% success with 1 confirmation, 9% with 6 |
| Sybil + 2 defenses | done | 10 fake identities take the majority; certificates keep the attacker at 9% |
| Selfish mining (chosen instead of DDoS) | done | profitable above 33% (γ = 0), 25% (γ = 0.5), any size (γ = 1) |

## Project layout

```
tp6/network.py        PoW network: blocks, honest nodes, latency, longest chain, baseline metrics
tp6/attacks.py        attacker node: 51% attack and double spend + theory formulas
tp6/sybil.py          PoA validator set, fake identities, CA admission and cost per identity
tp6/selfish.py        selfish mining state machine + Eyal-Sirer formula
run_experiments.py    runs everything (200 Monte Carlo runs per point), writes results/
tests/test_tp6.py     15 tests
results/              plots (*.png), tables (summary.md), raw numbers (results.json), test output
docs/report.md        the report (design, experiments, threat model) — also docs/report.pdf
docs/tp6-guide.html   study guide (Arabic) with interactive race, Sybil and selfish-mining calculators
```

## Requirements

- Python 3.11+

## How to run

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m pytest              # 15 tests, about 1 s
.venv/bin/python run_experiments.py     # all experiments, about 25 s
```

`run_experiments.py --runs 30` gives a quicker, noisier run. Every run is seeded, so results are reproducible.

## Main parameters

| Parameter | Value |
|---|---|
| Honest nodes | 10 (equal hash power) + 1 attacker with share q |
| Block interval | 10 s on average (exponential) |
| Link latency | 50–300 ms, fixed per link |
| Attacker share q | 10% to 60% in steps of 5% |
| Monte Carlo | 200 runs per (q, z) point |
| Attacker gives up | when 25 blocks behind |
