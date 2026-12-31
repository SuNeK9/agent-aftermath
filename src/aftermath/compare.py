"""Find what changed between two snapshots and what probably caused it."""

import re
from pathlib import Path

from aftermath.models import Change, Item, Kind, Snapshot


def compare(before: Snapshot, after: Snapshot, actions: list[str] | None = None) -> list[Change]:
    """Return the changes in every source that both snapshots could read."""
    changes = []
    for source in before.sources.keys() & after.sources.keys():
        old, new = before.sources[source], after.sources[source]
        for name in sorted(old.keys() | new.keys()):
            kind = _kind(old.get(name), new.get(name))
            if kind is None:
                continue
            change = Change(source, name, kind, old.get(name), new.get(name))
            if source == "processes" and not _is_new_process(change, before.created_at):
                continue
            changes.append(_with_evidence(change, actions or []))
    return sorted(changes, key=lambda change: (change.source, change.name))


def unreadable_sources(before: Snapshot, after: Snapshot) -> dict[str, str]:
    """Return the sources that could not be compared, with the reason."""
    return {**before.unavailable, **after.unavailable}


def _kind(old: Item | None, new: Item | None) -> Kind | None:
    if old == new:
        return None
    if old is None:
        return "added"
    return "removed" if new is None else "changed"


def _is_new_process(change: Change, since: float) -> bool:
    """Skip processes that ended, or that ran before and only now opened a port."""
    return (
        change.kind == "added" and change.after is not None and change.after["started_at"] > since
    )


def _with_evidence(change: Change, actions: list[str]) -> Change:
    evidence = next((action for action in reversed(actions) if _mentions(action, change)), None)
    return Change(change.source, change.name, change.kind, change.before, change.after, evidence)


def _mentions(action: str, change: Change) -> bool:
    """Tell whether a command or an edited path names the changed thing."""
    if change.source == "processes":
        return False  # A process proves its origin with the session variable instead.
    # "~/.zshrc" may also be written as "$HOME/.zshrc" or "/Users/me/.zshrc".
    name = change.name.removeprefix("~/")
    action = action.replace(str(Path.home()), "~")
    return re.search(rf"(?<![\w@.-]){re.escape(name)}(?![\w-])", action) is not None
