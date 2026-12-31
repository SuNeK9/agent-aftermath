"""Decide what an agent should be asked to clean up."""

from aftermath.compare import compare
from aftermath.models import Change, Snapshot
from aftermath.storage import Session, Store


def leftovers(store: Store, session: Session, before: Snapshot, now: Snapshot) -> list[Change]:
    """Return the changes of a session without those that another agent evidently made."""
    changes = compare(before, now, session.actions())
    others = [
        action
        for other in store.sessions()
        if other.id != session.id and other.worked_after(before.created_at)
        for action in other.actions()
    ]
    by_others = {(c.source, c.name) for c in compare(before, now, others) if c.evidence}
    return [c for c in changes if c.evidence or (c.source, c.name) not in by_others]
