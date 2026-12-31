"""Every test gets an empty home folder and fake package managers.

Nothing here may read or change the real settings of whoever runs the tests.
"""

from pathlib import Path

import pytest

from aftermath.storage import Store

FAKE_TOOLS = {
    "brew": 'for arg; do last=$arg; done; cat "$HOME/fake/brew$last" 2>/dev/null; exit 0',
    "npm": 'cat "$HOME/fake/npm" 2>/dev/null || echo "{}"',
    "uv": 'cat "$HOME/fake/uv" 2>/dev/null; exit 0',
    "pipx": 'cat "$HOME/fake/pipx" 2>/dev/null; exit 0',
    "crontab": 'cat "$HOME/fake/crontab" 2>/dev/null || { echo "no crontab for you" >&2; exit 1; }',
}


@pytest.fixture(autouse=True)
def home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    home = tmp_path / "home"
    tools = tmp_path / "tools"
    (home / "fake").mkdir(parents=True)
    tools.mkdir()
    for name, script in FAKE_TOOLS.items():
        (tools / name).write_text(f"#!/bin/sh\n{script}\n")
        (tools / name).chmod(0o755)
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("PATH", f"{tools}:/usr/bin:/bin")
    monkeypatch.delenv("AFTERMATH_STORE", raising=False)
    monkeypatch.delenv("AFTERMATH_SESSION", raising=False)
    return home


@pytest.fixture
def store() -> Store:
    return Store()
