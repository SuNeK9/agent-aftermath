"""Track what starts by itself: LaunchAgents and cron jobs.

On Linux, systemd units are in ~/.config, which files.py already watches.
"""

import hashlib

from aftermath import shell
from aftermath.collectors import files
from aftermath.models import CollectorError, Item
from aftermath.secrets import redact
from aftermath.storage import Store


def collect(store: Store) -> dict[str, Item]:
    items = files.collect(store, ("~/Library/LaunchAgents",))
    result = shell.run("crontab", "-l")
    if result.returncode == 0:
        # Cron jobs may contain secrets, so only a hash is kept.
        items["crontab"] = {"sha256": hashlib.sha256(result.stdout.encode()).hexdigest()}
    elif "no crontab" not in result.stderr:
        raise CollectorError(f"crontab failed: {redact(result.stderr.strip())[:200]}")
    return items
