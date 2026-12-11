"""The operator declared at each start, recorded beside the Windows account (ADR 0057).

Stdlib only: the startup dialog, the emergency export and the practice ledger read it.
"""

from __future__ import annotations

from dataclasses import dataclass
import getpass
import os
import re
import unicodedata

MAX_NAME_LENGTH = 80
_SPACES = re.compile(r"\s+")


@dataclass(frozen=True)
class Operator:
    """Who works now: the declared name and the Windows account running the agent."""

    name: str
    windows_user: str


def normalize_operator_name(text: str | None) -> str | None:
    """Collapse spaces and drop control characters; None when it is not a first and last name."""
    if not isinstance(text, str):
        return None
    printable = "".join(ch for ch in text if not unicodedata.category(ch).startswith("C"))
    name = _SPACES.sub(" ", printable).strip()
    words = name.split(" ")
    if len(name) > MAX_NAME_LENGTH or len(words) < 2:
        return None
    if not all(any(ch.isalpha() for ch in word) for word in words):
        return None
    return name


def windows_user() -> str:
    """DOMAIN\\user on Windows, the login name elsewhere; never empty."""
    user = os.environ.get("USERNAME") or ""
    domain = os.environ.get("USERDOMAIN") or ""
    if not user:
        try:
            user = getpass.getuser()
        except Exception:  # noqa: BLE001 - no login name is still a recordable fact
            user = ""
    if not user:
        return "sconosciuto"
    return f"{domain}\\{user}" if domain else user


def operator_from_text(text: str | None) -> Operator:
    """The operator for a typed name; ValueError explains a refused name in Italian."""
    name = normalize_operator_name(text)
    if name is None:
        raise ValueError("Indica nome e cognome dell'operatore.")
    return Operator(name, windows_user())
