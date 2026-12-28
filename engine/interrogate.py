"""Test suspects directly instead of trusting the graph.

Several liars can frame one honest device so well that it becomes the simplest
explanation. The graph cannot tell the difference, but the device's own behaviour
can: an honest device admits to real connections and never claims impossible ones.
"""

from collections import Counter
from dataclasses import dataclass, field
from statistics import median

from scipy.stats import binom

from engine.config import EngineConfig
from engine.evidence import Contradiction, Evidence, Outcome
from engine.messages import BAIT, SILENCE, ProbeReply, ProbeRequest


@dataclass(frozen=True)
class Charge:
    """One accusation to test: the link, and the kind of traffic in dispute."""

    peer: str
    port: int
    size: int


@dataclass(frozen=True)
class TestResult:
    kind: str
    peer: str
    port: int
    trials: int
    suspicious: int  # baits not reported, or blocked slots with claimed traffic
    p_value: float
    failed: bool


@dataclass
class Interrogation:
    """One suspect's hearing: bait test first, then silence test if it passes."""

    device: str
    charges: list[Charge]
    started: float
    stage: str = BAIT
    results: list[TestResult] = field(default_factory=list)
    awaiting: int = 0

    @property
    def failures(self) -> list[TestResult]:
        return [r for r in self.results if r.failed]


def _typical(outcomes: list[Outcome]) -> tuple[int, int]:
    """The port most often in dispute, and a typical size on that port."""
    port = Counter(o.port for o in outcomes).most_common(1)[0][0]
    return port, int(median(o.size for o in outcomes if o.port == port))


def charges_against(
    device: str, contradictions: list[Contradiction], evidence: Evidence, config: EngineConfig
) -> list[Charge]:
    """Pick the disputed traffic to copy, strongest contradictions first.

    Connections this device stayed silent about are the best bait: if it is
    hiding something, that is the traffic it hides.
    """
    charges = []
    for c in [c for c in contradictions if device in c.pair][: config.max_charges]:
        peer = c.pair[0] if c.pair[1] == device else c.pair[1]
        disputed = [o for o in evidence.outcomes(c.pair) if o.silent]
        unmentioned = [o for o in disputed if o.silent == device]
        port, size = _typical(unmentioned or disputed)
        charges.append(Charge(peer, port, size))
    return charges


def requests_for(hearing: Interrogation, config: EngineConfig) -> list[ProbeRequest]:
    trials = config.bait_trials if hearing.stage == BAIT else config.silence_trials
    return [
        ProbeRequest(hearing.stage, hearing.device, c.peer, c.port, c.size, trials)
        for c in hearing.charges
    ]


def assess(reply: ProbeReply, charge_count: int, config: EngineConfig) -> TestResult:
    """Decide whether one test result is too bad to be an accident.

    The allowed error is split across charges, so a device with four charges is
    no more likely to be convicted by chance than a device with one.
    """
    if reply.request.kind == BAIT:
        suspicious = reply.trials - reply.reported
        innocent_rate = max(config.loss, config.pessimistic_loss)
    else:
        suspicious = reply.reported
        innocent_rate = config.stray_rate
    p_value = float(binom.sf(suspicious - 1, reply.trials, innocent_rate))
    return TestResult(
        kind=reply.request.kind,
        peer=reply.request.peer,
        port=reply.request.port,
        trials=reply.trials,
        suspicious=suspicious,
        p_value=p_value,
        failed=p_value < config.test_alpha / charge_count,
    )


def describe(result: TestResult) -> str:
    """Plain-language version of a test result, for the court record."""
    if result.kind == BAIT:
        return (
            f"left out {result.suspicious} of {result.trials} test connections that copied "
            f"its disputed traffic with {result.peer} (port {result.port})"
        )
    return (
        f"claimed traffic with {result.peer} in {result.suspicious} of {result.trials} "
        "moments when that link was blocked"
    )
