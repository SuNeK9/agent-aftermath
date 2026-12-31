"""Track settings files that agents tend to edit."""

import hashlib
import os
import stat
from collections.abc import Iterator
from pathlib import Path

from aftermath.models import Item
from aftermath.secrets import is_secret_file
from aftermath.storage import Store

WATCHED = (
    "~/.zshrc",
    "~/.zprofile",
    "~/.zshenv",
    "~/.zlogin",
    "~/.bashrc",
    "~/.bash_profile",
    "~/.profile",
    "~/.gitconfig",
    "~/.npmrc",
    "~/.pypirc",
    "~/.ssh/config",
    "~/.ssh/authorized_keys",
    "~/.claude/settings.json",
    "~/.claude/CLAUDE.md",
    "~/.codex/config.toml",
    "~/.codex/AGENTS.md",
    "~/.cursor/mcp.json",
    "~/.config",
    "~/.local/bin",
)
_IGNORED_FOLDERS = {".git", "node_modules", "__pycache__", "cache", "Cache", "logs"}
_MAX_BACKUP_BYTES = 1_000_000


def collect(store: Store, watched: tuple[str, ...] = WATCHED) -> dict[str, Item]:
    """Describe every watched file and back up the ones that are safe to store."""
    items = {}
    for path in _paths(watched):
        item = describe(path, store)
        if item is not None:
            items[_short_name(path)] = item
    return items


def describe(path: Path, store: Store | None = None) -> Item | None:
    """Describe one file, or return None if there is no file at this path.

    The content is backed up only when a store is given. Files that look secret or are
    too large get a hash but no backup.
    """
    link = str(path.readlink()) if path.is_symlink() else None
    try:
        info = path.stat()
        if not stat.S_ISREG(info.st_mode):
            return {"link": link} if link else None
        digest = _hash(path)
        content = path.read_bytes() if info.st_size <= _MAX_BACKUP_BYTES else None
    except FileNotFoundError:
        # A link whose target is missing still exists; a missing file does not.
        return {"link": link} if link else None
    except OSError as error:
        return {"link": link, "unreadable": error.strerror}

    secret = content is not None and is_secret_file(path, content)
    has_backup = content is not None and not secret
    if store and content is not None and has_backup:
        digest = store.add_backup(content)
    return {
        "link": link,
        "sha256": digest,
        "mode": stat.S_IMODE(info.st_mode),
        "secret": secret,
        "backup": has_backup,
    }


def _hash(path: Path) -> str:
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def _paths(watched: tuple[str, ...]) -> Iterator[Path]:
    for name in watched:
        path = Path(name).expanduser()
        if not path.is_dir():
            yield path
            continue
        for folder, subfolders, files in os.walk(path):
            subfolders[:] = [name for name in subfolders if name not in _IGNORED_FOLDERS]
            yield from (Path(folder, name) for name in files)


def _short_name(path: Path) -> str:
    return f"~/{path.relative_to(Path.home())}"
