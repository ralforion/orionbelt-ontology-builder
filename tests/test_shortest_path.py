# SPDX-FileCopyrightText: RALFORION d.o.o.
#
# SPDX-License-Identifier: BUSL-1.1

"""Tests for the shortest-path search between two entities (issue #176)."""

from itertools import pairwise

import pytest

from ontology_manager import (
    PATH_EDGE_KINDS,
    PATH_ENTITY_KINDS,
    PATH_MAX_VISITED,
    OntologyManager,
    PathSearchLimitError,
    bfs_path,
    k_shortest_paths,
)
from orionbelt_ontology_builder.ui import (
    path_chain_text,
    path_edge_kinds,
    path_entity_kinds,
    path_highlight,
    path_nodes,
)

BASE = "http://test.org/ont#"


def cls(name):
    return ("class", f"{BASE}{name}")


def ind(name):
    return ("individual", f"{BASE}{name}")


@pytest.fixture
def path_om():
    """A graph whose entities are reachable by several different link kinds."""
    m = OntologyManager(base_uri=BASE)
    m.add_class("Agent")
    m.add_class("Person", parent="Agent")
    m.add_class("Organization", parent="Agent")
    m.add_class("Rock")
    m.add_object_property("worksFor", domain="Person", range_="Organization")
    m.add_individual("alice", "Person")
    m.add_individual("acme", "Organization")
    return m


# ---- the engine ---------------------------------------------------------


def test_finds_the_shortest_chain_of_subclass_links(path_om):
    hops = path_om.find_shortest_path(
        cls("Person"), cls("Organization"), kinds=("subclass",)
    )
    assert [h["relation"] for h in hops] == ["subClassOf", "subClassOf"]
    assert [h["target"] for h in hops] == [cls("Agent"), cls("Organization")]


def test_a_link_walked_against_its_direction_is_marked_as_such(path_om):
    hops = path_om.find_shortest_path(
        cls("Person"), cls("Organization"), kinds=("subclass",)
    )
    # Person subClassOf Agent is asserted from Person's side; Agent to
    # Organization is the same link read backwards.
    assert [h["forward"] for h in hops] == [True, False]


def test_an_object_property_is_a_shorter_route_than_the_hierarchy(path_om):
    # Two classes joined both by a shared parent and by a property's
    # domain/range: the property gets there in one hop, so that is the answer.
    assert [
        h["relation"]
        for h in path_om.find_shortest_path(cls("Person"), cls("Organization"))
    ] == ["worksFor"]
    assert (
        len(
            path_om.find_shortest_path(
                cls("Person"), cls("Organization"), kinds=("subclass",)
            )
        )
        == 2
    )


def test_no_path_between_disconnected_entities(path_om):
    assert path_om.find_shortest_path(cls("Person"), cls("Rock")) is None


def test_an_entity_reached_only_by_an_excluded_link_kind_is_unreachable(path_om):
    assert (
        path_om.find_shortest_path(cls("Person"), cls("Organization"), kinds=("skos",))
        is None
    )


def test_the_same_entity_twice_is_a_path_of_no_hops(path_om):
    assert path_om.find_shortest_path(cls("Person"), cls("Person")) == []


def test_an_unknown_entity_has_no_path(path_om):
    assert path_om.find_shortest_path(cls("Person"), cls("Nonexistent")) is None


def test_individuals_reach_each_other_through_their_classes(path_om):
    hops = path_om.find_shortest_path(ind("alice"), ind("acme"))
    assert [h["target"] for h in hops] == [
        cls("Person"),
        cls("Organization"),
        ind("acme"),
    ]
    assert [h["relation"] for h in hops] == ["type", "worksFor", "type"]


def test_an_asserted_relation_between_individuals_is_the_shorter_route(path_om):
    path_om.add_individual_property("alice", "worksFor", "acme")
    hops = path_om.find_shortest_path(ind("alice"), ind("acme"))
    assert [h["relation"] for h in hops] == ["worksFor"]


def test_skos_concepts_connect_through_broader(skos_om):
    hops = skos_om.find_shortest_path(("concept", "Dog"), ("concept", "Cat"))
    assert [h["relation"] for h in hops] == ["broader", "broader"]
    assert [h["target"] for h in hops] == [("concept", "Animal"), ("concept", "Cat")]


def test_restrictions_link_the_classes_they_are_applied_to(om):
    om.add_class("Wheel")
    om.add_class("Car")
    om.add_class("Boat")
    om.add_restriction("Car", "hasPart", "someValuesFrom", "Wheel")
    om.add_restriction("Boat", "hasPart", "someValuesFrom", "Wheel")
    src = ("class", str(om._uri("Car")))
    dst = ("class", str(om._uri("Boat")))
    hops = om.find_shortest_path(src, dst, kinds=("restrictions",))
    assert [h["relation"] for h in hops] == ["hasPart", "hasPart"]


def test_the_adjacency_is_undirected(path_om):
    adjacency = path_om.build_path_graph()
    assert cls("Agent") in adjacency[cls("Person")]
    assert cls("Person") in adjacency[cls("Agent")]


def test_a_search_that_settles_too_many_nodes_says_so_rather_than_no_path(path_om):
    """Reachable in two subclass hops, but not within a one-node budget.

    A bounded search must not answer "not connected": that is a wrong answer
    rather than a missing one, and these two demonstrably are connected.
    """
    with pytest.raises(PathSearchLimitError):
        path_om.find_shortest_path(
            cls("Person"), cls("Organization"), kinds=("subclass",), max_visited=1
        )


def test_entities_that_really_are_unconnected_still_answer_no_path(path_om):
    # Within budget and genuinely disconnected: None, not the limit error.
    assert path_om.find_shortest_path(cls("Person"), cls("Rock")) is None


def test_bfs_is_stable_when_several_routes_are_equally_short():
    # Two routes of the same length from a to d. Sorted neighbours make the
    # answer the same every time rather than whichever order the dict held.
    adjacency = {
        "a": {"b": ("via", True), "c": ("via", True)},
        "b": {"a": ("via", False), "d": ("via", True)},
        "c": {"a": ("via", False), "d": ("via", True)},
        "d": {"b": ("via", False), "c": ("via", False)},
    }
    first = bfs_path(adjacency, "a", "d")
    assert [h["target"] for h in first] == ["b", "d"]
    assert bfs_path(dict(reversed(list(adjacency.items()))), "a", "d") == first


# ---- the next-best routes (issue #353) ----------------------------------

# A square a-b-d / a-c-d with a long way round a-e-f-d and a dead end at g.
SQUARE = {
    "a": {"b": ("via", True), "c": ("via", True), "e": ("via", True)},
    "b": {"a": ("via", False), "d": ("via", True)},
    "c": {"a": ("via", False), "d": ("via", True), "g": ("via", True)},
    "d": {"b": ("via", False), "c": ("via", False), "f": ("via", False)},
    "e": {"a": ("via", False), "f": ("via", True)},
    "f": {"e": ("via", False), "d": ("via", True)},
    "g": {"c": ("via", False)},
}


def _chains(routes, source="a"):
    return [[source, *(hop["target"] for hop in route)] for route in routes]


def test_the_first_route_is_the_shortest_path():
    routes, cut = k_shortest_paths(SQUARE, "a", "d")
    assert routes[0] == bfs_path(SQUARE, "a", "d")
    assert not cut


def test_equally_short_routes_come_together_before_longer_ones():
    routes, _ = k_shortest_paths(SQUARE, "a", "d")
    assert _chains(routes) == [
        ["a", "b", "d"],
        ["a", "c", "d"],
        ["a", "e", "f", "d"],
    ]


def test_no_route_visits_an_entity_twice():
    routes, _ = k_shortest_paths(SQUARE, "a", "d", k=10)
    for chain in _chains(routes):
        assert len(chain) == len(set(chain))


def test_the_list_stops_at_k():
    routes, _ = k_shortest_paths(SQUARE, "a", "d", k=2)
    assert len(routes) == 2


def test_the_routes_are_the_same_whatever_order_the_adjacency_is_in():
    shuffled = dict(reversed(list(SQUARE.items())))
    assert k_shortest_paths(shuffled, "a", "d") == k_shortest_paths(SQUARE, "a", "d")


def test_unconnected_and_same_entity_answer_as_the_single_path_does():
    assert k_shortest_paths(SQUARE, "a", "zz") == (None, False)
    assert k_shortest_paths(SQUARE, "a", "a") == ([[]], False)


def test_a_budget_hit_on_the_first_route_still_raises():
    with pytest.raises(PathSearchLimitError):
        k_shortest_paths(SQUARE, "a", "f", max_visited=1)


def test_a_budget_hit_on_a_later_route_keeps_what_was_listed(monkeypatch):
    """The first route is exact; one search too many for the next-best ends
    the list there and says so, rather than raising or guessing."""
    import orionbelt_ontology_builder.ontology_manager as engine

    real = engine._bfs_chain
    calls = []

    def limited(*args, **kwargs):
        calls.append(1)
        if len(calls) > 1:
            raise PathSearchLimitError("gave up")
        return real(*args, **kwargs)

    monkeypatch.setattr(engine, "_bfs_chain", limited)
    routes, cut = engine.k_shortest_paths(SQUARE, "a", "d")
    assert _chains(routes) == [["a", "b", "d"]]
    assert cut


def test_the_later_routes_share_one_budget():
    """Not a fresh allowance per search: a long route costs a search per step
    for the next, which ran for seconds on a large graph (PR #532 review).
    Exhausted, the list ends at the routes already taken."""
    routes, cut = k_shortest_paths(SQUARE, "a", "d", alternatives_budget=2)
    assert _chains(routes) == [["a", "b", "d"]]
    assert cut


def test_a_long_route_does_not_cost_its_length_squared():
    """Every step used to slice and compare the whole route; a 50,000-step
    chain ran past 12 seconds before any search did (PR #532 review). Built up
    step by step it is one pass, well under a tenth of a second; the bound
    leaves room for a slow runner and still fails the quadratic version."""
    import time

    n = PATH_MAX_VISITED
    chain = {i: {} for i in range(n)}
    for i in range(n - 1):
        chain[i][i + 1] = ("via", True)
        chain[i + 1][i] = ("via", False)
    started = time.perf_counter()
    routes, cut = k_shortest_paths(chain, 0, n - 1, max_visited=n + 1)
    assert time.perf_counter() - started < 3
    assert [len(route) for route in routes] == [n - 1]
    assert not cut


def test_the_manager_lists_routes_over_the_ontology(path_om):
    """Person to Organization: up and down through Agent, or across worksFor."""
    routes, cut = path_om.find_paths(cls("Person"), cls("Organization"))
    assert not cut
    assert routes[0] == path_om.find_shortest_path(cls("Person"), cls("Organization"))
    assert len(routes) >= 2
    assert all(len(a) <= len(b) for a, b in pairwise(routes))


def test_every_declared_edge_kind_builds_an_adjacency(path_om):
    # A kind naming something build_path_graph does not handle would silently
    # walk nothing, and the page would report "no path" for a link on screen.
    for kind in PATH_EDGE_KINDS:
        assert isinstance(path_om.build_path_graph(kinds=(kind,)), dict)


# ---- raw triples between two named entities -----------------------------


def test_a_custom_predicate_between_two_classes_is_walked(path_om):
    """The gap the triples kind closes: a predicate asserted straight between
    two classes is drawn by the canvas and matched by no other kind here."""
    from rdflib import URIRef

    path_om.graph.add(
        (
            URIRef(f"{BASE}Rock"),
            URIRef(f"{BASE}nextItem"),
            URIRef(f"{BASE}Person"),
        )
    )
    hops = path_om.find_shortest_path(cls("Rock"), cls("Person"), kinds=("triples",))
    assert [h["relation"] for h in hops] == ["nextItem"]
    # And it is reachable with every kind in play, not only on its own.
    assert path_om.find_shortest_path(cls("Rock"), cls("Person")) == hops


def test_a_triple_to_a_node_that_is_not_an_entity_is_not_walked(path_om):
    """rdf:type owl:Class is on nearly every class. Walking it would put any
    two of them two hops apart and bury every relation that means something."""
    hops = path_om.find_shortest_path(cls("Rock"), cls("Person"), kinds=("triples",))
    assert hops is None


def test_a_triple_to_a_literal_is_not_walked(om):
    om.add_class("Lonely", label="A label nobody can walk through")
    om.add_class("Other", label="A label nobody can walk through")
    src = ("class", str(om._uri("Lonely")))
    dst = ("class", str(om._uri("Other")))
    assert om.find_shortest_path(src, dst, kinds=("triples",)) is None


def test_which_entities_a_triple_may_join_is_asked_for(path_om):
    """Classes switched off draw no class nodes, so a triple between two of
    them is not on screen and must not be walked either."""
    from rdflib import URIRef

    path_om.graph.add(
        (
            URIRef(f"{BASE}Rock"),
            URIRef(f"{BASE}nextItem"),
            URIRef(f"{BASE}Person"),
        )
    )
    assert (
        path_om.find_shortest_path(
            cls("Rock"),
            cls("Person"),
            kinds=("triples",),
            entity_kinds=("individual", "concept"),
        )
        is None
    )
    assert path_om.find_shortest_path(
        cls("Rock"), cls("Person"), kinds=("triples",), entity_kinds=("class",)
    )


def test_a_relation_with_a_proper_kind_keeps_its_own_name(path_om):
    """The triples pass runs last and never overwrites a link an earlier kind
    already named, so a subclass link still reads as subClassOf."""
    hops = path_om.find_shortest_path(cls("Person"), cls("Agent"))
    assert [h["relation"] for h in hops] == ["subClassOf"]


# ---- the compatibility shim ---------------------------------------------


def test_the_shim_names_the_path_api_explicitly():
    """``from ontology_manager import ...`` still works for the path API.

    Read out of the shim's source rather than by importing: the wildcard above
    the explicit list makes every public name resolve at runtime either way, so
    a symbol missing from the list is invisible to an import test — which is how
    it drifts from the convention in AGENTS.md.
    """
    import ast
    import pathlib

    tree = ast.parse(pathlib.Path("ontology_manager.py").read_text(encoding="utf-8"))
    listed = {
        alias.name
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom)
        for alias in node.names
        if alias.name != "*"
    }
    assert {
        "PATH_EDGE_KINDS",
        "PATH_ENTITY_KINDS",
        "PATH_MAX_VISITED",
        "PATH_MAX_ROUTES",
        "PathSearchLimitError",
        "bfs_path",
        "k_shortest_paths",
    } <= listed


# ---- the page helpers ---------------------------------------------------


def test_edge_kinds_follow_the_display_toggles():
    everything = path_edge_kinds(True, True, True, True, True, True)
    assert set(everything) == set(PATH_EDGE_KINDS)
    assert path_edge_kinds(False, True, False, False, False) == ()
    assert path_edge_kinds(True, False, False, False, False) == (
        "subclass",
        "class_relations",
    )


def test_triples_are_walked_only_with_the_triples_toggle_on():
    assert "triples" not in path_edge_kinds(True, True, True, True, True)
    assert "triples" in path_edge_kinds(True, True, True, True, True, True)


def test_entity_kinds_follow_the_display_toggles():
    assert path_entity_kinds(True, True, True) == PATH_ENTITY_KINDS
    assert path_entity_kinds(True, False, False) == ("class",)
    assert path_entity_kinds(False, False, False) == ()


def test_object_property_links_need_the_classes_they_join():
    # The canvas only draws a domain/range edge between two class nodes, so a
    # path must not be allowed to walk one when classes are switched off.
    assert "object_properties" not in path_edge_kinds(False, True, True, True, True)


def test_individual_links_need_their_own_toggles():
    assert "individual_relations" not in path_edge_kinds(True, True, True, False, True)
    assert "individual_types" not in path_edge_kinds(True, True, False, True, True)


def test_highlight_covers_the_path_nodes_and_the_links_between_them(path_om):
    src = cls("Person")
    hops = path_om.find_shortest_path(src, cls("Organization"), kinds=("subclass",))
    ids, pairs = path_highlight(hops, src)
    assert len(ids) == 3
    assert pairs == {frozenset(ids[:2]), frozenset(ids[1:])}


def test_a_path_to_the_same_entity_highlights_one_node_and_no_links():
    ids, pairs = path_highlight([], cls("Person"))
    assert len(ids) == 1
    assert pairs == set()


def test_the_chain_reads_each_link_in_the_direction_it_was_asserted(path_om):
    src = cls("Person")
    hops = path_om.find_shortest_path(src, cls("Organization"), kinds=("subclass",))
    labels = {
        cls("Person"): "Class: Person",
        cls("Agent"): "Class: Agent",
        cls("Organization"): "Class: Organization",
    }
    assert path_chain_text(hops, src, labels) == (
        "Class: Person —subClassOf→ Class: Agent ←subClassOf— Class: Organization"
    )


def test_the_chain_falls_back_to_the_reference_for_an_unlabelled_entity(path_om):
    src = cls("Person")
    hops = path_om.find_shortest_path(src, cls("Organization"), kinds=("subclass",))
    assert f"{BASE}Agent" in path_chain_text(hops, src, {})


def test_a_path_of_no_hops_is_still_named(path_om):
    assert path_chain_text([], cls("Person"), {cls("Person"): "Class: Person"}) == (
        "Class: Person"
    )


def test_path_nodes_start_at_the_source(path_om):
    src = cls("Person")
    hops = path_om.find_shortest_path(src, cls("Organization"), kinds=("subclass",))
    assert path_nodes(hops, src)[0] == src
    assert path_nodes([], src) == [src]
