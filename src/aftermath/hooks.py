"""Make Claude Code check itself: Claude Code runs this module at key moments of a session.

It starts after every command of the agent, so slow imports are avoided here.
"""

import json
import os
import shlex
import sys
from pathlib import Path
from typing import Any

from aftermath.secrets import redact
from aftermath.storage import Session, Store

EVENTS = {
    "SessionStart": None,
    "PostToolUse": "Bash|Edit|Write",
    "PostToolUseFailure": "Bash|Edit|Write",
    "Stop": None,
}
"""The events we need, each with the tools it is limited to."""


def on_session_start(session: Session, store: Store) -> None:
    """Take the first snapshot and mark every command the agent will run."""
    from aftermath.collectors import take_snapshot
    from aftermath.collectors.processes import SESSION_VARIABLE

    if environment_file := os.environ.get("CLAUDE_ENV_FILE"):
        with Path(environment_file).open("a") as file:
            file.write(f"export {SESSION_VARIABLE}={shlex.quote(session.id)}\n")
    # A resumed session keeps its original starting point.
    if session.snapshot("before") is None:
        session.save("before", take_snapshot(store, session.id).to_json())


def on_tool_use(session: Session, event: dict[str, Any]) -> None:
    """Log what the agent did, to explain later where a change came from."""
    tool_input = event.get("tool_input", {})
    action = tool_input.get("command") or tool_input.get("file_path")
    if action and session.folder.exists():
        session.log_action(redact(action))


def on_stop(session: Session, store: Store, already_asked: bool) -> str | None:
    """Return cleanup instructions if the agent left something new behind.

    Every finding is reported once, and never twice in a row, so the agent cannot get
    stuck in a loop.
    """
    from aftermath import report
    from aftermath.collectors import take_snapshot
    from aftermath.compare import compare

    before = session.snapshot("before")
    progress = session.load("progress") or {"actions": 0, "reported": []}
    actions = session.actions()
    if before is None or len(actions) == progress["actions"]:
        return None  # Nothing was done since the last check, so there is nothing to look for.

    after = take_snapshot(store, session.id)
    session.save("after", after.to_json())
    changes = compare(before, after, actions)
    new = [change for change in changes if change.key not in progress["reported"]]
    if already_asked:
        new = []
    reported = progress["reported"] + [change.key for change in new]
    session.save("progress", {"actions": len(actions), "reported": reported})
    return report.for_agent(new) if new else None


def main() -> None:
    """Read one event from Claude Code and react to it."""
    event = json.load(sys.stdin)
    store = Store()
    session = store.session(event["session_id"])
    match event["hook_event_name"]:
        case "SessionStart":
            on_session_start(session, store)
        case "PostToolUse" | "PostToolUseFailure":
            on_tool_use(session, event)
        case "Stop":
            instructions = on_stop(session, store, event.get("stop_hook_active", False))
            if instructions:
                print(json.dumps({"decision": "block", "reason": instructions}))


if __name__ == "__main__":
    main()
