"""The `aftermath` command."""

import json
import os
import signal
import subprocess
import sys
import time
from collections.abc import Callable
from dataclasses import asdict
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console

from aftermath import hook_settings, report
from aftermath import undo as undoing
from aftermath.collectors import take_snapshot
from aftermath.collectors.processes import SESSION_VARIABLE
from aftermath.compare import compare, unreadable_sources
from aftermath.models import Change, CollectorError, Snapshot
from aftermath.storage import Session, Store

app = typer.Typer(
    help="git status for your Mac after an AI coding agent.",
    no_args_is_help=True,
    add_completion=False,
    pretty_exceptions_enable=False,
)
console = Console()
errors = Console(stderr=True)

SessionId = Annotated[str | None, typer.Argument(help="Session id. Default: the latest one.")]


@app.command()
def snap() -> None:
    """Remember the current state, to compare with it later."""
    store = Store()
    session = store.new_session()
    session.save("before", take_snapshot(store, session.id).to_json())
    console.print(f"Saved {session.id}. Run `aftermath diff` after the agent finishes.")


@app.command(context_settings={"allow_extra_args": True, "ignore_unknown_options": True})
def run(context: typer.Context) -> None:
    """Run an agent and show what it left behind: aftermath run -- claude."""
    if not context.args:
        raise typer.BadParameter("add a command, for example: aftermath run -- claude")
    store = Store()
    session = store.new_session()
    before = take_snapshot(store, session.id)
    session.save("before", before.to_json())

    exit_code = _run_agent(context.args, session.id)

    time.sleep(0.5)  # Give the agent's own helpers a moment to exit.
    after = take_snapshot(store, session.id)
    session.save("after", after.to_json())
    console.rule(f"aftermath {session.id}")
    report.show(console, compare(before, after), unreadable_sources(before, after))
    raise typer.Exit(exit_code)


@app.command()
def diff(
    session_id: SessionId = None,
    patch: Annotated[bool, typer.Option(help="Also show the changed lines of files.")] = False,
    as_json: Annotated[bool, typer.Option("--json", help="Print JSON for scripts.")] = False,
) -> None:
    """Show what changed during a session."""
    store = Store()
    before, after, changes = _changes(store, _find(store, session_id))
    unreadable = unreadable_sources(before, after)
    if as_json:
        data = {"changes": [asdict(change) for change in changes], "unreadable": unreadable}
        typer.echo(json.dumps(data, indent=2))
        return
    report.show(console, changes, unreadable)
    for change in changes if patch else []:
        if text := report.patch(change, store):
            console.print(f"\n{text}", markup=False, highlight=False)


@app.command()
def check(session_id: SessionId = None) -> None:
    """Let an agent verify its own cleanup: exit code 0 if clean, 1 if not, 2 on errors."""
    store = Store()
    session = _find(store, session_id)
    before = _start_of(session)
    now = take_snapshot(store, session.id)
    # Plain text: the reader is an agent.
    if changes := compare(before, now, session.actions()):
        typer.echo(report.for_agent(changes))
    else:
        typer.echo("Clean: nothing was left behind.")
    for source, reason in unreadable_sources(before, now).items():
        typer.echo(f"Could not check {source}: {reason}")
    raise typer.Exit(1 if changes else 0)


@app.command()
def undo(
    session_id: SessionId = None,
    dry_run: Annotated[bool, typer.Option(help="Only show what would happen.")] = False,
    yes: Annotated[bool, typer.Option("--yes", "-y", help="Do not ask about each file.")] = False,
) -> None:
    """Put files back, asking about each one. Current versions are kept in a trash folder."""
    store = Store()
    session = _find(store, session_id)
    _, _, changes = _changes(store, session)
    for change in changes:
        if undoing.is_file(change):
            _undo_file(change, store, session, dry_run, yes)
        elif hint := report.undo_hint(change):
            console.print(f"By hand: {hint}", markup=False)


@app.command("list")
def list_sessions() -> None:
    """List saved sessions, newest first."""
    for session in Store().sessions():
        before = session.snapshot("before")
        if before:
            started = time.strftime("%Y-%m-%d %H:%M", time.localtime(before.created_at))
            console.print(f"{started}  {session.id}", highlight=False)


@app.command()
def install_hooks() -> None:
    """Make Claude Code check itself automatically after every task."""
    if "uv/archive" in sys.executable or "/.cache/uv/" in sys.executable:
        raise typer.BadParameter("run `uv tool install agent-aftermath` first; uvx is temporary")
    _edit_settings(hook_settings.install)
    console.print("Hooks installed. They work in new Claude Code sessions.")


@app.command()
def remove_hooks() -> None:
    """Stop the automatic checks in Claude Code."""
    _edit_settings(hook_settings.remove)
    console.print("Hooks removed.")


def main() -> None:
    """Start the command line interface."""
    app()


def _edit_settings(edit: Callable[[Path], None]) -> None:
    settings_file = Path.home() / ".claude/settings.json"
    try:
        edit(settings_file)
    except (OSError, ValueError) as error:
        errors.print(f"Did not change {settings_file}: {error}", markup=False)
        raise typer.Exit(2) from error


def _run_agent(command: list[str], session_id: str) -> int:
    """Run the agent in this terminal and return its exit code."""
    try:
        agent = subprocess.Popen(command, env={**os.environ, SESSION_VARIABLE: session_id})
    except OSError as error:
        errors.print(f"Cannot run {command[0]}: {error.strerror}", markup=False)
        raise typer.Exit(127) from error
    # Ctrl+C is meant for the agent; we must survive it to write the report.
    previous = signal.signal(signal.SIGINT, signal.SIG_IGN)
    try:
        code = agent.wait()
    finally:
        signal.signal(signal.SIGINT, previous)
    return code if code >= 0 else 128 - code


def _undo_file(change: Change, store: Store, session: Session, dry_run: bool, yes: bool) -> None:
    if reason := undoing.obstacle(change):
        console.print(f"Skipped {change.name}: {reason}.", markup=False)
        return
    question = f"{'Move to trash' if change.before is None else 'Restore'} {change.name}"
    if dry_run:
        console.print(f"Would do: {question}", markup=False)
    elif yes or typer.confirm(f"{question}?"):
        try:
            undoing.undo(change, store, session)
        except (CollectorError, OSError) as error:
            errors.print(f"Could not undo {change.name}: {error}", markup=False)
            return
        console.print(f"Undone: {change.name}", markup=False)


def _find(store: Store, session_id: str | None) -> Session:
    """Return the named session, the one this process runs in, or the latest one."""
    session_id = session_id or os.environ.get(SESSION_VARIABLE)
    if session_id is None:
        sessions = store.sessions()
        if sessions:
            return sessions[0]
        raise typer.BadParameter("no sessions yet; start with `aftermath snap`")
    try:
        session = store.session(session_id)
    except ValueError as error:
        raise typer.BadParameter(str(error)) from error
    if session.snapshot("before") is None:
        raise typer.BadParameter(f"no session {session_id!r}; see `aftermath list`")
    return session


def _start_of(session: Session) -> Snapshot:
    before = session.snapshot("before")
    assert before is not None  # _find() returns only sessions that have started.
    return before


def _changes(store: Store, session: Session) -> tuple[Snapshot, Snapshot, list[Change]]:
    """Compare the start of a session with its end, or with now if it has not ended."""
    before = _start_of(session)
    after = session.snapshot("after") or take_snapshot(store, session.id)
    return before, after, compare(before, after, session.actions())
