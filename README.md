# nodus-extension

> **Status:** v0.2.0 — published on [PyPI](https://pypi.org/project/nodus-extension/).

Typed, versioned, sandboxed extension framework for Nodus agents.

Allows platform operators to let third-party developers extend a Nodus application
with typed, versioned plugins that register agent tools and run in a separate
process. That process is the "insecure-dev" sandbox tier: an ordinary
subprocess with the host user's rights (see [Capabilities](#capabilities)).

## Quick start — extension developer

Create a directory `my-extension/` with `nodus-extension.json` and `extension.py`:

```json
{
  "name": "myapp.greet-extension",
  "version": "1.0.0",
  "description": "Greets people",
  "abi_version": "1",
  "capabilities": ["tool.invoke"],
  "surfaces": {
    "tools": [{"name": "myapp.greet", "description": "Greet by name"}]
  }
}
```

```python
# extension.py
from nodus_extension.worker import register_tool, run_loop

register_tool("myapp.greet", lambda args: f"Hello, {args['name']}!")
run_loop()
```

`extension.py` is run with the host's Python interpreter, so `nodus-extension`
must be importable there.

## Quick start — host operator

```python
import os
from nodus import NodusRuntime
from nodus_extension import ExtensionRegistry, attach_to_runtime

registry = ExtensionRegistry()
registry.load(os.path.abspath("my-extension"))

runtime = NodusRuntime(timeout_ms=None)
attach_to_runtime(runtime, registry)

# Scripts can now load and invoke extensions
result = runtime.run_source(r'''
import "nodus-extension"
let result = ext_invoke("myapp.greet-extension", "myapp.greet", "{\"name\": \"Alice\"}")
print(result)
''')
print(result["stdout"])
```

Output:

```
"Hello, Alice!"

```

`ext_invoke` returns the tool's result as JSON text, hence the quotes. The `.nd`
source is a raw string (`r'''...'''`) so that the `\"` escapes reach Nodus intact.

**Pass an absolute directory to `load()`.** The worker is started with the
extension directory as its working directory and the entry point as
`<dir>/extension.py`, so a relative directory points at a path that does not
exist: `load()` still succeeds, and the first invoke fails with
`SandboxError: extension subprocess closed stdout unexpectedly`.

## Capabilities

| Capability | Effect |
|-----------|--------|
| `tool.invoke` | **Checked.** Required for the host to invoke any of the extension's tools; without it every invoke raises `CapabilityError` |
| `filesystem.read` | Declared only |
| `filesystem.write` | Declared only |
| `network.outbound` | Declared only |
| `subprocess.run` | Declared only |
| `memory.read` | Declared only |
| `memory.write` | Declared only |

Every capability string is validated when the manifest is parsed, and an unknown
one is rejected. Only `tool.invoke` is checked at run time. The others are
recorded in the manifest and in `describe()`, but nothing grants or withholds
anything based on them: the worker subprocess can read and write files, open
sockets and start processes whatever it declares.

## Status

v0.2.0 — published on [PyPI](https://pypi.org/project/nodus-extension/). It ships the subprocess sandbox (insecure-dev tier).
OCI container and VM tiers are deferred to a later release (`docs/design/06-deferred.md`).

---

## Install

```bash
pip install nodus-extension
```

Requires `nodus-lang>=4.0.0` and `pydantic>=2.0`.

---

## ExtensionRegistry

```python
import os
from nodus_extension import ExtensionRegistry

registry = ExtensionRegistry()
manifest = registry.load(os.path.abspath("my-extension"))   # reads nodus-extension.json, starts the worker

host = registry.lookup("myapp.greet-extension")    # ExtensionHost | None
print(registry.list())                             # list of describe() dicts
print(registry.invoke("myapp.greet-extension", "myapp.greet", {"name": "Bob"}))
registry.unload("myapp.greet-extension")
```

Output:

```
[{'name': 'myapp.greet-extension', 'version': '1.0.0', 'description': 'Greets people', 'abi_version': '1', 'capabilities': ['tool.invoke'], 'provenance': {'origin': 'local', 'trust_class': 'dev', 'owner_class': 'personal'}, 'tools': [{'name': 'myapp.greet', 'description': 'Greet by name', 'schema': {}, 'version': 'v1alpha1', 'returns_schema': {}, 'effects': ['pure']}], 'loaded': True}]
Hello, Bob!
```

`load(extension_dir, timeout_s=30.0)` returns the `ExtensionManifest`;
`timeout_s` is the per-invoke timeout. Loading a name that is already loaded, or
unloading or invoking one that is not, raises `RegistryError`.

---

## ExtensionHost

```python
import os
from nodus_extension import ExtensionHost

host = ExtensionHost(os.path.abspath("my-extension"))
host.load()

print(host.name)          # "myapp.greet-extension"
print(host.is_loaded)     # True
host.manifest             # ExtensionManifest

print(host.invoke("myapp.greet", {"name": "Alice"}))
host.unload()
```

Output:

```
myapp.greet-extension
True
Hello, Alice!
```

In Python, `invoke` takes a dict and returns the tool's return value; the args
are serialized over NDJSON to the extension's subprocess. Only the `.nd`
`ext_invoke` takes a JSON string.

Only tools declared in the manifest's `surfaces.tools` can be invoked. A tool the
worker registers with `register_tool()` but the manifest does not declare is
refused with `InvokeError` before the worker is asked (since #8), so the manifest
is the complete list of what can run.

Each call's `args` are checked against the tool's declared `schema` before the worker
is asked (since #16); a violation raises `InvokeError` saying what is wrong, such as
`args.name: expected string, got integer`. The subset enforced: `type` (one name or a
list), `required`, `properties` and `items` (recursively), and `enum`. A whole-number
float counts as an `integer` and a boolean is never a number, as in JSON Schema.
Other keywords (`additionalProperties`, `minimum`, `pattern`, `$ref`, ...) are
ignored, not refused, and an empty schema accepts any object.

---

## Capability gates

```python
from nodus_extension import Capability, CapabilityGate, CapabilityError

gate = CapabilityGate(frozenset({Capability.tool_invoke, Capability.memory_read}))
print(gate.has(Capability.tool_invoke))    # True
try:
    gate.require(Capability.network_outbound)
except CapabilityError as exc:
    print(exc)
```

Output:

```
True
extension lacks capability: 'network.outbound'
```

---

## Provenance

```python
from nodus_extension import Provenance, Origin, TrustClass, OwnerClass

prov = Provenance(
    origin=Origin.local,
    trust_class=TrustClass.dev,
    owner_class=OwnerClass.personal,
)
print(prov.as_dict())
```

Output:

```
{'origin': 'local', 'trust_class': 'dev', 'owner_class': 'personal'}
```

In a manifest, provenance is the optional `"provenance"` object with the same
three string fields. It is informational: nothing in the package acts on it.

---

## Error types

| Error | When raised |
|---|---|
| `ManifestError` | Missing, invalid or non-validating `nodus-extension.json` |
| `AbiError` | `abi_version` other than `"1"` |
| `CapabilityError` | Invoking a tool of an extension that did not declare `tool.invoke` |
| `SandboxError` | No `extension.py`, the subprocess could not be started, the extension is not loaded, or the worker exited (seen at the next invoke) |
| `RegistryError` | Duplicate or unknown extension name |
| `InvokeError` | The extension returned an error response (including an unregistered tool name) |
| `TimeoutError` | Invocation exceeded the per-invoke timeout (`nodus_extension.TimeoutError`, not the builtin) |

All are subclasses of `ExtensionError`.

---

## Development

```bash
pip install -e ".[dev]"
pytest tests/ -q
```

---

## Known limitations (v0.1)

- **Subprocess sandbox only.** OCI container and VM isolation tiers are deferred to a later release (`docs/design/06-deferred.md`).
- **Only `tool.invoke` is enforced**; the other capabilities are declarations.
- `ext_invoke` args are a **JSON string** holding an object, not a Nodus map. An
  empty string means no arguments; malformed JSON, or JSON that is not an object,
  fails the call with an `InvokeError` (since #9; it used to be treated as `{}`).
- Extensions must declare `"tool.invoke"` capability for their tools to be invoked.
