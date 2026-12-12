"""Per-practice ledger: grab and export versions, corrections, session decisions and their history (ADR 0057)."""

from __future__ import annotations

import json
import os
import re
import time
from collections.abc import Callable, Iterator
from datetime import datetime, timezone
from typing import Any

import pytest

from excel_export import build_columns
from practice_consolidation import PracticeRecord
from practice_versions import (
    KIND_COMPLETE,
    KIND_EMERGENCY,
    OUTCOME_FAILED,
    OUTCOME_WRITTEN,
    CorrectionEvent,
    DecisionEntry,
    GrabEvent,
    GrabSlot,
    OutcomeEvent,
    Planned,
    PracticeExportStatus,
    PracticeLedger,
    PracticeSession,
    ReadingExclusion,
    SessionExcludedEvent,
    SessionReadmittedEvent,
    SessionRef,
    SheetSection,
    UtcClock,
    VersionSheet,
    ViewDecision,
    build_history,
    clean_reason,
    correction_log_line,
    effective_corrections,
    encode_event,
    exclusion_log_line,
    field_changes,
    format_local,
    grab_log_line,
    grab_outcome,
    history_sections,
    ledger_key,
    migration_log_line,
    operator_log_line,
    outcome_log_line,
    parse_ledger_key,
    practice_file_name,
    practice_fingerprint,
    readmission_log_line,
    reservation_log_line,
    row_values,
    version_sheet,
    entry_digest,
)

T1 = "2026-12-09T08:14:00.000000+00:00"
T2 = "2026-12-10T10:02:00.000000+00:00"
T3 = "2026-12-11T15:02:00.000000+00:00"
OPERATOR = "Mario Rossi"
SESSION_1 = SessionRef("a", 1, datetime(2026, 12, 9, 8, 14, tzinfo=timezone.utc), OPERATOR)
SESSION_2 = SessionRef("b", 2, datetime(2026, 12, 10, 10, 2, tzinfo=timezone.utc), "Anna Bianchi")
FINGERPRINT = "sha256:" + "0123456789ab" * 5 + "0123"


@pytest.fixture
def rome_time() -> Iterator[None]:
    """Local time one hour ahead of UTC, without daylight saving."""
    if not hasattr(time, "tzset"):
        pytest.skip("Il fuso orario locale non è impostabile su questa piattaforma.")
    previous = os.environ.get("TZ")
    os.environ["TZ"] = "CET-1"
    time.tzset()
    try:
        yield
    finally:
        if previous is None:
            os.environ.pop("TZ", None)
        else:
            os.environ["TZ"] = previous
        time.tzset()


def _slot(job: str, sequence: int, session: int, page: str = "Note da Richiesta") -> GrabSlot:
    return GrabSlot(job=job, sequence=sequence, session=session, page=page, captured_at=T1, operator=OPERATOR)


def _grab(g: int, job: str, sequence: int) -> GrabEvent:
    return GrabEvent(at=T1, operator=OPERATOR, g=g, job=job, sequence=sequence, session=1, page="Note da Richiesta",
                     captured_at=T1, legacy=False)


def _reserve(ledger: PracticeLedger, row: dict[str, str | None] | None = None, *, fingerprint: str = FINGERPRINT,
             kind: str = KIND_COMPLETE, grabs: tuple[int, ...] = (), at: str = T2,
             sessions: tuple[SessionRef, ...] = (SESSION_1,)) -> int:
    version = ledger.next_version()
    ledger.apply(ledger.plan_export(
        kind=kind,
        file=practice_file_name("31", version) if kind == KIND_COMPLETE else f"pratica-31_v{version}-PARZIALE.xlsx",
        row=row or {"tipo": "Mutuo"}, labels={"tipo": "Tipo"}, fingerprint=fingerprint,
        sessions=sessions, grabs=grabs, blockers=(), at=at, operator=OPERATOR))
    return version


def _written(ledger: PracticeLedger, row: dict[str, str | None] | None = None, *,
             fingerprint: str = FINGERPRINT, grabs: tuple[int, ...] = (), at: str = T2) -> int:
    version = _reserve(ledger, row, fingerprint=fingerprint, grabs=grabs, at=at)
    ledger.apply(ledger.plan_outcome(version, status=OUTCOME_WRITTEN, error=None, at=at, operator=OPERATOR))
    return version


def _record(frame_count: int, **values: str | None) -> PracticeRecord:
    fields = {key: {"value": value, "confidence": 1.0} for key, value in values.items()}
    return PracticeRecord("100", None, fields, ("Note da Richiesta",) * frame_count, frame_count, "31")


def _section(sheet: VersionSheet, title: str) -> SheetSection:
    return next(section for section in sheet.sections if section.title == title)


# ============================================================
# Clock and session labels
# ============================================================


def test_clock_never_goes_back() -> None:
    times = iter([datetime(2026, 12, 11, 8, 0, tzinfo=timezone.utc), datetime(2026, 12, 11, 7, 59, tzinfo=timezone.utc)])
    clock = UtcClock(now=lambda: next(times))

    assert (clock.stamp(), clock.stamp()) == ("2026-12-11T08:00:00.000000+00:00", "2026-12-11T08:00:00.000001+00:00")


def test_clock_observes_stored_stamps() -> None:
    clock = UtcClock(now=lambda: datetime(2026, 12, 11, 8, 0, tzinfo=timezone.utc))
    clock.observe("2026-12-11T09:00:00.000000+00:00")

    assert clock.stamp() == "2026-12-11T09:00:00.000001+00:00"


def test_clock_reads_a_stamp_with_a_local_offset() -> None:
    clock = UtcClock(now=lambda: datetime(2026, 12, 11, 8, 0, tzinfo=timezone.utc))
    clock.observe("2026-12-11T10:00:00+01:00")

    assert clock.stamp() == "2026-12-11T09:00:00.000001+00:00"


def test_clock_refuses_a_stamp_without_offset() -> None:
    with pytest.raises(ValueError):
        UtcClock().observe("2026-12-11T10:00:00")


def test_session_label_has_date(rome_time: None) -> None:
    assert SessionRef("a", 3, datetime(2026, 12, 11, 8, 14, tzinfo=timezone.utc)).label == "Sessione 3 · 11/12/2026 09:14"


def test_local_dates_show_their_offset(rome_time: None) -> None:
    assert format_local(T3) == "11/12/2026 16:02 (UTC+01:00)"


def test_missing_date_reads_non_registrato() -> None:
    assert format_local(None) == "non registrato"


def test_reason_is_trimmed_and_collapsed() -> None:
    assert clean_reason("  Doppia\t pratica \x00") == "Doppia pratica"


def test_blank_reason_is_refused() -> None:
    with pytest.raises(ValueError, match="motivo"):
        clean_reason(" \t ")


# ============================================================
# Grab numbering
# ============================================================


def test_ledger_numbers_grabs_from_one() -> None:
    planned = PracticeLedger("31").plan_grabs([_slot("b", 0, 2), _slot("a", 5, 1), _slot("a", 1, 1)], at=T2)

    assert [(event.g, event.job, event.sequence) for event in planned.events] == [(1, "a", 1), (2, "a", 5), (3, "b", 0)]


def test_planned_changes_are_the_next_ledger_keys() -> None:
    planned = PracticeLedger("31").plan_grabs([_slot("a", 0, 1), _slot("a", 1, 1)], at=T2)

    assert list(planned.changes) == ["practice/31/000000", "practice/31/000001"] == [
        ledger_key("31", 0), ledger_key("31", 1)]


def test_ledger_keeps_numbered_slot() -> None:
    ledger = PracticeLedger("31")
    ledger.apply(ledger.plan_grabs([_slot("a", 0, 1)], at=T1))

    assert ledger.plan_grabs([_slot("a", 0, 1)], at=T2).events == ()


def test_grab_number_is_stable_after_reload() -> None:
    ledger = PracticeLedger("31")
    planned = ledger.plan_grabs([_slot("a", 4, 1), _slot("b", 0, 2)], at=T1)
    ledger.apply(planned)

    reloaded = PracticeLedger.load("31", dict(enumerate(planned.changes.values())))

    assert (reloaded.grab_number("b", 0), reloaded.grab_number("a", 9)) == (2, None)


def test_plan_does_not_mutate() -> None:
    ledger = PracticeLedger("31")
    ledger.plan_grabs([_slot("a", 0, 1)], at=T1)
    ledger.plan_export(kind=KIND_COMPLETE, file="pratica-31_v1.xlsx", row={}, labels={}, fingerprint=FINGERPRINT,
                       sessions=(), grabs=(), blockers=(), at=T1, operator=OPERATOR)

    assert (ledger.next_index(), ledger.next_version(), ledger.grab_number("a", 0)) == (0, 1, None)


def test_stale_plan_is_refused() -> None:
    ledger = PracticeLedger("31")
    first, second = ledger.plan_grabs([_slot("a", 0, 1)], at=T1), ledger.plan_grabs([_slot("a", 1, 1)], at=T1)
    ledger.apply(first)

    with pytest.raises(ValueError):
        ledger.apply(second)


def test_grab_of_an_unnamed_view_is_saved_without_a_view() -> None:
    planned = PracticeLedger("31").plan_grabs([_slot("a", 0, 1, page="")], at=T1)

    reloaded = PracticeLedger.load("31", dict(enumerate(planned.changes.values())))

    assert reloaded.grab_events()[0].page is None


def test_grab_with_a_blank_operator_is_saved_as_unrecorded() -> None:
    slot = GrabSlot(job="a", sequence=0, session=1, page="Note da Richiesta", captured_at=T1, operator=" ")
    planned = PracticeLedger("31").plan_grabs([slot], at=T1)

    reloaded = PracticeLedger.load("31", dict(enumerate(planned.changes.values())))

    assert reloaded.grab_events()[0].operator is None


# ============================================================
# Load-time validation (fail closed)
# ============================================================


def test_ledger_key_names_practice_and_index() -> None:
    assert parse_ledger_key(ledger_key("31", 7)) == ("31", 7)


@pytest.mark.parametrize("key", ["session/abc", "practice/3a/000000", "practice/31/7", "practice/31/000000/x"])
def test_other_store_keys_are_not_ledger_keys(key: str) -> None:
    with pytest.raises(ValueError):
        parse_ledger_key(key)


def test_ledger_round_trips_every_event_kind() -> None:
    ledger = PracticeLedger("31")
    ledger.apply(ledger.plan_grabs([_slot("a", 0, 1)], at=T1))
    ledger.apply(ledger.plan_correction("a", "tipo", "Mutuo", "Mutuo casa", at=T1, operator=OPERATOR))
    _written(ledger, grabs=(1,))
    ledger.apply(ledger.plan_session_exclusion("b", "NDG di un'altra pratica", at=T2, operator=OPERATOR))
    ledger.apply(ledger.plan_session_readmission("b", "Verificato in testata", at=T3, operator=OPERATOR))
    entries = {index: encode_event(event) for index, event in enumerate(ledger.events)}

    assert PracticeLedger.load("31", entries, jobs={"a", "b"}).events == ledger.events


def test_ledger_refuses_gap_in_indices() -> None:
    with pytest.raises(ValueError):
        PracticeLedger.load("31", {0: encode_event(_grab(1, "a", 0)), 2: encode_event(_grab(2, "a", 1))})


def test_ledger_refuses_duplicate_grab_slot() -> None:
    with pytest.raises(ValueError):
        PracticeLedger.load("31", {0: encode_event(_grab(1, "a", 0)), 1: encode_event(_grab(2, "a", 0))})


def test_ledger_refuses_a_grab_number_out_of_sequence() -> None:
    with pytest.raises(ValueError):
        PracticeLedger.load("31", {0: encode_event(_grab(2, "a", 0))})


def test_ledger_refuses_outcome_without_export() -> None:
    outcome = OutcomeEvent(at=T1, operator=OPERATOR, version=1, status=OUTCOME_WRITTEN, error=None)

    with pytest.raises(ValueError):
        PracticeLedger.load("31", {0: encode_event(outcome)})


def test_ledger_refuses_unknown_kind() -> None:
    entry = json.dumps({"v": 1, "kind": "x", "at": T1, "operator": None}).encode()

    with pytest.raises(ValueError):
        PracticeLedger.load("31", {0: entry})


def test_ledger_refuses_an_event_of_an_unknown_session() -> None:
    with pytest.raises(ValueError):
        PracticeLedger.load("31", {0: encode_event(_grab(1, "a", 0))}, jobs={"b"})


def test_ledger_refuses_a_correction_of_the_ndg() -> None:
    correction = CorrectionEvent(at=T1, operator=OPERATOR, job="a", field="ndg", old="1", new="2", restore=False)

    with pytest.raises(ValueError):
        PracticeLedger.load("31", {0: encode_event(correction)})


def test_ledger_refuses_a_practice_number_that_is_not_digits() -> None:
    with pytest.raises(ValueError):
        PracticeLedger("31/../x")


def _plan_export(ledger: PracticeLedger, **overrides: Any) -> Planned:
    arguments: dict[str, Any] = dict(
        kind=KIND_COMPLETE, file="pratica-31_v1.xlsx", row={"tipo": "Mutuo"}, labels={"tipo": "Tipo"},
        fingerprint=FINGERPRINT, sessions=(SESSION_1,), grabs=(), blockers=(), at=T1, operator=OPERATOR)
    return ledger.plan_export(**{**arguments, **overrides})


def _plan_outcome_with_blank_error(ledger: PracticeLedger) -> Planned:
    version = _reserve(ledger)
    return ledger.plan_outcome(version, status=OUTCOME_FAILED, error="", at=T2, operator=OPERATOR)


_REFUSED_AT_LOAD: dict[str, Callable[[PracticeLedger], Planned]] = {
    "grab time without offset": lambda ledger: ledger.plan_grabs([GrabSlot(
        job="a", sequence=0, session=1, page="Note da Richiesta", captured_at="2026-12-09T08:14:00",
        operator=OPERATOR)], at=T1),
    "grab of session ordinal 0": lambda ledger: ledger.plan_grabs([_slot("a", 0, 0)], at=T1),
    "event time without offset": lambda ledger: ledger.plan_grabs([_slot("a", 0, 1)], at="2026-12-09T08:14:00"),
    "correction value not text": lambda ledger: ledger.plan_correction("a", "tipo", "Mutuo", 5, at=T1,
                                                                       operator=OPERATOR),
    "correction by a blank operator": lambda ledger: ledger.plan_correction("a", "tipo", "Mutuo", "Mutuo casa",
                                                                            at=T1, operator=""),
    "outcome with a blank error": _plan_outcome_with_blank_error,
    "fingerprint without sha256": lambda ledger: _plan_export(ledger, fingerprint="0123456789ab"),
    "blank column label": lambda ledger: _plan_export(ledger, labels={"tipo": " "}),
    "unknown field in the row": lambda ledger: _plan_export(ledger, row={"campo": "Mutuo"}),
    "session ordinal 0": lambda ledger: _plan_export(ledger, sessions=(SessionRef("a", 0, SESSION_1.started),)),
    "value that is not text": lambda ledger: _plan_export(ledger, row={"tipo": object()}),
}


@pytest.mark.parametrize("plan", list(_REFUSED_AT_LOAD.values()), ids=list(_REFUSED_AT_LOAD))
def test_planning_refuses_an_event_that_load_would_refuse(plan: Callable[[PracticeLedger], Planned]) -> None:
    with pytest.raises(ValueError, match="Registro delle versioni non valido"):
        plan(PracticeLedger("31"))


# ============================================================
# Export versions
# ============================================================


def test_versions_are_never_reused() -> None:
    ledger = PracticeLedger("31")
    version = _reserve(ledger)
    ledger.apply(ledger.plan_outcome(version, status=OUTCOME_FAILED, error="PermissionError", at=T2, operator=OPERATOR))

    assert ledger.next_version() == 2


def test_export_of_an_unnumbered_grab_is_refused() -> None:
    with pytest.raises(ValueError):
        _reserve(PracticeLedger("31"), grabs=(1,))


def test_export_planned_after_its_grabs_includes_them() -> None:
    ledger = PracticeLedger("31")
    grabs = ledger.plan_grabs([_slot("a", 0, 1)], at=T1)
    draft = ledger.copy()
    draft.apply(grabs)
    export = draft.plan_export(kind=KIND_EMERGENCY, file="pratica-31_v1-PARZIALE.xlsx", row={}, labels={},
                               fingerprint=FINGERPRINT, sessions=(SESSION_1,), grabs=(1,), blockers=(), at=T1,
                               operator=OPERATOR)

    reloaded = PracticeLedger.load("31", dict(enumerate([*grabs.changes.values(), *export.changes.values()])))

    assert (ledger.next_index(), reloaded.export_events()[0].grabs) == (0, (1,))


def test_second_outcome_of_one_version_is_refused() -> None:
    ledger = PracticeLedger("31")
    version = _written(ledger)

    with pytest.raises(ValueError):
        ledger.plan_outcome(version, status=OUTCOME_FAILED, error="OSError", at=T3, operator=OPERATOR)


def test_identical_export_names_the_written_version() -> None:
    ledger = PracticeLedger("31")
    _written(ledger)

    planned = ledger.plan_export(kind=KIND_COMPLETE, file="pratica-31_v2.xlsx", row={"tipo": "Mutuo"},
                                 labels={"tipo": "Tipo"}, fingerprint=FINGERPRINT, sessions=(SESSION_1, SESSION_2),
                                 grabs=(), blockers=(), at=T3, operator=OPERATOR)

    assert planned.events[0].identical_to == 1


def test_failed_version_is_not_an_identical_target() -> None:
    ledger = PracticeLedger("31")
    version = _reserve(ledger)
    ledger.apply(ledger.plan_outcome(version, status=OUTCOME_FAILED, error="OSError", at=T2, operator=OPERATOR))

    assert ledger.identical_version(FINGERPRINT) is None


def test_changes_compare_with_the_last_written_version() -> None:
    ledger = PracticeLedger("31")
    _written(ledger, {"tipo": "A"}, fingerprint="sha256:a")
    _reserve(ledger, {"tipo": "B"}, fingerprint="sha256:b")

    _reserve(ledger, {"tipo": "C"}, fingerprint="sha256:c")
    third = ledger.export_events()[-1]

    assert (third.previous, third.changes) == (1, (("tipo", "A", "C"),))


def test_last_written_filters_by_kind() -> None:
    ledger = PracticeLedger("31")
    _written(ledger)
    emergency = _reserve(ledger, kind=KIND_EMERGENCY)
    ledger.apply(ledger.plan_outcome(emergency, status=OUTCOME_WRITTEN, error=None, at=T3, operator=OPERATOR))

    assert (ledger.last_written().version, ledger.last_written(KIND_COMPLETE).version) == (2, 1)


# ============================================================
# Corrections
# ============================================================


def _correction(at: str, new: str | None, *, restore: bool = False, field: str = "tipo") -> CorrectionEvent:
    return CorrectionEvent(at=at, operator=OPERATOR, job="a", field=field, old=None, new=new, restore=restore)


def test_latest_correction_wins_across_sessions() -> None:
    events = [(1, _correction(T2, "B")), (0, _correction(T1, "A"))]

    assert effective_corrections([], events) == {"tipo": "B"}


def test_legacy_corrections_rank_by_session_ordinal() -> None:
    legacy = [(2, {"tipo": "B"}), (1, {"tipo": "A", "stato": None})]

    assert effective_corrections(legacy, []) == {"tipo": "B", "stato": None}


def test_ledger_correction_beats_every_legacy_correction() -> None:
    assert effective_corrections([(9, {"tipo": "Legacy"})], [(0, _correction(T1, "Ledger"))]) == {"tipo": "Ledger"}


def test_restore_event_removes_correction() -> None:
    events = [(0, _correction(T1, "A")), (1, _correction(T2, "Mutuo", restore=True))]

    assert effective_corrections([(1, {"tipo": "Legacy"})], events) == {}


def test_ledger_corrections_fold_in_recording_order() -> None:
    ledger = PracticeLedger("31")
    ledger.apply(ledger.plan_correction("a", "tipo", "Mutuo", "A", at=T1, operator=OPERATOR))
    ledger.apply(ledger.plan_correction("b", "tipo", "A", "B", at=T2, operator="Anna Bianchi"))

    assert effective_corrections([], ledger.correction_events()) == {"tipo": "B"}


def test_correction_of_the_ndg_is_refused() -> None:
    with pytest.raises(ValueError):
        PracticeLedger("31").plan_correction("a", "ndg", "1", "2", at=T1, operator=OPERATOR)


# ============================================================
# Session exclusion and readmission
# ============================================================


def test_excluded_session_keeps_its_reason() -> None:
    ledger = PracticeLedger("31")
    ledger.apply(ledger.plan_session_exclusion("b", " NDG di un'altra pratica ", at=T1, operator=OPERATOR))

    assert ledger.excluded_sessions() == {"b": "NDG di un'altra pratica"}


def test_readmission_restores_an_excluded_session() -> None:
    ledger = PracticeLedger("31")
    ledger.apply(ledger.plan_session_exclusion("b", "NDG di un'altra pratica", at=T1, operator=OPERATOR))
    ledger.apply(ledger.plan_session_readmission("b", "Verificato in testata", at=T2, operator=OPERATOR))

    assert ledger.excluded_sessions() == {}


def test_latest_session_decision_wins_on_load() -> None:
    events = [SessionExcludedEvent(at=T1, operator=OPERATOR, job="b", reason="Primo"),
              SessionReadmittedEvent(at=T2, operator=OPERATOR, job="b", reason="Errore"),
              SessionExcludedEvent(at=T3, operator=OPERATOR, job="b", reason="Terzo")]

    ledger = PracticeLedger.load("31", {index: encode_event(event) for index, event in enumerate(events)})

    assert ledger.excluded_sessions() == {"b": "Terzo"}


def test_readmitting_a_session_that_is_not_excluded_is_refused() -> None:
    with pytest.raises(ValueError):
        PracticeLedger("31").plan_session_readmission("b", "Verificato", at=T1, operator=OPERATOR)


def test_excluding_an_excluded_session_is_refused() -> None:
    ledger = PracticeLedger("31")
    ledger.apply(ledger.plan_session_exclusion("b", "Primo", at=T1, operator=OPERATOR))

    with pytest.raises(ValueError):
        ledger.plan_session_exclusion("b", "Secondo", at=T2, operator=OPERATOR)


def test_session_exclusion_needs_a_reason() -> None:
    with pytest.raises(ValueError, match="motivo"):
        PracticeLedger("31").plan_session_exclusion("b", "  ", at=T1, operator=OPERATOR)


# ============================================================
# Row, fingerprint, changes and file names
# ============================================================


def test_row_values_hold_every_field_as_text_or_none() -> None:
    row = row_values(_record(1, importo_euro=1000, tipo="  ", note_della_richiesta="Nota"))  # type: ignore[arg-type]

    assert (len(row), row["importo_euro"], row["tipo"], row["note_della_richiesta"], row["stato"]) == (
        45, "1000", None, "Nota", None)


def test_fingerprint_ignores_version_metadata() -> None:
    columns = build_columns()

    assert practice_fingerprint(columns, row_values(_record(1, tipo="Mutuo"))) == practice_fingerprint(
        columns, row_values(_record(7, tipo="Mutuo")))


def test_fingerprint_changes_with_a_label() -> None:
    row = row_values(_record(1, tipo="Mutuo"))

    assert practice_fingerprint(build_columns(), row) != practice_fingerprint(build_columns({"tipo": "Tipologia"}), row)


def test_fingerprint_changes_with_a_value() -> None:
    columns = build_columns()

    assert practice_fingerprint(columns, row_values(_record(1, tipo="A"))) != practice_fingerprint(
        columns, row_values(_record(1, tipo="B")))


def test_fingerprint_is_a_sha256_digest() -> None:
    fingerprint = practice_fingerprint(build_columns(), row_values(_record(1)))

    assert fingerprint.startswith("sha256:") and len(fingerprint) == len("sha256:") + 64


def test_field_changes_lists_only_differing_keys() -> None:
    assert field_changes({"tipo": "A", "stato": "S", "fase": None}, {"tipo": "B", "stato": "S", "fase": "F"}) == (
        ("tipo", "A", "B"), ("fase", None, "F"))


def test_first_version_has_no_changes() -> None:
    assert field_changes(None, {"tipo": "A"}) == ()


def test_version_file_name() -> None:
    assert practice_file_name("31", 3) == "pratica-31_v3.xlsx"


def test_unregistered_file_name_is_not_partial() -> None:
    unregistered = practice_file_name("31", None, at=datetime(2026, 12, 11, 16, 2, 12, tzinfo=timezone.utc))

    assert re.fullmatch(r"pratica-31_non-registrata_\d{8}-\d{6}\.xlsx", unregistered)


def test_file_name_refuses_a_practice_number_that_is_not_digits() -> None:
    with pytest.raises(ValueError):
        practice_file_name("../31", 1)


# ============================================================
# Export status
# ============================================================


def test_status_without_blockers_is_complete() -> None:
    assert PracticeExportStatus(number="31").complete


def test_blocker_lines_are_italian() -> None:
    status = PracticeExportStatus(number="31", pending=2)

    assert (status.complete, status.blocker_lines()) == (
        False, ("Letture in sospeso: 2. Attendi la fine dell'elaborazione.",))


def test_every_blocker_has_its_line() -> None:
    status = PracticeExportStatus(number="31", pending=1, unresolved=1, missing_views=("Gestione Fidi", "Soggetti"),
                                  catalog_missing=True, draft_sessions=(SESSION_2,), store_problem=True)

    assert status.blocker_lines() == (
        "Letture in sospeso: 1. Attendi la fine dell'elaborazione.",
        "Letture da verificare: 1. Risolvile nella Coda di Cattura.",
        "Viste obbligatorie da acquisire: Gestione Fidi, Soggetti.",
        "Catalogo delle viste non disponibile: impossibile verificare le viste obbligatorie.",
        f"Modifica non confermata nella {SESSION_2.label}.",
        "Archivio di recupero non scrivibile: la versione non può essere registrata.",
    )


def test_identity_conflict_names_each_ndg_with_its_sessions() -> None:
    status = PracticeExportStatus(number="31", identity_conflict=(("123", (SESSION_1,)), ("456", (SESSION_2,))))

    assert status.blocker_lines() == (
        f"NDG diversi per la stessa pratica: 123 ({SESSION_1.label}), 456 ({SESSION_2.label}). "
        "Escludi la sessione errata.",)


def test_blocker_lines_without_ndg_hide_identifiers() -> None:
    status = PracticeExportStatus(number="31", identity_conflict=(("12345678", (SESSION_1,)), ("87654321", (SESSION_2,))))

    lines = status.blocker_lines(identifiers=False)

    assert lines and not any("12345678" in line or "87654321" in line for line in lines)


def test_declared_views_are_an_info_line_not_a_blocker() -> None:
    status = PracticeExportStatus(number="31", declared_unavailable=("Gestione Fidi e Garanzie",))

    assert (status.complete, status.info_lines()) == (
        True, ("Viste dichiarate non disponibili: Gestione Fidi e Garanzie (motivo registrato)",))


# ============================================================
# Grab outcomes and history
# ============================================================


@pytest.mark.parametrize(("state", "label"), [
    ("done", "inclusa"), ("uncertain", "inclusa"), ("incomplete", "da rivedere"), ("unassigned", "da rivedere"),
    ("conflict", "da rivedere"), ("reading", "in elaborazione"), ("waiting", "in elaborazione"),
    ("failed", "non riuscita"), ("timed_out", "non riuscita"), ("excluded", "esclusa dall'operatore"),
    ("replaced", "sostituita"), ("accepted", "inclusa, accettata incompleta"), (None, "non registrato"),
])
def test_grab_outcome_labels(state: str | None, label: str) -> None:
    assert grab_outcome(state, number="31") == label


def test_reattributed_grab_names_the_other_practice() -> None:
    assert grab_outcome("done", number="31", owner="42") == "attribuita alla pratica 42"


def test_grab_of_an_excluded_session_reads_session_excluded() -> None:
    assert grab_outcome("done", number="31", session_excluded=True) == "sessione esclusa"


def test_reserved_version_without_outcome_reads_unrecorded() -> None:
    ledger = PracticeLedger("31")
    _reserve(ledger)

    assert build_history(ledger, ()).exports[0].outcome == "esito non registrato"


def test_history_lists_the_exports_that_included_a_grab() -> None:
    ledger = PracticeLedger("31")
    ledger.apply(ledger.plan_grabs([_slot("a", 0, 1), _slot("a", 1, 1)], at=T1))
    _reserve(ledger, grabs=(1,))
    _reserve(ledger, grabs=(1, 2))

    assert [grab.exports for grab in build_history(ledger, ()).grabs] == [(1, 2), (2,)]


def test_history_shows_the_grab_outcome_given_for_its_slot() -> None:
    ledger = PracticeLedger("31")
    ledger.apply(ledger.plan_grabs([_slot("a", 0, 1)], at=T1))

    history = build_history(ledger, (), grab_outcomes={("a", 0): "esclusa dall'operatore"})

    assert history.grabs[0].outcome == "esclusa dall'operatore"


def test_history_records_a_session_readmission_with_its_reason() -> None:
    ledger = PracticeLedger("31")
    ledger.apply(ledger.plan_session_exclusion("b", "NDG diverso", at=T1, operator=OPERATOR))
    ledger.apply(ledger.plan_session_readmission("b", "Verificato in testata", at=T2, operator="Anna Bianchi"))

    history = build_history(ledger, [PracticeSession(SESSION_2, "100", 3, T1, T2)])

    assert [(entry.decision, entry.reason, entry.operator) for entry in history.decisions] == [
        ("Sessione esclusa dalla pratica", "NDG diverso", OPERATOR),
        ("Sessione riammessa", "Verificato in testata", "Anna Bianchi")]


def test_history_records_a_declared_view_with_its_reason() -> None:
    decision = ViewDecision(at=T2, job="a", page="Gestione Fidi e Garanzie", action="skip", reason="Fido in istruttoria",
                            operator=OPERATOR)

    history = build_history(PracticeLedger("31"), [PracticeSession(SESSION_1, "100", 2, T1, T2)],
                            view_decisions=[decision])

    assert [(entry.subject, entry.decision, entry.reason) for entry in history.decisions] == [
        ("Gestione Fidi e Garanzie", "Vista non disponibile", "Fido in istruttoria")]


def test_history_names_an_excluded_reading_by_its_grab() -> None:
    ledger = PracticeLedger("31")
    ledger.apply(ledger.plan_grabs([_slot("a", 3, 1)], at=T1))
    exclusion = ReadingExclusion(at=T2, job="a", sequence=3, reason="Scatto di prova", operator=OPERATOR)

    history = build_history(ledger, [PracticeSession(SESSION_1, "100", 1, T1, T1)], reading_exclusions=[exclusion])

    assert [(entry.subject, entry.decision, entry.reason) for entry in history.decisions] == [
        ("Acquisizione g1", "Lettura esclusa", "Scatto di prova")]


def test_history_tabs_are_the_storico_versioni_tabs() -> None:
    titles = [section.title for section in history_sections(build_history(PracticeLedger("31"), ()))]

    assert titles == ["Export", "Acquisizioni", "Correzioni", "Decisioni ed esclusioni", "Sessioni"]


def test_history_acquisitions_tab_lists_the_versions_that_included_a_grab() -> None:
    ledger = PracticeLedger("31")
    ledger.apply(ledger.plan_grabs([_slot("a", 0, 1)], at=T1))
    _written(ledger, grabs=(1,))
    _reserve(ledger, grabs=(1,), fingerprint="sha256:b", at=T3)

    tab = history_sections(build_history(ledger, ()))[1]

    assert tab.rows[0][tab.header.index("Export")] == "v1, v2"


def test_history_export_tab_names_the_error_of_a_failed_write() -> None:
    ledger = PracticeLedger("31")
    version = _reserve(ledger)
    ledger.apply(ledger.plan_outcome(version, status=OUTCOME_FAILED, error="PermissionError", at=T2, operator=OPERATOR))

    tab = history_sections(build_history(ledger, ()))[0]

    assert tab.rows[0][tab.header.index("Esito")] == "non riuscita (PermissionError)"


def test_history_export_tab_lists_the_sessions_of_each_version(rome_time: None) -> None:
    ledger = PracticeLedger("31")
    _written(ledger, fingerprint="sha256:a")
    _reserve(ledger, fingerprint="sha256:b", at=T3, sessions=(SESSION_2, SESSION_1))

    tab = history_sections(build_history(ledger, ()))[0]

    assert [row[tab.header.index("Sessioni")] for row in tab.rows] == [
        "Sessione 1 · 09/12/2026 09:14", "Sessione 1 · 09/12/2026 09:14, Sessione 2 · 10/12/2026 11:02"]


def test_history_corrections_tab_marks_a_restored_value() -> None:
    ledger = PracticeLedger("31")
    ledger.apply(ledger.plan_correction("a", "tipo", "Mutuo casa", "Mutuo", restore=True, at=T1, operator=OPERATOR))

    tab = history_sections(build_history(ledger, [PracticeSession(SESSION_1, "100", 1, T1, T1)]))[2]

    assert tab.rows[0][tab.header.index("Nuovo valore")] == "Mutuo (valore estratto ripristinato)"


# ============================================================
# Versioni sheet
# ============================================================


def test_version_sheet_marks_this_version_in_writing() -> None:
    ledger = PracticeLedger("31")
    _written(ledger, fingerprint="sha256:a")
    _reserve(ledger, fingerprint="sha256:b", at=T3)

    sheet = version_sheet(build_history(ledger, ()), 2)

    assert [(row[0], row[4]) for row in _section(sheet, "Versioni export").rows] == [
        ("v1", "scritta"), ("v2", "in scrittura")]


def test_version_sheet_lists_the_sessions_of_each_version(rome_time: None) -> None:
    ledger = PracticeLedger("31")
    _written(ledger, fingerprint="sha256:a")
    _reserve(ledger, fingerprint="sha256:b", at=T3, sessions=(SESSION_2, SESSION_1))

    section = _section(version_sheet(build_history(ledger, ()), 2), "Versioni export")

    assert [row[section.header.index("Sessioni")] for row in section.rows] == [
        "Sessione 1 · 09/12/2026 09:14", "Sessione 1 · 09/12/2026 09:14, Sessione 2 · 10/12/2026 11:02"]


def test_version_sheet_lists_changed_values_by_column_label() -> None:
    ledger = PracticeLedger("31")
    _written(ledger, {"tipo": "Mutuo"}, fingerprint="sha256:a")
    _reserve(ledger, {"tipo": "Mutuo casa"}, fingerprint="sha256:b", at=T3)

    sheet = version_sheet(build_history(ledger, ()), 2)

    assert _section(sheet, "Campi modificati").rows == (("v2", "Tipo", "Mutuo", "Mutuo casa"),)


def test_version_sheet_lists_declared_views(rome_time: None) -> None:
    ledger = PracticeLedger("31")
    _reserve(ledger, at=T3)
    decision = ViewDecision(at=T2, job="a", page="Gestione Fidi e Garanzie", action="skip", reason="Fido in istruttoria",
                            operator=OPERATOR)

    sheet = version_sheet(build_history(ledger, [PracticeSession(SESSION_1, "100", 2, T1, T2)],
                                        view_decisions=[decision]), 1)

    assert _section(sheet, "Decisioni sulle viste").rows == ((
        "10/12/2026 11:02 (UTC+01:00)", "Sessione 1 · 09/12/2026 09:14", "Gestione Fidi e Garanzie",
        "Vista non disponibile", "Fido in istruttoria", OPERATOR),)


def test_version_sheet_lists_only_the_grabs_of_its_version() -> None:
    ledger = PracticeLedger("31")
    ledger.apply(ledger.plan_grabs([_slot("a", 0, 1), _slot("a", 1, 1)], at=T1))
    _reserve(ledger, grabs=(2,))

    sheet = version_sheet(build_history(ledger, [PracticeSession(SESSION_1, "100", 2, T1, T1)]), 1)

    assert [row[0] for row in _section(sheet, "Acquisizioni incluse").rows] == ["g2"]


def test_version_sheet_properties_identify_the_version() -> None:
    ledger = PracticeLedger("31")
    _written(ledger, fingerprint="sha256:a")
    _reserve(ledger, fingerprint="sha256:b", at=T3)

    properties = version_sheet(build_history(ledger, ()), 2).properties

    assert (properties.title, properties.identifier, properties.version, properties.revision, properties.subject,
            properties.creator, properties.last_modified_by, properties.keywords) == (
        "Pratica 31 · versione 2", "pef:31:v2", "2", "2", "completo", "EdgeAgent", OPERATOR, None)


def test_emergency_version_sheet_is_marked_partial() -> None:
    ledger = PracticeLedger("31")
    _reserve(ledger, kind=KIND_EMERGENCY)

    properties = version_sheet(build_history(ledger, ()), 1).properties

    assert (properties.subject, properties.keywords) == ("parziale-emergenza", "PARZIALE")


def test_version_description_names_sessions_and_capture_span(rome_time: None) -> None:
    ledger = PracticeLedger("31")
    ledger.apply(ledger.plan_grabs([
        GrabSlot(job="a", sequence=0, session=1, page="Note da Richiesta", captured_at=T1, operator=OPERATOR),
        GrabSlot(job="b", sequence=0, session=2, page="Elenco Soggetti", captured_at=T3, operator="Anna Bianchi"),
    ], at=T3))
    ledger.apply(ledger.plan_export(kind=KIND_COMPLETE, file="pratica-31_v1.xlsx", row={}, labels={},
                                    fingerprint=FINGERPRINT, sessions=(SESSION_1, SESSION_2), grabs=(1, 2), blockers=(),
                                    at=T3, operator=OPERATOR))

    properties = version_sheet(build_history(ledger, ()), 1).properties

    assert properties.description == "Sessioni 1, 2 · acquisizioni dal 09/12/2026 09:14 all'11/12/2026 16:02"


# ============================================================
# Log lines (no field values, reasons or NDG)
# ============================================================


def test_grab_log_line() -> None:
    event = _grab(7, "a", 12)

    assert grab_log_line("31", event) == (
        "[ACQUISIZIONE] pratica 31 g7 · Sessione 1 seq 12 · vista Note da Richiesta · operatore Mario Rossi")


def test_legacy_grab_log_line_shows_an_unrecorded_operator() -> None:
    event = GrabEvent(at=T1, operator=None, g=1, job="a", sequence=0, session=1, page=None, captured_at=None,
                      legacy=True)

    assert grab_log_line("31", event).endswith("· operatore non registrato")


def test_reservation_log_line_names_keys_not_values() -> None:
    ledger = PracticeLedger("31")
    ledger.apply(ledger.plan_grabs([_slot("a", 0, 1), _slot("a", 1, 1)], at=T1))
    _written(ledger, {"importo_euro": "1.000,00"}, fingerprint="sha256:a")
    _reserve(ledger, {"importo_euro": "2.000,00"}, grabs=(1, 2), at=T3)

    assert reservation_log_line("31", ledger.export_events()[-1]) == (
        "[VERSIONE] pratica 31 v2 riservata · completo · pratica-31_v2.xlsx · acquisizioni 2 · "
        "campi modificati: importo_euro · impronta sha256:0123456789ab · operatore Mario Rossi")


def test_outcome_log_line_names_the_error_class() -> None:
    event = OutcomeEvent(at=T1, operator=OPERATOR, version=3, status=OUTCOME_FAILED, error="PermissionError")

    assert outcome_log_line("31", event) == "[VERSIONE] pratica 31 v3 non riuscita (PermissionError)"


def test_correction_log_line_omits_values() -> None:
    event = CorrectionEvent(at=T1, operator=OPERATOR, job="a", field="importo_euro", old="1.000,00", new="2.000,00",
                            restore=False)

    assert correction_log_line("31", event) == (
        "[CORREZIONE] pratica 31 · campo importo_euro · ripristino=no · operatore Mario Rossi")


def test_exclusion_log_line_omits_the_reason() -> None:
    event = SessionExcludedEvent(at=T1, operator=OPERATOR, job="b", reason="NDG 12345678 di un'altra pratica")

    assert exclusion_log_line("31", event, SESSION_2) == (
        "[ESCLUSIONE] pratica 31 · Sessione 2 esclusa · operatore Mario Rossi")


def test_readmission_log_line() -> None:
    event = SessionReadmittedEvent(at=T1, operator=OPERATOR, job="b", reason="Verificato")

    assert readmission_log_line("31", event, SESSION_2) == (
        "[RIAMMISSIONE] pratica 31 · Sessione 2 riammessa · operatore Mario Rossi")


def test_migration_log_line() -> None:
    assert migration_log_line(4, 3, 57) == "[MIGRAZIONE] 4 sessioni · 3 pratiche · 57 acquisizioni numerate"


def test_operator_log_line() -> None:
    assert operator_log_line(OPERATOR) == "[OPERATORE] Mario Rossi"


# ============================================================
# Each entry names the digest of the one before it (ADR 0057)
# ============================================================


def _chained_entries() -> dict[int, bytes]:
    ledger = PracticeLedger("31")
    stored: dict[int, bytes] = {}
    for sequence in range(3):
        planned = ledger.plan_grabs([_slot("a", sequence, 1)], at=T1)
        stored.update({int(key.rsplit("/", 1)[1]): data for key, data in planned.changes.items()})
        ledger.apply(planned)
    return stored


def test_chained_ledger_reloads() -> None:
    assert [event.g for event in PracticeLedger.load("31", _chained_entries()).grab_events()] == [1, 2, 3]


def test_changed_entry_breaks_the_chain() -> None:
    entries = _chained_entries()
    payload = json.loads(entries[1])
    payload["page"] = "Vista cambiata a mano"
    entries[1] = json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8")

    with pytest.raises(ValueError, match="catena"):
        PracticeLedger.load("31", entries)


def test_entry_after_the_chain_must_continue_it() -> None:
    entries = _chained_entries()
    payload = json.loads(entries[2])
    del payload["prev"]
    entries[2] = json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8")

    with pytest.raises(ValueError, match="catena"):
        PracticeLedger.load("31", entries)


def test_entries_saved_before_the_chain_still_load() -> None:
    ledger = PracticeLedger("31")
    ledger.apply(ledger.plan_grabs([_slot("a", 0, 1), _slot("a", 1, 1)], at=T1))
    unchained = {index: encode_event(event) for index, event in enumerate(ledger.events)}

    reloaded = PracticeLedger.load("31", unchained)
    planned = reloaded.plan_grabs([_slot("a", 2, 1)], at=T2)

    assert json.loads(planned.changes[ledger_key("31", 2)])["prev"] == entry_digest(unchained[1])


# ============================================================
# A version seals the decisions that made it complete (ADR 0060)
# ============================================================

SESSION_LABEL = "Sessione 1 · 09/12/2026 09:14"
DECLARED = DecisionEntry(at=T2, session=SESSION_LABEL, subject="Gestione Fidi e Garanzie",
                         decision="Vista non disponibile", reason="Fido in istruttoria", operator=OPERATOR,
                         scope="vista")
ACCEPTED = DecisionEntry(at=T2, session=SESSION_LABEL, subject="Acquisizione g2",
                         decision="Lettura incompleta accettata", reason="Importo vuoto anche in banca",
                         operator=OPERATOR, scope="lettura")
SESSION_OUT = DecisionEntry(at=T2, session=SESSION_LABEL, subject=SESSION_LABEL,
                            decision="Sessione esclusa dalla pratica", reason="NDG diverso", operator=OPERATOR,
                            scope="sessione")


def _plan_sealed(ledger: PracticeLedger, decisions: list[DecisionEntry]) -> Planned:
    return ledger.plan_export(
        kind=KIND_COMPLETE, file=practice_file_name("31", ledger.next_version()), row={"tipo": "Mutuo"},
        labels={"tipo": "Tipo"}, fingerprint=FINGERPRINT, sessions=(SESSION_1,), grabs=(), blockers=(), at=T3,
        operator=OPERATOR, decisions=decisions)


def _sealed(decisions: list[DecisionEntry]) -> PracticeLedger:
    ledger = PracticeLedger("31")
    ledger.apply(_plan_sealed(ledger, decisions))
    return ledger


def test_version_seals_its_view_and_reading_decisions() -> None:
    ledger = _sealed([DECLARED, ACCEPTED, SESSION_OUT])

    assert build_history(ledger, ()).exports[0].decisions == (DECLARED, ACCEPTED)


def test_sealed_decisions_reload_with_the_ledger() -> None:
    planned = _plan_sealed(PracticeLedger("31"), [ACCEPTED])

    reloaded = PracticeLedger.load("31", dict(enumerate(planned.changes.values())))

    assert build_history(reloaded, ()).exports[0].decisions == (ACCEPTED,)


def test_version_reserved_before_the_seal_has_no_sealed_decisions() -> None:
    [data] = _plan_sealed(PracticeLedger("31"), [ACCEPTED]).changes.values()
    payload = json.loads(data)
    del payload["decisions"]
    entry = json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8")

    reloaded = PracticeLedger.load("31", {0: entry})

    assert build_history(reloaded, ()).exports[0].decisions is None


def test_sealed_decision_of_another_scope_is_refused() -> None:
    [data] = _plan_sealed(PracticeLedger("31"), [ACCEPTED]).changes.values()
    payload = json.loads(data)
    payload["decisions"][0][0] = "archivio"
    entry = json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8")

    with pytest.raises(ValueError):
        PracticeLedger.load("31", {0: entry})


def test_version_sheet_lists_the_accepted_reading(rome_time: None) -> None:
    sheet = version_sheet(build_history(_sealed([ACCEPTED]), ()), 1)

    assert _section(sheet, "Decisioni sulle letture").rows == ((
        "10/12/2026 11:02 (UTC+01:00)", SESSION_LABEL, "Acquisizione g2", "Lettura incompleta accettata",
        "Importo vuoto anche in banca", OPERATOR),)


def test_version_sheet_keeps_the_sealed_decisions_when_the_history_changes() -> None:
    later = ViewDecision(at=T1, job="a", page="Note da Richiesta", action="skip", reason="Altro motivo",
                         operator="Anna Bianchi")

    sheet = version_sheet(build_history(_sealed([DECLARED]), [PracticeSession(SESSION_1, "100", 2, T1, T2)],
                                        view_decisions=[later]), 1)

    assert [row[2] for row in _section(sheet, "Decisioni sulle viste").rows] == ["Gestione Fidi e Garanzie"]


def test_version_reserved_before_the_seal_lists_the_readings_closed_before_it() -> None:
    ledger = PracticeLedger("31")
    _reserve(ledger, at=T3)
    accepted = ReadingExclusion(at=T2, job="a", sequence=1, reason="Importo vuoto anche in banca", operator=OPERATOR,
                                accepted=True)

    sheet = version_sheet(build_history(ledger, [PracticeSession(SESSION_1, "100", 2, T1, T2)],
                                        reading_exclusions=[accepted]), 1)

    assert [row[2:5] for row in _section(sheet, "Decisioni sulle letture").rows] == [
        ("Cattura 2", "Lettura incompleta accettata", "Importo vuoto anche in banca")]
