"""Check a tool's arguments against the schema its manifest declares (#16).

A deliberately small subset of JSON Schema, stated here and in the README so a
manifest author knows what is enforced:

- ``type``: one name or a list of names, from ``object``, ``array``, ``string``,
  ``integer``, ``number``, ``boolean`` and ``null``. As in JSON Schema, a
  whole-number float (``1.0``) is an ``integer``, and ``true``/``false`` are
  booleans, never numbers.
- ``required``: property names that must be present in an object.
- ``properties``: a schema per property, applied to the properties present.
- ``items``: one schema applied to every element of an array.
- ``enum``: the value must equal one of the listed values.

Anything else (``additionalProperties``, ``minimum``, ``pattern``, ``$ref``, ...)
is ignored rather than refused, so a manifest using richer JSON Schema still
loads; only the subset above is enforced. An empty schema accepts anything.

Stdlib only, and independent of nodus-lang's validator on purpose: nodus-extension
accepts any nodus-lang from 4.0.0, and what that validator accepts has changed
between nodus-lang releases.
"""
from __future__ import annotations

from typing import Any

_MAX_REPORTED = 5


def _is_type(value: Any, name: str) -> bool | None:
    """Whether *value* is of JSON Schema type *name*; None for an unknown name."""
    if name == "object":
        return isinstance(value, dict)
    if name == "array":
        return isinstance(value, list)
    if name == "string":
        return isinstance(value, str)
    if name == "boolean":
        return isinstance(value, bool)
    if name == "null":
        return value is None
    if name == "integer":
        if isinstance(value, bool):
            return False
        return isinstance(value, int) or (isinstance(value, float) and value.is_integer())
    if name == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    return None


def _type_name(value: Any) -> str:
    for name in ("null", "boolean", "integer", "number", "string", "array", "object"):
        if _is_type(value, name):
            return name
    return type(value).__name__


def _check(value: Any, schema: dict[str, Any], path: str, out: list[str]) -> None:
    if not isinstance(schema, dict):
        return
    declared = schema.get("type")
    if declared is not None:
        names = declared if isinstance(declared, list) else [declared]
        verdicts = [_is_type(value, n) for n in names if isinstance(n, str)]
        known = [v for v in verdicts if v is not None]
        if known and not any(known):
            out.append(f"{path}: expected {' or '.join(map(str, names))}, got {_type_name(value)}")
            return
    if "enum" in schema and isinstance(schema["enum"], list) and value not in schema["enum"]:
        out.append(f"{path}: {value!r} is not one of {schema['enum']!r}")
    if isinstance(value, dict):
        required = schema.get("required")
        if isinstance(required, list):
            for key in required:
                if key not in value:
                    out.append(f"{path}: {key!r} is required")
        properties = schema.get("properties")
        if isinstance(properties, dict):
            for key, sub in properties.items():
                if key in value:
                    _check(value[key], sub, f"{path}.{key}", out)
    if isinstance(value, list) and isinstance(schema.get("items"), dict):
        for i, item in enumerate(value):
            _check(item, schema["items"], f"{path}[{i}]", out)


def violations(args: Any, schema: dict[str, Any]) -> list[str]:
    """Every way *args* breaks *schema*, as readable lines; empty when it conforms."""
    out: list[str] = []
    if schema:
        _check(args, schema, "args", out)
    return out


def describe_violations(found: list[str]) -> str:
    shown = "; ".join(found[:_MAX_REPORTED])
    more = len(found) - _MAX_REPORTED
    return shown + (f"; and {more} more" if more > 0 else "")
