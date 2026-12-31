"""Take a snapshot by asking every source for its current state."""

import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor

from aftermath.collectors import autostart, files, packages, processes
from aftermath.models import CollectorError, Item, Snapshot
from aftermath.storage import Store


def take_snapshot(store: Store, session_id: str | None = None) -> Snapshot:
    """Read all sources at the same time; one that fails does not stop the others."""
    sources: dict[str, Callable[[], dict[str, Item]]] = {
        "files": lambda: files.collect(store),
        "autostart": lambda: autostart.collect(store),
        "processes": lambda: processes.collect(session_id),
        **{name: manager.collect for name, manager in packages.MANAGERS.items()},
    }
    snapshot = Snapshot(created_at=time.time())
    with ThreadPoolExecutor() as pool:
        running = {name: pool.submit(collect) for name, collect in sources.items()}
    for name, result in running.items():
        try:
            snapshot.sources[name] = result.result()
        except (CollectorError, OSError) as error:
            snapshot.unavailable[name] = str(error)
    return snapshot
