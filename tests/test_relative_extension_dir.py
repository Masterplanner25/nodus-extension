"""#7: a relative extension_dir loads and invokes like an absolute one.

`SubprocessRunner.start()` checked `extension.py` existed relative to the
parent's cwd, then launched the child with `cwd=extension_dir` and the same
relative script path, so the child looked for `myext/myext/extension.py`, died,
and the first `invoke()` failed with a bare "closed stdout unexpectedly". The
directory is now resolved once, and a worker that dies reports its stderr.
"""
from __future__ import annotations

import pathlib
import shutil

import pytest

from nodus_extension.errors import SandboxError
from nodus_extension.host import ExtensionHost
from nodus_extension.registry import ExtensionRegistry

FIXTURE_DIR = pathlib.Path(__file__).parent / "fixtures" / "hello-ext"


@pytest.fixture
def relative_ext(tmp_path, monkeypatch):
    """A copy of hello-ext at tmp_path/myext, with the cwd set to tmp_path."""
    shutil.copytree(FIXTURE_DIR, tmp_path / "myext")
    monkeypatch.chdir(tmp_path)
    return "myext"


# closes: #7
def test_host_with_a_relative_dir_invokes(relative_ext):
    host = ExtensionHost(relative_ext, timeout_s=10.0)
    assert host.load().name == "test.hello"
    try:
        assert host.invoke("test.hello.greet", {"name": "Alice"}) == "Hello, Alice!"
    finally:
        host.unload()


# closes: #7
def test_registry_with_a_relative_dir_invokes(relative_ext):
    registry = ExtensionRegistry()
    name = registry.load(relative_ext, timeout_s=10.0).name
    try:
        assert registry.invoke(name, "test.hello.greet", {"name": "Bob"}) == "Hello, Bob!"
    finally:
        registry.unload(name)


# closes: #7
def test_a_worker_that_dies_reports_its_stderr(tmp_path):
    ext = tmp_path / "dies"
    shutil.copytree(FIXTURE_DIR, ext)
    (ext / "extension.py").write_text('raise RuntimeError("boom at import")\n', encoding="utf-8")

    host = ExtensionHost(str(ext), timeout_s=10.0)
    host.load()
    try:
        with pytest.raises(SandboxError) as died:
            host.invoke("test.hello.greet", {"name": "Alice"})
        message = str(died.value)
        assert "closed stdout unexpectedly" in message
        assert "boom at import" in message, message
    finally:
        host.unload()
