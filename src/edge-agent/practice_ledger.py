"""Append-only, hash-chained ledger of each PEF practice (ADR 0056).

Every entry is its own record `ledger/<practice>/<position>` in the encrypted recovery store,
inserted with a statement that refuses to replace an existing key. Each entry carries the
SHA-256 of the previous one, so a removed or edited entry breaks the chain at load.

Stdlib only. The client owns the instance and serializes writes with its writer lock.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from datetime import datetime, timezone
import hashlib
import json
import threading
from typing import Any

from operator_identity import Operator

PREFIX = "ledger"

ACQUISITION = "acquisizione"
CORRECTION = "correzione"
VIEW_UNAVAILABLE = "vista_non_disponibile"
SESSION_EXCLUDED = "sessione_esclusa"
SESSION_READMITTED = "sessione_riammessa"
RESTORE = "ripristino"
EXPORT_STARTED = "export_avviato"
EXPORT_CONFIRMED = "export_confermato"
EXPORT_FAILED = "export_fallito"
EXPORT_UNREGISTERED = "export_non_registrato"
KINDS = frozenset({
    ACQUISITION, CORRECTION, VIEW_UNAVAILABLE, SESSION_EXCLUDED, SESSION_READMITTED, RESTORE,
    EXPORT_STARTED, EXPORT_CONFIRMED, EXPORT_FAILED, EXPORT_UNREGISTERED,
})

# Export kinds recorded in EXPORT_STARTED.
COMPLETE = "completo"
PARTIAL = "parziale"
EMERGENCY = "emergenza"


class LedgerError(ValueError):
    """The ledger in the archive is not a valid chain."""


def is_practice_number(value: object) -> bool:
    return isinstance(value, str) and value.isascii() and value.isdigit() and 0 < len(value) <= 32


def entry_key(practice: str, position: int) -> str:
    return f"{PREFIX}/{practice}/{position:08d}"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


@dataclass(frozen=True)
class LedgerEntry:
    practice: str
    position: int
    kind: str
    at: str
    operator: str
    windows_user: str
    data: Mapping[str, Any]
    digest: str


@dataclass(frozen=True)
class ExportVersion:
    """One numbered export (vN) as the ledger tells it."""

    version: int
    export_id: str
    kind: str
    at: str
    operator: str
    windows_user: str
    file_name: str
    reason: str | None
    sessions: tuple[str, ...]
    acquisitions: tuple[int, ...]
    values: Mapping[str, Any]
    archive: str
    outcome: str  # confermato, fallito, esito ignoto
    sha256: str | None = None

    @property
    def partial(self) -> bool:
        return self.kind != COMPLETE

    @property
    def written(self) -> bool:
        """The file may exist: confirmed or unknown outcome. A failed version wrote nothing."""
        return self.outcome != "fallito"


def _canonical(value: object) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


@dataclass
class _Chain:
    entries: list[LedgerEntry] = field(default_factory=list)

    @property
    def head(self) -> str:
        return self.entries[-1].digest if self.entries else ""


class PracticeLedger:
    """In-memory index of every practice chain; `insert` persists one new record or raises."""

    def __init__(self, insert: Callable[[str, bytes], None] | None = None) -> None:
        self._insert = insert
        self._chains: dict[str, _Chain] = {}
        self._raw: dict[str, dict[int, bytes]] = {}
        self._acquisitions: dict[tuple[str, str, int], int] = {}
        self._lock = threading.RLock()

    # ------------------------------------------------------------------ loading

    def load(self, key: str, payload: bytes) -> None:
        """Collect one stored record; `finish_loading()` verifies the chains."""
        parts = key.split("/")
        if len(parts) != 3 or parts[0] != PREFIX or not is_practice_number(parts[1]) or not parts[2].isdigit():
            raise LedgerError("Chiave del registro non valida.")
        self._raw.setdefault(parts[1], {})[int(parts[2])] = payload

    def finish_loading(self) -> None:
        with self._lock:
            for practice, records in self._raw.items():
                chain = _Chain()
                if sorted(records) != list(range(1, len(records) + 1)):
                    raise LedgerError(f"Registro della pratica {practice} incompleto.")
                for position in range(1, len(records) + 1):
                    chain.entries.append(self._decode(practice, position, records[position], chain.head))
                self._chains[practice] = chain
                for entry in chain.entries:
                    self._index(entry)
            self._raw.clear()

    @staticmethod
    def _decode(practice: str, position: int, payload: bytes, previous: str) -> LedgerEntry:
        try:
            body = json.loads(payload)
        except ValueError as exc:
            raise LedgerError(f"Voce del registro {practice}/{position} illeggibile.") from exc
        if (not isinstance(body, dict) or body.get("practice") != practice or body.get("position") != position
                or body.get("previous") != previous or body.get("kind") not in KINDS
                or not isinstance(body.get("data"), dict)):
            raise LedgerError(f"Catena del registro della pratica {practice} interrotta alla voce {position}.")
        return LedgerEntry(practice, position, body["kind"], str(body.get("at", "")),
                           str(body.get("operator") or ""), str(body.get("windows_user") or ""),
                           body["data"], hashlib.sha256(payload).hexdigest())

    def _index(self, entry: LedgerEntry) -> None:
        if entry.kind == ACQUISITION:
            data = entry.data
            self._acquisitions[entry.practice, str(data["session"]), int(data["sequence"])] = int(data["g"])

    # ------------------------------------------------------------------ writing

    def append(self, practice: str, kind: str, operator: Operator | None, data: Mapping[str, Any]) -> LedgerEntry:
        """Insert the next entry of the chain; nothing changes in memory when the store refuses it."""
        if not is_practice_number(practice):
            raise ValueError("Numero pratica non valido.")
        if kind not in KINDS:
            raise ValueError(f"Tipo di voce sconosciuto: {kind}")
        with self._lock:
            chain = self._chains.get(practice) or _Chain()
            position = len(chain.entries) + 1
            body = {
                "practice": practice, "position": position, "previous": chain.head, "kind": kind,
                "at": utc_now(), "operator": operator.name if operator else "",
                "windows_user": operator.windows_user if operator else "", "data": dict(data),
            }
            payload = _canonical(body)
            if self._insert is not None:
                self._insert(entry_key(practice, position), payload)
            entry = self._decode(practice, position, payload, chain.head)
            chain.entries.append(entry)
            self._chains[practice] = chain
            self._index(entry)
            return entry

    def record_acquisition(self, practice: str, session: str, session_label: str, sequence: int, page: str,
                           operator: Operator | None, *, reconciled: bool = False) -> int | None:
        """Number a reading of the practice once (gN); a reading already numbered keeps its number."""
        with self._lock:
            known = self._acquisitions.get((practice, session, sequence))
            if known is not None:
                return None
            g = self.next_acquisition(practice)
            data = {"g": g, "session": session, "session_label": session_label, "sequence": sequence, "page": page}
            if reconciled:
                data["riconciliata"] = True
            self.append(practice, ACQUISITION, operator, data)
            return g

    # ------------------------------------------------------------------ reading

    def practices(self) -> tuple[str, ...]:
        with self._lock:
            return tuple(sorted(self._chains, key=lambda number: (len(number), number)))

    def entries(self, practice: str) -> tuple[LedgerEntry, ...]:
        with self._lock:
            chain = self._chains.get(practice)
            return tuple(chain.entries) if chain else ()

    def acquisition_number(self, practice: str, session: str, sequence: int) -> int | None:
        with self._lock:
            return self._acquisitions.get((practice, session, sequence))

    def acquisitions(self, practice: str, sessions: Iterable[str]) -> tuple[int, ...]:
        wanted = set(sessions)
        with self._lock:
            return tuple(sorted(g for (number, session, _), g in self._acquisitions.items()
                                if number == practice and session in wanted))

    def next_acquisition(self, practice: str) -> int:
        return 1 + max((int(e.data["g"]) for e in self.entries(practice) if e.kind == ACQUISITION), default=0)

    def next_version(self, practice: str) -> int:
        """Never reused: every started version counts, also when it failed or its outcome is unknown."""
        return 1 + max((int(e.data["v"]) for e in self.entries(practice) if e.kind == EXPORT_STARTED), default=0)

    def excluded_sessions(self, practice: str) -> dict[str, str]:
        """Sessions currently excluded from the practice, with the reason; the latest decision wins."""
        excluded: dict[str, str] = {}
        for entry in self.entries(practice):
            if entry.kind == SESSION_EXCLUDED:
                excluded[str(entry.data["session"])] = str(entry.data.get("reason") or "")
            elif entry.kind == SESSION_READMITTED:
                excluded.pop(str(entry.data["session"]), None)
        return excluded

    def unavailable_views(self, practice: str) -> dict[str, LedgerEntry]:
        """Mandatory views declared unavailable, with the entry that carries reason and operator."""
        return {str(e.data["view"]): e for e in self.entries(practice) if e.kind == VIEW_UNAVAILABLE}

    def versions(self, practice: str) -> tuple[ExportVersion, ...]:
        started: dict[str, LedgerEntry] = {}
        outcome: dict[str, tuple[str, str | None]] = {}
        for entry in self.entries(practice):
            export_id = str(entry.data.get("export_id", ""))
            if entry.kind == EXPORT_STARTED:
                started[export_id] = entry
            elif entry.kind == EXPORT_CONFIRMED:
                outcome[export_id] = "confermato", entry.data.get("sha256")
            elif entry.kind == EXPORT_FAILED:
                outcome[export_id] = "fallito", None
        versions = []
        for export_id, entry in started.items():
            data = entry.data
            result, digest = outcome.get(export_id, ("esito ignoto", None))
            versions.append(ExportVersion(
                int(data["v"]), export_id, str(data["export_kind"]), entry.at, entry.operator, entry.windows_user,
                str(data.get("file_name") or ""), data.get("reason"), tuple(data.get("sessions") or ()),
                tuple(data.get("acquisitions") or ()), dict(data.get("values") or {}), str(data.get("archive") or ""),
                result, digest,
            ))
        return tuple(sorted(versions, key=lambda version: version.version))

    def last_written_values(self, practice: str) -> Mapping[str, Any] | None:
        """Values of the latest version whose file may exist: the baseline of the next diff."""
        written = [version for version in self.versions(practice) if version.written]
        return written[-1].values if written else None
