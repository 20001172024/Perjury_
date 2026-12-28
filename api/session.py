"""One live case: the clock, the current round, and what the screen may see.

The round remembers what a judge chose, so this file is careful: nothing about the
choice enters `snapshot()` until the round has been decided and revealed.
"""

from dataclasses import dataclass, field

from api.trial import WARM_UP_TICKS, Trial
from engine.court import SUSPECT
from engine.messages import SILENCE
from sim.config import SimConfig
from sim.scenarios import SCENARIOS

ROUND_LIMIT = 120  # ticks before a round ends without a conviction
CALM_TICKS = 12  # quiet ticks after a conviction before the round is called decided
SPEEDS = (1, 2, 4, 8)


@dataclass
class Round:
    """One attack, from launch to reveal."""

    scenario: str
    secret: bool
    hacked: list[str] = field(default_factory=list)
    victims: list[str] = field(default_factory=list)
    elapsed: int = 0
    calm: int = 0
    decided: bool = False
    revealed: bool = False


class Session:
    def __init__(self, seed: int = 7, loss: float = 0.01, awareness: float = 0.0):
        self.running = False
        self.speed = 2
        self.reset(seed, loss, awareness)

    def reset(self, seed: int, loss: float, awareness: float) -> None:
        """Start a fresh network and skip past its uneventful first minutes."""
        self.settings = SimConfig(seed=seed, loss=loss, probe_awareness=awareness)
        self.trial = Trial(self.settings)
        self.trial.run(WARM_UP_TICKS)
        self.round: Round | None = None

    def attack(self, scenario: str, device: str | None, secret: bool) -> None:
        """Always use a fresh network, so leftovers of the last round cannot interfere."""
        self.reset(self.settings.seed, self.settings.loss, self.settings.probe_awareness)
        hacked = self.trial.attack(scenario, device)
        victims = sorted({v for a in self.trial.network.attackers.values() for v in a.victims})
        self.round = Round(scenario, secret, hacked, victims)
        self.running = True

    def step(self) -> None:
        self.trial.step()
        if self.round and not self.round.decided:
            self._judge_progress(self.round)

    def _judge_progress(self, current: Round) -> None:
        """Decide when the court is done, using only what the court itself knows."""
        court = self.trial.court
        busy = court.hearings or any(s in SUSPECT for s in court.verdict.status.values())
        current.elapsed += 1
        current.calm = 0 if busy or not court.guilty else current.calm + 1
        current.decided = current.calm >= CALM_TICKS or current.elapsed >= ROUND_LIMIT

    def reveal(self) -> bool:
        if not self.round or not self.round.decided:
            return False
        self.round.revealed = True
        return True

    def release(self, device: str) -> bool:
        if device not in self.trial.court.guilty:
            return False
        self.trial.release(device)
        return True

    # --- what the screen sees -----------------------------------------------------

    def snapshot(self) -> dict:
        court, network = self.trial.court, self.trial.network
        return {
            "clock": network.now,
            "running": self.running,
            "speed": self.speed,
            "seed": self.settings.seed,
            "loss": self.settings.loss,
            "awareness": self.settings.probe_awareness,
            "devices": [self._device(d) for d in network.devices],
            "links": [list(pair) for pair in court.evidence.pairs()],
            "contradictions": [
                {"a": c.pair[0], "b": c.pair[1], "mismatched": c.mismatched, "total": c.total}
                for c in court.contradictions
            ],
            "blocked": self._blocked_links(),
            "events": [
                {"id": i, "time": e.time, "kind": e.kind, "devices": e.devices, "text": e.text}
                for i, e in enumerate(court.events)
            ][-120:],
            "decoy": [self._cell(cell) for cell in network.decoy.cells.values()],
            "round": self._round(),
        }

    def _device(self, device: str) -> dict:
        court = self.trial.court
        hearing = court.hearings.get(device)
        return {
            "id": device,
            "segment": court.segments[device],
            "status": court.status_of(device),
            "testing": hearing.stage if hearing else None,
            "suspicious": court.suspicious.get(device),
        }

    def _blocked_links(self) -> list[list[str]]:
        hearings = self.trial.court.hearings.values()
        return [[h.device, c.peer] for h in hearings if h.stage == SILENCE for c in h.charges]

    def _cell(self, cell) -> dict:
        return {
            "device": cell.device,
            "reason": cell.reason,
            "since": cell.since_tick * self.settings.tick_seconds,
            "steps": cell.steps_absorbed,
            "protected": cell.protected,
            # Measured, not assumed: real devices it touched after being moved.
            "leaked": len(self.trial.network.real_hits.get(cell.device, set()) - cell.already_hit),
            "copies": [{"id": d, "hits": hits} for d, hits in cell.copies.items()],
        }

    def _round(self) -> dict | None:
        current = self.round
        if current is None:
            return None
        shown = {
            "secret": current.secret,
            "elapsed": current.elapsed,
            "limit": ROUND_LIMIT,
            "decided": current.decided,
            "revealed": current.revealed,
        }
        if not current.secret:
            shown["scenario"] = SCENARIOS[current.scenario].title
        if current.revealed:
            guilty = set(self.trial.court.guilty)
            hacked = set(current.hacked)
            shown |= {
                "scenario": SCENARIOS[current.scenario].title,
                "summary": SCENARIOS[current.scenario].summary,
                "hacked": sorted(hacked),
                "framed": current.victims,
                "caught": sorted(hacked & guilty),
                "missed": sorted(hacked - guilty),
                "wronged": sorted(guilty - hacked),
                "suspicious": sorted(hacked & set(self.trial.court.suspicious)),
            }
        return shown

    def case_file(self, device: str) -> dict:
        """Everything the court knows about one device, for the detail panel."""
        court = self.trial.court
        disputed = {c.pair for c in court.contradictions}
        testimony = []
        for pair in court.evidence.pairs_with(device):
            peer = pair[0] if pair[1] == device else pair[1]
            facts = court.evidence.testimony(pair)
            testimony.append({
                "peer": peer,
                "own": facts["said"][device],
                "theirs": facts["said"][peer],
                "agreed": facts["agreed"],
                "contradiction": pair in disputed,
                "recent": [
                    {"time": o.time, "port": o.port, "own": o.silent != device,
                     "theirs": o.silent != peer}
                    for o in court.evidence.outcomes(pair) if o.silent
                ][-5:] if pair in disputed else [],
            })
        testimony.sort(key=lambda t: (not t["contradiction"], t["peer"]))
        history = court.history[device]
        return {
            **self._device(device),
            "reason": history.reason,
            "window": court.config.window,
            "testimony": testimony,
            "tests": [
                {"kind": r.kind, "peer": r.peer, "port": r.port, "trials": r.trials,
                 "suspicious": r.suspicious, "failed": r.failed, "p": r.p_value}
                for r in history.results
            ],
            "events": [{"time": e.time, "kind": e.kind, "text": e.text}
                       for e in court.events if device in e.devices],
        }
