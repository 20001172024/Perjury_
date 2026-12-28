import random
from itertools import combinations

import pytest

from engine.verdict import (CLEARED, DISPUTED, EXONERATED, PRIME, UNRESOLVED, build_graph, judge,
                            minimum_covers)


def brute_force(edges):
    nodes = sorted({d for e in edges for d in e})
    for size in range(len(nodes) + 1):
        covers = {frozenset(c) for c in combinations(nodes, size)
                  if all(a in c or b in c for a, b in edges)}
        if covers:
            return covers


def test_single_contradiction_is_disputed_on_both_sides():
    assert judge([("A", "B")]).status == {"A": DISPUTED, "B": DISPUTED}


@pytest.mark.parametrize("leaves", [2, 3, 6])
def test_star_centre_is_the_only_prime_suspect(leaves):
    status = judge([("C", f"L{i}") for i in range(leaves)]).status
    assert status.pop("C") == PRIME
    assert set(status.values()) == {CLEARED}


def test_triangle_has_three_covers_and_no_prime_suspect():
    edges = [("A", "B"), ("B", "C"), ("A", "C")]
    assert len(minimum_covers(build_graph(edges), 100, 1000)) == 3
    assert set(judge(edges).status.values()) == {DISPUTED}


def test_exonerating_the_star_centre_accuses_every_leaf():
    verdict = judge([("C", "L1"), ("C", "L2"), ("C", "L3")], exonerated={"C"})
    assert verdict.status == {"C": EXONERATED, "L1": PRIME, "L2": PRIME, "L3": PRIME}
    assert verdict.accused_on_appeal == {"L1", "L2", "L3"}


def test_two_exonerated_devices_that_disagree_are_a_deadlock():
    verdict = judge([("A", "B"), ("B", "C")], exonerated={"A", "B"})
    assert verdict.deadlocks == [("A", "B")]
    assert verdict.status["C"] == PRIME


def test_exonerated_device_without_contradictions_changes_nothing():
    assert judge([("A", "B")], exonerated={"Z"}).status == {"A": DISPUTED, "B": DISPUTED}


def test_random_graphs_match_brute_force():
    rng = random.Random(1)
    for _ in range(300):
        nodes = [f"n{i}" for i in range(rng.randint(2, 8))]
        edges = [e for e in combinations(nodes, 2) if rng.random() < rng.uniform(0.2, 0.8)]
        if not edges:
            continue
        found = minimum_covers(build_graph(edges), 10_000, 1_000_000)
        assert len(found) == len(set(found)), "a cover was listed twice"
        assert set(found) == brute_force(edges)


def test_random_graphs_with_exonerations_match_brute_force():
    rng = random.Random(2)
    for _ in range(300):
        nodes = [f"n{i}" for i in range(rng.randint(3, 8))]
        edges = [e for e in combinations(nodes, 2) if rng.random() < 0.4]
        cleared = {n for n in nodes if rng.random() < 0.25}
        solvable = [e for e in edges if not set(e) <= cleared]
        if not solvable:
            continue
        devices = sorted({d for e in solvable for d in e})
        allowed = [d for d in devices if d not in cleared]
        for size in range(len(allowed) + 1):
            covers = [set(c) for c in combinations(allowed, size)
                      if all(a in c or b in c for a, b in solvable)]
            if covers:
                break
        status = judge(edges, cleared, cap=10_000).status
        for d in allowed:
            hits = sum(d in c for c in covers)
            expected = PRIME if hits == len(covers) else DISPUTED if hits else CLEARED
            assert status[d] == expected


def test_too_many_covers_is_unresolved_not_a_guess():
    # A long even path-like chain of triangles has 3^k minimum covers.
    edges = []
    for i in range(6):
        a, b, c = f"a{i}", f"b{i}", f"c{i}"
        edges += [(a, b), (b, c), (a, c)] + ([(f"c{i-1}", a)] if i else [])
    assert set(judge(edges, cap=10).status.values()) == {UNRESOLVED}
    assert set(judge(edges, budget=5).status.values()) == {UNRESOLVED}
