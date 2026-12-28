import pytest

from engine.config import EngineConfig
from engine.fallback import Fallback, robust_scores
from engine.messages import IN, OUT, Record


def test_scores_ignore_the_outlier_when_measuring_what_is_normal():
    scores = robust_scores({"a": 2, "b": 3, "c": 2, "d": 3, "odd": 12})
    assert scores["odd"] > 3.5 and max(scores[k] for k in "abcd") < 1
    assert scores["odd"] == pytest.approx(0.6745 * 9 / 1)


def feed(records):
    watch = Fallback({d: "Lab" for d in "ABCDEFGH"}, EngineConfig())
    watch.ingest([Record(d, "H", OUT, 22, 1, 10) for d in "ABCDEFG"], now=10)
    watch.ingest(records, now=200)
    return watch.suspicious(200)


def test_contacting_many_strangers_is_unusual():
    assert "A" in feed([Record("A", p, OUT, 23, 1, 199) for p in "BCDEFG"])


def test_accusers_cannot_make_a_neighbour_look_unusual():
    assert feed([Record(liar, "A", IN, 23, 1, 199) for liar in "BCDEFG"]) == {}


def test_nothing_is_flagged_while_learning():
    watch = Fallback({"A": "Lab", "B": "Lab"}, EngineConfig())
    watch.ingest([Record("A", p, OUT, 1, 1, 5) for p in "BCDEFGHIJK"], now=10)
    assert watch.suspicious(10) == {}
