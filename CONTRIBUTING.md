# Contributing to OrionBelt Ontology Builder

Thank you for your interest in contributing. OrionBelt Ontology Builder is owned and maintained by
RALFORION d.o.o. and licensed under the [Business Source License 1.1](LICENSE).

## Contributor License Agreement

Every contribution is made under the [Contributor License Agreement](CLA.md). Submitting a pull
request, issue, patch or other contribution means you agree to it, so please read it first. In
short: you keep the copyright in your work, and you grant RALFORION d.o.o. the right to use and
relicense it, including under the Business Source License, Apache License 2.0 or a commercial
license. If your employer has rights to what you write, make sure you are allowed to contribute it.

Pull requests are also signed explicitly. The CLA Assistant bot identifies the contributors from a
pull request's commits, not only whoever opened it, and posts one comment listing those who have not
signed yet, with a link to sign. Each signs once with their GitHub account, and that signature
covers their later pull requests to all OrionBelt repositories until the CLA text changes. A pull
request can be merged only when the CLA check passes, that is, when every contributor the bot
identifies has signed. A contribution made outside a pull request, such as a patch in an issue or by
email, is taken only after you have signed through CLA Assistant or confirmed the CLA in writing.

## Before you start

For anything bigger than a small fix, open an issue first and describe what you want to change,
so the approach is agreed before you write the code.

## Development setup

```bash
uv sync --extra dev                # the app, the api extra and the dev tools
uv run streamlit run app.py        # the app on http://localhost:8501
uv run pytest                      # tests
uv run ruff check orionbelt_ontology_builder tests app.py ontology_manager.py templates.py
uv run ruff format orionbelt_ontology_builder tests app.py ontology_manager.py templates.py
uv run mypy orionbelt_ontology_builder tests app.py ontology_manager.py templates.py
```

The code lives in the `orionbelt_ontology_builder` package. The top-level `app.py`,
`ontology_manager.py` and `templates.py` only re-export from it, so edit the package modules.
[AGENTS.md](AGENTS.md) describes the layout.

## Pull requests

- Branch off `main` and keep one topic per pull request.
- `ruff check`, `ruff format`, `mypy` and `pytest` must pass; CI runs them on every pull request.
- Add tests under `tests/` for any change in behavior.
- Describe user-visible changes in [CHANGELOG.md](CHANGELOG.md) under `[Unreleased]`, with the
  pull request number.
- A third-party file added to the package (a library, a vocabulary, a set of shapes) needs its
  licence text and an entry in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## Commercial licensing

For a commercial license, contact licensing@ralforion.com.
