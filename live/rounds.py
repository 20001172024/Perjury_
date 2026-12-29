"""Play one round on the live network and write down everything that happened."""

import time

from api.trial import WARM_UP_TICKS, Trial
from live.cluster import LiveError
from live.config import LiveConfig, live_engine
from live.network import LiveNetwork

ATTACK_TICKS = 160
SETTLE = 1.0  # ignore connections this close to the end: their reports may be on the way


def open_trial(config: LiveConfig) -> Trial:
    return Trial(config, live_engine(), network=LiveNetwork(config))


def log_loss(network: LiveNetwork) -> dict:
    """Compare connections that really happened with what each end reported.

    Leaves out hacked devices (their gaps are lies) and connections inside a decoy.
    """
    cutoff = time.time() - SETTLE
    expected = lost = 0
    for made in network.truth:
        if made["contained"] or made["time"] > cutoff:
            continue
        starter, _, target, _ = made["connection"]
        for end in (starter, target):
            if end not in network.attackers:
                expected += 1
                lost += made["connection"] not in network.seen[end]
    return {"expected_records": expected, "lost_records": lost}


def play(scenario: str, seed: int, ticks: int = ATTACK_TICKS, device: str | None = None
         ) -> tuple[dict, list]:
    """Returns a summary row and the court's events. A broken round is reported, not hidden."""
    row = {"scenario": scenario, "seed": seed, "hacked": "", "convicted": "", "caught": 0,
           "missed": 0, "wronged": 0, "delays_s": "", "contradictions": 0, "tests": 0,
           "expected_records": 0, "lost_records": 0, "p99_report_ms": "", "slowest_report_ms": "",
           "decoy_steps": 0, "escaped": 0, "escape_details": "", "late_ticks": 0, "error": ""}
    events: list = []
    network = None
    try:
        trial = open_trial(LiveConfig(seed=seed))
        network = trial.network
        trial.run(WARM_UP_TICKS)
        began = network.now
        hacked = set(trial.attack(scenario, device))
        for _ in range(ticks):
            trial.step()
            # A tick that overran means the computer could not keep up.
            row["late_ticks"] += network.now > (network.tick + 1) * network.config.tick_seconds
        events = trial.court.events
        convicted = {e.devices[0]: e.time for e in reversed(events) if e.kind == "guilty"}
        delays = sorted(network.delays)
        row |= {
            "hacked": " ".join(sorted(hacked)), "convicted": " ".join(sorted(convicted)),
            "caught": len(hacked & set(convicted)), "missed": len(hacked - set(convicted)),
            "wronged": len(set(convicted) - hacked),
            "delays_s": " ".join(f"{convicted[d] - began:.1f}" for d in sorted(hacked)
                                 if d in convicted),
            "contradictions": sum(e.kind == "contradiction" for e in events),
            "tests": trial.court.tests_run,
            "p99_report_ms": round(1000 * delays[int(len(delays) * 0.99)], 1),
            "slowest_report_ms": round(1000 * delays[-1], 1),
            "decoy_steps": sum(c.steps_absorbed for c in network.decoy.cells.values()),
            "escaped": len(network.escaped),
            "escape_details": str(network.escaped or ""), **log_loss(network),
        }
    except LiveError as error:
        row["error"] = str(error)
    finally:
        if network:
            network.close()
    return row, events
