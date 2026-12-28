"""Copy the main results into the README, so no number there is typed by hand.

    python -m eval.report
"""

import csv
import re
from pathlib import Path

ROOT = Path(__file__).parent.parent
README = ROOT / "README.md"
START, END = "<!-- results:start -->", "<!-- results:end -->"
METHODS = ("perjury", "no interrogation", "most contradictions", "any mismatch")
ROWS = [
    ("attackers", "0", "Nobody hacked"),
    ("behaviour", "hide", "Two attackers who hide"),
    ("behaviour", "invent", "Two attackers who frame one device"),
    ("frame_up", "5", "Five attackers who frame one device"),
    ("behaviour", "hide+invent", "Two attackers who hide and invent"),
    ("behaviour", "collude", "Two who only cover for each other"),
    ("behaviour", "quiet", "Two who never touch their logs"),
    ("lie_share", "30", "Two who lie about 30% of their attack"),
    ("lie_share", "20", "Two who lie about 20%"),
    ("lie_share", "10", "Two who lie about 10%"),
    ("awareness", "0.5", "Two who recognise half of all tests"),
    ("awareness", "0.75", "Two who recognise 75% of tests"),
    ("awareness", "1", "Two who recognise every test"),
    ("loss", "5", "Two attackers, 5% lost logs (engine assumes 1%)"),
    ("honest_loss", "5", "Nobody hacked, 5% lost logs"),
]


def cell(row: dict) -> str:
    false = f"{float(row['false_per_run']):.2f}"
    if row["recall"] == "nan":
        return f"n/a / {false}"
    return f"{float(row['recall']) * 100:.1f}% / {false}"


def table() -> str:
    with (ROOT / "eval" / "results" / "summary.csv").open() as file:
        found = {(r["sweep"], r["value"], r["method"]): r for r in csv.DictReader(file)}
    lines = [
        "| Situation | Perjury | Perjury without tests | Blame the most contradicted "
        "| Blame anyone with a mismatch |",
        "|---|---|---|---|---|",
    ]
    for sweep, value, title in ROWS:
        cells = [cell(found[sweep, value, method]) for method in METHODS]
        lines.append(f"| {title} | **{cells[0]}** | " + " | ".join(cells[1:]) + " |")
    return "\n".join(lines)


def updated(readme: str) -> str:
    return re.sub(f"{START}.*{END}", lambda _: f"{START}\n{table()}\n{END}", readme, flags=re.S)


if __name__ == "__main__":
    README.write_text(updated(README.read_text()))
    print("Updated the results table in README.md")
