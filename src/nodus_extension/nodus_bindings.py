from __future__ import annotations

import json
from typing import Any, TYPE_CHECKING

from nodus_extension.errors import InvokeError

if TYPE_CHECKING:
    from nodus_extension.registry import ExtensionRegistry

_PREFIX = "_ext_"


def attach_to_runtime(runtime: Any, registry: "ExtensionRegistry") -> None:
    """Register nodus-extension host functions on *runtime*, bound to *registry*.

    After calling this, Nodus scripts that import "nodus-extension" can call:
      ext_load(path)         → load an extension, returns its name
      ext_list()             → JSON string of loaded extension summaries
      ext_invoke(name, tool, args_json) → result as JSON string
      ext_describe(name)     → JSON string of extension details

    Parameters
    ----------
    runtime:
        A ``NodusRuntime`` instance.
    registry:
        The ``ExtensionRegistry`` that manages loaded extensions.
    """
    runtime.register_function(
        _PREFIX + "load",
        lambda path: _load(registry, path),
        arity=1,
    )
    runtime.register_function(
        _PREFIX + "list",
        lambda: json.dumps(registry.list()),
        arity=0,
    )
    runtime.register_function(
        _PREFIX + "invoke",
        lambda name, tool, args_json: _invoke(registry, name, tool, args_json),
        arity=3,
    )
    runtime.register_function(
        _PREFIX + "describe",
        lambda name: json.dumps(registry.describe(name)),
        arity=1,
    )


def _load(registry: "ExtensionRegistry", path: str) -> str:
    manifest = registry.load(path)
    return manifest.name


def _parse_args_json(args_json: Any, tool: str) -> dict[str, Any]:
    """The tool's arguments from ``ext_invoke``'s JSON string, or a refusal.

    Only ``None`` or the empty string means "no arguments". Malformed JSON used to
    become ``{}``, so a typo ran the tool with no arguments and returned a
    normal-looking result (#9); JSON that is not an object passed through
    unchecked. Both now raise before anything reaches the worker.
    """
    if args_json is None or args_json == "":
        return {}
    if not isinstance(args_json, str):
        raise InvokeError(
            f"ext_invoke args must be a JSON object string such as '{{\"key\": 1}}', "
            f"got {type(args_json).__name__}",
            tool_name=tool,
        )
    try:
        args = json.loads(args_json)
    except json.JSONDecodeError as exc:
        raise InvokeError(f"ext_invoke args are not valid JSON: {exc}", tool_name=tool) from exc
    if not isinstance(args, dict):
        raise InvokeError(
            f"ext_invoke args must be a JSON object, got {type(args).__name__}: {args_json}",
            tool_name=tool,
        )
    return args


def _invoke(registry: "ExtensionRegistry", name: str, tool: str, args_json: str) -> str:
    args = _parse_args_json(args_json, tool)
    result = registry.invoke(name, tool, args)
    return json.dumps(result)
