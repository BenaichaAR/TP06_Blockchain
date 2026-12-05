"""A small Proof-of-Work network simulated with SimPy (the TP3 base of TP6).

Mining model: a hash puzzle is a lottery with a fixed win chance per hash, so the
time until *someone* finds a block is exponential (mean = block_interval) and the
finder is node i with probability equal to its share of the hash power.

Network model: every node is linked to every other node; each link has a fixed
random latency between 50 and 300 ms. A node that receives a block whose parents
it has not seen is assumed to download them instantly.

Consensus rule: longest chain. A node only switches to a strictly longer chain,
so on a tie the block seen first wins (as in Bitcoin).
"""
import bisect
import hashlib
import random
from dataclasses import dataclass, field

import simpy


@dataclass(eq=False)
class Block:
    height: int
    parent: "Block | None"
    miner: str
    time: float
    pay_height: int | None = None  # height of the block holding the merchant payment, if any
    attacker_chain: bool = False   # True if the attacker mined a block of this chain
    hash: str = field(default="", repr=False)

    def __post_init__(self):
        prev = self.parent.hash if self.parent else "0" * 64
        header = f"{prev}|{self.height}|{self.miner}|{self.time}"
        self.hash = hashlib.sha256(header.encode()).hexdigest()


class Node:
    """Honest miner: follows the longest chain and publishes every block it finds."""
    honest = True

    def __init__(self, name, share):
        self.name = name
        self.share = share
        self.tip = None

    def on_mined(self, block, net):
        self.tip = block
        net.broadcast(self, block)

    def on_receive(self, block, net):
        if block.height > self.tip.height:
            self.tip = block


class Network:
    def __init__(self, n_honest=10, attacker=None, block_interval=10.0,
                 latency=(0.05, 0.30), seed=None):
        self.env = simpy.Environment()
        self.rng = random.Random(seed)
        self.block_interval = block_interval
        q = attacker.share if attacker else 0.0
        self.honest = [Node(f"node{i}", (1 - q) / n_honest) for i in range(n_honest)]
        self.nodes = self.honest + ([attacker] if attacker else [])
        self.genesis = Block(0, None, "genesis", 0.0)
        for node in self.nodes:
            node.tip = self.genesis
        self.mined = []             # every block ever found (used for the fork rate)
        self.payment_sent = False   # double-spend runs: honest miners include the payment
        self.latency = {(a.name, b.name): self.rng.uniform(*latency)
                        for a in self.nodes for b in self.nodes if a is not b}
        self.env.process(self._mining())

    def _mining(self):
        weights = [node.share for node in self.nodes]
        while True:
            yield self.env.timeout(self.rng.expovariate(1 / self.block_interval))
            miner = self.rng.choices(self.nodes, weights)[0]
            miner.on_mined(self.new_block(miner.tip, miner), self)

    def new_block(self, parent, miner):
        height = parent.height + 1
        pay = parent.pay_height
        # the payment goes into the first honest block of a chain that does not hold the
        # attacker's conflicting transaction
        if pay is None and self.payment_sent and miner.honest and not parent.attacker_chain:
            pay = height
        block = Block(height, parent, miner.name, self.env.now, pay,
                      parent.attacker_chain or not miner.honest)
        self.mined.append(block)
        return block

    def broadcast(self, sender, block):
        for node in self.nodes:
            if node is not sender:
                arrival = self.env.timeout(self.latency[sender.name, node.name])
                arrival.callbacks.append(lambda _, node=node: node.on_receive(block, self))

    def run_until(self, done):
        while not done():
            self.env.step()

    def main_chain(self, node=None):
        block = (node or self.honest[0]).tip
        chain = []
        while block:
            chain.append(block)
            block = block.parent
        return chain[::-1]


def baseline(n_blocks=200, block_interval=10.0, n_honest=10, z=6, seed=0):
    """Honest network only: average block time, fork rate and z-confirmation latency."""
    net = Network(n_honest, block_interval=block_interval, seed=seed)
    ref = net.honest[0]
    net.run_until(lambda: ref.tip.height >= n_blocks + z)

    chain = net.main_chain()[1:]  # without genesis
    times = [b.time for b in chain]
    mined = [b for b in net.mined if b.height <= chain[-1].height]

    # a transaction sent at time t enters the first main-chain block mined after t and
    # is confirmed when z main-chain blocks hold it
    rng = random.Random(seed)
    latencies = []
    for _ in range(1000):
        t = rng.uniform(0, times[n_blocks - 1])
        i = bisect.bisect_right(times, t)
        latencies.append(times[i + z - 1] - t)

    return {
        "block_time": times[-1] / len(chain),
        "fork_rate": 1 - len(chain) / len(mined),
        "confirm_latency": sum(latencies) / len(latencies),
    }
