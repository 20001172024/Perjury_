from engine.config import EngineConfig
from engine.interrogate import assess
from engine.messages import BAIT, SILENCE, ProbeReply, ProbeRequest

CONFIG = EngineConfig()


def result(kind, trials, reported, charges=1):
    return assess(ProbeReply(ProbeRequest(kind, "A", "B", 445, 100, trials), trials, reported),
                  charges, CONFIG)


def test_bait_forgives_lost_logs_but_not_hiding():
    assert not result(BAIT, 12, 11).failed
    assert not result(BAIT, 12, 9).failed
    assert result(BAIT, 12, 0).failed


def test_silence_forgives_a_stray_record_but_not_invention():
    assert not result(SILENCE, 20, 0).failed
    assert not result(SILENCE, 20, 1).failed
    assert result(SILENCE, 20, 10).failed


def test_more_charges_demand_stronger_proof():
    borderline = CONFIG.bait_trials - 5
    assert result(BAIT, 12, borderline).p_value == result(BAIT, 12, borderline, 4).p_value
    assert result(SILENCE, 20, 4, charges=1).failed
    assert not result(SILENCE, 20, 4, charges=4).failed
