"""The only data that crosses between the network and the detector.

Everything the engine knows arrives as one of these types. None of them has a
field that could say who is compromised, which is what keeps the detector honest.
"""

from dataclasses import dataclass, field
from typing import NamedTuple

OUT, IN = "out", "in"
BAIT, SILENCE = "bait", "silence"


class Record(NamedTuple):
    """One device's account of one connection. `peer` is the other end."""

    reporter: str
    peer: str
    direction: str  # OUT if the reporter started the connection, IN otherwise
    port: int
    size: int
    time: float


@dataclass(frozen=True)
class ProbeRequest:
    """The engine asking the controller to run one test on one link."""

    kind: str  # BAIT or SILENCE
    device: str  # the device being tested
    peer: str  # the other end of the link used for the test
    port: int
    size: int
    trials: int


@dataclass(frozen=True)
class ProbeReply:
    """What a real controller would see: how many trials ran and what was reported.

    For BAIT, `reported` counts test connections the device admitted to.
    For SILENCE, it counts time slots in which the device claimed traffic on a
    link the controller knows was blocked.
    """

    request: ProbeRequest
    trials: int
    reported: int


@dataclass
class Orders:
    """What the engine wants the controller to do after one step."""

    probes: list[ProbeRequest] = field(default_factory=list)
    cancel_tests: list[str] = field(default_factory=list)
    quarantine: list[tuple[str, str]] = field(default_factory=list)  # (device, reason)


def pair_of(a: str, b: str) -> tuple[str, str]:
    """A link has no direction when we ask who is lying about it."""
    return (a, b) if a < b else (b, a)
