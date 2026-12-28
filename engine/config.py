"""Every tunable number the detector uses, in one place."""

from dataclasses import dataclass


@dataclass(frozen=True)
class EngineConfig:
    # Evidence
    loss: float = 0.01  # our *estimate* of log loss; never read from the simulator
    match_tolerance: float = 1.5  # seconds two ends' clocks may disagree
    window: float = 100.0  # seconds of history used to judge a link
    contradiction_fdr: float = 0.01  # Benjamini-Hochberg level across links

    # Verdict
    cover_cap: int = 200  # give up listing minimum covers beyond this many
    search_budget: int = 50_000  # give up the search beyond this many branches

    # Interrogation
    patience: float = 20.0  # let the graph take shape before testing anyone
    max_tests_at_once: int = 6  # tests disturb the network, so limit them
    max_charges: int = 4  # links tested per suspect, strongest first
    bait_trials: int = 24
    silence_trials: int = 20
    test_alpha: float = 0.001  # chance of an honest device failing one interrogation
    # A wrong quarantine costs more than a slow one, so tests assume log loss may
    # be worse than our estimate.
    pessimistic_loss: float = 0.05
    stray_rate: float = 0.02  # chance an honest record lands in a blocked slot
    exoneration: float = 400.0  # seconds before a passed test goes stale

    # Fallback
    learning_period: float = 150.0  # seconds spent learning normal peers and ports
    outlier_score: float = 3.5
