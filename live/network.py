"""Drop-in replacement for `sim.network.Network`, made of real containers.

`step()` and `obey()` mean the same as in the simulator, but `step()` takes real
time. This side knows who is hacked; the detector gets only records and test counts.
"""

import time
from collections import defaultdict

import numpy as np

from engine.messages import IN, Orders, ProbeReply, Record
from live.cluster import Cluster
from live.config import DEVICES, LiveConfig
from live.probes import Connection, LiveProbes
from sim.attackers import COLLUDE, HIDE, INVENT, MALICIOUS_PORTS, Attacker
from sim.decoy import Decoy
from sim.network import Network
from sim.topology import Link

PORTS = {"Server-1": 443, "Server-2": 445, "Server-3": 8883}
FILE_SHARING, DATABASE = 5000, 5432
ATTACK, NORMAL = "attack", "normal"


def build_links(rng: np.random.Generator) -> list[Link]:
    """A small office: the same kinds of peers and rates as the simulated one."""
    routes = [(f"Laptop-{i}", server, PORTS[server])
              for i in (1, 2, 3) for server in ("Server-1", "Server-2")]
    routes += [
        ("Camera-1", "Server-3", PORTS["Server-3"]), ("Camera-1", "Server-2", PORTS["Server-2"]),
        ("Sensor-1", "Server-3", PORTS["Server-3"]),
        ("Server-1", "Server-3", DATABASE), ("Server-2", "Server-1", DATABASE),
        ("Laptop-1", "Laptop-2", FILE_SHARING),
    ]
    return [Link(a, b, port, rate=float(rng.uniform(0.3, 0.9)), size=0) for a, b, port in routes]


class LiveNetwork(Network):
    """Inherits how attacks are set up (`compromise`, spreading). Traffic is real."""

    def __init__(self, config: LiveConfig, devices: list[str] = DEVICES):
        # Deliberately no super().__init__(): nothing here is simulated.
        self.config = config
        self.rng = np.random.default_rng(config.seed)
        self.devices = list(devices)
        self.links = build_links(self.rng)
        self.attackers: dict[str, Attacker] = {}
        self.real_hits: dict[str, set[str]] = {}
        self.decoy = Decoy()
        self.tick = 0
        self.truth: list[dict] = []  # real connections made, for measurement only
        self.seen: dict[str, set[Connection]] = defaultdict(set)  # what each device reported
        self.delays: list[float] = []  # seconds from handshake to report arriving
        self.escaped: list[tuple[Connection, float]] = []  # guilty devices' connections seen by others
        self._isolated_at: dict[str, float] = {}
        ports = sorted({*PORTS.values(), FILE_SHARING, DATABASE, *MALICIOUS_PORTS})
        self.cluster = Cluster(self.devices, ports, config.seed)
        self.probes = LiveProbes(self.cluster, config.seed)
        self.started = time.time()

    @property
    def now(self) -> float:
        """Real seconds since the start. Record times use the same zero."""
        return time.time() - self.started

    # --- running time forward ------------------------------------------------------

    def step(self) -> tuple[list[Record], list[ProbeReply]]:
        """Let one real tick pass. Returns what devices reported and finished tests."""
        self.tick += 1
        self.probes.send_baits()
        plan: dict[str, dict] = {d: {"connect": [], "invent": []} for d in self.devices}
        self._plan_normal_traffic(plan)
        for attacker in self.attackers.values():
            self._plan_attack(attacker, plan[attacker.device])
        for device, orders in plan.items():
            if any(orders.values()):
                self.cluster.agents[device].send(orders)
        self._wait_for_tick_end()
        self.probes.hear_wardens()
        records = self._collect_reports()
        claims = [(r.reporter, r.peer, r.time + self.started) for r in records]
        return records, self.probes.finished(claims)

    def _wait_for_tick_end(self) -> None:
        time.sleep(max(0.0, self.tick * self.config.tick_seconds - self.now))

    def _delays(self, count: int) -> list[float]:
        return self.rng.uniform(0, self.config.tick_seconds, count).tolist()

    def _plan_normal_traffic(self, plan: dict) -> None:
        for link in self.links:
            for delay in self._delays(int(self.rng.poisson(link.rate))):
                plan[link.source]["connect"].append(
                    [self.cluster.ips[link.target], link.port, delay, NORMAL])
        if self.rng.random() < self.config.errand_rate:
            source, target = str(self.rng.choice(self.devices)), str(self.rng.choice(list(PORTS)))
            if source != target:
                plan[source]["connect"].append(
                    [self.cluster.ips[target], PORTS[target], 0.0, NORMAL])

    def _plan_attack(self, attacker: Attacker, orders: dict) -> None:
        """The 'attack' is a bare connection to an unusual port. Nothing is sent."""
        age = self.tick - attacker.started_tick
        if age % self.config.spread_every == 0 and len(attacker.targets) < self.config.max_targets:
            self._spread(attacker, set(self.attackers))
            self._brief(attacker)
        partners = sorted(attacker.partners) if COLLUDE in attacker.behaviours else []
        for target in attacker.targets + partners:
            for delay in self._delays(int(self.rng.poisson(self.config.attack_rate))):
                orders["connect"].append(
                    [self.cluster.ips[target], attacker.port, delay, ATTACK])
        if attacker.device in self.decoy.cells:
            return
        for victim in attacker.victims:
            rate = self.config.invent_rate * self.config.lie_share
            for delay in self._delays(int(self.rng.poisson(rate))):
                orders["invent"].append([self.cluster.ips[victim], attacker.port, delay])

    def compromise(self, devices: list[str], behaviours: set[str],
                   victims: list[str] | None = None) -> None:
        super().compromise(devices, behaviours, victims)
        for device in devices:
            self._brief(self.attackers[device])

    def _brief(self, attacker: Attacker) -> None:
        """Tell a hacked container which of its own records to leave out."""
        hidden = [[self.cluster.ips[t], attacker.port] for t in attacker.targets
                  if HIDE in attacker.behaviours]
        if COLLUDE in attacker.behaviours:
            hidden += [[self.cluster.ips[p], port]
                       for p in attacker.partners for port in MALICIOUS_PORTS]
        self.cluster.agents[attacker.device].send(
            {"tamper": {"hidden": hidden, "lie_share": self.config.lie_share}})

    # --- hearing from the containers -------------------------------------------------

    def _collect_reports(self) -> list[Record]:
        records = []
        for device, arrived, message in self.cluster.heard(self.cluster.from_agents):
            if message["kind"] == "truth":
                self._note_truth(device, message)
            elif message["kind"] == "record":
                record = self._read_report(device, arrived, message)
                if record:
                    records.append(record)
        return records

    def _read_report(self, device: str, arrived: float, report: dict) -> Record | None:
        peer = self.cluster.names.get(report["peer"])
        if peer is None:
            return None  # an address that is not one of ours, such as the bridge
        ends = (device, peer) if report["direction"] != IN else (peer, device)
        connection = (ends[0], report["client_port"], ends[1], report["port"])
        self.delays.append(arrived - report["time"])
        if self.probes.is_bait(device, connection):
            return None
        self.seen[device].add(connection)
        left = self._isolated_at.get(peer)
        if left is not None and report["time"] > left:
            self.escaped.append((connection, round(report["time"] - left, 2)))
        # tcpdump sees the handshake, not the payload, so size is unknown.
        return Record(device, peer, report["direction"], report["port"], 0,
                      report["time"] - self.started)

    def _note_truth(self, device: str, result: dict) -> None:
        target = self.cluster.names[result["ip"]]
        if result["ok"]:
            self.truth.append({
                "connection": (device, result["client_port"], target, result["port"]),
                "time": result["time"], "contained": device in self._isolated_at})
        if result["tag"] == ATTACK and result["ok"]:
            if device in self._isolated_at:
                self.decoy.cells[device].absorb(target, 1)
            elif target not in self._isolated_at:
                self.real_hits[device].add(target)

    # --- obeying the detector ----------------------------------------------------------

    def obey(self, orders: Orders) -> None:
        for device in orders.cancel_tests:
            self.probes.cancel(device)
        for request in orders.probes:
            self.probes.start(request)
        for device, reason in orders.quarantine:
            self._quarantine(device, reason)

    def _quarantine(self, device: str, reason: str) -> None:
        self.probes.cancel(device)
        self.probes.isolated.add(device)
        self.cluster.order_warden(device, "isolate", self.cluster.ips[device])
        self.decoy.admit(device, reason, self.peers_of(device),
                         self.real_hits.get(device, set()), self.tick)
        # Connections already under way may finish; allow a moment before judging leaks.
        self._isolated_at[device] = time.time() + self.config.tick_seconds

    def release(self, device: str) -> None:
        if device in self.decoy.cells:
            self.cluster.order_warden(device, "release", self.cluster.ips[device])
            self.probes.isolated.discard(device)
            self._isolated_at.pop(device)
            self.decoy.release(device)

    def close(self) -> None:
        self.cluster.close()

    def __enter__(self) -> "LiveNetwork":
        return self

    def __exit__(self, *_) -> None:
        self.close()
