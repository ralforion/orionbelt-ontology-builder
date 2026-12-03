# SPDX-FileCopyrightText: RALFORION d.o.o.
#
# SPDX-License-Identifier: BUSL-1.1

"""Tests for the read-only SPARQL console engine."""

import os
import subprocess
import sys
import time

import pytest
from rdflib import XSD, BNode, Graph, Literal, Namespace, URIRef

from orionbelt_ontology_builder import sparql

EX = Namespace("http://example.org/")


def _cartesian_graph(n=300):
    """A graph small enough to build instantly, big enough that a three-way
    cartesian product over it cannot finish."""
    g = Graph()
    for i in range(n):
        g.add((EX[f"s{i}"], EX.p, Literal(i)))
    return g


# --- read-only enforcement -------------------------------------------------


@pytest.mark.parametrize(
    "query",
    [
        "INSERT DATA { <http://a> <http://b> <http://c> }",
        "DELETE WHERE { ?s ?p ?o }",
        "DROP ALL",
        "CLEAR GRAPH <http://g>",
        "LOAD <http://elsewhere.example/data.ttl>",
    ],
)
def test_updates_are_rejected(populated_om, query):
    with pytest.raises(sparql.QueryNotAllowed):
        sparql.run_query(populated_om.graph, query)


@pytest.mark.parametrize(
    "query",
    [
        "SELECT * WHERE { ?s ?p ?o }",
        "ASK { ?s ?p ?o }",
        "CONSTRUCT { ?s ?p ?o } WHERE { ?s ?p ?o }",
        "DESCRIBE <http://test.org/ont#Person>",
    ],
)
def test_read_only_forms_are_accepted(populated_om, query):
    result = sparql.run_query(populated_om.graph, query)
    assert result.form in sparql.READ_ONLY_FORMS


def test_update_message_distinguishes_itself_from_a_typo(populated_om):
    with pytest.raises(sparql.QueryNotAllowed, match="read-only"):
        sparql.run_query(populated_om.graph, "DELETE WHERE { ?s ?p ?o }")
    with pytest.raises(sparql.QuerySyntaxError):
        sparql.run_query(populated_om.graph, "SELECT * WHERE { ?s ?p")


def test_empty_query_is_a_syntax_error(populated_om):
    with pytest.raises(sparql.QuerySyntaxError):
        sparql.run_query(populated_om.graph, "   ")


def test_the_engine_s_own_wording_is_marked_as_such(populated_om):
    """What the page shows in a copyable block hangs off this flag (#399)."""
    with pytest.raises(sparql.QuerySyntaxError) as caught:
        sparql.run_query(populated_om.graph, "SELECT * WHERE { ?s ?p")
    assert caught.value.engine_text
    assert "Expected" in str(caught.value)


@pytest.mark.parametrize(
    "query",
    [
        "   ",  # ours: "Enter a query to run."
        "DELETE WHERE { ?s ?p ?o }",  # ours: the console is read-only
        "SELECT * WHERE { SERVICE <http://x/> { ?s ?p ?o } }",  # ours: no SERVICE
    ],
)
def test_our_own_wording_is_not(populated_om, query):
    with pytest.raises(sparql.QueryError) as caught:
        sparql.run_query(populated_om.graph, query)
    assert not caught.value.engine_text


def test_a_query_cannot_mutate_the_ontology(populated_om):
    before = len(populated_om.graph)
    sparql.run_query(populated_om.graph, "CONSTRUCT { ?s ?p ?o } WHERE { ?s ?p ?o }")
    assert len(populated_om.graph) == before


def test_the_bounded_store_refuses_writes(populated_om):
    store = sparql._DeadlineStore(populated_om.graph.store, time.monotonic() + 60)
    with pytest.raises(sparql.QueryNotAllowed):
        store.add((EX.a, EX.b, EX.c), None)
    with pytest.raises(sparql.QueryNotAllowed):
        store.remove((None, None, None), None)


def test_service_is_rejected(populated_om):
    with pytest.raises(sparql.QueryNotAllowed, match="SERVICE"):
        sparql.run_query(
            populated_om.graph,
            "SELECT * WHERE { SERVICE <http://dbpedia.org/sparql> { ?s ?p ?o } }",
        )


def test_values_only_blowup_is_rejected(populated_om):
    vals = " ".join(str(i) for i in range(400))
    query = (
        f"SELECT * WHERE {{ VALUES ?a {{ {vals} }} VALUES ?b {{ {vals} }} "
        f"VALUES ?c {{ {vals} }} }}"
    )
    with pytest.raises(sparql.QueryNotAllowed, match="VALUES"):
        sparql.run_query(populated_om.graph, query)


def test_small_values_query_still_runs(populated_om):
    result = sparql.run_query(
        populated_om.graph, "SELECT * WHERE { VALUES ?a { 1 2 3 } }"
    )
    assert result.row_count == 3


# --- results ---------------------------------------------------------------


def test_select_returns_columns_and_rows(populated_om):
    result = sparql.run_query(
        populated_om.graph,
        "SELECT ?c WHERE { ?c a <http://www.w3.org/2002/07/owl#Class> }",
    )
    assert result.columns == ["c"]
    assert URIRef("http://test.org/ont#Person") in {row[0] for row in result.rows}
    # The table shows the ontology's own entities the way Turtle writes them:
    # its namespace is bound to the empty prefix.
    assert ":Person" in sparql.table_columns(result)["c"]


def test_ask_returns_a_boolean(populated_om):
    yes = sparql.run_query(populated_om.graph, "ASK { ?s ?p ?o }")
    no = sparql.run_query(populated_om.graph, "ASK { <http://nope.example/x> ?p ?o }")
    assert yes.ask is True
    assert no.ask is False


def test_construct_returns_a_graph(populated_om):
    result = sparql.run_query(
        populated_om.graph,
        "CONSTRUCT { ?s ?p ?o } WHERE { ?s ?p ?o }",
        max_rows=sparql.MAX_ROWS_CEILING,
    )
    assert result.graph is not None
    assert len(result.graph) == len(populated_om.graph)
    assert result.columns == ["subject", "predicate", "object"]


def test_each_row_carries_the_uris_it_names(populated_om):
    """For "Show on graph" (issue #395): the URIs each row names, in column
    order, without literals or blanks."""
    result = sparql.run_query(
        populated_om.graph,
        "SELECT ?c ?parent ?label WHERE { ?c rdfs:subClassOf ?parent ; "
        "rdfs:label ?label }",
    )
    ont = "http://test.org/ont#"
    assert result.row_uris == [[f"{ont}Employee", f"{ont}Person"]]


def test_an_unbound_column_names_nothing(populated_om):
    result = sparql.run_query(
        populated_om.graph,
        "SELECT ?c ?parent WHERE { ?c a owl:Class "
        "OPTIONAL { ?c rdfs:subClassOf ?parent } } ORDER BY ?c",
    )
    ont = "http://test.org/ont#"
    assert [f"{ont}Organization"] in result.row_uris
    assert len(result.row_uris) == len(result.rows)


def test_a_constructed_triple_names_its_subject_predicate_and_object(populated_om):
    result = sparql.run_query(
        populated_om.graph,
        "CONSTRUCT { ?c rdfs:subClassOf ?p } WHERE { ?c rdfs:subClassOf ?p }",
    )
    ont = "http://test.org/ont#"
    assert result.row_uris == [
        [
            f"{ont}Employee",
            "http://www.w3.org/2000/01/rdf-schema#subClassOf",
            f"{ont}Person",
        ]
    ]


def test_ontology_prefixes_resolve_without_a_prefix_clause(populated_om):
    """The ontology's own bindings are offered to the parser, so a user can
    write ``owl:Class`` without redeclaring it."""
    result = sparql.run_query(populated_om.graph, "SELECT ?c WHERE { ?c a owl:Class }")
    assert result.row_count > 0


def test_running_a_query_does_not_add_prefixes_to_the_ontology(populated_om):
    """rdflib's URI shortening binds generated ``ns1:`` prefixes as a side
    effect; the console must not leave those on the user's ontology."""
    before = set(populated_om.graph.namespaces())
    sparql.run_query(populated_om.graph, "SELECT * WHERE { ?s ?p ?o }")
    assert set(populated_om.graph.namespaces()) == before


def test_language_tagged_literals_keep_their_tag(om):
    om.graph.add((EX.a, EX.label, Literal("Chien", lang="fr")))
    result = sparql.run_query(
        om.graph, "SELECT ?o WHERE { ?s <http://example.org/label> ?o }"
    )
    assert result.rows == [[Literal("Chien", lang="fr")]]
    assert sparql.table_columns(result) == {"o": ["Chien@fr"]}


def test_format_term_prefers_the_most_specific_namespace():
    prefixes = [("ex", "http://example.org/"), ("exsub", "http://example.org/sub/")]
    prefixes.sort(key=lambda item: len(item[1]), reverse=True)
    assert sparql.format_term(URIRef("http://example.org/sub/A"), prefixes) == "exsub:A"


def test_format_term_keeps_the_colon_for_the_default_prefix():
    assert (
        sparql.format_term(
            URIRef("http://example.org/A"), [("", "http://example.org/")]
        )
        == ":A"
    )


def test_format_term_leaves_an_unshortenable_uri_alone():
    assert (
        sparql.format_term(
            URIRef("http://other.example/A"), [("ex", "http://example.org/")]
        )
        == "http://other.example/A"
    )


# --- the row cap -----------------------------------------------------------


def test_row_cap_truncates_and_says_so(populated_om):
    result = sparql.run_query(
        populated_om.graph, "SELECT * WHERE { ?s ?p ?o }", max_rows=3
    )
    assert result.row_count == 3
    assert result.truncated is True


def test_row_cap_not_flagged_when_everything_fits(populated_om):
    result = sparql.run_query(
        populated_om.graph,
        "SELECT * WHERE { ?s ?p ?o }",
        max_rows=sparql.MAX_ROWS_CEILING,
    )
    assert result.truncated is False
    assert result.row_count == len(populated_om.graph)


def test_row_cap_applies_to_construct(populated_om):
    result = sparql.run_query(
        populated_om.graph, "CONSTRUCT { ?s ?p ?o } WHERE { ?s ?p ?o }", max_rows=2
    )
    assert result.truncated is True
    assert result.graph is not None
    assert len(result.graph) == 2


def test_row_cap_is_clamped_to_the_ceiling(populated_om):
    result = sparql.run_query(
        populated_om.graph, "SELECT * WHERE { ?s ?p ?o }", max_rows=10**9
    )
    assert result.truncated is False


# --- the deadline ----------------------------------------------------------


def test_a_query_that_never_yields_a_row_is_still_interrupted():
    """The case a deadline on result iteration cannot catch: ORDER BY consumes
    the whole join before yielding anything, so the interrupt has to come from
    inside the store."""
    graph = _cartesian_graph()
    started = time.monotonic()
    result = sparql.run_query(
        graph,
        "SELECT * WHERE { ?a ?b ?c . ?d ?e ?f . ?g ?h ?i } ORDER BY ?c",
        timeout_seconds=1,
    )
    elapsed = time.monotonic() - started
    assert result.timed_out is True
    assert result.rows == []
    assert elapsed < 20, f"deadline did not interrupt promptly ({elapsed:.1f}s)"


def test_a_union_query_is_interrupted():
    """The common case, and the one a row cap cannot touch.

    rdflib's ``evalUnion`` is not a generator: it appends both branches into a
    list and returns it, so every query containing a UNION is fully evaluated
    before its first row exists. Only the store deadline can stop one.
    """
    graph = _cartesian_graph()
    started = time.monotonic()
    result = sparql.run_query(
        graph,
        """
        SELECT ?x WHERE {
          { ?x ?p ?o }
          UNION
          { ?a ?b ?c . ?d ?e ?f . ?x ?g ?h }
        }
        """,
        timeout_seconds=1,
    )
    elapsed = time.monotonic() - started
    assert result.timed_out is True
    assert result.rows == [], "a UNION yields nothing until it is fully evaluated"
    assert elapsed < 20, f"deadline did not interrupt promptly ({elapsed:.1f}s)"


def test_a_streaming_runaway_is_interrupted(populated_om):
    graph = _cartesian_graph()
    result = sparql.run_query(
        graph, "SELECT * WHERE { ?a ?b ?c . ?d ?e ?f . ?g ?h ?i }", timeout_seconds=1
    )
    assert result.timed_out or result.truncated


def test_a_normal_query_is_not_flagged(populated_om):
    result = sparql.run_query(populated_om.graph, "SELECT * WHERE { ?s ?p ?o }")
    assert result.timed_out is False
    assert result.truncated is False
    assert result.elapsed >= 0


def test_the_bounded_store_returns_the_same_rows_as_the_plain_graph(populated_om):
    query = "SELECT ?s ?p ?o WHERE { ?s ?p ?o }"
    direct = {tuple(str(t) for t in row) for row in populated_om.graph.query(query)}
    viaconsole = sparql.run_query(
        populated_om.graph, query, max_rows=sparql.MAX_ROWS_CEILING
    )
    assert len(viaconsole.rows) == len(direct)


def test_timeout_is_clamped_to_the_ceiling(populated_om):
    result = sparql.run_query(
        populated_om.graph, "SELECT * WHERE { ?s ?p ?o }", timeout_seconds=10**6
    )
    assert result.timed_out is False


# --- csv export ------------------------------------------------------------


def test_rows_to_csv_round_trips():
    csv_text = sparql.rows_to_csv(["a", "b"], [[Literal(1), Literal(2)]])
    assert csv_text.splitlines() == ["a,b", "1,2"]


def test_csv_follows_the_sparql_results_format():
    """Full IRIs, a literal's text without its tag or datatype, ``_:`` blank
    nodes, and an empty field for unbound: readable without the ontology's
    prefixes, which the file does not carry."""
    blank = BNode("b0")
    csv_text = sparql.rows_to_csv(
        ["s", "label", "n", "x"],
        [
            [EX.a, Literal("Chien", lang="fr"), Literal(42), None],
            [blank, Literal("a, b"), Literal("1.5", datatype=XSD.decimal), None],
        ],
    )
    assert csv_text.split("\r\n") == [
        "s,label,n,x",
        "http://example.org/a,Chien,42,",
        '_:b0,"a, b",1.5,',
        "",
    ]


# --- typed results ---------------------------------------------------------


def _typed_result(om):
    om.graph.add((EX.a, EX.label, Literal("Alpha", lang="en")))
    om.graph.add((EX.a, EX.size, Literal(3)))
    om.graph.add((EX.b, EX.size, Literal("2.5", datatype=XSD.decimal)))
    om.graph.add((EX.b, EX.flag, Literal(True)))
    return sparql.run_query(
        om.graph,
        "PREFIX ex: <http://example.org/> SELECT ?s ?label ?size ?flag WHERE { "
        "?s ex:size ?size OPTIONAL { ?s ex:label ?label } "
        "OPTIONAL { ?s ex:flag ?flag } } ORDER BY ?s",
    )


def test_rows_keep_the_terms_the_query_bound(om):
    """Formatting is left to each use, so nothing is lost before it: the
    datatype, the language tag, the full IRI, and unbound as None."""
    result = _typed_result(om)
    assert result.rows == [
        [EX.a, Literal("Alpha", lang="en"), Literal(3), None],
        [EX.b, None, Literal("2.5", datatype=XSD.decimal), Literal(True)],
    ]


def test_a_count_is_a_number():
    result = sparql.run_query(
        _cartesian_graph(42), "SELECT (COUNT(*) AS ?n) WHERE { ?s ?p ?o }"
    )
    assert sparql.table_columns(result) == {"n": [42]}
    assert result.table == {"n": [42]}, "the page's copy, worked out once"
    assert sparql.json_cell(result.rows[0][0]) == 42


def test_the_table_has_numeric_columns_and_shows_unbound_apart(om):
    """A column of numbers sorts as numbers ("10" sorted before "9" as text).
    Unbound is None, not the empty string a literal can be."""
    table = sparql.table_columns(_typed_result(om))
    assert table["size"] == [3, 2.5]
    assert table["label"] == ["Alpha@en", None]
    assert table["flag"] == [None, "true"]


def test_a_column_that_is_not_all_numbers_stays_text(om):
    om.graph.add((EX.a, EX.v, Literal(5)))
    om.graph.add((EX.b, EX.v, Literal("five")))
    om.graph.add((EX.c, EX.v, Literal(2**70)))
    result = sparql.run_query(
        om.graph,
        "SELECT ?v WHERE { ?s <http://example.org/v> ?v FILTER(isNumeric(?v)) } "
        "ORDER BY ?v",
    )
    assert sparql.table_columns(result) == {"v": ["5", str(2**70)]}, (
        "a whole number the table cannot show is shown as text"
    )
    mixed = sparql.run_query(
        om.graph, "SELECT ?v WHERE { ?s <http://example.org/v> ?v } ORDER BY ?s"
    )
    assert sparql.table_columns(mixed) == {"v": ["5", "five", str(2**70)]}


def _table(query):
    return sparql.table_columns(sparql.run_query(Graph(), query))


@pytest.mark.parametrize(
    ("values", "expected"),
    [
        ("9007199254740991 -9007199254740991", [9007199254740991, -9007199254740991]),
        ("9007199254740991 2.5", [9007199254740991, 2.5]),
        # Streamlit's renderer refuses a whole number past 2**53 - 1, and a
        # float column would round one.
        ("9007199254740992", ["9007199254740992"]),
        ("-9007199254740993", ["-9007199254740993"]),
        ("9007199254740993 2.5", ["9007199254740993", "2.5"]),
        # Every double this large is a whole number.
        ("1e20 2.5", ["1e+20", "2.5"]),
    ],
)
def test_a_column_is_numeric_only_if_the_table_shows_every_number(values, expected):
    assert _table(f"SELECT ?v WHERE {{ VALUES ?v {{ {values} }} }}") == {"v": expected}


@pytest.mark.parametrize(
    "value",
    [
        "9007199254740993.0",  # no float is this decimal
        '"sNaN"^^xsd:decimal',  # float() raises on it
        '"128"^^xsd:byte',  # ill-typed: out of the byte range
    ],
)
def test_a_number_the_table_would_change_is_shown_as_text(value):
    table = _table(f"SELECT ?v WHERE {{ VALUES ?v {{ {value} 1 }} }}")
    assert table["v"][1] == "1", "the column is text"


@pytest.mark.parametrize(
    ("term", "expected"),
    [
        (None, None),
        (EX.a, "http://example.org/a"),
        (BNode("b0"), "_:b0"),
        (Literal("plain"), "plain"),
        (Literal("typed", datatype=XSD.string), "typed"),
        (Literal("Chien", lang="fr"), {"value": "Chien", "lang": "fr"}),
        (Literal(42), 42),
        (Literal("007", datatype=XSD.int), 7),
        (Literal("2.50", datatype=XSD.decimal), 2.5),
        (Literal("0.1", datatype=XSD.decimal), 0.1),
        (Literal("1e3", datatype=XSD.double), 1000.0),
        (Literal(True), True),
        (Literal("0", datatype=XSD.boolean), False),
        (
            Literal("2026-12-03", datatype=XSD.date),
            {"value": "2026-12-03", "datatype": str(XSD.date)},
        ),
        (
            # Unnormalized, or rdflib would write it ``nan``.
            Literal("NaN", datatype=XSD.double, normalize=False),
            {"value": "NaN", "datatype": str(XSD.double)},
        ),
        (
            Literal("many", datatype=XSD.integer),
            {"value": "many", "datatype": str(XSD.integer)},
        ),
        # In the lexical space of xsd:integer, outside the value space of
        # xsd:byte: a Python int all the same.
        (
            Literal("128", datatype=XSD.byte),
            {"value": "128", "datatype": str(XSD.byte)},
        ),
        # No float is these, so a JSON number would be another value.
        (
            Literal("9007199254740993.0", datatype=XSD.decimal),
            {"value": "9007199254740993.0", "datatype": str(XSD.decimal)},
        ),
        (
            Literal("1.333333333333333333333333333", datatype=XSD.decimal),
            {"value": "1.333333333333333333333333333", "datatype": str(XSD.decimal)},
        ),
        # Python's Decimal reads these; float() refuses the signaling one.
        (
            Literal("sNaN", datatype=XSD.decimal),
            {"value": "sNaN", "datatype": str(XSD.decimal)},
        ),
        (
            Literal("NaN", datatype=XSD.decimal),
            {"value": "NaN", "datatype": str(XSD.decimal)},
        ),
    ],
)
def test_json_cells_are_typed(term, expected):
    """NaN and an ill-typed value keep their text: JSON has no NaN, and "many"
    is not a number whatever its datatype says."""
    cell = sparql.json_cell(term)
    assert cell == expected
    assert type(cell) is type(expected)


def test_an_ill_typed_value_a_query_wrote_keeps_its_datatype():
    """rdflib checks a literal only when it builds it from text: one a query
    writes has ``ill_typed`` None, and would come out as 128 and false."""
    result = sparql.run_query(
        Graph(),
        'SELECT ?b ?y WHERE { VALUES (?b ?y) { ("128"^^xsd:byte "yes"^^xsd:boolean) } }',
    )
    assert [sparql.json_cell(term) for term in result.rows[0]] == [
        {"value": "128", "datatype": str(XSD.byte)},
        {"value": "yes", "datatype": str(XSD.boolean)},
    ]


def test_an_ill_typed_boolean_is_not_read_as_false():
    """rdflib reads any boolean it cannot parse as False. Unnormalized, or it
    would also rewrite the text to ``false``."""
    with pytest.warns(UserWarning, match="weird boolean"):
        term = Literal("yes", datatype=XSD.boolean, normalize=False)
    assert sparql.json_cell(term) == {"value": "yes", "datatype": str(XSD.boolean)}


# --- dataset clauses -------------------------------------------------------


@pytest.mark.parametrize(
    "query",
    [
        "SELECT * FROM <http://no-such.example/g> WHERE { ?s ?p ?o }",
        "SELECT * FROM NAMED <http://no-such.example/g> WHERE { ?s ?p ?o }",
        "CONSTRUCT { ?s ?p ?o } FROM <http://no-such.example/g> WHERE { ?s ?p ?o }",
        "ASK FROM <http://no-such.example/g> { ?s ?p ?o }",
        "DESCRIBE ?s FROM <http://no-such.example/g> WHERE { ?s ?p ?o }",
    ],
)
def test_dataset_clauses_are_rejected(populated_om, query):
    """rdflib evaluates these against the graph it is given and ignores the
    clause, so every one of them silently answered from the loaded ontology
    under another graph's name — right-looking rows for a question nobody
    asked. Refused rather than answered wrongly.
    """
    with pytest.raises(sparql.QueryNotAllowed, match="FROM"):
        sparql.run_query(populated_om.graph, query)


def test_a_query_without_a_dataset_clause_is_unaffected(populated_om):
    result = sparql.run_query(populated_om.graph, "SELECT * WHERE { ?s ?p ?o }")
    assert result.row_count == len(populated_om.graph)


# --- column ordering -------------------------------------------------------


def test_select_star_columns_follow_query_order(populated_om):
    result = sparql.run_query(populated_om.graph, "SELECT * WHERE { ?s ?p ?o }")
    assert result.columns == ["s", "p", "o"]


def test_select_star_column_order_is_stable_across_processes():
    """The bug this fixes: rdflib builds SELECT *'s projection from a set, so
    hash randomisation reordered the columns between runs and two exports of
    the same query could disagree. Run in subprocesses because a single
    interpreter has one hash seed for its lifetime.
    """
    script = (
        "from rdflib import Graph, Literal, Namespace;"
        "from orionbelt_ontology_builder import sparql;"
        "EX = Namespace('http://e.org/');"
        "g = Graph();"
        "g.add((EX.a, EX.p, Literal('x')));"
        "print(sparql.run_query(g, 'SELECT * WHERE { ?alpha ?beta ?gamma }').columns)"
    )
    seen = set()
    for seed in ("0", "1", "2", "42"):
        env = {**os.environ, "PYTHONHASHSEED": seed}
        out = subprocess.run(
            [sys.executable, "-c", script],
            capture_output=True,
            text=True,
            env=env,
            check=True,
        )
        seen.add(out.stdout.strip())
    assert len(seen) == 1, f"column order varied by hash seed: {seen}"
    assert seen.pop() == "['alpha', 'beta', 'gamma']"


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("SELECT ?o ?s WHERE { ?s ?p ?o }", ["o", "s"]),
        ("SELECT ?p ?s WHERE { ?s ?p ?o }", ["p", "s"]),
        (
            "SELECT ?p (COUNT(?s) AS ?n) WHERE { ?s ?p ?o } GROUP BY ?p",
            ["p", "n"],
        ),
    ],
)
def test_an_explicit_projection_keeps_the_users_order(populated_om, query, expected):
    """Only SELECT * may be reordered. The order the user wrote lives solely in
    the projection — the algebra keeps no record of the SELECT clause — so
    ordering an explicit projection against the pattern would rewrite it.
    """
    assert sparql.run_query(populated_om.graph, query).columns == expected


def test_reordering_keeps_each_value_under_its_own_column():
    """Reordering the header without reordering the cells would mislabel every
    row, which is worse than the unstable order it replaces."""
    graph = Graph()
    graph.add((EX.subj, EX.pred, Literal("the object")))
    result = sparql.run_query(graph, "SELECT * WHERE { ?s ?p ?o }")
    row = dict(zip(result.columns, result.rows[0], strict=True))
    assert row["s"] == EX.subj
    assert row["p"] == EX.pred
    assert row["o"] == Literal("the object")


def test_ordered_vars_places_unknown_variables_last_by_name():
    """Nothing is dropped, and a variable the walk cannot place still lands in
    a deterministic spot rather than a hash-ordered one."""
    from rdflib import Variable

    var_order = sparql.prepare("SELECT * WHERE { ?s ?p ?o }", {}).var_order
    given = [Variable("zeta"), Variable("o"), Variable("alpha"), Variable("s")]
    ordered = sparql.ordered_vars(var_order, given, select_star=True)
    assert [str(v) for v in ordered] == ["s", "o", "alpha", "zeta"]
    assert sorted(str(v) for v in ordered) == sorted(str(v) for v in given)


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        # A variable bound after a pattern comes after it. The algebra puts the
        # operator that introduces it *above* that pattern, so an algebra walk
        # reported it first; the parse tree has no such inversion.
        ("SELECT * WHERE { ?s ?p ?o . BIND(?o AS ?x) }", ["s", "p", "o", "x"]),
        ("SELECT * WHERE { VALUES ?z { 1 } BIND(2 AS ?a) }", ["z", "a"]),
        # ... and one bound before a pattern still comes first, which a fix
        # that merely visited Extend's child first would have inverted.
        ("SELECT * WHERE { BIND(1 AS ?first) ?s ?p ?o }", ["first", "s", "p", "o"]),
        (
            "SELECT * WHERE { ?s ?p ?o OPTIONAL { ?o ?q ?r } }",
            ["s", "p", "o", "q", "r"],
        ),
        (
            "SELECT * WHERE { { ?a ?b ?c } UNION { ?d ?e ?f } }",
            ["a", "b", "c", "d", "e", "f"],
        ),
    ],
)
def test_select_star_follows_source_order_through_binding_forms(query, expected):
    graph = Graph()
    graph.add((EX.s, EX.p, Literal(1)))
    assert sparql.run_query(graph, query).columns == expected


def test_a_variable_named_only_in_a_comment_or_string_does_not_reorder():
    """The order is read off the parse tree, not the query text, so text that
    merely looks like a variable is not one."""
    graph = Graph()
    graph.add((EX.s, EX.p, Literal("?zzz")))
    query = """
        # ?zzz is mentioned here and is not a binding
        SELECT * WHERE { ?s ?p ?o . FILTER(?o != "?zzz") }
    """
    assert sparql.run_query(graph, query).columns == ["s", "p", "o"]
