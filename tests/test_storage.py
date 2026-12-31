import pytest

from aftermath.storage import Store, nested_session


@pytest.mark.parametrize("bad_id", ["../x", "", "a/b", ".hidden"])
def test_session_id_cannot_leave_the_store(store: Store, bad_id: str) -> None:
    with pytest.raises(ValueError, match="invalid session id"):
        store.session(bad_id)


def test_nested_session_belongs_to_the_outer_one(monkeypatch: pytest.MonkeyPatch) -> None:
    assert nested_session("inner") == "inner"

    monkeypatch.setenv("AFTERMATH_SESSION", "outer")

    assert nested_session("inner") == "outer/inner"
