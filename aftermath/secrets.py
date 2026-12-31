"""Recognise secrets, so that they are never stored or printed."""

import re
from fnmatch import fnmatch
from pathlib import Path

SECRET_FILES = (
    ".env",
    ".netrc",
    ".npmrc",
    ".pypirc",
    "env",
    "hosts.yml",  # GitHub CLI login
    "id_*",  # SSH keys
    "*.key",
    "*.p12",
    "*.pem",
    "*credential*",
    "*secret*",
    "*token*",
)

SECRET_VALUES = (
    r"\b[sr]k[-_][\w-]{16,}",  # OpenAI, Anthropic, Stripe
    r"\bgh[a-z]_\w{20,}",  # GitHub
    r"\bgithub_pat_\w{20,}",  # GitHub, fine-grained
    r"\bnpm_\w{20,}",  # npm
    r"\bxox[a-z]-[\w-]{10,}",  # Slack
    r"\bAKIA[A-Z0-9]{16}\b",  # AWS
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
    r"(?<=[Bb]earer )\S+",  # Authorization: Bearer <value>
    r"(?<=://)[^/\s:@]*:[^/\s@]+(?=@)",  # https://<user:password>@host
)

SECRET_NAME = r"[\w-]*(?:api_?key|access_?key|private_?key|secret|token|password|passwd)[\w-]*"
SEPARATOR = r"[\"']?(?:\s*[=:]\s*|\s+)"
VALUE = r"\"[^\"]*\"|'[^']*'|[^\s\"']+"

_secret_value = re.compile("|".join(SECRET_VALUES))
# API_KEY=value, "token": "value" or --password value
_named_secret = re.compile(f"({SECRET_NAME}{SEPARATOR})(?:{VALUE})", re.IGNORECASE)


def is_secret_file(path: Path, content: bytes) -> bool:
    if any(fnmatch(path.name.lower(), pattern) for pattern in SECRET_FILES):
        return True
    text = content.decode("utf-8", errors="replace")
    return bool(_secret_value.search(text) or _named_secret.search(text))


def redact(text: str) -> str:
    """Replace secret values with `***` and keep the rest of the text."""
    return _secret_value.sub("***", _named_secret.sub(r"\1***", text))
