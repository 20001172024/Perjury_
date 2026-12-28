"""The simulated office: 24 devices in 4 segments, and who normally talks to whom."""

from dataclasses import dataclass

import numpy as np

STAFF, SERVERS, LAB, IOT = "Staff laptops", "Servers", "Lab", "IoT"

SEGMENTS = {
    **{f"Laptop-{i}": STAFF for i in range(1, 9)},
    **{f"Server-{i}": SERVERS for i in range(1, 6)},
    **{f"Lab-{i}": LAB for i in range(1, 6)},
    **{f"Camera-{i}": IOT for i in range(1, 4)},
    **{f"Sensor-{i}": IOT for i in range(1, 4)},
}
SERVICE_PORTS = {"Server-1": 443, "Server-2": 445, "Server-3": 5432, "Server-4": 22,
                 "Server-5": 8883}


@dataclass(frozen=True)
class Link:
    """A normal working relationship: `source` regularly connects to `target`."""

    source: str
    target: str
    port: int
    rate: float  # average connections per tick
    size: int  # typical bytes


def build_links(rng: np.random.Generator) -> list[Link]:
    """Give every device the kind of peers its role would have."""
    links: list[Link] = []

    def add(source: str, target: str, port: int | None = None) -> None:
        links.append(Link(source, target, port or SERVICE_PORTS[target],
                          rate=float(rng.uniform(0.3, 0.9)), size=int(rng.integers(800, 60_000))))

    for device, segment in SEGMENTS.items():
        if segment == STAFF:
            add(device, "Server-1")
            add(device, "Server-2")
            if rng.random() < 0.4:
                add(device, "Server-4")
        elif segment == LAB:
            add(device, "Server-3")
            add(device, "Server-4")
            others = [d for d, s in SEGMENTS.items() if s == LAB and d != device]
            add(device, str(rng.choice(others)), port=8888)
        elif segment == IOT:
            add(device, "Server-5")
            if device.startswith("Camera"):
                add(device, "Server-2")
    add("Server-1", "Server-3")
    add("Server-2", "Server-3")
    add("Server-5", "Server-3")
    add("Server-4", "Server-2")
    # Staff share files directly now and then.
    add("Laptop-1", f"Laptop-{rng.integers(2, 5)}", port=5000)
    add("Laptop-8", f"Laptop-{rng.integers(5, 8)}", port=5000)
    return links
