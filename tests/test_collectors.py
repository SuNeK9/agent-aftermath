import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

from aftermath.collectors import files, processes, take_snapshot
from aftermath.secrets import redact
from aftermath.storage import Store


def test_file_is_backed_up(home: Path, store: Store) -> None:
    (home / ".zshrc").write_text("alias ll='ls -l'\n")

    item = files.collect(store)["~/.zshrc"]

    assert store.backup(item["sha256"]) == b"alias ll='ls -l'\n"


@pytest.mark.parametrize(
    ("name", "content"),
    [
        (".npmrc", "registry=x"),
        (".zshrc", "export OPENAI_API_KEY=abc"),
        (".bashrc", "sk-" + "a" * 30),
    ],
)
def test_secret_file_is_never_stored(home: Path, store: Store, name: str, content: str) -> None:
    (home / name).write_text(content)

    item = files.collect(store)[f"~/{name}"]

    assert item["secret"] and not item["backup"]
    assert not (store.root / "backups").exists()


def test_edit_through_a_symlink_is_noticed(home: Path, store: Store) -> None:
    (home / "dotfiles").write_text("one")
    (home / ".zshrc").symlink_to(home / "dotfiles")
    before = files.collect(store)["~/.zshrc"]
    (home / "dotfiles").write_text("two")

    assert files.collect(store)["~/.zshrc"]["sha256"] != before["sha256"]


def test_stored_data_is_private(home: Path, store: Store) -> None:
    (home / ".zshrc").write_text("x")
    files.collect(store)

    for path in store.root.rglob("*"):
        assert path.stat().st_mode & 0o077 == 0, path


def test_packages_are_listed(home: Path, store: Store) -> None:
    (home / "fake/brew--formula").write_text("ripgrep 14.1.0\n")
    (home / "fake/npm").write_text('{"dependencies": {"eslint": {"version": "9.0.0"}}}')
    (home / "fake/uv").write_text("ruff v0.9.0\n- ruff\n")

    sources = take_snapshot(store).sources

    assert sources["brew"] == {"ripgrep": {"version": "14.1.0"}}
    assert sources["npm"] == {"eslint": {"version": "9.0.0"}}
    assert sources["uv"] == {"ruff": {"version": "v0.9.0"}}


def test_broken_source_is_reported_not_treated_as_empty(home: Path, store: Store) -> None:
    (home / "fake/npm").write_text("not json")

    snapshot = take_snapshot(store)

    assert "npm" in snapshot.unavailable
    assert "npm" not in snapshot.sources


def test_process_belongs_only_to_the_session_that_started_it() -> None:
    server = subprocess.Popen(
        [sys.executable, "-m", "http.server", "0", "--bind", "127.0.0.1"],
        env={**os.environ, "AFTERMATH_SESSION": "mine"},
        stderr=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
    )
    try:
        time.sleep(1)
        mine = {item["pid"]: item for item in processes.collect("mine").values()}
        other = {item["pid"]: item for item in processes.collect("other").values()}
    finally:
        server.kill()
        server.wait()

    assert mine[server.pid]["from_agent"]
    assert mine[server.pid]["ports"]
    assert server.pid not in other


@pytest.mark.parametrize(
    "command",
    [
        "API_TOKEN=hunter2 deploy",
        "deploy --password hunter2",
        "curl -H 'Authorization: Bearer hunter2'",
        "git clone https://me:hunter2@example.com/repo",
    ],
)
def test_secrets_are_removed_from_commands(command: str) -> None:
    assert "hunter2" not in redact(command)


@pytest.mark.parametrize("bad_id", ["../x", "", "a/b", ".hidden"])
def test_session_id_cannot_leave_the_store(store: Store, bad_id: str) -> None:
    with pytest.raises(ValueError, match="invalid session id"):
        store.session(bad_id)
