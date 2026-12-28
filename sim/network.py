"""The simulated network. This side knows the truth; it hands out only reports."""

from collections import Counter

import numpy as np

from engine.messages import IN, OUT, Orders, ProbeReply, Record, pair_of
from sim.attackers import COLLUDE, INVENT, MALICIOUS_PORTS, Attacker, next_target
from sim.config import SimConfig
from sim.decoy import Decoy
from sim.probes import ProbeRunner, inventions_allowed
from sim.topology import SEGMENTS, SERVICE_PORTS, build_links


class Network:
    def __init__(self, config: SimConfig):
        self.config = config
        self.rng = np.random.default_rng(config.seed)
        self.devices = list(SEGMENTS)
        self.links = build_links(self.rng)
        self._rates = np.array([link.rate for link in self.links])
        offsets = self.rng.uniform(-config.clock_offset, config.clock_offset, len(self.devices))
        self._clock = dict(zip(self.devices, offsets.tolist()))
        # Tests get their own random stream so that testing never changes the traffic.
        self.probes = ProbeRunner(config.loss, config.probe_awareness, config.lie_share,
                                  np.random.default_rng([config.seed, 1]))
        self.attackers: dict[str, Attacker] = {}
        self.decoy = Decoy()
        self.tick = 0
        self.traffic: Counter = Counter()  # real connections per link this tick
        self.real_hits: dict[str, set[str]] = {}  # attacker -> real devices it touched

    @property
    def now(self) -> float:
        return self.tick * self.config.tick_seconds

    # --- setting up an attack ----------------------------------------------------

    def compromise(self, devices: list[str], behaviours: set[str],
                   victims: list[str] | None = None) -> None:
        """Turn devices into a coordinated group of attackers, starting now."""
        group = set(devices) | set(self.attackers)
        for device in devices:
            attacker = Attacker(
                device=device,
                behaviours=frozenset(behaviours),
                port=int(self.rng.choice(MALICIOUS_PORTS)),
                partners=frozenset(set(devices) - {device}),
                started_tick=self.tick,
            )
            self.attackers[device] = attacker
            self.real_hits[device] = set()
            for _ in range(2):
                self._spread(attacker, group)
        if INVENT in behaviours:
            # Framing works best when everyone accuses the same device.
            framed = victims or [str(self.rng.choice([d for d in self.devices if d not in group]))]
            for device in devices:
                self.attackers[device].victims = list(framed)

    def peers_of(self, device: str) -> set[str]:
        return {link.target if link.source == device else link.source
                for link in self.links if device in (link.source, link.target)}

    def _spread(self, attacker: Attacker, compromised: set[str]) -> None:
        target = next_target(attacker, self.peers_of(attacker.device), self.devices,
                             compromised, self.rng)
        if target:
            attacker.targets.append(target)

    # --- running time forward ----------------------------------------------------

    def step(self) -> tuple[list[Record], list[ProbeReply]]:
        """Advance one tick. Returns only what devices reported and test outcomes."""
        self.tick += 1
        self.traffic.clear()
        blocked = self.probes.blocked
        records: list[Record] = []
        self._normal_traffic(records, blocked)
        for attacker in self.attackers.values():
            self._attack(attacker, records, blocked)
        claims = {(r.reporter, r.peer) for r in records}
        replies = self.probes.advance(self.attackers, claims)
        return records, replies

    def _normal_traffic(self, records: list[Record], blocked: set) -> None:
        counts = self.rng.poisson(self._rates)
        for index in np.nonzero(counts)[0]:
            link = self.links[index]
            self._connect(link.source, link.target, link.port, link.size, int(counts[index]),
                          records, blocked)
        if self.rng.random() < self.config.errand_rate:
            source = str(self.rng.choice(self.devices))
            target = str(self.rng.choice(list(SERVICE_PORTS)))
            if source != target:
                self._connect(source, target, SERVICE_PORTS[target], 2000, 1, records, blocked)

    def _connect(self, source: str, target: str, port: int, size: int, count: int,
                 records: list[Record], blocked: set) -> None:
        """Make real connections and let each end write (or not write) its record."""
        # Draw randomness first, so quarantine and blocking leave other traffic unchanged.
        start = self.now - self.config.tick_seconds
        times = (start + self.rng.uniform(0, self.config.tick_seconds, count)).tolist()
        sizes = (size * self.rng.uniform(0.7, 1.3, count)).astype(int).tolist()
        lost = (self.rng.random((count, 2)) < self.config.loss).tolist()
        covered = (self.rng.random((count, 2)) < self.config.lie_share).tolist()
        jitter = self.rng.normal(0, self.config.clock_jitter, (count, 2)).tolist()
        if source in self.decoy.cells or target in self.decoy.cells:
            return  # a guilty device can no longer reach, or be reached by, real devices
        if pair_of(source, target) in blocked:
            return
        self.traffic[pair_of(source, target)] += count
        for reporter, peer, direction, end in ((source, target, OUT, 0), (target, source, IN, 1)):
            attacker = self.attackers.get(reporter)
            hiding = attacker is not None and attacker.hides(peer, port)
            offset = self._clock[reporter]
            records.extend(
                Record(reporter, peer, direction, port, sizes[i],
                       times[i] + offset + jitter[i][end])
                for i in range(count) if not lost[i][end] and not (hiding and covered[i][end])
            )

    def _attack(self, attacker: Attacker, records: list[Record], blocked: set) -> None:
        age = self.tick - attacker.started_tick
        if age % self.config.spread_every == 0 and len(attacker.targets) < self.config.max_targets:
            self._spread(attacker, set(self.attackers))
        partners = sorted(attacker.partners) if COLLUDE in attacker.behaviours else []
        cell = self.decoy.cells.get(attacker.device)
        for target in attacker.targets + partners:
            count = int(self.rng.poisson(self.config.attack_rate))
            if not count:
                continue
            if cell:
                cell.absorb(target, count)
            elif target not in self.decoy.cells and pair_of(attacker.device, target) not in blocked:
                self.real_hits[attacker.device].add(target)
            self._connect(attacker.device, target, attacker.port, 30_000, count, records, blocked)
        for victim in attacker.victims:
            self._invent(attacker, victim, records, quarantined=cell is not None)

    def _invent(self, attacker: Attacker, victim: str, records: list[Record],
                quarantined: bool) -> None:
        """Claim the victim connected to us when it did not."""
        count = int(self.rng.poisson(self.config.invent_rate * self.config.lie_share))
        times = self.rng.uniform(0, self.config.tick_seconds, count).tolist()
        if quarantined or not inventions_allowed(attacker, victim, self.probes):
            return
        start = self.now - self.config.tick_seconds
        records.extend(Record(attacker.device, victim, IN, attacker.port, 30_000, start + t)
                       for t in times)

    # --- obeying the detector ------------------------------------------------------

    def obey(self, orders: Orders) -> None:
        for device in orders.cancel_tests:
            self.probes.cancel(device)
        for request in orders.probes:
            self.probes.start(request)
        for device, reason in orders.quarantine:
            self.probes.cancel(device)
            self.decoy.admit(device, reason, self.peers_of(device),
                             self.real_hits.get(device, set()), self.tick)

    def release(self, device: str) -> None:
        self.decoy.release(device)
