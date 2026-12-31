"""Keep snapshots and file backups on disk, readable only by the user."""

import hashlib
import json
import os
import re
import secrets
import tempfile
import time
from pathlib import Path
from typing import Any

from aftermath.models import Snapshot


def write_atomic(path: Path, content: bytes, mode: int = 0o600) -> None:
    """Replace a file in one step, so that a crash never leaves it half-written."""
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    descriptor, temporary = tempfile.mkstemp(dir=path.parent, prefix=".aftermath-")
    try:
        with os.fdopen(descriptor, "wb") as file:
            file.write(content)
        Path(temporary).chmod(mode)
        Path(temporary).replace(path)
    except BaseException:
        Path(temporary).unlink(missing_ok=True)
        raise


class Session:
    """One agent session: the state before it, the state after it, and what the agent did."""

    def __init__(self, folder: Path) -> None:
        """Point at the session's folder, which may not exist yet."""
        self.folder = folder
        self.id = folder.name

    def save(self, name: str, data: Any) -> None:
        """Write one JSON file of the session."""
        write_atomic(self.folder / f"{name}.json", json.dumps(data).encode())

    def load(self, name: str) -> Any:
        """Read one JSON file of the session, or None if it was never written."""
        path = self.folder / f"{name}.json"
        return json.loads(path.read_text()) if path.exists() else None

    def snapshot(self, name: str) -> Snapshot | None:
        """Load the `before` or `after` snapshot, or None if it was never taken."""
        data = self.load(name)
        return Snapshot.from_json(data) if data else None

    def log_action(self, action: str) -> None:
        """Remember one command or file edit of the agent."""
        descriptor = os.open(
            self.folder / "actions.jsonl", os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600
        )
        with os.fdopen(descriptor, "a") as file:
            file.write(json.dumps(action) + "\n")

    def actions(self) -> list[str]:
        """Return everything the agent did, oldest first."""
        path = self.folder / "actions.jsonl"
        return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []


class Store:
    """The folder that holds all sessions and file backups."""

    def __init__(self, root: Path | None = None) -> None:
        """Use the given folder, `$AFTERMATH_STORE`, or the default one."""
        default = Path.home() / ".local/state/aftermath"
        self.root = root or Path(os.environ.get("AFTERMATH_STORE") or default)

    def new_session(self) -> Session:
        """Return a session with a fresh, sortable id."""
        return self.session(f"{time.strftime('%Y%m%d-%H%M%S')}-{secrets.token_hex(2)}")

    def session(self, session_id: str) -> Session:
        """Return the session with this exact id."""
        # The id becomes a folder name, so it must not be able to leave the store.
        if not re.fullmatch(r"[A-Za-z0-9][\w-]*", session_id):
            raise ValueError(f"invalid session id: {session_id!r}")
        return Session(self.root / "sessions" / session_id)

    def sessions(self) -> list[Session]:
        """Return all sessions, newest first."""
        files = (self.root / "sessions").glob("*/before.json")
        newest_first = sorted(files, key=lambda file: file.stat().st_mtime_ns, reverse=True)
        return [Session(file.parent) for file in newest_first]

    def add_backup(self, content: bytes) -> str:
        """Store file content once and return its SHA-256, which is also its name."""
        digest = hashlib.sha256(content).hexdigest()
        path = self.root / "backups" / digest
        if not path.exists():
            write_atomic(path, content)
        return digest

    def backup(self, digest: str) -> bytes:
        """Return file content stored earlier with `add_backup`."""
        return (self.root / "backups" / digest).read_bytes()
