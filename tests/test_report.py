from eval.report import README, updated


def test_readme_table_matches_the_benchmark_output():
    text = README.read_text()
    assert updated(text) == text, "run python -m eval.report"
