import json
import os
import signal
import sys
from pathlib import Path

from typer.testing import CliRunner

from aftermath.cli import app


def aftermath(*args: str, code: int = 0) -> str:
    result = CliRunner().invoke(app, args)
    assert result.exit_code == code, result.output
    return result.output


def test_snap_then_diff(home: Path) -> None:
    (home / ".zshrc").write_text("old\n")
    aftermath("snap")
    (home / ".zshrc").write_text("old\nnew\n")
    (home / "fake/npm").write_text('{"dependencies": {"eslint": {"version": "9"}}}')

    output = aftermath("diff", "--patch")

    assert "~/.zshrc" in output
    assert "+new" in output
    assert "eslint 9" in output


def test_secret_content_is_never_printed(home: Path) -> None:
    aftermath("snap")
    (home / ".zshrc").write_text("export API_KEY=hunter2")

    assert "hunter2" not in aftermath("diff", "--patch")
    assert "hunter2" not in aftermath("diff", "--json")


def test_run_reports_changes_and_keeps_the_exit_code() -> None:
    output = aftermath("run", "--", "sh", "-c", "echo x > ~/.zshrc; exit 7", code=7)

    assert "~/.zshrc" in output


def test_run_finds_a_server_left_behind() -> None:
    # Start a server that outlives its parent, as an agent would.
    script = (
        "import subprocess, sys;"
        "subprocess.Popen([sys.executable, '-m', 'http.server', '0', '--bind', '127.0.0.1'],"
        "stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)"
    )
    aftermath("run", "--", sys.executable, "-c", script)
    changes = json.loads(aftermath("diff", "--json"))["changes"]
    servers = [
        c["after"] for c in changes if c["source"] == "processes" and c["after"]["from_agent"]
    ]
    for server in servers:
        os.kill(server["pid"], signal.SIGKILL)

    assert len(servers) == 1
    assert "http.server" in servers[0]["command"]


def test_run_with_unknown_program() -> None:
    aftermath("run", "--", "no-such-agent", code=127)


def test_helpful_error_without_sessions() -> None:
    aftermath("diff", code=1)
