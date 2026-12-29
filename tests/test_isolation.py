"""Hard rule 2: the detector never sees the truth."""

import ast
import subprocess
import sys
from dataclasses import fields
from pathlib import Path

from engine import messages

ROOT = Path(__file__).parent.parent
FORBIDDEN = {"sim", "live", "api", "eval", "cli"}


def imported_packages(path: Path) -> set[str]:
    found = set()
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.Import):
            found |= {alias.name.split(".")[0] for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0, f"{path.name}: relative imports would hide the source"
            found.add(node.module.split(".")[0])
        elif isinstance(node, ast.Name):
            assert node.id not in {"__import__", "importlib", "eval", "exec"}, path.name
    return found


def test_engine_never_imports_the_simulator():
    files = list((ROOT / "engine").rglob("*.py"))
    assert len(files) >= 7
    for path in files:
        assert not imported_packages(path) & FORBIDDEN, path


def test_importing_the_engine_does_not_load_the_simulator():
    code = ("import sys, engine.court; "
            "assert not [m for m in sys.modules if m.split('.')[0] in {'sim','live','api','eval'}]")
    subprocess.run([sys.executable, "-c", code], cwd=ROOT, check=True)


def test_messages_carry_nothing_but_reports_and_test_counts():
    """A new field here must be a deliberate decision, so list them exactly."""
    assert messages.Record._fields == ("reporter", "peer", "direction", "port", "size", "time")
    assert [f.name for f in fields(messages.ProbeReply)] == ["request", "trials", "reported"]


def test_the_engine_is_not_told_the_true_loss():
    from api.trial import Trial
    from sim.config import SimConfig

    trial = Trial(SimConfig(loss=0.05))
    assert trial.court.config.loss == 0.01
