"""Track Docker containers and volumes, which keep existing after the agent is gone."""

import json

from aftermath import shell
from aftermath.models import CollectorError, Item, ProgramNotFoundError


def collect_containers() -> dict[str, Item]:
    """List all containers, also the stopped ones."""
    rows = _list("ps", "--all", "--no-trunc", fields=("Names", "ID", "Image", "State", "Ports"))
    return {
        name: {"id": container_id, "image": image, "state": state, "ports": ports}
        for name, container_id, image, state, ports in rows
    }


def collect_volumes() -> dict[str, Item]:
    rows = _list("volume", "ls", fields=("Name", "Driver"))
    return {name: {"driver": driver} for name, driver in rows}


def _list(*arguments: str, fields: tuple[str, ...]) -> list[list[str]]:
    result = shell.run("docker", *arguments, "--format", "{{json .}}")
    if result.returncode != 0:
        error = shell.error_text(result)
        # Docker is often installed but not started, and then there is nothing to look at.
        is_off = "docker daemon" in error.lower() or "docker api" in error.lower()
        if is_off and "permission denied" not in error.lower():
            raise ProgramNotFoundError("docker")
        raise CollectorError(f"docker failed: {error}")
    try:
        rows = [json.loads(line) for line in result.stdout.splitlines()]
        return [[str(row[field]) for field in fields] for row in rows]
    except (ValueError, KeyError, TypeError) as error:
        raise CollectorError("cannot read docker output") from error
