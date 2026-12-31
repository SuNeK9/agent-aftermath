"""Find what changed between two snapshots and what probably caused it."""

import re
from collections.abc import Sequence
from pathlib import Path

from aftermath.models import Change, Item, Kind, Snapshot


def compare(before: Snapshot, after: Snapshot, actions: Sequence[str] = ()) -> list[Change]:
    """Return the changes in every source that both snapshots could read."""
    changes = []
    for source in before.sources.keys() & after.sources.keys():
        old_items, new_items = before.sources[source], after.sources[source]
        for name in old_items.keys() | new_items.keys():
            old, new = old_items.get(name), new_items.get(name)
            kind = _kind(old, new)
            if kind is None:
                continue
            if source == "processes" and not _started_after(new, before.created_at):
                continue
            changes.append(Change(source, name, kind, old, new, _evidence(source, name, actions)))
    return sorted(changes, key=lambda change: (change.source, change.name))


def unreadable_sources(before: Snapshot, after: Snapshot) -> dict[str, str]:
    return {**before.unavailable, **after.unavailable}


def _kind(old: Item | None, new: Item | None) -> Kind | None:
    if old == new:
        return None
    if old is None:
        return "added"
    return "removed" if new is None else "changed"


def _started_after(process: Item | None, moment: float) -> bool:
    """Tell whether a process is new, and not an older one that only now opened a port."""
    return process is not None and process["started_at"] > moment


def _evidence(source: str, name: str, actions: Sequence[str]) -> str | None:
    if source == "processes":
        return None  # A process proves its origin with the session variable instead.
    # "~/.zshrc" may also be written as "$HOME/.zshrc" or "/Users/me/.zshrc".
    pattern = re.compile(rf"(?<![\w@.-]){re.escape(name.removeprefix('~/'))}(?![\w-])")
    home = str(Path.home())
    return next((a for a in reversed(actions) if pattern.search(a.replace(home, "~"))), None)
