"""51% (majority) attack and double spending on top of the PoW network.

The attacker is one more node with a share q of the hash power. It mines a private
fork in secret and publishes it only when it is strictly longer than the public
chain, so honest nodes switch to it (longest-chain rule).

- majority: the public chain is already z blocks past the fork point; the attacker
  wins if it replaces those z blocks.
- double_spend: the attacker pays a merchant and at the same moment starts a private
  fork holding a conflicting transaction. The merchant ships the goods after z
  confirmations; the attacker wins if the merchant then switches to his fork.
"""
from math import comb

from .network import Network, Node


class Attacker(Node):
    honest = False

    def __init__(self, share):
        super().__init__("attacker", share)
        self.public = None     # best public (honest) block the attacker has seen
        self.ready = True      # double spend: becomes True once the merchant ships
        self.published = None

    def on_mined(self, block, net):
        self.tip = block       # keep it secret
        self.try_release(net)

    def on_receive(self, block, net):
        if block.height > self.public.height:
            self.public = block
        self.try_release(net)

    def try_release(self, net):
        if self.ready and self.tip.height > self.public.height and self.tip is not self.published:
            self.published = self.tip
            net.broadcast(self, self.tip)


def run_attack(q, z, mode, n_honest=10, block_interval=10.0, give_up=25, seed=None):
    """One Monte Carlo trial. Returns True if the attack succeeds."""
    attacker = Attacker(q)
    net = Network(n_honest, attacker, block_interval, seed=seed)
    merchant = net.honest[0]

    if mode == "majority":
        tip = net.genesis
        for _ in range(z):
            tip = net.new_block(tip, merchant)
        for node in net.honest:
            node.tip = tip
    else:
        net.payment_sent = True
        attacker.ready = False
    attacker.public = merchant.tip

    accepted = mode == "majority"
    while True:
        net.env.step()
        tip = merchant.tip
        if not accepted and tip.pay_height is not None and tip.height - tip.pay_height + 1 >= z:
            accepted = attacker.ready = True     # merchant ships the goods, attacker sees it
            attacker.try_release(net)
        if tip.attacker_chain:
            return accepted                      # honest chain replaced by the attacker's fork
        if tip.height - attacker.tip.height >= give_up:
            return False                         # too far behind: the attacker stops


def success_rate(q, z, mode, runs=200, **kwargs):
    wins = sum(run_attack(q, z, mode, seed=f"{mode}-{q}-{z}-{i}", **kwargs) for i in range(runs))
    return wins / runs


# ---------------------------------------------------------------- theory

def catch_up(q, z):
    """Formula of the statement: chance that an attacker z blocks behind ever catches up."""
    p = 1 - q
    return 1.0 if q >= p or z <= 0 else (q / p) ** z


def double_spend_exact(q, z, kmax=300):
    """Exact chance for our double-spend model.

    While the honest network mines the z blocks the merchant waits for, the attacker
    mines k blocks (negative binomial). He then needs z - k + 1 more blocks than the
    honest network to be strictly longer.
    """
    p = 1 - q
    if q >= p:
        return 1.0
    return sum(comb(z + k - 1, k) * p**z * q**k * catch_up(q, z - k + 1) for k in range(kmax))
