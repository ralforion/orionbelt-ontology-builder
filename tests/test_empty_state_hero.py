# SPDX-FileCopyrightText: RALFORION d.o.o.
#
# SPDX-License-Identifier: BUSL-1.1

"""The intro shown to someone with nothing loaded yet.

It says what the app is on a first visit and then gets out of the way. Both
halves matter: a banner that outlived the empty ontology would push every page's
real content down for the rest of the session, on all thirteen pages.
"""

import ast
from pathlib import Path

from orionbelt_ontology_builder.app import _ontology_is_empty
from orionbelt_ontology_builder.ontology_manager import OntologyManager

_APP = Path(__file__).resolve().parent.parent / "orionbelt_ontology_builder" / "app.py"


HERO_TITLE = "OrionBelt Ontology Builder"
_PACKAGE = _APP.parent
_README = _PACKAGE.parent / "README.md"


def _hero_guards():
    """Every ``if`` whose body prints the hero title, as AST nodes."""
    tree = ast.parse(_APP.read_text(encoding="utf-8"))
    return [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.If)
        and any(HERO_TITLE in ast.dump(stmt) for stmt in node.body)
    ]


def test_the_hero_is_gated_on_an_empty_ontology():
    """It must sit inside a condition, not be emitted unconditionally."""
    guards = _hero_guards()
    assert guards, f"the hero title {HERO_TITLE!r} is not inside any `if`"
    assert all("_ontology_is_empty" in ast.dump(g.test) for g in guards), (
        "the hero must be gated on _ontology_is_empty, so it disappears as soon "
        "as there is something to work on"
    )


def test_the_readme_says_where_the_mark_is_registered():
    """A bare ® claims registration wherever the README is read; the mark is an
    EU trade mark only, so the notice names the register and the owners."""
    readme = _README.read_text(encoding="utf-8")
    assert (
        "OrionBelt® is a trademark registered in the European Union "
        "(EUTM 019338987), owned by Ralf Becher and RALFORION d.o.o."
    ) in readme
    assert readme.count("®") == 1, "every ® in the README needs that notice"


def test_the_app_shows_no_unqualified_registration_mark():
    """The hosted app is reachable everywhere, and no screen has room for the
    notice, so no string in its code holds a ® (escaped or not; comments may)."""
    offenders = [
        f"{path.relative_to(_PACKAGE)}:{node.lineno}"
        for path in sorted(_PACKAGE.rglob("*.py"))
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
        if isinstance(node, ast.Constant)
        and isinstance(node.value, str)
        and "®" in node.value
    ]
    assert not offenders, f"® in the app: {offenders}"


def test_an_untouched_ontology_counts_as_empty():
    """A fresh session: metadata only, so the hero shows."""
    assert _ontology_is_empty(OntologyManager("http://example.org/o#"))


def test_one_class_is_enough_to_retire_the_hero():
    ont = OntologyManager("http://example.org/o#")
    ont.add_class("Person")
    assert not _ontology_is_empty(ont)


def test_metadata_alone_does_not_retire_the_hero():
    """Naming an ontology is not the same as having built anything in it."""
    ont = OntologyManager("http://example.org/o#")
    ont.set_ontology_metadata(label="My ontology", comment="Notes")
    assert _ontology_is_empty(ont)
