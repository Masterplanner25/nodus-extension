# Changelog

Format: [Keep a Changelog](https://keepachangelog.com)
Versioning: [Semantic Versioning](https://semver.org)

## [Unreleased]

## [0.2.0] — 2026-12-06

**A minor, because three calls that used to run now fail** (#8, #9, #16): a tool the
manifest does not declare, malformed `ext_invoke` JSON, and args that break the
tool's declared schema. Each is refused before the worker is asked, so the manifest
is now a complete and enforced description of what an extension can run.

### Added

- **`py.typed`**: the package's annotations are visible to type checkers. mypy is
  clean on the package (five `Optional` uses are now checked explicitly), CI runs
  it, and the wheel ships the marker.

### Changed

- Packaging metadata: an SPDX `license = "MIT"` expression with `license-files`
  (`hatchling>=1.27`), keywords, `Typing :: Typed`, and an Issues link on PyPI.

### Fixed

- **`--version` and the `.nd` module's `_version` said 0.1.0 while the package was
  0.1.2** (#10). `--version` now reads `__version__`. The `.nd` module cannot read
  Python's metadata, so it keeps a literal, and `tests/test_version_strings.py`
  fails unless it equals the installed version; the header comment no longer
  repeats it. Bump `nd/index.nd` with the other version places at release.

- **A relative `extension_dir` loaded, then the first `invoke()` failed** (#7). The
  runner checked `extension.py` existed relative to the parent's cwd, then launched
  the child with `cwd=extension_dir` and the same relative path, so the child looked
  for `dir/dir/extension.py` and died. The directory is now resolved once, in
  `SubprocessRunner`, so `ExtensionHost`, `ExtensionRegistry.load` and `ext_load`
  all work with a relative path. A worker that closes stdout now reports its exit
  code and stderr instead of only "closed stdout unexpectedly".

- **`ext_invoke` refuses malformed args JSON instead of running the tool with `{}`**
  (#9). A typo such as `"{name: Bob}"` ran the tool with no arguments and returned a
  normal-looking result, and JSON that was not an object passed through unchecked.
  Now only an empty string means `{}`; malformed JSON, a non-object, or a non-string
  raises `InvokeError` naming the tool, before the worker is asked, and the `.nd`
  run fails with that message. **Not additive:** a call that used to run now fails,
  so the next release is a minor.

- **A tool the manifest does not declare can no longer be invoked** (#8).
  `ExtensionHost.invoke` checked only the `tool.invoke` capability and forwarded any
  name, so a tool the worker registered without listing it in `surfaces.tools` ran,
  although `describe()` did not show it. It is now refused with `InvokeError` before
  the worker is asked, through every entry point (`ExtensionRegistry.invoke`,
  `ext_invoke`, the CLI). **Not additive:** a call that used to run now fails; declare
  the tool in the manifest.

- **A tool's arguments are checked against its declared `schema`** (#16). `invoke`
  sent any args to the worker, so a missing required field or a wrong type ran the
  tool (`{}` and `{"name": 123}` both greeted). It now raises `InvokeError` naming
  each violation, before the worker is asked. Enforced: `type`, `required`,
  `properties`, `items`, `enum`; other keywords are ignored and an empty schema
  accepts anything (README). **Not additive:** a call whose args break the declared
  schema used to run and now fails; pass what the schema requires or loosen it.

## [0.1.2] — 2026-08-17

### Fixed

- **Two tests asserted a hardcoded `"0.1.0"` version** and failed the moment 0.1.1
  shipped, without anything in the package changing. They now compare
  `__version__` against the packaging metadata, so a bump cannot make them stale.

  The published 0.1.1 sdist carries the failing versions, which is the only reason
  this is a release rather than a commit: anyone running the packaged tests sees
  two failures that say nothing about the package.

  Found by the nodus-lang v5.0.4 Stage 6 sweep, which hashes published artifacts
  against local source and flagged the two files as drift.


## [0.1.1] — 2026-08-17

### Changed

- **Floated the `nodus-lang` dependency to `>=4.0.0`** (was `>=4.0.0,<5.0.0`).
  The upper bound made this package uninstallable alongside nodus-lang 5.0.0
  (`ResolutionImpossible`), while nothing in the code was incompatible — the
  full suite (126 tests) passes against 5.0.0 unchanged.

  The cap was prophylactic rather than earned; no 5.x break was ever recorded
  here. A hard upper bound on a first-party dependency turns every nodus-lang
  major into a two-repo release train with consumers frozen in between. This
  package's own suite is the check that catches a real break; a cap earns its
  place once a break is known.

## [0.1.0] — 2026-06-10


### Added

**Extension manifest (Phases A–B)**

- `ExtensionManifest` Pydantic model — name, version, description, abi_version,
  min_nodus_version, capabilities, provenance, surfaces
- `ToolSurface` Pydantic model — name (must be dotted), description, schema, version (`v1alpha1`)
- `Provenance` — origin (local/registry/git), trust_class (dev/verified/trusted), owner_class (personal/team/org)
- `load_manifest(path)` — reads and validates `nodus-extension.json`
- 8 `ExtensionError` subclasses: `ManifestError`, `CapabilityError`, `SandboxError`, `AbiError`, `RegistryError`, `InvokeError`, `TimeoutError`

**Capability gates (Phase C)**

- `Capability` enum — 7 capabilities: `filesystem.read`, `filesystem.write`, `network.outbound`, `subprocess.run`, `tool.invoke`, `memory.read`, `memory.write`
- `CapabilityGate` — allowlist enforcement with `require(cap)` and `has(cap)`
- `parse_capabilities(raw)` — validates capability strings at manifest parse time

**Subprocess sandbox runner (Phase D)**

- `SandboxRunner` ABC (v0.2+ will add `DockerRunner`, `VmRunner`)
- `SubprocessRunner` — tier 1 insecure-dev sandbox: spawns `extension.py` as subprocess
- NDJSON IPC protocol over stdin/stdout with per-invoke timeout
- `worker.py` — extension developer API: `register_tool()` + `run_loop()`

**Extension host + registry (Phases E–F)**

- `ExtensionHost` — loads manifest, creates gate and runner, routes invocations
- `ExtensionRegistry` — multi-extension manager: load/unload/list/describe/invoke/lookup

**nodus-lang tool_registry bridge (Phase G)**

- `register_extension_tools(runtime, host)` — registers all `tool/v1alpha1` surfaces in `NodusRuntime.tool_registry` with provenance metadata
- `unregister_extension_tools(runtime, host)` — removes surfaces on unload

**Nodus language bindings (Phase H)**

- `attach_to_runtime(runtime, registry)` — registers 4 host functions: `_ext_load`, `_ext_list`, `_ext_invoke`, `_ext_describe`
- `nd/index.nd` — Nodus wrappers: `ext_load`, `ext_list`, `ext_invoke`, `ext_describe`
- `nodus.nd` entry-point: `nodus-extension = nodus_extension.nd.nd:get_nd_root`

**CLI (Phase I)**

- `python -m nodus_extension` — validate, describe, load, invoke subcommands

**Quality (Phase J)**

- 126 tests, 93% coverage (gate: 75%)
- 8 standing invariants
- End-to-end integration: `hello-ext` fixture (subprocess + Nodus script)
- Install roundtrip verified

### Design Decisions

- **D1** — No new opcodes; BYTECODE_VERSION stays 4
- **D2** — nodus-schema inlined as Pydantic models (not a separate dependency)
- **D3** — Python ≥3.11
- **D4** — Single ABI surface: `tool/v1alpha1`; node/webhook/flow/planner_backend deferred
- **D5** — Manifest format: `nodus-extension.json` (JSON, not YAML)
- **D6** — Subprocess sandbox tier only; OCI container and VM deferred
- **D7** — NDJSON IPC over stdin/stdout
- **D8** — Capability allowlist model; unknown capabilities rejected at parse time
- **D9** — Provenance is informational in v0.1; enforcement is host responsibility
- **D10** — Build backend: hatchling

### Deferred to v0.2+

- OCI container sandbox (Docker), VM strong-sandbox (Firecracker/gVisor)
- `node/v1alpha1`, `webhook/v1alpha1`, `flow/v1alpha1`, `planner_backend/v1alpha1` surfaces
- Trust enforcement (verified/trusted classes require signing/attestation)
- Hot-reload of extensions
- nodus-observability integration
- Extension marketplace/registry discovery
- Pure `.nd` extensions (v0.1 requires Python)

[0.2.0]: https://github.com/Masterplanner25/nodus-extension/releases/tag/v0.2.0
[0.1.2]: https://pypi.org/project/nodus-extension/0.1.2/
[0.1.1]: https://github.com/Masterplanner25/nodus-extension/releases/tag/v0.1.1
[0.1.0]: https://pypi.org/project/nodus-extension/0.1.0/
