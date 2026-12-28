"""End-to-end cases: simulator and detector together."""

import pytest

from api.trial import WARM_UP_TICKS, Trial
from sim.config import SimConfig


def play(scenario, seed=7, ticks=160, **settings):
    trial = Trial(SimConfig(seed=seed, **settings))
    trial.run(WARM_UP_TICKS)
    hacked = set(trial.attack(scenario))
    trial.run(ticks)
    return trial, hacked


@pytest.mark.parametrize("scenario", ["hide", "invent", "frame"])
def test_log_tampering_is_caught_without_convicting_the_innocent(scenario):
    trial, hacked = play(scenario)
    assert set(trial.court.guilty) == hacked


def test_framed_device_is_suspected_first_then_wins_its_appeal():
    trial, hacked = play("frame")
    victim = trial.network.attackers[next(iter(hacked))].victims[0]
    kinds = [e.kind for e in trial.court.events if victim in e.devices]
    assert kinds.index("prime") < kinds.index("exonerated")
    assert victim not in trial.court.guilty


def test_honest_network_convicts_nobody():
    for seed in range(5):
        trial, _ = play("honest", seed=seed)
        assert not trial.court.guilty


def test_known_limit_quiet_and_colluding_attackers_are_never_convicted():
    for scenario in ("quiet", "collude"):
        for seed in range(5):
            trial, hacked = play(scenario, seed=seed)
            assert not trial.court.guilty


def test_attacker_who_recognises_every_test_escapes_but_nobody_else_is_blamed():
    trial, _ = play("hide", probe_awareness=1.0)
    assert not trial.court.guilty
    assert any(e.kind == "deadlock" for e in trial.court.events)


def test_same_seed_gives_the_same_case():
    first, second = play("frame")[0], play("frame")[0]
    assert first.court.events == second.court.events


def test_quarantine_keeps_the_attacker_off_real_devices():
    trial, hacked = play("hide")
    device = next(iter(hacked))
    touched = set(trial.network.real_hits[device])
    absorbed = trial.network.decoy.cells[device].steps_absorbed
    trial.run(20)
    assert trial.network.real_hits[device] == touched
    assert trial.network.decoy.cells[device].steps_absorbed > absorbed


def test_a_person_can_release_a_device():
    trial, hacked = play("hide")
    device = next(iter(hacked))
    trial.release(device)
    assert device not in trial.court.guilty and device not in trial.network.decoy.cells
    assert trial.court.events[-1].kind == "released"


def test_quiet_attacker_is_only_ever_marked_suspicious():
    trial, hacked = play("quiet")
    assert hacked <= set(trial.court.suspicious) and not trial.court.guilty
