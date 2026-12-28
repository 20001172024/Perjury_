"""Named attacks, shared by the command line, the evaluation and the interface."""

from dataclasses import dataclass

import numpy as np

from sim.attackers import COLLUDE, HIDE, INVENT
from sim.network import Network


@dataclass(frozen=True)
class Scenario:
    title: str
    summary: str
    behaviours: frozenset[str]
    attackers: int


SCENARIOS = {
    "hide": Scenario("Hide", "Deletes its own records of the attack.", frozenset({HIDE}), 1),
    "invent": Scenario("Invent", "Reports connections that never happened, to frame a neighbour.",
                       frozenset({INVENT}), 1),
    "frame": Scenario("Frame-up", "Three hacked devices accuse the same honest device.",
                      frozenset({INVENT}), 3),
    "collude": Scenario("Collude", "Two hacked devices hide what they send each other.",
                        frozenset({COLLUDE}), 2),
    "quiet": Scenario("Quiet", "Attacks openly and never touches its logs.", frozenset(), 1),
    "honest": Scenario("No attack", "Nobody is hacked. The right answer is to stay quiet.",
                       frozenset(), 0),
}


def launch(network: Network, name: str, chosen: str | None = None,
           rng: np.random.Generator | None = None) -> list[str]:
    """Start a scenario on a running network. Returns the compromised devices."""
    scenario = SCENARIOS[name]
    rng = rng or np.random.default_rng([network.config.seed, 2])
    if scenario.attackers == 0:
        return []
    order = [str(d) for d in rng.permutation(network.devices)]
    if chosen:
        order = [chosen] + [d for d in order if d != chosen]
    devices = order[: scenario.attackers]
    victims = [order[scenario.attackers]] if INVENT in scenario.behaviours else None
    network.compromise(devices, set(scenario.behaviours), victims)
    return devices
