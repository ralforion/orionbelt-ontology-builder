<p align="center">
  <img src="https://raw.githubusercontent.com/ralforion/orionbelt-ontology-builder/main/orionbelt_ontology_builder/assets/ORIONBELT_Logo.png" alt="OrionBelt Logo" width="400">
</p>

<h1 align="center">OrionBelt Ontology Builder</h1>

<p align="center"><strong>A browser-based ontology workbench built with Streamlit and rdflib</strong></p>

<p align="center">
  Build and explore OWL ontologies directly in your browser.
</p>

<p align="center">
  ✔ Visual graph editor<br>
  ✔ OWL RL reasoning &amp; consistency checks<br>
  ✔ OWL + SKOS in one workbench<br>
  ✔ SKOS &amp; SKOS-XL labels, mappings, poly-hierarchy, 23 checks<br>
  ✔ Read-only SPARQL console<br>
  ✔ RDF/OWL import &amp; export<br>
  ✔ Pure Python: <a href="https://orionbelt.streamlit.app/">hosted app</a>, browser or desktop
</p>

[![GitHub stars](https://img.shields.io/github/stars/ralforion/orionbelt-ontology-builder?style=social)](https://github.com/ralforion/orionbelt-ontology-builder)
[![PyPI](https://img.shields.io/pypi/v/orionbelt-ontology-builder?logo=pypi&logoColor=white&label=PyPI&color=purple)](https://pypi.org/project/orionbelt-ontology-builder/)
[![Python 3.12+](https://img.shields.io/badge/python-3.12+-blue.svg)](https://www.python.org/downloads/)
[![License: BUSL-1.1](https://img.shields.io/badge/License-BUSL--1.1-orange.svg)](https://github.com/ralforion/orionbelt-ontology-builder/blob/main/LICENSE)

[![Streamlit](https://img.shields.io/badge/Streamlit-1.28+-FF4B4B.svg?logo=streamlit&logoColor=white)](https://streamlit.io)
[![rdflib](https://img.shields.io/badge/rdflib-7.0+-2E86C1.svg)](https://rdflib.readthedocs.io)
[![OWL-RL](https://img.shields.io/badge/OWL--RL-reasoning-green.svg)](https://owl-rl.readthedocs.io)
[![vis-network](https://img.shields.io/badge/vis--network-9.1-97C2FC.svg)](https://visjs.github.io/vis-network/docs/network/)

[![Docker Hub](https://img.shields.io/docker/v/ralforion/orionbelt-ontology-builder?logo=docker&logoColor=white&label=Docker%20Hub&color=2496ED&sort=semver)](https://hub.docker.com/r/ralforion/orionbelt-ontology-builder/tags)
[![Docker pulls](https://img.shields.io/docker/pulls/ralforion/orionbelt-ontology-builder?logo=docker&logoColor=white&color=2496ED)](https://hub.docker.com/r/ralforion/orionbelt-ontology-builder)
[![Image size](https://img.shields.io/docker/image-size/ralforion/orionbelt-ontology-builder/latest?logo=docker&logoColor=white&color=2496ED)](https://hub.docker.com/r/ralforion/orionbelt-ontology-builder/tags)

**Try it now:** [orionbelt.streamlit.app](https://orionbelt.streamlit.app/)

<p align="center">
  <img src="https://raw.githubusercontent.com/ralforion/orionbelt-ontology-builder/main/orionbelt_ontology_builder/assets/OrionBelt_Ontology_Builder.png" alt="OrionBelt Ontology Builder Screenshot" width="800">
</p>

---

## What is this?

OrionBelt lets you build, edit, and maintain OWL ontologies and SKOS vocabularies in your browser. No Java, no desktop install - just `pip install` and go.

And you can talk to your ontology: connect Claude or another MCP client to the app on your machine, ask what the ontology says or how two things are connected, or have it model a whole new domain while you watch the changes arrive. [See a session](#a-session-with-an-agent).

It works with **OWL ontologies** (classes as `owl:Class`, properties as `owl:ObjectProperty` / `owl:DatatypeProperty`). Pure RDFS vocabularies like schema.org that use `rdfs:Class` and `rdf:Property` are not currently surfaced in the Classes / Properties panels.

It's not trying to be Protégé. It's meant for people who want something lighter: a workbench that's easy to pick up, hard to break things with, and good enough for real ontology work.

## What it's good at

**Talking to your ontology.** An AI agent (Claude Desktop, Claude Code or any MCP client) can explain your ontology, find how two things connect, query it, and extend it. Every change can be previewed as a dry run first, shows up in the open app with a note of what changed, and is one step you can undo. It runs locally, against the ontology open in your app: see [API and MCP server](#api-and-mcp-server).

**Not losing your work.** Every change creates an undo checkpoint. Deletes show you what will break before you confirm. Imports show a diff so you can review before applying.

**Keeping your ontology clean.** Validation catches orphan classes, domain/range mismatches, missing annotations, and SKOS-specific issues like broader/narrower cycles. Model quality rules point out redundant hierarchy edges, disconnected islands and naming problems, and SHACL shapes check the data against your own constraints. Not just "you have warnings" but "here's what's wrong and where."

**Moving fast in large ontologies.** Global search across everything, including what an entity's annotations say about it, so a definition or a scope note finds it when the name does not. Usage/backlink views for any resource. Click a node in the graph and jump straight to the editor. Bulk add/edit/delete so you're not filling out forms one entity at a time.

**Working with others.** Merge-aware imports with three strategies (replace, merge, merge-overwrite). Conflict detection. Prefix reconciliation. Change reports you can download. You can actually review what an import would do before committing it.

---

## Features

### Ontology editing

Full CRUD for classes, object/data properties, individuals, restrictions, relations, and annotations. Hierarchy management, rename with reference updates, and tabbed editing per entity type.

### Bulk operations

Every entity page has a Bulk Operations tab:

- **Add** - paste names (one per line) or CSV with headers like `Name, Label, Parent`
- **Edit** - spreadsheet view of all entities with editable labels, comments, parents
- **Delete** - multi-select and remove in one go

Annotations have their own bulk editor with per-row add/delete actions, and an
Annotation Types tab that renames a type you invented — every annotation using
it is rewritten, so no values are lost.

### Language codes

Every Language field is a searchable list of codes with the language they name
(`eng · English`), so a tag can be found by either half. Two packs ship with the
app — ISO 639-3 (alpha-3, including the historical languages ISO 639-1 has no
code for) and ISO 639-1 (alpha-2). A Language Packs tab under Annotations builds
packs of your own: the short list of languages one ontology actually uses, or
private codes for a language no standard names, importable and exportable as
JSON. The pack picked there is the pack every Language field draws from, on
every page, and the sidebar carries the same choice so it can be switched
without leaving the page you are on. Any BCP 47 tag can still be typed straight
into the field, pack or no pack.

### SKOS vocabularies

A dedicated page for building controlled vocabularies:

- Concept schemes with concept counts
- Concepts with labels and notes in any number of languages: `prefLabel`,
  `altLabel`, `hiddenLabel`, `definition`, `scopeNote` and the rest
- SKOS-XL labels written, edited and removed beside the plain ones, and a
  whole vocabulary converted between the two forms (see below)
- `notation`, top concepts, and poly-hierarchy (a concept may have several parents)
- Full SKOS relation support (broader, narrower, related, all match types),
  with mapping properties able to point at an external IRI such as Wikidata
- An edge that would make a concept its own ancestor is refused as you save it
- Hierarchy tree view, filterable by scheme

#### SKOS-XL labels

SKOS-XL makes a label a resource of its own: a `skosxl:Label` with exactly one
`skosxl:literalForm`, linked from the concept by `skosxl:prefLabel`,
`altLabel` or `hiddenLabel`. Because the label has an identity, statements
can be made about it, such as a note, a date or a link to another label.
AGROVOC and EuroVoc publish their labels this way.

- **Writing them.** The label kinds in a concept's editor include
  `skosxl:prefLabel`, `skosxl:altLabel` and `skosxl:hiddenLabel`, and the Add
  Concept form can write the preferred label as one. A new label resource is
  named after its concept and language, `Dog_xl_en`, in the concept's
  namespace. When a vocabulary already labels in SKOS-XL, the editor offers
  that form first.
- **Editing them.** Changing a SKOS-XL label's text keeps the resource, so
  what is said about it stays with it. Removing one deletes the resource and
  its statements, unless another concept shares it or it is also something
  other than a label, such as a collection.
- **One preferred label per language** holds across both forms, because a
  SKOS-XL label entails the plain label with the same text (SKOS Reference
  S55-S57). A new `prefLabel` replaces a different one in its language,
  whichever form either is in; the same text in both forms is one label and
  stays.
- **Converting.** The SKOS-XL section of the SKOS page turns every plain
  label into a SKOS-XL label, or every SKOS-XL label into the plain label it
  entails. The second can keep the label resources, adding plain copies for
  consumers that read plain SKOS only (SKOS Reference B.3.4.1).

From Python: `add_xl_label()`, `remove_xl_label()`, `set_xl_label_text()`,
`convert_labels_to_xl()` and `convert_xl_labels_to_plain(keep_xl=True)`.
Each concept from `get_concepts()` lists its SKOS-XL labels under
`xl_labels`, each with the `label` resource it is addressed by.

#### Concept scheme metadata

A published vocabulary carries Dublin Core terms on its ConceptScheme, and
consumers rely on them: AGROVOC, EuroVoc and LCSH all do this. The Concept
Schemes page edits them, and `set_scheme_metadata()` writes them from Python.

| Field | Property | Written as |
|---|---|---|
| `title` | `dcterms:title` | language-tagged text, one per language |
| `description` | `dcterms:description` | language-tagged text, one per language |
| `creator` | `dcterms:creator` | a name, or an IRI identifying one; repeatable |
| `publisher` | `dcterms:publisher` | a name, or an IRI identifying one; repeatable |
| `contributor` | `dcterms:contributor` | a name, or an IRI identifying one; repeatable |
| `created` | `dcterms:created` | `YYYY`, `YYYY-MM` or `YYYY-MM-DD`, typed by precision |
| `issued` | `dcterms:issued` | `YYYY`, `YYYY-MM` or `YYYY-MM-DD`, typed by precision |
| `modified` | `dcterms:modified` | `YYYY`, `YYYY-MM` or `YYYY-MM-DD`, typed by precision |
| `license` | `dcterms:license` | an absolute IRI |
| `source` | `dcterms:source` | an absolute IRI |
| `rights` | `dcterms:rights` | language-tagged text, one per language |
| `versionInfo` | `owl:versionInfo` | plain text |

The shapes matter. A date is typed by how much of it was given, so a
vocabulary that records only `2019` is not forced to invent a month and a
day. A licence is stored as a resource rather than as text about one, so a
consumer can follow it. A creator may be either a name or an identifier such
as an ORCID, and is stored as whichever it is.

`versionInfo` is `owl:versionInfo` rather than a Dublin Core term: nothing in
DC is used for a vocabulary version in practice.

#### What SKOS validation checks

23 checks in three tiers. The page groups results by check and lets you
switch either advisory tier off, which is what makes it usable on a large
imported vocabulary. `validate_skos()` returns the same list to Python callers,
each issue carrying a stable `type`, a `severity`, the `subject` concept and its
`subject_uri`.

**Errors.** Broken data, or a condition the SKOS Reference states outright. Always checked.

| Check | What it means | Source |
|---|---|---|
| `missing_prefLabel` | The concept has no skos:prefLabel in any language. | Practice |
| `multi_prefLabel_per_lang` | More than one skos:prefLabel shares a language tag. | SKOS Reference S14 |
| `empty_label` | A label literal is empty or only whitespace. | Practice |
| `self_relation` | The concept is its own broader, narrower or related. | Practice |
| `dangling_relation` | A broader, narrower or related link points at something that is not a Concept here. Mapping properties are exempt: reaching outside the vocabulary is what they are for. | Practice |
| `relation_clash` | Two concepts are skos:related and also connected up or down the hierarchy. | SKOS Reference S27 |
| `broader_cycle` | A chain of skos:broader links returns to its start. | qSKOS |
| `xl_literal_form` | A SKOS-XL label resource has no skosxl:literalForm, or more than one. | SKOS Reference S52 |
| `xl_label_disjoint` | A SKOS-XL label resource is also a skos:Concept, skos:ConceptScheme or skos:Collection. | SKOS Reference S48 |

**Conventions.** Thesaurus practice rather than broken data. Switch off with `check_conventions=False`.

| Check | What it means | Source |
|---|---|---|
| `missing_lang` | A label carries no language tag. | Practice |
| `label_overlap` | One concept uses the same text in the same language as two of prefLabel, altLabel and hiddenLabel. | SKOS Reference S13 |
| `duplicate_prefLabel` | Two concepts in one scheme share a prefLabel in the same language. | qSKOS |
| `ambiguous_prefLabel` | Two concepts anywhere in the vocabulary share a prefLabel in the same language, without sharing a scheme. | qSKOS |
| `orphan` | The concept has no broader, narrower or related concept and is not a top concept, so nothing reaches it. | qSKOS |
| `top_with_broader` | A top concept of a scheme also has a broader concept in that same scheme. Having one in another scheme is fine. | Practice |
| `hierarchy_redundancy` | A direct broader concept is already reachable through another parent, so the edge says nothing new. | qSKOS |
| `mapping_within_scheme` | A mapping property links two concepts of the same scheme; it is meant for links between vocabularies. | Practice |
| `notation_lang_tagged` | A skos:notation carries a language tag. A notation is a code in a symbol scheme and takes a datatype instead. | SKOS Reference 6.5 |

**Editorial.** Completeness and vocabulary shape. Switch off with `check_editorial=False`.

| Check | What it means | Source |
|---|---|---|
| `no_scheme` | The concept belongs to no ConceptScheme. | Practice |
| `scheme_untitled` | A ConceptScheme has neither a dcterms:title nor an rdfs:label, leaving a consumer only its URI. | Practice |
| `undocumented` | The concept has neither a definition nor a scopeNote. | Practice |
| `valueless_association` | Two concepts are skos:related and already share a parent, which relates them anyway. | qSKOS |
| `disconnected_components` | A cluster of concepts has no link to the main body of the vocabulary. | qSKOS |

#### Fixing what it finds

7 of the checks can be repaired automatically. Each is its own button on
the validation panel, and each lands in the undo stack as a checkpoint.

| Check | The fix |
|---|---|
| `missing_lang` | Stamp a language tag on labels that carry none. |
| `self_relation` | Remove the self-referential relation, and its inverse. |
| `dangling_relation` | Remove relations pointing at something that is not a Concept here. |
| `top_with_broader` | Retract topConceptOf where the concept has a broader in that scheme. |
| `label_overlap` | Remove the duplicate of a label held under two kinds. |
| `hierarchy_redundancy` | Remove a broader edge already implied by another parent. |
| `broader_cycle` | Break each hierarchy cycle by removing one edge. |

There is deliberately no "fix everything" button. Breaking a hierarchy cycle
and dropping a redundant edge both discard something the author may have
meant, so the choice belongs to them, one class at a time. The rest of the
checks describe things only an author can settle, such as what a concept
means or which scheme it belongs to, and guessing would be worse than
reporting. A fix re-tags a SKOS-XL label in place but never deletes one,
since that would take whatever is said about the label with it.

From Python: `autofix_skos("missing_lang", lang="en")` returns how many
issues it resolved.

Sources cite the SKOS Reference integrity condition where the condition is
stated there, [qSKOS](https://github.com/cmader/qSKOS) where the check comes
from that tool's published quality criteria, and say "practice" where it is
thesaurus convention rather than anything normative.
### Templates

Five starter templates you can merge into or replace your current ontology: Organization, Product Catalog, Event, Person/Contact, and SKOS Thesaurus. Each is a valid Turtle snippet with a preview before you apply it.

The SKOS Thesaurus template validates clean at every tier, so it is a starting point rather than a first batch of warnings, and it demonstrates the parts of SKOS worth copying: language-tagged labels, an `altLabel` and a `scopeNote`, notations, a top concept, and an `exactMatch` to Wikidata. For more than a template has room for, `orionbelt_ontology_builder/samples/skos-showcase.ttl` adds poly-hierarchy, membership of two schemes, labels in three languages, a `hiddenLabel`, and mappings to Wikidata and AGROVOC.

### Upper Ontologies

Start from a professionally built upper ontology instead of redefining foundational concepts for every project. Two options ship in the box:

- [**gist**](https://www.semanticarts.com/gist/) by Semantic Arts — a minimalist upper ontology covering ~100 classes (Event, Person, Organization, Agreement, Specification, etc.) and ~100 properties. Select which modules to load (Core, RDFS Annotations, SubClass Assertions, Media Types) and merge or replace your current ontology.
- [**gUFO**](https://nemo-ufes.github.io/gufo/) (gentle UFO) — a lightweight OWL implementation of the Unified Foundational Ontology, suitable for OntoUML-style conceptual modeling with kinds, roles, phases, events, situations, qualities, and relators.

### Reference Ontologies

A separate tab for importing widely-used domain and reference vocabularies. The loader supports both bundled vocabularies (instant) and on-demand downloads (verified against a pinned SHA256 and cached on disk). Currently ships with [**PROV-O**](https://www.w3.org/TR/prov-o/), [**FOAF**](http://xmlns.com/foaf/spec/), and [**GoodRelations**](http://www.heppnetz.de/ontologies/goodrelations/) — all bundled.

### Import & export

| Format    | Extension  | Import | Export |
| --------- | ---------- | ------ | ------ |
| Turtle    | .ttl       | ✅     | ✅     |
| RDF/XML   | .owl, .rdf | ✅     | ✅     |
| N-Triples | .nt        | ✅     | ✅     |
| N3        | .n3        | ✅     | ✅     |
| JSON-LD   | .jsonld    | ✅     | ✅     |

Imports on an empty ontology go straight through. Otherwise you get a review panel: diff summary, conflict table, prefix changes, import mode selector, and a downloadable change report.

### Validation & reasoning

- Missing labels, domains, ranges
- Orphan classes, domain/range mismatches
- Untyped individuals
- SKOS checks (see above)
- RDFS reasoning computed natively (seconds even at 200,000 triples), with a
  lean option that leaves out what every RDFS graph implies, and OWL-RL
  reasoning via owlrl; both run in a separate process with progress, a
  10 minute limit and a Cancel button, so a long closure never freezes the app

### Model quality

Advisory rules on how well the model is made, separate from validation: missing
labels and definitions, placeholder text, duplicate and near-duplicate labels,
naming conventions, hierarchy cycles and redundant subclass edges, disconnected
class islands, opposite properties without `owl:inverseOf`, and use of
deprecated resources. Off by default, and on in the profiles they suit:
unexplained acronyms, vague or circular definitions, missing language tags,
unused properties, and broader links without the narrower link back.
Each finding explains itself, suggests a fix and opens the affected entity.
Rules can be switched on or off per ontology, and only the ontology's own
resources are checked unless you include imported vocabularies.

A finding that is deliberate can be **suppressed**, with the reason why. It is
then hidden and counted, can be shown again, and is still listed in exports
with its reason. Suppressions are kept with the quality settings, not in the
ontology file.

### SHACL

Closed-world checks of the data against SHACL shapes, run with
[pySHACL](https://github.com/RDFLib/pySHACL):

- Shapes already in the ontology are found and checked automatically; the
  shapes themselves are never validated as data.
- Add shapes by pasting or uploading them. They are checked against the SHACL
  meta-shapes first, then stored in the ontology file (one undo step), or used
  for a single check without saving.
- Built-in shapes to check against, or copy into the ontology: the
  **OrionBelt quality policy** (the missing-label, missing-definition and
  one-prefLabel-per-language rules as SHACL, kept in agreement with them by
  tests) and **SKOS integrity** and **SKOS best practice** from
  [skohub-shapes](https://github.com/skohub-io/skohub-shapes).
- **Check individuals against the model** with shapes generated from the
  ontology's own axioms: cardinality restrictions become minimum and maximum
  counts, `someValuesFrom` a required value of that class, `allValuesFrom` the
  class every value must have, `hasValue` a required value, functional
  properties at most one value, and ranges the class or datatype of values.
  Generated afresh on every check, never stored, and each finding names the
  axiom it comes from.
- **OWL RL inference first** for the generated check (on by default): it sees
  what the ontology implies, not only what it states, so a value a `hasValue`
  restriction entails no longer reads as missing. Reasoning runs on a copy for
  the check only. Switch it off to check what is written down; range checks
  only say something then. Shapes you write, upload or pick from the built-in
  sets are always checked against the data as stated.
- Findings name the focus node, path and source shape, open the affected
  entity, and the full validation report downloads as Turtle.
- Export the ontology with its shapes, without them, or the shapes alone.
- Runs are bounded: a time limit, no `owl:imports` resolution, and no SPARQL
  constraint that reaches another server through `SERVICE`.

### SPARQL queries

A read-only query console over the loaded ontology: SELECT, ASK, CONSTRUCT and
DESCRIBE, with the ontology's own prefixes already declared so `owl:Class` and
`:Person` work without a PREFIX line. The editor highlights SPARQL syntax and
follows the app's light/dark theme. Results download as CSV (SELECT) or
Turtle (CONSTRUCT/DESCRIBE), and eight worked examples are one click away.

Updates (INSERT, DELETE, LOAD, CLEAR, DROP) are refused: edits go through the
editor pages, where they are checkpointed and can be undone. Every query runs
under a row limit and a wall-clock time limit, so a runaway query is stopped
rather than taking the app with it.

On an ontology of 20,000 triples or more, queries run on Oxigraph, in a
separate process that is stopped at the time limit, and the result says which
engine answered. Oxigraph can answer differently from rdflib: numbers come
back in canonical form (`1.50` as `1.5`), `"a"` and `"a"^^xsd:string` count as
one value, decimal division keeps 18 places, and ORDER BY may put labels in
different languages in another order. A query where a difference would be
hard to spot (a REGEX with a backreference, `lang()` on mixed-case language
tags) runs on rdflib anyway. The Engine setting can send every query to
Oxigraph whatever the size, or every query to rdflib.

### Visualization

Interactive vis-network graph with class filtering, configurable node limits, click-to-navigate into the editor, Ctrl/Cmd-click a node to add it to the "Focus on one node" selection (narrowing the graph to its neighbourhood) or Alt-click to focus on it alone, shortest-path search between any two entities (written out hop by hop and highlighted on the canvas), hierarchy tree view, and statistics charts.

### Safety

- Full undo/redo with labeled checkpoints
- Delete impact analysis before confirmation
- Bulk operations create a single undo point
- Namespace prefix management on the Dashboard's Settings tab

---

## Quick Start

```bash
# Clone and install
git clone https://github.com/ralforion/orionbelt-ontology-builder.git
cd orionbelt-ontology-builder
uv sync                                  # or: pip install .

# Or install from PyPI
pip install orionbelt-ontology-builder

# Run
streamlit run app.py
```

Open http://localhost:8501

### Run as a command

Installing the package also provides an `orionbelt-ontology-builder` command that
launches the app for you, so there is no need to call `streamlit run` yourself:

```bash
# Install as an isolated tool and run it (uv or pipx)
uv tool install orionbelt-ontology-builder
orionbelt-ontology-builder            # boots the app, opens the browser

# Or run it one-off without installing
uvx orionbelt-ontology-builder
pipx run orionbelt-ontology-builder
```

Any extra arguments are forwarded to Streamlit, e.g.
`orionbelt-ontology-builder --server.port 8502`.

### Use as a Python library

The app is a thin wrapper over `OntologyManager`, the rdflib-backed engine. It
needs no Streamlit runtime, so you can build ontologies from a script, a
notebook, or a CI job:

```python
from orionbelt_ontology_builder.ontology_manager import OntologyManager

ont = OntologyManager()
ont.add_class("Question")

# The same text format the Bulk Operations page accepts: name,label,parent
entries = ont.parse_bulk_text(
    "1,,Question\n1a,,1",
    default_columns=["name", "label", "parent"],
)
result = ont.bulk_add_classes(entries)
print(result["errors"])  # bulk methods report per entry, they do not raise

ont.save_to_file("out.ttl")  # format inferred from the extension, written atomically
```

Three things that are easy to trip over:

- Bulk methods return `{"created": [...], "errors": [...], "skipped": [...]}`
  rather than raising, so a script that ignores `errors` will look like it
  succeeded on input it silently rejected.
- A parent referenced by a row but never given a row of its own is declared as a
  bare `owl:Class`, so the `rdfs:subClassOf` target is a real node. Twenty rows
  can legitimately produce twenty-one classes.
- `parse_bulk_text` is a `@staticmethod`, so `OntologyManager.parse_bulk_text(...)`
  works without an instance.

The same applies to the rest of the app: classes, properties, individuals, class
expressions, SKOS, reasoning and export are all `OntologyManager` methods. See
[`orionbelt_ontology_builder/ontology_manager.py`](orionbelt_ontology_builder/ontology_manager.py)
for the full surface.

There is no REST/HTTP API, and the `orionbelt-ontology-builder` command only
launches the app. In-process Python is the way to automate it.

### Run as a native desktop app

Prefer a native window over a browser tab? Install the optional `desktop` extra
and use the `orionbelt-ontology-builder-desktop` command. It runs the app in a
native window (via [`streamlit-desktop-app`](https://pypi.org/project/streamlit-desktop-app/),
pywebview + a real Streamlit server), so there is no browser tab to manage and no
manual start/stop of the server:

```bash
pip install "orionbelt-ontology-builder[desktop]"
orionbelt-ontology-builder-desktop    # opens a native window
```

On Linux and Windows the extra also installs PySide6 and qtpy to give pywebview a
native Qt rendering backend (macOS uses the system WebKit backend, so they are
not needed there).

The desktop window follows your OS light/dark appearance by default. Once you
pick a specific theme in the toolbar's Settings menu, that choice is remembered
across launches. To go back to following the system, clear the stored setting
(delete `theme_base` from `~/.orionbelt_ontology_builder/config.json`).

#### Choosing a rendering backend

The `desktop` extra uses the Qt backend, which works out of the box. On Linux you
can use GTK instead with the `gtk` extra (`qt` is an explicit alias for the Qt
default):

```bash
pip install "orionbelt-ontology-builder[gtk]"
```

GTK needs system packages that pip cannot install. On Debian/Ubuntu:

```bash
sudo apt install python3-gi gir1.2-gtk-3.0 gir1.2-webkit2-4.1 \
    libgirepository1.0-dev
```

The launcher auto-selects whichever backend is installed; set `PYWEBVIEW_GUI=qt`
or `PYWEBVIEW_GUI=gtk` to override.

This is fully opt-in: the plain install and the `orionbelt-ontology-builder`
command above are unchanged.

#### Upgrading

`uv tool upgrade` can occasionally leave the tool's environment inconsistent
(for example the app's Streamlit server quitting when you switch to a tab). If
the app misbehaves after an upgrade, do a clean reinstall, keeping your backend
extra (issue #95):

```bash
uv tool uninstall orionbelt-ontology-builder
uv tool install "orionbelt-ontology-builder[qt]"   # or [gtk]; omit the extra for the browser-only command
orionbelt-ontology-builder-desktop                 # start it once
```

### Local file storage

When you launch the app locally (the `orionbelt-ontology-builder` command or the
native desktop window), it persists to disk instead of browser storage:

- **Crash recovery.** With no linked file set, your working ontology is saved to
  a recovery file under `~/.orionbelt_ontology_builder/` on every change, so an
  unexpected close (crash, freeze) is recovered automatically on the next launch.
  It is N-Triples (`recovery.nt`, with your prefixes in a comment at the top),
  which writes about six times faster than Turtle on a large ontology; a
  `recovery.ttl` left by an earlier release is read once and then replaced.
  When a linked file is set it becomes the store (below), and the recovery file
  is only written as a fallback if a linked-file write fails — so each change is
  one write, not two.
- **Linked working file.** Use the sidebar's "Linked working file" control to
  point the app at any file path. If the file already exists, you choose whether
  to **load it** into the workspace (the default, so pointing at an existing
  ontology opens it) or **overwrite** it with the current ontology; a new path is
  created from your current work. Once linked, the file tracks your working
  ontology and is loaded again on startup. Point it at a synced folder
  (Nextcloud, Dropbox, ...) for fully automatic off-machine backups. The format
  follows the file extension (`.ttl`, `.owl`/`.rdf`, `.nt`, `.n3`, `.jsonld`;
  Turtle if unknown).

Autosave is gated on actual edits and debounced, so normal clicking around does
no work even for large ontologies — the graph is serialized straight to a temp
file and atomically swapped in only after edits settle (and immediately after an
import or a new-ontology action). The sidebar shows "Saved to disk" only once
that write completes, so a crash can lose at most the last second or two of
edits. If a linked or recovery file can't be read or parsed on startup, disk
autosave is paused (with a sidebar notice) so the unreadable file is never
overwritten. The hosted demo on Streamlit Cloud has no local filesystem, so it
keeps using per-browser autosave instead — which shares the same dirty/debounced
scheduling and disables itself (until the graph shrinks) when an ontology exceeds
the browser storage quota.

### API and MCP server

The app can serve a local HTTP API onto the ontology that is open in it, and
an MCP server beside it lets an AI agent (Claude Desktop, Claude Code, any MCP
client) ask the ontology questions and develop it further. Install the `api`
extra and start the app with `--api`:

```bash
pip install "orionbelt-ontology-builder[api]"
orionbelt-ontology-builder --api            # API on http://127.0.0.1:8765
```

The API works on the live session: what an agent changes appears in the open
app within a couple of seconds with a toast naming the change (for example
"add_class Employee (+3 / −0 triples)"). The sidebar's "Agent changes" list
keeps the last ten, and every change is one step in the app's Undo history,
so you can take it back from the sidebar. API calls and the UI
take turns on one lock, so they never edit the graph at the same time. The
API serves the ontology of the browser session that ran last, and answers
"busy" until the app has been opened once. Each start writes the URL and a
fresh bearer token to `~/.orionbelt_ontology_builder/api.json` (owner-only).

Register the MCP server with your client, for example in Claude Desktop's
`claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "orionbelt-ontology-builder": {
      "command": "orionbelt-ontology-builder-mcp"
    }
  }
}
```

or with Claude Code: `claude mcp add orionbelt-ontology -- orionbelt-ontology-builder-mcp`.
It reads the discovery file on each call, so it survives app restarts. Use
`--http --port 8766` for streamable HTTP instead of stdio, and `--api-url` /
`--api-token` (or `ORIONBELT_API_URL` / `ORIONBELT_API_TOKEN`) when it cannot
read the app's discovery file, e.g. when the two run on different machines.
The API is not in the published Docker image, which runs `streamlit run app.py`
without the `api` extra.

The MCP server has twelve tools:

| Ask | Change |
|---|---|
| `ontology_overview`, `find_entities`, `list_entities`, `describe_entity`, `get_hierarchy`, `find_paths` (how two things are connected), `sparql_query` (read-only), `check_ontology` | `edit_ontology` (an atomic batch of typed operations), `merge_turtle` (a larger piece as Turtle), `infer` (preview or apply reasoning), `undo_redo` |

Changes support `dry_run` (returns the diff, keeps nothing) and
`expected_revision` (refused if the ontology changed since you read it).
The REST API behind it is documented at `http://127.0.0.1:8765/docs`.

#### A session with an agent

Excerpts from a session in Claude with gUFO open in the app. Asked "Explain my
ontology in OrionBelt", the agent reads it through the tools:

<img src="https://raw.githubusercontent.com/ralforion/orionbelt-ontology-builder/main/docs/images/agent-explain.png" alt="Claude describes the open ontology: gUFO 1.0.0, its size and revision, and how it is built" width="700">

Asked to add the classes Customer, Contract and Order "with all usual
properties", it puts them in a namespace of their own, checks the change with
a dry run, and applies it:

<img src="https://raw.githubusercontent.com/ralforion/orionbelt-ontology-builder/main/docs/images/agent-dry-run.png" alt="Claude plans a sales namespace, runs merge_turtle as a dry run (182 triples, no conflicts) and then applies it" width="700">

<img src="https://raw.githubusercontent.com/ralforion/orionbelt-ontology-builder/main/docs/images/agent-applied.png" alt="Claude reports the three classes added as one undo step, with their gUFO types, superclasses and rules" width="700">

In the app, the change is one step in the Undo history and is listed under
"Agent changes" in the sidebar, and the new classes are in the graph:

<p>
  <img src="https://raw.githubusercontent.com/ralforion/orionbelt-ontology-builder/main/docs/images/agent-changes.png" alt="The sidebar's Agent changes list: Add sales domain: Customer, Contract, Order (+182 / -0 triples)" width="260" align="top">
  <img src="https://raw.githubusercontent.com/ralforion/orionbelt-ontology-builder/main/docs/images/agent-graph.png" alt="The graph with Customer, Contract and Order linked to each other and to gUFO's Object, Relator and Event" width="520" align="top">
</p>

API settings: `--api-port`, `--api-host` (default `127.0.0.1`; anything else
exposes the ontology to your network, guarded only by the token), or the
`ORIONBELT_API`, `ORIONBELT_API_PORT`, `ORIONBELT_API_HOST` and
`ORIONBELT_API_TOKEN` environment variables. The MCP server's flags have
variables too: `ORIONBELT_MCP_HTTP`, `ORIONBELT_MCP_HOST`, `ORIONBELT_MCP_PORT`.
The hosted demo never starts the API.

Every one of these settings can also go in a `.env` file, in the directory
you start from or in `~/.orionbelt_ontology_builder/.env` for every start;
[`.env.example`](.env.example) lists them all. A variable set in the
environment wins over the file, and a flag over both. Only `ORIONBELT_*` and
`STREAMLIT_*` names are read, so `STREAMLIT_SERVER_PORT=8502` sets the app's
port the same way.

### Run with Docker

A prebuilt image is published to Docker Hub. No local Python setup required:

```bash
docker run --rm -p 8501:8501 ralforion/orionbelt-ontology-builder
```

Then open http://localhost:8501. Use `:1.34.0` to pin a specific version instead of `latest`.

To build the image yourself from a checkout:

```bash
docker build -t ralforion/orionbelt-ontology-builder .
docker run --rm -p 8501:8501 ralforion/orionbelt-ontology-builder
```

The container runs Streamlit headless on `0.0.0.0:8501` as a non-root user.

### Upload size limit

Imported files are capped at **200 MB** by default (Streamlit's `maxUploadSize`).
To import larger ontologies, raise the limit in `.streamlit/config.toml`:

```toml
[server]
maxUploadSize = 1000   # MB
```

or pass it at launch:

```bash
streamlit run app.py --server.maxUploadSize 1000
```

Parsing happens in memory, so the practical ceiling is the host machine's
available RAM rather than this setting. The hosted demo is RAM-limited and keeps
the 200 MB default; raise the value only when self-hosting with enough memory.

---

## Pages

| Page                | What it does                                                   |
| ------------------- | -------------------------------------------------------------- |
| **Dashboard**       | Overview (counts, documentation coverage, class hierarchy, validation and quality checks, individuals, label languages); Settings (metadata, base URI, imports, prefixes) |
| **Classes**         | Class hierarchy, CRUD, bulk operations                         |
| **Properties**      | Object & data properties, CRUD, bulk operations                |
| **Individuals**     | Instance management, property assertions, bulk operations      |
| **Relations**       | Class, property, and individual relations                      |
| **Restrictions**    | OWL restrictions and cardinality constraints                   |
| **Advanced**        | Advanced OWL features                                          |
| **Annotations**     | RDFS, SKOS, DC and custom annotations, language packs, bulk edit, rename |
| **SKOS Vocabulary** | Concept schemes, concepts, hierarchy, SKOS validation          |
| **Import / Export** | File import with merge review, export, new ontology, templates |
| **Source**          | Turtle source of the ontology, generated when you ask          |
| **SPARQL**          | Read-only SPARQL console with row and time limits              |
| **Validation & Reasoning** | Validation, model quality, SHACL and OWL reasoning      |
| **Visualization**   | Interactive graph (OWL + SKOS), hierarchy tree, statistics     |

## Project structure

```
orionbelt-ontology-builder/
├── app.py                              # Streamlit Cloud entry point (delegates to package)
├── ontology_manager.py                 # Backward-compat shim
├── templates.py                        # Backward-compat shim
├── orionbelt_ontology_builder/         # The actual installable package
│   ├── app.py                          # Streamlit UI
│   ├── ontology_manager.py             # Core OWL/SKOS engine (rdflib)
│   ├── templates.py                    # Built-in templates / upper / reference ontologies
│   ├── sparql.py                       # Read-only SPARQL execution (deadline + row cap)
│   ├── sparql_oxigraph.py              # SPARQL on Oxigraph for large ontologies (worker process)
│   ├── api/                            # Local HTTP API onto the open ontology (`--api`)
│   ├── mcp_server.py                   # MCP server, a separate process and client of the API
│   ├── samples/                        # Bundled gist, gUFO, FOAF, PROV-O, GoodRelations, …
│   ├── lib/                            # The graph component (vendored vis-network)
│   ├── assets/                         # Logos and screenshots
│   └── favicon.png
├── docs/images/                        # README screenshots (not in the package or image)
├── pyproject.toml                      # Project metadata
├── scripts/                            # Repo tooling (check-action-pins.sh)
└── tests/                              # pytest suite
```

Dependencies: streamlit, rdflib, owlrl, pyshacl, pyoxigraph, networkx, streamlit-ace.

---

## Development

### Pinned GitHub Actions

Every `uses:` in `.github/workflows/` names a 40-character commit SHA followed
by a comment giving the exact release it came from:

```yaml
- uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
```

A tag such as `v7` is a movable label, so it runs whichever commit the action's
owner has pointed it at by the time the job starts. A SHA cannot move. The
comment is what makes the line readable again, and `scripts/check-action-pins.sh`
is what keeps it honest: it walks every workflow and requires a SHA, an owner on
its `ALLOWED_OWNERS` list, and a comment naming an exact patch release, then
resolves that tag upstream with `git ls-remote` and fails if the commit it names
is not the one pinned. Without it, a pull request could swap the hash for one
taken from a fork, leave `# v7.0.1` in place, and read as a routine Dependabot
bump.

```bash
./scripts/check-action-pins.sh            # every check, including the upstream lookups
./scripts/check-action-pins.sh --offline  # SHA and comment format only, no network
```

CI runs it as the `pins` job, and both release workflows run it as the first
step after checkout, before any other action gets to touch the workspace.

The comment must be a patch release, never `# v7`: a major tag moves with every
upstream release, so checking against one would fail a pin that is still good.
Dependabot updates the SHA and the comment together, so routine bumps need no
manual work. Adding an owner to `ALLOWED_OWNERS` is a deliberate decision — a
pin verifying against its own tag says nothing about whether that action belongs
in this repo.

What the check does *not* do: it does not judge whether an action is safe, only
that the hash matches its own label, so a pinned SHA of a genuinely malicious
release passes. It does not stop a downgrade to a real but ancient version. And
`actions/checkout` necessarily runs before the check, since nothing can be
verified before the tree it fetches exists.

---

## Companion Project

### [OrionBelt Analytics](https://github.com/ralfbecher/orionbelt-analytics)

An ontology-based MCP server that analyzes relational database schemas (PostgreSQL, Snowflake, Dremio) and generates RDF/OWL ontologies with embedded SQL mappings. Together with the Ontology Builder, they form a toolkit for ontology-driven data modeling.

## Acknowledgements

[@SuperCowProducts](https://github.com/SuperCowProducts) has filed the large
majority of this project's issue reports, and much of the Visualization page as
it stands was shaped by them: the node filter, focus mode, the details panel and
the graph's camera behaviour all came out of their reports. They also wrote the
filter reconcile that the "Auto-show new" setting turns on
([#326](https://github.com/ralforion/orionbelt-ontology-builder/issues/326)).

Thanks also to everyone else who files a bug, sends a patch, or tells us what
does not work.

## License

Copyright 2025-2026 [RALFORION d.o.o.](https://ralforion.com)

Licensed under the [Business Source License 1.1](LICENSE) (SPDX: `BUSL-1.1`). You may use it for free, including in production and inside your company. Using it in production as part of a commercial product or service for others, including running it behind the scenes, requires a commercial license from RALFORION. Deliverables you make with it, such as ontologies, queries or reports, stay free when the Ontology Builder is not part of the delivery, the recipients do not use it themselves, for example by submitting requests or input for it to process, and the delivery is not made as part of an ongoing service, such as a subscription, data feed or API, that runs the Ontology Builder to produce it. Services that help a client run it themselves stay free too. Each version converts to the Apache License 2.0 four years after its first public release; versions up to 1.34.0, released with a fixed Change Date, convert on 2030-03-30 at the latest.

Third-party works redistributed with the Ontology Builder, and their terms, are listed in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

Three files meant to be copied into other work are licensed permissively: the SHACL quality policy [`quality-policy.ttl`](orionbelt_ontology_builder/shapes/quality-policy.ttl) under the [Apache License 2.0](LICENSES/Apache-2.0.txt), and the SKOS samples [`skos-showcase.ttl`](orionbelt_ontology_builder/samples/skos-showcase.ttl) and [`geography-thesaurus.ttl`](orionbelt_ontology_builder/samples/geography-thesaurus.ttl) under [CC BY 4.0](LICENSES/CC-BY-4.0.txt). Each file says so in its header.

By contributing to this project, you agree to the [Contributor License Agreement](CLA.md). See [CONTRIBUTING.md](CONTRIBUTING.md) for how to contribute.

The [licensing FAQ](https://ralforion.com/licensing.html) explains with examples what needs a commercial license, and the [trademark policy](https://ralforion.com/trademarks.html) how the OrionBelt and RALFORION names and logos may be used.

For commercial licensing inquiries, contact: licensing@ralforion.com

---

<p align="center">
  <a href="https://ralforion.com">
    <img src="https://raw.githubusercontent.com/ralforion/orionbelt-ontology-builder/main/orionbelt_ontology_builder/assets/RALFORION_doo_Logo.png" alt="RALFORION d.o.o." width="200">
  </a>
</p>

<p align="center">
  <sub>Copyright © 2025-2026 RALFORION d.o.o.</sub><br>
  <sub>OrionBelt® is a trademark registered in the European Union (EUTM 019338987), owned by Ralf Becher and RALFORION d.o.o.</sub>
</p>
