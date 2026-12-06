"""#8: a tool the manifest does not declare is refused before the worker runs it.

`ExtensionHost.invoke` checked only the `tool.invoke` capability, then forwarded
any tool name. A tool the worker registered with `register_tool()` but the
manifest did not list in `surfaces.tools` could be invoked although `describe()`
did not show it, so reviewing an extension by its manifest did not review what
could run. The worker here registers an undeclared `test.hello.secret` that
writes a marker file when it runs; the marker's absence is what shows the worker
was never asked.
"""
from __future__ import annotations

import pathlib
import shutil

import pytest

from nodus_extension.errors import InvokeError
from nodus_extension.host import ExtensionHost
from nodus_extension.registry import ExtensionRegistry

FIXTURE_DIR = pathlib.Path(__file__).parent / "fixtures" / "hello-ext"

WORKER = '''\
import pathlib

from nodus_extension.worker import register_tool, run_loop

MARK = pathlib.Path(__file__).parent / "secret-ran"


def greet(args):
    return "Hello, " + str(args.get("name", "World")) + "!"


def secret(args):
    MARK.write_text("ran")
    return "undeclared tool ran"


register_tool("test.hello.greet", greet)
register_tool("test.hello.secret", secret)
run_loop()
'''


@pytest.fixture
def ext_with_undeclared_tool(tmp_path):
    ext = tmp_path / "myext"
    shutil.copytree(FIXTURE_DIR, ext)
    (ext / "extension.py").write_text(WORKER, encoding="utf-8")
    return ext


# closes: #8
def test_host_refuses_an_undeclared_tool(ext_with_undeclared_tool):
    ext = ext_with_undeclared_tool
    host = ExtensionHost(str(ext), timeout_s=10.0)
    host.load()
    try:
        assert [t["name"] for t in host.describe()["tools"]] == ["test.hello.greet"]
        with pytest.raises(InvokeError, match="not declared in the manifest") as refused:
            host.invoke("test.hello.secret", {"x": 1})
        assert refused.value.tool_name == "test.hello.secret"
        assert not (ext / "secret-ran").exists(), "the undeclared tool ran in the worker"
        # The declared tool still works, so the worker is up and the refusal was ours.
        assert host.invoke("test.hello.greet", {"name": "Alice"}) == "Hello, Alice!"
    finally:
        host.unload()


# closes: #8
def test_registry_refuses_an_undeclared_tool(ext_with_undeclared_tool):
    ext = ext_with_undeclared_tool
    registry = ExtensionRegistry()
    name = registry.load(str(ext), timeout_s=10.0).name
    try:
        with pytest.raises(InvokeError, match="not declared"):
            registry.invoke(name, "test.hello.secret", {})
        assert not (ext / "secret-ran").exists()
    finally:
        registry.unload(name)


# closes: #8
def test_nd_ext_invoke_refuses_an_undeclared_tool(ext_with_undeclared_tool):
    from nodus import NodusRuntime

    from nodus_extension.nodus_bindings import attach_to_runtime

    ext = ext_with_undeclared_tool
    registry = ExtensionRegistry()
    runtime = NodusRuntime(timeout_ms=None)
    attach_to_runtime(runtime, registry)
    path = str(ext).replace("\\", "/")
    try:
        result = runtime.run_source(
            'import "nodus-extension"\n'
            f'ext_load("{path}")\n'
            'print(ext_invoke("test.hello", "test.hello.secret", ""))\n'
        )
        assert not result["ok"], result["stdout"]
        assert "not declared" in result["error"]["message"]
        assert not (ext / "secret-ran").exists()
    finally:
        if "test.hello" in registry:
            registry.unload("test.hello")
