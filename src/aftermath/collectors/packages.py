"""Track globally installed packages."""

import json
from collections.abc import Callable
from dataclasses import dataclass

from aftermath import shell
from aftermath.models import CollectorError, Item


def _parse_lines(output: str) -> dict[str, str]:
    """Read lines such as `ripgrep 14.1.0`."""
    rows = (line.split(maxsplit=1) for line in output.splitlines())
    return {row[0]: row[1] for row in rows if len(row) == 2}


def _parse_npm(output: str) -> dict[str, str]:
    dependencies = json.loads(output).get("dependencies", {})
    return {name: details.get("version", "") for name, details in dependencies.items()}


def _parse_uv(output: str) -> dict[str, str]:
    # Lines that start with "-" name the commands of the tool above them.
    return _parse_lines("\n".join(x for x in output.splitlines() if not x.startswith("-")))


@dataclass(frozen=True)
class PackageManager:
    """How to list and remove the packages of one package manager."""

    list_command: tuple[str, ...]
    parse: Callable[[str], dict[str, str]]
    uninstall: str

    def collect(self) -> dict[str, Item]:
        """Return the installed packages; none if the package manager is missing."""
        result = shell.run(*self.list_command)
        if result is None:
            return {}
        # npm also exits with an error for harmless dependency warnings, but still prints JSON.
        if result.returncode and self.parse is not _parse_npm:
            raise CollectorError(f"{self.list_command[0]} failed: {result.stderr.strip()[:200]}")
        try:
            versions = self.parse(result.stdout)
        except (ValueError, AttributeError) as error:
            raise CollectorError(f"cannot read {self.list_command[0]} output") from error
        return {name: {"version": version} for name, version in versions.items()}


MANAGERS = {
    "brew": PackageManager(
        ("brew", "list", "--versions", "--formula"), _parse_lines, "brew uninstall"
    ),
    "brew cask": PackageManager(
        ("brew", "list", "--versions", "--cask"), _parse_lines, "brew uninstall --cask"
    ),
    "npm": PackageManager(
        ("npm", "ls", "-g", "--json", "--depth=0"), _parse_npm, "npm uninstall -g"
    ),
    "uv": PackageManager(("uv", "tool", "list"), _parse_uv, "uv tool uninstall"),
    "pipx": PackageManager(("pipx", "list", "--short"), _parse_lines, "pipx uninstall"),
}
