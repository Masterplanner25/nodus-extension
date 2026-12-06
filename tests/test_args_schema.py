"""#16: invoke applies each tool's declared schema to its args.

The manifest declares a `schema` per tool and `describe()` returns it, but
`ExtensionHost.invoke` sent any args to the worker: a missing required field or a
wrong type ran the tool. The subset enforced is stated in
`nodus_extension.args_schema`; these tests pin it.
"""
from __future__ import annotations

import pathlib
import shutil

import pytest

from nodus_extension.args_schema import violations
from nodus_extension.errors import InvokeError
from nodus_extension.host import ExtensionHost

FIXTURE_DIR = pathlib.Path(__file__).parent / "fixtures" / "hello-ext"

GREET = {
    "type": "object",
    "properties": {"name": {"type": "string"}},
    "required": ["name"],
}


# ── the subset, unit by unit ────────────────────────────────────────────────

# closes: #16
def test_required_and_type():
    assert violations({"name": "Ann"}, GREET) == []
    assert violations({}, GREET) == ["args: 'name' is required"]
    assert violations({"name": 123}, GREET) == ["args.name: expected string, got integer"]


def test_extra_properties_are_allowed_as_in_json_schema():
    assert violations({"name": "Ann", "extra": True}, GREET) == []


def test_integer_number_and_boolean_follow_json_schema():
    integer = {"type": "integer"}
    assert violations(3, integer) == []
    assert violations(3.0, integer) == []          # a whole float is an integer
    assert violations(3.5, integer) != []
    assert violations(True, integer) != []         # a boolean is not a number
    assert violations(True, {"type": "number"}) != []
    assert violations(2.5, {"type": "number"}) == []
    assert violations(False, {"type": "boolean"}) == []


def test_a_list_of_types_accepts_any_of_them():
    assert violations(None, {"type": ["string", "null"]}) == []
    assert violations(1, {"type": ["string", "null"]}) == ["args: expected string or null, got integer"]


def test_nested_properties_items_and_enum():
    schema = {
        "type": "object",
        "properties": {
            "tags": {"type": "array", "items": {"type": "string"}},
            "mode": {"enum": ["fast", "slow"]},
            "opts": {"type": "object", "required": ["depth"]},
        },
    }
    assert violations({"tags": ["a"], "mode": "fast", "opts": {"depth": 1}}, schema) == []
    found = violations({"tags": ["a", 2], "mode": "medium", "opts": {}}, schema)
    assert found == [
        "args.tags[1]: expected string, got integer",
        "args.mode: 'medium' is not one of ['fast', 'slow']",
        "args.opts: 'depth' is required",
    ]


def test_unknown_keywords_and_types_are_ignored_not_refused():
    assert violations({"x": 1}, {"type": "object", "additionalProperties": False}) == []
    assert violations("anything", {"type": "uuid"}) == []
    assert violations({"x": 1}, {}) == []          # an empty schema accepts anything


# ── through ExtensionHost: refused before the worker runs ───────────────────

WORKER = '''\
import pathlib

from nodus_extension.worker import register_tool, run_loop

MARK = pathlib.Path(__file__).parent / "greet-ran"


def greet(args):
    MARK.write_text("ran")
    return "Hello, " + str(args.get("name", "World")) + "!"


register_tool("test.hello.greet", greet)
run_loop()
'''


@pytest.fixture
def ext(tmp_path):
    ext = tmp_path / "myext"
    shutil.copytree(FIXTURE_DIR, ext)
    (ext / "extension.py").write_text(WORKER, encoding="utf-8")
    return ext


# closes: #16
def test_host_refuses_args_that_break_the_schema_before_the_worker(ext):
    host = ExtensionHost(str(ext), timeout_s=10.0)
    host.load()
    try:
        for bad, why in (({}, "'name' is required"), ({"name": 123}, "expected string")):
            with pytest.raises(InvokeError, match="do not match its declared schema") as refused:
                host.invoke("test.hello.greet", bad)
            assert why in str(refused.value)
            assert refused.value.tool_name == "test.hello.greet"
        assert not (ext / "greet-ran").exists(), "a refused call reached the worker"

        assert host.invoke("test.hello.greet", {"name": "Ann", "extra": True}) == "Hello, Ann!"
        assert (ext / "greet-ran").exists()
    finally:
        host.unload()


# closes: #16
def test_nd_ext_invoke_reports_the_violation(ext):
    from nodus import NodusRuntime

    from nodus_extension.nodus_bindings import attach_to_runtime
    from nodus_extension.registry import ExtensionRegistry

    registry = ExtensionRegistry()
    runtime = NodusRuntime(timeout_ms=None)
    attach_to_runtime(runtime, registry)
    path = str(ext).replace("\\", "/")
    try:
        result = runtime.run_source(
            'import "nodus-extension"\n'
            f'ext_load("{path}")\n'
            'print(ext_invoke("test.hello", "test.hello.greet", "{}"))\n'
        )
        assert not result["ok"], result["stdout"]
        assert "'name' is required" in result["error"]["message"]
        assert not (ext / "greet-ran").exists()
    finally:
        if "test.hello" in registry:
            registry.unload("test.hello")
