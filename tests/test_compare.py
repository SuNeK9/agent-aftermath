from pathlib import Path

import pytest

from aftermath.compare import compare
from aftermath.models import Item, Snapshot


def packages(**versions: str) -> Snapshot:
    return Snapshot(100, {"npm": {name: {"version": v} for name, v in versions.items()}})


def process(started_at: float) -> Snapshot:
    item: Item = {"pid": 1, "command": "x", "ports": [80], "started_at": started_at}
    return Snapshot(200, {"processes": {"1@1": item}})


def test_added_changed_and_removed() -> None:
    changes = compare(packages(a="1", b="1", c="1"), packages(b="2", c="1", d="1"))

    assert [(c.name, c.kind) for c in changes] == [
        ("a", "removed"),
        ("b", "changed"),
        ("d", "added"),
    ]


def test_unreadable_source_reports_no_changes() -> None:
    after = Snapshot(200, {}, {"npm": "broken"})

    assert compare(packages(a="1"), after) == []


@pytest.mark.parametrize(("started_at", "expected"), [(150, 1), (50, 0)])
def test_only_processes_started_later_count(started_at: float, expected: int) -> None:
    before = Snapshot(100, {"processes": {}})

    assert len(compare(before, process(started_at))) == expected


@pytest.mark.parametrize(
    ("action", "matches"),
    [
        ("npm install -g eslint", True),
        ("npm install -g eslint@9", True),
        ("npm install -g eslint-config", False),
        ("npm install -g @scope/eslint-x", False),
    ],
)
def test_package_is_linked_to_its_command(action: str, matches: bool) -> None:
    [change] = compare(packages(), packages(eslint="9"), [action])

    assert (change.evidence == action) is matches


@pytest.mark.parametrize("path", ["~/.zshrc", "$HOME/.zshrc", "{home}/.zshrc"])
def test_file_is_linked_to_its_command(home: Path, path: str) -> None:
    action = f"echo x >> {path.format(home=home)}"
    after = Snapshot(200, {"files": {"~/.zshrc": {"sha256": "x"}}})

    [change] = compare(Snapshot(100, {"files": {}}), after, [action])

    assert change.evidence == action
