import pytest

from aftermath.secrets import redact


@pytest.mark.parametrize(
    "command",
    [
        "API_TOKEN=hunter2 deploy",
        "deploy --password hunter2",
        "curl -H 'Authorization: Bearer hunter2'",
        "git clone https://me:hunter2@example.com/repo",
    ],
)
def test_secrets_are_removed_from_commands(command: str) -> None:
    assert "hunter2" not in redact(command)
