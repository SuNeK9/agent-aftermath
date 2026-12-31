import pytest

from aftermath.storage import Store


@pytest.mark.parametrize("bad_id", ["../x", "", "a/b", ".hidden"])
def test_session_id_cannot_leave_the_store(store: Store, bad_id: str) -> None:
    with pytest.raises(ValueError, match="invalid session id"):
        store.session(bad_id)
