"""Settings for the simulated network. The detector never sees these."""

from dataclasses import dataclass


@dataclass(frozen=True)
class SimConfig:
    seed: int = 7
    loss: float = 0.01  # true chance that any single record is lost
    tick_seconds: float = 5.0
    clock_offset: float = 0.4  # each device's clock is off by up to this many seconds
    clock_jitter: float = 0.05
    errand_rate: float = 0.15  # chance per tick of a harmless one-off connection
    attack_rate: float = 0.7  # malicious connections per tick to each target
    invent_rate: float = 0.9  # invented connections per tick for each victim
    spread_every: int = 12  # ticks between new targets
    max_targets: int = 6
    lie_share: float = 1.0  # how much of its attack traffic an attacker lies about
    probe_awareness: float = 0.0  # chance an attacker recognises a test and behaves
