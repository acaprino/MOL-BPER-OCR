"""Mandatory views of one practice across sessions: a time-ordered fold of captures and decisions (ADR 0056)."""

from __future__ import annotations

import app_paths
from capture_navigation import CaptureNavigation, ViewEvent, counts_as_view_capture, declared_mandatory_views, \
    missing_mandatory_views
from page_registry import PageRegistry
from practice_consolidation import PracticeEngine

START_1 = "2026-12-09T08:14:00.000000+00:00"
START_2 = "2026-12-10T10:02:00.000000+00:00"
SUBJECTS, CREDIT, NOTES = "Elenco Soggetti", "Gestione Fidi e Garanzie", "Note da Richiesta"
REQUIRED = (SUBJECTS, CREDIT, NOTES)


def _navigation() -> CaptureNavigation:
    return CaptureNavigation(PageRegistry.load(app_paths.templates_dir() / "prompts.json").acquirable("ml"))


def _shot(sequence: int, role: str, number: str | None, page: str, **values: str) -> dict:
    return {"_practice_view": role, "_practice_number": number, "_page_type": page, "_capture_sequence": sequence,
            "_capture_context": 0, "fields": {key: {"value": value, "confidence": 1.0} for key, value in values.items()}}


def _session_frames() -> list[dict]:
    subjects = {"ndg": "100", "ndg_1": "100", "denominazione_1": "Rossi Mario", "ruolo_1": "Intestatario"}
    return [
        _shot(0, "selection", "31", SUBJECTS, **subjects),
        dict(_shot(1, "detail", "31", CREDIT, n_fido="7"), _missing_required_fields=["importo_euro"]),
        _shot(2, "detail", "31", NOTES, note_della_richiesta="Nota"),
        _shot(3, "list", "31", "Risultato ricerca", ndg="100", stato="ISTRUTTORIA"),
        dict(_shot(4, "detail", "31", CREDIT), _unresolved_view=True),
    ]


def test_counts_as_view_capture_rejects_missing_required_fields() -> None:
    assert counts_as_view_capture({"_page_type": NOTES, "_missing_required_fields": ["note_della_richiesta"]}) is False


def test_incomplete_request_note_prompts_the_operator_to_expand_it() -> None:
    navigation = _navigation()
    navigation.update([*_session_frames()[:1], dict(_shot(1, "detail", "31", NOTES),
                                                   _missing_required_fields=["note_della_richiesta"])])

    state = navigation.snapshot(NOTES, "captured", 1)

    assert state["status"] == "review" and state["next_page"] == NOTES
    assert "Espandi" in state["action"] and "Nota della richiesta" in state["action"]


def test_note_digit_conflict_gives_specific_recapture_instructions() -> None:
    navigation = _navigation()
    conflict = dict(_shot(1, "detail", "31", NOTES), _note_digit_conflict=True,
                    _missing_required_fields=["note_della_richiesta"])
    navigation.update([_session_frames()[0], conflict])
    state = navigation.snapshot(NOTES, "captured", 1)
    assert state["status"] == "review" and state["next_page"] == NOTES
    assert "cifre" in state["action"].lower() and "riacquisisci" in state["action"].lower()


def test_counts_as_view_capture_rejects_an_unresolved_view() -> None:
    assert counts_as_view_capture({"_page_type": CREDIT, "_unresolved_view": True}) is False


def test_counts_as_view_capture_needs_a_page() -> None:
    assert counts_as_view_capture({"fields": {}}) is False


def test_counts_as_view_capture_accepts_a_complete_reading() -> None:
    assert counts_as_view_capture({"_page_type": NOTES, "_missing_required_fields": []}) is True


def test_navigation_refactor_keeps_coverage() -> None:
    navigation = _navigation()
    navigation.update(_session_frames(), [{"ndg": "pef:31", "page": NOTES, "action": "reopen", "sequence": 3}])

    assert navigation.mandatory_coverage(["31"])[0].missing == (
        "Risultato ricerca - Colonne estese", CREDIT, NOTES)


def test_mandatory_view_names_are_what_an_untouched_practice_misses() -> None:
    navigation = _navigation()

    assert navigation.mandatory_view_names() == navigation.mandatory_coverage(["31"])[0].missing


def test_fold_reopen_after_capture_marks_missing() -> None:
    events = [ViewEvent((START_1, 1, 0, 0), NOTES, "capture"), ViewEvent((START_1, 1, 0, 1), NOTES, "reopen")]

    assert missing_mandatory_views(REQUIRED, events) == REQUIRED


def test_fold_capture_in_later_session_satisfies_view() -> None:
    events = [ViewEvent((START_2, 2, 0, 0), NOTES, "capture"),
              ViewEvent((START_1, 1, 0, 0), NOTES, "capture"),
              ViewEvent((START_1, 1, 3, 1), NOTES, "reopen")]

    assert missing_mandatory_views(REQUIRED, events) == (SUBJECTS, CREDIT)


def test_fold_capture_in_flight_before_a_reopen_stays_superseded() -> None:
    # Submitted before the reopen (within its watermark), published after it.
    events = [ViewEvent(("2026-12-09T08:20:00.000000+00:00", 1, 6, 1), NOTES, "reopen"),
              ViewEvent(("2026-12-09T08:19:00.000000+00:00", 1, 6, 0), NOTES, "capture")]

    assert NOTES in missing_mandatory_views(REQUIRED, events)


def test_fold_matches_single_session_navigation() -> None:
    frames = _session_frames()
    decisions = [{"ndg": "pef:31", "page": NOTES, "action": "reopen", "sequence": 3}]
    navigation = _navigation()
    navigation.update(frames, decisions)
    assigned = PracticeEngine().merge(frames, {})
    captures = [ViewEvent((START_1, 1, seq, 0), frames[seq]["_page_type"], "capture")
                for seq, number in assigned.items() if number == "31" and counts_as_view_capture(frames[seq])]
    reopens = [ViewEvent((START_1, 1, decision["sequence"], 1), decision["page"], "reopen") for decision in decisions]

    assert missing_mandatory_views(navigation.mandatory_view_names(), captures + reopens) == (
        navigation.mandatory_coverage(["31"])[0].missing)


def test_fold_mandatory_skip_with_reason_counts_as_covered() -> None:
    events = [ViewEvent((START_1, 1, 2, 1), CREDIT, "skip", "Fido non ancora istruito")]

    assert missing_mandatory_views(REQUIRED, events) == (SUBJECTS, NOTES)


def test_fold_skip_without_reason_leaves_mandatory_view_missing() -> None:
    events = [ViewEvent((START_1, 1, 2, 1), CREDIT, "skip")]

    assert missing_mandatory_views(REQUIRED, events) == REQUIRED


def test_fold_restore_undoes_a_declaration() -> None:
    events = [ViewEvent((START_1, 1, 2, 1), CREDIT, "skip", "Fido non ancora istruito"),
              ViewEvent((START_2, 2, 0, 1), CREDIT, "restore")]

    assert CREDIT in missing_mandatory_views(REQUIRED, events)


def test_fold_restore_keeps_an_earlier_capture() -> None:
    events = [ViewEvent((START_1, 1, 0, 0), CREDIT, "capture"),
              ViewEvent((START_1, 1, 0, 1), CREDIT, "skip", "Doppione"),
              ViewEvent((START_1, 1, 1, 1), CREDIT, "restore")]

    assert CREDIT not in missing_mandatory_views(REQUIRED, events)


def test_fold_reopen_supersedes_a_declaration() -> None:
    events = [ViewEvent((START_1, 1, 2, 1), CREDIT, "skip", "Fido non ancora istruito"),
              ViewEvent((START_2, 2, 0, 1), CREDIT, "reopen")]

    assert CREDIT in missing_mandatory_views(REQUIRED, events)


def test_declared_views_list_mandatory_views_covered_only_by_a_declaration() -> None:
    events = [ViewEvent((START_1, 1, 2, 1), CREDIT, "skip", "Fido non ancora istruito"),
              ViewEvent((START_1, 1, 3, 1), NOTES, "skip", "Nessuna nota"),
              ViewEvent((START_2, 2, 0, 0), NOTES, "capture")]

    assert declared_mandatory_views(REQUIRED, events) == (CREDIT,)


def test_declared_views_omit_a_view_captured_before_its_declaration() -> None:
    events = [ViewEvent((START_1, 1, 0, 0), CREDIT, "capture"),
              ViewEvent((START_1, 1, 0, 1), CREDIT, "skip", "Doppione")]

    assert declared_mandatory_views(REQUIRED, events) == ()
