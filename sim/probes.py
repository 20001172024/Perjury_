"""Carries out the detector's tests, the way a network controller would.

A bait is injected by the controller so it *appears* to come from the peer. The
controller knows each bait was delivered, so it does not depend on the peer's logs,
and it keeps baits out of the ordinary evidence.
"""

from dataclasses import dataclass

import numpy as np

from engine.messages import BAIT, SILENCE, ProbeReply, ProbeRequest, pair_of
from sim.attackers import INVENT, Attacker

BAITS_PER_TICK = 4


@dataclass
class RunningProbe:
    request: ProbeRequest
    recognised: bool  # the attacker spotted this test and behaves until it ends
    done: int = 0
    reported: int = 0


class ProbeRunner:
    def __init__(self, loss: float, awareness: float, lie_share: float,
                 rng: np.random.Generator):
        self.loss = loss
        self.lie_share = lie_share
        self.awareness = awareness
        self.rng = rng
        self.running: list[RunningProbe] = []

    def start(self, request: ProbeRequest) -> None:
        recognised = bool(self.rng.random() < self.awareness)
        self.running.append(RunningProbe(request, recognised))

    def cancel(self, device: str) -> None:
        self.running = [p for p in self.running if p.request.device != device]

    @property
    def blocked(self) -> set[tuple[str, str]]:
        return {pair_of(p.request.device, p.request.peer)
                for p in self.running if p.request.kind == SILENCE}

    def behaving(self, device: str, peer: str) -> bool:
        """True while `device` knows its link to `peer` is being watched."""
        return any(p.recognised and p.request.device == device and p.request.peer == peer
                   for p in self.running)

    def advance(self, attackers: dict[str, Attacker], claims: set[tuple[str, str]]
                ) -> list[ProbeReply]:
        """Run one tick of every test. `claims` holds (reporter, peer) seen this tick."""
        finished = []
        for probe in self.running:
            if probe.request.kind == BAIT:
                self._send_baits(probe, attackers.get(probe.request.device))
            else:
                probe.done += 1
                probe.reported += (probe.request.device, probe.request.peer) in claims
            if probe.done >= probe.request.trials:
                finished.append(probe)
        self.running = [p for p in self.running if p not in finished]
        return [ProbeReply(p.request, p.done, p.reported) for p in finished]

    def _send_baits(self, probe: RunningProbe, attacker: Attacker | None) -> None:
        request = probe.request
        count = min(BAITS_PER_TICK, request.trials - probe.done)
        probe.done += count
        hides = attacker is not None and attacker.hides(request.peer, request.port)
        lying = self.lie_share if hides and not probe.recognised else 0.0
        probe.reported += int(self.rng.binomial(count, (1 - self.loss) * (1 - lying)))


def inventions_allowed(attacker: Attacker, victim: str, runner: ProbeRunner) -> bool:
    return INVENT in attacker.behaviours and not runner.behaving(attacker.device, victim)
