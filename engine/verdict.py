"""Find the smallest sets of liars that explain every contradiction.

In each contradiction at least one end is lying. A set of devices that touches
every contradiction is therefore a possible set of liars, known in graph theory
as a vertex cover. We assume the simplest story and look for the smallest ones.

Minimum vertex cover is NP-hard, so this search can take exponential time on a
large tangled graph. Contradiction graphs are small in practice, and a budget
turns the bad cases into an honest "unresolved".
"""

from dataclasses import dataclass, field

PRIME = "prime"
DISPUTED = "disputed"
CLEARED = "cleared"
UNRESOLVED = "unresolved"
EXONERATED = "exonerated"

Edge = tuple[str, str]
Graph = dict[str, set[str]]


class TooHard(Exception):
    """Too many minimum covers, or too much search, to give an exact answer."""


@dataclass
class Verdict:
    status: dict[str, str] = field(default_factory=dict)
    # Contradictions between two exonerated devices: both passed, yet they disagree.
    deadlocks: list[Edge] = field(default_factory=list)
    # Devices accused only because everyone they contradict was exonerated.
    accused_on_appeal: set[str] = field(default_factory=set)


def build_graph(edges: list[Edge]) -> Graph:
    graph: Graph = {}
    for a, b in edges:
        graph.setdefault(a, set()).add(b)
        graph.setdefault(b, set()).add(a)
    return graph


def components(graph: Graph) -> list[Graph]:
    """Split into independent parts, since disputes that never touch do not interact."""
    unseen, parts = set(graph), []
    while unseen:
        stack, members = [min(unseen)], set()
        while stack:
            node = stack.pop()
            if node not in members:
                members.add(node)
                stack.extend(graph[node] - members)
        unseen -= members
        parts.append({node: set(graph[node]) for node in members})
    return parts


def without(graph: Graph, removed: set[str]) -> Graph:
    """The graph left once `removed` are assumed liars. Settled devices drop out."""
    rest = {n: peers - removed for n, peers in graph.items() if n not in removed}
    return {n: peers for n, peers in rest.items() if peers}


def lower_bound(graph: Graph) -> int:
    """Edges that share no device each need their own liar, so count a set of them."""
    used: set[str] = set()
    count = 0
    for node in sorted(graph):
        if node in used:
            continue
        partner = next((p for p in sorted(graph[node]) if p not in used), None)
        if partner is not None:
            used |= {node, partner}
            count += 1
    return count


def minimum_covers(graph: Graph, cap: int, budget: int) -> list[frozenset[str]]:
    """All smallest vertex covers of a graph, by branch and bound.

    Tries size k = lower bound, then k + 1, and so on. The first size that works
    is the minimum, and the search at that size lists every cover of that size.
    """
    steps = 0
    covers: list[frozenset[str]] = []

    def search(rest: Graph, chosen: frozenset[str], room: int) -> None:
        nonlocal steps
        steps += 1
        if steps > budget:
            raise TooHard("search budget spent")
        if not rest:
            covers.append(chosen)
            if len(covers) > cap:
                raise TooHard("too many minimum covers")
            return
        if lower_bound(rest) > room:
            return
        # Branch on the busiest device: either it lies, or everyone it contradicts
        # does. The two cases never overlap, so no cover is listed twice.
        node = max(rest, key=lambda n: (len(rest[n]), n))
        search(without(rest, {node}), chosen | {node}, room - 1)
        peers = rest[node]
        if len(peers) <= room:
            search(without(rest, peers), chosen | peers, room - len(peers))

    size = lower_bound(graph)
    while not covers:
        search(graph, frozenset(), size)
        size += 1
    return covers


def judge(
    edges: list[Edge], exonerated: set[str] = frozenset(), cap: int = 200, budget: int = 50_000
) -> Verdict:
    """Label every device that appears in a contradiction."""
    verdict = Verdict()
    verdict.deadlocks = [e for e in edges if e[0] in exonerated and e[1] in exonerated]
    graph = build_graph([e for e in edges if e not in verdict.deadlocks])

    # If a device is known to be honest, whoever contradicts it must be the liar.
    forced = {peer for d in exonerated if d in graph for peer in graph[d]}
    verdict.accused_on_appeal = forced
    rest = without(graph, forced)

    for node in graph:
        verdict.status[node] = CLEARED
    for node in forced:
        verdict.status[node] = PRIME
    for part in components(rest):
        verdict.status.update(_judge_component(part, cap, budget))
    for device in {d for edge in edges for d in edge} & set(exonerated):
        verdict.status[device] = EXONERATED
    return verdict


def _judge_component(graph: Graph, cap: int, budget: int) -> dict[str, str]:
    try:
        covers = minimum_covers(graph, cap, budget)
    except TooHard:
        return {node: UNRESOLVED for node in graph}
    in_all = frozenset.intersection(*covers)
    in_any = frozenset.union(*covers)
    return {
        node: PRIME if node in in_all else DISPUTED if node in in_any else CLEARED
        for node in graph
    }
