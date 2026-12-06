# nodus-extension — Claude instructions

## What this is, and where it sits

A typed, versioned, sandboxed **plugin framework for nodus-lang**. A third party
writes a `nodus-extension.json` manifest plus an `extension.py`; `ExtensionHost`
loads it, gates it on declared capabilities, and runs it in a subprocess over NDJSON
stdin/stdout. `ExtensionRegistry` manages several. `attach_to_runtime(runtime,
registry)` registers host functions on a `NodusRuntime`, and `import
"nodus-extension"` in `.nd` gives `ext_load`, `ext_list`, `ext_invoke`,
`ext_describe`. Published to **PyPI** as `nodus-extension`, module
`nodus_extension`, src layout, hatchling.

How it relates to Nodus (the language lives at `C:\dev\Coding Language`, repo
`Masterplanner25/Nodus`; its `CLAUDE.md` is the authority on `NodusRuntime`,
capabilities and `.nd` syntax):

- It **depends on `nodus-lang`** (`>=4.0.0`, uncapped) and on `pydantic>=2.0`.
- It is a **registered dependent** (`tools/nodus_lang_dependents.json` in the
  language repo): nodus-lang's Gate 10a runs this suite before every nodus-lang
  upload.
- **`nodus-sdk` depends on it** (its `extensions` extra) and imports
  `nodus_extension.nodus_bindings.attach_to_runtime` and
  `nodus_extension.registry.ExtensionRegistry` by name. Renaming or moving either
  breaks nodus-sdk; its `test_optional_bridges_attach_something.py` is what notices.
- **Not to be confused with `nodus-extensions` (plural)**, `C:\dev\nodus-extensions`,
  a standalone library with no nodus-lang binding. Both export a class named
  `ExtensionRegistry`; only this package has `attach_to_runtime`. See the language
  repo's `docs/ecosystem/README.md`, "Naming note".
- Notes in the language repo: `docs/ecosystem/COMPANION_REPOS.md` § nodus-extension.

## Running and testing

```powershell
cd C:\dev\nodus-extension
PYTHONPATH="C:/dev/Coding Language/src" "C:/dev/Coding Language/.venv/Scripts/python.exe" -m pytest tests/ -q
& "C:/dev/Coding Language/.venv/Scripts/python.exe" -m ruff check .
```

`pyproject.toml` sets `pythonpath = ["src"]`; the language repo's `.venv` also has
this package installed editable. The `PYTHONPATH` prefix runs the suite against the
nodus-lang working tree, as Gate 10a does. The suite spawns real extension
subprocesses (`tests/fixtures/hello-ext`), so it takes tens of seconds. Run the whole
suite and ruff before pushing.

**CI** (`.github/workflows/ci.yml`, since 2026-12-06) runs one job, `test`, on every push
and PR. It installs `.[dev]` on Python 3.11 (the floor), with nodus-lang from PyPI, so
it tests against the published release; nodus-lang's Gate 10a tests the working tree.
It runs ruff (pinned in CI; its rules are stated in `pyproject.toml`, so a newer ruff
cannot change the verdict), `nodus fmt --check` on `nd/index.nd` with the published
formatter, and pytest with coverage (pyproject's `fail_under`). It runs pytest again on
3.12 and 3.13, builds the wheel and sdist, runs `twine check`, and installs the wheel
outside the checkout: `nd/index.nd` must be in it, `attach_to_runtime` and
`ExtensionRegistry` must import from the paths nodus-sdk uses, and
`import "nodus-extension"` must work from `.nd`. `test` is the required status check
on `main`, and the branch must be up to date with `main`. The protection applies to
admins too. Renaming the job means changing the protection rule in the same change.

`.nd` files here are formatted with the language repo's formatter, never `nodus.exe`:

```powershell
cd "C:\dev\Coding Language"
PYTHONPATH="C:/dev/Coding Language/src" .venv/Scripts/python.exe nodus.py fmt --check "C:/dev/nodus-extension/src/nodus_extension/nd/index.nd"
```

`src/nodus_extension/nd/index.nd` passes it, and CI checks that it still does.

## Rules

- **Host functions use an `_ext_` prefix** (`_ext_load`, …); the `.nd` wrappers in
  `nd/index.nd` are `ext_load` etc. Guests call the wrappers.
- **Host functions return strings, not maps.** `ext_list`, `ext_describe` and
  `ext_invoke` return JSON text; `ext_load` returns the extension's name.
- **`ext_invoke` takes its arguments as a JSON string**, not a Nodus map:
  `ext_invoke("myext", "tool.name", "{\"key\": \"value\"}")`. An empty string
  means `{}`; malformed JSON or a non-object raises `InvokeError` before the worker is
  asked (#9, `nodus_bindings._parse_args_json`).
- **Sandbox tier 1 only** (subprocess, "insecure-dev"). Docker/VM runners are deferred
  (`docs/design/06-deferred.md`).
- **An extension must declare `tool.invoke`** to have its tools called
  (`ExtensionHost`, via `CapabilityGate`).
- **Only tools in the manifest's `surfaces.tools` can be invoked** (#8):
  `ExtensionHost.invoke` refuses any other name with `InvokeError` before the worker
  is asked. It is the one place every entry point goes through.
- **Args are checked against the tool's declared `schema`** (#16), in the same method,
  by `nodus_extension/args_schema.py`: `type`, `required`, `properties`, `items`,
  `enum`. Other keywords are ignored. It is stdlib-only and independent of
  nodus-lang's validator on purpose, since this package accepts any nodus-lang from
  4.0.0. A test calling a tool must pass the arguments its schema requires.
- **The no-new-opcodes test asserts this package leaves nodus-lang's opcode set
  alone**, not nodus-lang's `BYTECODE_VERSION`. It used to pin `== 4` and nodus-lang
  5.17.0 turned it red (PR #4). Do not reintroduce a check on nodus-lang's numbers.
- **Version tests compare `__version__` against the packaging metadata**, never a
  literal. Two hardcoded `"0.1.0"` assertions failed the moment 0.1.1 shipped, and
  the published 0.1.1 sdist carries them; that is why 0.1.2 exists (CHANGELOG).

## Version: places, and the stale ones

- `pyproject.toml` (`version =`) and `src/nodus_extension/__init__.py`
  (`__version__`). Tests check these against each other through the metadata.
- **`src/nodus_extension/nd/index.nd`'s `let _version = "..."` is a third place to
  bump.** The `.nd` module cannot read Python's metadata, so it holds a literal, and
  `tests/test_version_strings.py` fails unless it equals the installed version (#10).
  `--version` reads `__version__` and needs no bump.

## Release

1. `CHANGELOG.md` `[Unreleased]` → `[X.Y.Z] — date`; bump the version places.
2. Run the suite against the nodus-lang working tree. PR to `main` and merge it.
3. From a clean tree, clear `dist/` (it holds the 0.1.2 build), then
   `python -m build` → `python -m twine check dist/*`. Confirm the wheel contains
   `nodus_extension/nd/index.nd` (`artifacts` in `pyproject.toml`); without it
   `import "nodus-extension"` fails.
4. `python -m twine upload dist/nodus_extension-X.Y.Z*` (account-scoped token in
   `~/.pypirc`). **Never write a token into any file in any repo.**
5. Tag `vX.Y.Z` and create the GitHub release **only after** the upload succeeds.
6. `pip install nodus-extension==X.Y.Z` in a fresh venv to confirm. PyPI's JSON API
   and simple index lag for minutes after an upload; that is not a failed upload.

## Repo mechanics

- **Default branch is `main`**; it requires a PR. Branch, PR, the user merges.
  `origin/release/0.1.2`, `origin/chore/float-nodus-lang-cap` and the other remote
  branches are leftovers of merged PRs.
- Commit with the `Co-Authored-By: Claude <model you are running> <noreply@anthropic.com>`
  trailer.
- A commit or PR body with `fix`/`close`/`resolve` before `#N` closes issue N on merge,
  even after "not". Only use them for issues the change resolves.
- `CHANGELOG.md` entries go in `[Unreleased]` in the same PR as the change.
- `Session Handoff Summary.md` at the root is gitignored: local notes on where work
  stopped, never committed.
