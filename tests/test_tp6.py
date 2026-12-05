import pytest

from tp6.attacks import catch_up, double_spend_exact, run_attack, success_rate
from tp6.network import Network, baseline
from tp6.selfish import profit_threshold, selfish_mining, selfish_theory
from tp6.sybil import CertificateAuthority, Registry, build_registry, influence, new_identity


# ---------------------------------------------------------------- honest network

def test_baseline_matches_target_interval():
    r = baseline(n_blocks=200, block_interval=10.0, seed=1)
    assert 8 < r["block_time"] < 12
    assert r["fork_rate"] < 0.1
    assert 40 < r["confirm_latency"] < 80   # about 6 blocks of 10 s


def test_honest_nodes_agree_on_the_chain():
    net = Network(n_honest=10, seed=2)
    net.run_until(lambda: net.honest[0].tip.height >= 100)
    net.env.run(until=net.env.now + 1)       # let the last blocks arrive
    tips = {node.tip for node in net.honest}
    common = net.main_chain(net.honest[0])[:95]
    for node in net.honest:
        assert net.main_chain(node)[:95] == common
    assert len(tips) <= 2                    # at most a fresh fork at the very top


def test_blocks_are_linked_by_hash():
    net = Network(seed=3)
    net.run_until(lambda: net.honest[0].tip.height >= 5)
    chain = net.main_chain()
    assert all(len(b.hash) == 64 for b in chain)
    assert len({b.hash for b in chain}) == len(chain)


# ---------------------------------------------------------------- 51% and double spend

def test_majority_attacker_always_wins():
    assert success_rate(0.6, 3, "majority", runs=30) == 1.0
    assert success_rate(0.6, 3, "double_spend", runs=30) == 1.0


def test_weak_attacker_fails_against_six_confirmations():
    assert success_rate(0.1, 6, "double_spend", runs=50) == 0.0


def test_success_falls_when_merchant_waits_longer():
    assert success_rate(0.35, 1, "double_spend", runs=200) > success_rate(0.35, 6, "double_spend", runs=200)


def test_single_run_is_reproducible():
    assert run_attack(0.4, 2, "double_spend", seed="x") == run_attack(0.4, 2, "double_spend", seed="x")


def test_catch_up_formula():
    assert catch_up(0.25, 2) == pytest.approx((0.25 / 0.75) ** 2)
    assert catch_up(0.5, 10) == 1.0
    assert catch_up(0.3, 0) == 1.0


def test_double_spend_exact_formula():
    # z = 1: the attacker mines k blocks before the first honest block (chance p * q^k),
    # then needs 2 - k more blocks than the honest network
    q, p = 0.3, 0.7
    by_hand = sum(p * q**k * min(1, (q / p) ** (2 - k)) for k in range(300))
    assert double_spend_exact(q, 1) == pytest.approx(by_hand)
    assert double_spend_exact(0.55, 6) == 1.0
    assert double_spend_exact(0.3, 6) < double_spend_exact(0.3, 1)


# ---------------------------------------------------------------- selfish mining

def test_selfish_mining_matches_theory():
    sim = sum(selfish_mining(0.35, 0.5, 5000, seed=i) for i in range(40)) / 40
    assert sim == pytest.approx(selfish_theory(0.35, 0.5), abs=0.01)


def test_selfish_mining_thresholds():
    assert profit_threshold(0) == pytest.approx(1 / 3)
    assert profit_threshold(0.5) == pytest.approx(1 / 4)
    assert selfish_theory(0.2, 0) < 0.2 < selfish_theory(0.2, 1)


# ---------------------------------------------------------------- Sybil

def test_sybil_without_defense_takes_the_majority():
    votes, blocks = influence(build_registry(10, "none"))
    assert votes > 0.5 and blocks > 0.5


def test_certificates_admit_one_identity_per_entity():
    votes, _ = influence(build_registry(50, "certificates"))
    assert votes == pytest.approx(1 / 11)


def test_forged_certificates_are_rejected():
    ca = CertificateAuthority()
    reg = Registry(ca)
    real, fake = new_identity(), new_identity()
    cert = ca.issue("attacker", real)
    assert reg.register("attacker", real, cert)
    assert ca.issue("attacker", fake) is None                      # CA refuses a 2nd key
    assert not reg.register("attacker", fake, cert)                 # reused certificate
    assert not reg.register("attacker", fake, CertificateAuthority().issue("x", fake))  # other CA
    assert not reg.register("attacker", fake, None)
    assert reg.members == ["attacker"]


def test_cost_per_identity_limits_the_attacker():
    votes, _ = influence(build_registry(1000, "cost", cost=20, budget=100))
    assert votes == pytest.approx(5 / 15)
