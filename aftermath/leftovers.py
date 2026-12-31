"""Decide what an agent should be asked to clean up."""

from typing import NamedTuple

from aftermath.compare import compare
from aftermath.models import Change, Snapshot
from aftermath.storage import Session, Store


class Leftovers(NamedTuple):
    own: list[Change]
    # Named only in the commands of another agent that worked at the same time.
    possibly_others: list[Change]


def leftovers(store: Store, session: Session, before: Snapshot, now: Snapshot) -> Leftovers:
    own_actions = session.actions()
    other_actions: list[str] = []
    for other in store.sessions():
        if other.id == session.id:
            continue
        actions = other.actions(since=before.created_at)
        (own_actions if other.is_inside(session.id) else other_actions).extend(actions)

    changes = compare(before, now, own_actions)
    named_by_others = {
        (c.source, c.name) for c in compare(before, now, other_actions) if c.evidence
    }
    result = Leftovers([], [])
    for change in changes:
        is_other = not change.evidence and (change.source, change.name) in named_by_others
        (result.possibly_others if is_other else result.own).append(change)
    return result
