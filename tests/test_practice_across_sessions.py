"""One row per PEF practice, merged from the readings of every session that captured it (ADR 0056)."""

from __future__ import annotations

from practice_consolidation import PracticeEngine, PracticeRecord, consolidate_practice

START_1 = "2026-12-09T08:14:00.000000+00:00"
START_2 = "2026-12-10T10:02:00.000000+00:00"


def _shot(sequence: int, role: str, number: str | None, page: str, confidence: float = 1.0, **values: str) -> dict:
    return {"_practice_view": role, "_practice_number": number, "_page_type": page, "_capture_sequence": sequence,
            "_capture_context": 0, "_status": "OK",
            "fields": {key: {"value": value, "confidence": confidence} for key, value in values.items()}}


def _value(record: PracticeRecord | None, key: str) -> object:
    assert record is not None
    return record.fields[key]["value"]


def test_single_session_consolidation_equals_engine() -> None:
    frames = [
        _shot(0, "list", "31", "Risultato ricerca", ndg="100", stato="ISTRUTTORIA", tipo="Mutuo"),
        _shot(1, "selection", "31", "Elenco Soggetti", ndg="100", ndg_1="100", denominazione_1="Rossi Mario",
              ruolo_1="Intestatario"),
        _shot(2, "detail", None, "Note da Richiesta", note_della_richiesta="Nota A"),
        _shot(3, "detail", "31", "Gestione Fidi e Garanzie", n_fido="7", importo_euro="1.000,00"),
        _shot(4, "list", "31", "Risultato ricerca", stato="DELIBERATA"),
        _shot(5, "selection", "42", "Elenco Soggetti", ndg="200"),
    ]
    corrections = {"pef:31": {"tipo": "Mutuo casa"}}
    engine = PracticeEngine()
    assigned = engine.merge(frames, corrections)
    readings = [((START_1, 1, seq), frames[seq]) for seq, number in assigned.items() if number == "31"]

    record = consolidate_practice("31", readings, corrections["pef:31"])

    assert record == next(row for row in engine.records() if row.practice_number == "31")


def test_practice_without_readings_has_no_record() -> None:
    assert consolidate_practice("31", [], {}) is None


def test_two_sessions_fill_complementary_fields() -> None:
    readings = [((START_1, 1, 0), _shot(0, "selection", "31", "Note da Richiesta", ndg="100",
                                        note_della_richiesta="Nota")),
                ((START_2, 2, 0), _shot(0, "selection", "31", "Gestione Fidi e Garanzie", ndg="100", n_fido="7"))]

    record = consolidate_practice("31", readings, {})

    assert (_value(record, "note_della_richiesta"), _value(record, "n_fido"), record.frame_count) == ("Nota", "7", 2)


def test_most_recent_session_wins_over_an_equally_confident_older_one() -> None:
    readings = [((START_1, 1, 0), _shot(0, "selection", "31", "Note da Richiesta", 0.9, ndg="100", tipo="A")),
                ((START_2, 2, 0), _shot(0, "selection", "31", "Note da Richiesta", 0.9, ndg="100", tipo="B"))]

    assert _value(consolidate_practice("31", readings, {}), "tipo") == "B"


def test_most_recent_session_wins_over_a_more_confident_older_one() -> None:
    readings = [((START_1, 1, 0), _shot(0, "selection", "31", "Note da Richiesta", 0.99, ndg="100", tipo="A")),
                ((START_2, 2, 0), _shot(0, "selection", "31", "Note da Richiesta", 0.6, ndg="100", tipo="B"))]

    assert _value(consolidate_practice("31", readings, {}), "tipo") == "B"


def test_within_a_session_pick_best_still_chooses() -> None:
    readings = [((START_1, 1, 0), _shot(0, "selection", "31", "Note da Richiesta", 0.99, ndg="100", tipo="A")),
                ((START_1, 1, 1), _shot(1, "selection", "31", "Note da Richiesta", 0.6, ndg="100", tipo="B"))]

    assert _value(consolidate_practice("31", readings, {}), "tipo") == "A"


def test_stato_follows_acquisition_time_across_sessions() -> None:
    # Session 1 was resumed after session 2: its list reading is the most recent one.
    readings = [((START_1, 1, 0), _shot(0, "selection", "31", "Elenco Soggetti", ndg="100")),
                (("2026-12-11T09:00:00.000000+00:00", 1, 4),
                 _shot(4, "list", "31", "Risultato ricerca", stato="DELIBERATA")),
                (("2026-12-10T10:05:00.000000+00:00", 2, 1),
                 _shot(1, "list", "31", "Risultato ricerca", stato="ISTRUTTORIA"))]

    assert _value(consolidate_practice("31", readings, {}), "stato") == "DELIBERATA"


def test_subject_rows_merge_by_ndg_across_sessions() -> None:
    readings = [((START_1, 1, 0), _shot(0, "selection", "31", "Elenco Soggetti", ndg="100", ndg_1="500",
                                        denominazione_1="Rossi Mario")),
                ((START_2, 2, 0), _shot(0, "selection", "31", "Elenco Soggetti", ndg="100", ndg_1="600",
                                        denominazione_1="Bianchi Anna", ndg_2="500", ruolo_2="Garante"))]

    record = consolidate_practice("31", readings, {})

    assert [(_value(record, f"ndg_{slot}"), _value(record, f"denominazione_{slot}"), _value(record, f"ruolo_{slot}"))
            for slot in (1, 2)] == [("500", "Rossi Mario", "Garante"), ("600", "Bianchi Anna", None)]


def test_cross_session_correction_keeps_the_extracted_value() -> None:
    readings = [((START_1, 1, 0), _shot(0, "selection", "31", "Note da Richiesta", ndg="100", tipo="Mutuo"))]

    field = consolidate_practice("31", readings, {"tipo": "Mutuo casa"}).fields["tipo"]

    assert (field["value"], field["original_value"]) == ("Mutuo casa", "Mutuo")


def test_cross_session_record_is_not_excluded() -> None:
    readings = [((START_1, 1, 0), _shot(0, "selection", "31", "Note da Richiesta", ndg="100"))]

    assert consolidate_practice("31", readings, {}).excluded_reason is None


def test_scrolling_to_another_credit_does_not_replace_the_amount_of_the_first() -> None:
    first = _shot(0, "selection", "31", "Gestione Fidi e Garanzie", ndg="100",
                  n_fido="F1", rapporto="00001", descrizione="Mutuo", importo_euro="100")
    first["fields"]["importo_euro"]["confidence"] = 0.8
    second = _shot(1, "detail", "31", "Gestione Fidi e Garanzie", n_fido="F2", rapporto="00002",
                   descrizione="Prestito", importo_euro="900")
    engine = PracticeEngine()
    engine.merge([first, second], {})
    (record,) = engine.records()

    assert (_value(record, "n_fido"), _value(record, "importo_euro")) == ("F1", "100")
    assert record == consolidate_practice("31", [((START_1, 1, 0), first), ((START_1, 1, 1), second)], {})


def test_same_credit_number_with_a_different_account_cannot_supply_a_missing_cell() -> None:
    first = _shot(0, "selection", "31", "Fidi", n_fido="F1", rapporto="001", descrizione="Mutuo", importo_euro="100")
    second = _shot(1, "detail", "31", "Fidi", n_fido="F1", rapporto="01", scadenza="2030")
    record = consolidate_practice("31", [((START_1, 1, 0), first), ((START_1, 1, 1), second)], {})

    assert (_value(record, "rapporto"), _value(record, "scadenza")) == ("001", None)


def test_new_session_with_a_different_credit_cannot_inherit_the_previous_accounts_fields() -> None:
    first = _shot(0, "selection", "31", "Fidi", n_fido="F1", rapporto="001", importo_euro="100")
    second = _shot(0, "selection", "31", "Fidi", n_fido="F2", importo_euro="500")
    record = consolidate_practice("31", [((START_1, 1, 0), first), ((START_2, 2, 0), second)], {})

    assert (_value(record, "n_fido"), _value(record, "rapporto"), _value(record, "importo_euro")) == ("F2", None, "500")


def test_same_credit_keeps_complementary_fields_and_latest_amount_across_sessions() -> None:
    first = _shot(0, "selection", "31", "Fidi", n_fido="F1", rapporto="001", importo_euro="100")
    second = _shot(0, "selection", "31", "Fidi", 0.6, n_fido="F1", importo_euro="500")
    record = consolidate_practice("31", [((START_1, 1, 0), first), ((START_2, 2, 0), second)], {})

    assert (_value(record, "rapporto"), _value(record, "importo_euro")) == ("001", "500")


def test_complete_credit_reading_replaces_an_incomplete_row_of_another_credit() -> None:
    first = _shot(0, "selection", "31", "Fidi", n_fido="F1", rapporto="001")
    second = _shot(1, "detail", "31", "Fidi", n_fido="F2", descrizione="Mutuo", importo_euro="500")
    record = consolidate_practice("31", [((START_1, 1, 0), first), ((START_1, 1, 1), second)], {})

    assert (_value(record, "n_fido"), _value(record, "rapporto"), _value(record, "importo_euro")) == ("F2", None, "500")


def test_extra_columns_of_a_different_credit_cannot_displace_the_complete_first_credit() -> None:
    first = _shot(0, "selection", "31", "Fidi", n_fido="F1", descrizione="Mutuo", importo_euro="100")
    second = _shot(1, "detail", "31", "Fidi", n_fido="F2", rapporto="02", descrizione="Prestito", importo_euro="500")
    record = consolidate_practice("31", [((START_1, 1, 0), first), ((START_1, 1, 1), second)], {})

    assert (_value(record, "n_fido"), _value(record, "rapporto"), _value(record, "importo_euro")) == ("F1", None, "100")
