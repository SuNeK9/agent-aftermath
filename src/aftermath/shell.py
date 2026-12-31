"""Run the read-only commands that list what is installed."""

import os
import shutil
import subprocess

from aftermath.models import CollectorError

_TIMEOUT_SECONDS = 20
# Listing packages must never trigger an update or a network request.
_QUIET = {"HOMEBREW_NO_AUTO_UPDATE": "1", "NO_UPDATE_NOTIFIER": "1", "LC_ALL": "C"}


def run(*command: str) -> subprocess.CompletedProcess[str] | None:
    """Run a command, or return None when the program is not installed."""
    if shutil.which(command[0]) is None:
        return None
    try:
        return subprocess.run(
            command,
            capture_output=True,
            text=True,
            errors="replace",
            timeout=_TIMEOUT_SECONDS,
            stdin=subprocess.DEVNULL,
            env={**os.environ, **_QUIET},
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise CollectorError(f"{command[0]} failed: {error}") from error
