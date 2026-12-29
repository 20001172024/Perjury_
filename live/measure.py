"""Measure honest log loss: how often does an honest container fail to report a
connection that really happened? Run this before trusting any detection result.

    python -m live.measure --runs 4 --at-once 4
"""

import argparse
import csv
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from eval.stats import exact_interval
from live.cluster import build_image
from live.rounds import play

FIRST_SEED = 6000  # used only for measuring, never for the test rounds
RESULTS = Path(__file__).parent / "results"


def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(exist_ok=True)
    with path.open("w", newline="") as file:
        writer = csv.DictWriter(file, rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=int, default=4)
    parser.add_argument("--at-once", type=int, default=1)
    args = parser.parse_args()
    build_image()
    with ProcessPoolExecutor(args.at_once) as pool:
        futures = [pool.submit(play, "honest", FIRST_SEED + i) for i in range(args.runs)]
        rows = [future.result()[0] for future in futures]
    write_csv(RESULTS / f"loss_{args.at_once}_at_once.csv", rows)
    for row in rows:
        print({k: row[k] for k in ("seed", "expected_records", "lost_records", "contradictions",
                                   "tests", "convicted", "p99_report_ms", "slowest_report_ms",
                                   "late_ticks", "error")})
    lost, expected = (sum(r[k] for r in rows) for k in ("lost_records", "expected_records"))
    low, high = exact_interval(lost, expected)
    print(f"Honest log loss: {lost} of {expected} reports missing = {lost / expected:.4%} "
          f"(95% interval {low:.4%} to {high:.4%})")


if __name__ == "__main__":
    main()
