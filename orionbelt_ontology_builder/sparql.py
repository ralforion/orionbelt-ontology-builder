# SPDX-FileCopyrightText: RALFORION d.o.o.
#
# SPDX-License-Identifier: BUSL-1.1

"""Read-only SPARQL querying with a wall-clock deadline and a row cap.

The query console hands rdflib a string a user typed, so two things have to be
true before it can be exposed: the query must not be able to modify the
ontology, and it must not be able to hang the app.

**Read-only** is enforced by :func:`prepare`, which accepts only the four query
forms and rejects every update form by name.

**Bounded** is enforced in two layers, because one is not enough:

1. A row cap and a deadline on the result iteration. This catches the common
   runaway — a query that streams far more rows than anyone wants to see.
2. A deadline checked inside :class:`_DeadlineStore`, a read-through proxy in
   front of the real store.

Layer 2 is the one that actually saves the app. rdflib's ``evalBGP`` pulls every
candidate solution through ``ctx.graph.triples(...)`` and recurses per binding,
so a deadline enforced at the store is checked continuously throughout
evaluation — including while an operator above it consumes the whole join before
yielding anything. Layer 1 cannot help there: measured on a 300-triple graph, a
three-way cartesian product under ``ORDER BY`` produced no first row at all after
8 seconds, while the store deadline stopped the same query at 3.05s.

``ORDER BY``/``GROUP BY``/``DISTINCT`` are the obvious cases. The common one is
``UNION``: rdflib's ``evalUnion`` is not a generator, it appends both branches
into a list and returns it, so *every* query containing a ``UNION`` is fully
evaluated before its first row exists. A row cap cannot bound that; only the
deadline can.

The proxy costs nothing to run — the same query with it installed timed at
72.1ms against 72.3ms without, because rdflib's per-triple work dwarfs a
``monotonic()`` call every few hundred triples.

Being in-process is the point. A subprocess would have to fork from a Streamlit
ScriptRunner thread, which is a multi-threaded process, and CPython has
deprecated that since 3.12 ("use of fork() may lead to deadlocks in the child");
the Docker image ships 3.14. The store proxy needs no fork, no signals and no
main thread, so it behaves the same on the server and in the desktop build.

The one blowup this cannot interrupt is a query with no triple patterns at all —
a cross product of large ``VALUES`` blocks never touches the store, so nothing
trips. :func:`prepare` rejects that shape up front rather than leaving a hole.

**On a large ontology** a query runs on Oxigraph instead
(:mod:`.sparql_oxigraph`), in a worker process killed at the deadline, which
needs no fork of this process: the worker is a fresh interpreter. Above
:data:`OXIGRAPH_MIN_TRIPLES` it is several times faster than rdflib, and
below it the two take about the same time. The query is still parsed and
vetted by :func:`prepare` first, so the read-only rule and the refusals above
hold on both engines.

The two engines do not always answer alike, so the page says which one ran.
Language tags come back as the ontology writes them. A query goes to rdflib
when Oxigraph would answer it differently in a way that is hard to see: a
REGEX written for Python's ``re`` (backreferences, lookarounds), which
Oxigraph's regex engine does not support and silently matches nothing with,
and ``lang()`` read on an ontology whose tags are not all lowercase, which
Oxigraph lowercases. What remains, the page lists: numbers come back in
canonical form (``1.50`` as ``1.5``), ``"a"`` and ``"a"^^xsd:string`` are one
value, and decimal division keeps 18 places rather than 28.
"""

import re
import time
from collections.abc import Iterator
from dataclasses import dataclass, field
from decimal import Decimal
from functools import cached_property
from math import isfinite, prod
from typing import Any, cast

from rdflib import XSD, BNode, Graph, Literal, URIRef, Variable
from rdflib.plugins.sparql.algebra import translateQuery
from rdflib.plugins.sparql.parser import parseQuery, parseUpdate
from rdflib.plugins.sparql.sparql import Query
from rdflib.query import ResultRow
from rdflib.store import Store
from rdflib.term import Node

from . import sparql_oxigraph

#: Wall-clock budget for a single query, in seconds.
DEFAULT_TIMEOUT_SECONDS = 10.0
MIN_TIMEOUT_SECONDS = 1.0
MAX_TIMEOUT_SECONDS = 120.0

#: How many result rows a query may return before the rest is discarded.
DEFAULT_MAX_ROWS = 1000
MAX_ROWS_CEILING = 50000

#: How often the store proxy re-checks the deadline while a single ``triples()``
#: generator is being drained. Small enough that a scan of a large graph is
#: still interrupted promptly, large enough that the check is free.
_DEADLINE_CHECK_EVERY = 512

#: A ``VALUES``-only query is evaluated entirely in memory, so the store
#: deadline never sees it. Reject one whose cross product exceeds this.
_VALUES_PRODUCT_LIMIT = 100_000

#: The query forms that cannot modify the graph. Everything else is an update.
READ_ONLY_FORMS = ("SELECT", "ASK", "CONSTRUCT", "DESCRIBE")

#: From this size on, a query runs on Oxigraph unless it is one of those that
#: go to rdflib. Measured on the page's examples: about even at 8.5k triples,
#: Oxigraph 2 to 8 times faster at 43k.
OXIGRAPH_MIN_TRIPLES = 20_000

#: The engine choices: Oxigraph on a large ontology and rdflib below, or one
#: of the two always. The queries Oxigraph would answer wrongly without saying
#: so go to rdflib under either of the first two.
ENGINE_AUTO = "auto"
ENGINE_OXIGRAPH = "oxigraph"
ENGINE_RDFLIB = "rdflib"
ENGINES = (ENGINE_AUTO, ENGINE_OXIGRAPH, ENGINE_RDFLIB)

#: Regular expression syntax Python's ``re`` reads and Oxigraph's (Rust) regex
#: engine does not: backreferences, lookarounds, atomic groups, conditionals,
#: possessive quantifiers, ``\Z`` and inline comments. Oxigraph treats such a
#: pattern as an error, and a FILTER error drops the row, so the query would
#: silently match nothing.
_PYTHON_ONLY_REGEX = re.compile(
    r"\\[1-9]|\\k<|\(\?P=|\(\?<?[=!]|\(\?>|\(\?\(|[*+?}]\+|\\Z|\(\?#"
)

#: Why a query on a large ontology ran on rdflib, shown under the result.
_NOTE_REGEX = (
    "Ran on rdflib: the query's REGEX or REPLACE uses syntax Oxigraph does not "
    "support (a backreference or lookaround), or builds its pattern at run time."
)
_NOTE_LANGUAGE = (
    "Ran on rdflib: the query reads language tags with lang(), and Oxigraph "
    "would see this ontology's tags (such as {example}) in lowercase."
)
_NOTE_SPELLINGS = (
    "Ran on rdflib: this ontology writes one language tag in two cases (en-GB "
    "and en-gb, say), which Oxigraph cannot tell apart."
)
_NOTE_REFUSED = "Ran on rdflib: Oxigraph could not run the query ({reason})."


class QueryError(Exception):
    """Base class for a query the console refuses to run.

    ``engine_text`` marks a message that is rdflib's wording rather than ours:
    a parse or evaluation failure passed straight through. The page shows the
    two differently — ours is prose written to be read, the engine's is a
    diagnostic to be copied somewhere else (issue #399).
    """

    def __init__(self, message: str, *, engine_text: bool = False):
        super().__init__(message)
        self.engine_text = engine_text


class QuerySyntaxError(QueryError):
    """The query text is not valid SPARQL."""


class QueryNotAllowed(QueryError):
    """The query is valid SPARQL but not something this console will run."""


class QueryTimeout(Exception):
    """Raised from inside the store proxy when the deadline passes.

    Not a :class:`QueryError`: it is an internal control-flow signal caught by
    :func:`run_query`, which reports the timeout on the result instead.
    """


class _DeadlineStore(Store):
    """A read-through proxy that trips a deadline from inside ``triples()``.

    Wrapping the *store* rather than the graph means every graph derived from it
    during evaluation — including the ones a ``FROM``/``GRAPH`` clause resolves
    through ``dataset.get_context()`` — is bounded by the same deadline.

    The proxy is read-only on purpose. Nothing in a ``SELECT``/``ASK``/
    ``CONSTRUCT``/``DESCRIBE`` evaluation writes, so a write arriving here means
    something got past :func:`prepare`, and refusing it keeps the user's
    ontology safe by construction rather than by argument.
    """

    def __init__(self, inner: Store, deadline: float) -> None:
        self._inner = inner
        self._deadline = deadline
        super().__init__()
        # Mirror the inner store's capabilities: Graph consults these, and
        # claiming the wrong ones changes how contexts are resolved.
        self.context_aware = inner.context_aware
        self.formula_aware = inner.formula_aware
        self.graph_aware = inner.graph_aware
        self.transaction_aware = inner.transaction_aware

    def _check(self) -> None:
        if time.monotonic() > self._deadline:
            raise QueryTimeout

    def triples(self, triple_pattern, context=None) -> Iterator[Any]:  # type: ignore[override]
        self._check()
        for seen, triple in enumerate(self._inner.triples(triple_pattern, context), 1):
            if seen % _DEADLINE_CHECK_EVERY == 0:
                self._check()
            yield triple

    def __len__(self, context=None) -> int:
        return self._inner.__len__(context)

    def contexts(self, triple=None):
        return self._inner.contexts(triple)

    def namespace(self, prefix):
        return self._inner.namespace(prefix)

    def prefix(self, namespace):
        return self._inner.prefix(namespace)

    def namespaces(self):
        return self._inner.namespaces()

    def bind(self, prefix, namespace, override=True) -> None:
        """Swallow prefix binding rather than forwarding it.

        Constructing a Graph binds rdflib's default prefixes, and forwarding
        those would silently add prefixes to the user's ontology just because
        they ran a query. Reads still see every real binding through
        ``namespaces()``, which is all query evaluation needs.
        """

    def add(self, *args, **kwargs):
        raise QueryNotAllowed("The query console cannot modify the ontology.")

    def remove(self, *args, **kwargs):
        raise QueryNotAllowed("The query console cannot modify the ontology.")


def _walk(node: Any) -> Iterator[Any]:
    """Yield every algebra node under ``node``, itself included."""
    if hasattr(node, "name"):
        yield node
    if isinstance(node, dict):
        values: Any = node.values()
    elif isinstance(node, (list, tuple)):
        values = node
    else:
        return
    for value in values:
        if isinstance(value, (dict, list, tuple)):
            yield from _walk(value)


def _algebra_guard(algebra: Any) -> None:
    """Reject query shapes the deadline cannot police, before running them."""
    names = set()
    values_sizes = []
    for node in _walk(algebra):
        names.add(node.name)
        if node.name == "values":
            values_sizes.append(len(node.get("res") or []))

    # SERVICE makes rdflib open a network connection to a host named in the
    # query. That is a request the app issues on the user's behalf, from the
    # server, to wherever the query says — not something a local ontology
    # editor should offer, and not something the deadline bounds.
    if "ServiceGraphPattern" in names:
        raise QueryNotAllowed(
            "Federated queries (SERVICE) are not supported: this console only "
            "queries the ontology loaded in the app."
        )

    # FROM / FROM NAMED name a dataset to query instead of this one. Nothing
    # here can serve them: the console evaluates against a single wrapper graph
    # over the loaded ontology, so rdflib ignores the clause and answers from
    # the ontology anyway. That is the dangerous outcome — the query looks
    # honoured and the rows look right, so `FROM <somewhere-else>` returns this
    # ontology's data under another graph's name. Refusing is the only reading
    # that cannot mislead.
    if "DatasetClause" in names:
        raise QueryNotAllowed(
            "FROM and FROM NAMED are not supported: this console always queries "
            "the ontology loaded in the app, and the clause would be ignored "
            "rather than honoured. Remove it to query the loaded ontology."
        )

    # No triple pattern means evaluation never reaches the store, so the store
    # deadline never fires. Harmless at small sizes; unstoppable at large ones.
    if "BGP" not in names and prod(values_sizes or [0]) > _VALUES_PRODUCT_LIMIT:
        raise QueryNotAllowed(
            "This query matches no triples and would expand a very large VALUES "
            "cross product, which cannot be interrupted. Add a triple pattern or "
            "use smaller VALUES blocks."
        )


@dataclass(frozen=True)
class PreparedQuery:
    """A parsed, vetted query, plus what the algebra no longer remembers."""

    query: Query
    #: Whether the user wrote ``SELECT *``. Read off the parse tree because the
    #: algebra cannot answer it: an explicit projection and a ``*`` over the
    #: same variables produce an identical ``PV``, differing only in an order
    #: that is meaningful in one case and random in the other.
    select_star: bool
    #: Every variable the query names, in source order. Only consulted for
    #: ``SELECT *``, whose own order is random.
    var_order: tuple[Any, ...] = ()


def prepare(query_text: str, init_ns: dict[str, Any] | None = None) -> PreparedQuery:
    """Parse ``query_text``, rejecting anything that is not a read-only query.

    Parsing and translation are done here rather than through ``prepareQuery``
    so the parse tree can be inspected on the way past; ``prepareQuery`` is
    exactly these two calls and discards the tree. Only query forms translate,
    so every update form fails. We re-parse a failure as an update to tell the
    two cases apart: "this console is read-only" and "you have a typo" are
    different problems and deserve different messages.
    """
    if not query_text.strip():
        raise QuerySyntaxError("Enter a query to run.")
    try:
        parsed = parseQuery(query_text)
        query = translateQuery(parsed, initNs=init_ns or {})
    except Exception as exc:
        # Any parse failure is triaged below into "read-only" or "syntax error".
        try:
            parseUpdate(query_text)
        except Exception:  # noqa: BLE001 - not an update either, so it is a syntax error
            raise QuerySyntaxError(str(exc), engine_text=True) from exc
        raise QueryNotAllowed(
            "This console is read-only: it runs SELECT, ASK, CONSTRUCT and "
            "DESCRIBE queries. Updates (INSERT, DELETE, LOAD, CLEAR, DROP) are "
            "not accepted — edit the ontology through the editor pages so the "
            "change is recorded and can be undone."
        ) from exc
    _algebra_guard(query.algebra)
    return PreparedQuery(
        query=query,
        select_star=not parsed[1].projection,
        var_order=_vars_in_source_order(parsed),
    )


def _vars_in_source_order(parsed: Any) -> tuple[Any, ...]:
    """Variables in the order the query text names them.

    Read off the *parse tree*, which mirrors the source, rather than the
    algebra, which does not. The algebra places an operator that introduces a
    variable above the pattern it reads from — BIND becomes
    ``Extend(p=<the pattern>, var=?x)`` — so walking it in pre-order reports
    ?x before the pattern that precedes it in the query, and
    ``{ ?s ?p ?o . BIND(?o AS ?x) }`` came out as ``x, s, p, o``. Special-casing
    Extend would fix that one operator and leave the same inversion waiting in
    any other that binds above its child. The parse tree has no such inversion
    to correct.

    Not the raw query text either: a variable named in a comment or inside a
    string literal is not a binding, and the parser has already told them apart.
    """
    seen: list[Any] = []

    def visit(node: Any) -> None:
        # Variable subclasses str, so it has to be tested before the str guard
        # that stops us walking into URIs and literals character by character.
        if isinstance(node, Variable):
            if node not in seen:
                seen.append(node)
            return
        if isinstance(node, (str, bytes)):
            return
        if isinstance(node, dict):
            for value in node.values():
                visit(value)
            return
        # Lists, and the ParseResults the parser returns at the top level.
        if hasattr(node, "__iter__"):
            for value in node:
                visit(value)

    visit(parsed)
    return tuple(seen)


def ordered_vars(
    var_order: tuple[Any, ...], result_vars: Any, select_star: bool
) -> list[Any]:
    """The result's variables, in a stable order.

    ``SELECT *`` gets its projection from a *set* in rdflib
    (``PV = list(VS)``), so its column order is whatever hash randomisation
    produced and differs between runs: the same query exported twice can come
    back with its columns rearranged. Those get query order instead.

    An explicit projection is returned untouched. It is already in the order
    the user wrote, and that order is *only* in ``PV`` — the algebra keeps no
    record of the SELECT clause, so reordering it against the pattern would
    turn ``SELECT ?o ?s`` into ``s, o``.

    Anything the walk did not reach sorts by name after everything it did, so
    a variable this cannot place is never dropped and never reintroduces the
    randomness this exists to remove.
    """
    result_vars = list(result_vars or [])
    if not select_star:
        return result_vars
    order = {var: i for i, var in enumerate(var_order)}
    return sorted(result_vars, key=lambda v: (order.get(v, len(order)), str(v)))


def query_form(query: Query) -> str:
    """The query's form, e.g. ``"SELECT"``. ``""`` when it cannot be read."""
    name = getattr(query.algebra, "name", "") or ""
    # rdflib names these SelectQuery / AskQuery / ConstructQuery / DescribeQuery.
    form = name.removesuffix("Query").upper()
    return form if form in READ_ONLY_FORMS else ""


def format_term(term: Node | None, prefixes: list[tuple[str, str]]) -> str:
    """Render one result term as text for the page's table.

    Shortens URIs against ``prefixes`` (longest namespace first, so the most
    specific binding wins). Deliberately does not go through rdflib's
    ``normalizeUri``/``compute_qname``, which *bind* a generated prefix as a
    side effect and would leave ``ns1:`` bindings on the user's ontology.
    """
    if isinstance(term, URIRef):
        text = str(term)
        for prefix, namespace in prefixes:
            if text.startswith(namespace) and len(text) > len(namespace):
                local = text[len(namespace) :]
                if not any(c in local for c in "/#"):
                    # The ontology's own namespace is bound to the empty
                    # prefix, and Turtle writes that as ``:Person`` — keep the
                    # colon so the console reads like the Source page rather
                    # than showing a bare, ambiguous local name.
                    return f"{prefix}:{local}"
        return text
    if isinstance(term, Literal):
        return f"{term}@{term.language}" if term.language else str(term)
    if isinstance(term, BNode):
        return f"_:{term}"
    return "" if term is None else str(term)


#: The largest number a numeric table column shows: JavaScript's largest safe
#: integer. Streamlit's renderer refuses a whole number past it, and every
#: float past it is a whole number. It also keeps a column that holds
#: fractions, and so becomes floats, from rounding its whole numbers. Below
#: it, the page shows each number as JavaScript writes it, which for the
#: values :func:`term_number` returns is the number exactly.
_TABLE_NUMBER_LIMIT = 2**53 - 1


def _well_typed(term: Literal) -> bool:
    """Whether a literal's text is valid for its datatype.

    rdflib says so only for a literal it built from text, such as one parsed
    from the ontology. One a query builds or copies (a count, a ``VALUES``
    entry) has ``ill_typed`` None, so its text is checked here.
    """
    if term.ill_typed is None and term.datatype is not None:
        term = Literal(str(term), datatype=term.datatype)
    return not term.ill_typed


def term_number(term: Node | None) -> int | float | None:
    """A numeric literal's value as a Python number that is exactly that
    value: an int for the integer types, and a float for float, double and a
    decimal that a float holds (``2.50``, ``0.1``).

    None for any other term, and for the numbers that would be shown as
    another value: an ill-typed one (``"128"^^xsd:byte``), NaN and the
    infinities, and a decimal no float is, such as ``9007199254740993.0`` or a
    division to 28 places.
    """
    if not isinstance(term, Literal) or not _well_typed(term):
        return None
    value = term.value
    # An exact type test: xsd:boolean values are bools, and bool is an int.
    if type(value) is int:
        return value
    if type(value) is float:
        return value if isfinite(value) else None
    if type(value) is Decimal and value.is_finite():
        number = float(value)
        # The float's shortest text is what JSON and the table show, so it has
        # to be the same number as the decimal.
        return number if Decimal(repr(number)) == value else None
    return None


def _numeric_column(
    cells: list[Node | None], numbers: list[int | float | None]
) -> bool:
    """Whether a column can be shown as numbers without changing one: each
    bound cell is a number, none past :data:`_TABLE_NUMBER_LIMIT`."""
    values = [n for term, n in zip(cells, numbers, strict=True) if term is not None]
    return bool(values) and all(
        n is not None and abs(n) <= _TABLE_NUMBER_LIMIT for n in values
    )


def json_cell(term: Node | None) -> Any:
    """One result term as JSON, for the API: typed, so a client need not parse
    the text of a cell to use it.

    An IRI is its full text and a blank node ``_:label``. A number is a JSON
    number (see :func:`term_number`), an ``xsd:boolean`` a JSON boolean, and
    a plain or ``xsd:string`` literal a JSON string. A literal with a language
    tag is ``{"value", "lang"}``, and any other literal ``{"value",
    "datatype"}`` with the datatype's full IRI: a date, say, an ill-typed
    value, or a decimal no JSON number holds exactly. Unbound is null.
    """
    if term is None:
        return None
    if isinstance(term, BNode):
        return f"_:{term}"
    if not isinstance(term, Literal):
        return str(term)
    if term.language:
        return {"value": str(term), "lang": term.language}
    if term.datatype is None or term.datatype == XSD.string:
        return str(term)
    number = term_number(term)
    if number is not None:
        return number
    if term.datatype == XSD.boolean and _well_typed(term):
        return bool(term.value)
    return {"value": str(term), "datatype": str(term.datatype)}


def csv_cell(term: Node | None) -> str:
    """One result term as a field of the SPARQL 1.1 CSV results format: an IRI
    in full, a literal's text without its tag or datatype, a blank node as
    ``_:label``, and an unbound variable as an empty field."""
    if term is None:
        return ""
    if isinstance(term, BNode):
        return f"_:{term}"
    return str(term)


#: A cell of the page's table: a number, display text, or None for unbound.
TableCell = str | int | float | None


def sorted_prefixes(graph: Graph) -> list[tuple[str, str]]:
    """The graph's prefix bindings, longest namespace first."""
    return sorted(
        ((str(p), str(n)) for p, n in graph.namespaces()),
        key=lambda item: len(item[1]),
        reverse=True,
    )


@dataclass
class QueryResult:
    """The outcome of one run. Partial results are still results.

    ``timed_out`` and ``truncated`` are reported rather than raised so a query
    that was cut short still shows the rows it did produce.
    """

    form: str
    columns: list[str] = field(default_factory=list)
    #: The terms each row binds, in column order, None where a variable is
    #: unbound: typed, so each use formats them its own way (the table,
    #: :func:`rows_to_csv`, :func:`json_cell`).
    rows: list[list[Node | None]] = field(default_factory=list)
    ask: bool | None = None
    graph: Graph | None = None
    #: The source graph's prefix bindings when the query ran, longest
    #: namespace first, for :func:`format_term`.
    prefixes: list[tuple[str, str]] = field(default_factory=list)
    #: The identifier of the graph the query ran against, so a result kept on
    #: the page can be told apart from the ontology that replaced its source
    #: (issue #395). Taken when the query runs, not when the result is used.
    source_graph: str = ""
    truncated: bool = False
    timed_out: bool = False
    elapsed: float = 0.0
    #: Which engine answered: :data:`ENGINE_RDFLIB` or :data:`ENGINE_OXIGRAPH`.
    engine: str = ENGINE_RDFLIB
    #: Why rdflib answered a query that would have gone to Oxigraph, for the
    #: page to show under the result. Empty otherwise.
    engine_note: str = ""

    @property
    def row_count(self) -> int:
        return len(self.rows)

    @cached_property
    def table(self) -> dict[str, list[TableCell]]:
        """:func:`table_columns`, worked out once: the page draws a result it
        keeps again on every rerun, and at the row cap this takes a third of a
        second."""
        return table_columns(self)

    @property
    def row_uris(self) -> list[list[str]]:
        """The URIs each row names, in column order and once each, for showing
        a result on the graph (issue #395)."""
        return [_uris_in(row) for row in self.rows]


def _uris_in(terms) -> list[str]:
    """The URIs among ``terms``, in order and once each."""
    return list(dict.fromkeys(str(t) for t in terms if isinstance(t, URIRef)))


def table_columns(result: QueryResult) -> dict[str, list[TableCell]]:
    """The result's columns for the page's table, by name.

    A column of numbers holds numbers, so it sorts and aligns as one, unless
    showing it that way would change one of them (see :func:`_numeric_column`);
    any other column holds :func:`format_term`'s text. An unbound cell is
    None, which the table shows apart from an empty string.
    """
    table: dict[str, list[TableCell]] = {}
    for i, name in enumerate(result.columns):
        cells = [row[i] for row in result.rows]
        numbers: list[int | float | None] = [term_number(term) for term in cells]
        if _numeric_column(cells, numbers):
            table[name] = list(numbers)
        else:
            table[name] = [
                None if term is None else format_term(term, result.prefixes)
                for term in cells
            ]
    return table


def run_query(
    graph: Graph,
    query_text: str,
    *,
    timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
    max_rows: int = DEFAULT_MAX_ROWS,
    engine: str = ENGINE_AUTO,
) -> QueryResult:
    """Run a read-only query against ``graph`` under a deadline and a row cap.

    With ``engine`` left at :data:`ENGINE_AUTO`, a query on a graph of
    :data:`OXIGRAPH_MIN_TRIPLES` or more runs on Oxigraph, and
    :data:`ENGINE_OXIGRAPH` sends it there at any size; either way a query
    that Oxigraph would answer differently without saying so goes to rdflib
    (see the module docstring). :data:`ENGINE_RDFLIB` runs every query on
    rdflib.

    Raises :class:`QueryError` for a query that is refused outright; a query
    that runs but is cut short comes back with ``timed_out``/``truncated`` set.
    """
    max_rows = max(1, min(int(max_rows), MAX_ROWS_CEILING))
    timeout_seconds = max(
        MIN_TIMEOUT_SECONDS, min(float(timeout_seconds), MAX_TIMEOUT_SECONDS)
    )
    prepared = prepare(query_text, dict(graph.namespaces()))
    form = query_form(prepared.query)

    started = time.monotonic()
    deadline = started + timeout_seconds
    result = QueryResult(
        form=form,
        source_graph=str(graph.identifier),
        prefixes=sorted_prefixes(graph),
    )
    if engine == ENGINE_OXIGRAPH or (
        engine == ENGINE_AUTO and len(graph) >= OXIGRAPH_MIN_TRIPLES
    ):
        note = _on_oxigraph(graph, query_text, prepared, deadline, max_rows, result)
        if note is None:
            result.engine = ENGINE_OXIGRAPH
            result.elapsed = time.monotonic() - started
            return result
        result.engine_note = note
    _on_rdflib(graph, prepared, deadline, max_rows, result)
    result.elapsed = time.monotonic() - started
    return result


def _on_oxigraph(
    graph: Graph,
    query_text: str,
    prepared: PreparedQuery,
    deadline: float,
    max_rows: int,
    result: QueryResult,
) -> str | None:
    """Answer the query on Oxigraph into ``result``, or say why rdflib
    should: the note the page shows, with ``result`` untouched."""
    algebra = prepared.query.algebra
    if _regex_needs_python(algebra):
        return _NOTE_REGEX
    nt = graph.serialize(format="nt")
    spellings = sparql_oxigraph.language_spellings(nt)
    if spellings is None:
        return _NOTE_SPELLINGS
    mixed_case = next((tag for tag in spellings.values() if tag != tag.lower()), None)
    if mixed_case is not None and _reads_language_tags(algebra):
        return _NOTE_LANGUAGE.format(example=mixed_case)
    try:
        answer = sparql_oxigraph.run(
            nt,
            query_text,
            dict(result.prefixes),
            deadline=deadline,
            max_rows=max_rows,
            spellings=spellings,
        )
    except sparql_oxigraph.Refused as exc:
        return _NOTE_REFUSED.format(reason=exc)
    result.timed_out = answer.timed_out
    result.truncated = answer.truncated
    if result.form == "ASK":
        result.ask = answer.ask
    elif result.form in ("CONSTRUCT", "DESCRIBE"):
        result.columns = ["subject", "predicate", "object"]
        result.graph = _bound_like(graph)
        for triple in answer.triples:
            result.graph.add(triple)
            result.rows.append(list(triple))
    else:
        position = {name: i for i, name in enumerate(answer.variables)}
        columns = ordered_vars(
            prepared.var_order,
            [Variable(name) for name in answer.variables],
            prepared.select_star,
        )
        result.columns = [str(v) for v in columns]
        for row in answer.rows:
            result.rows.append([row[position[str(v)]] for v in columns])
    return None


def _regex_needs_python(algebra: Any) -> bool:
    """Whether a REGEX or REPLACE in the query has a pattern Oxigraph may read
    differently: one built at run time, or one using Python-only syntax."""
    for node in _walk(algebra):
        if node.name in ("Builtin_REGEX", "Builtin_REPLACE"):
            pattern = node.get("pattern")
            if not isinstance(pattern, Literal) or _PYTHON_ONLY_REGEX.search(
                str(pattern)
            ):
                return True
    return False


def _reads_language_tags(node: Any, in_langmatches: bool = False) -> bool:
    """Whether the query reads a language tag with ``lang()`` anywhere but in
    ``langMatches``, which compares tags regardless of case."""
    if isinstance(node, dict):
        name = getattr(node, "name", None)
        if name == "Builtin_LANG" and not in_langmatches:
            return True
        return any(
            _reads_language_tags(
                value,
                in_langmatches or (name == "Builtin_LANGMATCHES" and key == "arg1"),
            )
            for key, value in node.items()
        )
    if isinstance(node, (list, tuple)):
        return any(_reads_language_tags(value, in_langmatches) for value in node)
    return False


def _bound_like(graph: Graph) -> Graph:
    """An empty graph with ``graph``'s prefix bindings, for a constructed result."""
    built = Graph()
    for prefix, namespace in graph.namespaces():
        built.bind(prefix, namespace)
    return built


def _on_rdflib(
    graph: Graph,
    prepared: PreparedQuery,
    deadline: float,
    max_rows: int,
    result: QueryResult,
) -> None:
    """Answer the query on rdflib into ``result``, bounded by ``deadline``."""
    query = prepared.query
    form = result.form
    # Same identifier as the source graph: the default store is context-aware,
    # so a wrapper graph with a fresh identifier addresses an empty context and
    # every query silently returns nothing.
    bounded = Graph(
        store=_DeadlineStore(graph.store, deadline), identifier=graph.identifier
    )
    try:
        answer = bounded.query(query)
        if form == "ASK":
            result.ask = bool(answer.askAnswer)
        elif form in ("CONSTRUCT", "DESCRIBE"):
            built = _bound_like(graph)
            result.columns = ["subject", "predicate", "object"]
            for triple in answer.graph or ():
                if len(result.rows) >= max_rows:
                    result.truncated = True
                    break
                if time.monotonic() > deadline:
                    result.timed_out = True
                    break
                built.add(triple)
                result.rows.append(list(triple))
            result.graph = built
        else:
            # Stable column order: rdflib derives SELECT * from a set, so the
            # order is otherwise randomised per run.
            columns = ordered_vars(
                prepared.var_order, answer.vars, prepared.select_star
            )
            result.columns = [str(v) for v in columns]
            for row in answer:
                if len(result.rows) >= max_rows:
                    result.truncated = True
                    break
                if time.monotonic() > deadline:
                    result.timed_out = True
                    break
                # A SELECT result iterates ResultRow, which the union type on
                # Result.__iter__ (shared with ASK and CONSTRUCT) does not say.
                bindings = cast(ResultRow, row)
                result.rows.append([bindings[v] for v in columns])
    except QueryTimeout:
        result.timed_out = True
    except QueryError:
        raise
    except Exception as exc:
        # An evaluation failure belongs to the user's query (a bad datatype in a
        # FILTER, say), so it is reported as one rather than as an app crash.
        raise QueryError(str(exc), engine_text=True) from exc


def rows_to_csv(columns: list[str], rows: list[list[Node | None]]) -> str:
    """Result rows in the SPARQL 1.1 CSV results format, for download: what
    another tool can read without this ontology's prefixes (see
    :func:`csv_cell`)."""
    import csv
    import io

    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(columns)
    writer.writerows([csv_cell(term) for term in row] for row in rows)
    return buffer.getvalue()
