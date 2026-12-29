"""Starts the containers and passes messages to and from them.

The Docker network is `--internal`: containers reach each other and nothing else.
All control goes through `docker` stdin/stdout, so no port is opened on the host.
"""

import itertools
import json
import queue
import subprocess
import threading
import time
import uuid
from pathlib import Path

IMAGE = "perjury-device"
LABEL = "perjury-live"
DEVICE_DIR = Path(__file__).parent / "device"
START_TIMEOUT = 60


class LiveError(RuntimeError):
    """Docker or a container did not do what the experiment needs."""


def docker(*args: str) -> str:
    done = subprocess.run(["docker", *args], capture_output=True, text=True)
    if done.returncode:
        raise LiveError(f"docker {args[0]} failed: {done.stderr.strip()}")
    return done.stdout.strip()


def build_image() -> None:
    docker("build", "-q", "-t", IMAGE, str(DEVICE_DIR))


class Channel:
    """JSON lines to and from one process. A thread moves replies into a queue."""

    def __init__(self, name: str, command: list[str], inbox: queue.Queue):
        self.name = name
        self.process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                        stderr=subprocess.PIPE, text=True, bufsize=1)
        threading.Thread(target=self._read, args=(inbox,), daemon=True).start()

    def _read(self, inbox: queue.Queue) -> None:
        for line in self.process.stdout:
            inbox.put((self.name, time.time(), json.loads(line)))
        inbox.put((self.name, time.time(), {"kind": "closed"}))

    def send(self, message: dict) -> None:
        try:
            self.process.stdin.write(json.dumps(message) + "\n")
            self.process.stdin.flush()
        except (BrokenPipeError, ValueError) as error:
            raise LiveError(f"{self.name} stopped: {self.process.stderr.read()[-500:]}") from error

    def close(self) -> None:
        try:
            self.process.stdin.close()
        except OSError:
            pass


class Cluster:
    """A set of devices, each with an agent (the device) and a warden (the controller)."""

    def __init__(self, devices: list[str], ports: list[int], seed: int = 0):
        self.devices = devices
        self.id = f"{LABEL}-{uuid.uuid4().hex[:8]}"
        self.from_agents: queue.Queue = queue.Queue()
        self.from_wardens: queue.Queue = queue.Queue()
        self.agents: dict[str, Channel] = {}
        self.wardens: dict[str, Channel] = {}
        self.ips: dict[str, str] = {}
        self._order_ids = itertools.count()
        try:
            self._start(ports, seed)
        except BaseException:
            self.close()
            raise

    def _start(self, ports: list[int], seed: int) -> None:
        docker("network", "create", "--internal", "--label", LABEL, self.id)
        for device in self.devices:
            self.agents[device] = Channel(device, [
                "docker", "run", "-i", "--rm", "--name", self._container(device),
                "--label", LABEL, "--hostname", device.lower(), "--network", self.id,
                # Only what tcpdump needs: raw capture, then switching to its own user.
                # The device gets no power over the firewall.
                "--cap-drop", "ALL", "--cap-add", "NET_RAW", "--cap-add", "SETUID",
                "--cap-add", "SETGID", "--security-opt", "no-new-privileges",
                "--pids-limit", "256", "--memory", "128m", IMAGE,
            ], self.from_agents)
        for device in self.devices:
            self.ips[device] = self._address(device)
        self.names = {ip: device for device, ip in self.ips.items()}
        for index, device in enumerate(self.devices):
            self.agents[device].send({"ip": self.ips[device], "ports": ports,
                                      "seed": seed * 100 + index})
            self.wardens[device] = Channel(device, [
                "docker", "exec", "-i", "--privileged", self._container(device),
                "python3", "-u", "/app/warden.py",
            ], self.from_wardens)
        self._await_ready(self.from_agents)
        self._await_ready(self.from_wardens)

    def _container(self, device: str) -> str:
        return f"{self.id}-{device.lower()}"

    def _address(self, device: str) -> str:
        """Wait for the container to join the network, then ask Docker for its address."""
        query = f'{{{{(index .NetworkSettings.Networks "{self.id}").IPAddress}}}}'
        deadline = time.time() + START_TIMEOUT
        while time.time() < deadline:
            try:
                address = docker("inspect", "-f", query, self._container(device))
                if address.count(".") == 3:
                    return address
            except LiveError:
                pass
            time.sleep(0.05)
        raise LiveError(f"{device} did not start: {self.agents[device].process.poll()}")

    def _await_ready(self, inbox: queue.Queue) -> None:
        waiting = set(self.devices)
        while waiting:
            try:
                name, _, message = inbox.get(timeout=START_TIMEOUT)
            except queue.Empty:
                raise LiveError(f"not ready: {', '.join(sorted(waiting))}") from None
            if message["kind"] != "ready":
                raise LiveError(f"{name} failed to start: {message}")
            waiting.discard(name)

    def order_warden(self, device: str, action: str, *args) -> int:
        """Ask the controller's process in a container to act. The reply carries this id."""
        order_id = next(self._order_ids)
        self.wardens[device].send({"id": order_id, "action": action, "args": args})
        return order_id

    def heard(self, inbox: queue.Queue) -> list[tuple[str, float, dict]]:
        """Everything that has arrived so far. A dead container is an error, not silence."""
        messages = []
        while True:
            try:
                message = inbox.get_nowait()
            except queue.Empty:
                return messages
            if message[2]["kind"] in ("closed", "error"):
                raise LiveError(f"{message[0]}: {message[2]}")
            messages.append(message)

    def close(self) -> None:
        """Remove only what this cluster created."""
        names = [self._container(d) for d in self.agents]
        for channel in [*self.wardens.values(), *self.agents.values()]:
            channel.close()
        if names:
            subprocess.run(["docker", "rm", "-f", *names], capture_output=True)
        for _ in range(20):
            if not subprocess.run(["docker", "network", "rm", self.id],
                                  capture_output=True).returncode:
                return
            time.sleep(0.25)
