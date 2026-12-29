"""Play one live round and print the court record.

    python -m live.cli hide --device Laptop-2 --seed 7
"""

import argparse

from live.cluster import build_image
from live.config import DEVICES
from live.rounds import ATTACK_TICKS, play
from sim.scenarios import SCENARIOS


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenario", choices=SCENARIOS)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--device", choices=DEVICES)
    parser.add_argument("--ticks", type=int, default=ATTACK_TICKS)
    args = parser.parse_args()
    build_image()
    row, events = play(args.scenario, args.seed, args.ticks, args.device)
    for event in events:
        print(f"{event.time:6.1f}s  {event.kind:<13} {event.text}")
    print()
    for name, value in row.items():
        print(f"  {name:<18} {value}")
    raise SystemExit(1 if row["error"] else 0)


if __name__ == "__main__":
    main()
