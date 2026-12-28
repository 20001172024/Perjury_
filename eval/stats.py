"""Summary numbers with honest uncertainty."""

import numpy as np
from scipy.stats import beta

BOOTSTRAPS = 2000


def exact_interval(successes: int, trials: int) -> tuple[float, float]:
    """Clopper-Pearson: still gives a useful bound when we saw 0 or all successes."""
    if trials == 0:
        return float("nan"), float("nan")
    low = beta.ppf(0.025, successes, trials - successes + 1) if successes else 0.0
    high = beta.ppf(0.975, successes + 1, trials - successes) if successes < trials else 1.0
    return float(low), float(high)


def ratio(top: np.ndarray, bottom: np.ndarray) -> tuple[float, float, float]:
    """sum(top) / sum(bottom) with a 95% interval.

    Whole runs are resampled, because devices in the same run share one fate and
    counting them separately would make us look more certain than we are. If every
    run agrees, resampling shows no spread at all, so use the exact interval.
    """
    if bottom.sum() == 0:
        return float("nan"), float("nan"), float("nan")
    value = top.sum() / bottom.sum()
    if value in (0.0, 1.0):
        runs = int((bottom > 0).sum())
        return float(value), *exact_interval(int(round(value * runs)), runs)
    rng = np.random.default_rng(0)
    picks = rng.integers(len(top), size=(BOOTSTRAPS, len(top)))
    tops, bottoms = top[picks].sum(axis=1), bottom[picks].sum(axis=1)
    samples = tops[bottoms > 0] / bottoms[bottoms > 0]
    return float(value), *(float(x) for x in np.percentile(samples, [2.5, 97.5]))


def mean(values: np.ndarray) -> tuple[float, float, float]:
    """Average per run with a bootstrap interval. All zeros: exact bound on 'any'."""
    if not values.any():
        return 0.0, 0.0, exact_interval(0, len(values))[1]
    rng = np.random.default_rng(0)
    picks = rng.integers(len(values), size=(BOOTSTRAPS, len(values)))
    low, high = np.percentile(values[picks].mean(axis=1), [2.5, 97.5])
    return float(values.mean()), float(low), float(high)


def summarise(rows: list[dict]) -> dict:
    """One line of the results table, from all runs of one method in one setting."""
    hits, false, missed = (np.array([int(r[k]) for r in rows]) for k in ("hits", "false", "missed"))
    delays = [float(x) for r in rows for x in r["delays"].split(";") if x]
    tests = [int(r["tests"]) for r in rows if r["tests"] != ""]
    out = {"runs": len(rows)}
    for name, (value, low, high) in {
        "precision": ratio(hits, hits + false),
        "recall": ratio(hits, hits + missed),
        "false_per_run": mean(false),
    }.items():
        out |= {name: round(value, 4), f"{name}_low": round(low, 4), f"{name}_high": round(high, 4)}
    out["runs_with_false"] = int((false > 0).sum())
    out["median_delay_s"] = float(np.median(delays)) if delays else ""
    out["p90_delay_s"] = float(np.percentile(delays, 90)) if delays else ""
    out["tests_per_run"] = round(float(np.mean(tests)), 2) if tests else ""
    return out
