"""Track processes that the agent started or that listen on a port."""

import getpass
import shlex

import psutil

from aftermath.models import Item
from aftermath.secrets import redact

# Commands started by the agent inherit this variable, which proves where they came from.
SESSION_VARIABLE = "AFTERMATH_SESSION"


def collect(session_id: str | None = None) -> dict[str, Item]:
    """Describe the user's processes that belong to the session or listen on a TCP port."""
    this_process = psutil.Process()
    own_family = {this_process.pid, *(parent.pid for parent in this_process.parents())}
    helpers = _agent_helpers(this_process, session_id)
    user = getpass.getuser()
    items = {}
    for process in psutil.process_iter(["username"]):
        if process.info["username"] != user or process.pid in own_family:
            continue
        try:
            item = _describe(process, session_id)
            if item and (item["ports"] or process.pid not in helpers):
                # The start time tells apart two processes that got the same id.
                items[f"{process.pid}@{int(process.create_time())}"] = item
        except (psutil.Error, OSError):
            continue  # The process has ended, or macOS protects it.
    return items


def _agent_helpers(this_process: psutil.Process, session_id: str | None) -> set[int]:
    """Return processes that belong to a still running agent, such as its MCP servers.

    They end together with the agent, so they are not leftovers yet.
    """
    if session_id is None:
        return set()
    marked = [p for p in this_process.parents() if _session_of(p) == session_id]
    return {child.pid for child in marked[-1].children(recursive=True)} if marked else set()


def _describe(process: psutil.Process, session_id: str | None) -> Item | None:
    owner = _session_of(process)
    if owner not in (None, session_id):
        return None  # Another agent, working at the same time, answers for this process.
    connections = process.net_connections("tcp")
    ports = sorted({c.laddr.port for c in connections if c.status == psutil.CONN_LISTEN})
    if owner is None and not ports:
        return None
    return {
        "pid": process.pid,
        "command": redact(shlex.join(process.cmdline())) or process.name(),
        "ports": ports,
        "started_at": process.create_time(),
        "from_agent": owner is not None,
    }


def _session_of(process: psutil.Process) -> str | None:
    try:
        return process.environ().get(SESSION_VARIABLE)
    except (psutil.Error, OSError):
        return None  # macOS hides the environment of its own programs.
