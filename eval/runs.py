"""Run one seeded case and score every method on it."""

from dataclasses import asdict, dataclass

import numpy as np

from api.trial import WARM_UP_TICKS, Trial
from engine.config import EngineConfig
from engine.verdict import PRIME
from sim.attackers import COLLUDE, HIDE, INVENT
from sim.config import SimConfig

ATTACK_TICKS = 160
MIXED = "mixed"  # each run draws one of the log-tampering behaviours
TAMPERING = (frozenset({HIDE}), frozenset({INVENT}), frozenset({HIDE, INVENT}))
BEHAVIOURS = {
    "hide": frozenset({HIDE}),
    "invent": frozenset({INVENT}),
    "hide+invent": frozenset({HIDE, INVENT}),
    "collude": frozenset({COLLUDE}),
    "hide+collude": frozenset({HIDE, COLLUDE}),
    "quiet": frozenset(),
}


@dataclass(frozen=True)
class Case:
    sweep: str
    value: str
    seed: int
    attackers: int = 2
    behaviour: str = MIXED
    loss: float = 0.01
    awareness: float = 0.0
    lie_share: float = 1.0
    engine: EngineConfig = EngineConfig()


def _start(case: Case, intervene: bool) -> tuple[Trial, set[str]]:
    sim = SimConfig(seed=case.seed, loss=case.loss, probe_awareness=case.awareness,
                    lie_share=case.lie_share)
    trial = Trial(sim, case.engine, intervene)
    trial.run(WARM_UP_TICKS)
    rng = np.random.default_rng([case.seed, 3])
    chosen = [str(d) for d in rng.permutation(trial.network.devices)[: case.attackers]]
    pick = int(rng.integers(len(TAMPERING)))
    behaviours = TAMPERING[pick] if case.behaviour == MIXED else BEHAVIOURS[case.behaviour]
    trial.attack_tick = trial.network.tick
    if chosen:
        trial.network.compromise(chosen, set(behaviours))
    trial.run(ATTACK_TICKS)
    return trial, set(chosen)


def _row(case: Case, method: str, flagged: set[str], hacked: set[str], **extra) -> dict:
    return {"sweep": case.sweep, "value": case.value, "seed": case.seed, "method": method,
            "attackers": len(hacked), "hits": len(flagged & hacked),
            "false": len(flagged - hacked), "missed": len(hacked - flagged),
            "delays": "", "tests": "", "solve_ms": "", **extra}


def play_perjury(case: Case) -> list[dict]:
    """The full system, acting on the network. A conviction at any time counts."""
    trial, hacked = _start(case, intervene=True)
    began = trial.attack_tick * trial.network.config.tick_seconds
    convictions = {e.devices[0]: e.time for e in reversed(trial.court.events)
                   if e.kind == "guilty"}
    delays = ";".join(str(round(convictions[d] - began)) for d in sorted(hacked)
                      if d in convictions)
    rows = [_row(case, "perjury", set(convictions), hacked, delays=delays,
                 tests=trial.court.tests_run,
                 solve_ms=round(trial.court.slowest_solve * 1000, 3))]
    ever_odd = {e.devices[0] for e in trial.court.events if e.kind == "suspicious"}
    rows.append(_row(case, "fallback label", ever_odd, hacked))
    return rows


def play_baselines(case: Case) -> list[dict]:
    """Simpler methods, scored once on the final evidence of an untouched network.

    This is generous to them: they see the whole attack and get one careful look,
    while Perjury must act live and is charged for any mistake along the way.
    """
    trial, hacked = _start(case, intervene=False)
    court = trial.court
    degree: dict[str, int] = {}
    for c in court.contradictions:
        for device in c.pair:
            degree[device] = degree.get(device, 0) + 1
    top = [d for d in sorted(degree) if degree[d] == max(degree.values())]
    tie_break = np.random.default_rng([case.seed, 4])
    most = {str(tie_break.choice(top))} if top else set()
    prime = {d for d, s in court.verdict.status.items() if s == PRIME}
    return [
        _row(case, "any mismatch", court.evidence.devices_with_any_mismatch(), hacked),
        _row(case, "most contradictions", most, hacked),
        _row(case, "no interrogation", prime, hacked),
    ]


def play(case: Case) -> list[dict]:
    return play_perjury(case) + play_baselines(case)


def describe(config: EngineConfig) -> dict:
    return asdict(config)
