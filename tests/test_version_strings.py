"""#10: every place that states the version states the installed one.

`--version` and the `.nd` module's `_version` said 0.1.0 while the package was
0.1.2. The .nd module cannot read Python's metadata, so it keeps a literal; this
test is what keeps it current. Compared with the metadata, never a literal.
"""
import importlib.metadata
import pathlib
import re
import subprocess
import sys

import nodus_extension

INSTALLED = importlib.metadata.version("nodus-extension")
ND = pathlib.Path(nodus_extension.__file__).parent / "nd" / "index.nd"


def test_dunder_version_is_the_installed_one():
    assert nodus_extension.__version__ == INSTALLED


def test_cli_version_is_the_installed_one():
    out = subprocess.run(
        [sys.executable, "-m", "nodus_extension", "--version"],
        capture_output=True, text=True, check=True,
    )
    assert out.stdout.strip() == f"nodus-extension {INSTALLED}"


def test_nd_module_states_the_installed_version_once():
    source = ND.read_text(encoding="utf-8")
    literals = re.findall(r"\d+\.\d+\.\d+", source)
    assert literals == [INSTALLED], literals
    assert f'let _version = "{INSTALLED}"' in source
