"""A weak second opinion for attackers who never touch their logs.

Such devices create no contradictions, so the main verdict cannot see them. This
module asks a different question: is this device behaving oddly for its kind? Odd
is not guilty, so the only outcome is a label asking a human to look.
"""

from collections import Counter, defaultdict, deque
from statistics import median

from engine.config import EngineConfig
from engine.messages import OUT, Record

FEATURES = ("peers contacted", "new peers", "unusual ports")
SMALLEST_SPREAD = 0.5  # stops a group of identical devices making 1 look extreme


def robust_scores(values: dict[str, float]) -> dict[str, float]:
    """Distance from the median, in units of typical spread.

    Mean and standard deviation would be dragged towards the attacker; the median
    and the median absolute deviation (MAD) barely move. 0.6745 rescales MAD to
    match a standard deviation on normal data.
    """
    centre = median(values.values())
    spread = max(median(abs(v - centre) for v in values.values()), SMALLEST_SPREAD)
    return {name: 0.6745 * (v - centre) / spread for name, v in values.items()}


def _take_one(counts: Counter, key: tuple) -> None:
    counts[key] -= 1
    if not counts[key]:
        del counts[key]


class Fallback:
    """Watches who each device says it connects to.

    Only a device's own reports count. Quiet attackers log honestly, so that is
    enough to see them, and nobody can make a neighbour look odd by inventing traffic.
    """

    def __init__(self, segments: dict[str, str], config: EngineConfig):
        self.segments = segments
        self.config = config
        self._known_peers: dict[str, set[str]] = defaultdict(set)
        self._known_ports: dict[str, set[int]] = defaultdict(set)
        self._recent: deque[tuple[float, str, str, int]] = deque()
        # Running counts for the window, so each step only touches what changed.
        self._peer_count: Counter = Counter()  # (starter, target)
        self._port_count: Counter = Counter()  # (starter, port)

    def ingest(self, records: list[Record], now: float) -> None:
        for r in records:
            if r.direction != OUT:
                continue
            starter, target = r.reporter, r.peer
            self._recent.append((r.time, starter, target, r.port))
            self._peer_count[starter, target] += 1
            self._port_count[starter, r.port] += 1
            if now <= self.config.learning_period:
                self._known_peers[starter].add(target)
                self._known_ports[starter].add(r.port)
        while self._recent and self._recent[0][0] < now - self.config.window:
            _, starter, target, port = self._recent.popleft()
            _take_one(self._peer_count, (starter, target))
            _take_one(self._port_count, (starter, port))

    def features(self) -> dict[str, dict[str, float]]:
        peers, ports = defaultdict(set), defaultdict(set)
        for starter, target in self._peer_count:
            peers[starter].add(target)
        for starter, port in self._port_count:
            ports[starter].add(port)
        return {
            d: {
                "peers contacted": len(peers[d]),
                "new peers": len(peers[d] - self._known_peers[d]),
                "unusual ports": len(ports[d] - self._known_ports[d]),
            }
            for d in self.segments
        }

    def suspicious(self, now: float) -> dict[str, str]:
        """Devices far outside the norm for their segment, with the reason."""
        if now <= self.config.learning_period:
            return {}
        features, flagged = self.features(), {}
        for segment in sorted(set(self.segments.values())):
            members = [d for d, s in self.segments.items() if s == segment]
            for feature in FEATURES:
                scores = robust_scores({d: features[d][feature] for d in members})
                for device, score in scores.items():
                    if score > self.config.outlier_score and device not in flagged:
                        count = int(features[device][feature])
                        flagged[device] = f"{feature}: {count}, far above other {segment} devices"
        return flagged
