"""Settings for the live network, and the detector timings that go with it.

The simulator can skip through time; real connections can't. One tick is 0.5 real
seconds instead of 5 simulated ones, so every detector setting measured in seconds
is divided by the same 10. Nothing else about the detector changes.
"""

from dataclasses import dataclass, replace

from engine.config import EngineConfig

TICK_SECONDS = 0.5
SPEED_UP = 10  # simulated tick (5 s) divided by live tick (0.5 s)

DEVICES = ["Laptop-1", "Laptop-2", "Laptop-3", "Server-1", "Server-2", "Server-3",
           "Camera-1", "Sensor-1"]


@dataclass(frozen=True)
class LiveConfig:
    """Same names and values as SimConfig where both have a setting.

    There is no `loss`, because real loss is measured, and no `probe_awareness`,
    because these attackers have no way to recognise a test.
    """

    seed: int = 7
    tick_seconds: float = TICK_SECONDS
    errand_rate: float = 0.15
    attack_rate: float = 0.7
    invent_rate: float = 0.9
    spread_every: int = 12
    max_targets: int = 6
    lie_share: float = 1.0


TIMING_FIELDS = ("match_tolerance", "window", "patience", "exoneration", "learning_period")


def live_engine(base: EngineConfig | None = None) -> EngineConfig:
    base = base or EngineConfig()
    return replace(base, **{name: getattr(base, name) / SPEED_UP for name in TIMING_FIELDS})
