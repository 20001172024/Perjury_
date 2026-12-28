"""Choose detector settings on development seeds only.

    python -m eval.tune
"""

import csv
from dataclasses import replace
from itertools import product
from multiprocessing import Pool
from pathlib import Path

from engine.config import EngineConfig
from eval.runs import Case, play_perjury
from eval.stats import summarise

DEV_SEEDS = range(1000, 1040)
OUT = Path(__file__).parent / "results" / "tuning.csv"
SITUATIONS = {
    "two attackers": dict(attackers=2),
    "no attackers": dict(attackers=0),
    "two attackers, 3% loss": dict(attackers=2, loss=0.03),
    "careful attackers": dict(attackers=2, lie_share=0.3),
}


def main() -> None:
    settings = [
        dict(contradiction_fdr=fdr, window=window, patience=patience, bait_trials=baits)
        for fdr, window, patience, baits in product(
            (0.01, 0.05), (100.0, 200.0, 300.0), (10.0, 20.0), (12, 24))
    ]
    jobs = [
        (Case("tune", name, seed, engine=replace(EngineConfig(), **setting), **situation))
        for setting in settings for name, situation in SITUATIONS.items() for seed in DEV_SEEDS
    ]
    with Pool() as pool:
        results = pool.map(play_perjury, jobs, chunksize=8)
    groups: dict[tuple, list[dict]] = {}
    for job, rows in zip(jobs, results):
        key = (job.engine.contradiction_fdr, job.engine.window, job.engine.patience,
               job.engine.bait_trials, job.value)
        groups.setdefault(key, []).append(rows[0])
    OUT.parent.mkdir(exist_ok=True)
    with OUT.open("w", newline="") as file:
        writer = None
        for (fdr, window, patience, baits, name), rows in groups.items():
            line = {"fdr": fdr, "window": window, "patience": patience, "baits": baits,
                    "situation": name, **summarise(rows)}
            writer = writer or csv.DictWriter(file, line)
            if file.tell() == 0:
                writer.writeheader()
            writer.writerow(line)
    print(f"Wrote {OUT} ({len(jobs)} runs, seeds {DEV_SEEDS.start}-{DEV_SEEDS.stop - 1})")


if __name__ == "__main__":
    main()
