"""The main benchmark. Every number in the README, slides and interface comes from here.

    python -m eval.benchmark

Uses test seeds that were never used for tuning. Writes raw.csv (one line per
method per run), summary.csv and meta.json.
"""

import argparse
import csv
import json
import platform
import subprocess
import time
from collections import defaultdict
from multiprocessing import Pool
from pathlib import Path

import numpy
import scipy

from engine.config import EngineConfig
from eval.runs import BEHAVIOURS, Case, describe, play
from eval.stats import summarise
from sim.config import SimConfig

FIRST_TEST_SEED = 5000
RESULTS = Path(__file__).parent / "results"


def cases(seeds: range) -> list[Case]:
    """Each sweep changes one thing. Unless stated: two log-tampering attackers,
    1% loss, a 1% loss estimate, and attackers who do not recognise tests."""
    out: list[Case] = []
    for seed in seeds:
        out += [Case("attackers", str(n), seed, attackers=n) for n in range(6)]
        out += [Case("loss", f"{x:g}", seed, loss=x / 100) for x in (0, 1, 2, 3, 4, 5)]
        out += [Case("honest_loss", f"{x:g}", seed, attackers=0, loss=x / 100)
                for x in (0, 1, 2, 3, 4, 5)]
        out += [Case("loss_estimate", f"{x:g}", seed, loss=0.02,
                     engine=EngineConfig(loss=x / 100)) for x in (0.5, 1, 2, 4, 8)]
        out += [Case("behaviour", name, seed, behaviour=name) for name in BEHAVIOURS]
        out += [Case("frame_up", str(n), seed, attackers=n, behaviour="invent") for n in (3, 5)]
        out += [Case("lie_share", str(x), seed, lie_share=x / 100) for x in (10, 20, 30, 50, 100)]
        out += [Case("awareness", f"{x:g}", seed, awareness=x) for x in (0, 0.25, 0.5, 0.75, 1)]
    return out


def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(exist_ok=True)
    with path.open("w", newline="") as file:
        writer = csv.DictWriter(file, rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def summary_table(rows: list[dict]) -> list[dict]:
    groups: dict[tuple, list[dict]] = defaultdict(list)
    for row in rows:
        groups[row["sweep"], row["value"], row["method"]].append(row)
    return [{"sweep": s, "value": v, "method": m, **summarise(group)}
            for (s, v, m), group in groups.items()]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", type=int, default=200, help="seeds per setting")
    args = parser.parse_args()
    seeds = range(FIRST_TEST_SEED, FIRST_TEST_SEED + args.runs)
    jobs = cases(seeds)
    began = time.time()
    with Pool() as pool:
        rows = [row for result in pool.map(play, jobs, chunksize=8) for row in result]
    write_csv(RESULTS / "raw.csv", rows)
    write_csv(RESULTS / "summary.csv", summary_table(rows))
    commit = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout
    meta = {
        "command": f"python -m eval.benchmark --runs {args.runs}",
        "seeds": [seeds.start, seeds.stop - 1],
        "runs_per_setting": args.runs,
        "cases": len(jobs),
        "slowest_verdict_ms": max(float(r["solve_ms"]) for r in rows if r["solve_ms"] != ""),
        "wall_seconds": round(time.time() - began),
        "code_commit": commit.strip(),
        "python": platform.python_version(),
        "numpy": numpy.__version__,
        "scipy": scipy.__version__,
        "engine_config": describe(EngineConfig()),
        "sim_config": describe(SimConfig()),
    }
    (RESULTS / "meta.json").write_text(json.dumps(meta, indent=2) + "\n")
    print(f"{len(jobs)} cases in {meta['wall_seconds']} s. Results in {RESULTS}")


if __name__ == "__main__":
    main()
