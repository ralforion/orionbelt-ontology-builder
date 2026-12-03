# SPDX-FileCopyrightText: RALFORION d.o.o.
#
# SPDX-License-Identifier: BUSL-1.1

"""The SPARQL page runs a query, reports limits, and refuses to write.

The engine's own guarantees are covered in test_sparql.py; these check that the
page is wired to them — that a query typed into the text area reaches
``run_query`` with the page's limits, and that what comes back is shown rather
than swallowed.
"""

import os

import pytest
from streamlit.testing.v1 import AppTest

from orionbelt_ontology_builder import ui
from orionbelt_ontology_builder.ontology_manager import OntologyManager
from orionbelt_ontology_builder.views.sparql import EXAMPLE_QUERIES, _prefix_rows


def _script():
    import os

    import streamlit as st

    from orionbelt_ontology_builder import app
    from orionbelt_ontology_builder.ontology_manager import OntologyManager

    if "ontology" not in st.session_state:
        om = OntologyManager()
        om.add_class("Bicycle", label="Bicycle")
        om.add_class("Wheel", label="Wheel")
        om.add_class("Tandem", parent="Bicycle", label="Tandem")
        st.session_state.ontology = om
        st.session_state["_autosave_restored"] = True
        # No browser storage: mounting that component under AppTest hangs, and
        # what is driven here is the editor, not the persistence (which
        # test_sparql_state.py covers). ``None`` is the cached handle
        # _get_local_storage() hands back when the component is unavailable.
        st.session_state["_local_storage"] = None
        st.session_state["sparql_query_text"] = os.environ["SPARQL_Q"]
        rows = os.environ.get("SPARQL_ROWS")
        if rows:
            st.session_state["sparql_max_rows"] = int(rows)

    app.render_sparql()


def _run(query, *, max_rows=None, click=True):
    os.environ["SPARQL_Q"] = query
    if max_rows is None:
        os.environ.pop("SPARQL_ROWS", None)
    else:
        os.environ["SPARQL_ROWS"] = str(max_rows)
    at = AppTest.from_function(_script)
    at.run(timeout=120)
    assert not at.exception, at.exception
    if click:
        at.button[0].click().run(timeout=120)
        assert not at.exception, at.exception
    return at


def _captions(at):
    return " ".join(c.value for c in at.caption)


def _warnings(at):
    return " ".join(w.value for w in at.warning)


def test_a_select_query_reports_its_rows():
    at = _run("SELECT ?c WHERE { ?c a owl:Class }")
    assert not at.error
    assert "3 rows in" in _captions(at)


def test_an_ask_query_shows_a_verdict():
    at = _run("ASK { ?s a owl:Class }")
    assert not at.error
    assert at.metric[0].value == "true"


def test_an_update_is_refused_on_the_page():
    at = _run("INSERT DATA { <http://a> <http://b> <http://c> }")
    assert at.error
    assert "read-only" in at.error[0].value


def test_a_syntax_error_is_shown_not_raised():
    at = _run("SELECT ?c WHERE { ?c a owl:Class")
    assert at.error


def _code_blocks(at):
    """Every code block on the page. A failed run is the only thing that puts
    one there for a SELECT; a CONSTRUCT result is the other source."""
    return [c.value for c in at.code]


def test_the_engine_s_message_is_put_somewhere_it_can_be_copied():
    """A code block is where Streamlit puts a copy button (issue #399)."""
    at = _run("SELECT ?c WHERE { ?c a owl:Class")
    assert at.error, "the failure is still announced"
    assert any("Expected" in block for block in _code_blocks(at)), _code_blocks(at)


def test_the_message_is_copied_out_verbatim():
    """It reaches the block as rdflib wrote it, markdown characters and all.

    ``st.error`` renders markdown: the prefix below came out as *odd* in
    italics, and copying it back gave a prefix that does not exist.
    """
    at = _run("SELECT ?s WHERE { ?s a my_odd_prefix:Bar }")
    assert "Unknown namespace prefix : my_odd_prefix" in _code_blocks(at)


def test_our_own_words_stay_in_the_error_box():
    """A refusal is prose written to be read, not a diagnostic to copy."""
    at = _run("INSERT DATA { <http://a> <http://b> <http://c> }")
    assert "read-only" in at.error[0].value
    assert not _code_blocks(at)


def test_a_query_that_runs_leaves_no_error_block_behind():
    at = _run("SELECT ?c WHERE { ?c a owl:Class }")
    assert not at.error
    assert not _code_blocks(at)


def test_the_row_limit_is_applied_and_announced():
    at = _run("SELECT ?s ?p ?o WHERE { ?s ?p ?o }", max_rows=2)
    assert not at.error
    assert "Showing the first 2 rows" in _warnings(at)


def test_an_empty_result_says_so():
    at = _run("SELECT ?s WHERE { ?s a <http://nope.example/Missing> }")
    assert not at.error
    assert any("matched nothing" in i.value for i in at.info)


def test_an_empty_result_points_at_the_prefixes():
    # The mistake behind an empty result is usually a prefixed name resolved
    # into a namespace the ontology does not use, and that fails silently.
    at = _run("SELECT ?s WHERE { ?s a <http://nope.example/Missing> }")
    assert "own namespace" in _captions(at)


def test_the_page_lists_the_prefixes_that_name_something():
    at = _run("SELECT ?s WHERE { ?s a owl:Class }", click=False)
    assert any("Prefixes in this ontology" in e.label for e in at.expander)


class TestPrefixRows:
    """What the prefix list says a name in each namespace looks like."""

    def test_the_ontology_namespace_comes_first_as_the_empty_prefix(self):
        om = OntologyManager()
        om.add_class("Person")
        assert _prefix_rows(om)[0] == {"Prefix": ":", "Namespace": om.base_uri}

    def test_an_imported_namespace_keeps_its_own_prefix(self):
        om = OntologyManager()
        om.add_prefix("foaf", "http://xmlns.com/foaf/0.1/")
        om.add_class("Person", namespace="http://xmlns.com/foaf/0.1/")
        rows = {row["Namespace"]: row["Prefix"] for row in _prefix_rows(om)}
        assert rows["http://xmlns.com/foaf/0.1/"] == "foaf:"

    def test_a_namespace_nothing_names_is_shown_in_full(self):
        om = OntologyManager()
        om.add_class("Widget", namespace="http://un.bound.example/ns#")
        rows = {row["Namespace"]: row["Prefix"] for row in _prefix_rows(om)}
        assert rows["http://un.bound.example/ns#"] == "(none)"


def test_the_page_renders_before_anything_is_run():
    at = _run("", click=False)
    assert not at.error
    assert not at.warning


def test_running_a_query_leaves_the_ontology_alone():
    """The page is the only thing a user can point at the graph, so the
    read-only promise is worth asserting end to end, not just in the engine."""
    from orionbelt_ontology_builder.ontology_manager import OntologyManager

    at = _run("CONSTRUCT { ?s ?p ?o } WHERE { ?s ?p ?o }")
    assert not at.error
    om = at.session_state["ontology"]
    assert len(om.get_classes()) == 3
    # rdflib's URI shortening binds generated ``ns1:`` prefixes as it goes, so
    # a query could leave prefixes behind on the ontology it only read.
    assert set(om.graph.namespaces()) == set(OntologyManager().graph.namespaces())


def test_picking_an_example_fills_the_editor():
    at = _run("", click=False)
    at.selectbox[0].select("Class hierarchy").run(timeout=120)
    assert not at.exception, at.exception
    assert at.session_state["sparql_query_text"] == EXAMPLE_QUERIES["Class hierarchy"]


def test_every_example_query_runs():
    """An example that does not parse is worse than no example at all."""
    from orionbelt_ontology_builder import sparql
    from orionbelt_ontology_builder.ontology_manager import OntologyManager

    om = OntologyManager()
    om.add_class("Person", label="Person")
    om.add_concept_scheme("Scheme")
    om.add_concept("Animal", scheme="Scheme", pref_label="Animal")
    for name, query in EXAMPLE_QUERIES.items():
        result = sparql.run_query(om.graph, query)
        assert result.form in sparql.READ_ONLY_FORMS, name


def test_the_property_path_examples_reach_past_one_step():
    """Discussion #386: `+` follows the step at any depth, so a grandparent
    is an ancestor and a restriction on a restriction's filler is reached."""
    from orionbelt_ontology_builder import sparql

    om = OntologyManager()
    om.add_class("C")
    om.add_class("B", parent="C")
    om.add_class("A", parent="B")
    om.add_object_property("nextItem")
    om.add_restriction("A", "nextItem", "someValuesFrom", "B")
    om.add_restriction("B", "nextItem", "someValuesFrom", "C")

    def pairs(name):
        result = sparql.run_query(om.graph, EXAMPLE_QUERIES[name])
        return {
            tuple(
                sparql.format_term(cell, result.prefixes).split(":")[-1] for cell in row
            )
            for row in result.rows
        }

    ancestors = pairs("Ancestors at any depth (property path)")
    assert {("A", "B"), ("A", "C"), ("B", "C")} <= ancestors
    reachable = pairs("Classes reachable through restrictions (property path)")
    assert reachable == {("A", "B"), ("A", "C"), ("B", "C")}


def test_number_columns_show_each_number_as_it_is(monkeypatch):
    """A number column's own format rounds 52.520008 to 52.52 and shows
    9007199254740991 as ...990, so the page gives its number columns "%s",
    which writes each number as JavaScript does. Text columns keep theirs."""
    from rdflib import Graph

    from orionbelt_ontology_builder import sparql
    from orionbelt_ontology_builder.views import sparql as page

    shown: dict = {}
    monkeypatch.setattr(
        page.st, "dataframe", lambda data, **kw: shown.update(data=data, **kw)
    )
    result = sparql.run_query(
        Graph(),
        'SELECT ?n ?t WHERE { VALUES (?n ?t) { (52.520008 "a") (9007199254740991 "b") } }',
    )
    page._render_select_result(result)
    assert shown["data"]["n"].tolist() == [52.520008, 9007199254740991]
    assert list(shown["column_config"]) == ["n"]
    assert shown["column_config"]["n"]["type_config"]["format"] == "%s"


def test_a_timed_out_query_does_not_claim_it_matched_nothing(monkeypatch):
    """A query stopped by the deadline produced no rows *yet*. Reporting that
    as an empty answer states the opposite of what happened."""
    from orionbelt_ontology_builder import sparql
    from orionbelt_ontology_builder.views import sparql as page

    shown: list[str] = []
    monkeypatch.setattr(page.st, "info", lambda msg, *a, **k: shown.append(msg))
    monkeypatch.setattr(page.st, "warning", lambda msg, *a, **k: shown.append(msg))
    monkeypatch.setattr(page.st, "caption", lambda msg, *a, **k: None)

    page._render_result(sparql.QueryResult(form="SELECT", timed_out=True))
    assert not any("matched nothing" in m for m in shown)
    assert any("time limit" in m for m in shown)

    shown.clear()
    page._render_result(sparql.QueryResult(form="SELECT"))
    assert any("matched nothing" in m for m in shown)


# --- the editor ------------------------------------------------------------


def test_the_editor_themes_are_real_ace_themes():
    """A typo here does not raise, it silently renders an unstyled editor."""
    from streamlit_ace import THEMES

    from orionbelt_ontology_builder.views import sparql as page

    assert page._EDITOR_THEME_LIGHT in THEMES
    assert page._EDITOR_THEME_DARK in THEMES


def test_the_editor_theme_is_not_one_that_leaves_sparql_black():
    """Ace themes only colour the token classes they choose to, and SPARQL
    emits ``ace_variable ace_other`` / ``ace_support ace_type``. The 'github'
    theme styles neither and gives ace_keyword bold with no colour, so the
    whole query renders flat black. Measured in the browser, not guessed.
    """
    from orionbelt_ontology_builder.views import sparql as page

    assert page._EDITOR_THEME_LIGHT != "github"
    assert page._EDITOR_THEME_DARK != "github"


@pytest.mark.parametrize(
    ("theme_type", "expected"),
    [("dark", "_EDITOR_THEME_DARK"), ("light", "_EDITOR_THEME_LIGHT")],
)
def test_the_editor_follows_the_app_theme(monkeypatch, theme_type, expected):
    from orionbelt_ontology_builder.views import sparql as page

    monkeypatch.setattr(
        page.st,
        "context",
        type("C", (), {"theme": type("T", (), {"type": theme_type})}),
    )
    assert page._editor_theme() == getattr(page, expected)


def test_the_editor_falls_back_to_light_when_the_theme_is_unreadable(monkeypatch):
    """st.context.theme is not available in every Streamlit context."""
    from orionbelt_ontology_builder.views import sparql as page

    class Boom:
        @property
        def theme(self):
            raise RuntimeError("no context")

    monkeypatch.setattr(page.st, "context", Boom())
    assert page._editor_theme() == page._EDITOR_THEME_LIGHT


def test_picking_an_example_remounts_the_editor():
    """Ace treats ``value`` as initial content only, so an example has to
    remount the component under a new key or the editor keeps showing what the
    user had before."""
    at = _run("", click=False)
    at.selectbox[0].select("Class hierarchy").run(timeout=120)
    assert not at.exception, at.exception
    assert at.session_state["sparql_editor_nonce"] >= 1
    assert at.session_state["sparql_query_text"] == EXAMPLE_QUERIES["Class hierarchy"]


def _nonce(at) -> int:
    """The editor's remount counter, which does not exist until it first moves."""
    key = "sparql_editor_nonce"
    # SIM401 wants `.get` here, but AppTest's session_state has none: its
    # rewrite raises instead of returning the default.
    return at.session_state[key] if key in at.session_state else 0  # noqa: SIM401


def test_an_example_the_editor_already_shows_is_not_reloaded():
    """Picking an example whose text is already in the editor has nothing to
    load, and remounting for it would cost a fresh component iframe and throw
    away a result that still answers that very query (issue #356)."""
    at = _run(EXAMPLE_QUERIES["Class hierarchy"], click=True)
    before = _nonce(at)
    assert "sparql_last_result" in at.session_state

    at.selectbox[0].select("Class hierarchy").run(timeout=120)
    assert not at.exception, at.exception
    assert _nonce(at) == before
    assert "sparql_last_result" in at.session_state


def test_the_plain_editor_is_a_text_area_and_needs_no_remount():
    """The plain box takes its content straight from session state, so loading
    an example into it does not have to remount anything (issue #356)."""
    at = _run("", click=False)
    assert not at.get("text_area"), "the component editor is the default"

    at.toggle(key="sparql_plain_editor").set_value(True).run(timeout=120)
    assert not at.exception, at.exception
    assert at.text_area(key="sparql_query_box") is not None
    before = _nonce(at)

    at.selectbox[0].select("Class hierarchy").run(timeout=120)
    assert not at.exception, at.exception
    assert at.session_state["sparql_query_text"] == EXAMPLE_QUERIES["Class hierarchy"]
    assert (
        at.text_area(key="sparql_query_box").value == EXAMPLE_QUERIES["Class hierarchy"]
    )
    assert _nonce(at) == before


def test_the_query_survives_switching_editors_both_ways():
    """The two editors are different widgets, and a widget's state goes away the
    moment it stops being rendered — so neither may own the query (issue #356)."""
    at = _run("", click=False)
    at.selectbox[0].select("Class hierarchy").run(timeout=120)
    written = EXAMPLE_QUERIES["Class hierarchy"]

    at.toggle(key="sparql_plain_editor").set_value(True).run(timeout=120)
    assert at.text_area(key="sparql_query_box").value == written
    assert at.session_state["sparql_query_text"] == written

    at.toggle(key="sparql_plain_editor").set_value(False).run(timeout=120)
    assert at.session_state["sparql_query_text"] == written

    at.toggle(key="sparql_plain_editor").set_value(True).run(timeout=120)
    assert not at.exception, at.exception
    assert at.text_area(key="sparql_query_box").value == written
    assert at.session_state["sparql_query_text"] == written


def _away_script():
    """The page, unless the session has been sent off to another one.

    Streamlit drops a widget's state as soon as the widget stops being rendered,
    so "another page" here is simply a rerun that does not render this one —
    which is exactly what the nav does.
    """
    import os

    import streamlit as st

    from orionbelt_ontology_builder import app
    from orionbelt_ontology_builder.ontology_manager import OntologyManager

    if "ontology" not in st.session_state:
        om = OntologyManager()
        om.add_class("Bicycle", label="Bicycle")
        st.session_state.ontology = om
        st.session_state["_autosave_restored"] = True
        st.session_state["_local_storage"] = None

    if os.environ.get("SPARQL_AWAY") == "1":
        st.write("another page")
        return
    app.render_sparql()


def test_the_editor_choice_and_the_query_survive_another_page():
    """Both used to be lost on the way to any other page: the query only looked
    safe, because the toggle reset with it and the highlighted editor kept its
    own copy (issue #388)."""
    os.environ["SPARQL_AWAY"] = "0"
    at = AppTest.from_function(_away_script)
    at.run(timeout=120)

    at.toggle(key="sparql_plain_editor").set_value(True).run(timeout=120)
    at.text_area(key="sparql_query_box").set_value("ASK { ?s ?p ?o }").run(timeout=120)
    assert at.session_state["sparql_query_text"] == "ASK { ?s ?p ?o }"

    os.environ["SPARQL_AWAY"] = "1"
    at.run(timeout=120)
    os.environ["SPARQL_AWAY"] = "0"
    at.run(timeout=120)
    assert not at.exception, at.exception

    assert at.toggle(key="sparql_plain_editor").value is True
    assert at.text_area(key="sparql_query_box").value == "ASK { ?s ?p ?o }"


def test_the_limits_survive_another_page():
    """The row limit and the time limit are widgets like the toggle, and were
    lost the same way: back to 1000 rows and 10 seconds on the way to any other
    page (issue #388)."""
    os.environ["SPARQL_AWAY"] = "0"
    at = AppTest.from_function(_away_script)
    at.run(timeout=120)

    at.number_input(key="sparql_max_rows").set_value(25).run(timeout=120)
    at.number_input(key="sparql_timeout").set_value(3).run(timeout=120)
    assert at.session_state["_sparql_cfg_max_rows"] == 25
    assert at.session_state["_sparql_cfg_timeout_seconds"] == 3

    os.environ["SPARQL_AWAY"] = "1"
    at.run(timeout=120)
    os.environ["SPARQL_AWAY"] = "0"
    at.run(timeout=120)
    assert not at.exception, at.exception

    assert at.number_input(key="sparql_max_rows").value == 25
    assert at.number_input(key="sparql_timeout").value == 3


def test_the_engine_choice_survives_another_page():
    os.environ["SPARQL_AWAY"] = "0"
    at = AppTest.from_function(_away_script)
    at.run(timeout=120)
    assert at.selectbox(key="sparql_engine").value == "auto"

    at.selectbox(key="sparql_engine").set_value("rdflib").run(timeout=120)
    assert at.session_state["_sparql_cfg_engine"] == "rdflib"
    assert at.session_state["_sparql_state_dirty"] is True

    os.environ["SPARQL_AWAY"] = "1"
    at.run(timeout=120)
    os.environ["SPARQL_AWAY"] = "0"
    at.run(timeout=120)
    assert not at.exception, at.exception
    assert at.selectbox(key="sparql_engine").value == "rdflib"


def test_the_result_names_the_engine_and_the_choice_reaches_the_query(monkeypatch):
    from orionbelt_ontology_builder import sparql

    monkeypatch.setattr(sparql, "OXIGRAPH_MIN_TRIPLES", 0)
    at = _run("SELECT ?c WHERE { ?c a owl:Class }")
    assert "3 rows in" in _captions(at) and "on Oxigraph." in _captions(at)

    at.selectbox(key="sparql_engine").set_value("rdflib").run(timeout=120)
    at.button[0].click().run(timeout=120)
    assert not at.exception, at.exception
    assert "on rdflib." in _captions(at)
    assert "Ran on rdflib:" not in _captions(at), "chosen, so nothing to explain"


def test_a_change_is_marked_for_saving():
    """The store is only written after the user changes something, so the page
    has to say when they have (the gate itself is in test_sparql_state.py)."""
    os.environ["SPARQL_AWAY"] = "0"
    at = AppTest.from_function(_away_script)
    at.run(timeout=120)
    assert "_sparql_state_dirty" not in at.session_state, "rendering is not a change"

    at.toggle(key="sparql_plain_editor").set_value(True).run(timeout=120)
    assert at.session_state["_sparql_state_dirty"] is True
    assert at.session_state["_sparql_cfg_plain_editor"] is True


def test_the_page_still_works_without_the_editor_component(monkeypatch):
    """The editor is a nicety; querying is the feature. If streamlit-ace cannot
    be imported the page must still render and run queries."""
    from orionbelt_ontology_builder.views import sparql as page

    monkeypatch.setattr(page, "st_ace", None)
    shown: dict = {}
    monkeypatch.setattr(page.st, "caption", lambda *a, **k: None)
    monkeypatch.setattr(
        page.st, "container", lambda **k: __import__("contextlib").nullcontext()
    )
    monkeypatch.setattr(
        page.st, "text_area", lambda *a, **k: shown.setdefault("fell_back", True) and ""
    )
    page._render_editor()
    assert shown.get("fell_back") is True


def test_the_custom_relation_examples_follow_the_links():
    """Issue #484: the links are direct, so a plain path walks the sequence
    from its first step, and the listing finds them whatever they are called."""
    from orionbelt_ontology_builder import sparql

    om = OntologyManager()
    for name in ("Pnt", "Step1", "Step2"):
        om.add_class(name)
    om.add_custom_relation("Pnt", "nextItem", "Step1")
    om.add_custom_relation("Step1", "nextItem", "Step2")
    om.add_annotation("Pnt", "wikidataId", "Q5")

    def pairs(name):
        result = sparql.run_query(om.graph, EXAMPLE_QUERIES[name])
        return {
            tuple(
                sparql.format_term(cell, result.prefixes).split(":")[-1] for cell in row
            )
            for row in result.rows
        }

    assert pairs("Custom relations") == {
        ("Pnt", "nextItem", "Step1"),
        ("Step1", "nextItem", "Step2"),
    }
    assert pairs("Follow a custom relation (property path)") == {
        ("Pnt", "Step1"),
        ("Step1", "Step2"),
    }


# --- "Show on graph" (issue #395) ---------------------------------------------


def test_show_on_graph_is_offered_with_a_result_that_names_entities():
    at = _run("SELECT ?c WHERE { ?c a owl:Class }")
    button = at.button(key="sparql_show_on_graph")
    assert not button.disabled


def test_show_on_graph_is_disabled_when_nothing_is_named():
    at = _run('SELECT ?x WHERE { VALUES ?x { "only a literal" } }')
    assert at.button(key="sparql_show_on_graph").disabled


def test_show_on_graph_hands_the_rows_over_and_opens_the_graph():
    at = _run("SELECT ?c WHERE { ?c a owl:Class }")
    at.button(key="sparql_show_on_graph").click().run(timeout=60)
    assert not at.exception, at.exception
    handed = at.session_state[ui.VIZ_SPARQL_HIGHLIGHT]
    assert handed["rows"] == len(handed["row_uris"]) > 0
    assert not handed["truncated"]
    assert handed["graph"] == str(at.session_state.ontology.graph.identifier)


def test_the_highlight_keeps_the_result_s_order_and_its_links():
    hl = ui.sparql_highlight(
        [["u:a", "u:b"], ["u:b", "u:c", "u:prop"], ["u:a"]],
        {"u:a": "A", "u:b": "B", "u:c": "C"},
    )
    assert hl["node_ids"] == ["A", "B", "C"]
    assert hl["pairs"] == {frozenset("AB"), frozenset("BC")}
    assert hl["unmatched"] == 1
    assert hl["left_out"] == 0


def test_the_highlight_stops_at_its_limit_and_says_how_many_it_left_out():
    hl = ui.sparql_highlight(
        [["u:a", "u:b"], ["u:c", "u:d"]],
        {"u:a": "A", "u:b": "B", "u:c": "C", "u:d": "D"},
        limit=3,
    )
    assert hl["node_ids"] == ["A", "B", "C"]
    # D is not ringed, so no link to it is either.
    assert hl["pairs"] == {frozenset("AB")}
    assert hl["left_out"] == 1


def test_the_note_counts_what_it_leaves_out():
    hl = {"node_ids": ["A", "B"], "pairs": set(), "left_out": 3, "unmatched": 1}
    note = ui.viz_sparql_note(hl, {"rows": 4, "truncated": True})
    assert note.startswith("2 entities from a SPARQL result (4 rows) ringed")
    assert "3 more are not" in note
    assert "1 other resource(s)" in note
    assert "cut short" in note


def test_the_note_says_so_when_nothing_is_a_node():
    hl = {"node_ids": [], "pairs": set(), "left_out": 0, "unmatched": 2}
    assert ui.viz_sparql_note(hl, {"rows": 1}).startswith("Nothing in a SPARQL")


def test_a_result_kept_across_a_replacement_is_not_handed_over_as_the_new_one():
    """Stamped with the graph it ran against, not the one loaded when Show on
    graph is clicked: otherwise a result kept on the page passed the graph's
    replacement check (Codex review of PR #533)."""
    at = _run("SELECT ?c WHERE { ?c a owl:Class }")
    ran_against = str(at.session_state.ontology.graph.identifier)
    at.session_state.ontology.load_from_string(
        "@prefix owl: <http://www.w3.org/2002/07/owl#> .\n"
        "<http://example.org/other#X> a owl:Class .\n"
    )
    at.button(key="sparql_show_on_graph").click().run(timeout=60)
    assert not at.exception, at.exception
    handed = at.session_state[ui.VIZ_SPARQL_HIGHLIGHT]
    assert handed["graph"] == ran_against
    assert handed["graph"] != str(at.session_state.ontology.graph.identifier)


def test_the_engine_names_the_graph_a_query_ran_against(populated_om):
    from orionbelt_ontology_builder import sparql

    result = sparql.run_query(populated_om.graph, "SELECT ?s WHERE { ?s ?p ?o }")
    assert result.source_graph == str(populated_om.graph.identifier)
