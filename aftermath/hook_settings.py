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
    """Add our hooks and keep everything else in the file."""
    settings = _without_our_hooks(_read(settings_file))
    # The full path to Python makes the hooks work whatever PATH Claude Code has.
    command = f"{shlex.quote(sys.executable)} -m {_MODULE}"
    hooks = settings.setdefault("hooks", {})
    for event, tools in EVENTS.items():
        group: dict[str, Any] = {"hooks": [{"type": "command", "command": command}]}
        if tools:
            group["matcher"] = tools
        hooks.setdefault(event, []).append(group)
    _write(settings_file, settings)


def remove(settings_file: Path) -> None:
    """Remove only our hooks."""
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
    hooks = {}
    for event, groups in settings.get("hooks", {}).items():
        others = [group for group in groups if _MODULE not in json.dumps(group)]
        if others:
            hooks[event] = others
    cleaned = {key: value for key, value in settings.items() if key != "hooks"}
    return {**cleaned, "hooks": hooks} if hooks else cleaned
