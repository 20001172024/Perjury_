"""Bait and silence tests on the live network.

Bait: the controller opens a real connection from the peer's address and notes the
port numbers. If the handshake completed, the suspect took part and should report it.
Silence: the controller drops the link's packets with iptables at the suspect's end.
"""

import random
import time
from dataclasses import dataclass, field

from engine.messages import BAIT, SILENCE, ProbeReply, ProbeRequest, pair_of
from live.cluster import Cluster

BAITS_PER_TICK = 4
# How long after the last bait a report may still arrive. Set well above the
# delays measured by live/measure.py.
REPORT_GRACE = 1.0
MAX_FAILED_BAITS = 24  # stop trying if the suspect can't be reached at all

Connection = tuple[str, int, str, int]  # starter, its port, target, target port


@dataclass
class LiveProbe:
    request: ProbeRequest
    sent: dict[int, Connection] = field(default_factory=dict)  # order id -> bait on its way
    delivered: set[Connection] = field(default_factory=set)
    failed: int = 0
    last_delivery: float = 0.0
    block_order: int | None = None
    blocked_since: float | None = None  # when iptables confirmed the block
    slots: int = 0
    claimed_slots: int = 0


class LiveProbes:
    def __init__(self, cluster: Cluster, seed: int):
        self.cluster = cluster
        self.rng = random.Random(seed)
        self.running: list[LiveProbe] = []
        self.baits: set[Connection] = set()  # every bait ever sent, to keep out of evidence
        self.reported: set[Connection] = set()  # baits the suspect admitted to
        self.isolated: set[str] = set()

    def start(self, request: ProbeRequest) -> None:
        probe = LiveProbe(request)
        if request.kind == SILENCE:
            probe.block_order = self.cluster.order_warden(
                request.device, "block", self.cluster.ips[request.peer])
        self.running.append(probe)

    def cancel(self, device: str) -> None:
        for probe in [p for p in self.running if p.request.device == device]:
            self._finish(probe)

    def _finish(self, probe: LiveProbe) -> None:
        self.running.remove(probe)
        if probe.block_order is not None:
            self.cluster.order_warden(probe.request.device, "unblock",
                                      self.cluster.ips[probe.request.peer])

    @property
    def blocked(self) -> set[tuple[str, str]]:
        return {pair_of(p.request.device, p.request.peer)
                for p in self.running if p.request.kind == SILENCE}

    def send_baits(self) -> None:
        """Called at the start of a tick. Waits while another test blocks the link:
        a bait that can't arrive says nothing about the suspect."""
        blocked = self.blocked
        for probe in self.running:
            request = probe.request
            if request.kind != BAIT or request.peer in self.isolated:
                continue
            if pair_of(request.device, request.peer) in blocked:
                continue
            missing = request.trials - len(probe.delivered) - len(probe.sent)
            for _ in range(min(BAITS_PER_TICK, missing)):
                self._send_bait(probe)

    def _send_bait(self, probe: LiveProbe) -> None:
        request = probe.request
        # Chosen from the range the kernel uses, so a bait looks like any connection.
        client_port = self.rng.randint(32768, 60999)
        bait = (request.peer, client_port, request.device, request.port)
        self.baits.add(bait)
        order = self.cluster.order_warden(request.peer, "bait",
                                          self.cluster.ips[request.device], request.port,
                                          client_port)
        probe.sent[order] = bait

    def hear_wardens(self) -> None:
        """Learn which baits really connected and which blocks are really in place."""
        for _, arrived, message in self.cluster.heard(self.cluster.from_wardens):
            for probe in self.running:
                if message["id"] in probe.sent:
                    bait = probe.sent.pop(message["id"])
                    if message["ok"]:
                        probe.delivered.add(bait)
                        probe.last_delivery = arrived
                    else:
                        probe.failed += 1
                elif message["id"] == probe.block_order and probe.blocked_since is None:
                    probe.blocked_since = arrived

    def is_bait(self, reporter: str, connection: Connection) -> bool:
        """Claims a report if it describes a bait, and remembers if the suspect sent it."""
        if connection not in self.baits:
            return False
        if reporter == connection[2]:
            self.reported.add(connection)
        return True

    def finished(self, claims: list[tuple[str, str, float]]) -> list[ProbeReply]:
        """Called at the end of a tick. `claims` are this tick's (reporter, peer, time)."""
        replies = []
        for probe in list(self.running):
            if probe.request.kind == BAIT:
                reply = self._bait_reply(probe)
            else:
                reply = self._silence_reply(probe, claims)
            if reply:
                self._finish(probe)
                replies.append(reply)
        return replies

    def _bait_reply(self, probe: LiveProbe) -> ProbeReply | None:
        complete = len(probe.delivered) >= probe.request.trials
        stuck = probe.failed >= MAX_FAILED_BAITS or probe.request.peer in self.isolated
        if probe.sent or not (complete or stuck):
            return None
        if time.time() - probe.last_delivery < REPORT_GRACE:
            return None
        # Only baits that truly connected count as trials.
        return ProbeReply(probe.request, len(probe.delivered),
                          len(probe.delivered & self.reported))

    def _silence_reply(self, probe: LiveProbe, claims: list) -> ProbeReply | None:
        since, request = probe.blocked_since, probe.request
        if since is None:
            return None
        # A report about a moment before the block is late, not a lie.
        probe.claimed_slots += any(
            reporter == request.device and peer == request.peer and when > since
            for reporter, peer, when in claims)
        probe.slots += 1
        if probe.slots < request.trials:
            return None
        return ProbeReply(request, probe.slots, probe.claimed_slots)
