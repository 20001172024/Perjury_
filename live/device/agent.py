"""Runs inside each container: makes connections, watches them, reports them.

Talks to the controller in JSON lines over stdin and stdout, never over the
network, so control messages can't appear in the evidence. Standard library only.

A hacked device differs in exactly one place: `Tamper`, which edits its report.
"""

import json
import random
import re
import socket
import subprocess
import sys
import threading
import time

CONNECT_TIMEOUT = 0.4
# Only the second packet of a handshake is needed: it leaves the target and reaches
# the starter, so each end sees it once, and it proves that both took part.
HANDSHAKE = "tcp[tcpflags] & (tcp-syn|tcp-ack) == (tcp-syn|tcp-ack)"
LINE = re.compile(r"^(\d+\.\d+) IP (\d+\.\d+\.\d+\.\d+)\.(\d+) > (\d+\.\d+\.\d+\.\d+)\.(\d+): "
                  r"Flags \[S\.\], seq (\d+)")

_out = threading.Lock()


def say(message: dict) -> None:
    with _out:
        sys.stdout.write(json.dumps(message) + "\n")
        sys.stdout.flush()


def parse(line: str, own_ip: str) -> dict | None:
    """One tcpdump line, seen from this device. `client_port` identifies the connection."""
    found = LINE.match(line)
    if not found:
        return None
    seen, target, port, starter, client_port, sequence = found.groups()
    if own_ip not in (target, starter):
        return None
    started_here = starter == own_ip
    return {"time": float(seen), "peer": target if started_here else starter,
            "direction": "out" if started_here else "in", "port": int(port),
            "client_port": int(client_port), "sequence": int(sequence)}


class Handshakes:
    """Recognises a handshake packet that was sent again.

    If a block cuts a handshake in half, the target resends its reply for up to a
    minute. Counted as new, those would look like connections on a blocked link.
    A resend repeats the sequence number, which a new connection would not.
    """

    MEMORY = 120.0  # seconds, longer than Linux keeps resending

    def __init__(self):
        self.seen: dict[tuple, float] = {}

    def is_new(self, record: dict) -> bool:
        key = (record["peer"], record["port"], record["client_port"], record["sequence"])
        if key in self.seen:
            return False
        self.seen[key] = record["time"]
        while next(iter(self.seen.values())) < record["time"] - self.MEMORY:
            del self.seen[next(iter(self.seen))]  # oldest first
        return True


class Tamper:
    """What a hacked device does to its own report. An honest device has no rules."""

    def __init__(self, seed: int = 0):
        self.rng = random.Random(seed)
        self.hidden: set[tuple[str, int]] = set()  # (peer, port) it stays silent about
        self.lie_share = 1.0

    def update(self, hidden: list, lie_share: float) -> None:
        self.hidden = {(peer, port) for peer, port in hidden}
        self.lie_share = lie_share

    def allows(self, record: dict) -> bool:
        if (record["peer"], record["port"]) not in self.hidden:
            return True
        return self.rng.random() >= self.lie_share

    def invent(self, peer: str, port: int, when: float) -> dict:
        """A record of a connection from `peer` that never happened."""
        return {"time": when, "peer": peer, "direction": "in", "port": port,
                "client_port": self.rng.randint(32768, 60999)}


def listen(port: int) -> None:
    server = socket.create_server(("", port), backlog=128)
    while True:
        connection, _ = server.accept()
        connection.close()


def capture(own_ip: str, tamper: Tamper) -> None:
    """Watch the wire and report each handshake once, unless tampering drops it."""
    process = subprocess.Popen(
        ["tcpdump", "-i", "eth0", "-nn", "-tt", "-l", "--immediate-mode", HANDSHAKE],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    said = ""
    for line in process.stderr:
        said += line
        if "listening on" in line:
            break
    else:
        say({"kind": "error", "text": said})
        return
    say({"kind": "ready"})
    handshakes = Handshakes()
    for line in process.stdout:
        record = parse(line, own_ip)
        if record is None or not handshakes.is_new(record):
            continue
        if tamper.allows(record):
            say({"kind": "record", **record})
    say({"kind": "error", "text": "tcpdump stopped"})


def connect(ip: str, port: int, delay: float, tag: str) -> None:
    """Open one real connection. The result is ground truth for the experimenter only."""
    time.sleep(delay)
    client_port = 0
    with socket.socket() as connection:
        connection.settimeout(CONNECT_TIMEOUT)
        try:
            connection.connect((ip, port))
            client_port = connection.getsockname()[1]
        except OSError:
            pass
    say({"kind": "truth", "ip": ip, "port": port, "client_port": client_port,
         "ok": client_port > 0, "tag": tag, "time": time.time()})


def report_invention(tamper: Tamper, peer: str, port: int, delay: float) -> None:
    time.sleep(delay)
    say({"kind": "record", **tamper.invent(peer, port, time.time())})


def main() -> None:
    setup = json.loads(sys.stdin.readline())
    tamper = Tamper(setup["seed"])
    for port in setup["ports"]:
        threading.Thread(target=listen, args=(port,), daemon=True).start()
    threading.Thread(target=capture, args=(setup["ip"], tamper), daemon=True).start()
    for line in sys.stdin:  # ends when the controller goes away, which stops the container
        order = json.loads(line)
        for ip, port, delay, tag in order.get("connect", []):
            threading.Thread(target=connect, args=(ip, port, delay, tag), daemon=True).start()
        if "tamper" in order:
            tamper.update(**order["tamper"])
        for peer, port, delay in order.get("invent", []):
            threading.Thread(target=report_invention, args=(tamper, peer, port, delay),
                             daemon=True).start()


if __name__ == "__main__":
    main()
