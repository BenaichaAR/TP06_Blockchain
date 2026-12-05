"""Sybil attack on a Proof-of-Authority network.

Every registered identity has one vote, and the proposer of each round is drawn
uniformly among the registered identities. Identities are Ed25519 key pairs, so
creating one is free. The attacker is one real entity that tries to register
1 + k identities.

Defenses:
  certificates  TP1-TP2 style admission: a CA checks the real entity behind a key
                (offline: ID card, contract...) and signs at most one key per entity.
                Only keys with a valid CA signature can register.
  cost          each identity must lock a deposit (stake) or pay for a puzzle (work);
                the attacker has a limited budget.
"""
import random

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat


def new_identity():
    """A fresh node identity: the raw bytes of an Ed25519 public key."""
    key = Ed25519PrivateKey.generate()
    return key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)


class CertificateAuthority:
    def __init__(self):
        self._key = Ed25519PrivateKey.generate()
        self.public_key = self._key.public_key()
        self._certified = set()   # real entities that already received a certificate

    def issue(self, entity, identity):
        """Certify `identity` for the real `entity`, at most once per entity."""
        if entity in self._certified:
            return None
        self._certified.add(entity)
        return self._key.sign(identity)

    def verify(self, identity, cert):
        try:
            self.public_key.verify(cert, identity)
            return True
        except (InvalidSignature, TypeError):
            return False


class Registry:
    """The validator set. `owner` is the hidden truth, only used to measure influence."""

    def __init__(self, ca=None, deposit=0.0):
        self.ca = ca
        self.deposit = deposit
        self.members = []   # owners of the admitted identities

    def register(self, owner, identity, cert=None, wallet=None):
        if self.ca and not self.ca.verify(identity, cert):
            return False
        if self.deposit:
            if wallet is None or wallet["coins"] < self.deposit:
                return False
            wallet["coins"] -= self.deposit
        self.members.append(owner)
        return True


def build_registry(k, defense="none", n_honest=10, cost=1.0, budget=100.0):
    """Honest validators join, then the attacker tries to register 1 + k identities."""
    ca = CertificateAuthority() if defense == "certificates" else None
    reg = Registry(ca, deposit=cost if defense == "cost" else 0.0)

    def join(owner, wallet):
        identity = new_identity()
        cert = ca.issue(owner, identity) if ca else None
        return reg.register(owner, identity, cert, wallet)

    for i in range(n_honest):
        join(f"honest{i}", {"coins": cost})
    wallet = {"coins": budget}
    for _ in range(k + 1):
        if not join("attacker", wallet):
            if defense == "cost":
                break   # out of money
    return reg


def influence(reg, runs=200, rounds=100, seed=0):
    """Attacker vote share, and his mean share of proposed blocks (Monte Carlo)."""
    rng = random.Random(seed)
    votes = reg.members.count("attacker") / len(reg.members)
    shares = []
    for _ in range(runs):
        proposers = rng.choices(reg.members, k=rounds)
        shares.append(proposers.count("attacker") / rounds)
    return votes, sum(shares) / runs
