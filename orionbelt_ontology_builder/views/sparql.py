# SPDX-FileCopyrightText: RALFORION d.o.o.
#
# SPDX-License-Identifier: BUSL-1.1

"""The SPARQL query page.

Read-only by design: the engine in :mod:`..sparql` accepts SELECT/ASK/CONSTRUCT/
DESCRIBE and refuses every update form, so edits keep going through the editor
pages where they are checkpointed and can be undone.
"""

import streamlit as st

from .. import sparql
from ..ui import (
    SPARQL_ENGINE_KEY,
    SPARQL_PLAIN_KEY,
    SPARQL_QUERY_KEY,
    VIZ_SPARQL_HIGHLIGHT,
    _download_or_save,
    log_error,
    persist_sparql_state,
    restore_sparql_state,
    sized_table,
    sparql_state_changed,
)

try:
    from streamlit_ace import st_ace
except ImportError:  # pragma: no cover - exercised only without the extra
    # The editor is a nicety; querying is the feature. If the component cannot
    # be imported the page falls back to a plain monospace text area rather
    # than failing to render at all.
    st_ace = None

#: Starter queries. Written against prefixes every ontology here has bound —
#: ``owl:``/``rdfs:``/``skos:`` from the standard set, and ``:`` for the
#: ontology's own namespace — so they run as-is without editing.
EXAMPLE_QUERIES: dict[str, str] = {
    "Classes and their labels": """SELECT ?class ?label WHERE {
  ?class a owl:Class .
  OPTIONAL { ?class rdfs:label ?label }
}
ORDER BY ?label""",
    "Class hierarchy": """SELECT ?child ?parent WHERE {
  ?child rdfs:subClassOf ?parent .
  FILTER(isIRI(?parent))
}
ORDER BY ?parent ?child""",
    # Two property paths (discussion #386): `+` follows a step any number of
    # times, so these reach past the direct parent or the first restriction.
    "Ancestors at any depth (property path)": """SELECT ?class ?ancestor WHERE {
  ?class rdfs:subClassOf+ ?ancestor .
  FILTER(isIRI(?class) && isIRI(?ancestor))
}
ORDER BY ?class ?ancestor""",
    "Classes reachable through restrictions (property path)": """SELECT ?class ?reachable WHERE {
  ?class a owl:Class .
  ?class (rdfs:subClassOf/owl:someValuesFrom)+ ?reachable .
  FILTER(isIRI(?class) && isIRI(?reachable))
}
ORDER BY ?class ?reachable""",
    # Custom relations (issue #484) are direct links, so following one is a
    # plain path with no restriction nodes to step through. The first lists
    # every one, whatever it is called; the second follows one by name.
    "Custom relations": """SELECT ?from ?relation ?to WHERE {
  ?relation a owl:AnnotationProperty .
  ?from ?relation ?to .
  ?from a ?fromType .
  ?to a ?toType .
  FILTER(isIRI(?from) && isIRI(?to))
}
GROUP BY ?from ?relation ?to
ORDER BY ?relation ?from""",
    "Follow a custom relation (property path)": """# Replace :nextItem with the relation to follow.
SELECT ?from ?to WHERE {
  ?start :nextItem ?any .
  FILTER NOT EXISTS { ?before :nextItem ?start }
  ?start :nextItem* ?from .
  ?from :nextItem ?to .
}""",
    "Properties with domain and range": """SELECT ?property ?domain ?range WHERE {
  VALUES ?kind { owl:ObjectProperty owl:DatatypeProperty }
  ?property a ?kind .
  OPTIONAL { ?property rdfs:domain ?domain }
  OPTIONAL { ?property rdfs:range ?range }
}
ORDER BY ?property""",
    "Individuals and their types": """SELECT ?individual ?type WHERE {
  ?individual a owl:NamedIndividual , ?type .
  FILTER(?type != owl:NamedIndividual)
}
ORDER BY ?type ?individual""",
    "Classes with no label": """SELECT ?class WHERE {
  ?class a owl:Class .
  FILTER NOT EXISTS { ?class rdfs:label ?any }
  FILTER(isIRI(?class))
}
ORDER BY ?class""",
    "Triples per predicate": """SELECT ?predicate (COUNT(*) AS ?count) WHERE {
  ?s ?predicate ?o
}
GROUP BY ?predicate
ORDER BY DESC(?count)""",
    "SKOS concepts and broader terms": """SELECT ?concept ?prefLabel ?broader WHERE {
  ?concept a skos:Concept .
  OPTIONAL { ?concept skos:prefLabel ?prefLabel }
  OPTIONAL { ?concept skos:broader ?broader }
}
ORDER BY ?prefLabel""",
    "Everything about one resource (CONSTRUCT)": """CONSTRUCT { ?s ?p ?o }
WHERE {
  ?s ?p ?o .
  FILTER(?s = :Person)
}""",
}

#: The query being written. It lives in ``ui`` with the rest of the state that
#: outlives a session, and belongs to neither editor widget.
_QUERY_KEY = SPARQL_QUERY_KEY
#: Swaps the Ace editor for a plain text area. Ace is a Streamlit component,
#: which means an iframe the browser loads on its own, and picking an example
#: remounts it (see ``_EDITOR_NONCE``) — a fresh iframe refetching about a
#: megabyte of editor, served without a cache header that would let the browser
#: keep it. Where that download outruns the three seconds Streamlit waits for a
#: component to report in, the page says it is having trouble loading the
#: editor: alarming, and about a component the query does not need at all. The
#: plain box has nothing to load and nothing to remount (issue #356).
#:
#: The toggle's own widget key. The choice itself is held in ``SPARQL_PLAIN_KEY``
#: and the toggle is seeded from it: a widget's state is dropped as soon as its
#: widget stops being rendered, so with the choice living here it was lost the
#: moment the user looked at another page (issue #388).
_PLAIN_WIDGET_KEY = "sparql_plain_editor"
#: The two limits and the engine choice, and what they start from when nothing
#: is stored. The query's own defaults, so the page and the query agree about
#: what "unset" means.
_SETTING_DEFAULTS = {
    "_sparql_cfg_max_rows": sparql.DEFAULT_MAX_ROWS,
    "_sparql_cfg_timeout_seconds": int(sparql.DEFAULT_TIMEOUT_SECONDS),
    SPARQL_ENGINE_KEY: sparql.ENGINE_AUTO,
}
#: Every widget on this page that is seeded from a stored choice rather than
#: holding it, as ``{widget key: the key holding the choice}``. Streamlit drops a
#: widget's state as soon as the widget stops being rendered, so a widget that
#: was its own source of truth reset itself on the way to any other page, and
#: had nothing to hand the store either (issue #388).
_SEEDED_WIDGETS = {
    _PLAIN_WIDGET_KEY: SPARQL_PLAIN_KEY,
    "sparql_max_rows": "_sparql_cfg_max_rows",
    "sparql_timeout": "_sparql_cfg_timeout_seconds",
    "sparql_engine": SPARQL_ENGINE_KEY,
}
#: The plain box's own widget key. It is deliberately not ``_QUERY_KEY``: a
#: widget's state is dropped as soon as it stops being rendered, so with the two
#: editors sharing one key, switching from the plain box to Ace threw the query
#: away. ``_QUERY_KEY`` is the source of truth and belongs to neither widget;
#: each editor seeds itself from it and writes back to it.
_BOX_KEY = "sparql_query_box"
#: Bumped to force a fresh editor instance. The Ace component treats ``value``
#: as initial content, so loading an example has to remount it under a new key
#: or the editor keeps showing what the user had before.
_EDITOR_NONCE = "sparql_editor_nonce"
_RESULT_KEY = "sparql_last_result"
#: How the page names each engine choice, and each engine in a result.
_ENGINE_LABELS = {
    sparql.ENGINE_AUTO: "Automatic",
    sparql.ENGINE_OXIGRAPH: "Oxigraph",
    sparql.ENGINE_RDFLIB: "rdflib",
}
_ENGINE_NAMES = {sparql.ENGINE_OXIGRAPH: "Oxigraph", sparql.ENGINE_RDFLIB: "rdflib"}
_ENGINE_HELP = (
    "**Automatic** runs a query on Oxigraph once the ontology has "
    f"{sparql.OXIGRAPH_MIN_TRIPLES:,} triples or more, where it is several times "
    "faster, and on rdflib below that. The result says which engine ran.\n\n"
    "Oxigraph can answer differently: numbers come back in canonical form "
    '(`1.50` as `1.5`), `"a"` and `"a"^^xsd:string` count as one value, '
    "decimal division keeps 18 places, and ORDER BY may put labels in "
    "different languages in a different order. A query where a difference "
    "would be hard to spot (a REGEX with a backreference, `lang()` on "
    "mixed-case tags) runs on rdflib anyway.\n\n"
    "**Oxigraph** runs every query there whatever the size, and **rdflib** "
    "runs every query on rdflib."
)
_ERROR_KEY = "sparql_last_error"
#: Whether what ``_ERROR_KEY`` holds is the engine's wording rather than ours.
#: Kept beside the message rather than folded into it so a session that was
#: showing an error when the app reloaded still renders (it reads as "ours").
_ERROR_ENGINE_KEY = "sparql_last_error_engine"


def _load_example() -> None:
    """Put the picked example in the editor.

    Runs as a widget callback, which is the only point at which the text area's
    session-state key can still be written for the coming rerun.
    """
    name = st.session_state.get("sparql_example")
    if not name or name not in EXAMPLE_QUERIES:
        return
    query = EXAMPLE_QUERIES[name]
    if st.session_state.get(_QUERY_KEY) == query:
        # Already on screen: nothing to load, and a result still answering this
        # very query is worth keeping (issue #356).
        return
    st.session_state[_QUERY_KEY] = query
    sparql_state_changed()
    if _BOX_KEY in st.session_state:
        # The plain box is on screen and holds its own state. A callback is the
        # one place a widget's key can still be written for the coming rerun.
        st.session_state[_BOX_KEY] = query
    if st_ace is not None and not st.session_state.get(SPARQL_PLAIN_KEY):
        # Only Ace needs the remount: it takes ``value`` as initial content and
        # ignores it afterwards, so a new key is the one way to change what it
        # shows. That costs a new iframe refetching about a megabyte of editor
        # the browser is not allowed to cache, so it is spent only when there is
        # an Ace editor on screen to update. The plain box reads the text
        # straight back out of session state (issue #356).
        st.session_state[_EDITOR_NONCE] = st.session_state.get(_EDITOR_NONCE, 0) + 1
    st.session_state.pop(_RESULT_KEY, None)
    st.session_state.pop(_ERROR_KEY, None)
    st.session_state.pop(_ERROR_ENGINE_KEY, None)


_EDITOR_HELP = (
    "The ontology's prefixes are already declared, so you can write "
    "`owl:Class` or `:Person` without a PREFIX line. `:` is this ontology's "
    "own namespace; an imported vocabulary keeps its own prefix."
)

#: Shown with an empty result and beside the prefix list. A prefixed name that
#: points at the wrong namespace is valid SPARQL, so it does not fail — it
#: matches nothing, which reads like an empty ontology rather than a typo.
_NAMESPACE_HINT = (
    "`:` is this ontology's own namespace. An entity that came in with an "
    "imported or upper ontology keeps that vocabulary's prefix, so it is "
    "`foaf:Person`, not `:Person`."
)
_PLACEHOLDER = "SELECT ?s ?p ?o WHERE { ?s ?p ?o } LIMIT 10"


#: Ace themes for the app's two appearances. Chosen by measuring what each
#: actually colours, not by name: Ace themes only style the token classes they
#: choose to, and SPARQL emits ``ace_variable ace_other`` and
#: ``ace_support ace_type`` for its variables and prefixed names. The obvious
#: pick, ``github``, styles neither — it gives ``ace_keyword`` bold weight and
#: no colour, and colours only ``ace_variable.ace_class``, so a whole query
#: renders in flat black. These two give keywords, variables, prefixed names
#: and strings four distinct colours, on grounds that match the app's own.
_EDITOR_THEME_LIGHT = "chrome"
_EDITOR_THEME_DARK = "tomorrow_night"


def _editor_theme() -> str:
    """An Ace theme matching the app's appearance. Light is the safe default:
    the browser only reports its theme from the second render on."""
    try:
        is_dark = st.context.theme.type == "dark"
    except Exception:  # noqa: BLE001 - theme detection is cosmetic, never fatal
        is_dark = False
    return _EDITOR_THEME_DARK if is_dark else _EDITOR_THEME_LIGHT


def _restore_editor_state() -> None:
    """Put the saved query and editor choice in front of the user (issue #388).

    More than :func:`restore_sparql_state` on its own, because on the cloud the
    store answers on a later rerun, by which time both editors have rendered:
    the plain box is holding its own state and Ace took its value at mount, so a
    restore that wrote only the query would show up in neither — and the empty
    box would then be written straight back over it. Each editor is handed the
    restored query the same way :func:`_load_example` hands it a new one.

    None of this marks the state dirty: what was restored is what is stored.
    """
    before_query = st.session_state.get(_QUERY_KEY, "")
    before = {key: st.session_state.get(key) for key in _SEEDED_WIDGETS.values()}
    restore_sparql_state()
    for wid_key, cfg_key in _SEEDED_WIDGETS.items():
        value = st.session_state.get(cfg_key)
        if value is not None and value != before[cfg_key]:
            # A seed only lands on a widget that is not there yet, and these may
            # have rendered already. Writing the key is allowed until they do.
            st.session_state[wid_key] = value
    _seed_widgets()
    query = st.session_state.get(_QUERY_KEY, "")
    if query == before_query:
        return
    if _BOX_KEY in st.session_state:
        st.session_state[_BOX_KEY] = query
    if st_ace is not None and not st.session_state.get(SPARQL_PLAIN_KEY):
        st.session_state[_EDITOR_NONCE] = st.session_state.get(_EDITOR_NONCE, 0) + 1


def _seed_widgets() -> None:
    """Start each seeded widget from the choice it follows.

    ``setdefault``, because a widget that is on the page holds the newer value:
    the seed is for the ones Streamlit has thrown away, or has yet to build.
    """
    for cfg_key, default in _SETTING_DEFAULTS.items():
        st.session_state.setdefault(cfg_key, default)
    for wid_key, cfg_key in _SEEDED_WIDGETS.items():
        if cfg_key in st.session_state:
            st.session_state.setdefault(wid_key, st.session_state[cfg_key])


def _setting_changed(cfg_key: str, wid_key: str) -> None:
    """Mirror a setting's widget into the key that outlives it, and save it."""
    if wid_key not in st.session_state:
        return
    st.session_state[cfg_key] = st.session_state[wid_key]
    sparql_state_changed()


def _plain_editor_toggled() -> None:
    """Mirror the toggle into the key that outlives it, and save the choice."""
    st.session_state[SPARQL_PLAIN_KEY] = bool(st.session_state.get(_PLAIN_WIDGET_KEY))
    sparql_state_changed()


def _remember_query(edited: str) -> str:
    """Hold the query where both editors — and the next session — find it.

    Returns it, so the one call site is the editor's own return. A change is
    noted rather than assumed: the page renders on every rerun, and saving on
    each of those would write the empty starting query over a stored one before
    the browser had handed it back.
    """
    if edited != st.session_state.get(_QUERY_KEY, ""):
        sparql_state_changed()
    st.session_state[_QUERY_KEY] = edited
    return edited


def _render_editor() -> str:
    """The query editor, syntax-highlighted where the component is available.

    ``auto_update=True`` matters: left at its default the component renders its
    own separate apply button and never reports edits on blur, so pressing Run
    would submit the previous query. On, it commits after a short debounce, so
    what is on screen is what runs.
    """
    label_col, plain_col = st.columns([4, 1], vertical_alignment="bottom")
    with label_col:
        st.caption("Query")
    with plain_col:
        # Seeded from the choice rather than holding it (see _SEEDED_WIDGETS).
        # Short-circuits when the component is not installed: there is no choice
        # to offer then, and a toggle that changed nothing would be a lie.
        plain = st_ace is None or st.toggle(
            "Plain editor",
            key=_PLAIN_WIDGET_KEY,
            on_change=_plain_editor_toggled,
            help=(
                "Swap the highlighted editor for a plain text box. The "
                "highlighted one is a separate component your browser loads, "
                "and picking an example loads it again; on a slow connection "
                "that can take long enough for a warning to appear. The plain "
                "box loads nothing."
            ),
        )
    current = st.session_state.get(_QUERY_KEY, "")
    if plain:
        # Seeded rather than passed as ``value``: on the runs after the first the
        # box has its own state, which is what carries the user's typing, and
        # only a fresh box (a first render, or one Ace has since replaced) should
        # take the query from session state.
        st.session_state.setdefault(_BOX_KEY, current)
        # Keyed container so the monospace rule in _CUSTOM_CSS reaches this one
        # text area without restyling every other text area in the app.
        with st.container(key="sparql_editor"):
            edited = st.text_area(
                "Query",
                height=240,
                key=_BOX_KEY,
                placeholder=_PLACEHOLDER,
                help=_EDITOR_HELP,
                label_visibility="collapsed",
            )
        return _remember_query(edited)
    edited = st_ace(
        value=current,
        placeholder=_PLACEHOLDER,
        language="sparql",
        theme=_editor_theme(),
        height=260,
        font_size=14,
        tab_size=2,
        wrap=True,
        show_gutter=True,
        auto_update=True,
        key=f"sparql_ace_{st.session_state.get(_EDITOR_NONCE, 0)}",
    )
    edited = _remember_query(edited or "")
    st.caption(_EDITOR_HELP)
    return edited


def _prefix_rows(ont) -> list[dict[str, str]]:
    """How to write a name in each namespace the ontology actually holds.

    Not every binding: the graph carries ~30 prefixes rdflib binds by default,
    almost none of which name anything here, and a list that long is one nobody
    reads. ``get_creatable_namespaces`` is the same set the entity forms offer
    — the base namespace, plus every namespace an existing entity or a bound
    import prefix puts in play — which is exactly where a prefixed name in a
    query can point and find something.
    """
    by_namespace: dict[str, list[str]] = {}
    for prefix, namespace in ont.graph.namespaces():
        by_namespace.setdefault(str(namespace), []).append(str(prefix))

    rows = []
    for namespace in ont.get_creatable_namespaces():
        bound = by_namespace.get(namespace, [])
        named = next((p for p in bound if p), None)
        if namespace == ont.base_uri:
            label = ":"
        elif named:
            label = f"{named}:"
        else:
            # Nothing names it. The namespace is in the next column, so
            # repeating it here would only be noise.
            label = "(none)"
        rows.append({"Prefix": label, "Namespace": namespace})
    return rows


def _render_prefixes(ont) -> None:
    """The namespaces in play, under the editor where a query is being written."""
    with st.expander("Prefixes in this ontology"):
        st.caption(_NAMESPACE_HINT)
        with sized_table():
            st.dataframe(_prefix_rows(ont), use_container_width=True, hide_index=True)
        st.caption(
            "`owl:`, `rdf:`, `rdfs:`, `xsd:`, `skos:`, `dc:` and `dcterms:` are "
            "always declared too, along with the prefixes rdflib binds by "
            "default. A namespace with no prefix has to be written in full, as "
            "`<http://example.org/ontology#Person>`."
        )


def _render_error(message: str, engine_text: bool) -> None:
    """Show a run that failed.

    Our own messages are prose, written to be read where they are: the console
    is read-only, the query is empty, this shape cannot be bounded. They stay in
    the error box.

    The engine's are not. They are diagnostics — copied into a search box, or
    handed to someone (or something) that can explain them, which is what
    issue #399 asked for. A code block is where Streamlit puts a copy button,
    and it fixes two more things on the way past: the box renders markdown, so
    ``Unknown namespace prefix : my_odd_prefix`` lost its underscores and copied
    back as a prefix that does not exist, and the positions rdflib reports
    ("at char 25", "line:1, col:26") only line up under a monospace font.
    """
    if not engine_text:
        st.error(message)
        return
    st.error("The query could not be run.")
    st.code(message, language=None, wrap_lines=True)


def _matched_nothing() -> None:
    """Say the result is empty, and name the likeliest reason it is.

    An empty result has no error to read, so the one thing worth pointing at is
    the mistake that produces one silently: a prefixed name resolved into a
    namespace the ontology does not use.
    """
    st.info("The query ran and matched nothing.")
    # Shorter than the hint above the results: with the prefix list expanded
    # the two sit on screen together, and saying it twice reads as noise.
    st.caption(
        "Check the prefixes if the query names an entity: `:` is this "
        "ontology's own namespace, and an imported vocabulary keeps its own. "
        "The list under the editor has them all."
    )


def _show_on_graph(result: sparql.QueryResult) -> None:
    """Hand the result to the Visualization page and go there (issue #395).

    The URIs are handed over rather than node ids: which of them the graph can
    draw depends on its own display toggles, so it is worked out there, on
    every render, and a result shown before a toggle is flipped still lines up.
    """
    st.session_state[VIZ_SPARQL_HIGHLIGHT] = {
        "row_uris": result.row_uris,
        "rows": result.row_count,
        "truncated": result.truncated or result.timed_out,
        # Which ontology the result came from, so the graph can let go of it
        # once that one is replaced (see sparql_highlight_for). The one it ran
        # against, not the one loaded now: a result kept on this page across a
        # replacement must not be handed over as the new ontology's (Codex
        # review of PR #533).
        "graph": getattr(result, "source_graph", ""),
    }
    st.session_state.search_navigate_to = "Visualization"


def _show_on_graph_button(result: sparql.QueryResult) -> None:
    st.button(
        "Show on graph",
        key="sparql_show_on_graph",
        on_click=_show_on_graph,
        args=(result,),
        disabled=not any(getattr(result, "row_uris", ())),
        help="Opens the Visualization page with the entities this result names "
        "ringed, and the links between the ones that share a row. Literals and "
        "properties are not nodes there, so they are left out.",
    )


def _render_select_result(result: sparql.QueryResult) -> None:
    import pandas as pd

    if not result.rows:
        # Only an empty result that actually finished matched nothing. A query
        # stopped by the deadline produced no rows *yet*, and telling the user
        # its answer is empty would be wrong.
        if not result.timed_out:
            _matched_nothing()
        return
    # pd.array gives each column a nullable type, so a column of numbers stays
    # numeric with an unbound cell in it rather than turning into floats.
    frame = pd.DataFrame(
        {name: pd.array(cells) for name, cells in result.table.items()}
    )
    # A number column's own format rounds, to four decimals and a large whole
    # number by a few units. "%s" shows each number as JavaScript writes it,
    # which for the numbers the table lets through is the value itself.
    exact = st.column_config.NumberColumn(format="%s")
    with sized_table():
        st.dataframe(
            frame,
            column_config={
                name: exact
                for name in frame.columns
                if pd.api.types.is_numeric_dtype(frame[name])
            },
            use_container_width=True,
            hide_index=True,
        )
    _download_or_save(
        "Download results (CSV)",
        sparql.rows_to_csv(result.columns, result.rows),
        "query-results.csv",
        mime="text/csv",
        key="sparql_csv",
    )
    _show_on_graph_button(result)


def _render_graph_result(result: sparql.QueryResult) -> None:
    if result.graph is None or len(result.graph) == 0:
        if not result.timed_out:
            _matched_nothing()
        return
    try:
        turtle = result.graph.serialize(format="turtle")
    except Exception as e:  # noqa: BLE001 - a serialization failure is a message, not a crash
        st.error(f"Could not serialize the result: {e}")
        return
    st.code(turtle, language="turtle", line_numbers=True)
    _download_or_save(
        "Download results (Turtle)",
        turtle,
        "query-results.ttl",
        mime="text/turtle",
        key="sparql_ttl",
    )
    _show_on_graph_button(result)


def _render_result(result: sparql.QueryResult) -> None:
    """Show the outcome, warnings first: a capped or cut-short result is still
    shown, but the user has to be told it is not the whole answer."""
    if result.timed_out:
        produced = (
            "What it produced before then is below."
            if result.rows
            else "It had not produced any rows yet."
        )
        st.warning(
            f"The query hit its time limit and was stopped. {produced} Narrow "
            "the query, or raise the time limit."
        )
    if result.truncated:
        st.warning(
            f"Showing the first {result.row_count} rows; the query matched more. "
            "Raise the row limit or add a LIMIT clause to see a different slice."
        )

    engine = _ENGINE_NAMES.get(result.engine, result.engine)
    if result.form == "ASK":
        st.metric("Result", "true" if result.ask else "false")
        st.caption(f"Ran in {result.elapsed:.2f}s on {engine}.")
        if result.engine_note:
            st.caption(result.engine_note)
        return

    noun = "triple" if result.form in ("CONSTRUCT", "DESCRIBE") else "row"
    plural = "" if result.row_count == 1 else "s"
    st.caption(
        f"{result.row_count} {noun}{plural} in {result.elapsed:.2f}s on {engine}."
    )
    if result.engine_note:
        st.caption(result.engine_note)

    if result.form in ("CONSTRUCT", "DESCRIBE"):
        _render_graph_result(result)
    else:
        _render_select_result(result)


def render_sparql():
    """Render the SPARQL query page."""
    # Before anything is drawn: it seeds the keys the toggle and the editor
    # start from, and a widget's key cannot be written once its widget exists.
    _restore_editor_state()
    st.header("SPARQL Query")
    st.caption(
        "Query the loaded ontology with SELECT, ASK, CONSTRUCT or DESCRIBE. "
        "This page is read-only — updates (INSERT, DELETE, LOAD) are not "
        "accepted, so edits stay in the editor pages where they can be undone."
    )

    ont = st.session_state.ontology

    st.selectbox(
        "Start from an example",
        ["", *EXAMPLE_QUERIES],
        format_func=lambda name: name or "Choose an example…",
        key="sparql_example",
        on_change=_load_example,
    )

    query_text = _render_editor()
    _render_prefixes(ont)

    limit_col, timeout_col, engine_col, run_col = st.columns([2, 2, 2, 1])
    with limit_col:
        max_rows = st.number_input(
            "Row limit",
            min_value=1,
            max_value=sparql.MAX_ROWS_CEILING,
            step=100,
            key="sparql_max_rows",
            on_change=_setting_changed,
            args=("_sparql_cfg_max_rows", "sparql_max_rows"),
            help=(
                "Stops reading results past this many rows. A query with "
                "ORDER BY or GROUP BY still has to evaluate in full before the "
                "first row exists — the time limit is what bounds that."
            ),
        )
    with timeout_col:
        timeout_seconds = st.number_input(
            "Time limit (seconds)",
            min_value=int(sparql.MIN_TIMEOUT_SECONDS),
            max_value=int(sparql.MAX_TIMEOUT_SECONDS),
            step=1,
            key="sparql_timeout",
            on_change=_setting_changed,
            args=("_sparql_cfg_timeout_seconds", "sparql_timeout"),
            help="A query that runs longer than this is stopped.",
        )
    with engine_col:
        engine = st.selectbox(
            "Engine",
            list(sparql.ENGINES),
            format_func=lambda choice: _ENGINE_LABELS[choice],
            key="sparql_engine",
            on_change=_setting_changed,
            args=(SPARQL_ENGINE_KEY, "sparql_engine"),
            help=_ENGINE_HELP,
        )
    with run_col:
        st.markdown("<div style='height:1.9rem'></div>", unsafe_allow_html=True)
        run = st.button("Run query", type="primary", use_container_width=True)

    if run:
        st.session_state.pop(_RESULT_KEY, None)
        st.session_state.pop(_ERROR_KEY, None)
        st.session_state.pop(_ERROR_ENGINE_KEY, None)
        try:
            with st.spinner("Running query…"):
                st.session_state[_RESULT_KEY] = sparql.run_query(
                    ont.graph,
                    query_text,
                    timeout_seconds=timeout_seconds,
                    max_rows=max_rows,
                    engine=engine,
                )
        except sparql.QueryError as e:
            st.session_state[_ERROR_KEY] = str(e)
            st.session_state[_ERROR_ENGINE_KEY] = e.engine_text
        except Exception as e:  # noqa: BLE001 - a bad query must not take the page down
            log_error(e, context="SPARQL query")
            st.session_state[_ERROR_KEY] = str(e)
            # Nothing wrote this one for a reader either.
            st.session_state[_ERROR_ENGINE_KEY] = True

    # Held in session state so the result survives the rerun a download button
    # or a control change triggers.
    if st.session_state.get(_ERROR_KEY):
        _render_error(
            st.session_state[_ERROR_KEY],
            bool(st.session_state.get(_ERROR_ENGINE_KEY)),
        )
    elif st.session_state.get(_RESULT_KEY) is not None:
        _render_result(st.session_state[_RESULT_KEY])

    persist_sparql_state()
