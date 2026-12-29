"""Joins the network to the detector. The only file that touches both sides.

Used by the web server, the command line and the evaluation, so what a judge sees
on screen is exactly what the benchmark measured.
"""

from engine.config import EngineConfig
from engine.court import Court
from sim.config import SimConfig
from sim.network import Network
from sim.scenarios import launch
from sim.topology import SEGMENTS

WARM_UP_TICKS = 40  # honest traffic before any attack, so both sides have history


class Trial:
    def __init__(self, sim: SimConfig, engine: EngineConfig | None = None,
                 intervene: bool = True, network: Network | None = None):
        self.network = network or Network(sim)  # `network` can be a live one
        self.court = Court({d: SEGMENTS[d] for d in self.network.devices}, engine)
        self.intervene = intervene  # False = watch only, used to score the baselines
        self.attack_tick: int | None = None

    def step(self) -> None:
        records, replies = self.network.step()
        orders = self.court.step(self.network.now, records, replies)
        if self.intervene:
            self.network.obey(orders)

    def run(self, ticks: int) -> None:
        for _ in range(ticks):
            self.step()

    def attack(self, scenario: str, device: str | None = None) -> list[str]:
        self.attack_tick = self.network.tick
        return launch(self.network, scenario, device)

    def release(self, device: str) -> None:
        self.court.release(device)
        self.network.release(device)
