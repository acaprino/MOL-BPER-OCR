"""Operator-visible state of accepted screenshots, guarded by the client lock."""

from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass, replace


RECENT_LIMIT = 100
REVIEW_STATES = frozenset({"failed", "timed_out", "unassigned", "conflict", "incomplete", "note_conflict"})
NOTE_CONFLICT_ACTION = (
    "Le cifre della nota non coincidono nelle due letture. "
    "Verifica l’originale in PEF e riacquisisci la nota intera cambiando lo zoom."
)
# Readings to review the operator may close: excluded when they give nothing, accepted when incomplete.
EXCLUDABLE_STATES = frozenset({"unassigned", "conflict", "failed", "timed_out"})
_TERMINAL_STATES = REVIEW_STATES | {"done", "uncertain", "ignored", "browsing", "excluded", "accepted"}


@dataclass(frozen=True, slots=True)
class QueueRow:
    session: str
    sequence: int
    page: str
    state: str
    context: int | None
    practice: str | None
    attachable: bool = False
    job_id: str = ""
    exclusion_reason: str | None = None

    @property
    def needs_review(self) -> bool:
        return self.state in REVIEW_STATES


@dataclass(frozen=True, slots=True)
class QueueSnapshot:
    revision: int
    limit: int
    pid: int | None
    rows: tuple[QueueRow, ...]


class WorkQueue:
    def __init__(self) -> None:
        self.revision = 0
        self._active: dict[tuple[str, int], QueueRow] = {}
        self._finished: OrderedDict[tuple[str, int], QueueRow] = OrderedDict()
        self._recent: OrderedDict[tuple[str, int], None] = OrderedDict()
        self._attachable: dict[str, frozenset[int]] = {}
        # Latest state of every capture, never evicted: the outcome of a numbered grab
        # outlives its row in the recent history.
        self._states: dict[tuple[str, int], str] = {}

    def accept(self, job: str, sequence: int, label: str, page: str,
               context: int | None, practice: str | None) -> None:
        self._active[job, sequence] = QueueRow(label, sequence, page, "queued", context, practice, job_id=job)
        self._states[job, sequence] = "queued"
        self.revision += 1

    def update(self, job: str, sequence: int, state: str, practice: str | None = None,
               *, page: str | None = None, exclusion_reason: str | None = None) -> None:
        key = job, sequence
        original = self._active[key]
        row = replace(original, state=state, practice=practice or original.practice,
                      page=page or original.page, exclusion_reason=exclusion_reason)
        self._states[key] = state
        if state in _TERMINAL_STATES:
            del self._active[key]
            self._store_finished(key, row)
        else:
            self._active[key] = row
        self.revision += 1

    def mark_assigned(self, job: str, sequence: int, state: str, practice: str) -> None:
        key = job, sequence
        self._states[key] = state
        row = self._finished.get(key)
        if row is not None:
            self._store_finished(key, replace(row, state=state, practice=practice, attachable=False))
            self.revision += 1

    def mark_replaced(self, job: str, sequence: int) -> None:
        key = job, sequence
        self._states[key] = "replaced"
        row = self._finished.get(key)
        if row is not None:
            self._store_finished(key, replace(row, state="replaced"))
            self.revision += 1

    def finished(self, job: str, sequence: int) -> QueueRow | None:
        return self._finished.get((job, sequence))

    def mark_excluded(self, row: QueueRow, reason: str) -> None:
        self._states[row.job_id, row.sequence] = "excluded"
        self._store_finished((row.job_id, row.sequence), replace(row, state="excluded", exclusion_reason=reason))
        self.revision += 1

    def mark_accepted(self, row: QueueRow, reason: str) -> None:
        self._states[row.job_id, row.sequence] = "accepted"
        self._store_finished((row.job_id, row.sequence), replace(row, state="accepted", exclusion_reason=reason))
        self.revision += 1

    def state_of(self, job: str, sequence: int) -> str | None:
        """Latest state of a capture, also after its row left the recent history."""
        return self._states.get((job, sequence))

    def _store_finished(self, key: tuple[str, int], row: QueueRow) -> None:
        self._finished[key] = row
        self._finished.move_to_end(key)
        if row.needs_review:
            self._recent.pop(key, None)
            return
        self._recent[key] = None
        self._recent.move_to_end(key)
        if len(self._recent) > RECENT_LIMIT:
            oldest, _ = self._recent.popitem(last=False)
            del self._finished[oldest]

    def update_attachability(self, job: str, awaiting: frozenset[int]) -> None:
        previous = self._attachable.pop(job, frozenset())
        if awaiting:
            self._attachable[job] = awaiting
        for sequence in previous ^ awaiting:
            key = job, sequence
            row = self._finished.get(key)
            if row is None or row.state != "unassigned":
                continue
            attachable = row.sequence in awaiting
            self._finished[key] = replace(row, attachable=attachable)
            self.revision += 1

    def rows(self) -> tuple[QueueRow, ...]:
        return (*self._active.values(), *reversed(self._finished.values()))
