"""The live network. Tests needing Docker run only with PERJURY_LIVE=1."""

import os
import subprocess
import time
from dataclasses import asdict

import pytest

from engine.config import EngineConfig
from engine.messages import SILENCE, ProbeRequest
from live.config import TIMING_FIELDS, live_engine
from live.device.agent import Handshakes, Tamper, parse
from live.probes import LiveProbe, LiveProbes

needs_docker = pytest.mark.skipif(os.environ.get("PERJURY_LIVE") != "1",
                                  reason="set PERJURY_LIVE=1 to start real containers")
LINE = ("1798531033.957066 IP 172.18.0.2.443 > 172.18.0.3.36262: Flags [S.], seq 1, ack 2, "
        "win 65160, length 0")


def test_both_ends_read_the_same_handshake():
    server, client = parse(LINE, "172.18.0.2"), parse(LINE, "172.18.0.3")
    assert (server["direction"], server["peer"]) == ("in", "172.18.0.3")
    assert (client["direction"], client["peer"]) == ("out", "172.18.0.2")
    for shared in ("time", "port", "client_port"):
        assert server[shared] == client[shared]


def test_a_resent_handshake_is_reported_once():
    handshakes = Handshakes()
    record = parse(LINE, "172.18.0.2")
    assert handshakes.is_new(record)
    for later in (1, 7, 15, 31):
        assert not handshakes.is_new({**record, "time": record["time"] + later})
    assert handshakes.is_new({**record, "time": record["time"] + 32, "sequence": 9})


def test_other_lines_are_ignored():
    assert parse(LINE.replace("[S.]", "[.]"), "172.18.0.2") is None
    assert parse(LINE, "172.18.0.9") is None
    assert parse("listening on eth0", "172.18.0.2") is None


def test_hiding_touches_only_the_chosen_peer_and_port():
    tamper = Tamper()
    record = parse(LINE, "172.18.0.2")
    assert tamper.allows(record)
    tamper.update([["172.18.0.3", 443]], lie_share=1.0)
    assert not tamper.allows(record)
    assert tamper.allows({**record, "port": 22})
    assert tamper.allows({**record, "peer": "172.18.0.7"})


def test_only_timing_settings_differ_from_the_simulated_detector():
    base, live = asdict(EngineConfig()), asdict(live_engine())
    assert {name for name in base if base[name] != live[name]} == set(TIMING_FIELDS)


def test_a_report_from_before_the_block_is_not_a_lie():
    probe = LiveProbe(ProbeRequest(SILENCE, "A", "B", 23, 0, trials=2), blocked_since=100.0)
    probes = LiveProbes.__new__(LiveProbes)
    assert probes._silence_reply(probe, [("A", "B", 99.9)]) is None
    assert probes._silence_reply(probe, [("A", "B", 100.2), ("C", "B", 100.2)]).reported == 1


@pytest.fixture(scope="module")
def cluster():
    from live.cluster import Cluster, build_image

    build_image()
    running = Cluster(["Laptop-1", "Server-1"], [443])
    yield running
    running.close()


def inside(cluster, device, *command):
    return subprocess.run(["docker", "exec", cluster._container(device), *command],
                          capture_output=True, text=True, timeout=20)


def wait_for_warden(cluster, order):
    for _ in range(50):
        time.sleep(0.1)
        for _, _, message in cluster.heard(cluster.from_wardens):
            if message["id"] == order:
                return message["ok"]
    raise AssertionError("the warden did not answer")


def can_reach(cluster, address, port):
    code = f"import socket; socket.create_connection(('{address}', {port}), 1)"
    return inside(cluster, "Laptop-1", "python3", "-c", code).returncode == 0


@needs_docker
def test_containers_cannot_leave_the_isolated_network(cluster):
    assert can_reach(cluster, cluster.ips["Server-1"], 443)
    assert not can_reach(cluster, "1.1.1.1", 443)
    assert not can_reach(cluster, "8.8.8.8", 53)


@needs_docker
def test_a_device_cannot_touch_the_firewall(cluster):
    assert inside(cluster, "Laptop-1", "iptables", "-L").returncode != 0


@needs_docker
def test_block_then_unblock(cluster):
    server = cluster.ips["Server-1"]
    assert wait_for_warden(cluster, cluster.order_warden("Laptop-1", "block", server))
    assert not can_reach(cluster, server, 443)
    assert not wait_for_warden(
        cluster, cluster.order_warden("Laptop-1", "bait", server, 443, 40001))
    assert wait_for_warden(cluster, cluster.order_warden("Laptop-1", "unblock", server))
    assert can_reach(cluster, server, 443)


@needs_docker
def test_the_decoy_answers_but_nothing_reaches_the_real_device(cluster):
    server, own = cluster.ips["Server-1"], cluster.ips["Laptop-1"]
    assert wait_for_warden(cluster, cluster.order_warden("Laptop-1", "isolate", own))
    cluster.heard(cluster.from_agents)
    assert can_reach(cluster, server, 443), "the attacker should still see success"
    time.sleep(0.5)
    assert not [m for m in cluster.heard(cluster.from_agents) if m[2]["kind"] == "record"]
    assert wait_for_warden(cluster, cluster.order_warden("Laptop-1", "release", own))
    assert can_reach(cluster, server, 443)
    time.sleep(0.5)
    assert len([m for m in cluster.heard(cluster.from_agents) if m[2]["kind"] == "record"]) == 2
