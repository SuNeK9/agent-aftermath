"""Recognise secrets, so that they are never stored or printed."""

import re
from pathlib import Path

_SECRET_FILE = re.compile(
    r"(^\.(npmrc|pypirc|netrc)$|^id_|\.(pem|key|p12)$|credential|secret|token|^hosts\.yml$|^\.?env$)",
    re.IGNORECASE,
)

# A name such as API_KEY or --password, followed by its value.
_ASSIGNMENT = re.compile(
    r"""(?P<name>[\w-]*(?:api_?key|access_?key|private_?key|secret|token|passw(?:or)?d)[\w-]*["']?
        (?:\s*[=:]\s*|\s+))
        (?P<value>"[^"]*"|'[^']*'|[^\s"']+)""",
    re.IGNORECASE | re.VERBOSE,
)
# Values that are recognisable on their own: provider tokens, bearer headers and URL passwords.
_VALUE = re.compile(
    r"\b(?:sk|pk|rk)[-_][\w-]{16,}|\bgh[pousr]_\w{20,}|\bgithub_pat_\w{20,}|\bxox[abpr]-[\w-]{10,}"
    r"|\bAKIA[A-Z0-9]{16}\b|\bnpm_\w{20,}|-----BEGIN [A-Z ]*PRIVATE KEY-----"
    r"|(?<=bearer )\S+|(?<=://)[^/\s:@]*:[^/\s@]+(?=@)",
    re.IGNORECASE,
)


def is_secret_file(path: Path, content: bytes) -> bool:
    """Tell whether a file looks like it holds a secret, by its name or its content."""
    text = content.decode("utf-8", errors="replace")
    return bool(_SECRET_FILE.search(path.name) or _ASSIGNMENT.search(text) or _VALUE.search(text))


def redact(text: str) -> str:
    """Replace secret values in a command line with `***`."""
    return _VALUE.sub("***", _ASSIGNMENT.sub(r"\g<name>***", text))
