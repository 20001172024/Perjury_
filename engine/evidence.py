"""Turn two-sided testimony into contradictions.

Every connection should be described twice, once by each end. This module pairs
the descriptions up, counts what is left over, and decides which links have more
leftovers than lost logs can explain.
"""

from collections import Counter, defaultdict, deque
from dataclasses import dataclass
from typing import NamedTuple

import numpy as np
from scipy.stats import binom

from engine.config import EngineConfig
from engine.messages import OUT, Record, pair_of


class Outcome(NamedTuple):
    """One connection after matching. `silent` is the end that never mentioned it."""

    time: float
    port: int
    size: int
    silent: str | None


@dataclass(frozen=True)
class Contradiction:
    """A link whose two ends disagree more than lost logs can explain."""

    pair: tuple[str, str]
    total: int
    mismatched: int
    silent: dict[str, int]  # how many connections each end failed to mention
    p_value: float


def expected_mismatch_rate(loss: float) -> float:
    """Chance that a connection seen by at least one end is seen by only one.

    Connections lost at both ends are invisible, so we condition on being seen.
    """
    if loss <= 0:
        return 0.0
    return 2 * loss * (1 - loss) / (1 - loss**2)


def benjamini_hochberg(p_values: np.ndarray, level: float) -> np.ndarray:
    """Which tests stay significant when we ran many at once.

    Testing 70 links at 1% each would raise false alarms constantly. This keeps
    the expected share of false alarms among the flagged links below `level`.
    """
    count = len(p_values)
    if count == 0:
        return np.zeros(0, dtype=bool)
    order = np.argsort(p_values)
    passes = p_values[order] <= level * np.arange(1, count + 1) / count
    keep = np.zeros(count, dtype=bool)
    if passes.any():
        keep[order[: np.nonzero(passes)[0][-1] + 1]] = True
    return keep


def match_records(
    started: list[Record], received: list[Record], tolerance: float, settled_before: float
) -> tuple[list[Record], list[Record], list[Record], list[Record], list[Record]]:
    """Pair the two ends' records one-to-one, earliest first.

    Taking the earliest compatible pair is enough to match as many as possible
    when both lists are sorted by time. One record is never used twice, so a
    single honest log cannot vouch for two connections.

    Returns (matched, lonely_started, lonely_received, wait_started, wait_received).
    Unmatched records newer than `settled_before` wait: their partner may be late.
    """
    started, received = sorted(started, key=_time), sorted(received, key=_time)
    matched, lonely_s, lonely_r, wait_s, wait_r = [], [], [], [], []

    def set_aside(record: Record, lonely: list, wait: list) -> None:
        (lonely if record.time < settled_before else wait).append(record)

    i = j = 0
    while i < len(started) and j < len(received):
        gap = started[i].time - received[j].time
        if abs(gap) <= tolerance:
            matched.append(started[i])
            i, j = i + 1, j + 1
        elif gap < 0:
            set_aside(started[i], lonely_s, wait_s)
            i += 1
        else:
            set_aside(received[j], lonely_r, wait_r)
            j += 1
    for record in started[i:]:
        set_aside(record, lonely_s, wait_s)
    for record in received[j:]:
        set_aside(record, lonely_r, wait_r)
    return matched, lonely_s, lonely_r, wait_s, wait_r


def _time(record: Record) -> float:
    return record.time


class Evidence:
    """Rolling memory of what every pair of devices said about each other."""

    def __init__(self, config: EngineConfig):
        self.config = config
        self._waiting: dict[tuple[str, str, int], tuple[list, list]] = {}
        self._history: dict[tuple[str, str], deque[Outcome]] = defaultdict(deque)
        self._mismatches: Counter = Counter()  # running count per pair within the window
        self._excluded: set[str] = set()

    def ingest(self, records: list[Record], now: float) -> None:
        for record in records:
            if record.reporter in self._excluded or record.peer in self._excluded:
                continue
            if record.direction == OUT:
                key, side = (record.reporter, record.peer, record.port), 0
            else:
                key, side = (record.peer, record.reporter, record.port), 1
            self._waiting.setdefault(key, ([], []))[side].append(record)
        self._settle(now)
        self._forget_old(now)

    def _settle(self, now: float) -> None:
        """Match what we can and call the rest mismatches once their time is up."""
        tolerance = self.config.match_tolerance
        for key in list(self._waiting):
            starter, receiver, port = key
            matched, lonely_s, lonely_r, wait_s, wait_r = match_records(
                *self._waiting[key], tolerance, settled_before=now - 2 * tolerance
            )
            history = self._history[pair_of(starter, receiver)]
            history.extend(Outcome(r.time, port, r.size, None) for r in matched)
            history.extend(Outcome(r.time, port, r.size, receiver) for r in lonely_s)
            history.extend(Outcome(r.time, port, r.size, starter) for r in lonely_r)
            self._mismatches[pair_of(starter, receiver)] += len(lonely_s) + len(lonely_r)
            if wait_s or wait_r:
                self._waiting[key] = (wait_s, wait_r)
            else:
                del self._waiting[key]

    def _forget_old(self, now: float) -> None:
        cutoff = now - self.config.window
        for pair in list(self._history):
            history = self._history[pair]
            while history and history[0].time < cutoff:
                self._mismatches[pair] -= history.popleft().silent is not None
            if not history:
                del self._history[pair]
                del self._mismatches[pair]

    def forget_device(self, device: str) -> None:
        """Drop testimony by and about a device, so old lies are not judged twice."""
        for pair in [p for p in self._history if device in p]:
            del self._history[pair]
            del self._mismatches[pair]
        for key in [k for k in self._waiting if device in k[:2]]:
            del self._waiting[key]

    def exclude(self, device: str) -> None:
        self.forget_device(device)
        self._excluded.add(device)

    def include(self, device: str) -> None:
        self._excluded.discard(device)

    def outcomes(self, pair: tuple[str, str]) -> list[Outcome]:
        return list(self._history.get(pair, ()))

    def pairs(self) -> list[tuple[str, str]]:
        return sorted(self._history)

    def pairs_with(self, device: str) -> list[tuple[str, str]]:
        return sorted(pair for pair in self._history if device in pair)

    def testimony(self, pair: tuple[str, str]) -> dict:
        """Both sides' connection counts for one link, as shown in the case file."""
        silent = Counter(o.silent for o in self._history.get(pair, ()))
        both = silent.pop(None, 0)
        a, b = pair
        return {
            "agreed": both,
            "said": {a: both + silent[b], b: both + silent[a]},
            "silent": {a: silent[a], b: silent[b]},
        }

    def devices_with_any_mismatch(self) -> set[str]:
        """Used only by the naive baseline in the evaluation."""
        return {
            device
            for pair, missing in self._mismatches.items()
            if missing
            for device in pair
        }

    def contradictions(self) -> list[Contradiction]:
        """Links where the mismatch count is too high to blame on lost logs."""
        pairs = list(self._history)
        if not pairs:
            return []
        totals = np.array([len(self._history[p]) for p in pairs])
        missing = np.array([self._mismatches[p] for p in pairs])
        # One-sided test: P(at least this many mismatches | honest network).
        p_values = binom.sf(missing - 1, totals, expected_mismatch_rate(self.config.loss))
        flagged = benjamini_hochberg(p_values, self.config.contradiction_fdr) & (missing > 0)
        found = []
        for i in np.nonzero(flagged)[0]:
            silent = Counter(o.silent for o in self._history[pairs[i]] if o.silent)
            found.append(
                Contradiction(
                    pair=pairs[i],
                    total=int(totals[i]),
                    mismatched=int(missing[i]),
                    silent={d: silent[d] for d in pairs[i]},
                    p_value=float(p_values[i]),
                )
            )
        return sorted(found, key=lambda c: (c.p_value, c.pair))
