"""Formatted Excel export of consolidated practices.

openpyxl directly rather than pandas: the two-level header needs merged cells
and per-cell styling that df.to_excel() cannot express.
"""

from __future__ import annotations

import hashlib
import os
import sys
from dataclasses import dataclass
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any, Dict, List, Mapping, Optional, Sequence

from openpyxl import Workbook
from openpyxl.comments import Comment
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

import app_paths

_SRC_DIR = str(app_paths.src_dir())
if not app_paths.is_frozen() and _SRC_DIR not in sys.path:
    sys.path.insert(0, _SRC_DIR)

from extraction.field_definitions import (
    CANONICAL_FIELD_DEFINITIONS,
    resolve_field_export_group_key,
)
from extraction.page_definitions import CANONICAL_PAGE_NAMES, PAGE_SHEET_ORDER

from practice_consolidation import Corrections, PracticeRecord, consolidate, has_content

# ============================================================
# Layout constants
# ============================================================

SHEET_TITLE = "Dati Estratti"
# Second sheet of a partial workbook only: what it lacks, readable once the file leaves the app.
STATUS_SHEET_TITLE = "Stato export"
PARTIAL_KEYWORD = "PARZIALE"
# Practice workbooks only (ADR 0056): the history of the exported versions up to this one.
VERSIONS_SHEET_TITLE = "Versioni"

# NDG and DENOMINAZIONE must anchor the reading, but the canonical sort orders
# display names by codepoint, which puts "Creazione" first and NDG sixth.
PINNED_KEYS = ("ndg", "denominazione")

PAGE_BAND_COLORS: Dict[str, str] = {
    "risultato_ricerca": "1F4E79",
    "elenco_soggetti": "2E6B4F",
    "gestione_fidi_e_garanzie": "7B3F00",
    "note_da_richiesta": "4A3C8C",
}

LABEL_FILL = "E7E6E6"
ZEBRA_FILL = "F7F9FC"

# Free-text fields wrap instead of stretching the sheet past the screen.
WRAP_KEYS = frozenset({
    "note_della_richiesta",
    "note_scheda_privati",
    "tooltip_descrizione_bmb",
    "tooltip_evidenze_b",
    "tooltip_descrizione_m_consap",
    "tooltip_descrizione_consap_dr_bis",
    "tooltip_descrizione_ipoteca",
})

MIN_WIDTH = 12
MAX_WIDTH = 46
HEADER_ROWS = 2

_THIN = Side(style="thin", color="BFBFBF")
_BORDER = Border(left=_THIN, right=_THIN, top=_THIN, bottom=_THIN)


# ============================================================
# Columns
# ============================================================


@dataclass(frozen=True)
class ColumnSpec:
    """A canonical field column; page_key/name describe its spreadsheet group."""

    schema_key: str
    label: str
    page_key: str
    page_name: str


def _canonical_sort_key(schema_key: str) -> tuple:
    definition = CANONICAL_FIELD_DEFINITIONS[schema_key]
    export_group_key = resolve_field_export_group_key(schema_key) or definition["page_key"]
    return (
        PAGE_SHEET_ORDER.index(export_group_key),
        definition["display_name"],
        schema_key,
    )


def build_columns(labels: Optional[Mapping[str, str]] = None) -> List[ColumnSpec]:
    """All 45 canonical fields, NDG and DENOMINAZIONE first.

    `labels` overrides the canonical display name per schema key; it carries the
    renames the operator made on the Dati Estratti headers.
    """
    labels = labels or {}
    rest = sorted(
        (k for k in CANONICAL_FIELD_DEFINITIONS if k not in PINNED_KEYS),
        key=_canonical_sort_key,
    )

    columns: List[ColumnSpec] = []
    for schema_key in list(PINNED_KEYS) + rest:
        definition = CANONICAL_FIELD_DEFINITIONS[schema_key]
        page_key = resolve_field_export_group_key(schema_key) or definition["page_key"]
        columns.append(
            ColumnSpec(
                schema_key=schema_key,
                label=labels.get(schema_key) or definition["display_name"],
                page_key=page_key,
                page_name=CANONICAL_PAGE_NAMES.get(page_key, page_key),
            )
        )
    return columns


# ============================================================
# Writing
# ============================================================


def _set_text(ws: Worksheet, row: int, col: int, value: Any) -> Any:
    """Write a value as inert text.

    openpyxl types a string starting with "=" as a formula (data_type "f").
    Forcing "s" keeps the value verbatim and stops Excel evaluating it, without
    the leading apostrophe the CSV convention would leave visible.
    """
    cell = ws.cell(row=row, column=col)
    # Characters Excel refuses would make openpyxl raise and lose the whole export.
    text = "" if value is None else ILLEGAL_CHARACTERS_RE.sub("", str(value))
    if text.strip() == "":
        cell.value = None
    else:
        cell.value = text
        cell.data_type = "s"
    return cell


def _write_page_bands(ws: Worksheet, columns: Sequence[ColumnSpec]) -> None:
    start = 1
    for index in range(1, len(columns) + 1):
        is_last = index == len(columns)
        changes = not is_last and columns[index].page_key != columns[index - 1].page_key
        if not (is_last or changes):
            continue

        cell = ws.cell(row=1, column=start)
        cell.value = columns[start - 1].page_name
        cell.font = Font(bold=True, color="FFFFFF")
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.fill = PatternFill(
            "solid", start_color=PAGE_BAND_COLORS.get(columns[start - 1].page_key, "555555")
        )
        if index > start:
            ws.merge_cells(start_row=1, start_column=start, end_row=1, end_column=index)
        start = index + 1


def _write_labels(ws: Worksheet, columns: Sequence[ColumnSpec]) -> None:
    fill = PatternFill("solid", start_color=LABEL_FILL)
    for index, column in enumerate(columns, start=1):
        cell = _set_text(ws, 2, index, column.label)
        cell.font = Font(bold=True)
        cell.fill = fill
        cell.border = _BORDER
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)


def _apply_widths(ws: Worksheet, columns: Sequence[ColumnSpec], widths: Sequence[int]) -> None:
    for index, (column, width) in enumerate(zip(columns, widths), start=1):
        capped = max(MIN_WIDTH, min(MAX_WIDTH, width + 2))
        ws.column_dimensions[get_column_letter(index)].width = capped


@dataclass(frozen=True)
class ExportNotice:
    """What a workbook lacks at export time: readings still open and mandatory views per practice."""

    pending: int = 0
    unresolved: int = 0
    missing_views: tuple[tuple[str, tuple[str, ...]], ...] = ()  # (practice number, views to acquire)
    reason: Optional[str] = None  # the operator's reason for a partial practice export (ADR 0057)

    @property
    def partial(self) -> bool:
        return bool(self.pending or self.unresolved or self.missing_views)


def _write_status_sheet(wb: Workbook, notice: ExportNotice) -> None:
    """Mark a partial workbook: a red second sheet with its gaps, and the keyword in its properties."""
    ws = wb.create_sheet(STATUS_SHEET_TITLE)
    ws.sheet_properties.tabColor = "C00000"
    wb.properties.keywords = PARTIAL_KEYWORD
    title = _set_text(ws, 1, 1, f"Excel {PARTIAL_KEYWORD}")
    title.font = Font(bold=True, color="C00000")
    _set_text(ws, 2, 1, "Le pratiche di questo file possono non essere complete.")
    rows: list[tuple[str, Any]] = [
        ("Letture in sospeso", notice.pending),
        ("Letture da verificare", notice.unresolved),
    ]
    if notice.reason:
        rows.append(("Motivo dell'export parziale", notice.reason))
    for offset, (label, count) in enumerate(rows, start=4):
        _set_text(ws, offset, 1, label).font = Font(bold=True)
        ws.cell(row=offset, column=2, value=count)
    header_row = 4 + len(rows) + 1
    for col, label in enumerate(("Numero pratica", "Viste obbligatorie da acquisire"), start=1):
        cell = _set_text(ws, header_row, col, label)
        cell.font = Font(bold=True)
        cell.fill = PatternFill("solid", start_color=LABEL_FILL)
    if not notice.missing_views:
        _set_text(ws, header_row + 1, 1, "Nessuna")
    for offset, (number, views) in enumerate(notice.missing_views, start=header_row + 1):
        _set_text(ws, offset, 1, number)
        _set_text(ws, offset, 2, ", ".join(views))
    ws.column_dimensions["A"].width = 30
    ws.column_dimensions["B"].width = MAX_WIDTH * 2


@dataclass(frozen=True)
class VersionStamp:
    """Identity and history of one practice workbook (ADR 0056, 0057)."""

    practice: str
    version: Optional[int]          # None: the archive did not record this export
    export_id: str
    archive: str
    kind: str                       # completo, parziale, emergenza
    operator: str
    windows_user: str
    at: str
    reason: Optional[str] = None
    sessions: tuple[str, ...] = ()
    acquisitions: tuple[int, ...] = ()
    # (version, date, operator, Windows user, kind, reason, outcome, sessions, acquisitions, export id)
    history: tuple[tuple[Any, ...], ...] = ()
    # (version, field label, before, after): only what changed between exported versions
    changes: tuple[tuple[Any, ...], ...] = ()
    # (view, reason, operator, date)
    unavailable_views: tuple[tuple[str, str, str, str], ...] = ()
    # (session, reason)
    excluded_sessions: tuple[tuple[str, str], ...] = ()
    contradictions: tuple[str, ...] = ()

    @property
    def registered(self) -> bool:
        return self.version is not None

    @property
    def tag(self) -> str:
        return f"pef:{self.practice}:v{self.version}" if self.registered else f"pef:{self.practice}:non-registrato"

    @property
    def keywords(self) -> tuple[str, ...]:
        words = [self.tag]
        if self.kind != "completo":
            words.append(PARTIAL_KEYWORD)
        if self.kind == "emergenza":
            words.append("EMERGENZA")
        if not self.registered:
            words.append("NON REGISTRATO")
        return tuple(words)


def _header_row(ws: Worksheet, row: int, labels: Sequence[str]) -> None:
    for col, label in enumerate(labels, start=1):
        cell = _set_text(ws, row, col, label)
        cell.font = Font(bold=True)
        cell.fill = PatternFill("solid", start_color=LABEL_FILL)


def _write_versions_sheet(wb: Workbook, stamp: VersionStamp) -> None:
    """Every name, reason and value is written as inert text (ADR 0057)."""
    ws = wb.create_sheet(VERSIONS_SHEET_TITLE)
    title = _set_text(ws, 1, 1, f"Pratica {stamp.practice} · "
                      + (f"versione {stamp.version}" if stamp.registered else "export NON REGISTRATO"))
    title.font = Font(bold=True)
    facts = [
        ("Riferimento", stamp.tag),
        ("Tipo di export", stamp.kind.upper()),
        ("Data (UTC)", stamp.at),
        ("Operatore", stamp.operator),
        ("Utente Windows", stamp.windows_user),
        ("Motivo", stamp.reason or ""),
        ("Sessioni incluse", ", ".join(stamp.sessions)),
        ("Acquisizioni incluse", ", ".join(f"g{g}" for g in stamp.acquisitions)),
        ("ID export", stamp.export_id),
        ("Archivio", stamp.archive),
    ]
    row = 3
    for label, value in facts:
        _set_text(ws, row, 1, label).font = Font(bold=True)
        _set_text(ws, row, 2, value)
        row += 1
    if not stamp.registered:
        _set_text(ws, row, 1, "L'archivio non ha registrato questo export: verrà riconciliato al riavvio.").font = \
            Font(bold=True, color="C00000")
        row += 1

    row += 1
    _set_text(ws, row, 1, "Storico delle versioni").font = Font(bold=True)
    row += 1
    _header_row(ws, row, ("Versione", "Data (UTC)", "Operatore", "Utente Windows", "Tipo", "Motivo", "Esito",
                          "Sessioni", "Acquisizioni", "ID export"))
    for entry in stamp.history:
        row += 1
        for col, value in enumerate(entry, start=1):
            _set_text(ws, row, col, value)

    row += 2
    _set_text(ws, row, 1, "Campi cambiati tra le versioni esportate").font = Font(bold=True)
    row += 1
    _header_row(ws, row, ("Versione", "Campo", "Prima", "Dopo"))
    if not stamp.changes:
        row += 1
        _set_text(ws, row, 1, "Nessuno")
    for change in stamp.changes:
        row += 1
        for col, value in enumerate(change, start=1):
            _set_text(ws, row, col, value)

    row += 2
    _set_text(ws, row, 1, "Viste dichiarate non disponibili").font = Font(bold=True)
    row += 1
    _header_row(ws, row, ("Vista", "Motivo", "Operatore", "Data (UTC)"))
    if not stamp.unavailable_views:
        row += 1
        _set_text(ws, row, 1, "Nessuna")
    for entry in stamp.unavailable_views:
        row += 1
        for col, value in enumerate(entry, start=1):
            _set_text(ws, row, col, value)

    if stamp.excluded_sessions:
        row += 2
        _set_text(ws, row, 1, "Sessioni escluse dalla pratica").font = Font(bold=True)
        row += 1
        _header_row(ws, row, ("Sessione", "Motivo"))
        for entry in stamp.excluded_sessions:
            row += 1
            for col, value in enumerate(entry, start=1):
                _set_text(ws, row, col, value)

    if stamp.contradictions:
        row += 2
        _set_text(ws, row, 1, "Letture che contraddicono una correzione").font = Font(bold=True)
        for line in stamp.contradictions:
            row += 1
            _set_text(ws, row, 1, line)

    for letter, width in zip("ABCDEFGHIJ", (22, 30, 24, 24, 14, 30, 14, 30, 20, 34)):
        ws.column_dimensions[letter].width = width


def _apply_stamp(wb: Workbook, stamp: VersionStamp) -> None:
    properties = wb.properties
    properties.title = stamp.tag
    properties.identifier = stamp.export_id
    properties.subject = f"Pratica {stamp.practice} · archivio {stamp.archive}"
    properties.creator = stamp.operator
    properties.lastModifiedBy = stamp.operator
    properties.keywords = "; ".join(stamp.keywords)
    if stamp.version is not None:
        properties.version = str(stamp.version)
    _write_versions_sheet(wb, stamp)


def _publish(staged: str, destination: Path, overwrite: bool) -> None:
    if overwrite:
        os.replace(staged, destination)
    elif os.name == "nt":
        os.rename(staged, destination)  # Windows refuses an existing destination.
    else:
        os.link(staged, destination)  # Fails with FileExistsError: never replaces a file.
        os.unlink(staged)


def write_workbook(
    records: Sequence[PracticeRecord],
    columns: Sequence[ColumnSpec],
    path: str,
    notice: Optional[ExportNotice] = None,
    stamp: Optional[VersionStamp] = None,
    *,
    overwrite: bool = True,
) -> str:
    """Write the formatted workbook: page bands, labels, one row per practice; return its SHA-256.

    A partial `notice` adds the "Stato export" sheet after the data sheet, which stays first and unchanged.
    A `stamp` adds the "Versioni" sheet and the version in the document properties. With
    `overwrite=False` an existing file is never replaced: FileExistsError instead.
    """
    wb = Workbook()
    ws = wb.active
    ws.title = SHEET_TITLE

    _write_page_bands(ws, columns)
    _write_labels(ws, columns)

    widths = [len(column.label) for column in columns]
    zebra = PatternFill("solid", start_color=ZEBRA_FILL)

    for row_offset, record in enumerate(records):
        row = HEADER_ROWS + 1 + row_offset
        for col_index, column in enumerate(columns, start=1):
            value = (record.fields.get(column.schema_key) or {}).get("value")
            cell = _set_text(ws, row, col_index, value)
            if column.schema_key == "ndg" and record.practice_number:
                cell.comment = Comment(f"Numero pratica {record.practice_number}", "Edge Agent")
            cell.border = _BORDER
            cell.alignment = Alignment(
                vertical="top", wrap_text=column.schema_key in WRAP_KEYS
            )
            if row_offset % 2 == 1:
                cell.fill = zebra
            if cell.value is not None:
                widths[col_index - 1] = max(widths[col_index - 1], len(str(cell.value)))

    _apply_widths(ws, columns, widths)

    last_column = get_column_letter(len(columns))
    last_row = HEADER_ROWS + max(1, len(records))
    ws.auto_filter.ref = f"A2:{last_column}{last_row}"
    ws.freeze_panes = "C3"
    if notice is not None and (notice.partial or (stamp is not None and stamp.kind != "completo")):
        _write_status_sheet(wb, notice)
    if stamp is not None:
        _apply_stamp(wb, stamp)

    # Stage on the destination volume for atomic replace. Windows requires
    # the temporary handle to be closed before the rename.
    destination = Path(path)
    if not overwrite and destination.exists():
        raise FileExistsError(destination)
    staged = NamedTemporaryFile(dir=destination.parent, prefix=".edge-agent-", delete=False)
    digest = hashlib.sha256()
    try:
        with staged:
            wb.save(staged)
            staged.flush()
            os.fsync(staged.fileno())
        with open(staged.name, "rb") as written:
            for block in iter(lambda: written.read(1 << 20), b""):
                digest.update(block)
        _publish(staged.name, destination, overwrite)
    except BaseException:
        Path(staged.name).unlink(missing_ok=True)
        raise
    return digest.hexdigest()


def export_results(
    results: Sequence[Dict[str, Any]],
    path: str,
    labels: Optional[Mapping[str, str]] = None,
    corrections: Optional[Corrections] = None,
) -> int:
    """Consolidate raw pipeline results and write the workbook.

    Batch callers supply raw frames. The desktop already has ordered practice
    rows and uses the same workbook writer. Operator edits override extracted
    values. Returns the number of practices written.
    """
    # A session of errors only consolidates to one blank record: it is not a practice.
    records = [record for record in consolidate(results, corrections) if has_content(record)]
    write_workbook(records, build_columns(labels), path)
    return len(records)
