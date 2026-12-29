"""Forty real rounds: 20 honest, 20 with attackers. Every round is kept, even broken ones.

    python -m live.benchmark

The mix and the seeds were fixed before the first run. No round is retried.
"""

import json
import platform
import subprocess
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict

from eval.stats import exact_interval
from live.cluster import build_image, docker
from live.config import SPEED_UP, TIMING_FIELDS, LiveConfig, live_engine
from live.measure import RESULTS, write_csv
from live.rounds import play

PLAN = ["honest"] * 20 + ["hide"] * 7 + ["invent"] * 6 + ["frame"] * 7
# Seeds 7000 to 7039 were the first run (results/first_run). They exposed a fault in how
# resent packets were reported, so the final run uses new ones.
FIRST_SEED = 7100
AT_ONCE = 4  # measured to cause no extra log loss (live/measure.py)


def share(count: int, total: int) -> str:
    low, high = exact_interval(count, total)
    return f"{count} of {total} (95% interval {low:.0%} to {high:.0%})"


def summary(rows: list[dict]) -> str:
    broken = [r for r in rows if r["error"]]
    good = [r for r in rows if not r["error"]]
    honest = [r for r in good if r["scenario"] == "honest"]
    lines = [f"Rounds: {len(rows)}, broken: {len(broken)}"]
    lines += [f"  {r['scenario']} seed {r['seed']}: {r['error']}" for r in broken]
    if honest:
        lines.append("Honest rounds with an innocent device convicted: "
                     + share(sum(r["wronged"] > 0 for r in honest), len(honest)))
        lines.append(f"Honest rounds with any contradiction: "
                     f"{sum(r['contradictions'] > 0 for r in honest)} of {len(honest)}")
    for scenario in ("hide", "invent", "frame"):
        group = [r for r in good if r["scenario"] == scenario]
        if not group:
            continue
        caught, missed = sum(r["caught"] for r in group), sum(r["missed"] for r in group)
        perfect = sum(r["missed"] == 0 and r["wronged"] == 0 for r in group)
        delays = sorted(float(x) for r in group for x in r["delays_s"].split())
        middle = f", median {delays[len(delays) // 2]:.1f} s to convict" if delays else ""
        lines.append(f"{scenario}: {share(perfect, len(group))} rounds fully correct, "
                     f"{caught} of {caught + missed} hacked devices caught, "
                     f"{sum(r['wronged'] for r in group)} innocent convicted{middle}")
    lost, expected = (sum(r[k] for r in good) for k in ("lost_records", "expected_records"))
    lines.append(f"Honest reports missing: {lost} of {expected}")
    lines.append(f"Connections that escaped a decoy: {sum(r['escaped'] for r in good)}")
    lines.append(f"Ticks that ran late: {sum(r['late_ticks'] for r in good)}")
    return "\n".join(lines)


def main() -> None:
    build_image()
    with ProcessPoolExecutor(AT_ONCE) as pool:
        futures = [pool.submit(play, name, FIRST_SEED + i) for i, name in enumerate(PLAN)]
        results = []
        for future in futures:
            results.append(future.result())
            row = results[-1][0]
            print(len(results), {k: row[k] for k in (
                "scenario", "seed", "hacked", "convicted", "delays_s", "tests", "error")},
                flush=True)
    rows = [row for row, _ in results]
    write_csv(RESULTS / "rounds.csv", rows)
    with (RESULTS / "court_records.jsonl").open("w") as file:
        for row, events in results:
            for event in events:
                file.write(json.dumps({"seed": row["seed"], **asdict(event)}) + "\n")
    text = summary(rows)
    (RESULTS / "summary.txt").write_text(text + "\n")
    git = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout
    (RESULTS / "meta.json").write_text(json.dumps({
        "command": "python -m live.benchmark", "seeds": [FIRST_SEED, FIRST_SEED + len(PLAN) - 1],
        "rounds_at_once": AT_ONCE, "code_commit": git.strip(),
        "python": platform.python_version(), "kernel": platform.release(),
        "docker": docker("version", "-f", "{{.Server.Version}}"),
        "timing_settings_divided_by": SPEED_UP, "timing_settings": TIMING_FIELDS,
        "engine_config": asdict(live_engine()), "live_config": asdict(LiveConfig()),
    }, indent=2) + "\n")
    print("\n" + text)


if __name__ == "__main__":
    main()
