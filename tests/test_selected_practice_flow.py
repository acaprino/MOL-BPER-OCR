"""Visible practice selection, ordered OCR and the operator's workbook."""

import logging
from pathlib import Path

import pytest
from openpyxl import load_workbook
from PIL import Image

from capture_navigation import CaptureNavigation
from excel_export import build_columns, write_workbook
from header_signature import header_signature, signature_to_string
from page_registry import PageDef
from practice_consolidation import PracticeEngine

ARCHIVE = Path(__file__).resolve().parents[1] / "data" / "dataset" / "pratiche"

# Two pixel-stable practices drawn at the same scale (see test_header_signature.py):
# every page of one compares as the same practice, any page of the other as different.
SUBJECTS_A, CREDIT_A, NOTES_A = "52068422/soggetti-01", "52068422/gestione-fidi-01", "52068422/note-01"
NOTES_B = "52102599/note-01"
# A third practice at the same scale, different from both A and B.
NOTES_C = "51185037/note-01"


def shot(role: str, number: str | None, page: str, **values: str) -> dict:
    return {"_practice_view": role, "_practice_number": number, "_page_type": page,
            "fields": {key: {"value": value, "confidence": 1.0} for key, value in values.items()}}


def header_of(screen: str) -> str:
    """Serialized header signature of an archive screenshot, as the capture worker sends it."""
    with Image.open(ARCHIVE / f"{screen}.png") as image:
        signature = header_signature(image.convert("RGB"))
    assert signature is not None
    return signature_to_string(signature)


def seen(frame: dict, screen: str | None = None) -> dict:
    """A frame of capture context 0, with the header of an archive screenshot when given."""
    extra = {"_header_signature": header_of(screen)} if screen else {}
    return dict(frame, _capture_context=0, **extra)


def test_browsing_results_keeps_the_current_practice_until_a_detail_opens() -> None:
    engine = PracticeEngine()
    frames = [shot("selection", "31", "Fidi", ndg="100"),
              shot("list", "42", "Elenco", ndg="200"),
              shot("list", "42", "Colonne", creazione="oggi")]
    engine.merge(frames, {})
    assert [row.ndg for row in engine.records(exportable_only=True)] == ["100"]
    engine.merge([shot("selection", "42", "Soggetti", ndg="200")], {})
    assert [row.fields["creazione"]["value"] for row in engine.records()] == [None, "oggi"]


def test_excluded_list_reading_preserves_the_ndg_disagreement_on_replay() -> None:
    frames = [
        dict(shot("list", "31", "Elenco", ndg="100"), _capture_sequence=0, _capture_context=0),
        dict(shot("list", "31", "Elenco", ndg="200"), _capture_sequence=1, _capture_context=1),
        dict(shot("selection", "31", "Note", note_della_richiesta="Nota verificata"),
             _capture_sequence=2, _capture_context=2),
    ]
    assert PracticeEngine().merge(frames, {}) == {2: "31"}
    frames[0]["_operator_excluded"] = True
    recovered = PracticeEngine()

    assert recovered.merge(frames, {}) == {2: "31"}
    assert recovered.records()[0].ndg is None


def test_anonymous_note_after_failed_new_selection_waits_for_its_own_header(tmp_path: Path) -> None:
    engine = PracticeEngine()
    engine.merge([shot("selection", "31", "Fidi", ndg="100"),
                  dict(shot("selection", None, "Soggetti"), _status="ERROR"),
                  shot("detail", None, "Note", note_della_richiesta="Solo B")], {})
    path = tmp_path / "pratiche.xlsx"
    write_workbook(engine.records(exportable_only=True), build_columns(), str(path))
    workbook = load_workbook(path)
    try:
        assert "Solo B" not in next(workbook.active.iter_rows(min_row=3, values_only=True))
    finally:
        workbook.close()
    engine.merge([shot("detail", "42", "Soggetti", ndg="200")], {})
    assert [(row.ndg, row.fields["note_della_richiesta"]["value"]) for row in engine.records()] == [
        ("100", None), ("200", "Solo B")]


def test_a_third_selection_cannot_claim_an_unidentified_previous_note() -> None:
    engine = PracticeEngine()
    engine.merge([shot("selection", None, "Note", note_della_richiesta="Solo B"),
                  shot("selection", "53", "Soggetti", ndg="300")], {})
    assert engine.records()[0].fields["note_della_richiesta"]["value"] is None


def test_two_selected_files_of_one_customer_have_independent_edits() -> None:
    engine = PracticeEngine()
    engine.merge([shot("selection", "31", "Note", ndg="100", tipo="A"),
                  shot("selection", "42", "Note", ndg="100", tipo="B")], {})
    first, second = engine.records()
    engine.refresh(second.edit_key, {second.edit_key: {"tipo": "Corretto"}})
    assert [row.fields["tipo"]["value"] for row in engine.records()] == ["A", "Corretto"]
    assert first.edit_key != second.edit_key


def test_failed_selection_clears_old_checklist_before_any_new_identity() -> None:
    pages = [PageDef(name, i, f"screen {i}", name) for i, name in [(1, "Elenco"), (4, "Soggetti"), (9, "Note")]]
    nav = CaptureNavigation(pages)
    frames = [shot("selection", "31", "Note", ndg="100"), shot("list", "42", "Elenco", ndg="100")]
    nav.update(frames)
    assert nav.captured == {"Note"}
    frames.append(dict(shot("selection", None, "Soggetti"), _status="ERROR"))
    nav.update(frames)
    assert nav.ndg is None and not nav.captured
    frames.append(shot("detail", "42", "Soggetti", ndg="100"))
    nav.update(frames)
    assert nav.captured == {"Elenco", "Soggetti"}


def test_an_unobserved_switch_cannot_assign_an_anonymous_note_to_either_file() -> None:
    engine = PracticeEngine()
    engine.merge([shot("selection", "31", "Fidi", ndg="100"),
                  shot("detail", None, "Note", note_della_richiesta="Incerta")], {})
    assert engine.records()[0].fields["note_della_richiesta"]["value"] is None
    engine.merge([shot("detail", "42", "Soggetti", ndg="100")], {})
    assert [row.fields["note_della_richiesta"]["value"] for row in engine.records()] == [None, None]


def test_return_to_the_same_file_confirms_an_intermediate_note() -> None:
    engine = PracticeEngine()
    engine.merge([shot("selection", "31", "Fidi", ndg="100"),
                  shot("detail", None, "Note", note_della_richiesta="Nota A"),
                  shot("detail", "31", "Fidi", ndg="100")], {})
    assert engine.records()[0].fields["note_della_richiesta"]["value"] == "Nota A"


def test_an_unmapped_live_template_cannot_fall_back_to_an_old_ndg() -> None:
    engine = PracticeEngine()
    engine.merge([{"fields": {"ndg": {"value": "100"}}},
                  shot("unknown", None, "Pagina personalizzata", note_della_richiesta="Incerta")], {})
    assert engine.records()[0].fields["note_della_richiesta"]["value"] is None


def test_reopening_a_file_in_progress_restores_only_its_own_next_step() -> None:
    pages = [PageDef(name, i, f"screen {i}", name) for i, name in [(4, "Soggetti"), (5, "Fidi"), (9, "Note")]]
    nav = CaptureNavigation(pages)
    frames = [shot("selection", "31", "Soggetti", ndg="100"),
              shot("detail", "42", "Note", ndg="100"),
              shot("selection", "31", "Fidi", ndg="100")]
    nav.update(frames)
    state = nav.snapshot("Fidi", "captured", 2)
    assert state["resumed_practice"] == "31" and state["next_page"] == "Note"
    assert state["captured"] == ["Soggetti", "Fidi"]


def test_unverified_jump_does_not_change_the_previous_practices_skipped_views() -> None:
    subjects = PageDef("Soggetti", 4, "screen 4", "soggetti")
    credit = PageDef("Fidi", 5, "screen 5", "fidi")
    notes = PageDef("Note", 9, "screen 9", "note")
    nav = CaptureNavigation([subjects, credit, notes])
    frames = [shot("selection", "31", subjects.name, ndg="100")]
    nav.update(frames)
    provisional = nav.observe_screen(notes, paused=False, awaiting_selection=False, confirmed=False)
    assert nav.snapshot(notes.name, "observed", None, observation=provisional)["skipped"] == [credit.name]

    frames.extend([shot("selection", "42", notes.name, ndg="200"),
                   shot("selection", "31", subjects.name, ndg="100")])
    nav.update(frames)
    state = nav.snapshot(subjects.name, "captured", 2)
    assert state["captured"] == [subjects.name]
    assert state["skipped"] == []


def test_pause_preserves_checklist_for_a_verified_practice_without_an_ndg() -> None:
    subjects = PageDef("Soggetti", 4, "screen 4", "soggetti")
    notes = PageDef("Note", 9, "screen 9", "note")
    nav = CaptureNavigation([subjects, notes])
    nav.update([shot("selection", "31", subjects.name)])
    nav.observe_screen(subjects, paused=False, awaiting_selection=False, confirmed=True)
    nav.observe_screen(None, paused=True, awaiting_selection=False, confirmed=False)

    state = nav.snapshot(None, "paused", None)
    assert state["practice_number"] == "31"
    assert state["workflow_status"] == "paused"
    assert state["current_step"] == "screen 4"
    assert state["captured"] == [subjects.name]
    assert state["missing"] == [notes.name]


def test_a_conflicting_customer_in_another_window_cannot_overwrite_a_known_file() -> None:
    engine = PracticeEngine()
    engine.merge([shot("selection", "31", "Soggetti", ndg="100"),
                  shot("selection", "31", "Note", ndg="200", note_della_richiesta="Incerta"),
                  shot("detail", "31", "Note", note_della_richiesta="Ancora incerta")], {})
    assert [(r.ndg, r.fields["note_della_richiesta"]["value"]) for r in engine.records()] == [("100", None)]


def test_partial_headers_from_incompatible_customers_cannot_validate_each_other() -> None:
    engine = PracticeEngine()
    engine.merge([shot("selection", "31", "Fidi", ndg="100"),
                  shot("selection", None, "Soggetti", ndg="200"),
                  shot("detail", None, "Note", note_della_richiesta="Solo B"),
                  shot("detail", "31", "Fidi")], {})
    assert engine.records()[0].fields["note_della_richiesta"]["value"] is None


def test_anonymous_data_cannot_cross_its_capture_context_even_when_the_same_file_reopens() -> None:
    engine = PracticeEngine()
    engine.merge([dict(shot("selection", "31", "Fidi", ndg="100"), _capture_context=0),
                  dict(shot("detail", None, "Note", note_della_richiesta="Incerta"), _capture_context=0),
                  dict(shot("detail", "31", "Fidi", ndg="100"), _capture_context=2)], {})
    assert engine.records()[0].fields["note_della_richiesta"]["value"] is None


def test_a_screenshot_bound_to_another_practice_cannot_write_business_fields() -> None:
    engine = PracticeEngine()
    engine.merge([dict(shot("selection", "31", "Fidi", ndg="100"), _capture_context=0),
                  dict(shot("detail", "42", "Note", note_della_richiesta="Dubbia"),
                       _capture_context=0, _capture_practice="31"),
                  dict(shot("selection", "42", "Fidi", ndg="200"), _capture_context=2)], {})
    assert [r.fields["note_della_richiesta"]["value"] for r in engine.records()] == [None, None]


def test_a_provisional_context_cannot_be_claimed_by_two_headers_from_the_same_vdi() -> None:
    engine = PracticeEngine()
    engine.merge([dict(shot("selection", "31", "Fidi", ndg="100"), _capture_context=0),
                  dict(shot("detail", "42", "Note", note_della_richiesta="Dubbia"), _capture_context=0),
                  dict(shot("detail", None, "Note", note_della_richiesta="Da verificare"), _capture_context=0),
                  dict(shot("detail", "42", "Soggetti", ndg="200"), _capture_context=0)], {})
    assert [(r.practice_number, r.fields["note_della_richiesta"]["value"]) for r in engine.records()] == [("31", None)]


def test_disputed_screen_closes_context_before_anonymous_fields_can_be_merged() -> None:
    engine = PracticeEngine()
    engine.merge([
        dict(shot("selection", "31", "Fidi", ndg="100"), _capture_context=0),
        dict(shot("detail", None, "Note", note_della_richiesta="Dubbia"), _capture_context=0),
        dict(shot("detail", None, "Fidi"), _capture_context=0, _practice_context_conflict=True),
        dict(shot("detail", "31", "Fidi", ndg="100"), _capture_context=0),
    ], {})

    assert engine.context_closed(0)
    assert engine.records()[0].fields["note_della_richiesta"]["value"] is None


def test_note_under_another_practices_header_is_not_attached_on_return() -> None:
    engine = PracticeEngine()
    engine.merge([seen(shot("selection", "31", "Soggetti", ndg="100"), SUBJECTS_A),
                  seen(shot("detail", None, "Note", note_della_richiesta="Nota B"), NOTES_B),
                  seen(shot("detail", "31", "Fidi", ndg="100"), CREDIT_A)], {})
    assert engine.records()[0].fields["note_della_richiesta"]["value"] is None


def test_note_under_the_same_practices_header_is_attached_on_return() -> None:
    engine = PracticeEngine()
    engine.merge([seen(shot("selection", "31", "Soggetti", ndg="100"), SUBJECTS_A),
                  seen(shot("detail", None, "Note", note_della_richiesta="Nota A"), NOTES_A),
                  seen(shot("detail", "31", "Fidi", ndg="100"), CREDIT_A)], {})
    assert engine.records()[0].fields["note_della_richiesta"]["value"] == "Nota A"


def test_segment_holding_another_practices_header_is_dropped_whole() -> None:
    engine = PracticeEngine()
    engine.merge([seen(shot("selection", "31", "Soggetti", ndg="100"), SUBJECTS_A),
                  seen(shot("detail", None, "Note", note_della_richiesta="Nota B"), NOTES_B),
                  seen(shot("detail", None, "Fidi", descrizione="Senza testata")),
                  seen(shot("detail", "31", "Fidi", ndg="100"), CREDIT_A)], {})
    fields = engine.records()[0].fields
    assert (fields["note_della_richiesta"]["value"], fields["descrizione"]["value"]) == (None, None)


def test_another_practices_header_is_refused_beside_a_confirmed_frame() -> None:
    engine = PracticeEngine()
    engine.merge([seen(shot("selection", "31", "Soggetti", ndg="100"), SUBJECTS_A),
                  seen(shot("detail", None, "Note", note_della_richiesta="Nota A"), NOTES_A),
                  seen(shot("detail", None, "Note", descrizione="Di B"), NOTES_B),
                  seen(shot("detail", "31", "Fidi", ndg="100"), CREDIT_A)], {})
    fields = engine.records()[0].fields
    assert (fields["note_della_richiesta"]["value"], fields["descrizione"]["value"]) == ("Nota A", None)


def test_a_matching_header_cannot_attach_an_unverified_conflicting_ndg() -> None:
    opening = seen(shot("selection", "31", "Soggetti", ndg="100"), SUBJECTS_A)
    opening["fields"]["ndg"]["confidence"] = 0.8
    unverified = seen(shot("detail", None, "Note", ndg="101", note_della_richiesta="Nota incompatibile"), NOTES_A)
    unverified["_practice_identity_unverified"] = True
    verified = seen(shot("detail", "31", "Fidi", ndg="100"), CREDIT_A)
    verified["fields"]["ndg"]["confidence"] = 0.9

    engine = PracticeEngine()
    engine.merge([opening, unverified, verified], {})

    row, = engine.records()
    assert row.ndg == "100"
    assert row.fields["note_della_richiesta"]["value"] is None


def test_a_numberless_note_with_a_matching_owned_header_can_publish_before_a_switch() -> None:
    note = seen(shot("detail", None, "Note", note_della_richiesta="Nota A"), NOTES_A)
    note.update(_practice_identity_unverified=True, _capture_practice="31")
    engine = PracticeEngine()
    engine.merge([
        seen(shot("selection", "31", "Soggetti", ndg="100"), SUBJECTS_A),
        note,
        dict(shot("selection", "42", "Soggetti", ndg="100"), _capture_context=2),
    ], {})

    assert [(row.practice_number, row.fields["note_della_richiesta"]["value"]) for row in engine.records()] == [
        ("31", "Nota A"), ("42", None),
    ]


def test_a_confirmed_frame_does_not_vouch_for_a_headerless_frame_beside_another_header() -> None:
    engine = PracticeEngine()
    engine.merge([seen(shot("selection", "31", "Soggetti", ndg="100"), SUBJECTS_A),
                  seen(shot("detail", None, "Note", note_della_richiesta="Nota A"), NOTES_A),
                  seen(shot("detail", None, "Note", tipo="Di B"), NOTES_B),
                  seen(shot("detail", None, "Fidi", descrizione="Senza testata")),
                  seen(shot("detail", "31", "Fidi", ndg="100"), CREDIT_A)], {})
    fields = engine.records()[0].fields
    assert (fields["note_della_richiesta"]["value"], fields["tipo"]["value"], fields["descrizione"]["value"]) == (
        "Nota A", None, None)


def test_a_different_header_is_not_trusted_once_the_practices_own_headers_disagree() -> None:
    # Two numbered frames of 31 compare as different: this capture is resampled
    # between frames, so "different" proves nothing and anonymous frames join as before.
    engine = PracticeEngine()
    engine.merge([seen(shot("selection", "31", "Soggetti", ndg="100"), SUBJECTS_A),
                  seen(shot("detail", "31", "Note", ndg="100"), NOTES_B),
                  seen(shot("detail", None, "Note", note_della_richiesta="Nota"), NOTES_C),
                  seen(shot("detail", "31", "Fidi", ndg="100"), CREDIT_A)], {})
    assert engine.records()[0].fields["note_della_richiesta"]["value"] == "Nota"


def test_capture_navigation_does_not_log_header_refusals(caplog: pytest.LogCaptureFixture) -> None:
    # The engine logs each refusal once; the navigation replays the same frames.
    pages = [PageDef(name, i, f"screen {i}", name) for i, name in [(4, "Soggetti"), (5, "Fidi"), (9, "Note")]]
    nav = CaptureNavigation(pages)
    with caplog.at_level(logging.WARNING):
        nav.update([seen(shot("selection", "31", "Soggetti", ndg="100"), SUBJECTS_A),
                    seen(shot("detail", None, "Note", note_della_richiesta="Nota B"), NOTES_B),
                    seen(shot("detail", "31", "Fidi", ndg="100"), CREDIT_A)])
    assert [record for record in caplog.records if "header_signature" in record.getMessage()] == []


def test_navigation_fed_only_the_new_results_matches_a_full_replay() -> None:
    pages = [PageDef(name, i, f"screen {i}", name) for i, name in [(1, "Elenco"), (4, "Soggetti"), (9, "Note")]]
    frames = [shot("selection", "31", "Soggetti", ndg="100"),
              shot("detail", None, "Note", note_della_richiesta="Nota"),
              shot("list", "42", "Elenco", ndg="200"),
              shot("selection", "42", "Soggetti", ndg="200")]
    replay = CaptureNavigation(pages)
    replay.update(frames)
    incremental = CaptureNavigation(pages)

    for frame in frames:
        incremental.extend([frame])

    assert incremental.published == replay.published == len(frames)
    assert incremental.snapshot("Soggetti", "captured", 3) == replay.snapshot("Soggetti", "captured", 3)
