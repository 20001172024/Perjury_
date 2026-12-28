"""The detector's main loop: evidence, verdict, interrogation, sentence.

The court is fed device reports and test replies, and returns orders. It has no
reference to the network itself, so there is no path by which it could peek.
"""

from dataclasses import dataclass, field
from time import perf_counter

from engine import interrogate
from engine.config import EngineConfig
from engine.evidence import Contradiction, Evidence
from engine.fallback import Fallback
from engine.interrogate import Interrogation
from engine.messages import BAIT, SILENCE, Orders, ProbeReply, Record
from engine.verdict import CLEARED, DISPUTED, PRIME, UNRESOLVED, Verdict, judge

SUSPECT = (PRIME, DISPUTED, UNRESOLVED)
RANK = {PRIME: 0, DISPUTED: 1, UNRESOLVED: 2}


@dataclass(frozen=True)
class Event:
    """One line of the court record."""

    time: float
    kind: str
    devices: tuple[str, ...]
    text: str


@dataclass
class CaseHistory:
    """What the court has decided about one device so far."""

    reason: str = ""
    results: list[interrogate.TestResult] = field(default_factory=list)


class Court:
    def __init__(self, segments: dict[str, str], config: EngineConfig | None = None):
        self.config = config or EngineConfig()
        self.segments = segments
        self.evidence = Evidence(self.config)
        self.fallback = Fallback(segments, self.config)
        self.now = 0.0
        self.contradictions: list[Contradiction] = []
        self.verdict = Verdict()
        self.guilty: dict[str, str] = {}
        self.exonerated: dict[str, float] = {}  # device -> time the pass goes stale
        self.hearings: dict[str, Interrogation] = {}
        self.suspicious: dict[str, str] = {}
        self.history: dict[str, CaseHistory] = {d: CaseHistory() for d in segments}
        self.events: list[Event] = []
        self.tests_run = 0
        self.slowest_solve = 0.0
        self._suspected_since: dict[str, float] = {}
        self._announced_pairs: set = set()
        self._announced_deadlocks: set = set()
        self._announced_suspicious: set = set()

    def step(self, now: float, records: list[Record], replies: list[ProbeReply]) -> Orders:
        """Process one time step and say what the controller should do next."""
        self.now = now
        orders = Orders()
        self.evidence.ingest(records, now)
        self.fallback.ingest(records, now)
        self._drop_stale_exonerations()
        self._hear_replies(replies, orders)
        self._weigh_evidence()
        self._drop_pointless_hearings(orders)
        self._open_hearings(orders)
        self._ask_fallback()
        return orders

    # --- evidence and verdict ---------------------------------------------------

    def _weigh_evidence(self) -> None:
        self.contradictions = self.evidence.contradictions()
        for c in self.contradictions:
            if c.pair not in self._announced_pairs:
                self._log("contradiction", c.pair, self._testimony_line(c))
        self._announced_pairs = {c.pair for c in self.contradictions}
        self._solve()

    def _solve(self) -> None:
        before = self.verdict.status
        start = perf_counter()
        self.verdict = judge(
            [c.pair for c in self.contradictions],
            set(self.exonerated),
            self.config.cover_cap,
            self.config.search_budget,
        )
        self.slowest_solve = max(self.slowest_solve, perf_counter() - start)
        self._announce_changes(before)
        for device, status in self.verdict.status.items():
            if status in SUSPECT:
                self._suspected_since.setdefault(device, self.now)
        for device in list(self._suspected_since):
            if self.verdict.status.get(device) not in SUSPECT:
                del self._suspected_since[device]

    def _announce_changes(self, before: dict[str, str]) -> None:
        for device, status in sorted(self.verdict.status.items()):
            if before.get(device) == status:
                continue
            if status == PRIME and device in self.verdict.accused_on_appeal:
                self._log("prime", (device,), f"{device} is now a prime suspect: it contradicts "
                          "a device that passed its tests.")
            elif status == PRIME:
                self._log("prime", (device,), f"{device} is a prime suspect: every smallest set "
                          "of liars includes it.")
            elif status == DISPUTED:
                self._log("disputed", (device,), f"{device} is disputed: some smallest sets of "
                          "liars include it, others do not.")
            elif status == UNRESOLVED:
                self._log("unresolved", (device,), f"{device} is in a dispute too tangled to "
                          "solve exactly. Testing it instead of guessing.")
            elif status == CLEARED and before.get(device) in SUSPECT:
                self._log("cleared", (device,), f"{device} is cleared for now: the simplest "
                          "explanation no longer needs it.")
        for pair in set(self.verdict.deadlocks) - self._announced_deadlocks:
            self._log("deadlock", pair, f"{pair[0]} and {pair[1]} contradict each other, but both "
                      "passed their tests. Unresolved: a person should look.")
        self._announced_deadlocks = set(self.verdict.deadlocks)

    def _testimony_line(self, c: Contradiction) -> str:
        """Lead with the end that said more, as in 'A says X. B says Y.'"""
        said = self.evidence.testimony(c.pair)["said"]
        loud, quiet = sorted(c.pair, key=lambda d: -said[d])
        if min(c.silent.values()) * 2 >= max(c.silent.values()):  # both left things out
            return (f"{loud} and {quiet} disagree about {c.mismatched} of {c.total} "
                    "connections, with gaps on both sides.")
        return (f"{loud} says it had {said[loud]} connections with {quiet}. "
                f"{quiet} reported {said[quiet]}.")

    # --- interrogation ----------------------------------------------------------

    def _open_hearings(self, orders: Orders) -> None:
        ready = [
            d for d, since in self._suspected_since.items()
            if d not in self.hearings and self.now - since >= self.config.patience
        ]
        ready.sort(key=lambda d: (RANK[self.verdict.status[d]], self._suspected_since[d], d))
        for device in ready[: max(0, self.config.max_tests_at_once - len(self.hearings))]:
            charges = interrogate.charges_against(
                device, self.contradictions, self.evidence, self.config
            )
            hearing = Interrogation(device, charges, self.now)
            self.hearings[device] = hearing
            self.tests_run += 1
            self._send(hearing, orders)
            peers = ", ".join(c.peer for c in charges)
            self._log("test", (device,), f"Testing {device} with copies of its disputed traffic "
                      f"({peers}).")

    def _send(self, hearing: Interrogation, orders: Orders) -> None:
        requests = interrogate.requests_for(hearing, self.config)
        hearing.awaiting = len(requests)
        orders.probes.extend(requests)

    def _hear_replies(self, replies: list[ProbeReply], orders: Orders) -> None:
        for reply in replies:
            hearing = self.hearings.get(reply.request.device)
            if hearing is None or hearing.stage != reply.request.kind:
                continue
            hearing.results.append(
                interrogate.assess(reply, len(hearing.charges), self.config)
            )
            hearing.awaiting -= 1
            if hearing.awaiting == 0:
                self._finish_stage(hearing, orders)

    def _finish_stage(self, hearing: Interrogation, orders: Orders) -> None:
        self.history[hearing.device].results = list(hearing.results)
        if hearing.failures:
            self._convict(hearing, orders)
        elif hearing.stage == BAIT:
            hearing.stage = SILENCE
            self._send(hearing, orders)
            self._log("test", (hearing.device,), f"{hearing.device} reported the test connections. "
                      "Now blocking the disputed links to see if it invents traffic.")
        else:
            self._exonerate(hearing.device)

    def _convict(self, hearing: Interrogation, orders: Orders) -> None:
        device = hearing.device
        worst = min(hearing.failures, key=lambda r: r.p_value)
        reason = f"{device} {interrogate.describe(worst)}."
        self.guilty[device] = reason
        self.history[device].reason = reason
        self._close(device)
        self.evidence.exclude(device)
        orders.quarantine.append((device, reason))
        self._log("guilty", (device,), f"Guilty. {reason} Moved to the decoy network.")

    def _exonerate(self, device: str) -> None:
        self.exonerated[device] = self.now + self.config.exoneration
        self.history[device].reason = f"{device} passed the bait test and the silence test."
        self._close(device)
        self._log("exonerated", (device,), f"{device} passed both tests and is exonerated. "
                  "Working out the verdict again without it.")

    def _close(self, device: str) -> None:
        self.hearings.pop(device, None)
        self._suspected_since.pop(device, None)

    def _drop_pointless_hearings(self, orders: Orders) -> None:
        """Stop testing a device once someone else's guilt explains the dispute."""
        for device in list(self.hearings):
            if self.verdict.status.get(device) not in SUSPECT:
                self._close(device)
                orders.cancel_tests.append(device)

    def _drop_stale_exonerations(self) -> None:
        self.exonerated = {d: t for d, t in self.exonerated.items() if t > self.now}

    # --- fallback and human control ----------------------------------------------

    def _ask_fallback(self) -> None:
        found = {d: why for d, why in self.fallback.suspicious(self.now).items()
                 if d not in self.guilty}
        for device in sorted(set(found) - self._announced_suspicious):
            self._announced_suspicious.add(device)
            self._log("suspicious", (device,), f"{device} is behaving unusually ({found[device]}). "
                      "No proof of lying: a person should look.")
        self.suspicious = found

    def release(self, device: str) -> None:
        """A human overrules the court. The device starts again with a clean slate."""
        if self.guilty.pop(device, None) is None:
            return
        self.evidence.include(device)
        self.exonerated[device] = self.now + self.config.exoneration
        self.history[device] = CaseHistory(reason=f"{device} was released by a person.")
        self._log("released", (device,), f"{device} was released by a person and will not be "
                  "retested for a while.")

    def status_of(self, device: str) -> str:
        if device in self.guilty:
            return "guilty"
        if device in self.exonerated:
            return "exonerated"
        return self.verdict.status.get(device, "quiet")

    def _log(self, kind: str, devices: tuple[str, ...], text: str) -> None:
        self.events.append(Event(self.now, kind, tuple(devices), text))
