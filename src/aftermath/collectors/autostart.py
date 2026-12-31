"""Track what starts by itself: LaunchAgents and cron jobs."""

import hashlib

from aftermath import shell
from aftermath.collectors import files
from aftermath.models import CollectorError, Item
from aftermath.storage import Store


def collect(store: Store) -> dict[str, Item]:
    """Describe the user's LaunchAgents and crontab."""
    items = files.collect(store, ("~/Library/LaunchAgents",))
    result = shell.run("crontab", "-l")
    if result and result.returncode == 0:
        # Cron jobs may contain secrets, so only a hash is kept.
        items["crontab"] = {"sha256": hashlib.sha256(result.stdout.encode()).hexdigest()}
    elif result and "no crontab" not in result.stderr:
        raise CollectorError(f"crontab failed: {result.stderr.strip()}")
    return items
