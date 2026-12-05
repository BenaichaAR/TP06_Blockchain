"""Selfish mining (Eyal & Sirer, 2014), simulated block by block.

The attacker (share alpha) keeps the blocks he finds secret and publishes them only
to waste honest work. gamma is the fraction of honest miners that build on the
attacker's block when two branches of equal length compete:
  gamma = 1   the attacker controls propagation (fast relay, many Sybil peers)
  gamma = 0.5 defense: honest nodes pick a random branch on a tie
  gamma = 0   the attacker always loses ties (first-seen rule, badly connected)
"""
import random


def selfish_mining(alpha, gamma, n_blocks=2000, seed=None):
    """Return the attacker's share of the blocks in the final main chain."""
    rng = random.Random(seed)
    lead = 0        # number of secret blocks the attacker is ahead
    tie = False     # two public branches of equal length are competing
    att = hon = 0   # main-chain blocks earned by the attacker / honest miners
    for _ in range(n_blocks):
        if rng.random() < alpha:               # the attacker finds a block
            if tie:
                att += 2                       # his branch wins the tie
                tie = False
            else:
                lead += 1                      # keep it secret
        else:                                  # the honest network finds a block
            if tie:
                if rng.random() < gamma:
                    att, hon = att + 1, hon + 1   # mined on the attacker's branch
                else:
                    hon += 2
                tie = False
            elif lead == 0:
                hon += 1
            elif lead == 1:
                lead, tie = 0, True            # publish the secret block: tie
            elif lead == 2:
                lead, att = 0, att + 2         # publish both: honest block orphaned
            else:
                lead, att = lead - 1, att + 1  # publish one block, keep the lead
    return att / (att + hon)


def selfish_theory(alpha, gamma):
    """Closed-form revenue share of the selfish miner (Eyal & Sirer, eq. 8)."""
    a, g = alpha, gamma
    return (a * (1 - a) ** 2 * (4 * a + g * (1 - 2 * a)) - a**3) / (1 - a * (1 + (2 - a) * a))


def profit_threshold(gamma):
    """Smallest alpha for which selfish mining pays more than honest mining."""
    return (1 - gamma) / (3 - 2 * gamma)
