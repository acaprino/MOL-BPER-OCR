"""The operator's name: asked at every start, recorded with every grab, edit, decision and export (ADR 0057).

Stdlib only: the startup dialog and the emergency CLI read it before anything else is imported.
"""

from __future__ import annotations

import getpass
import unicodedata

# ============================================================
# Constants
# ============================================================

# Shown for records saved before the operator was recorded.
NOT_RECORDED = "non registrato"
# Smoke mode (EDGE_AGENT_SMOKE=1) avoids dialogs, so it records this fixed name.
SMOKE_OPERATOR = "verifica automatica"
MAX_NAME_LENGTH = 80
_INVALID_NAME = "Inserisci nome e cognome dell'operatore."
_INVISIBLE = frozenset({"Cc", "Cf"})

# ============================================================
# Cleaning
# ============================================================


def clean_text(text: str) -> str:
    """Composed form, without control or format characters, with single spaces and no outer blanks."""
    composed = unicodedata.normalize("NFC", text)
    visible = "".join(" " if char.isspace() else char for char in composed
                      if char.isspace() or unicodedata.category(char) not in _INVISIBLE)
    return " ".join(visible.split())


def clean_operator_name(text: str) -> str:
    """The name as recorded, or ValueError when it is blank, too long or has no letter."""
    name = clean_text(text)
    if not 1 <= len(name) <= MAX_NAME_LENGTH or not any(char.isalpha() for char in name):
        raise ValueError(_INVALID_NAME)
    return name


def windows_account() -> str | None:
    """The account logged on to the workstation, recorded next to the declared operator; None when unknown."""
    try:
        account = clean_text(getpass.getuser())
    except (OSError, KeyError, ImportError):
        return None
    return account[:MAX_NAME_LENGTH] or None


def display_operator(name: str | None) -> str:
    """The recorded name, or "non registrato" for records saved before it was asked."""
    return name or NOT_RECORDED
