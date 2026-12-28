"""How large a contradiction graph can the exact solver handle?

    python -m eval.solve_time

Random graphs are harder than real contradiction graphs, which are mostly stars.
"""

import time
from pathlib import Path

import numpy as np

from engine.config import EngineConfig
from engine.verdict import UNRESOLVED, judge
from eval.benchmark import write_csv

SEED, GRAPHS = 9000, 30


def random_edges(nodes: int, average_degree: float, rng: np.random.Generator) -> list:
    chance = average_degree / (nodes - 1)
    return [(f"d{i:03d}", f"d{j:03d}") for i in range(nodes) for j in range(i + 1, nodes)
            if rng.random() < chance]


def main() -> None:
    config, rng, rows = EngineConfig(), np.random.default_rng(SEED), []
    for degree in (2, 4):
        for nodes in (10, 20, 30, 40, 60, 80):
            times, unresolved, total = [], 0, 0
            for _ in range(GRAPHS):
                edges = random_edges(nodes, degree, rng)
                start = time.perf_counter()
                status = judge(edges, set(), config.cover_cap, config.search_budget).status
                times.append((time.perf_counter() - start) * 1000)
                unresolved += sum(s == UNRESOLVED for s in status.values())
                total += len(status)
            rows.append({"devices": nodes, "average_contradictions": degree, "graphs": GRAPHS,
                         "median_ms": round(float(np.median(times)), 2),
                         "slowest_ms": round(max(times), 1),
                         "share_unresolved": round(unresolved / total, 3)})
            print(rows[-1])
    write_csv(Path(__file__).parent / "results" / "solve_time.csv", rows)


if __name__ == "__main__":
    main()
