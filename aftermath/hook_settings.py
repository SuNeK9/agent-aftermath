"""Add our hooks to the Claude Code settings, and remove them again."""

import json
import shlex
import sys
from pathlib import Path
from typing import Any

from aftermath.hooks import EVENTS
from aftermath.storage import write_atomic

_MODULE = "aftermath.hooks"


def install(settings_file: Path) -> None:
    settings = _without_our_hooks(_read(settings_file))
    # The full path to Python makes the hooks work whatever PATH Claude Code has.
    # -E and -P stop Python from importing files of the project that the agent works in.
    command = f"{shlex.quote(sys.executable)} -EP -m {_MODULE}"
    hooks = settings.setdefault("hooks", {})
    for event, tools in EVENTS.items():
        group: dict[str, Any] = {"hooks": [{"type": "command", "command": command}]}
        if tools:
            group["matcher"] = tools
        hooks.setdefault(event, []).append(group)
    _write(settings_file, settings)


def remove(settings_file: Path) -> None:
    if settings_file.exists():
        _write(settings_file, _without_our_hooks(_read(settings_file)))


def _read(settings_file: Path) -> dict[str, Any]:
    if not settings_file.exists():
        return {}
    settings = json.loads(settings_file.read_text())
    if not isinstance(settings, dict):
        raise ValueError("expected a JSON object")
    return settings


def _write(settings_file: Path, settings: dict[str, Any]) -> None:
    mode = settings_file.stat().st_mode & 0o777 if settings_file.exists() else 0o600
    content = json.dumps(settings, indent=2, ensure_ascii=False) + "\n"
    # resolve() keeps the link when the settings live in a dotfiles repository.
    write_atomic(settings_file.resolve(), content.encode(), mode)


def _without_our_hooks(settings: dict[str, Any]) -> dict[str, Any]:
    events = {}
    for event, groups in (settings.get("hooks") or {}).items():
        cleaned = [_without_our_commands(group) for group in groups]
        if remaining := [group for group in cleaned if group["hooks"]]:
            events[event] = remaining
    others = {key: value for key, value in settings.items() if key != "hooks"}
    return {**others, "hooks": events} if events else others


def _without_our_commands(group: dict[str, Any]) -> dict[str, Any]:
    """Keep the user's own hooks, even when they share a group with ours."""
    hooks = [
        hook for hook in group["hooks"] if not hook.get("command", "").endswith(f" -m {_MODULE}")
    ]
    return {**group, "hooks": hooks}
