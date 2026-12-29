"""The controller's own hands inside a container's network.

Started separately with extra privileges, which the device itself does not have, so
a hacked device can't lift a block or see that a connection was a test.

It handles one order at a time. That ordering matters: a bait must never slip out
after its container has been moved to the decoy, or it would look unreported.
"""

import json
import socket
import subprocess
import sys

CHAIN = "PERJURY"
CONNECT_TIMEOUT = 0.4


def iptables(*args: str) -> None:
    subprocess.run(["iptables", "-w", *args], check=True, capture_output=True, text=True)


def prepare() -> None:
    iptables("-N", CHAIN)
    iptables("-I", "INPUT", "-j", CHAIN)
    iptables("-I", "OUTPUT", "-j", CHAIN)


def block(ip: str) -> None:
    iptables("-A", CHAIN, "-s", ip, "-j", "DROP")
    iptables("-A", CHAIN, "-d", ip, "-j", "DROP")


def unblock(ip: str) -> None:
    iptables("-D", CHAIN, "-s", ip, "-j", "DROP")
    iptables("-D", CHAIN, "-d", ip, "-j", "DROP")


def isolate(ip: str) -> None:
    """The decoy: every connection the device starts is answered by its own container.

    `ip` is the device's own address. Connections still succeed, but none leave.
    """
    iptables("-t", "nat", "-A", "OUTPUT", "-p", "tcp", "-o", "eth0", "-j", "REDIRECT")
    iptables("-I", "INPUT", "-i", "eth0", "-j", "DROP")
    # Redirected packets still count as leaving by eth0 here, so spare those by address.
    iptables("-I", "OUTPUT", "-o", "eth0", "!", "-d", "127.0.0.1", "-j", "DROP")


def release(ip: str) -> None:
    iptables("-t", "nat", "-D", "OUTPUT", "-p", "tcp", "-o", "eth0", "-j", "REDIRECT")
    iptables("-D", "INPUT", "-i", "eth0", "-j", "DROP")
    iptables("-D", "OUTPUT", "-o", "eth0", "!", "-d", "127.0.0.1", "-j", "DROP")


def bait(ip: str, port: int, client_port: int) -> bool:
    """A real connection from this container's address. True once it is established."""
    with socket.socket() as connection:
        connection.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        connection.settimeout(CONNECT_TIMEOUT)
        try:
            connection.bind(("", client_port))
            connection.connect((ip, port))
            return True
        except OSError:
            return False


ACTIONS = {"block": block, "unblock": unblock, "isolate": isolate, "release": release,
           "bait": bait}


def main() -> None:
    prepare()
    print(json.dumps({"kind": "ready"}), flush=True)
    for line in sys.stdin:
        order = json.loads(line)
        result = ACTIONS[order["action"]](*order["args"])
        print(json.dumps({"kind": "done", "id": order["id"], "ok": result is not False}),
              flush=True)


if __name__ == "__main__":
    main()
