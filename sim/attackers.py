"""How compromised devices behave.

Every compromised device attacks and spreads. The behaviours below are choices
about what it does to its own *logs*. "Quiet" is simply choosing none of them.
"""

from dataclasses import dataclass, field

import numpy as np

HIDE, INVENT, COLLUDE, QUIET = "hide", "invent", "collude", "quiet"
MALICIOUS_PORTS = (3389, 5985, 23, 4444)


@dataclass
class Attacker:
    device: str
    behaviours: frozenset[str]
    port: int  # the port it attacks through
    targets: list[str] = field(default_factory=list)
    victims: list[str] = field(default_factory=list)  # devices it frames with inventions
    partners: frozenset[str] = frozenset()  # other compromised devices it covers for
    started_tick: int = 0

    def hides(self, peer: str, port: int) -> bool:
        """The rule deciding which of its own records this device deletes."""
        if COLLUDE in self.behaviours and peer in self.partners and port in MALICIOUS_PORTS:
            return True  # partners cover for each other, whichever of them connected
        return HIDE in self.behaviours and peer in self.targets and port == self.port


def next_target(
    attacker: Attacker, known_peers: set[str], everyone: list[str], compromised: set[str],
    rng: np.random.Generator,
) -> str | None:
    """Spread to a device already in contact first, then to strangers."""
    options = [d for d in everyone if d not in compromised and d not in attacker.targets]
    if not options:
        return None
    familiar = [d for d in options if d in known_peers]
    pool = familiar if familiar and not attacker.targets else options
    return str(rng.choice(pool))
