"""Tests for src/edge-agent/excel_export.py (formatted workbook writer)."""

import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import pytest
from openpyxl import load_workbook

from excel_export import STATUS_SHEET_TITLE, ExportNotice, build_columns, export_results, write_workbook
from practice_consolidation import consolidate
from practice_versions import (
    KIND_COMPLETE,
    KIND_EMERGENCY,
    OUTCOME_WRITTEN,
    GrabSlot,
    PracticeLedger,
    PracticeSession,
    SessionRef,
    VersionSheet,
    ViewDecision,
    build_history,
    practice_file_name,
    practice_fingerprint,
    version_sheet,
)


def _frame(ndg: Optional[str], **fields: Any) -> Dict[str, Any]:
    payload: Dict[str, Any] = {}
    if ndg is not None:
        payload["ndg"] = {"value": ndg, "confidence": 1.0}
    for key, spec in fields.items():
        value, confidence = spec
        payload[key] = {"value": value, "confidence": confidence}
    return {"fields": payload, "_page_type": "Risultato ricerca", "_status": "OK"}


def test_ndg_and_denominazione_are_pinned_first() -> None:
    columns = build_columns()
    assert [c.schema_key for c in columns[:2]] == ["ndg", "denominazione"]


def test_all_45_canonical_fields_are_columns() -> None:
    columns = build_columns()
    assert len(columns) == 45
    assert len({c.schema_key for c in columns}) == 45


def test_ndg_export_keeps_the_first_credit_and_its_own_popup_across_nine_views(tmp_path: Path) -> None:
    views = [
        {"tipo":"BMB", "tooltip_descrizione_bmb":"BPI Mutui Origination Bstore"},
        {"creazione":"01/09/2026"},
        {"tooltip_evidenze_b":"Origination BSTORE"},
        {"filiale_relazione":"222 - FILIALE B"},
        {"n_fido":"F1", "descrizione":"M. CONSAP", "importo_euro":"100"},
        {"n_fido":"F1", "tooltip_descrizione_m_consap":"340176 - M. CONSAP"},
        {"n_fido":"F1", "tooltip_descrizione_consap_dr_bis":"457 - CONSAP DR BIS"},
        {"n_fido":"F1", "tooltip_descrizione_ipoteca":"55 - IPOTECA DI PRIMO GRADO"},
        {"note_della_richiesta":"Nota completa"},
    ]
    frames = [_frame("12345", **{k:(v, .90) for k,v in values.items()}) for values in views]
    frames.insert(7, _frame("12345", n_fido=("F2", .99), tooltip_descrizione_ipoteca=("ALTRO FIDO", .99)))
    path = tmp_path / "out.xlsx"
    columns = build_columns()
    write_workbook(consolidate(frames), columns, str(path))
    sheet = load_workbook(path).active
    expected = {k:v for values in views for k,v in values.items()}
    assert {c.schema_key: sheet.cell(3, i).value for i,c in enumerate(columns, 1)
            if c.schema_key in expected} == expected


def test_columns_are_grouped_by_page_without_gaps() -> None:
    seen = []
    for column in build_columns():
        if not seen or seen[-1] != column.page_key:
            seen.append(column.page_key)
    assert seen == [
        "risultato_ricerca",
        "elenco_soggetti",
        "gestione_fidi_e_garanzie",
        "note_da_richiesta",
    ]


def test_user_label_overrides_the_display_name() -> None:
    columns = build_columns({"ndg": "Codice cliente"})
    assert columns[0].label == "Codice cliente"


def test_header_row_one_holds_merged_page_bands(tmp_path: Path) -> None:
    path = tmp_path / "out.xlsx"
    write_workbook(consolidate([_frame("12345")]), build_columns(), str(path))
    ws = load_workbook(path).active
    assert ws.cell(row=1, column=1).value == "Risultato ricerca"
    merged = {str(r) for r in ws.merged_cells.ranges}
    assert "A1:I1" in merged  # 9 risultato_ricerca fields


def test_header_row_two_holds_field_labels(tmp_path: Path) -> None:
    path = tmp_path / "out.xlsx"
    write_workbook(consolidate([_frame("12345")]), build_columns(), str(path))
    ws = load_workbook(path).active
    assert ws.cell(row=2, column=1).value == "NDG"
    assert ws.cell(row=2, column=2).value == "DENOMINAZIONE"


def test_data_starts_at_row_three_one_row_per_practice(tmp_path: Path) -> None:
    path = tmp_path / "out.xlsx"
    records = consolidate([_frame("12345"), _frame("67890")])
    write_workbook(records, build_columns(), str(path))
    ws = load_workbook(path).active
    assert ws.max_row == 4
    # Column 1 holds the ndg *field value* as extracted, not the group key.
    assert ws.cell(row=3, column=1).value == "12345"
    assert ws.cell(row=4, column=1).value == "67890"


def test_panes_are_frozen_below_the_two_header_rows(tmp_path: Path) -> None:
    path = tmp_path / "out.xlsx"
    write_workbook(consolidate([_frame("12345")]), build_columns(), str(path))
    assert load_workbook(path).active.freeze_panes == "C3"


def test_autofilter_covers_the_label_row_and_the_data(tmp_path: Path) -> None:
    path = tmp_path / "out.xlsx"
    write_workbook(consolidate([_frame("12345")]), build_columns(), str(path))
    ws = load_workbook(path).active
    assert ws.auto_filter.ref == "A2:AS3"


def test_a_value_starting_with_equals_is_inert_text(tmp_path: Path) -> None:
    path = tmp_path / "out.xlsx"
    records = consolidate([_frame("12345", tipo=("=1+1", 0.9))])
    columns = build_columns()
    write_workbook(records, columns, str(path))
    ws = load_workbook(path).active
    col = next(i for i, c in enumerate(columns, start=1) if c.schema_key == "tipo")
    cell = ws.cell(row=3, column=col)
    assert cell.data_type == "s"
    assert cell.value == "=1+1"  # preserved verbatim, no apostrophe


def test_a_negative_amount_keeps_its_minus_sign(tmp_path: Path) -> None:
    path = tmp_path / "out.xlsx"
    records = consolidate([_frame("12345", importo_euro=("-1.234,00", 0.9))])
    columns = build_columns()
    write_workbook(records, columns, str(path))
    ws = load_workbook(path).active
    col = next(i for i, c in enumerate(columns, start=1) if c.schema_key == "importo_euro")
    assert ws.cell(row=3, column=col).value == "-1.234,00"


def test_unextracted_field_leaves_the_cell_empty(tmp_path: Path) -> None:
    path = tmp_path / "out.xlsx"
    columns = build_columns()
    write_workbook(consolidate([_frame("12345")]), columns, str(path))
    ws = load_workbook(path).active
    col = next(i for i, c in enumerate(columns, start=1) if c.schema_key == "fase")
    assert ws.cell(row=3, column=col).value is None


def test_export_results_consolidates_and_returns_the_practice_count(tmp_path: Path) -> None:
    path = tmp_path / "out.xlsx"
    written = export_results([_frame("12345"), _frame("12345")], str(path))
    assert written == 1
    assert load_workbook(path).active.max_row == 3


def test_export_results_applies_renamed_labels(tmp_path: Path) -> None:
    path = tmp_path / "out.xlsx"
    export_results([_frame("12345")], str(path), labels={"ndg": "Codice cliente"})
    assert load_workbook(path).active.cell(row=2, column=1).value == "Codice cliente"


def test_all_column_positions_keep_the_legacy_workbook_contract() -> None:
    assert [column.schema_key for column in build_columns()] == [
        "ndg", "denominazione", "creazione", "evidenze", "fase", "filiale_relazione",
        "stato", "tipo", "tooltip_evidenze_b",
        "denominazione_1", "denominazione_2", "denominazione_3", "denominazione_4",
        "ndg_1", "ndg_2", "ndg_3", "ndg_4", "ruolo_1", "ruolo_2", "ruolo_3", "ruolo_4",
        "descrizione", "importo_euro", "rapporto", "scadenza", "tipo_op", "n_fido",
        "tooltip_descrizione_consap_dr_bis", "tooltip_descrizione_m_consap",
        "tooltip_descrizione_ipoteca", "tooltip_descrizione_bmb",
        "dal", "datore_di_lavoro_anagrafica", "di_cui_percepiscono_reddito",
        "importo_totale_annuo_nucleo", "note_scheda_privati", "note_della_richiesta",
        "nr_altri_componenti_nucleo", "numero_mensilita", "professione_principale",
        "rating_ufficiale", "retribuzione_annua_netta", "score_cgs", "tipo_contratto",
        "ultima_validazione_scheda",
    ]


def test_workbook_keeps_the_four_legacy_band_ranges(tmp_path: Path) -> None:
    path = tmp_path / "out.xlsx"
    write_workbook(consolidate([_frame("12345")]), build_columns(), str(path))
    ws = load_workbook(path).active

    assert {str(merged) for merged in ws.merged_cells.ranges} == {
        "A1:I1", "J1:U1", "V1:AE1", "AF1:AS1"
    }
    assert [ws[address].value for address in ("A1", "J1", "V1", "AF1")] == [
        "Risultato ricerca", "Elenco Soggetti", "Gestione Fidi e Garanzie", "Note da Richiesta"
    ]


def test_export_results_applies_corrections(tmp_path: Path) -> None:
    path = tmp_path / "corrected.xlsx"
    export_results(
        [_frame("12345", tipo=("BPI Mutui", 0.9))],
        str(path),
        corrections={"12345": {"tipo": "Mutuo"}},
    )
    column = [c.schema_key for c in build_columns()].index("tipo") + 1
    assert load_workbook(path).active.cell(row=3, column=column).value == "Mutuo"


def test_export_results_writes_labels_as_inert_text(tmp_path: Path) -> None:
    path = tmp_path / "labels.xlsx"
    export_results([_frame("12345")], str(path), labels={"ndg": "=1+1"})
    cell = load_workbook(path).active.cell(row=2, column=1)
    assert (cell.data_type, cell.value) == ("s", "=1+1")


def test_export_drops_characters_excel_refuses_from_extracted_values(tmp_path: Path) -> None:
    path = tmp_path / "illegal.xlsx"
    export_results([_frame("12345", tipo=("A\x07B", 0.9))], str(path))
    column = [c.schema_key for c in build_columns()].index("tipo") + 1
    assert load_workbook(path).active.cell(row=3, column=column).value == "AB"


def test_export_results_skips_a_session_with_nothing_but_errors(tmp_path: Path) -> None:
    assert export_results([{"fields": {}, "_status": "ERROR"}], str(tmp_path / "e.xlsx")) == 0


def test_failed_disk_flush_preserves_the_previous_workbook(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "pratiche.xlsx"
    export_results([_frame("12345")], str(path))
    original = path.read_bytes()

    def disk_full(_fd: int) -> None:
        raise OSError("disk full")

    monkeypatch.setattr(os, "fsync", disk_full)
    with pytest.raises(OSError, match="disk full"):
        export_results([_frame("67890")], str(path))

    assert path.read_bytes() == original
    assert list(tmp_path.iterdir()) == [path]


def test_locked_destination_keeps_the_old_export_until_the_new_one_can_replace_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "pratiche.xlsx"
    export_results([_frame("12345")], str(path))
    original = path.read_bytes()

    def destination_locked(source: str, destination: str) -> None:
        assert Path(source).parent == Path(destination).parent == tmp_path
        raise PermissionError("file in use")

    with monkeypatch.context() as patch:
        patch.setattr(os, "replace", destination_locked)
        with pytest.raises(PermissionError, match="file in use"):
            export_results([_frame("67890")], str(path))

    assert path.read_bytes() == original
    assert list(tmp_path.iterdir()) == [path]
    assert export_results([_frame("67890")], str(path)) == 1
    assert load_workbook(path).active["A3"].value == "67890"


# ============================================================
# Versioned workbook of one practice (ADR 0057)
# ============================================================

CAPTURED = "2026-12-09T08:14:00.000000+00:00"
EXPORTED = "2026-12-11T15:02:00.000000+00:00"
OPERATOR = "Mario Rossi"
SESSION = SessionRef("a", 1, datetime(2026, 12, 9, 8, 14, tzinfo=timezone.utc), OPERATOR)


def _version_sheet(
    rows: Sequence[Dict[str, Optional[str]]] = ({"importo_euro": "1.000,00"},),
    *,
    kind: str = KIND_COMPLETE,
    correction: Optional[str] = None,
    view_decisions: Sequence[ViewDecision] = (),
) -> VersionSheet:
    """The Versioni sheet of practice 31 at its last export, one export per row, built by the real ledger."""
    columns = build_columns()
    labels = {column.schema_key: column.label for column in columns}
    ledger = PracticeLedger("31")
    ledger.apply(ledger.plan_grabs([GrabSlot(job="a", sequence=0, session=1, page="Note da Richiesta",
                                             captured_at=CAPTURED, operator=OPERATOR)], at=CAPTURED))
    if correction is not None:
        ledger.apply(ledger.plan_correction("a", "tipo", "Mutuo", correction, at=CAPTURED, operator=OPERATOR))
    for version, row in enumerate(rows, start=1):
        last = version == len(rows)
        version_kind = kind if last else KIND_COMPLETE
        ledger.apply(ledger.plan_export(
            kind=version_kind,
            file=(practice_file_name("31", version) if version_kind == KIND_COMPLETE
                  else f"pratica-31_v{version}-PARZIALE.xlsx"),
            row=row, labels=labels, fingerprint=practice_fingerprint(columns, row), sessions=(SESSION,), grabs=(1,),
            blockers=(), at=EXPORTED, operator=OPERATOR))
        if not last:
            ledger.apply(ledger.plan_outcome(version, status=OUTCOME_WRITTEN, error=None, at=EXPORTED,
                                             operator=OPERATOR))
    history = build_history(ledger, [PracticeSession(SESSION, "12345", 1, CAPTURED, CAPTURED)],
                            view_decisions=view_decisions)
    return version_sheet(history, len(rows))


def _write_version(path: Path, version: VersionSheet, notice: Optional[ExportNotice] = None) -> None:
    write_workbook(consolidate([_frame("12345")]), build_columns(), str(path), notice, version=version)


def _versioni_rows(path: Path) -> List[Tuple[Any, ...]]:
    """The Versioni sheet row by row, without the trailing empty cells."""
    rows = []
    for row in load_workbook(path)["Versioni"].values:
        cells = list(row)
        while cells and cells[-1] is None:
            cells.pop()
        rows.append(tuple(cells))
    return rows


def _versioni_section(path: Path, title: str) -> Tuple[Tuple[Any, ...], List[Tuple[Any, ...]]]:
    """Header and rows of one Versioni section: they end at the first blank row."""
    rows = _versioni_rows(path)
    start = rows.index((title,))
    body = []
    for row in rows[start + 2:]:
        if not row:
            break
        body.append(row)
    return rows[start + 1], body


def _status_cells(path: Path) -> List[Any]:
    return [cell for row in load_workbook(path)[STATUS_SHEET_TITLE].values for cell in row if cell is not None]


def test_versioned_workbook_has_three_sheets_in_order(tmp_path: Path) -> None:
    path = tmp_path / "pratica-31_v1-PARZIALE.xlsx"
    _write_version(path, _version_sheet(kind=KIND_EMERGENCY), ExportNotice(pending=1))

    book = load_workbook(path)

    assert (book.sheetnames, book.active.title) == (
        ["Dati Estratti", "Stato export", "Versioni"], "Dati Estratti")


def test_complete_versioned_workbook_has_no_status_sheet(tmp_path: Path) -> None:
    path = tmp_path / "pratica-31_v1.xlsx"
    _write_version(path, _version_sheet(), ExportNotice())

    assert load_workbook(path).sheetnames == ["Dati Estratti", "Versioni"]


def test_emergency_version_without_gaps_still_has_status_sheet(tmp_path: Path) -> None:
    path = tmp_path / "pratica-31_v1-PARZIALE.xlsx"
    _write_version(path, _version_sheet(kind=KIND_EMERGENCY))

    assert load_workbook(path).sheetnames == ["Dati Estratti", "Stato export", "Versioni"]


def test_versioni_sheet_lists_sections(tmp_path: Path) -> None:
    path = tmp_path / "pratica-31_v1.xlsx"
    _write_version(path, _version_sheet())

    titles = {row[0] for row in _versioni_rows(path) if len(row) == 1}

    assert titles >= {"Versioni export", "Campi modificati", "Acquisizioni incluse", "Decisioni sulle viste",
                      "Sessioni"}


def test_versioni_sheet_has_no_intermediate_corrections(tmp_path: Path) -> None:
    # Final specification, point 7: the sheet holds only the differences between exported versions.
    path = tmp_path / "pratica-31_v1.xlsx"
    _write_version(path, _version_sheet(correction="Valore intermedio"))

    cells = {cell for row in _versioni_rows(path) for cell in row}

    assert "Correzioni dell'operatore" not in cells and "Valore intermedio" not in cells


def test_versioni_sheet_lists_declared_unavailable_views(tmp_path: Path) -> None:
    path = tmp_path / "pratica-31_v1.xlsx"
    decision = ViewDecision(at=CAPTURED, job="a", page="Gestione Fidi e Garanzie", action="skip",
                            reason="Fido in istruttoria", operator=OPERATOR)
    _write_version(path, _version_sheet(view_decisions=[decision]))

    header, rows = _versioni_section(path, "Decisioni sulle viste")

    assert (header, [row[2:] for row in rows]) == (
        ("Data", "Sessione", "Vista", "Decisione", "Motivo", "Operatore"),
        [("Gestione Fidi e Garanzie", "Vista non disponibile", "Fido in istruttoria", OPERATOR)])


def test_versioni_sheet_lists_every_version_up_to_this_one(tmp_path: Path) -> None:
    path = tmp_path / "pratica-31_v2.xlsx"
    _write_version(path, _version_sheet([{"importo_euro": "1.000,00"}, {"importo_euro": "2.000,00"}]))

    header, rows = _versioni_section(path, "Versioni export")

    assert [(row[0], row[header.index("Esito")]) for row in rows] == [("v1", "scritta"), ("v2", "in scrittura")]


def test_version_properties(tmp_path: Path) -> None:
    path = tmp_path / "pratica-31_v3.xlsx"
    sheet = _version_sheet([{"importo_euro": "1.000,00"}, {"importo_euro": "2.000,00"}, {"importo_euro": "3.000,00"}])
    _write_version(path, sheet)

    properties = load_workbook(path).properties

    assert (properties.title, properties.identifier, properties.version, properties.revision, properties.subject,
            properties.creator, properties.lastModifiedBy, properties.description, properties.keywords) == (
        "Pratica 31 · versione 3", "pef:31:v3", "3", "3", "completo", "EdgeAgent", OPERATOR,
        sheet.properties.description, None)


def test_emergency_version_is_marked_partial_in_properties(tmp_path: Path) -> None:
    path = tmp_path / "pratica-31_v1-PARZIALE.xlsx"
    _write_version(path, _version_sheet(kind=KIND_EMERGENCY))

    properties = load_workbook(path).properties

    assert (properties.subject, properties.keywords) == ("parziale-emergenza", "PARZIALE")


def test_versioni_cells_are_inert_text(tmp_path: Path) -> None:
    path = tmp_path / "pratica-31_v2.xlsx"
    _write_version(path, _version_sheet([{"importo_euro": "1.000,00"}, {"importo_euro": "=1+1"}]))

    cells = [cell for row in load_workbook(path)["Versioni"].iter_rows() for cell in row if cell.value == "=1+1"]

    assert [cell.data_type for cell in cells] == ["s"]


def test_negative_amount_keeps_its_sign_in_versioni(tmp_path: Path) -> None:
    path = tmp_path / "pratica-31_v2.xlsx"
    _write_version(path, _version_sheet([{"importo_euro": "1.000,00"}, {"importo_euro": "-1.200,00"}]))

    _, rows = _versioni_section(path, "Campi modificati")

    assert rows == [("v2", "Importo (€)", "1.000,00", "-1.200,00")]


def test_no_overwrite_refuses_existing_file(tmp_path: Path) -> None:
    path = tmp_path / "pratica-31_v1.xlsx"
    path.write_bytes(b"consegnato")

    with pytest.raises(FileExistsError):
        write_workbook(consolidate([_frame("12345")]), build_columns(), str(path), overwrite=False)

    assert (path.read_bytes(), list(tmp_path.iterdir())) == (b"consegnato", [path])


def test_no_overwrite_publishes_a_new_file(tmp_path: Path) -> None:
    path = tmp_path / "pratica-31_v1.xlsx"

    write_workbook(consolidate([_frame("12345")]), build_columns(), str(path), overwrite=False)

    assert (load_workbook(path).active["A3"].value, list(tmp_path.iterdir())) == ("12345", [path])


def test_notice_details_make_workbook_partial(tmp_path: Path) -> None:
    path = tmp_path / "pratica-31_v1-PARZIALE.xlsx"
    write_workbook(consolidate([_frame("12345")]), build_columns(), str(path),
                   ExportNotice(details=("Modifica non confermata nella Sessione 3.",)))

    book = load_workbook(path)

    assert ("Modifica non confermata nella Sessione 3." in _status_cells(path), book.properties.keywords) == (
        True, "PARZIALE")


def test_notice_details_keep_the_missing_views_table(tmp_path: Path) -> None:
    path = tmp_path / "pratica-31_v1-PARZIALE.xlsx"
    write_workbook(consolidate([_frame("12345")]), build_columns(), str(path),
                   ExportNotice(missing_views=(("31", ("Gestione Fidi",)),), details=("Riga uno.", "Riga due.")))

    rows = [tuple(cell for cell in row if cell is not None) for row in load_workbook(path)[STATUS_SHEET_TITLE].values]

    assert rows[rows.index(("Riga due.",)) + 1:] == [
        (), ("Numero pratica", "Viste obbligatorie da acquisire"), ("31", "Gestione Fidi")]


def test_unregistered_copy_is_marked_in_status_sheet(tmp_path: Path) -> None:
    path = tmp_path / "pratica-31_non-registrata_20261211-160212.xlsx"
    write_workbook(consolidate([_frame("12345")]), build_columns(), str(path), ExportNotice(unregistered=True),
                   overwrite=False)

    assert "Excel NON REGISTRATA" in _status_cells(path)


def test_incomplete_unregistered_copy_is_marked_partial_too(tmp_path: Path) -> None:
    path = tmp_path / "pratica-31_non-registrata_20261211-160212-PARZIALE.xlsx"
    write_workbook(consolidate([_frame("12345")]), build_columns(), str(path),
                   ExportNotice(pending=1, unregistered=True), overwrite=False)

    assert "Excel PARZIALE / NON REGISTRATA" in _status_cells(path)


def test_legacy_call_writes_only_data_sheet(tmp_path: Path) -> None:
    path = tmp_path / "sessione.xlsx"
    write_workbook(consolidate([_frame("12345")]), build_columns(), str(path))

    assert load_workbook(path).sheetnames == ["Dati Estratti"]


def test_legacy_partial_status_sheet_layout_is_unchanged(tmp_path: Path) -> None:
    path = tmp_path / "sessione-PARZIALE.xlsx"
    write_workbook(consolidate([_frame("12345")]), build_columns(), str(path),
                   ExportNotice(pending=2, missing_views=(("31", ("Gestione Fidi",)),)))

    rows = [tuple(cell for cell in row if cell is not None) for row in load_workbook(path)[STATUS_SHEET_TITLE].values]

    assert rows == [
        ("Excel PARZIALE",), ("Le pratiche di questo file possono non essere complete.",), (),
        ("Letture in sospeso", 2), ("Letture da verificare", 0), (),
        ("Numero pratica", "Viste obbligatorie da acquisire"), ("31", "Gestione Fidi"),
    ]
