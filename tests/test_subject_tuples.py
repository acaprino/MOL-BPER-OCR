"""Subject rows of a practice merge per subject, never across subjects (ADR 0053)."""

from typing import Any, Dict, List, Optional, Tuple

from practice_consolidation import PracticeEngine, PracticeRecord, consolidate

Cell = Tuple[Optional[str], float]
Row = Tuple[Cell, Cell, Cell]


def _subjects(*rows: Row) -> Dict[str, Dict[str, Any]]:
    """Subject cells of one frame: rows[i] fills ndg_{i+1}, denominazione_{i+1}, ruolo_{i+1}."""
    fields: Dict[str, Dict[str, Any]] = {}
    for slot, row in enumerate(rows, start=1):
        for prefix, (value, confidence) in zip(("ndg", "denominazione", "ruolo"), row):
            fields[f"{prefix}_{slot}"] = {"value": value, "confidence": confidence}
    return fields


def _legacy(*rows: Row) -> Dict[str, Any]:
    fields = {"ndg": {"value": "100", "confidence": 1.0}, **_subjects(*rows)}
    return {"fields": fields, "_page_type": "Elenco Soggetti", "_status": "OK"}


def _live(sequence: int, view: str, *rows: Row) -> Dict[str, Any]:
    frame = _legacy(*rows)
    frame.update({"_practice_view": view, "_practice_number": "42", "_practice_number_source": "dettaglio",
                  "_capture_context": 0, "_capture_sequence": sequence})
    return frame


def _tuples(record: PracticeRecord) -> List[Tuple[Any, Any, Any]]:
    return [tuple(record.fields[f"{prefix}_{slot}"]["value"] for prefix in ("ndg", "denominazione", "ruolo"))
            for slot in range(1, 5)]


ROSSI: Row = (("111", 0.80), ("ROSSI", 0.95), ("Intestatario", 0.90))
BIANCHI: Row = (("222", 0.80), ("BIANCHI", 0.95), ("Garante", 0.90))
EMPTY: Row = ((None, 0.0), (None, 0.0), (None, 0.0))


def test_live_subject_rows_shifted_between_frames_keep_their_observed_tuples() -> None:
    first = _live(0, "selection", ROSSI, BIANCHI)
    shifted = _live(1, "detail", (("222", 0.90), ("BIANCHI", 0.70), ("Garante", 0.85)),
                    ((None, 0.0), ("ROSSI", 0.70), (None, 0.0)))
    engine = PracticeEngine()
    engine.merge([first, shifted], {})
    (record,) = engine.records()
    assert _tuples(record) == [("111", "ROSSI", "Intestatario"), ("222", "BIANCHI", "Garante"),
                               (None, None, None), (None, None, None)]


def test_legacy_subject_rows_shifted_between_frames_keep_their_observed_tuples() -> None:
    shifted = _legacy((("222", 0.90), ("BIANCHI", 0.70), ("Garante", 0.85)), EMPTY)
    (record,) = consolidate([_legacy(ROSSI, BIANCHI), shifted])
    assert _tuples(record)[:2] == [("111", "ROSSI", "Intestatario"), ("222", "BIANCHI", "Garante")]


def test_complementary_partial_readings_of_one_subject_fill_its_row() -> None:
    name_only = (("111", 0.90), ("ROSSI", 0.90), (None, 0.0))
    role_only = (("111", 0.90), (None, 0.0), ("Intestatario", 0.90))
    (record,) = consolidate([_legacy(name_only), _legacy(role_only)])
    assert _tuples(record)[0] == ("111", "ROSSI", "Intestatario")


def test_each_cell_of_a_known_subject_keeps_its_most_confident_reading() -> None:
    uneven = (("111", 0.99), ("ROSSI", 0.99), ("Garante", 0.40))
    steady = (("111", 0.70), ("ROSSI MARIO", 0.70), ("Intestatario", 0.70))
    (record,) = consolidate([_legacy(uneven), _legacy(steady)])
    assert _tuples(record)[0] == ("111", "ROSSI", "Intestatario")


def test_a_weaker_reading_of_a_known_subject_leaves_its_row_unchanged() -> None:
    weaker = (("111", 0.50), ("ROSSO", 0.50), ("Garante", 0.50))
    (record,) = consolidate([_legacy(ROSSI), _legacy(weaker)])
    assert _tuples(record)[0] == ("111", "ROSSI", "Intestatario")


def test_a_misread_subject_ndg_is_replaced_by_a_later_confident_reading_of_the_same_name() -> None:
    def row(ndg: str, name: str, confidence: float = 0.99) -> Row:
        return ((ndg, confidence), (name, 0.99), ("Garante", 0.99))

    misread = _legacy(row("111", "A"), row("2Z2", "B", 0.30), row("333", "C"), row("444", "D"))
    confident = _legacy(row("111", "A"), row("222", "B"), row("333", "C"), row("444", "D"))
    (record,) = consolidate([misread, confident])
    assert [subject[:2] for subject in _tuples(record)] == [("111", "A"), ("222", "B"), ("333", "C"), ("444", "D")]


def test_a_misread_subject_ndg_does_not_list_the_same_person_twice() -> None:
    def row(ndg: str, name: str, confidence: float = 0.99) -> Row:
        return ((ndg, confidence), (name, 0.99), ("Garante", 0.99))

    misread = _legacy(row("111", "A"), row("2Z2", "B", 0.30), row("333", "C"))
    confident = _legacy(row("111", "A"), row("222", "B"), row("333", "C"))
    (record,) = consolidate([misread, confident])
    assert [subject[:2] for subject in _tuples(record)] == [("111", "A"), ("222", "B"), ("333", "C"), (None, None)]


def test_homonyms_read_in_one_frame_remain_distinct_subjects() -> None:
    father = (("111", 0.99), ("ROSSI MARIO", 0.99), ("Intestatario", 0.99))
    son = (("555", 0.99), ("ROSSI MARIO", 0.99), ("Garante", 0.99))
    (record,) = consolidate([_legacy(father), _legacy(father, son)])
    assert _tuples(record)[:2] == [("111", "ROSSI MARIO", "Intestatario"), ("555", "ROSSI MARIO", "Garante")]


def test_subject_ndg_written_differently_identifies_the_same_subject() -> None:
    dotted = (("0.111", 0.99), ("ROSSI MARIO", 0.99), ("Intestatario", 0.99))
    (record,) = consolidate([_legacy(ROSSI), _legacy(dotted)])
    assert _tuples(record)[:2] == [("0.111", "ROSSI MARIO", "Intestatario"), (None, None, None)]


def test_a_row_without_ndg_is_dropped_when_a_subject_with_ndg_is_known() -> None:
    anonymous = ((None, 0.0), ("VERDI", 0.99), ("Garante", 0.99))
    (record,) = consolidate([_legacy(ROSSI), _legacy(EMPTY, anonymous)])
    assert _tuples(record)[:2] == [("111", "ROSSI", "Intestatario"), (None, None, None)]


def test_rows_without_ndg_are_kept_when_no_subject_ndg_was_read() -> None:
    anonymous = ((None, 0.0), ("VERDI", 0.90), ("Garante", 0.90))
    (record,) = consolidate([_legacy(anonymous)])
    assert _tuples(record)[0] == (None, "VERDI", "Garante")


def test_subjects_keep_the_order_in_which_they_were_first_seen() -> None:
    (record,) = consolidate([_legacy(BIANCHI), _legacy(ROSSI, BIANCHI)])
    assert [row[0] for row in _tuples(record)[:2]] == ["222", "111"]


def test_a_subject_cell_correction_wins_over_the_merged_tuple() -> None:
    (record,) = consolidate([_legacy(ROSSI), _legacy(BIANCHI, ROSSI)], {"100": {"ruolo_1": "Coobbligato"}})
    field = record.fields["ruolo_1"]
    assert (field["value"], field["original_value"], field["corrected"]) == ("Coobbligato", "Intestatario", True)


def test_a_homonym_listed_before_a_known_subject_remains_a_distinct_subject() -> None:
    father = (("111", 0.99), ("ROSSI MARIO", 0.99), ("Intestatario", 0.99))
    son = (("555", 0.99), ("ROSSI MARIO", 0.99), ("Garante", 0.99))
    (record,) = consolidate([_legacy(father), _legacy(son, father)])
    assert _tuples(record)[:2] == [("111", "ROSSI MARIO", "Intestatario"), ("555", "ROSSI MARIO", "Garante")]


def test_a_new_subject_read_twice_in_one_frame_takes_one_row() -> None:
    twice = _legacy(ROSSI, (("111", 0.99), ("ROSSI", 0.60), (None, 0.0)))
    (record,) = consolidate([twice])
    assert _tuples(record)[:2] == [("111", "ROSSI", "Intestatario"), (None, None, None)]
