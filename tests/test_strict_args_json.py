"""#9: ext_invoke refuses malformed or non-object args JSON.

`_invoke` turned a `json.JSONDecodeError` into `{}`, so a typo in the JSON string
ran the tool with no arguments and returned a normal-looking result ("Hello,
World!" for `{name: Bob}`), and JSON that was not an object passed through.
Only `None` or `""` mean "no arguments" now; anything else that is not a JSON
object raises `InvokeError` before the registry is asked.
"""
from __future__ import annotations

import pathlib

import pytest

from nodus_extension.errors import InvokeError
from nodus_extension.nodus_bindings import _invoke

FIXTURE_DIR = str(pathlib.Path(__file__).parent / "fixtures" / "hello-ext")


class _RecordingRegistry:
    def __init__(self):
        self.calls = []

    def invoke(self, name, tool, args):
        self.calls.append((name, tool, args))
        return "ran"


@pytest.mark.parametrize("bad", [
    "{name: Bob}",          # the issue's typo
    '{"name": "Bob"',       # truncated
    "[1]",                  # valid JSON, not an object
    '"Bob"',
    "42",
    "null",
])
# closes: #9
def test_bad_args_json_is_refused_before_the_registry(bad):
    reg = _RecordingRegistry()
    with pytest.raises(InvokeError) as refused:
        _invoke(reg, "test.hello", "test.hello.greet", bad)
    assert reg.calls == [], "a refused call reached the registry"
    assert refused.value.tool_name == "test.hello.greet"


# closes: #9
def test_a_non_string_is_refused():
    reg = _RecordingRegistry()
    with pytest.raises(InvokeError, match="JSON object string"):
        _invoke(reg, "test.hello", "test.hello.greet", {"name": "Bob"})
    assert reg.calls == []


@pytest.mark.parametrize("empty", [None, ""])
def test_no_args_still_means_an_empty_object(empty):
    reg = _RecordingRegistry()
    assert _invoke(reg, "test.hello", "test.hello.greet", empty) == '"ran"'
    assert reg.calls == [("test.hello", "test.hello.greet", {})]


def test_a_json_object_passes_through():
    reg = _RecordingRegistry()
    _invoke(reg, "test.hello", "test.hello.greet", '{"name": "Bob"}')
    assert reg.calls == [("test.hello", "test.hello.greet", {"name": "Bob"})]


# closes: #9
def test_the_refusal_reaches_the_nd_caller():
    from nodus import NodusRuntime

    from nodus_extension.nodus_bindings import attach_to_runtime
    from nodus_extension.registry import ExtensionRegistry

    registry = ExtensionRegistry()
    runtime = NodusRuntime(timeout_ms=None)
    attach_to_runtime(runtime, registry)
    path = FIXTURE_DIR.replace("\\", "/")
    try:
        typo = runtime.run_source(
            'import "nodus-extension"\n'
            f'ext_load("{path}")\n'
            "print(ext_invoke(\"test.hello\", \"test.hello.greet\", \"{name: Bob}\"))\n"
        )
        assert not typo["ok"], typo["stdout"]
        assert "not valid JSON" in typo["error"]["message"]
        assert "Hello, World!" not in typo["stdout"]

        valid = runtime.run_source(
            'import "nodus-extension"\n'
            "print(ext_invoke(\"test.hello\", \"test.hello.greet\", \"{\\\"name\\\": \\\"Bob\\\"}\"))\n"
        )
        assert valid["ok"], valid.get("error")
        assert "Hello, Bob!" in valid["stdout"]
    finally:
        if "test.hello" in registry:
            registry.unload("test.hello")
