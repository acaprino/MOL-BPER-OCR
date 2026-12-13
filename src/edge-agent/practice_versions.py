"""Versions of a PEF practice: numbered grabs, export versions, corrections and session decisions (ADR 0057).

One append-only ledger per practice lives in the encrypted recovery store under
practice/<number>/<index:06d>. This module is pure: it plans ledger events without
mutating anything, validates a stored ledger (fail closed: a damaged ledger refuses
to open rather than reuse a version number), folds corrections across sessions and
formats the Italian history, the Versioni sheet and the log lines. The extraction
client is its single writer.

Field values live only in the encrypted store, the history view and the workbook:
the log lines name practices, versions, field keys and counts, never a value, a
reason or an NDG.
"""

from __future__ import annotations

import hashlib
import json
import sys
import threading
from collections import defaultdict
from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, fields, replace
from datetime import datetime, timedelta, timezone
from typing import Any, Literal, Protocol, Union

import app_paths

_SRC_DIR = str(app_paths.src_dir())
if not app_paths.is_frozen() and _SRC_DIR not in sys.path:
    sys.path.insert(0, _SRC_DIR)

from extraction.fields import FIELD_KEYS

from operator_identity import NOT_RECORDED, clean_text, display_operator
from practice_consolidation import CORRECTABLE_KEYS, PracticeRecord

# ============================================================
# Constants
# ============================================================

LEDGER_PREFIX = "practice/"
KIND_COMPLETE = "completo"
# Partial versions (emergency CLI, GUI with a reason), written only between ADR 0057 and ADR 0058:
# a ledger keeps them, so they are still read, never written again.
KIND_EMERGENCY = "parziale-emergenza"
KIND_PARTIAL = "parziale"
OUTCOME_WRITTEN = "scritta"
OUTCOME_FAILED = "non riuscita"
OUTCOME_UNRECORDED = "esito non registrato"
OUTCOME_WRITING = "in scrittura"
# Same keyword as excel_export.PARTIAL_KEYWORD, which this module cannot import (openpyxl).
PARTIAL_KEYWORD = "PARZIALE"
CREATOR = "EdgeAgent"
MIGRATION_SNAPSHOT_FAILED = "[MIGRAZIONE] copia storica non riuscita"

_FORMAT_VERSION = 1
_EXPORT_KINDS = frozenset({KIND_COMPLETE, KIND_EMERGENCY, KIND_PARTIAL})
_OUTCOMES = frozenset({OUTCOME_WRITTEN, OUTCOME_FAILED})
_FINGERPRINT_PREFIX = "sha256:"
_EMPTY_VALUE = "(vuoto)"

# ============================================================
# Clock and dates
# ============================================================


def utc_text(moment: datetime) -> str:
    """The stored form of a time: YYYY-MM-DDTHH:MM:SS.ffffff+00:00."""
    return moment.astimezone(timezone.utc).isoformat(timespec="microseconds")


def parse_stamp(text: Any) -> datetime:
    """An ISO time with its offset, as UTC; ValueError when it is malformed or has no offset."""
    if not isinstance(text, str):
        raise ValueError("Data non valida.")
    moment = datetime.fromisoformat(text)
    if moment.utcoffset() is None:
        raise ValueError("Data senza fuso orario.")
    return moment.astimezone(timezone.utc)


class UtcClock:
    """Hybrid monotonic UTC stamps: max(now, last + 1 µs), so stored events never go back in time."""

    def __init__(self, now: Callable[[], datetime] | None = None) -> None:
        self._now = now or (lambda: datetime.now(timezone.utc))
        self._last: datetime | None = None
        self._lock = threading.Lock()

    def stamp(self) -> str:
        with self._lock:
            moment = self._now().astimezone(timezone.utc)
            if self._last is not None and moment <= self._last:
                moment = self._last + timedelta(microseconds=1)
            self._last = moment
            return utc_text(moment)

    def observe(self, stamp: str) -> None:
        """Take a stored stamp into account: the next stamp follows it."""
        moment = parse_stamp(stamp)
        with self._lock:
            if self._last is None or moment > self._last:
                self._last = moment


def local_text(moment: datetime) -> str:
    """Local date and time, e.g. 11/12/2026 09:14."""
    return f"{moment.astimezone():%d/%m/%Y %H:%M}"


def format_local(value: str | datetime | None) -> str:
    """Local date and time with its offset, e.g. 11/12/2026 16:02 (UTC+01:00); "non registrato" when absent."""
    if value is None:
        return NOT_RECORDED
    local = (parse_stamp(value) if isinstance(value, str) else value).astimezone()
    offset = local.utcoffset() or timedelta(0)
    minutes = abs(int(offset.total_seconds())) // 60
    sign = "-" if offset < timedelta(0) else "+"
    return f"{local:%d/%m/%Y %H:%M} (UTC{sign}{minutes // 60:02d}:{minutes % 60:02d})"


def clean_reason(text: str) -> str:
    """An operator's reason as recorded; ValueError when it is blank."""
    reason = clean_text(text)
    if not reason:
        raise ValueError("Indica il motivo.")
    return reason


def is_practice_number(number: Any) -> bool:
    return isinstance(number, str) and number.isascii() and number.isdigit()


def _checked_number(number: str) -> str:
    if not is_practice_number(number):
        raise ValueError("Numero pratica non valido.")
    return number


# ============================================================
# Sessions
# ============================================================


@dataclass(frozen=True)
class SessionRef:
    """A capture session as the operator knows it: its ordinal and local start."""

    job: str
    ordinal: int
    started: datetime
    operator: str | None = None
    account: str | None = None  # the Windows account that started the session

    @property
    def label(self) -> str:
        return f"Sessione {self.ordinal} · {local_text(self.started)}"

    @property
    def stamp(self) -> str:
        return utc_text(self.started)


@dataclass(frozen=True)
class PracticeSession:
    """One session's share of a practice."""

    ref: SessionRef
    ndg: str | None
    readings: int
    first_capture: str | None
    last_capture: str | None
    excluded_reason: str | None = None


# ============================================================
# Ledger events
# ============================================================


@dataclass(frozen=True, kw_only=True)
class GrabEvent:
    """Reading `sequence` of session `job` is grab g of the practice; `operator` captured it."""

    at: str
    operator: str | None
    g: int
    job: str
    sequence: int
    session: int
    page: str | None
    captured_at: str | None
    legacy: bool = False


@dataclass(frozen=True, kw_only=True)
class CorrectionEvent:
    """The operator corrected a field of the cross-session row, or restored its extracted value."""

    at: str
    operator: str | None
    job: str
    field: str
    old: str | None
    new: str | None
    restore: bool = False


# A decision as an export version seals it: (scope, time, session label, subject, decision, reason, operator).
SealedDecision = tuple[str, str | None, str, str, str, str | None, str | None]
# The decisions that make a practice complete without a successful reading: on its views and on its readings.
SEALED_SCOPES = ("vista", "lettura")


@dataclass(frozen=True, kw_only=True)
class ExportEvent:
    """A reserved export version, with the row and labels it writes."""

    at: str
    operator: str | None
    version: int
    export_kind: str
    file: str
    fingerprint: str
    identical_to: int | None
    previous: int | None
    changes: tuple[tuple[str, str | None, str | None], ...]
    row: Mapping[str, str | None]
    labels: Mapping[str, str]
    sessions: tuple[tuple[str, int, str], ...]
    grabs: tuple[int, ...]
    blockers: tuple[str, ...]
    # A unique id of this export and the identity of the archive that reserved it; None for
    # entries saved before they were recorded.
    export_id: str | None = None
    archive: str | None = None
    # The view and reading decisions recorded when the version was reserved, sealed in the chain
    # with it (ADR 0060); None for entries saved before they were sealed.
    decisions: tuple[SealedDecision, ...] | None = None


@dataclass(frozen=True, kw_only=True)
class OutcomeEvent:
    """Whether the file of a reserved version was written, with the SHA-256 of the written file."""

    at: str
    operator: str | None
    version: int
    status: str
    error: str | None
    sha256: str | None = None


@dataclass(frozen=True, kw_only=True)
class SessionExcludedEvent:
    """A session's readings no longer contribute to the practice."""

    at: str
    operator: str | None
    job: str
    reason: str


@dataclass(frozen=True, kw_only=True)
class SessionReadmittedEvent:
    """An excluded session contributes again."""

    at: str
    operator: str | None
    job: str
    reason: str


@dataclass(frozen=True, kw_only=True)
class RestoreEvent:
    """The archive was restored from a historical copy (--recovery-restore): later entries follow it."""

    at: str
    operator: str | None
    snapshot: str


@dataclass(frozen=True, kw_only=True)
class UnregisteredExportEvent:
    """A copy written while the archive could not record a version, recorded at the next start."""

    at: str
    operator: str | None
    file: str
    written_at: str
    sha256: str


Event = Union[GrabEvent, CorrectionEvent, ExportEvent, OutcomeEvent, SessionExcludedEvent, SessionReadmittedEvent,
              RestoreEvent, UnregisteredExportEvent]

_KINDS: dict[type, str] = {
    GrabEvent: "grab", CorrectionEvent: "correction", ExportEvent: "export", OutcomeEvent: "outcome",
    SessionExcludedEvent: "session_excluded", SessionReadmittedEvent: "session_readmitted", RestoreEvent: "restore",
    UnregisteredExportEvent: "unregistered_export",
}
_CLASSES = {kind: cls for cls, kind in _KINDS.items()}
_ENVELOPE = ("at", "operator")
# Dataclass field -> stored key, where they differ.
_STORED_NAMES = {"export_kind": "type"}


def ledger_key(number: str, index: int) -> str:
    return f"{LEDGER_PREFIX}{_checked_number(number)}/{index:06d}"


def parse_ledger_key(key: str) -> tuple[str, int]:
    """(practice number, index) of a ledger key; ValueError for any other key."""
    head, number, index = key.split("/") if key.count("/") == 2 else ("", "", "")
    if f"{head}/" != LEDGER_PREFIX or not is_practice_number(number) or len(index) != 6 or not index.isdigit():
        raise ValueError("Chiave del registro delle versioni non valida.")
    return number, int(index)


def entry_digest(data: bytes) -> str:
    """The digest the next ledger entry stores as `prev` (ADR 0057)."""
    return hashlib.sha256(data).hexdigest()


def encode_event(event: Event, prev: str | None = None) -> bytes:
    """The stored entry; `prev` is the digest of the previous entry ("" for the first one)."""
    payload: dict[str, Any] = {"v": _FORMAT_VERSION, "kind": _KINDS[type(event)]}
    for item in fields(event):
        payload[_STORED_NAMES.get(item.name, item.name)] = getattr(event, item.name)
    if prev is not None:
        payload["prev"] = prev
    return json.dumps(payload, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")


def _invalid(what: str) -> ValueError:
    return ValueError(f"Registro delle versioni non valido: {what}.")


def _integer(value: Any, minimum: int, what: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        raise _invalid(what)
    return value


def _optional_integer(value: Any, minimum: int, what: str) -> int | None:
    return None if value is None else _integer(value, minimum, what)


def _text(value: Any, what: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise _invalid(what)
    return value


def _optional_text(value: Any, what: str) -> str | None:
    return None if value is None else _text(value, what)


def _value(value: Any, what: str) -> str | None:
    if value is not None and not isinstance(value, str):
        raise _invalid(what)
    return value


def _stamp(value: Any, what: str) -> str:
    try:
        parse_stamp(value)
    except ValueError as exc:
        raise _invalid(what) from exc
    return value


def _optional_stamp(value: Any, what: str) -> str | None:
    return None if value is None else _stamp(value, what)


def _flag(value: Any, what: str) -> bool:
    if not isinstance(value, bool):
        raise _invalid(what)
    return value


def _items(value: Any, what: str) -> list[Any]:
    if not isinstance(value, list):
        raise _invalid(what)
    return value


def _field_key(value: Any) -> str:
    if value not in FIELD_KEYS:
        raise _invalid("campo sconosciuto")
    return value


def _change(value: Any) -> tuple[str, str | None, str | None]:
    if not isinstance(value, list) or len(value) != 3:
        raise _invalid("campo modificato")
    return _field_key(value[0]), _value(value[1], "valore"), _value(value[2], "valore")


def _session(value: Any) -> tuple[str, int, str]:
    if not isinstance(value, list) or len(value) != 3:
        raise _invalid("sessione")
    return _text(value[0], "sessione"), _integer(value[1], 1, "sessione"), _stamp(value[2], "avvio della sessione")


def _row(value: Any) -> dict[str, str | None]:
    if not isinstance(value, dict):
        raise _invalid("riga")
    return {_field_key(key): _value(item, "valore") for key, item in value.items()}


def _labels(value: Any) -> dict[str, str]:
    if not isinstance(value, dict):
        raise _invalid("intestazioni")
    return {_field_key(key): _text(item, "intestazione") for key, item in value.items()}


def _sealed_decision(value: Any) -> SealedDecision:
    if not isinstance(value, list) or len(value) != 7 or value[0] not in SEALED_SCOPES:
        raise _invalid("decisione della versione")
    scope, at, session, subject, decision, reason, operator = value
    return (scope, _optional_stamp(at, "data della decisione"), _text(session, "sessione della decisione"),
            _text(subject, "oggetto della decisione"), _text(decision, "decisione"),
            _optional_text(reason, "motivo della decisione"), _optional_text(operator, "operatore della decisione"))


def _sealed_decisions(value: Any) -> tuple[SealedDecision, ...] | None:
    return None if value is None else tuple(_sealed_decision(item) for item in _items(value, "decisioni"))


def _body(kind: str, payload: dict[str, Any]) -> dict[str, Any]:
    if kind == "grab":
        return dict(g=_integer(payload["g"], 1, "acquisizione"), job=_text(payload["job"], "sessione"),
                    sequence=_integer(payload["sequence"], 0, "cattura"),
                    session=_integer(payload["session"], 1, "sessione"),
                    page=_optional_text(payload["page"], "vista"),
                    captured_at=_optional_stamp(payload["captured_at"], "data di acquisizione"),
                    legacy=_flag(payload["legacy"], "acquisizione storica"))
    if kind == "correction":
        if payload["field"] not in CORRECTABLE_KEYS:
            raise _invalid("campo non correggibile")
        return dict(job=_text(payload["job"], "sessione"), field=payload["field"], old=_value(payload["old"], "valore"),
                    new=_value(payload["new"], "valore"), restore=_flag(payload["restore"], "ripristino"))
    if kind == "export":
        if payload["type"] not in _EXPORT_KINDS:
            raise _invalid("tipo di export")
        fingerprint = _text(payload["fingerprint"], "impronta")
        if not fingerprint.startswith(_FINGERPRINT_PREFIX):
            raise _invalid("impronta")
        return dict(version=_integer(payload["version"], 1, "versione"), export_kind=payload["type"],
                    file=_text(payload["file"], "file"), fingerprint=fingerprint,
                    identical_to=_optional_integer(payload["identical_to"], 1, "versione identica"),
                    previous=_optional_integer(payload["previous"], 1, "versione precedente"),
                    changes=tuple(_change(item) for item in _items(payload["changes"], "campi modificati")),
                    row=_row(payload["row"]), labels=_labels(payload["labels"]),
                    sessions=tuple(_session(item) for item in _items(payload["sessions"], "sessioni")),
                    grabs=tuple(_integer(item, 1, "acquisizione") for item in _items(payload["grabs"], "acquisizioni")),
                    blockers=tuple(_text(item, "blocco") for item in _items(payload["blockers"], "blocchi")),
                    export_id=_optional_text(payload.get("export_id"), "identificativo dell'export"),
                    archive=_optional_text(payload.get("archive"), "archivio"),
                    decisions=_sealed_decisions(payload.get("decisions")))
    if kind == "restore":
        return dict(snapshot=_text(payload["snapshot"], "copia ripristinata"))
    if kind == "unregistered_export":
        return dict(file=_text(payload["file"], "file"), written_at=_stamp(payload["written_at"], "data del file"),
                    sha256=_text(payload["sha256"], "impronta del file"))
    if kind == "outcome":
        if payload["status"] not in _OUTCOMES:
            raise _invalid("esito")
        return dict(version=_integer(payload["version"], 1, "versione"), status=payload["status"],
                    error=_optional_text(payload["error"], "errore"),
                    sha256=_optional_text(payload.get("sha256"), "impronta del file"))
    return dict(job=_text(payload["job"], "sessione"), reason=_text(payload["reason"], "motivo"))


# Keys added after the first stored format: an older entry without them still loads.
_OPTIONAL_KEYS = frozenset({"export_id", "archive", "sha256", "decisions"})


def decode_event(data: bytes) -> Event:
    """A stored event; ValueError for an unknown version or kind, a missing or extra key, or a wrong type."""
    try:
        payload = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise _invalid("evento illeggibile") from exc
    if not isinstance(payload, dict) or payload.get("v") != _FORMAT_VERSION:
        raise _invalid("versione del formato")
    cls = _CLASSES.get(payload.get("kind"))
    if cls is None:
        raise _invalid("tipo di evento")
    expected = {"v", "kind"} | {_STORED_NAMES.get(item.name, item.name) for item in fields(cls)}
    present = set(payload) - {"prev"}
    if not (expected - _OPTIONAL_KEYS) <= present <= expected or not isinstance(payload.get("prev", ""), str):
        raise _invalid("chiavi dell'evento")
    return cls(at=_stamp(payload["at"], "data"), operator=_optional_text(payload["operator"], "operatore"),
               **_body(payload["kind"], payload))


def _chain_link(data: bytes) -> str | None:
    """The `prev` digest an entry stores; None for an entry written before the chain."""
    prev = json.loads(data.decode("utf-8")).get("prev")
    return prev if isinstance(prev, str) else None


def _stored(event: Event, prev: str) -> tuple[Event, bytes]:
    """The event as load() reads it back, with its bytes; ValueError when load() would refuse it."""
    try:
        data = encode_event(event, prev)
    except (TypeError, ValueError) as exc:
        raise _invalid("evento non registrabile") from exc
    return decode_event(data), data


def _recorded(text: str | None) -> str | None:
    """Capture data copied from a stored frame: blank text reads as not recorded."""
    return text if text is not None and text.strip() else None


def _jobs_of(event: Event) -> set[str]:
    if isinstance(event, ExportEvent):
        return {job for job, _, _ in event.sessions}
    job = getattr(event, "job", None)
    return {job} if job is not None else set()


# ============================================================
# Ledger
# ============================================================


@dataclass(frozen=True, kw_only=True)
class GrabSlot:
    """A reading attributed to the practice that has no grab number yet."""

    job: str
    sequence: int
    session: int
    page: str | None
    captured_at: str | None
    operator: str | None
    legacy: bool = False


@dataclass(frozen=True)
class Planned:
    """Events to append from index `start`, with the store changes that persist them."""

    number: str
    start: int
    events: tuple[Event, ...]
    changes: dict[str, bytes]
    digest: str = ""  # of the last planned entry: the `prev` of the entry after them


class PracticeLedger:
    """The append-only history of one practice: plan, commit `Planned.changes`, then apply."""

    def __init__(self, number: str) -> None:
        self.number = _checked_number(number)
        self._events: list[Event] = []
        self._grabs: dict[tuple[str, int], GrabEvent] = {}
        self._exports: list[ExportEvent] = []
        self._outcomes: dict[int, OutcomeEvent] = {}
        self._excluded: dict[str, str] = {}
        self._corrections: list[tuple[int, CorrectionEvent]] = []
        self._digest = ""  # of the last stored entry

    @classmethod
    def load(cls, number: str, entries: Mapping[int, bytes], *, jobs: Collection[str] | None = None) -> PracticeLedger:
        """Rebuild a stored ledger, refusing any gap, unknown event or inconsistent number.

        `jobs` are the recovered sessions: an event of any other session is refused.
        Exclusions and readmissions of one session fold latest first.
        """
        ledger = cls(number)
        if sorted(entries) != list(range(len(entries))):
            raise _invalid("indici non contigui")
        chained = False
        for index in range(len(entries)):
            event = decode_event(entries[index])
            # Each entry names the digest of the one before it: an entry changed, removed or
            # put back out of order breaks the chain. Entries saved before the chain carry
            # none; once the chain starts, every later entry must continue it.
            link = _chain_link(entries[index])
            if link is None and chained:
                raise _invalid("catena del registro interrotta")
            if link is not None:
                if link != ledger._digest:
                    raise _invalid("catena del registro interrotta")
                chained = True
            ledger._digest = entry_digest(entries[index])
            if jobs is not None and not _jobs_of(event) <= set(jobs):
                raise _invalid("sessione sconosciuta")
            ledger._check(event, planning=False)
            ledger._append(event)
        return ledger

    def copy(self) -> PracticeLedger:
        """An independent ledger with the same events, to plan several steps of one commit."""
        clone = PracticeLedger(self.number)
        for event in self._events:
            clone._append(event)
        clone._digest = self._digest
        return clone

    # ------------------------------------------------------------ validation

    def _check(self, event: Event, *, planning: bool) -> None:
        if isinstance(event, GrabEvent):
            if event.g != len(self._grabs) + 1 or (event.job, event.sequence) in self._grabs:
                raise _invalid("numerazione delle acquisizioni")
        elif isinstance(event, CorrectionEvent):
            if event.field not in CORRECTABLE_KEYS:
                raise _invalid("campo non correggibile")
        elif isinstance(event, ExportEvent):
            version = len(self._exports) + 1
            if event.version != version or any(
                    reference is not None and reference >= version for reference in (event.identical_to, event.previous)):
                raise _invalid("numerazione delle versioni")
            if len(set(event.grabs)) != len(event.grabs) or any(g > len(self._grabs) for g in event.grabs):
                raise _invalid("acquisizioni dell'export")
        elif isinstance(event, OutcomeEvent):
            if not 1 <= event.version <= len(self._exports) or event.version in self._outcomes:
                raise _invalid("esito senza export")
        elif planning and isinstance(event, SessionExcludedEvent) and event.job in self._excluded:
            raise ValueError("La sessione è già esclusa dalla pratica.")
        elif planning and isinstance(event, SessionReadmittedEvent) and event.job not in self._excluded:
            raise ValueError("La sessione non è esclusa dalla pratica.")

    def _append(self, event: Event) -> None:
        index = len(self._events)
        self._events.append(event)
        if isinstance(event, GrabEvent):
            self._grabs[event.job, event.sequence] = event
        elif isinstance(event, CorrectionEvent):
            self._corrections.append((index, event))
        elif isinstance(event, ExportEvent):
            self._exports.append(event)
        elif isinstance(event, OutcomeEvent):
            self._outcomes[event.version] = event
        elif isinstance(event, SessionExcludedEvent):
            self._excluded[event.job] = event.reason
        elif isinstance(event, SessionReadmittedEvent):
            self._excluded.pop(event.job, None)

    def _planned(self, events: Sequence[Event]) -> Planned:
        """Check every event as load() will: a plan whose changes would not reopen raises before any commit."""
        stored = []
        digest = self._digest
        for event in events:
            item = _stored(event, digest)
            stored.append(item)
            digest = entry_digest(item[1])
        scratch = self.copy()
        for event, _ in stored:
            scratch._check(event, planning=True)
            scratch._append(event)
        start = self.next_index()
        changes = {ledger_key(self.number, start + offset): data for offset, (_, data) in enumerate(stored)}
        return Planned(self.number, start, tuple(event for event, _ in stored), changes, digest)

    # ------------------------------------------------------------ planning (never mutates)

    def plan_grabs(self, slots: Iterable[GrabSlot], *, at: str) -> Planned:
        """Number the slots not numbered yet, in (session ordinal, sequence) order.

        A blank view (an unrecognized page) or operator is saved as not recorded.
        """
        fresh: dict[tuple[str, int], GrabSlot] = {}
        for slot in sorted(slots, key=lambda item: (item.session, item.sequence, item.job)):
            key = slot.job, slot.sequence
            if key not in self._grabs and key not in fresh:
                fresh[key] = slot
        return self._planned([
            GrabEvent(at=at, operator=_recorded(slot.operator), g=len(self._grabs) + offset, job=slot.job,
                      sequence=slot.sequence, session=slot.session, page=_recorded(slot.page),
                      captured_at=slot.captured_at, legacy=slot.legacy)
            for offset, slot in enumerate(fresh.values(), start=1)
        ])

    def plan_correction(self, job: str, field: str, old: str | None, new: str | None, *, restore: bool = False,
                        at: str, operator: str | None) -> Planned:
        return self._planned([CorrectionEvent(at=at, operator=operator, job=job, field=field, old=old, new=new,
                                              restore=restore)])

    def plan_export(self, *, kind: str, file: str, row: Mapping[str, str | None], labels: Mapping[str, str],
                    fingerprint: str, sessions: Sequence[SessionRef], grabs: Iterable[int], blockers: Sequence[str],
                    at: str, operator: str | None, export_id: str | None = None,
                    archive: str | None = None, decisions: Iterable[DecisionEntry] | None = None) -> Planned:
        """Reserve the next version: changes compare with the last written version of any kind.

        `decisions` are the practice's history decisions at this moment: those on views and readings
        are sealed in the entry, so the version keeps saying what made it complete (ADR 0060).
        """
        if kind not in _EXPORT_KINDS:
            raise ValueError("Tipo di export non valido.")
        sealed = None if decisions is None else tuple(
            (entry.scope, entry.at, entry.session or NOT_RECORDED, entry.subject or NOT_RECORDED, entry.decision,
             entry.reason or None, entry.operator or None)
            for entry in decisions if entry.scope in SEALED_SCOPES)
        previous = self.last_written()
        return self._planned([ExportEvent(
            at=at, operator=operator, version=self.next_version(), export_kind=kind, file=file, fingerprint=fingerprint,
            identical_to=self.identical_version(fingerprint), previous=previous.version if previous else None,
            changes=field_changes(previous.row if previous else None, row), row=dict(row), labels=dict(labels),
            sessions=tuple((ref.job, ref.ordinal, ref.stamp) for ref in sessions), grabs=tuple(sorted(grabs)),
            blockers=tuple(blockers), export_id=export_id, archive=archive, decisions=sealed,
        )])

    def plan_outcome(self, version: int, *, status: str, error: str | None, at: str, operator: str | None,
                     sha256: str | None = None) -> Planned:
        if status not in _OUTCOMES:
            raise ValueError("Esito non valido.")
        return self._planned([OutcomeEvent(at=at, operator=operator, version=version, status=status, error=error,
                                           sha256=sha256)])

    def plan_session_exclusion(self, job: str, reason: str, *, at: str, operator: str | None) -> Planned:
        return self._planned([SessionExcludedEvent(at=at, operator=operator, job=job, reason=clean_reason(reason))])

    def plan_unregistered(self, file: str, written_at: str, sha256: str, *, at: str,
                          operator: str | None) -> Planned:
        """Record a copy written without a version; `operator` is who wrote it."""
        return self._planned([UnregisteredExportEvent(at=at, operator=operator, file=file, written_at=written_at,
                                                      sha256=sha256)])

    def plan_restore(self, snapshot: str, *, at: str, operator: str | None) -> Planned:
        return self._planned([RestoreEvent(at=at, operator=operator, snapshot=clean_text(snapshot))])

    def plan_session_readmission(self, job: str, reason: str, *, at: str, operator: str | None) -> Planned:
        return self._planned([SessionReadmittedEvent(at=at, operator=operator, job=job, reason=clean_reason(reason))])

    def apply(self, planned: Planned) -> None:
        """Append committed events; a plan made before another apply is refused."""
        if planned.number != self.number or planned.start != self.next_index():
            raise ValueError("Piano del registro non più valido.")
        for event in planned.events:
            self._append(event)
        if planned.events:
            self._digest = planned.digest

    # ------------------------------------------------------------ queries

    @property
    def events(self) -> tuple[Event, ...]:
        return tuple(self._events)

    def next_index(self) -> int:
        return len(self._events)

    def next_version(self) -> int:
        return len(self._exports) + 1

    def grab_number(self, job: str, sequence: int) -> int | None:
        event = self._grabs.get((job, sequence))
        return event.g if event is not None else None

    def grab_events(self) -> tuple[GrabEvent, ...]:
        return tuple(self._grabs.values())

    def export_events(self) -> tuple[ExportEvent, ...]:
        return tuple(self._exports)

    def outcome_of(self, version: int) -> OutcomeEvent | None:
        return self._outcomes.get(version)

    def last_written(self, kind: str | None = None) -> ExportEvent | None:
        """The latest version whose file was written, optionally of one kind."""
        for event in reversed(self._exports):
            outcome = self._outcomes.get(event.version)
            if outcome is not None and outcome.status == OUTCOME_WRITTEN and kind in (None, event.export_kind):
                return event
        return None

    def identical_version(self, fingerprint: str) -> int | None:
        """The latest written version with this content, if any."""
        for event in reversed(self._exports):
            outcome = self._outcomes.get(event.version)
            if event.fingerprint == fingerprint and outcome is not None and outcome.status == OUTCOME_WRITTEN:
                return event.version
        return None

    def excluded_sessions(self) -> dict[str, str]:
        """{job: reason} of the sessions excluded now: the latest decision per session wins."""
        return dict(self._excluded)

    def correction_events(self) -> tuple[tuple[int, CorrectionEvent], ...]:
        return tuple(self._corrections)


# ============================================================
# Corrections, row and fingerprint
# ============================================================


def effective_corrections(
    legacy: Sequence[tuple[int, Mapping[str, str | None]]],
    events: Sequence[tuple[int, CorrectionEvent]],
) -> dict[str, str | None]:
    """The operator's value per field: the latest correction wins, a restore removes it.

    `legacy` holds the corrections saved per session before the ledger, as (session
    ordinal, {field: value}): they carry no time, so they rank by ordinal, below every
    ledger event. Ledger events, as (index, event), rank by time, then by index.
    """
    latest: dict[str, tuple[tuple[int, int, str, int], str | None, bool]] = {}

    def consider(key: str, rank: tuple[int, int, str, int], value: str | None, restore: bool) -> None:
        if key not in latest or rank > latest[key][0]:
            latest[key] = rank, value, restore

    for ordinal, corrections in legacy:
        for key, value in corrections.items():
            consider(key, (0, ordinal, "", 0), value, False)
    for index, event in events:
        consider(event.field, (1, 0, utc_text(parse_stamp(event.at)), index), event.new, event.restore)
    return {key: value for key, (_, value, restore) in latest.items() if not restore}


def contradicted_corrections(
    events: Sequence[tuple[int, CorrectionEvent]],
    readings: Iterable[tuple[str, Mapping[str, Any]]],
) -> tuple[str, ...]:
    """Fields whose standing correction a later reading contradicts (final specification, point 4).

    `readings` are (acquisition stamp, fields of the reading). A correction stands when its
    latest ledger event is not a restore; a reading acquired after it that reads another
    non-empty value contradicts it. The correction still wins: the operator is told to check.
    """
    standing: dict[str, tuple[tuple[str, int], str | None, bool]] = {}
    for index, event in events:
        rank = (utc_text(parse_stamp(event.at)), index)
        if event.field not in standing or rank > standing[event.field][0]:
            standing[event.field] = rank, event.new, event.restore
    since = {key: (rank[0], " ".join((value or "").split()).casefold())
             for key, (rank, value, restore) in standing.items() if not restore}
    found: set[str] = set()
    for stamp, read in readings:
        moment = utc_text(parse_stamp(stamp))
        for key, (at, corrected) in since.items():
            value = (read.get(key) or {}).get("value") if isinstance(read.get(key), Mapping) else None
            text = " ".join(str(value).split()).casefold() if value is not None else ""
            if moment > at and text and text != corrected:
                found.add(key)
    return tuple(key for key in FIELD_KEYS if key in found)


def row_values(record: PracticeRecord) -> dict[str, str | None]:
    """The 45 values as the workbook writes them: text, or None for an empty cell."""
    values: dict[str, str | None] = {}
    for key in FIELD_KEYS:
        value = (record.fields.get(key) or {}).get("value")
        text = None if value is None else str(value)
        values[key] = text if text is not None and text.strip() else None
    return values


class ColumnLike(Protocol):
    @property
    def schema_key(self) -> str: ...

    @property
    def label(self) -> str: ...


def practice_fingerprint(columns: Sequence[ColumnLike], values: Mapping[str, str | None]) -> str:
    """sha256 of [[schema key, label, value], ...] in column order: same business data, same fingerprint."""
    canonical = [[column.schema_key, column.label, values.get(column.schema_key)] for column in columns]
    data = json.dumps(canonical, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return _FINGERPRINT_PREFIX + hashlib.sha256(data).hexdigest()


def field_changes(
    previous_row: Mapping[str, str | None] | None, row: Mapping[str, str | None],
) -> tuple[tuple[str, str | None, str | None], ...]:
    """(field, old, new) of every field that differs from the previous version; none for a first version."""
    if previous_row is None:
        return ()
    return tuple((key, previous_row.get(key), value) for key, value in row.items() if previous_row.get(key) != value)


def practice_file_name(number: str, version: int | None, *, at: datetime | None = None) -> str:
    """pratica-31_v3.xlsx, or pratica-31_non-registrata_<local time>.xlsx for an unregistered copy."""
    _checked_number(number)
    if version is None:
        moment = (at or datetime.now(timezone.utc)).astimezone()
        return f"pratica-{number}_non-registrata_{moment:%Y%m%d-%H%M%S}.xlsx"
    return f"pratica-{number}_v{_integer(version, 1, 'versione')}.xlsx"


# ============================================================
# Export status
# ============================================================


@dataclass(frozen=True)
class PracticeExportStatus:
    """What stands between a practice and its complete export, and what the next version would be."""

    number: str
    pending: int = 0
    unresolved: int = 0
    missing_views: tuple[str, ...] = ()
    identity_conflict: tuple[tuple[str, tuple[SessionRef, ...]], ...] = ()
    draft_sessions: tuple[SessionRef, ...] = ()
    store_problem: bool = False
    catalog_missing: bool = False
    next_version: int = 1
    file_name: str = ""
    identical_to: int | None = None
    exported: bool = False
    declared_unavailable: tuple[str, ...] = ()
    excluded_sessions: tuple[tuple[SessionRef, str], ...] = ()
    # Labels of corrected fields that a later reading reads differently (not a blocker).
    contradicted: tuple[str, ...] = ()

    @property
    def complete(self) -> bool:
        return not self.blocker_lines()

    @property
    def complete_but_unrecordable(self) -> bool:
        """Complete except that the store cannot record a version: only an unregistered copy can leave."""
        return self.store_problem and replace(self, store_problem=False).complete

    def blocker_lines(self, *, identifiers: bool = True) -> tuple[str, ...]:
        """Italian reasons the complete export is refused; without identifiers no NDG is named."""
        lines: list[str] = []
        if self.pending:
            lines.append(f"Letture in sospeso: {self.pending}. Attendi la fine dell'elaborazione.")
        if self.unresolved:
            lines.append(f"Letture da verificare: {self.unresolved}. Risolvile nella Coda di Cattura.")
        if self.missing_views:
            lines.append(f"Viste obbligatorie da acquisire: {', '.join(self.missing_views)}.")
        if self.catalog_missing:
            lines.append("Catalogo delle viste non disponibile: impossibile verificare le viste obbligatorie.")
        if self.identity_conflict:
            if identifiers:
                parts = ", ".join(f"{ndg} ({', '.join(ref.label for ref in refs)})"
                                  for ndg, refs in self.identity_conflict)
                lines.append(f"NDG diversi per la stessa pratica: {parts}. Escludi la sessione errata.")
            else:
                labels = ", ".join(ref.label for _, refs in self.identity_conflict for ref in refs)
                lines.append(f"NDG diversi per la stessa pratica nelle sessioni: {labels}. Escludi la sessione errata.")
        lines.extend(f"Modifica non confermata nella {ref.label}." for ref in self.draft_sessions)
        if self.store_problem:
            lines.append("Archivio di recupero non scrivibile: la versione non può essere registrata.")
        return tuple(lines)

    def info_lines(self) -> tuple[str, ...]:
        """Italian notes that do not block the export."""
        lines = []
        if self.declared_unavailable:
            lines.append(f"Viste dichiarate non disponibili: {', '.join(self.declared_unavailable)} (motivo registrato)")
        if self.contradicted:
            lines.append(f"Letture successive diverse dalla correzione dell'operatore: {', '.join(self.contradicted)}."
                         " Verifica i valori.")
        return tuple(lines)


# ============================================================
# History
# ============================================================

_IN_FLIGHT_STATES = frozenset({"queued", "preparing", "reading", "retrying", "saving", "waiting", "failed_waiting",
                               "storage_error"})
_GRAB_OUTCOMES = {
    "done": "inclusa", "uncertain": "inclusa",
    "incomplete": "da rivedere", "unassigned": "da rivedere", "conflict": "da rivedere",
    "note_conflict": "cifre della nota da verificare",
    "failed": "non riuscita", "timed_out": "non riuscita",
    "excluded": "esclusa dall'operatore", "replaced": "sostituita", "accepted": "inclusa, accettata incompleta",
}
_VIEW_DECISIONS = {"skip": "Vista non disponibile", "restore": "Vista ripristinata", "reopen": "Vista da riacquisire"}


def grab_outcome(state: str | None, *, number: str, owner: str | None = None, session_excluded: bool = False) -> str:
    """Italian outcome of a grab of practice `number`, from its queue state and current owner."""
    if session_excluded:
        return "sessione esclusa"
    if owner is not None and owner != number:
        return f"attribuita alla pratica {owner}"
    if state in _IN_FLIGHT_STATES:
        return "in elaborazione"
    return _GRAB_OUTCOMES.get(state or "", NOT_RECORDED)


@dataclass(frozen=True, kw_only=True)
class ViewDecision:
    """A navigation decision on one view of the practice."""

    at: str | None
    job: str
    page: str
    action: Literal["skip", "restore", "reopen"]
    reason: str | None
    operator: str | None


@dataclass(frozen=True, kw_only=True)
class ReadingExclusion:
    """A reading of the practice the operator excluded from review."""

    at: str | None
    job: str
    sequence: int
    reason: str
    operator: str | None
    # True for an incomplete reading accepted as it is, False for an excluded one.
    accepted: bool = False


@dataclass(frozen=True, kw_only=True)
class ExportEntry:
    version: int
    at: str
    kind: str
    file: str
    outcome: str
    error: str | None
    identical_to: int | None
    previous: int | None
    changes: tuple[tuple[str, str | None, str | None], ...]
    labels: Mapping[str, str]
    sessions: tuple[SessionRef, ...]
    grabs: tuple[int, ...]
    blockers: tuple[str, ...]
    fingerprint: str
    operator: str | None
    export_id: str | None = None
    archive: str | None = None
    sha256: str | None = None
    # The decisions sealed with the version; None for a version reserved before they were sealed.
    decisions: tuple[DecisionEntry, ...] | None = None


@dataclass(frozen=True, kw_only=True)
class GrabEntry:
    g: int
    captured_at: str | None
    session: str
    sequence: int
    page: str | None
    outcome: str
    exports: tuple[int, ...]
    operator: str | None
    legacy: bool


@dataclass(frozen=True, kw_only=True)
class CorrectionEntry:
    at: str
    session: str
    field: str
    old: str | None
    new: str | None
    restore: bool
    operator: str | None


@dataclass(frozen=True, kw_only=True)
class DecisionEntry:
    at: str | None
    session: str
    subject: str
    decision: str
    reason: str | None
    operator: str | None
    scope: Literal["vista", "lettura", "sessione", "archivio"]


@dataclass(frozen=True, kw_only=True)
class SessionEntry:
    session: str
    started: str
    operator: str | None
    account: str | None
    first_capture: str | None
    last_capture: str | None
    excluded_reason: str | None


@dataclass(frozen=True)
class PracticeHistory:
    number: str
    exports: tuple[ExportEntry, ...]
    grabs: tuple[GrabEntry, ...]
    corrections: tuple[CorrectionEntry, ...]
    decisions: tuple[DecisionEntry, ...]
    sessions: tuple[SessionEntry, ...]


def _moment(stamp: str | None) -> datetime:
    return parse_stamp(stamp) if stamp is not None else datetime.min.replace(tzinfo=timezone.utc)


def build_history(
    ledger: PracticeLedger,
    sessions: Sequence[PracticeSession],
    *,
    grab_outcomes: Mapping[tuple[str, int], str] | None = None,
    view_decisions: Sequence[ViewDecision] = (),
    reading_exclusions: Sequence[ReadingExclusion] = (),
) -> PracticeHistory:
    """The read-only history of a practice: its ledger plus the decisions kept per session.

    `grab_outcomes` holds the grab_outcome() label of each (job, sequence); a grab
    without one reads "non registrato".
    """
    refs = {session.ref.job: session.ref for session in sessions}

    def label(job: str) -> str:
        return refs[job].label if job in refs else NOT_RECORDED

    included: dict[int, list[int]] = defaultdict(list)
    exports = []
    for event in ledger.export_events():
        for g in event.grabs:
            included[g].append(event.version)
        outcome = ledger.outcome_of(event.version)
        exports.append(ExportEntry(
            version=event.version, at=event.at, kind=event.export_kind, file=event.file,
            outcome=outcome.status if outcome is not None else OUTCOME_UNRECORDED,
            error=outcome.error if outcome is not None else None, identical_to=event.identical_to,
            previous=event.previous, changes=event.changes, labels=event.labels,
            sessions=tuple(SessionRef(job, ordinal, parse_stamp(started), refs[job].operator if job in refs else None)
                           for job, ordinal, started in event.sessions),
            grabs=event.grabs, blockers=event.blockers, fingerprint=event.fingerprint, operator=event.operator,
            export_id=event.export_id, archive=event.archive, sha256=outcome.sha256 if outcome is not None else None,
            decisions=None if event.decisions is None else tuple(
                DecisionEntry(at=at, session=session, subject=subject, decision=decision, reason=reason,
                              operator=operator, scope=scope)
                for scope, at, session, subject, decision, reason, operator in event.decisions),
        ))
    outcomes = grab_outcomes or {}
    grabs = tuple(GrabEntry(
        g=event.g, captured_at=event.captured_at,
        session=refs[event.job].label if event.job in refs else f"Sessione {event.session}",
        sequence=event.sequence, page=event.page, outcome=outcomes.get((event.job, event.sequence), NOT_RECORDED),
        exports=tuple(included[event.g]), operator=event.operator, legacy=event.legacy,
    ) for event in ledger.grab_events())
    corrections = tuple(CorrectionEntry(
        at=event.at, session=label(event.job), field=event.field, old=event.old, new=event.new,
        restore=event.restore, operator=event.operator,
    ) for _, event in ledger.correction_events())
    decisions = [DecisionEntry(at=decision.at, session=label(decision.job), subject=decision.page,
                               decision=_VIEW_DECISIONS[decision.action], reason=decision.reason,
                               operator=decision.operator, scope="vista") for decision in view_decisions]
    for exclusion in reading_exclusions:
        g = ledger.grab_number(exclusion.job, exclusion.sequence)
        decisions.append(DecisionEntry(
            at=exclusion.at, session=label(exclusion.job),
            subject=f"Acquisizione g{g}" if g is not None else f"Cattura {exclusion.sequence + 1}",
            decision="Lettura incompleta accettata" if exclusion.accepted else "Lettura esclusa",
            reason=exclusion.reason, operator=exclusion.operator, scope="lettura"))
    for event in ledger.events:
        if isinstance(event, (SessionExcludedEvent, SessionReadmittedEvent)):
            excluded = isinstance(event, SessionExcludedEvent)
            decisions.append(DecisionEntry(
                at=event.at, session=label(event.job), subject=label(event.job),
                decision="Sessione esclusa dalla pratica" if excluded else "Sessione riammessa",
                reason=event.reason, operator=event.operator, scope="sessione"))
        elif isinstance(event, UnregisteredExportEvent):
            decisions.append(DecisionEntry(
                at=event.written_at, session="—", subject=event.file,
                decision="Copia scritta senza versione, registrata al riavvio", reason=None,
                operator=event.operator, scope="archivio"))
        elif isinstance(event, RestoreEvent):
            decisions.append(DecisionEntry(
                at=event.at, session="—", subject="Archivio delle sessioni",
                decision=f"Archivio ripristinato dalla copia {event.snapshot}", reason=None,
                operator=event.operator, scope="archivio"))
    decisions.sort(key=lambda entry: _moment(entry.at))
    session_entries = tuple(SessionEntry(
        session=session.ref.label, started=session.ref.stamp, operator=session.ref.operator,
        account=session.ref.account,
        first_capture=session.first_capture, last_capture=session.last_capture,
        excluded_reason=session.excluded_reason,
    ) for session in sorted(sessions, key=lambda item: item.ref.ordinal))
    return PracticeHistory(ledger.number, tuple(exports), grabs, corrections, tuple(decisions), session_entries)


# ============================================================
# Versioni sheet and history tables (pre-formatted Italian rows)
# ============================================================


@dataclass(frozen=True)
class SheetSection:
    title: str
    header: tuple[str, ...]
    rows: tuple[tuple[str, ...], ...]


@dataclass(frozen=True)
class WorkbookProperties:
    title: str
    identifier: str
    version: str
    revision: str
    subject: str
    creator: str
    last_modified_by: str
    description: str
    keywords: str | None
    category: str | None = None  # "export <id> · archivio <identity>"


@dataclass(frozen=True)
class VersionSheet:
    """The "Versioni" sheet of one export version and the workbook's document properties."""

    sections: tuple[SheetSection, ...]
    properties: WorkbookProperties


_EXPORT_HEADER = ("Versione", "Data", "Tipo", "File", "Esito", "Identica a", "Campi modificati", "Sessioni",
                  "Operatore", "ID export")
_CHANGES_HEADER = ("Versione", "Campo", "Valore precedente", "Nuovo valore")
_GRABS_HEADER = ("Acquisizione", "Data acquisizione", "Sessione", "Cattura", "Vista", "Esito", "Operatore")
_CORRECTIONS_HEADER = ("Data", "Sessione", "Campo", "Valore precedente", "Nuovo valore", "Operatore")
_VIEW_DECISIONS_HEADER = ("Data", "Sessione", "Vista", "Decisione", "Motivo", "Operatore")
_READING_DECISIONS_HEADER = ("Data", "Sessione", "Lettura", "Decisione", "Motivo", "Operatore")
_DECISIONS_HEADER = ("Data", "Sessione", "Oggetto", "Decisione", "Motivo", "Operatore")
_SESSIONS_HEADER = ("Sessione", "Avvio", "Operatore", "Prima acquisizione", "Ultima acquisizione", "Stato")


def _cell(value: str | None) -> str:
    return _EMPTY_VALUE if value is None else value


def _export_outcome(entry: ExportEntry) -> str:
    return f"{entry.outcome} ({entry.error})" if entry.outcome == OUTCOME_FAILED and entry.error else entry.outcome


def _changed_labels(entry: ExportEntry) -> str:
    if entry.previous is None:
        return "prima versione"
    return ", ".join(entry.labels.get(key, key) for key, _, _ in entry.changes) or "nessuno"


def _session_labels(entry: ExportEntry) -> str:
    return ", ".join(ref.label for ref in sorted(entry.sessions, key=lambda ref: ref.ordinal))


def _export_row(entry: ExportEntry, outcome: str) -> tuple[str, ...]:
    return (f"v{entry.version}", format_local(entry.at), entry.kind, entry.file, outcome,
            f"v{entry.identical_to}" if entry.identical_to is not None else "", _changed_labels(entry),
            _session_labels(entry), display_operator(entry.operator), entry.export_id or NOT_RECORDED)


def _change_rows(entries: Iterable[ExportEntry]) -> tuple[tuple[str, ...], ...]:
    return tuple((f"v{entry.version}", entry.labels.get(key, key), _cell(old), _cell(new))
                 for entry in entries for key, old, new in entry.changes)


def _grab_row(entry: GrabEntry) -> tuple[str, ...]:
    return (f"g{entry.g}", format_local(entry.captured_at), entry.session, str(entry.sequence + 1),
            entry.page or NOT_RECORDED, entry.outcome, display_operator(entry.operator))


def _correction_row(entry: CorrectionEntry, labels: Mapping[str, str]) -> tuple[str, ...]:
    new = f"{_cell(entry.new)} (valore estratto ripristinato)" if entry.restore else _cell(entry.new)
    return (format_local(entry.at), entry.session, labels.get(entry.field, entry.field), _cell(entry.old), new,
            display_operator(entry.operator))


def _decision_row(entry: DecisionEntry) -> tuple[str, ...]:
    return (format_local(entry.at), entry.session, entry.subject, entry.decision, entry.reason or "",
            display_operator(entry.operator))


def _session_row(entry: SessionEntry) -> tuple[str, ...]:
    state = f"esclusa: {entry.excluded_reason}" if entry.excluded_reason else "inclusa"
    return (entry.session, format_local(entry.started), display_operator(entry.operator),
            format_local(entry.first_capture), format_local(entry.last_capture), state)


def _from_date(preposition: str, text: str) -> str:
    """dal 09/12/2026, but dall'11/12/2026 and dall'08/12/2026 (undici, otto)."""
    return f"{preposition}ll'{text}" if text[:2] in ("08", "11") else f"{preposition}l {text}"


def _description(entry: ExportEntry, grabs: Sequence[GrabEntry]) -> str:
    text = "Sessioni " + ", ".join(str(ref.ordinal) for ref in sorted(entry.sessions, key=lambda ref: ref.ordinal))
    captured = sorted(parse_stamp(grab.captured_at) for grab in grabs if grab.captured_at is not None)
    if captured:
        text += (f" · acquisizioni {_from_date('da', local_text(captured[0]))}"
                 f" {_from_date('a', local_text(captured[-1]))}")
    return text


def version_sheet(history: PracticeHistory, version: int) -> VersionSheet:
    """The Versioni sheet of a reserved version, written with its file: that version reads "in scrittura"."""
    entry = next((item for item in history.exports if item.version == version), None)
    if entry is None:
        raise ValueError(f"Versione {version} non riservata per la pratica {history.number}.")
    moment = parse_stamp(entry.at)
    exports = [item for item in history.exports if item.version <= version]
    grabs = [grab for grab in history.grabs if grab.g in entry.grabs]
    # The decisions sealed with the version; a version reserved before the seal reads the history up to it.
    decisions = entry.decisions if entry.decisions is not None else tuple(
        item for item in history.decisions if item.scope in SEALED_SCOPES and _moment(item.at) <= moment)
    sections = (
        SheetSection("Versioni export", _EXPORT_HEADER, tuple(
            _export_row(item, OUTCOME_WRITING if item.version == version else _export_outcome(item))
            for item in exports)),
        SheetSection("Campi modificati", _CHANGES_HEADER, _change_rows(exports)),
        SheetSection("Acquisizioni incluse", _GRABS_HEADER, tuple(_grab_row(grab) for grab in grabs)),
        SheetSection("Decisioni sulle viste", _VIEW_DECISIONS_HEADER, tuple(
            _decision_row(item) for item in decisions if item.scope == "vista")),
        SheetSection("Decisioni sulle letture", _READING_DECISIONS_HEADER, tuple(
            _decision_row(item) for item in decisions if item.scope == "lettura")),
        SheetSection("Sessioni", _SESSIONS_HEADER, tuple(_session_row(item) for item in history.sessions)),
    )
    partial = entry.kind != KIND_COMPLETE
    properties = WorkbookProperties(
        title=f"Pratica {history.number} · versione {version}", identifier=f"pef:{history.number}:v{version}",
        version=str(version), revision=str(version), subject=entry.kind, creator=CREATOR,
        last_modified_by=display_operator(entry.operator), description=_description(entry, grabs),
        keywords=PARTIAL_KEYWORD if partial else None,
        category=(f"export {entry.export_id} · archivio {entry.archive}"
                  if entry.export_id is not None and entry.archive is not None else None),
    )
    return VersionSheet(sections, properties)


def history_sections(history: PracticeHistory) -> tuple[SheetSection, ...]:
    """The tabs of the Storico versioni view: Export, Acquisizioni, Correzioni, Decisioni ed esclusioni, Sessioni."""
    labels: dict[str, str] = {}
    for entry in history.exports:
        labels.update(entry.labels)
    return (
        SheetSection("Export", (*_EXPORT_HEADER, "SHA-256 del file"), tuple(
            (*_export_row(entry, _export_outcome(entry)), entry.sha256 or "") for entry in history.exports)),
        SheetSection("Acquisizioni", (*_GRABS_HEADER[:-1], "Export", _GRABS_HEADER[-1]), tuple(
            (*_grab_row(grab)[:-1], ", ".join(f"v{version}" for version in grab.exports), _grab_row(grab)[-1])
            for grab in history.grabs)),
        SheetSection("Correzioni", _CORRECTIONS_HEADER, tuple(_correction_row(entry, labels)
                                                              for entry in history.corrections)),
        SheetSection("Decisioni ed esclusioni", _DECISIONS_HEADER, tuple(_decision_row(entry)
                                                                         for entry in history.decisions)),
        SheetSection("Sessioni", (*_SESSIONS_HEADER[:3], "Utente Windows", *_SESSIONS_HEADER[3:]), tuple(
            (*_session_row(entry)[:3], display_operator(entry.account), *_session_row(entry)[3:])
            for entry in history.sessions)),
    )


# ============================================================
# Log lines (edge-agent.log: no values, reasons or NDG)
# ============================================================


def operator_log_line(name: str) -> str:
    return f"[OPERATORE] {name}"


def grab_log_line(number: str, event: GrabEvent) -> str:
    return (f"[ACQUISIZIONE] pratica {number} g{event.g} · Sessione {event.session} seq {event.sequence}"
            f" · vista {event.page or NOT_RECORDED} · operatore {display_operator(event.operator)}")


def reservation_log_line(number: str, event: ExportEvent) -> str:
    changed = ", ".join(key for key, _, _ in event.changes) or ("nessuno" if event.previous else "prima versione")
    identical = f" · identica alla v{event.identical_to}" if event.identical_to is not None else ""
    fingerprint = event.fingerprint[:len(_FINGERPRINT_PREFIX) + 12]
    return (f"[VERSIONE] pratica {number} v{event.version} riservata · {event.export_kind} · {event.file}"
            f" · acquisizioni {len(event.grabs)} · campi modificati: {changed}{identical} · impronta {fingerprint}"
            f" · operatore {display_operator(event.operator)}")


def outcome_log_line(number: str, event: OutcomeEvent) -> str:
    error = f" ({event.error})" if event.error else ""
    return f"[VERSIONE] pratica {number} v{event.version} {event.status}{error}"


def correction_log_line(number: str, event: CorrectionEvent) -> str:
    return (f"[CORREZIONE] pratica {number} · campo {event.field} · ripristino={'sì' if event.restore else 'no'}"
            f" · operatore {display_operator(event.operator)}")


def exclusion_log_line(number: str, event: SessionExcludedEvent, session: SessionRef) -> str:
    return (f"[ESCLUSIONE] pratica {number} · Sessione {session.ordinal} esclusa"
            f" · operatore {display_operator(event.operator)}")


def restore_log_line(number: str, event: RestoreEvent) -> str:
    return f"[RIPRISTINO] pratica {number} · copia {event.snapshot} · operatore {display_operator(event.operator)}"


def readmission_log_line(number: str, event: SessionReadmittedEvent, session: SessionRef) -> str:
    return (f"[RIAMMISSIONE] pratica {number} · Sessione {session.ordinal} riammessa"
            f" · operatore {display_operator(event.operator)}")


def migration_log_line(sessions: int, practices: int, grabs: int) -> str:
    return f"[MIGRAZIONE] {sessions} sessioni · {practices} pratiche · {grabs} acquisizioni numerate"
