"""Data shared by every part of the tool."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Literal

# One tracked thing (a file, a package, a process) as plain JSON data.
Item = dict[str, Any]
Kind = Literal["added", "changed", "removed"]


class CollectorError(Exception):
    """A source could not be read, so nothing can be said about its changes."""


@dataclass
class Snapshot:
    """The state of the computer at one moment."""

    created_at: float
    # Source name -> item name -> item, e.g. {"npm": {"eslint": {"version": "9.0.0"}}}.
    sources: dict[str, dict[str, Item]] = field(default_factory=dict)
    # Source name -> why it could not be read.
    unavailable: dict[str, str] = field(default_factory=dict)

    def to_json(self) -> dict[str, Any]:
        """Return a form that `json.dumps` accepts."""
        return asdict(self)

    @classmethod
    def from_json(cls, data: dict[str, Any]) -> Snapshot:
        """Rebuild a snapshot saved with `to_json`."""
        return cls(**data)


@dataclass(frozen=True)
class Change:
    """One difference between two snapshots."""

    source: str
    name: str
    kind: Kind
    before: Item | None
    after: Item | None
    # The agent's action that probably caused the change, if one was recorded.
    evidence: str | None = None

    @property
    def key(self) -> str:
        """Identify the finding, so that it is reported to the agent only once."""
        return f"{self.source}:{self.kind}:{self.name}"
