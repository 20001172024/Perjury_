"""The decoy network: where a guilty device is sent.

It is a copy of the network the attacker was in. Its connections still succeed, so
nothing tells the attacker it has been caught, but none of them reach a real device.
"""

from dataclasses import dataclass, field


@dataclass
class DecoyCell:
    """One prisoner's private fake network."""

    device: str
    reason: str
    since_tick: int
    copies: dict[str, int] = field(default_factory=dict)  # copied device -> attack steps absorbed
    already_hit: frozenset[str] = frozenset()  # real devices it had attacked before being moved

    @property
    def steps_absorbed(self) -> int:
        return sum(self.copies.values())

    @property
    def protected(self) -> list[str]:
        """Real devices it would have attacked for the first time had it stayed."""
        return sorted(d for d, hits in self.copies.items()
                      if hits and d not in self.already_hit)

    def absorb(self, target: str, connections: int) -> None:
        self.copies[target] = self.copies.get(target, 0) + connections


@dataclass
class Decoy:
    cells: dict[str, DecoyCell] = field(default_factory=dict)

    def admit(self, device: str, reason: str, neighbours: set[str], already_hit: set[str],
              tick: int) -> None:
        self.cells[device] = DecoyCell(
            device, reason, tick, {n: 0 for n in sorted(neighbours)}, frozenset(already_hit)
        )

    def release(self, device: str) -> None:
        self.cells.pop(device, None)
