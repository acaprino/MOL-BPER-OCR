"""One practice across its capture sessions: merge, completeness and version diff (ADR 0056, 0057).

Pure functions over already consolidated rows. `LocalExtractionClient` collects the rows of every
admitted session of a PEF number and calls these to build the workbook of that practice.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
import sys
from typing import Any

import app_paths

_SRC_DIR = str(app_paths.src_dir())
if not app_paths.is_frozen() and _SRC_DIR not in sys.path:
    sys.path.insert(0, _SRC_DIR)

from extraction.field_definitions import CANONICAL_FIELD_DEFINITIONS
from extraction.fields import FIELD_KEYS
from extraction.normalization import is_nullish

from practice_consolidation import PracticeRecord

_IDENTITY = frozenset({"ndg", "denominazione"})


@dataclass(frozen=True)
class SessionPart:
    """The row of one practice in one capture session."""

    job: str
    order: int
    label: str
    record: PracticeRecord


@dataclass(frozen=True)
class Contradiction:
    """A newer reading differs from a value an operator corrected in an older session."""

    field: str
    corrected: Any
    corrected_in: str
    read: Any
    read_in: str


@dataclass(frozen=True)
class PracticeStatus:
    """What an ordinary export of the practice needs, from all its admitted sessions."""

    practice: str
    sessions: tuple[tuple[str, str], ...]          # (job, label), oldest first
    excluded: tuple[tuple[str, str, str], ...]     # (job, label, reason)
    pending: int
    unresolved: int
    missing_views: tuple[str, ...]
    unavailable_views: tuple[tuple[str, str, str], ...]  # (view, reason, operator)
    contradictions: tuple[Contradiction, ...]
    draft: bool = False

    @property
    def blockers(self) -> tuple[str, ...]:
        """Why a complete export is refused, one Italian line per cause."""
        lines = []
        if not self.sessions:
            lines.append("Nessuna sessione ammessa contiene la pratica.")
        if self.pending:
            lines.append(f"Letture in sospeso: {self.pending}. Attendi che terminino.")
        if self.unresolved:
            lines.append(f"Letture da verificare: {self.unresolved}. Controllale in Coda.")
        if self.draft:
            lines.append("Una cella ha una modifica da confermare.")
        for view in self.missing_views:
            lines.append(f"Vista obbligatoria da acquisire: {view}.")
        return tuple(lines)

    @property
    def complete(self) -> bool:
        return not self.blockers


def _value(record: PracticeRecord, key: str) -> Any:
    return (record.fields.get(key) or {}).get("value")


def _groups() -> dict[str, tuple[str, ...]]:
    groups: dict[str, list[str]] = {}
    for key in FIELD_KEYS:
        if key in _IDENTITY:
            continue
        groups.setdefault(CANONICAL_FIELD_DEFINITIONS[key]["page_key"], []).append(key)
    return {page: tuple(keys) for page, keys in groups.items()}


def merge_sessions(practice: str, parts: Sequence[SessionPart]) -> tuple[PracticeRecord, tuple[Contradiction, ...]]:
    """Per view the most recent session that read it wins; an unread field keeps the older value.

    A view is the source page of the field (`page_key`). The identity fields take the latest
    value read. A newer reading that differs from an older correction is reported, not hidden.
    """
    ordered = sorted(parts, key=lambda part: part.order)
    if not ordered:
        raise ValueError("Nessuna sessione da unire.")
    fields: dict[str, dict[str, Any]] = {}
    origin: dict[str, SessionPart] = {}

    def take(key: str, candidates: Sequence[SessionPart]) -> None:
        for part in reversed(candidates):
            if not is_nullish(_value(part.record, key)):
                fields[key], origin[key] = dict(part.record.fields[key]), part
                return
        fields[key], origin[key] = dict(ordered[-1].record.fields.get(key) or {"value": None}), ordered[-1]

    for key in _IDENTITY:
        take(key, ordered)
    for keys in _groups().values():
        readers = [part for part in ordered if any(not is_nullish(_value(part.record, key)) for key in keys)]
        winner = readers[-1] if readers else None
        for key in keys:
            if winner is not None and not is_nullish(_value(winner.record, key)):
                fields[key], origin[key] = dict(winner.record.fields[key]), winner
            else:
                take(key, ordered)

    contradictions = []
    for key, source in origin.items():
        value = fields[key].get("value")
        if is_nullish(value):
            continue
        for part in ordered:
            field = part.record.fields.get(key) or {}
            if part.order < source.order and field.get("corrected") and field.get("value") != value:
                contradictions.append(Contradiction(key, field.get("value"), part.label, value, source.label))
    latest = ordered[-1].record
    ndg = fields["ndg"].get("value")
    denominazione = fields["denominazione"].get("value")
    record = PracticeRecord(
        ndg=None if is_nullish(ndg) else str(ndg),
        denominazione=None if is_nullish(denominazione) else str(denominazione),
        fields=fields,
        source_pages=tuple(page for part in ordered for page in part.record.source_pages),
        frame_count=sum(part.record.frame_count for part in ordered),
        practice_number=practice or latest.practice_number,
    )
    return record, tuple(sorted(contradictions, key=lambda item: FIELD_KEYS.index(item.field)))


def exported_values(record: PracticeRecord) -> dict[str, str | None]:
    """The 45 values as written in the workbook: the snapshot stored with each version."""
    values = {}
    for key in FIELD_KEYS:
        value = _value(record, key)
        values[key] = None if is_nullish(value) else str(value)
    return values


def changed_fields(before: Mapping[str, Any] | None, after: Mapping[str, Any]) -> tuple[tuple[str, Any, Any], ...]:
    """(field, before, after) for every field that differs; the first version changes every non-empty field."""
    previous = before or {}
    return tuple((key, previous.get(key), after.get(key)) for key in FIELD_KEYS
                 if previous.get(key) != after.get(key))
