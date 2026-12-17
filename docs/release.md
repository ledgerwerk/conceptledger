# Release guide

This page is for maintainers. Do not tag or publish a release until the applicable gates pass in a clean development environment.

Install the release gates with:

```bash
python -m pip install -e ".[dev,docs,release]"
```

## Tests

Run the test suite and ensure it covers safe selector resolution, path traversal and symlink rejection, unique prefixes, missing and orphaned upstream artifacts, SHA-256 lineage invalidation, source drift, re-approval, missing artifact paths, metadata errors, JSON contracts, and synchronized skill copies.

```bash
pytest
```

## Static checks

```bash
ruff check .
mypy conceptledger
python -m compileall -q conceptledger
```

## Documentation

Warnings fail the documentation build:

```bash
python -m sphinx -W -b html docs docs/_build/html
```

## Build and validate distributions

```bash
python -m build
python -m twine check dist/*
```

Review wheel and source distribution contents, including the Apache-2.0 license and packaged `SKILL.md`. Confirm project URLs and README links, and verify that the PyPI long description renders.

## Clean-wheel smoke test

Install the built wheel in a clean virtual environment outside the checkout. Do not let the source tree satisfy imports:

```bash
python -m venv /tmp/conceptledger-smoke
/tmp/conceptledger-smoke/bin/pip install dist/conceptledger-*.whl
/tmp/conceptledger-smoke/bin/conceptledger --version
/tmp/conceptledger-smoke/bin/conceptledger --help
```

In a temporary source Git project with a temporary external ledger, exercise initialization, concept creation, idea and review writes, draft creation, explicit approval, JSON status, human view, Markdown export, and `skill show` / `skill path`. Verify final `ready_for_planning` is true.

## Compatibility matrix

The package advertises Python 3.10 through 3.13. CI should test all four versions and the lowest supported Ledgercore 0.6.x version plus the newest available 0.6.x version. The declared dependency range is `ledgercore>=0.6.0,<0.7.0`.

Publishing and tagging are separate release actions. Passing these checks does not publish or tag the package.
