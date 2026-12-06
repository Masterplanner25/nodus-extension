# Contributing to nodus-extension

## Setup

```bash
git clone https://github.com/Masterplanner25/nodus-extension.git
cd nodus-extension
pip install -e ".[dev]" ruff==0.17.6 mypy==2.1.0
```

`[dev]` installs `nodus-lang` from PyPI. To test against an unreleased nodus-lang, put
its `src/` first on `PYTHONPATH`.

## Running tests and checks

```bash
pytest tests/ -q                                  # spawns real extension subprocesses
pytest tests/ -q --cov=nodus_extension            # coverage, fail_under = 75
ruff check .
mypy src/nodus_extension --ignore-missing-imports
python -m nodus fmt --check src/nodus_extension/nd/index.nd
```

Format the `.nd` module with `nodus fmt` from nodus-lang, never by hand.

## Code style

- Python 3.11+
- Pydantic v2 for manifest models
- In Python, tool args are dicts (`ExtensionHost.invoke`, `ExtensionRegistry.invoke`);
  only the `.nd` `ext_invoke` takes them as a JSON string. Keep this invariant.
- Host functions use an `_ext_` prefix and return strings; the `.nd` wrappers in
  `nd/index.nd` (`ext_load`, `ext_list`, `ext_invoke`, `ext_describe`) are what
  guests call.
- An extension must declare `tool.invoke` for its tools to be called.
- The subprocess sandbox is tier 1 (insecure-dev); OCI/VM tiers are deferred.

## Names other packages import

nodus-sdk imports `nodus_extension.nodus_bindings.attach_to_runtime` and
`nodus_extension.registry.ExtensionRegistry` by those paths. Renaming or moving
either breaks it. CI imports both from the installed wheel.

## Test fixtures

Extension fixtures live in `tests/fixtures/`. Each fixture is a minimal
extension directory with `nodus-extension.json` and `extension.py`.

## Submitting changes

`main` is protected. Every change goes through a pull request, including the
maintainer's.

1. Fork the repo, or create a branch from `main`.
2. Add tests for any new behaviour, and run a new negative test against the unfixed
   code to see it fail.
3. Add an entry under `## [Unreleased]` in `CHANGELOG.md`, in the same PR.
4. Open a pull request saying what changes and why.
5. CI (`.github/workflows/ci.yml`) runs the `test` job. On Python 3.11 it runs ruff,
   mypy, the `.nd` format check and pytest with coverage, then pytest on 3.12 and
   3.13. It builds the wheel and sdist, checks them with `twine check`, and imports
   the installed wheel. The PR can merge only when `test` passes and the branch is up
   to date with `main`. Use "Update branch" on the PR if it falls behind.
