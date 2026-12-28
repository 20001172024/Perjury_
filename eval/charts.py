"""Draw charts from summary.csv. No number is typed in here.

    python -m eval.charts
"""

import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

RESULTS = Path(__file__).parent / "results"
INK, SOFT, GRID = "#1d2f45", "#4c6076", "#dbe3e9"
# A method keeps its colour and marker in every chart.
METHODS = {
    "perjury": ("Perjury", "#257de0", "o"),
    "no interrogation": ("Perjury without tests", "#f47230", "s"),
    "most contradictions": ("Blame the most contradicted", "#00b894", "^"),
    "any mismatch": ("Blame anyone with a mismatch", "#f2a600", "D"),
}
CHARTS = {
    "attackers": ("More hacked devices", "Hacked devices", 1, "1% lost logs"),
    "loss": ("More lost logs, engine still assumes 1%", "Lost logs (%)", 1, "two attackers"),
    "honest_loss": ("Honest network: any conviction is wrong", "Lost logs (%)", 1, "no attackers"),
    "loss_estimate": ("Wrong loss estimate (true loss is 2%)", "Engine's estimate (%)", 1,
                      "two attackers"),
    "lie_share": ("Careful attackers", "Share of attack traffic lied about (%)", 1, "two attackers"),
    "awareness": ("Attackers who recognise tests", "Chance a test is recognised (%)", 100,
                  "two attackers"),
    "frame_up": ("Frame-ups: attackers accuse one honest device", "Hacked devices", 1,
                 "1% lost logs"),
}


def load() -> list[dict]:
    with (RESULTS / "summary.csv").open() as file:
        return list(csv.DictReader(file))


def draw_panel(axis, rows: list[dict], metric: str, scale: float, label: str, factor: float,
               methods: list[str]) -> None:
    positions = [float(r["value"]) * scale for r in rows]
    nudge = (max(positions) - min(positions)) * 0.012  # so tied methods stay visible
    for name in reversed(methods):  # Perjury last, on top
        title, colour, marker = METHODS[name]
        shift = (list(METHODS).index(name) - 1.5) * nudge
        line = [r for r in rows if r["method"] == name and r[metric] not in ("", "nan")]
        if not line:
            continue
        x = [float(r["value"]) * scale + shift for r in line]
        y = [float(r[metric]) * factor for r in line]
        low = [v - float(r[f"{metric}_low"]) * factor for v, r in zip(y, line)]
        high = [float(r[f"{metric}_high"]) * factor - v for v, r in zip(y, line)]
        axis.errorbar(x, y, yerr=[low, high], color=colour, marker=marker, markersize=7,
                      linewidth=2, elinewidth=1.2, capsize=3, label=title,
                      markeredgecolor="white", markeredgewidth=1)
    axis.set_title(label, loc="left", fontsize=11, color=INK)
    axis.set_ylim(bottom=0)
    axis.set_xticks(sorted({float(r["value"]) * scale for r in rows}))
    axis.grid(axis="y", color=GRID, linewidth=0.8)
    axis.set_axisbelow(True)
    axis.tick_params(colors=SOFT, length=0)
    for side in ("top", "right", "left"):
        axis.spines[side].set_visible(False)
    axis.spines["bottom"].set_color(GRID)


def draw(sweep: str, rows: list[dict]) -> None:
    title, x_label, scale, setting = CHARTS[sweep]
    runs = rows[0]["runs"]
    figure, axes = plt.subplots(1, 2, figsize=(10.5, 4.6), dpi=160)
    if sweep == "honest_loss":  # recall means nothing with no attackers
        draw_panel(axes[0], rows, "false_per_run", scale, "Innocent devices convicted per run", 1,
                   ["perjury", "no interrogation", "most contradictions"])
        draw_panel(axes[1], rows, "false_per_run", scale, "The same, blaming anyone with a mismatch",
                   1, ["any mismatch"])
    else:
        draw_panel(axes[0], rows, "recall", scale, "Hacked devices convicted (%)", 100,
                   list(METHODS))
        axes[0].set_ylim(0, 105)
        # "Any mismatch" blames so many devices that it would flatten the other lines.
        draw_panel(axes[1], rows, "false_per_run", scale, "Innocent devices convicted per run", 1,
                   ["perjury", "no interrogation", "most contradictions"])
    top = max(axis.get_ylim()[1] for axis in axes[1:])
    axes[1].set_ylim(0, max(top, 0.2))
    for axis in axes:
        axis.set_xlabel(x_label, color=SOFT)
    found = {l: h for a in axes for h, l in zip(*a.get_legend_handles_labels())}
    handles = {title: found[title] for title, *_ in METHODS.values()}
    figure.suptitle(title, x=0.02, ha="left", fontsize=14, fontweight="bold", color=INK)
    figure.legend(handles.values(), handles.keys(), loc="upper left", bbox_to_anchor=(0.012, 0.935),
                  ncols=4, frameon=False, fontsize=9, labelcolor=INK)
    notes = [f"Simulated data, {runs} runs per point, {setting}. Bars: 95% intervals."]
    if sweep != "honest_loss":
        blamed = [float(r["false_per_run"]) for r in rows if r["method"] == "any mismatch"]
        notes.append(f"Not drawn at right: blaming anyone with a mismatch convicts "
                     f"{min(blamed):.1f} to {max(blamed):.1f} innocent devices per run.")
    figure.text(0.02, 0.015, " ".join(notes), fontsize=8.5, color=SOFT)
    figure.tight_layout(rect=(0, 0.04, 1, 0.9))
    figure.savefig(RESULTS / f"{sweep}.png", facecolor="white")
    plt.close(figure)


def main() -> None:
    summary = load()
    for sweep in CHARTS:
        draw(sweep, [r for r in summary if r["sweep"] == sweep])
    print(f"Wrote {len(CHARTS)} charts to {RESULTS}")


if __name__ == "__main__":
    main()
