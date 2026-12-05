# TP6 — Simulating Common Blockchain Attacks

**Course:** Blockchain & MPC — Master 2 · **Team:** BEN AICHA Abderrahmane, HALA Mohammed Islam · **Date:** December 2026

## 1. Objective

Take a Proof-of-Work network simulator, add an attacker, and measure how often the classic attacks succeed:
the **51% attack**, **double spending**, the **Sybil attack**, and **selfish mining** (chosen instead of DDoS).
Compare the measured success rates with theory, then test defenses. Everything runs inside a local simulation.

| Tool | Use |
|---|---|
| Python 3.12, SimPy 4 | discrete-event simulation of the network |
| matplotlib | plots |
| cryptography (Ed25519) | node identities and CA certificates for the Sybil defense (as in TP1–TP2) |
| pytest | 15 tests |

## 2. The simulator (TP3 base)

**Blocks** hold: height, previous block (and its hash), miner, timestamp, and a SHA-256 hash of the header.

**Mining.** A hash puzzle is a lottery with a fixed chance per hash, so the time until someone finds a block is
exponential, and the winner is node *i* with probability equal to its hash-power share. We use this exact
statistical model instead of computing real hashes. This keeps 15,000 Monte Carlo runs under 30 seconds.
The difficulty sets the mean block interval: 10 s here.

**Network.** There are 10 honest nodes with equal hash power, fully connected. Each link has a fixed random latency of
50–300 ms. A node that finds a block sends it to everyone.

**Consensus.** Longest chain. A node switches only to a *strictly* longer chain, so on a tie the block seen first wins.

### Baseline (honest nodes only, 200 blocks, average of 20 runs)

| Target interval | Measured block time | Fork (stale) rate | Latency to 6 confirmations |
|---|---|---|---|
| 10 s | 10.21 s | 1.6 % | 61.3 s |
| 2 s | 2.17 s | 7.1 % | 13.0 s |

The 6-confirmation latency is about 6 × interval, as expected for a memoryless process. Faster blocks raise the
fork rate, because more blocks are found while another block is still travelling. This is the usual
speed-versus-security trade-off. All attacks below use the 10 s setting.

## 3. 51% attack and double spending

**Attacker node.** It has a share *q* of the hash power. It mines on its own private fork and never sends what it
finds. It publishes its fork only when it is **strictly longer** than the public chain, and the honest nodes then switch to it.
If the attacker falls 25 blocks behind, it gives up.

* **51% attack:** the public chain is already *z* blocks past the fork point. The attack succeeds if the attacker's
  fork replaces those *z* blocks.
* **Double spend:** the attacker pays a merchant. The payment goes into the next honest block. At the same moment the
  attacker starts a private fork that holds a conflicting transaction. The merchant ships the goods once the payment has *z*
  confirmations. The attacker then publishes its fork as soon as the fork is longer. The attack succeeds if the merchant
  switches to the attacker's fork after shipping.

Each point is the mean of **200 runs**, for *q* = 10 %, 15 %, …, 60 %.

![51% attack](../results/majority.png)

**Comparison with theory.** For an attacker who is *z* blocks behind, the formula of the statement is
*P* = (q/p)^z if q < p, and 1 otherwise. This is the gambler's-ruin probability of ever **catching up** (a tie).
A tie is not enough, because honest nodes keep the chain they saw first. To replace *z* blocks, the attacker must
gain **z + 1** blocks, so the right curve is (q/p)^(z+1). The simulation (dots) follows this curve (solid line).
The statement formula (dotted line) overestimates the attack by a factor p/q. For example, with q = 30 % and z = 1
we measure 17 %, against 18 % for (q/p)^(z+1) and 43 % for (q/p)^z.

![Double spend](../results/double_spend.png)

For the double spend, the attacker does not start *z* blocks behind. It mines in secret while the merchant waits.
When the honest network has mined *z* blocks, the attacker has mined *k* blocks. *k* follows a negative binomial law
(Rosenfeld, 2012), and from there the attacker still needs z − k + 1 blocks:

*P*(z) = Σ_k C(z+k−1, k) · p^z · q^k · min(1, (q/p)^(z−k+1))

This exact model (solid line) matches the simulation. The simple formula errs in two directions. For z = 1 it
overestimates the attack, because it ignores the extra block needed to break the tie. For z ≥ 4 it strongly
underestimates the attack, because it ignores the blocks mined in secret. With q = 30 %, z = 6 we get **9 %**
(simulation), 9 % (exact model) and only 1 % (statement formula).

| q | z = 1 | z = 2 | z = 4 | z = 6 |
|---|---|---|---|---|
| 10 % | 4 % | 3 % | 0 % | 0 % |
| 30 % | 30 % | 28 % | 12 % | 9 % |
| 45 % | 82 % | 79 % | 68 % | 63 % |
| ≥ 50 % | 94–100 % | 94–100 % | 93–100 % | 94–100 % |

*Measured double-spend success rate (200 runs per cell).*

**Observations.**

* Below 50 %, success falls exponentially with *z*. Waiting for more confirmations works only against a small attacker.
* At and above 50 %, the attacker eventually wins whatever *z* is: confirmations no longer protect anything.
* At q = 50 % the simulation gives about 0.94 instead of 1. Theory assumes infinite patience, but our attacker gives up
  25 blocks behind (a symmetric random walk can stay behind for a long time).
* Network latency costs the attacker a little: when it publishes, an honest block may already be in flight. This is
  why some dots are slightly below the curves.

## 4. Sybil attack

**Scenario.** A Proof-of-Authority network where each registered identity has one vote, and the block proposer of each
round is drawn uniformly among the identities. There are 10 honest validators. An identity is an Ed25519 key pair, so it costs
nothing. The attacker is one real entity that registers 1 + *k* identities. Influence is measured as the vote
share, and as the share of proposed blocks over 200 runs × 100 rounds.

**Defense 1: certificate-based admission (TP1–TP2).** A CA checks the real entity behind a key offline and signs **at
most one key per entity**. The registry admits only keys with a valid CA signature. The tests check that the
attacker cannot register a second key: the CA refuses it, reusing his certificate fails the signature check, and a
certificate signed by another CA fails too.

**Defense 2: cost per identity (stake or work).** Each identity must lock a deposit, or pay for a puzzle. The
attacker has a budget of 100.

![Sybil](../results/sybil.png)

* **No defense:** influence = (1 + k)/(11 + k). With **10 fake identities** the attacker holds **52 %** of the votes
  and proposes 53 % of the blocks. With 50 fake identities it reaches 84 %.
* **Certificates:** the attacker stays at **9.1 %** (1 of 11) for any *k*: the defense works completely.
* **Cost per identity:** influence becomes budget / (budget + honest deposits). The attacker keeps the majority only while
  the cost is ≤ 10 (budget / 10 honest validators). At a cost of 20 it falls to 33 %, at 100 to 9 %. A Sybil attack
  becomes an ordinary resource attack: buying the majority costs as much as all honest validators together.

## 5. Selfish mining (alternative attack)

The selfish miner (share α) keeps its blocks secret and publishes them only to orphan honest blocks (Eyal–Sirer
strategy). γ is the fraction of honest miners that build on the attacker's block during a tie. We simulate 2,000
blocks × 200 runs per point and compare with the Eyal–Sirer closed formula.

![Selfish mining](../results/selfish.png)

The simulation matches the formula to within 0.005. Selfish mining pays more than honest mining above the
threshold (1 − γ)/(3 − 2γ):

* γ = 1 (the attacker controls propagation, for example with many fast relay nodes): profitable at **any** size.
* γ = 0 (first-seen rule, attacker badly connected): profitable above **33 %**.
* γ = 0.5: profitable above **25 %**. This is the proposed defense, **random tie-breaking**. It removes the advantage of a
  well-connected attacker, but it does not stop a large one. For example, with α = 30 %, the attacker gets 33 % of the blocks.

## 6. Threat model

| Attack | Attacker goal | Assumptions | Measured impact | Defense tested | Did it work? |
|---|---|---|---|---|---|
| 51% | Rewrite recent blocks (reverse or censor transactions) | Share q of hash power; can mine in secret; honest nodes follow the longest chain | q < 50 %: ≈ (q/p)^(z+1), e.g. 18 % for q = 30 %, z = 1. q ≥ 50 %: ≈ 100 % | Wait for more confirmations z | Yes below 50 % (exponential decrease); **no** above 50 %, where PoW alone cannot help (checkpoints or BFT finality are needed) |
| Double spend | Get the goods and keep the coins | As above; the merchant waits for z confirmations; the attacker mines in secret meanwhile | q = 30 %: 30 % (z = 1), 9 % (z = 6); q = 10 %, z = 6: 0 % | z = 6 confirmations | Yes for small q; high-value payments need a larger z |
| Sybil | Control the votes or leader election | Identities are free; one identity = one vote | 10 fake identities give 52 % of the votes | CA admission (1 key per entity); cost per identity | CA: yes (9 % for any k), but the CA must be trusted. Cost: partly (majority costs as much as all honest deposits) |
| Selfish mining | Earn more than its fair share; waste honest work | Share α; network advantage γ | α = 30 %: 38 % of the blocks if γ = 1, 27 % if γ = 0 | Random tie-breaking (γ = 0.5) | Partly: protects against attackers < 25 % only |

## 7. Limits and conclusion

Limits: hashing is modelled statistically, not computed. The topology is a full mesh. Missing parent blocks are
downloaded instantly. The Sybil scenario is static. Within these limits, the simulation reproduces the theory for
every attack. The main lessons are:

* PoW security is a **race of hash power**. Confirmations help exponentially, but only while honest miners hold the majority.
* The textbook formula (q/p)^z is only an approximation. Pre-mining helps the attacker, and the
  strictly-longer-chain rule costs it one block.
* Sybil resistance comes from tying influence to something that cannot be copied for free: a certified identity, stake, or work.
