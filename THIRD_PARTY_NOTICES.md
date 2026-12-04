# Third-party notices

OrionBelt Ontology Builder is distributed under the [Business Source License 1.1](LICENSE).
It redistributes the third-party works below. Each is listed with its upstream source, the
licence it is offered under, and where the licence text lives in this repository.

Licence texts are in `orionbelt_ontology_builder/licenses/`, except where a work already
carries its own file next to the data (gist and gUFO do). Everything listed here ships in the
wheel; nothing here is a build-time or development-only dependency.

## Bundled software

| Shipped as | Upstream | Version | Licence | Text |
|---|---|---|---|---|
| `orionbelt_ontology_builder/lib/graph_viewer/vis-network.min.js` | [vis-network](https://visjs.github.io/vis-network/) | 9.1.2 | MIT | [`licenses/MIT-vis-network.txt`](orionbelt_ontology_builder/licenses/MIT-vis-network.txt) |

vis-network is offered under Apache-2.0 **or** MIT, at the recipient's choice. We take MIT.
Copyright (c) 2011-2017 Almende B.V.; (c) 2017-2019 visjs contributors.

## Bundled SHACL shapes

Offered as built-in shapes on the Validation & Reasoning page's SHACL section.
`skos.shacl.ttl` is redistributed unmodified. `skos.bestPractice.shacl.ttl` carries one
correction, noted at the top of the file: the predicate `sh:group:` (a typo with a stray colon,
which RDF/XML cannot serialize) is written `sh:group`.

| Shipped as | Upstream | Version | Licence | Text |
|---|---|---|---|---|
| `shapes/skos/*.shacl.ttl` | [skohub-shapes](https://github.com/skohub-io/skohub-shapes) | commit `ce46984` | Apache-2.0 | [`licenses/Apache-2.0-skohub-shapes.txt`](orionbelt_ontology_builder/licenses/Apache-2.0-skohub-shapes.txt) |

skohub-shapes' `skos.shacl.ttl` states that it borrows from the SKOS-XL shapes of the EU
Vocabularies application profiles.

## Bundled ontologies and vocabularies

These are sample and reference vocabularies loaded from the Import/Export page. They are
third-party works redistributed unmodified.

| Shipped as | Upstream | Licence | Text |
|---|---|---|---|
| `samples/foaf.rdf` | [FOAF](http://xmlns.com/foaf/spec/) | CC BY 1.0 | [`licenses/CC-BY-1.0.txt`](orionbelt_ontology_builder/licenses/CC-BY-1.0.txt) |
| `samples/goodrelations.owl` | [GoodRelations](http://purl.org/goodrelations/v1) | CC BY 3.0 | [`licenses/CC-BY-3.0.txt`](orionbelt_ontology_builder/licenses/CC-BY-3.0.txt) |
| `samples/pizza.owl` | [Stanford/Manchester pizza](https://protege.stanford.edu/ontologies/pizza/pizza.owl) | CC BY 3.0 | [`licenses/CC-BY-3.0.txt`](orionbelt_ontology_builder/licenses/CC-BY-3.0.txt) |
| `samples/prov-o.ttl` | [W3C PROV-O](https://www.w3.org/TR/prov-o/) | W3C Document License | [`licenses/W3C-Document-License.txt`](orionbelt_ontology_builder/licenses/W3C-Document-License.txt) |
| `samples/wine.owl` | [W3C OWL Guide](https://www.w3.org/TR/owl-guide/) | W3C Document License | [`licenses/W3C-Document-License.txt`](orionbelt_ontology_builder/licenses/W3C-Document-License.txt) |
| `samples/gist/*.ttl` | [Semantic Arts gist](https://github.com/semanticarts/gist) | CC BY 4.0 | `samples/gist/LICENSE-CC-BY-4.0.txt` |
| `samples/gufo/gufo.ttl` | [gUFO](https://nemo-ufes.github.io/gufo/) | CC BY 4.0 | `samples/gufo/LICENSE-CC-BY-4.0.txt` |

Copyright notices, as stated by the works themselves:

- **FOAF**: Copyright © 2000-2014 Dan Brickley and Libby Miller.
- **GoodRelations**: `dcterms:license` in the file names CC BY 3.0.
- **pizza.owl**: `dcterms:license` in the file reads "Creative Commons Attribution 3.0 (CC BY 3.0)".
- **PROV-O**: Copyright © 2011-2013 W3C® (MIT, ERCIM, Keio, Beihang).
- **wine.owl**: published with the OWL Guide, Copyright © 2004 W3C® (MIT, ERCIM, Keio).

`samples/geography-thesaurus.ttl` and `samples/skos-showcase.ttl` are our own work and are
covered by this project's licence.

## Where these terms came from

`foaf.rdf`, `prov-o.ttl` and `wine.owl` state no licence inside the file, so their terms are
taken from the publisher's specification page rather than from the artifact. The FOAF
specification states CC BY 1.0 directly. PROV-O and the OWL Guide carry the standard W3C
document-use rules, which is the W3C Document License. The other files state their licence in
their own metadata, and gist and gUFO ship their licence text alongside the data.

Verified 2026-08-29.

## Our own files under other licences

Three files of our own are meant to be copied into other people's work, so they are not under
the Business Source License. Each says so in its SPDX header, and the wheel carries both texts
next to LICENSE.

| File | Licence | Text |
|---|---|---|
| `orionbelt_ontology_builder/shapes/quality-policy.ttl` | Apache-2.0 | [`LICENSES/Apache-2.0.txt`](LICENSES/Apache-2.0.txt) |
| `orionbelt_ontology_builder/samples/skos-showcase.ttl` | CC BY 4.0 | [`LICENSES/CC-BY-4.0.txt`](LICENSES/CC-BY-4.0.txt) |
| `orionbelt_ontology_builder/samples/geography-thesaurus.ttl` | CC BY 4.0 | [`LICENSES/CC-BY-4.0.txt`](LICENSES/CC-BY-4.0.txt) |

## Logos

The wheel and the container image also ship our own logos. They are not third-party works, but
they are not under the Business Source License either: they are all rights reserved, on the terms
in [`LICENSES/LicenseRef-RALFORION-Logo.txt`](LICENSES/LicenseRef-RALFORION-Logo.txt), which the
wheel carries next to LICENSE. Those terms let you keep the files, unmodified, in copies of this
repository, the package and the image.

| Shipped as | Logo |
|---|---|
| `orionbelt_ontology_builder/assets/ORIONBELT_Logo.png` | OrionBelt, for a light theme |
| `orionbelt_ontology_builder/assets/ORIONBELT Logo w.png` | OrionBelt, for a dark theme |
| `orionbelt_ontology_builder/assets/RALFORION_doo_Logo.png` | RALFORION d.o.o. |
| `orionbelt_ontology_builder/favicon.png` | The OrionBelt mark, as the browser tab icon |

## Python dependencies

The wheel and sdist declare their dependencies rather than containing them, so those licences
are not reproduced here.

**The container image is a different distribution.** It is built on `python:3.14-slim` and
pushed to Docker Hub on every version tag, so it redistributes CPython, the Debian base and
the whole runtime dependency tree. Most of that carries its own terms:

- Debian ships `/usr/share/doc/*/copyright` for the OS packages and for CPython, which is
  under the Python Software Foundation License.
- Installed Python distributions carry their licence files into `site-packages`. That covers
  all but two in the current lock.
- `streamlit` and `pyoxigraph` are the exceptions: their wheels ship no licence file at all.
  Their texts are copied into the image at `/app/licenses/`, from `docker/licenses/` in this
  repository. Streamlit's is Apache-2.0, and Streamlit publishes no NOTICE file, so there is
  none to carry with it. pyoxigraph is offered under MIT or Apache-2.0; both texts are carried,
  taken from the [Oxigraph repository](https://github.com/oxigraph/oxigraph) at the tag of the
  locked version.
- pyoxigraph's extension module is compiled from about 200 Rust crates and from RocksDB and
  LZ4, which are C++ and C, and the wheel carries none of their terms either. They are in
  `docker/licenses/pyoxigraph-THIRD-PARTY.txt`, generated by
  `scripts/generate_pyoxigraph_licenses.py` from Oxigraph's lockfile and submodules at the tag
  of the locked version: each crate's own licence text, LevelDB's licence (RocksDB contains
  LevelDB code), LZ4's, and the notices of the RocksDB files that carry their own (xxHash,
  CRC32C and others). A test ties the file to the installed pyoxigraph, so an upgrade fails
  until the script has been run again.

Where a pyoxigraph crate offers a choice of licence, the generated file lists it under one,
Apache-2.0 wherever that is offered; RocksDB, offered under GPL-2.0-only or Apache-2.0, is
redistributed under Apache-2.0. `python-dateutil` and pyoxigraph itself offer a choice and both
texts are carried, which satisfies it without electing either; numpy's
`BSD-3-Clause AND 0BSD AND MIT AND Zlib` is a conjunction rather than a choice, and it ships all
four.

If the PyInstaller build in issue #54 ever bundles the interpreter and dependencies into a
downloadable artifact, that is a third distribution channel and this section wants revisiting
again.
