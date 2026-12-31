from pathlib import Path

import pytest

from aftermath.secrets import is_secret_file, redact

# Joined from two parts, so that secret scanners do not take them for real tokens.
TOKENS = [
    "sk-" + "a" * 20,
    "ghp_" + "a" * 36,
    "github_pat_" + "a" * 30,
    "npm_" + "a" * 36,
    "xoxb-" + "1" * 12,
    "AKIA" + "A" * 16,
]


@pytest.mark.parametrize("token", TOKENS)
def test_known_tokens_are_removed(token: str) -> None:
    assert redact(f"deploy {token} now") == "deploy *** now"


@pytest.mark.parametrize(
    ("command", "expected"),
    [
        ("API_TOKEN=hunter2 deploy", "API_TOKEN=*** deploy"),
        ("deploy --password hunter2", "deploy --password ***"),
        ('{"api_key": "hunter2"}', '{"api_key": ***}'),
        ("curl -H 'Authorization: Bearer hunter2'", "curl -H 'Authorization: Bearer ***"),
        ("git clone https://me:hunter2@example.com/repo", "git clone https://***@example.com/repo"),
    ],
)
def test_only_the_secret_part_is_removed(command: str, expected: str) -> None:
    assert redact(command) == expected


@pytest.mark.parametrize("command", ["npm install -g eslint", "ls ~/.ssh", "git push origin main"])
def test_ordinary_commands_stay_readable(command: str) -> None:
    assert redact(command) == command


@pytest.mark.parametrize(
    ("name", "expected"),
    [(".npmrc", True), ("id_ed25519", True), ("My-Token.txt", True), (".zshrc", False)],
)
def test_secret_files_are_recognised_by_name(name: str, expected: bool) -> None:
    assert is_secret_file(Path(name), b"alias ll='ls -l'") is expected
