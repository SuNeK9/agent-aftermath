"""Recognise secrets, so that they are never stored or printed.

All repetitions that can overlap are bounded, because a file may hold one very long line.
"""

import re
from fnmatch import fnmatch
from pathlib import Path

SECRET_FILES = (
    ".env*",
    ".netrc",
    ".npmrc",
    ".pypirc",
    "env",
    "hosts.yml",  # GitHub CLI login
    "id_*",  # SSH keys
    "rclone.conf",
    "*.key",
    "*.p12",
    "*.pem",
    "*credential*",
    "*secret*",
    "*token*",
)

# Secrets that are recognisable on their own.
SECRET_VALUES = (
    r"\b[sr]k[-_][\w-]{16,}",  # OpenAI, Anthropic, Stripe
    r"\bgh[a-z]_\w{20,}",  # GitHub
    r"\bgithub_pat_\w{20,}",  # GitHub, fine-grained
    r"\bnpm_\w{20,}",  # npm
    r"\bxox[a-z]-[\w-]{10,}",  # Slack
    r"\bAKIA[A-Z0-9]{16}\b",  # AWS
    r"\bAIza[\w-]{30,}",  # Google
    r"\bAGE-SECRET-KEY-\w+",  # age
    r"-----BEGIN [A-Z ]{0,30}PRIVATE KEY",
    r"(?<=://)[^/\s:@]{0,200}:[^/\s@]+(?=@)",  # https://<user:password>@host
)

SECRET_NAME = r"(?:api_?key|access_?key|private_?key|secret|token|password|passwd)[\w-]{0,64}"

# What comes right before a secret.
SECRET_PREFIXES = (
    SECRET_NAME + r"\\?[\"']?(?:\s*[=:]\s*|\s+)",  # API_KEY=, "token":, --password
    r"pass[\"']?\s*[=:]\s*",  # DB_PASS=, pass =
    r"authorization[\"']?\s*[=:]\s*[\"']?(?:\w+\s+)?",  # Authorization: Basic
    r"\s(?:-u|--user)[\s=]+(?=[^\s:]+:)",  # curl -u user:password
    r"\bmysql\w*\s[^\n|;&]{0,200}?-p(?=\S)",  # mysql -ppassword
    r"\bsshpass\s+-p\s*",
)
VALUE = r"\\?\"[^\"]*\"|'[^']*'|[^\s\"']+"

_secret_value = re.compile("|".join(SECRET_VALUES))
_after_prefix = re.compile(f"({'|'.join(SECRET_PREFIXES)})(?:{VALUE})", re.IGNORECASE)
# '--password=two words'
_quoted_option = re.compile(rf"('--?[\w-]{{0,64}}{SECRET_NAME}=)[^']*", re.IGNORECASE)


def is_secret_file(path: Path, content: bytes) -> bool:
    if any(fnmatch(path.name.lower(), pattern) for pattern in SECRET_FILES):
        return True
    text = content.decode("utf-8", errors="replace")
    return bool(_secret_value.search(text) or _after_prefix.search(text))


def redact(text: str) -> str:
    """Replace secret values with `***` and keep the rest of the text."""
    text = _secret_value.sub("***", text)
    text = _quoted_option.sub(r"\1***", text)
    return _after_prefix.sub(r"\1***", text)
