"""Show changes to a person."""

import difflib

from rich.console import Console, Group
from rich.table import Table
from rich.text import Text

from aftermath.collectors.packages import MANAGERS
from aftermath.models import Change, Item
from aftermath.storage import Store

_SIGNS = {"added": ("+", "green"), "changed": ("~", "yellow"), "removed": ("-", "red")}


def show(console: Console, changes: list[Change], unreadable: dict[str, str]) -> None:
    """Print the changes grouped by source, then what could not be checked."""
    if not changes:
        console.print("Nothing changed outside the project.", style="green")
    for source in dict.fromkeys(change.source for change in changes):
        table = Table.grid(padding=(0, 2))
        for change in (change for change in changes if change.source == source):
            sign, color = _SIGNS[change.kind]
            table.add_row(Text(f"  {sign}", color), _title(change), Text(cause(change), "dim"))
        console.print(Group(Text(source, "bold"), table))
    for source, reason in unreadable.items():
        console.print(Text(f"Could not check {source}: {reason}", "yellow"))


def for_agent(changes: list[Change]) -> str:
    """Write the instructions that make an agent clean up after itself."""
    lines = [
        f"- {change.source}: {change.kind} {_title(change)} ({cause(change)})" for change in changes
    ]
    return "\n".join(
        [
            "These things changed outside the project since the session started:",
            *lines,
            "Clean up what you left behind by accident. For what the user asked for, tell the user",
            "that it stays and why. Do not touch anything that you did not create or change.",
        ]
    )


def undo_hint(change: Change) -> str | None:
    """Return a command that undoes a change which is not a file."""
    if change.source == "processes" and change.after:
        return f"kill {change.after['pid']}"
    if change.name == "crontab":
        return "crontab -e"
    manager = MANAGERS.get(change.source)
    return f"{manager.uninstall} {change.name}" if manager and change.kind == "added" else None


def cause(change: Change) -> str:
    """Say how sure we are that the agent did it."""
    if change.after and change.after.get("from_agent"):
        return "started by the agent"
    if change.evidence:
        return f"probably: {_shorten(change.evidence)}"
    return "cause unknown"


def patch(change: Change, store: Store) -> str:
    """Return a unified diff of a text file, or an empty string if there is no backup."""
    old, new = _content(change.before, store), _content(change.after, store)
    if old is None or new is None:
        return ""
    lines = difflib.unified_diff(
        old.splitlines(),
        new.splitlines(),
        f"before {change.name}",
        f"after {change.name}",
        "",
        "",
        lineterm="",
    )
    return "\n".join(lines)


def _content(item: Item | None, store: Store) -> str | None:
    if item is None:
        return ""
    if not item.get("backup"):
        return None
    return store.backup(item["sha256"]).decode("utf-8", errors="replace")


def _title(change: Change) -> Text:
    old, new = change.before or {}, change.after or {}
    if change.source == "processes":
        ports = "".join(f" :{port}" for port in new["ports"])
        return Text(f"{_shorten(new['command'])}{ports} (pid {new['pid']})")
    if "version" in {**old, **new}:
        versions = " -> ".join(item["version"] for item in (old, new) if item)
        return Text(f"{change.name} {versions}")
    return Text(change.name)


def _shorten(text: str, limit: int = 70) -> str:
    line = " ".join(text.split())
    return line if len(line) <= limit else f"{line[: limit - 1]}…"
