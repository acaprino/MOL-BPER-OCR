"""Formatted Excel export of consolidated practices.

openpyxl directly rather than pandas: the two-level header needs merged cells
and per-cell styling that df.to_excel() cannot express. A versioned practice
export (ADR 0057) adds the "Versioni" sheet and the version's document properties.
"""

from __future__ import annotations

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
from practice_versions import VersionSheet
from recovery_store import publish_new_file

# ============================================================
# Layout constants
# ============================================================

SHEET_TITLE = "Dati Estratti"
# Second sheet of a partial workbook only: what it lacks, readable once the file leaves the app.
STATUS_SHEET_TITLE = "Stato export"
PARTIAL_KEYWORD = "PARZIALE"
# A copy written while the recovery store could not record its version: it has no number and no history.
UNREGISTERED_MARK = "NON REGISTRATA"
# Last sheet of a versioned practice export: the history up to its version.
VERSION_SHEET_TITLE = "Versioni"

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
    """What a workbook lacks at export time: readings still open, mandatory views per practice, other blockers.

    `unregistered` marks a copy the recovery store could not record (it has no version).
    """

    pending: int = 0
    unresolved: int = 0
    missing_views: tuple[tuple[str, tuple[str, ...]], ...] = ()  # (practice number, views to acquire)
    details: tuple[str, ...] = ()  # further Italian blocker lines, printed under the counters
    unregistered: bool = False

    @property
    def partial(self) -> bool:
        """The workbook lacks something: readings, views or another blocker."""
        return bool(self.pending or self.unresolved or self.missing_views or self.details)


def _write_status_sheet(wb: Workbook, notice: ExportNotice, *, partial: bool) -> None:
    """Mark a partial or unregistered workbook: a red second sheet with its gaps, and the keyword in its properties."""
    ws = wb.create_sheet(STATUS_SHEET_TITLE)
    ws.sheet_properties.tabColor = "C00000"
    marks = [mark for mark, present in ((PARTIAL_KEYWORD, partial), (UNREGISTERED_MARK, notice.unregistered))
             if present]
    wb.properties.keywords = " / ".join(marks)
    title = _set_text(ws, 1, 1, f"Excel {' / '.join(marks)}")
    title.font = Font(bold=True, color="C00000")
    intro = ["Le pratiche di questo file possono non essere complete."] if partial else []
    if notice.unregistered:
        intro.append("Copia non registrata: l'archivio di recupero non era scrivibile, quindi il file non ha "
                     "una versione e non compare nello storico della pratica.")
    for offset, line in enumerate(intro, start=2):
        _set_text(ws, offset, 1, line)
    rows: list[tuple[str, Any]] = [
        ("Letture in sospeso", notice.pending),
        ("Letture da verificare", notice.unresolved),
    ]
    first_counter = 2 + len(intro) + 1
    for offset, (label, count) in enumerate(rows, start=first_counter):
        _set_text(ws, offset, 1, label).font = Font(bold=True)
        ws.cell(row=offset, column=2, value=count)
    header_row = first_counter + len(rows) + 1
    if notice.details:
        for offset, line in enumerate(notice.details, start=header_row):
            _set_text(ws, offset, 1, line)
        header_row += len(notice.details) + 1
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


def _write_version_sheet(wb: Workbook, version: VersionSheet) -> None:
    """The history up to this version: per section a bold title, a filled header and its rows, then a blank row."""
    ws = wb.create_sheet(VERSION_SHEET_TITLE)
    fill = PatternFill("solid", start_color=LABEL_FILL)
    widths: Dict[int, int] = {}
    row = 1
    for section in version.sections:
        _set_text(ws, row, 1, section.title).font = Font(bold=True)
        for col, label in enumerate(section.header, start=1):
            cell = _set_text(ws, row + 1, col, label)
            cell.font = Font(bold=True)
            cell.fill = fill
            cell.border = _BORDER
            widths[col] = max(widths.get(col, 0), len(label))
        for offset, values in enumerate(section.rows, start=row + 2):
            for col, value in enumerate(values, start=1):
                cell = _set_text(ws, offset, col, value)
                cell.border = _BORDER
                cell.alignment = Alignment(vertical="top", wrap_text=True)
                widths[col] = max(widths.get(col, 0), len(value))
        row += 2 + len(section.rows) + 1
    for col, width in widths.items():
        ws.column_dimensions[get_column_letter(col)].width = max(MIN_WIDTH, min(MAX_WIDTH, width + 2))


def _apply_version_properties(wb: Workbook, version: VersionSheet) -> None:
    """Name the version in the document properties, which travel with the file whatever its name."""
    properties = version.properties
    wb.properties.title = properties.title
    wb.properties.identifier = properties.identifier
    wb.properties.version = properties.version
    wb.properties.revision = properties.revision
    wb.properties.subject = properties.subject
    wb.properties.creator = properties.creator
    wb.properties.lastModifiedBy = properties.last_modified_by
    wb.properties.description = properties.description
    wb.properties.keywords = properties.keywords
    wb.properties.category = properties.category


def write_workbook(
    records: Sequence[PracticeRecord],
    columns: Sequence[ColumnSpec],
    path: str,
    notice: Optional[ExportNotice] = None,
    *,
    version: Optional[VersionSheet] = None,
    overwrite: bool = True,
) -> None:
    """Write the formatted workbook: page bands, labels, one row per practice.

    The data sheet stays first, active and unchanged. A partial or unregistered `notice`, or a
    partial `version` (emergency), adds the "Stato export" sheet; a `version` adds the
    "Versioni" sheet last and its document properties. With `overwrite` False an
    existing file is never replaced: FileExistsError, and the file stays as it was.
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
    if version is not None:
        _apply_version_properties(wb, version)
    partial_version = version is not None and version.properties.keywords == PARTIAL_KEYWORD
    if (notice is not None and (notice.partial or notice.unregistered)) or partial_version:
        notice = notice or ExportNotice()
        _write_status_sheet(wb, notice, partial=notice.partial or partial_version)
    if version is not None:
        _write_version_sheet(wb, version)

    # Stage on the destination volume for atomic replace. Windows requires
    # the temporary handle to be closed before the rename.
    destination = Path(path)
    staged = NamedTemporaryFile(dir=destination.parent, prefix=".edge-agent-", delete=False)
    try:
        with staged:
            wb.save(staged)
            staged.flush()
            os.fsync(staged.fileno())
        if overwrite:
            os.replace(staged.name, destination)
        else:
            publish_new_file(Path(staged.name), destination)
    except BaseException:
        Path(staged.name).unlink(missing_ok=True)
        raise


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
