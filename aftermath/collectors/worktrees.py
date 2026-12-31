"""Track the git worktrees of the project, which agents often create and forget."""

from pathlib import Path

from aftermath import shell
from aftermath.models import CollectorError, Item
from aftermath.secrets import redact


def find_repository() -> str | None:
    """Return the git folder shared by all worktrees of the project, if it uses git.

    It still works after the agent removes the worktree that it was started in.
    """
    try:
        return _git("rev-parse", "--path-format=absolute", "--git-common-dir").strip()
    except CollectorError as error:
        if "not a git repository" in str(error):
            return None
        raise


def collect(repository: str, known: dict[str, Item]) -> dict[str, Item]:
    """List worktrees. The known ones are not described again: working in them is no leftover."""
    items = {}
    records = _git("--git-dir", repository, "worktree", "list", "--porcelain").split("\n\n")
    for record in records[1:]:  # The first one is the main folder of the project.
        details = dict(line.partition(" ")[::2] for line in record.splitlines())
        path = details.get("worktree")
        # Git also lists worktrees whose folder is already gone.
        if path and Path(path).exists():
            items[path] = known.get(path) or _describe(path, details)
    return items


def _describe(path: str, details: dict[str, str]) -> Item:
    # Without this option, git may write to the index while the agent uses it.
    status = _git("--no-optional-locks", "-C", path, "status", "--porcelain")
    return {
        "branch": details.get("branch", "").removeprefix("refs/heads/") or None,
        "uncommitted": bool(status),
    }


def _git(*arguments: str) -> str:
    result = shell.run("git", *arguments)
    if result.returncode != 0:
        raise CollectorError(f"git failed: {redact(result.stderr.strip())[:200]}")
    return result.stdout
