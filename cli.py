"""Command-line demo: python cli.py frame --seed 7"""

import argparse

from api.trial import WARM_UP_TICKS, Trial
from sim.config import SimConfig
from sim.scenarios import SCENARIOS


def clock(seconds: float) -> str:
    return f"{int(seconds) // 60:02d}:{int(seconds) % 60:02d}"


def main() -> None:
    parser = argparse.ArgumentParser(description="Run one simulated case and print the record.")
    parser.add_argument("scenario", choices=SCENARIOS)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--device", help="which device to compromise (default: random)")
    parser.add_argument("--loss", type=float, default=0.01)
    parser.add_argument("--probe-awareness", type=float, default=0.0)
    parser.add_argument("--ticks", type=int, default=160, help="ticks to run after the attack")
    args = parser.parse_args()

    trial = Trial(SimConfig(seed=args.seed, loss=args.loss, probe_awareness=args.probe_awareness))
    if args.device and args.device not in trial.network.devices:
        parser.error(f"unknown device; choose from {', '.join(trial.network.devices)}")
    trial.run(WARM_UP_TICKS)
    hacked = set(trial.attack(args.scenario, args.device))
    trial.run(args.ticks)

    print(f"Simulated data. Scenario: {args.scenario}, seed {args.seed}. "
          f"Attack began at {clock(trial.attack_tick * trial.network.config.tick_seconds)}.\n")
    for event in trial.court.events:
        print(f"{clock(event.time)}  {event.kind:<13} {event.text}")
    guilty = set(trial.court.guilty)
    print("\nReveal (the detector never saw this)")
    print("  Really hacked:   ", ", ".join(sorted(hacked)) or "nobody")
    print("  Found guilty:    ", ", ".join(sorted(guilty)) or "nobody")
    print("  Missed:          ", ", ".join(sorted(hacked - guilty)) or "none")
    print("  Wrongly convicted:", ", ".join(sorted(guilty - hacked)) or "none")
    for cell in trial.network.decoy.cells.values():
        print(f"  Decoy holding {cell.device}: absorbed {cell.steps_absorbed} attack steps, "
              f"kept it from {len(cell.protected)} more real devices")


if __name__ == "__main__":
    main()
