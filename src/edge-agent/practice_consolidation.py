"""Consolidate captured frames into one record per banking practice.

The router recognises 9 screens but they are variants of 4 canonical pages of a
single practice: scrolled tables and open tooltips each carry only 1-6 useful
fields. Presenting one row per frame shows the operator nine mostly-empty rows
for one subject. Live frames follow the selected PEF number. Historical frames
use their original NDG grouping. Both merge the same fields.
"""

from __future__ import annotations

import logging
import sys
from dataclasses import dataclass
from itertools import chain
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

import app_paths

_SRC_DIR = str(app_paths.src_dir())
if not app_paths.is_frozen() and _SRC_DIR not in sys.path:
    sys.path.insert(0, _SRC_DIR)

from extraction.fields import FIELD_KEYS
from extraction.normalization import is_nullish, norm_text, normalize_ndg, pick_best, safe_field

from header_signature import HeaderSignature, header_distance, same_practice, signature_from_string

logger = logging.getLogger(__name__)

# ============================================================
# Record
# ============================================================


@dataclass(frozen=True)
class PracticeRecord:
    """One banking practice, merged from every frame that showed it."""

    ndg: Optional[str]
    denominazione: Optional[str]
    fields: Dict[str, Dict[str, Any]]
    source_pages: Tuple[str, ...]
    frame_count: int
    practice_number: Optional[str] = None
    # Set on the row a session shows for a practice it was excluded from (ADR 0056).
    excluded_reason: Optional[str] = None

    @property
    def edit_key(self) -> Optional[str]:
        return f"pef:{self.practice_number}" if self.practice_number else self.ndg


# ============================================================
# Operator corrections
# ============================================================

# {practice edit key: {schema_key: corrected value, or None when the operator cleared it}}
Corrections = Mapping[str, Mapping[str, Optional[str]]]

# NDG is the practice identity (the grouping key), so it is never corrected.
CORRECTABLE_KEYS = frozenset(FIELD_KEYS) - {"ndg"}


def is_correctable(record: PracticeRecord, schema_key: str) -> bool:
    """Whether the operator may edit this cell.

    A record without an NDG is refused: when the NDG is finally read the record is
    absorbed into the first identified practice, so a correction made before would
    be orphaned.
    """
    return record.ndg is not None and schema_key in CORRECTABLE_KEYS


def _value_of(field: Any) -> Any:
    return field.get("value") if isinstance(field, dict) else None


def _has_values(fields: Iterable[Any]) -> bool:
    return any(not is_nullish(_value_of(field)) for field in fields)


def has_content(record: PracticeRecord) -> bool:
    """Whether any field of the practice holds a value.

    A session of errors only consolidates to one empty record: it is not a practice
    to count, show a total for, or warn about.
    """
    return _has_values(record.fields.values())


# ============================================================
# NDG identity
# ============================================================


def frame_ndg(result: Dict[str, Any]) -> Optional[str]:
    """Group key of a frame, from its ndg field."""
    return normalize_ndg(_value_of((result.get("fields") or {}).get("ndg")))


def correction_key(value: str | None) -> Optional[str]:
    if isinstance(value, str) and value.startswith("pef:") and value[4:].isascii() and value[4:].isdigit():
        return value
    return normalize_ndg(value)


def capture_owner_conflicts(frame: dict) -> bool:
    """Detect conflicting ownership or a disagreement between routing and OCR."""
    owner, number = frame.get("_capture_practice"), frame.get("_practice_number")
    return bool(frame.get("_practice_context_conflict") or (owner and number and owner != number))


def _frame_header(frame: dict) -> HeaderSignature | None:
    """Header signature captured with a frame; None when absent or unreadable."""
    text = frame.get("_header_signature")
    if not isinstance(text, str):
        return None
    try:
        return signature_from_string(text)
    except ValueError:
        return None


def _header_verdict(header: HeaderSignature | None, known: Sequence[HeaderSignature]) -> bool | None:
    """Compare a frame's header with those of a practice: one "same" outweighs any "different"."""
    verdicts = [same_practice(header, other) for other in known]
    if any(verdict is True for verdict in verdicts):
        return True
    return False if any(verdict is False for verdict in verdicts) else None


class SelectedPracticeFlow:
    """Assign captures to the opened PEF in capture order, including failed slots."""

    def __init__(self, *, log_refusals: bool = True) -> None:
        # Two flows read the same frames (the engine and the capture navigation):
        # only one logs, so each refusal is counted once in the field measurement.
        self._log_refusals = log_refusals
        self.number: str | None = None
        self.browsing = False
        self.awaiting_identity = False
        self.resumed: str | None = None
        self.switched_from: str | None = None
        self._last_confirmed: str | None = None
        self.identity_conflict = False
        self._customers: dict[str, str | None] = {}
        self._conflicts: set[str] = set()
        self._list_rows: dict[str, list[tuple[int, dict]]] = {}
        self._pending: list[tuple[int, dict]] = []
        # {practice number: {serialized signature: signature}} of the numbered
        # frames of the current capture context (ADR 0043), and the numbers whose
        # own frames compared as different: that capture is not pixel-stable.
        self._headers: dict[str, dict[str, HeaderSignature]] = {}
        self._unstable_headers: set[str] = set()
        self._ndg: str | None = None
        self.context: int | None = None
        self._context_owner: str | None = None
        self.context_closed = False

    def confirmed_practice(self, context: int, opening: dict | None) -> str | None:
        if self.context == context:
            return None if self.browsing or self.awaiting_identity else self.number
        # The opening header of B can finish while an unrelated slot of A
        # delays publication. Only that context's own opening can identify it.
        if (not opening or opening.get("_capture_context") != context or opening.get("_practice_view") != "selection"
                or opening.get("_status") in {"ERROR", "NOT_BPER"} or opening.get("_practice_context_conflict")
                or opening.get("_practice_number_source") != "dettaglio"):
            return None
        number = opening.get("_practice_number")
        ndg = frame_ndg(opening)
        if not number or number in self._conflicts or (ndg and self._customers.get(number) not in (ndg, None)):
            return None
        return number

    def awaiting_association(self) -> frozenset[int]:
        """Captures still eligible to join a practice when its header arrives."""
        groups = chain((self._pending,), self._list_rows.values())
        return frozenset(sequence for frames in groups for sequence, frame in frames
                         if not frame.get("_operator_excluded")
                         and (not frame.get("_practice_identity_unverified") or _frame_header(frame) is not None))

    def accept(self, frame: dict, sequence: int) -> list[tuple[str, int, dict]]:
        # Replay the same identity evidence even for excluded captures. The
        # operator decision suppresses published fields, not identity conflicts.
        return [assignment for assignment in self._accept(frame, sequence)
                if not assignment[2].get("_operator_excluded")]

    def _accept(self, frame: dict, sequence: int) -> list[tuple[str, int, dict]]:
        if frame.get("_status") == "NOT_BPER":
            return []
        view = frame["_practice_view"]
        context = frame.get("_capture_context")
        changed_context = self.context != context
        self.context = context
        if changed_context:
            self._pending.clear()
            self._headers.clear()
            self._unstable_headers.clear()
            self._context_owner = None
            self.context_closed = False
        if view == "unknown":
            self.number = self._ndg = None
            self.browsing = False
            self.awaiting_identity = True
            self._pending.clear()
            return []
        number = frame.get("_practice_number")
        success = frame.get("_status") != "ERROR" and not frame.get("_practice_context_conflict")
        ndg = None if frame.get("_practice_identity_unverified") and view != "list" else frame_ndg(frame)
        prior_number = self.number
        selecting = changed_context or view == "selection" or self.browsing
        if capture_owner_conflicts(frame) or (
            view != "list" and context is not None and success and number and self._context_owner not in (None, number)
        ):
            self.context_closed = True
        if self.context_closed:
            self.number = self._ndg = None
            self.browsing = False
            self._pending.clear()
            self.awaiting_identity = True
            return []
        if view == "list":
            self.browsing = True
            self.awaiting_identity = False
            self.identity_conflict = False
            self._pending.clear()
            return self._list_capture(number, ndg, sequence, frame) if number and success else []

        if selecting or (ndg and self._ndg and ndg != self._ndg):
            self.number = self._ndg = None
            self._pending.clear()
            if selecting:
                self.identity_conflict = False
        self.browsing = False
        self.awaiting_identity = not number or not success
        if not success:
            return []
        if not number:
            if self.identity_conflict:
                return []
            verified = self.number
            if frame.get("_practice_identity_unverified") and verified and self._matches_capture_owner(frame, verified):
                self.awaiting_identity = False
                return [(verified, sequence, frame)]
            if ndg:
                self._ndg = ndg
            self._pending.append((sequence, frame))
            return []
        if self.number and number != self.number:
            # A fast switch can entirely escape sampling. The intervening
            # anonymous frames could belong to either file.
            self._pending.clear()
            self._ndg = None
        customer = self._customers.get(number)
        visit_ndg = ndg or (self._ndg if self._pending else None)
        if customer and visit_ndg and visit_ndg != customer:
            self._conflicts.add(number)
        if number in self._conflicts and ndg != customer:
            self.identity_conflict = self.awaiting_identity = True
            self.number = self._ndg = None
            self._pending.clear()
            return []
        self._conflicts.discard(number)
        self.identity_conflict = False
        self.number = number
        if context is not None:
            self._context_owner = number
        if selecting or prior_number != number:
            self.resumed = number if number in self._customers else None
            self.switched_from = self._last_confirmed if self._last_confirmed != number else None
        self._last_confirmed = number
        list_rows = self._list_rows.pop(number, [])
        customer = customer or visit_ndg
        if customer is None:
            ids = {value for _, row in list_rows if (value := frame_ndg(row))}
            if len(ids) == 1:
                customer = ids.pop()
        self._ndg = self._customers[number] = customer
        earlier = [(seq, row) for seq, row in list_rows if not frame_ndg(row) or frame_ndg(row) == customer]
        self._remember_header(number, frame)
        earlier.extend(self._attachable_pending(number))
        self._pending = []
        return [(number, seq, row) for seq, row in earlier] + [(number, sequence, frame)]

    def _matches_capture_owner(self, frame: dict, number: str) -> bool:
        if (self._context_owner != number or frame.get("_capture_practice") != number
                or number in self._unstable_headers or frame_ndg(frame) not in (None, self._customers.get(number))):
            return False
        known = tuple(self._headers.get(number, {}).values())
        return _header_verdict(_frame_header(frame), known) is True

    def _remember_header(self, number: str, frame: dict) -> None:
        """Keep the header of a numbered frame; two that differ mark the capture as unstable."""
        header = _frame_header(frame)
        if header is None:
            return
        known = self._headers.setdefault(number, {})
        text = frame["_header_signature"]
        if text in known:
            return
        if number not in self._unstable_headers and any(
                same_practice(header, other) is False for other in known.values()):
            self._unstable_headers.add(number)
        known[text] = header

    def _attachable_pending(self, number: str) -> list[tuple[int, dict]]:
        """Pending frames that join `number`, unless their header signature refuses it (ADR 0043).

        "Same" only keeps frames together and "different" only refuses an attachment:
        on captures resampled between frames a "different" can be wrong, so it never
        locks, alerts or closes anything, and it is not used at all once two numbered
        frames of the practice compared as different.
        """
        customer = self._customers.get(number)
        pending = [
            (seq, row) for seq, row in self._pending
            if row.get("_capture_practice") in (None, number)
            and (not row.get("_practice_identity_unverified") or frame_ndg(row) in (None, customer))
        ]
        known = tuple(self._headers.get(number, {}).values())
        headers = [_frame_header(row) for _, row in pending]
        verdicts = [_header_verdict(header, known) for header in headers]
        # A new OCR result with no verified number may have been taken after a
        # tab switch. Require positive evidence on that frame before merging it.
        if number in self._unstable_headers or not any(verdict is False for verdict in verdicts):
            return [item for item, verdict in zip(pending, verdicts)
                    if not item[1].get("_practice_identity_unverified")
                    or (number not in self._unstable_headers and verdict is True)]
        # Another practice's header was on screen between this practice's frames.
        # A confirmed frame proves only itself: every other frame of the segment,
        # with or without a header, may have been taken on the other practice.
        kept = [item for item, verdict in zip(pending, verdicts) if verdict is True]
        for (seq, row), header, verdict in zip(pending, headers, verdicts):
            if verdict is False and self._log_refusals:
                distances = [header_distance(header, other) for other in known]
                logger.warning(
                    "header_signature: frame %s (%r) of context %s not attached, verdict=different "
                    "distances(line, bar)=%s, segment of %d, %d confirmed frames kept",
                    seq, row.get("_page_type"), self.context,
                    [None if pair is None else (round(pair[0], 2), round(pair[1], 2)) for pair in distances],
                    len(pending), len(kept),
                )
        return kept

    def _list_capture(self, number: str, ndg: str | None, sequence: int, frame: dict) -> list[tuple[str, int, dict]]:
        if number not in self._customers:
            self._list_rows.setdefault(number, []).append((sequence, frame))
            return []
        customer = self._customers[number]
        if number in self._conflicts or (customer and ndg and customer != ndg):
            return []
        self._customers[number] = customer or ndg
        return [(number, sequence, frame)]


class PracticeCounter:
    """Count exportable practices as their frames are published in capture order."""

    def __init__(self) -> None:
        self._ndgs: set[str] = set()
        self._has_anonymous_data = False

    def add(self, result: Dict[str, Any]) -> None:
        ndg = frame_ndg(result)
        if ndg is not None:
            self._ndgs.add(ndg)
        elif not self.count:
            fields = result.get("fields") or {}
            self._has_anonymous_data = _has_values(fields.get(key) for key in FIELD_KEYS)

    @property
    def count(self) -> int:
        # The first identified practice absorbs any anonymous prefix. Corrections
        # can never clear an NDG or address an anonymous record.
        return len(self._ndgs) or int(self._has_anonymous_data)


# ============================================================
# Consolidation
# ============================================================

# Rank of a reading among all the readings of a practice: the capture sequence within one
# session, or (capture time or session start, session ordinal, sequence) across sessions.
ReadingRank = int | Tuple[str, int, int]

_CREDIT_IDS = ("n_fido", "rapporto")
_CREDIT_TIPS = frozenset(("tooltip_descrizione_m_consap", "tooltip_descrizione_consap_dr_bis",
                          "tooltip_descrizione_ipoteca"))
_CREDIT_KEYS = frozenset((*_CREDIT_IDS, *_CREDIT_TIPS, "descrizione", "scadenza", "importo_euro", "tipo_op"))


def _same_credit(left: dict, right: dict) -> bool:
    """Require a shared identifier and no disagreement, retaining leading zeros."""
    matched = False
    for key in _CREDIT_IDS:
        if key in left and key in right:
            if norm_text(left[key]["value"]) != norm_text(right[key]["value"]):
                return False
            matched = True
    return matched


def _credit_rank(row: dict) -> tuple[int, int]:
    """Keep the first complete screen 5 row even if a different one has more optional cells."""
    count = len(row.keys() - _CREDIT_TIPS)
    if {"n_fido", "descrizione", "importo_euro"} <= row.keys():
        return 3, 0
    if "n_fido" in row:
        return 2, count
    if "rapporto" in row:
        return 1, count
    return 0, count


class _CreditRow:
    """Keep the six cells and linked tooltips together as the table scrolls."""

    def __init__(self) -> None:
        self.cells: dict[str, dict] = {}
        self.latest: dict[str, ReadingRank] = {}

    def absorb(self, raw: Mapping[str, Any], rank: ReadingRank) -> None:
        row = {key: safe_field(raw, key) for key in _CREDIT_KEYS if not is_nullish(_value_of(raw.get(key)))}
        if not row:
            return
        if not _same_credit(self.cells, row):
            if _credit_rank(row) > _credit_rank(self.cells):
                self.cells = row
                self.latest = dict.fromkeys(row, rank)
            return
        for key, cell in row.items():
            self.cells[key] = pick_best(self.cells[key], cell) if key in self.cells else cell
            self.latest[key] = max(rank, self.latest.get(key, rank))

    @classmethod
    def across_sessions(cls, rows: Iterable[_CreditRow]) -> _CreditRow:
        """Start from the most recent identified credit. Only matching sessions may fill it."""
        merged = cls()
        available = [row for row in rows if row.cells]

        def recency(row: _CreditRow) -> tuple[bool, ReadingRank]:
            return any(key in row.cells for key in _CREDIT_IDS), max(row.latest.values())

        for row in sorted(available, key=recency, reverse=True):
            if merged.cells and not _same_credit(merged.cells, row.cells):
                continue
            for key, rank in row.latest.items():
                if key not in merged.latest or rank > merged.latest[key]:
                    merged.cells[key] = row.cells[key]
                    merged.latest[key] = rank
        return merged


# A subject row is (ndg_i, denominazione_i, ruolo_i): its three cells describe one
# person only when they belong to the same subject (ADR 0056).
_SUBJECT_SLOTS = 4
_SUBJECT_COLUMNS = ("ndg", "denominazione", "ruolo")
_SUBJECT_KEYS = frozenset(f"{column}_{slot}" for slot in range(1, _SUBJECT_SLOTS + 1) for column in _SUBJECT_COLUMNS)
SubjectRow = Tuple[Dict[str, Any], Dict[str, Any], Dict[str, Any]]


def _subject_rank(row: SubjectRow) -> Tuple[int, float]:
    """More read cells first, then the higher confidence of the weakest read cell."""
    confidences = [field["confidence"] for field in row if not is_nullish(field["value"])]
    return len(confidences), min(confidences, default=0.0)


def _keep_better(store: Dict[Any, SubjectRow], key: Any, row: SubjectRow) -> None:
    """Store a whole row unless the one already kept for that slot ranks at least as high."""
    known = store.get(key)
    if known is None or _subject_rank(row) > _subject_rank(known):
        store[key] = row


def _merge_rows(known: SubjectRow, row: SubjectRow) -> SubjectRow:
    """Cells of two readings of the same subject, each chosen by pick_best()."""
    ndg, name, role = (pick_best(old, new) for old, new in zip(known, row))
    return ndg, name, role


def _subject_name(row: SubjectRow) -> str:
    return "" if is_nullish(row[1]["value"]) else norm_text(row[1]["value"])


class _Group:
    """Mutable accumulator; frozen into a PracticeRecord at the end."""

    def __init__(self, ndg: Optional[str], practice_number: Optional[str] = None) -> None:
        self.ndg = ndg
        self.practice_number = practice_number
        self.fields: Dict[str, Dict[str, Any]] = {
            key: {"value": None, "confidence": 0.0, "evidence_text": None, "section": None}
            for key in FIELD_KEYS
        }
        self.source_pages: List[str] = []
        self.frame_count = 0
        self._list_state_sequence: dict[str, ReadingRank] = {}
        self._credit = _CreditRow()
        # Subject rows in first-seen order; rows without an NDG by slot, published
        # only while no subject NDG has been read.
        self._subjects: list[SubjectRow] = []
        self._anonymous_subjects: dict[int, SubjectRow] = {}

    def absorb(self, result: Dict[str, Any], sequence: ReadingRank | None = None) -> None:
        raw = result.get("fields") or {}
        # A legacy NDG-only export has no practice sequence, but its captured
        # credit number or account still identifies the row that owns a hover.
        self._credit.absorb(raw, self.frame_count if sequence is None else sequence)
        for key in FIELD_KEYS:
            if key in _SUBJECT_KEYS or key in _CREDIT_KEYS:
                continue
            # safe_field() returns a fresh dict, so pick_best never aliases the
            # caller's payload and a later frame cannot mutate an earlier choice.
            candidate = safe_field(raw, key)
            if key in {"fase", "stato"} and sequence is not None:
                # Verified list observations describe a changing PEF state. A
                # buffered result can be assigned after a more recent one.
                latest = self._list_state_sequence.get(key)
                if result.get("_practice_view") == "list" and not is_nullish(candidate["value"]):
                    if latest is None or sequence > latest:
                        self.fields[key] = candidate
                        self._list_state_sequence[key] = sequence
                    continue
                if latest is not None:
                    continue
            self.fields[key] = pick_best(self.fields[key], candidate)
        self._absorb_subjects(raw)
        self.source_pages.append(str(result.get("_page_type") or ""))
        self.frame_count += 1

    def _absorb_subjects(self, raw: Mapping[str, Any]) -> None:
        """Merge each row of a frame into the subject it describes.

        Row numbers shift between frames when a marker is missed, so a row is matched
        to a subject by its normalized NDG, never by its row number. A row whose NDG
        is new but whose name is that of a subject no other row of the same frame
        matched by NDG or name is a misread NDG of that subject: pick_best() then
        chooses the NDG.
        """
        rows: list[tuple[str, SubjectRow]] = []
        for slot in range(1, _SUBJECT_SLOTS + 1):
            row: SubjectRow = (safe_field(raw, f"ndg_{slot}"), safe_field(raw, f"denominazione_{slot}"),
                               safe_field(raw, f"ruolo_{slot}"))
            if not _has_values(row):
                continue
            ndg = normalize_ndg(_value_of(row[0]))
            if ndg is None:
                _keep_better(self._anonymous_subjects, slot, row)
            else:
                rows.append((ndg, row))
        by_ndg = {normalize_ndg(_value_of(known[0])): index for index, known in enumerate(self._subjects)}
        targets = [by_ndg.get(ndg) for ndg, _ in rows]
        # Two rows of one frame are two subjects, even with the same name.
        matched = {index for index in targets if index is not None}
        for position, (_, row) in enumerate(rows):
            name = _subject_name(row)
            if targets[position] is not None or not name:
                continue
            found = next((index for index, known in enumerate(self._subjects)
                          if index not in matched and _subject_name(known) == name), None)
            if found is not None:
                targets[position] = found
                matched.add(found)
        for (ndg, row), index in zip(rows, targets):
            # A subject first seen in this frame may be read on two of its rows.
            index = by_ndg.get(ndg) if index is None else index
            if index is None:
                by_ndg[ndg] = len(self._subjects)
                self._subjects.append(row)
            else:
                self._subjects[index] = _merge_rows(self._subjects[index], row)

    def to_record(self, corrections: Optional[Mapping[str, Optional[str]]] = None) -> PracticeRecord:
        # Each published row keeps its own field choices across later captures.
        fields = dict(self.fields)
        fields.update(self._credit.cells)
        rows = list(self._subjects) or [self._anonymous_subjects[slot] for slot in sorted(self._anonymous_subjects)]
        for slot, row in enumerate(rows[:_SUBJECT_SLOTS], start=1):
            for column, field in zip(_SUBJECT_COLUMNS, row):
                fields[f"{column}_{slot}"] = field
        if corrections and self.ndg is not None:
            # The operator wins over any extracted value, applied after the frame merge
            # so a later frame cannot undo it. Copy: never alias the accumulator.
            for key, value in corrections.items():
                if key not in CORRECTABLE_KEYS:
                    continue
                fields[key] = {
                    **fields[key],
                    "value": value,
                    "original_value": fields[key]["value"],
                    "corrected": True,
                }
        denominazione = fields["denominazione"]["value"]
        return PracticeRecord(
            ndg=self.ndg,
            denominazione=None if is_nullish(denominazione) else str(denominazione),
            fields=fields,
            source_pages=tuple(self.source_pages),
            frame_count=self.frame_count,
            practice_number=self.practice_number,
        )


class PracticeEngine:
    """Fold the contiguous capture prefix into stable, independently editable rows."""

    def __init__(self) -> None:
        self._groups: dict[Optional[str], _Group] = {}
        self._rows: dict[Optional[str], PracticeRecord] = {}
        self._last_ndg: Optional[str] = None
        self._flow = SelectedPracticeFlow()

    def confirmed_practice(self, context: int, opening: dict | None = None) -> str | None:
        return self._flow.confirmed_practice(context, opening)

    def context_closed(self, context: int) -> bool:
        return self._flow.context == context and self._flow.context_closed

    def awaiting_association(self) -> frozenset[int]:
        return self._flow.awaiting_association()

    def merge(self, frames: Iterable[dict], corrections: Corrections,
              *, excluded: set[int] | None = None) -> dict[int, str]:
        assigned_slots: dict[int, str] = {}
        touched: set[Optional[str]] = set()
        for frame in frames:
            if frame.get("_status") == "NOT_BPER":
                continue
            if frame.get("_practice_view"):
                for number, sequence, assigned in self._flow.accept(frame, frame.get("_capture_sequence", 0)):
                    assigned_slots[sequence] = number
                    key = f"pef:{number}"
                    if key not in self._groups:
                        self._groups[key] = _Group(None, number)
                    group = self._groups[key]
                    group.absorb(assigned, sequence)
                    group.ndg = normalize_ndg(_value_of(group.fields["ndg"]))
                    touched.add(key)
                if excluded is not None and self._flow.context_closed:
                    excluded.add(frame["_capture_sequence"])
                continue
            ndg = frame_ndg(frame)
            if ndg is not None:
                if None in self._groups:
                    prefix = self._groups.pop(None)
                    prefix.ndg = ndg
                    self._groups[ndg] = prefix
                    self._rows.pop(None, None)
                    touched.discard(None)
                self._last_ndg = ndg
            key = self._last_ndg
            if key not in self._groups:
                self._groups[key] = _Group(key)
            self._groups[key].absorb(frame)
            touched.add(key)
        for key in touched:
            self.refresh(key, corrections)
        return assigned_slots

    def refresh(self, key: Optional[str], corrections: Corrections) -> None:
        if key in self._groups:
            edits = corrections.get(key) if key is not None else None
            self._rows[key] = self._groups[key].to_record(edits)

    def records(self, *, exportable_only: bool = False) -> tuple[PracticeRecord, ...]:
        return tuple(self._rows[key] for key in self._groups
                     if not exportable_only or self._rows[key].ndg or has_content(self._rows[key]))


def consolidate_practice(
    number: str,
    readings: Sequence[Tuple[Tuple[str, int, int], Dict[str, Any]]],
    corrections: Mapping[str, Optional[str]],
) -> Optional[PracticeRecord]:
    """One PEF practice merged from the readings of every session that captured it (ADR 0056).

    `readings` come session by session in ordinal order, each session in the order its
    engine absorbed them. Each carries its acquisition rank (capture time or session
    start, session ordinal, sequence). Within a session pick_best() chooses each field,
    as in PracticeEngine; across sessions the session that read the field most recently
    wins, not the higher confidence, because the practice can change between sessions
    (final specification, point 4). Verified list readings of stato and fase follow the
    acquisition rank, subject rows merge per subject (ADR 0056) and credit cells
    only merge within the same credit (ADR 0056). With a single session the record
    equals that session's PracticeEngine row.
    """
    if not readings:
        return None
    group = _Group(None, number)
    sessions: dict[int, _Group] = {}
    latest: dict[tuple[int, str], ReadingRank] = {}
    for rank, row in readings:
        group.absorb(row, rank)
        ordinal = rank[1] if isinstance(rank, tuple) else 0
        session = sessions.setdefault(ordinal, _Group(None, number))
        session.absorb(row, rank)
        raw = row.get("fields") or {}
        for key in FIELD_KEYS:
            if key not in _SUBJECT_KEYS and key not in _CREDIT_KEYS and not is_nullish(safe_field(raw, key)["value"]):
                latest[ordinal, key] = max(latest.get((ordinal, key), rank), rank)
    if len(sessions) > 1:
        group._credit = _CreditRow.across_sessions(session._credit for session in sessions.values())
        for key in FIELD_KEYS:
            if key in _SUBJECT_KEYS or key in _CREDIT_KEYS or key in group._list_state_sequence:
                continue
            read = [(latest[ordinal, key], ordinal) for ordinal in sessions if (ordinal, key) in latest]
            if read:
                group.fields[key] = sessions[max(read)[1]].fields[key]
    group.ndg = normalize_ndg(_value_of(group.fields["ndg"]))
    return group.to_record(corrections)


def consolidate(
    results: Sequence[Dict[str, Any]],
    corrections: Optional[Corrections] = None,
) -> List[PracticeRecord]:
    """Group pipeline results into one record per practice.

    Live frames use the selected file number. In legacy archives NDG is the key.
    A legacy frame whose NDG was not read attaches to the most recent
    practice; frames arriving before any readable NDG wait in a buffer and join
    the first practice identified. A session that never reads an NDG yields a
    single record with ndg=None.

    `corrections` ({practice edit key: {schema_key: value}}) overrides the merged
    value of a field; the extracted one stays in `original_value`.
    """
    engine = PracticeEngine()
    engine.merge(results, corrections or {})
    return list(engine.records())
