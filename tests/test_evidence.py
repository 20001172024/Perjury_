import numpy as np
import pytest

from engine.config import EngineConfig
from engine.evidence import (Evidence, benjamini_hochberg, expected_mismatch_rate,
                             match_records)
from engine.messages import IN, OUT, Record


def rec(reporter, peer, direction, time, port=443):
    return Record(reporter, peer, direction, port, 1000, time)


def test_mismatch_rate_agrees_with_direct_simulation():
    loss, rng = 0.1, np.random.default_rng(0)
    seen = rng.random((400_000, 2)) >= loss
    witnessed = seen.any(axis=1)
    observed = (seen.sum(axis=1) == 1).sum() / witnessed.sum()
    assert observed == pytest.approx(expected_mismatch_rate(loss), abs=0.002)
    assert expected_mismatch_rate(0) == 0


def test_one_record_cannot_confirm_two_connections():
    started = [rec("A", "B", OUT, 10.0), rec("A", "B", OUT, 10.2)]
    received = [rec("B", "A", IN, 10.1)]
    matched, lonely, *_ = match_records(started, received, 1.5, settled_before=100)
    assert len(matched) == 1 and len(lonely) == 1


def test_records_outside_tolerance_do_not_match():
    matched, a, b, *_ = match_records(
        [rec("A", "B", OUT, 10)], [rec("B", "A", IN, 14)], 1.5, settled_before=100)
    assert not matched and len(a) == len(b) == 1


def test_a_recent_lonely_record_waits_for_its_partner():
    evidence = Evidence(EngineConfig())
    evidence.ingest([rec("A", "B", OUT, 9.9)], now=10)
    assert evidence.testimony(("A", "B"))["agreed"] == 0
    evidence.ingest([rec("B", "A", IN, 10.3)], now=15)
    result = evidence.testimony(("A", "B"))
    assert result["agreed"] == 1 and result["silent"] == {"A": 0, "B": 0}


def test_different_ports_do_not_match():
    evidence = Evidence(EngineConfig())
    evidence.ingest([rec("A", "B", OUT, 1, 22), rec("B", "A", IN, 1, 23)], now=50)
    assert evidence.testimony(("A", "B"))["silent"] == {"A": 1, "B": 1}


def test_silent_side_is_recorded_and_flagged():
    evidence = Evidence(EngineConfig())
    evidence.ingest([rec("A", "B", OUT, t) for t in range(0, 40, 4)], now=60)
    [c] = evidence.contradictions()
    assert c.pair == ("A", "B") and c.silent == {"A": 0, "B": 10}
    assert evidence.testimony(("A", "B"))["said"] == {"A": 10, "B": 0}


def test_a_single_lost_log_is_not_a_contradiction():
    evidence = Evidence(EngineConfig())
    records = [r for t in range(0, 100, 5)
               for r in (rec("A", "B", OUT, t), rec("B", "A", IN, t))]
    evidence.ingest(records[:-1], now=150)
    assert evidence.contradictions() == []


def test_old_history_is_forgotten():
    evidence = Evidence(EngineConfig())
    evidence.ingest([rec("A", "B", OUT, 1)], now=20)
    evidence.ingest([], now=20 + EngineConfig().window)
    assert evidence.pairs_with("A") == []


def test_benjamini_hochberg_known_example():
    p = np.array([0.041, 0.001, 0.008, 0.039, 0.6])
    # Thresholds at 5%: .01 .02 .03 .04 .05 -> only the two smallest pass:
    # 0.039 (rank 3) misses .03, 0.041 (rank 4) misses .04.
    assert benjamini_hochberg(p, 0.05).tolist() == [False, True, True, False, False]
    assert benjamini_hochberg(np.array([]), 0.05).size == 0


def test_benjamini_hochberg_rescues_p_values_below_a_later_passing_rank():
    # 0.03 misses its own threshold (0.025) but rank 2 passes, so both are kept.
    assert benjamini_hochberg(np.array([0.03, 0.04]), 0.05).all()
