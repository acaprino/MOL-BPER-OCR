"""Tab con vista a spreadsheet delle pratiche estratte."""

from __future__ import annotations

import sys
from collections import deque
from dataclasses import dataclass
from functools import partial
from html import escape
from typing import Any, Callable, Optional

from PyQt6 import QtCore, QtGui
from PyQt6.QtGui import QBrush, QColor
from PyQt6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QInputDialog,
    QHeaderView,
    QStackedLayout,
    QAbstractItemView,
    QAbstractItemDelegate,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QMenu,
)

import app_paths
import theme

_EXTRACTION_ROOT = app_paths.src_dir()
if not app_paths.is_frozen() and str(_EXTRACTION_ROOT) not in sys.path:
    sys.path.insert(0, str(_EXTRACTION_ROOT))

from excel_export import ColumnSpec, build_columns
from extraction.field_definitions import resolve_field_page_key
from extraction.page_definitions import get_canonical_page_name
from local_extraction_client import clean_correction
from practice_consolidation import PracticeRecord, is_correctable

from . import icons
from .frozen_table import FrozenColumnsTable
from .version_history import VersionHistoryDialog
from .widgets import Card, session_picker
from .workbook_export import WorkbookExport, practice_of_session

# ============================================================
# Costanti
# ============================================================

# True on the cells whose value the operator corrected.
CORRECTED_ROLE = QtCore.Qt.ItemDataRole.UserRole + 1

# Riga 0 della tabella: fascia di raggruppamento per pagina canonica.
# QTableWidget non ha intestazioni a due livelli native, quindi la fascia e'
# una riga reale con celle unite via setSpan().
_BAND_ROW = 0
_FIRST_DATA_ROW = 1

_PRACTICE_NUMBER = "numero_pratica"
_FROZEN_COLUMNS = 3


def _table_columns(labels: dict[str, str]) -> list[ColumnSpec]:
    columns = build_columns(labels)
    identity = columns[0]
    columns.insert(2, ColumnSpec(_PRACTICE_NUMBER, "Numero pratica", identity.page_key, identity.page_name))
    return columns


def _source_name(column: ColumnSpec) -> str:
    """Operators look for the page they saw. Excel combines two source pages."""
    key = resolve_field_page_key(column.schema_key) or column.page_key
    return get_canonical_page_name(key) or column.page_name


class _PageBand(QStyledItemDelegate):
    """Keep the group name centered in the visible part of a wide span."""

    def paint(self, painter: QtGui.QPainter, option: QStyleOptionViewItem, index: QtCore.QModelIndex) -> None:
        view = option.widget
        visible = view.viewport().rect()
        if isinstance(view, FrozenColumnsTable):
            visible.setLeft(view.frozen_view.width())
        rect = option.rect.intersected(visible)
        if rect.isEmpty():
            return
        tokens = theme.current_tokens()
        painter.save()
        painter.fillRect(rect, QColor(tokens.selection_bg))
        painter.setPen(QColor(tokens.primary))
        font = painter.font()
        font.setBold(True)
        painter.setFont(font)
        text = painter.fontMetrics().elidedText(
            index.data(), QtCore.Qt.TextElideMode.ElideRight, max(0, rect.width() - 12)
        )
        painter.drawText(rect, QtCore.Qt.AlignmentFlag.AlignCenter, text)
        painter.restore()


@dataclass(frozen=True)
class _EditWrite:
    action: str
    job: Optional[str]
    persist: Callable[[], None]
    editor_id: int = 0
    text: str = ""


class _WriteResult(QtCore.QObject):
    finished = QtCore.pyqtSignal(object, str)


class _WriteTask(QtCore.QRunnable):
    def __init__(self, request: _EditWrite) -> None:
        super().__init__()
        self.request = request
        self.result = _WriteResult()

    def run(self) -> None:
        try:
            self.request.persist()
        except Exception as exc:
            self.result.finished.emit(self.request, str(exc) or type(exc).__name__)
        else:
            self.result.finished.emit(self.request, "")


class _DraftDelegate(QStyledItemDelegate):
    """Keep unconfirmed editor text separate from the cell used for display and export."""

    def __init__(self, tab: DataTableTab, view: QAbstractItemView) -> None:
        super().__init__(view)
        self.tab = tab
        self.editor: Optional[QLineEdit] = None
        self.closeEditor.connect(self._on_close)

    def createEditor(
        self, parent: QWidget, option: QStyleOptionViewItem, index: QtCore.QModelIndex,
    ) -> Optional[QLineEdit]:
        target = self.tab._edit_target(index.row(), index.column())
        if not target or self.tab.has_pending_writes():
            return None
        job, ndg, key, _original = target
        draft = self.tab._client.get_cell_draft(job)
        if draft and (draft["ndg"], draft["key"]) != (ndg, key):
            # The existing draft has its own resume/discard controls.
            return None
        editor = QLineEdit(parent)
        editor.setProperty("cellTarget", target)
        editor.setToolTip("Invio o Tab per confermare, Esc per scartare. La bozza viene salvata mentre scrivi.")
        editor.textEdited.connect(lambda text: self._save_draft(editor, text))
        self.editor = editor
        return editor

    def eventFilter(self, watched: QtCore.QObject, event: QtCore.QEvent) -> bool:
        if (isinstance(watched, QLineEdit) and isinstance(event, QtGui.QKeyEvent)
                and event.type() == QtCore.QEvent.Type.KeyPress
                and event.key() in (QtCore.Qt.Key.Key_Return, QtCore.Qt.Key.Key_Enter)):
            # Qt normally posts Return's commit to the next event-loop turn.
            # Queue the intent now so switching session or closing cannot erase it.
            self.commitData.emit(watched)
            self.closeEditor.emit(watched, QAbstractItemDelegate.EndEditHint.SubmitModelCache)
            return True
        if isinstance(watched, QLineEdit) and isinstance(event, QtGui.QFocusEvent):
            if event.type() == QtCore.QEvent.Type.FocusOut:
                # Searching, switching session or closing the window keeps an
                # unfinished draft. Only the editor's commit keys confirm it.
                if event.reason() != QtCore.Qt.FocusReason.PopupFocusReason:
                    self.closeEditor.emit(watched, QAbstractItemDelegate.EndEditHint.NoHint)
                return False
        return super().eventFilter(watched, event)

    def setEditorData(self, editor: QLineEdit, index: QtCore.QModelIndex) -> None:
        if editor.property("initialised"):
            return
        job, _ndg, _key, _original = editor.property("cellTarget")
        draft = self.tab._client.get_cell_draft(job)
        if draft:
            editor.setText(draft["text"])
            editor.setCursorPosition(len(editor.text()))
        else:
            editor.setText(str(index.data(QtCore.Qt.ItemDataRole.EditRole) or ""))
            editor.selectAll()
        editor.setProperty("initialised", True)
        editor.setProperty("savedText", editor.text())
        self.tab.draft_bar.hide()

    def _save_draft(self, editor: QLineEdit, text: str) -> None:
        job, ndg, key, _original = editor.property("cellTarget")
        save = partial(self.tab._client.set_cell_draft, job, ndg, key, text)
        self.tab._queue_write(_EditWrite("draft", job, save, id(editor), text))

    def setModelData(self, editor: QLineEdit, model: QtCore.QAbstractItemModel, index: QtCore.QModelIndex) -> None:
        # The normal Qt delegate skips itemChanged when text equals the cell.
        # Confirming even that text must atomically retire the matching draft.
        if not editor.isReadOnly():
            self.tab._commit_text(*editor.property("cellTarget"), editor.text())

    def _on_close(self, editor: QLineEdit, hint: QAbstractItemDelegate.EndEditHint) -> None:
        if editor is self.editor:
            self.editor = None
        if hint == QAbstractItemDelegate.EndEditHint.RevertModelCache:
            job, _ndg, _key, _original = editor.property("cellTarget")
            self.tab._discard_draft(job)


# ============================================================
# Tab
# ============================================================


class DataTableTab(QWidget):
    """
    Tab spreadsheet: una riga per pratica, una colonna per campo canonico.

    I frame catturati vengono consolidati per NDG: le 9 schermate del router
    sono varianti di 4 pagine della stessa pratica, quindi una riga per frame
    mostrerebbe la stessa pratica nove volte, quasi sempre vuota.

    Le etichette di colonna rinominate vivono nel client, così valgono per ogni
    export (anche quello della tab Cattura).
    """

    writes_pending_changed = QtCore.pyqtSignal(bool)
    capture_requested = QtCore.pyqtSignal()

    def __init__(
        self,
        extraction_client: Any,
        parent: Optional[QWidget] = None,
        workbook_export: Optional[WorkbookExport] = None,
    ) -> None:
        super().__init__(parent)

        self._client = extraction_client
        self._export = workbook_export or WorkbookExport(extraction_client, self)
        self._current_job_id: Optional[str] = None
        self._job_selection_is_explicit = False
        self._capture_job_id: Optional[str] = None
        self._records: tuple[PracticeRecord, ...] = ()
        self._columns = _table_columns(self._client.get_column_labels())
        self._loading = False         # filling the table is not an edit
        self._reload_pending = False
        self._active_write: Optional[_WriteTask] = None
        self._queued_writes: deque[_EditWrite] = deque()
        self.last_write_failed = False
        self._result_timer = QtCore.QTimer(self)
        self._result_timer.setSingleShot(True)
        self._result_timer.timeout.connect(self._flush_results)

        self._init_ui()
        self._export.changed.connect(self._update_export_controls)
        self._update_export_controls()
        self.writes_pending_changed.connect(self._update_export_after_edit)
        # Corrected cells use theme colours: redraw them when the theme changes.
        theme.notifier().changed.connect(self._reload_current)

        self._client.practices_updated.connect(self._on_practices_updated)
        if self._client.recovered_jobs:
            with QtCore.QSignalBlocker(self.job_combo):
                for job_id in self._client.recovered_jobs:
                    self._ensure_job_item(job_id)
                self.job_combo.setCurrentIndex(self.job_combo.count() - 1)
            self._on_job_index_changed(self.job_combo.currentIndex())

    # ------------------------------------------------------------------ UI setup

    def _init_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(16)
        heading = QHBoxLayout()
        heading.setSpacing(14)
        title = QLabel("Dati estratti", self)
        title.setObjectName("pageTitle")
        heading.addWidget(title)
        self.result_count = QLabel(self)
        self.result_count.setProperty("muted", True)
        heading.addWidget(self.result_count)
        heading.addStretch()
        layout.addLayout(heading)
        toolbar = QHBoxLayout()
        toolbar.setSpacing(10)

        session_label = QLabel("Sessione", self)
        session_label.setProperty("muted", True)
        self.job_combo = session_picker(self)
        self.job_combo.setAccessibleName("Sessione da consultare")
        session_label.setBuddy(self.job_combo)
        self.job_combo.setPlaceholderText("Nessuna sessione")
        self.job_combo.currentIndexChanged.connect(self._on_job_index_changed)
        self.job_combo.activated.connect(self._remember_job_selection)

        self.search_box = QLineEdit(self)
        self.search_box.setPlaceholderText("Numero pratica, NDG, nome")
        self.search_box.setAccessibleName("Cerca per numero pratica, NDG o denominazione")
        self.search_box.setClearButtonEnabled(True)
        self.search_box.setMinimumWidth(220)
        self.search_box.setMaximumWidth(420)
        self.search_box.setToolTip("Filtra le pratiche (Ctrl+F)")
        search_action = self.search_box.addAction(
            icons.icon("search", theme.current_tokens().text_muted, 16), QLineEdit.ActionPosition.LeadingPosition
        )
        icons.bind_icon(search_action, "search", "text_muted", 16)
        self.search_box.textChanged.connect(self._apply_filter)
        QtGui.QShortcut(QtGui.QKeySequence("Ctrl+F"), self, activated=self._focus_search)

        refresh_btn = QPushButton(self)
        icons.bind_icon(refresh_btn, "refresh-cw", "text", 18)
        refresh_btn.setToolTip("Ricarica l'elenco delle sessioni e la tabella")
        refresh_btn.setAccessibleName("Ricarica")
        refresh_btn.clicked.connect(self._refresh)

        self.field_button = QPushButton("Vai al campo", self)
        self.field_button.setMenu(QMenu(self.field_button))
        self.field_button.setToolTip("Scegli una pagina e il campo da visualizzare")
        self.export_button = QPushButton("Esporta Excel", self)
        icons.bind_icon(self.export_button, "download", "text", 18)
        self._export.bind_shortcut(self.export_button)
        self.export_button.clicked.connect(self._on_export_excel)
        self.history_button = QPushButton("Storico versioni", self)
        self.history_button.setToolTip("Versioni esportate, acquisizioni, correzioni e sessioni della pratica")
        self.history_button.clicked.connect(self._show_history)

        heading.addWidget(self.history_button)
        heading.addWidget(self.export_button)
        toolbar.addWidget(session_label)
        toolbar.addWidget(self.job_combo)
        toolbar.addWidget(refresh_btn)
        toolbar.addStretch()
        toolbar.addWidget(self.search_box, 1)
        toolbar.addWidget(self.field_button)
        layout.addLayout(toolbar)

        # Shown while the operator reads another session than the one the capture writes to.
        self.capture_banner = QWidget(self)
        banner_layout = QHBoxLayout(self.capture_banner)
        banner_layout.setContentsMargins(0, 0, 0, 0)
        self.capture_banner_label = QLabel(self.capture_banner)
        self.capture_banner_label.setTextFormat(QtCore.Qt.TextFormat.PlainText)
        self.capture_banner_label.setWordWrap(True)
        banner_layout.addWidget(self.capture_banner_label, stretch=1)
        self.capture_banner_button = QPushButton("Mostra la sessione di cattura", self.capture_banner)
        self.capture_banner_button.clicked.connect(self._show_capture_job)
        banner_layout.addWidget(self.capture_banner_button)
        self.capture_banner.hide()
        layout.addWidget(self.capture_banner)

        self.export_summary = QLabel(self)
        self.export_summary.setProperty("muted", True)
        self.export_summary.setWordWrap(True)
        self.export_summary.setAlignment(QtCore.Qt.AlignmentFlag.AlignRight | QtCore.Qt.AlignmentFlag.AlignVCenter)
        layout.addWidget(self.export_summary)

        self.other_drafts = QPushButton(self)
        self.other_drafts.clicked.connect(self._open_other_draft)
        self.other_drafts.hide()
        layout.addWidget(self.other_drafts, alignment=QtCore.Qt.AlignmentFlag.AlignLeft)

        self.save_status = QLabel(self)
        self.save_status.setProperty("muted", True)
        self.save_status.hide()
        layout.addWidget(self.save_status)
        self.edit_error = QLabel(self)
        self.edit_error.setObjectName("editError")
        self.edit_error.setTextFormat(QtCore.Qt.TextFormat.PlainText)
        self.edit_error.setWordWrap(True)
        self.edit_error.hide()
        layout.addWidget(self.edit_error)

        self.draft_bar = QWidget(self)
        draft_layout = QHBoxLayout(self.draft_bar)
        draft_layout.setContentsMargins(0, 0, 0, 0)
        self.draft_label = QLabel(self.draft_bar)
        self.draft_label.setTextFormat(QtCore.Qt.TextFormat.PlainText)
        self.draft_label.setWordWrap(True)
        draft_layout.addWidget(self.draft_label, stretch=1)
        self.resume_draft_button = QPushButton("Riprendi modifica", self.draft_bar)
        self.resume_draft_button.clicked.connect(self._resume_draft)
        draft_layout.addWidget(self.resume_draft_button)
        discard = QPushButton("Scarta bozza", self.draft_bar)
        discard.clicked.connect(lambda: self._discard_draft(self._current_job_id))
        draft_layout.addWidget(discard)
        self.draft_bar.hide()
        layout.addWidget(self.draft_bar)

        self.table = FrozenColumnsTable(frozen_count=_FROZEN_COLUMNS, parent=self)
        self.table.setAccessibleName("Pratiche estratte")
        # Double click, F2 or typing corrects a cell; the NDG, the page band and rows
        # without an NDG are not editable (per-cell flag, see _set_cell).
        self.table.setEditTriggers(
            QAbstractItemView.EditTrigger.DoubleClicked
            | QAbstractItemView.EditTrigger.EditKeyPressed
            | QAbstractItemView.EditTrigger.AnyKeyPressed
        )
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setAlternatingRowColors(True)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setStretchLastSection(False)
        self.table.horizontalHeader().setToolTip("Doppio clic su un’intestazione per rinominare la colonna")
        self.table.verticalHeader().setVisible(False)
        self.table.itemChanged.connect(self._on_item_changed)
        self.table.currentCellChanged.connect(lambda *_args: self._update_export_controls())
        # The two views (scrolling and frozen) behave the same way.
        frozen = self.table.frozen_view
        for view in (self.table, frozen):
            view.verticalHeader().setDefaultSectionSize(40)
            view.horizontalHeader().setMaximumSectionSize(420)
            view.setItemDelegateForRow(_BAND_ROW, _PageBand(view))
            if self._client.has_recovery:
                view.setItemDelegate(_DraftDelegate(self, view))
            view.horizontalHeader().sectionDoubleClicked.connect(self._on_header_double_clicked)
            view.itemDelegate().closeEditor.connect(self._on_editor_closed)
            view.setContextMenuPolicy(QtCore.Qt.ContextMenuPolicy.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._on_context_menu)
        self.table.horizontalScrollBar().valueChanged.connect(self._redraw_band)
        frozen.customContextMenuRequested.connect(self._on_frozen_context_menu)

        # Empty state: says what to do instead of showing a grid with no rows.
        self.empty_state = Card(parent=self)
        empty_layout = self.empty_state.content
        center = QtCore.Qt.AlignmentFlag.AlignCenter
        empty_layout.addStretch(1)
        empty_layout.addWidget(icons.Illustration("sheets", 48, 48), 0, center)
        self.empty_title = QLabel(self.empty_state)
        self.empty_title.setObjectName("introTitle")
        self.empty_hint = QLabel(self.empty_state)
        self.empty_hint.setProperty("muted", True)
        empty_layout.addWidget(self.empty_title, 0, center)
        empty_layout.addWidget(self.empty_hint, 0, center)
        self.clear_filter_button = QPushButton("Azzera filtro", self.empty_state)
        self.clear_filter_button.clicked.connect(self.search_box.clear)
        self.capture_button = QPushButton("Vai a Cattura", self.empty_state)
        self.capture_button.clicked.connect(self.capture_requested)
        empty_layout.addWidget(self.clear_filter_button, 0, center)
        empty_layout.addWidget(self.capture_button, 0, center)
        empty_layout.addStretch(1)

        self.stack = QStackedLayout()
        self.stack.addWidget(self.empty_state)
        self.stack.addWidget(self.table)
        layout.addLayout(self.stack, stretch=1)
        self.edit_hint = QLabel("Doppio clic sulla cella per correggere  ·  Invio per confermare  ·  Esc per annullare", self)
        self.edit_hint.setProperty("muted", True)
        self.edit_hint.setWordWrap(True)
        layout.addWidget(self.edit_hint)
        self._show_matches()

    # ------------------------------------------------------------------ Slots

    def _focus_search(self) -> None:
        self.search_box.setFocus()
        self.search_box.selectAll()

    def _ensure_job_item(self, job_id: str) -> None:
        index = self.job_combo.findData(job_id)
        label = self._client.session_label(job_id)
        if index == -1:
            self.job_combo.addItem(label, job_id)
        elif self.job_combo.itemText(index) != label:
            self.job_combo.setItemText(index, label)

    def _select_job(self, job_id: str) -> None:
        self._ensure_job_item(job_id)
        self.job_combo.setCurrentIndex(self.job_combo.findData(job_id))

    @QtCore.pyqtSlot(int)
    def _remember_job_selection(self, index: int) -> None:
        if index >= 0:
            self._job_selection_is_explicit = True

    def _on_practices_updated(self, job_id: str) -> None:
        # Adding the first combo item also selects it. Defer that first render
        # just like subsequent results so one burst only needs one snapshot.
        if self._current_job_id is None:
            with QtCore.QSignalBlocker(self.job_combo):
                self._select_job(job_id)
            self._current_job_id = job_id
            self._update_export_controls()
        else:
            self._ensure_job_item(job_id)
        if job_id == self._current_job_id:
            self._reload_pending = True
            if self.isVisible() and not self._result_timer.isActive():
                self._result_timer.start(0)

    def showEvent(self, event: QtGui.QShowEvent) -> None:
        super().showEvent(event)
        if self._reload_pending:
            self._result_timer.start(0)

    def _flush_results(self) -> None:
        if self.isVisible() and self._reload_pending and self._current_job_id:
            self._load_table(self._current_job_id, results_only=True)

    def _on_job_index_changed(self, index: int) -> None:
        job_id = self.job_combo.itemData(index) if index >= 0 else None
        if job_id != self._current_job_id:
            self.leave_draft_open()
            if not self.has_pending_writes():
                self.save_status.hide()
        self._current_job_id = job_id or None
        self._update_capture_banner()
        self._update_export_controls()
        if self._current_job_id:
            self._load_table(self._current_job_id)
        else:
            self._clear_table()

    def _refresh(self) -> None:
        try:
            for job_id in self._client.get_all_job_ids():
                self._ensure_job_item(job_id)
        except Exception:
            pass
        if self._current_job_id:
            self._load_table(self._current_job_id)

    def _on_header_double_clicked(self, col_idx: int) -> None:
        if not 0 <= col_idx < len(self._columns):
            return

        column = self._columns[col_idx]
        if column.schema_key == _PRACTICE_NUMBER:
            return

        new_label, ok = QInputDialog.getText(
            self,
            "Rinomina colonna",
            "Nuovo nome per la colonna:",
            text=column.label,
        )
        if not ok:
            return
        # An empty name restores the canonical one.
        self._apply_column_label(column.schema_key, new_label)

    def _apply_column_label(self, schema_key: str, label: str) -> None:
        if self._client.has_recovery:
            self._queue_write(_EditWrite("rename", None, partial(self._client.set_column_label, schema_key, label)))
            return
        try:
            self._client.set_column_label(schema_key, label)
        except OSError as exc:
            self._show_edit_error(exc)
            return
        # L'ordine non dipende dalle label (build_columns ordina sui display_name
        # canonici), quindi rinominare non fa saltare le colonne.
        self._columns = _table_columns(self._client.get_column_labels())
        self._refresh_headers()
        self._export.changed.emit("")

    def _apply_filter(self, *_args: object) -> None:
        needle = self.search_box.text().strip().casefold()
        for offset, record in enumerate(self._records):
            self._filter_row(_FIRST_DATA_ROW + offset, record, needle)
        self._show_matches()

    def _show_matches(self) -> None:
        total = len(self._records)
        visible = total - self.table.verticalHeader().hiddenSectionCount()
        if self.search_box.text().strip():
            count = f"{visible} di {total}" if total == 1 else f"{visible} di {total} pratiche"
        else:
            count = "1 pratica" if total == 1 else f"{total} pratiche"
        self.result_count.setText(count if total else "")
        self.export_button.setVisible(bool(total))
        self.field_button.setVisible(bool(total))
        self.field_button.setEnabled(bool(visible))
        self.edit_hint.setVisible(bool(visible))
        self.search_box.setVisible(bool(total or self.search_box.text()))
        if visible:
            self.stack.setCurrentWidget(self.table)
            return
        self.empty_title.setText("Nessun risultato" if total else "Nessuna pratica da mostrare")
        self.empty_hint.setText(
            "Verifica il numero pratica, l’NDG o la denominazione e riprova." if total
            else "Le pratiche compariranno qui dopo l’elaborazione delle schermate."
        )
        self.clear_filter_button.setVisible(bool(total))
        self.capture_button.setVisible(not total)
        self.stack.setCurrentWidget(self.empty_state)

    def _filter_row(self, row: int, record: PracticeRecord, needle: str) -> None:
        # Search the displayed identifiers and the normalized NDG.
        shown_ndg = record.fields["ndg"]["value"] or ""
        searchable = f"{shown_ndg} {record.denominazione or ''} {record.ndg or ''} {record.practice_number or ''}".casefold()
        self.table.setRowHidden(row, bool(needle) and needle not in searchable)

    # ------------------------------------------------------------------ Table population

    def _clear_table(self) -> None:
        self._records = ()
        self._refresh_draft()
        self.table.clearContents()
        self.table.setRowCount(0)
        self.table.setColumnCount(0)
        self.table.sync_frozen_columns()
        self._show_matches()

    def _load_table(self, job_id: str, *, results_only: bool = False) -> None:
        # A new result must not pull the open editor away: reload as soon as the
        # operator is done (see _on_editor_closed).
        if self.table.is_editing():
            self._reload_pending = True
            return
        self._reload_pending = False

        previous = self._records if results_only else ()
        self._records = self._client.get_practices(job_id)
        if not self._records:
            self._clear_table()
            return

        self._loading = True
        try:
            first_load = self.table.columnCount() == 0
            self.table.setColumnCount(len(self._columns))
            self.table.setRowCount(_FIRST_DATA_ROW + len(self._records))

            if first_load:
                self.table.clearSpans()
                self._refresh_headers()
                self._paint_band_row()
                header = self.table.horizontalHeader()
                ndg_width = self.table.fontMetrics().horizontalAdvance("00000000") + 32
                for column, width in enumerate((ndg_width, 185, 130)):
                    header.setSectionResizeMode(column, QHeaderView.ResizeMode.Interactive)
                    self.table.setColumnWidth(column, width)

            needle = self.search_box.text().strip().casefold()
            for row_offset, record in enumerate(self._records):
                if row_offset < len(previous):
                    old = previous[row_offset]
                    if old is record or (old.edit_key == record.edit_key and old.fields == record.fields):
                        continue
                row = _FIRST_DATA_ROW + row_offset
                for col_idx, column in enumerate(self._columns):
                    self._set_cell(row, col_idx, record, column)
                self._filter_row(row, record, needle)
            if first_load:
                self.table.sync_frozen_columns()
        finally:
            self._loading = False

        self._show_matches()
        self._refresh_draft()

    def _reload_current(self) -> None:
        if self._current_job_id:
            self._load_table(self._current_job_id)

    def _refresh_headers(self) -> None:
        self.table.setHorizontalHeaderLabels([c.label for c in self._columns])
        menu = self.field_button.menu()
        menu.clear()
        groups: dict[str, QMenu] = {}
        for col_idx, column in enumerate(self._columns):
            source = _source_name(column)
            if source not in groups:
                groups[source] = menu.addMenu(source)
            action = groups[source].addAction(column.label.replace("&", "&&"))
            action.triggered.connect(partial(self._jump_to_field, col_idx))
            item = self.table.horizontalHeaderItem(col_idx)
            if item:
                hint = "" if column.schema_key == _PRACTICE_NUMBER else "\nDoppio clic per rinominare"
                item.setToolTip(f"{source} · {column.label}{hint}")

    def _jump_to_field(self, column: int) -> None:
        row = self.table.currentRow()
        if row < _FIRST_DATA_ROW or self.table.isRowHidden(row):
            row = next((r for r in range(_FIRST_DATA_ROW, self.table.rowCount())
                        if not self.table.isRowHidden(r)), -1)
        if row >= _FIRST_DATA_ROW:
            self.table.setCurrentCell(row, column)
            self.table.scrollToItem(self.table.item(row, column))
            self.table.setFocus()

    def _redraw_band(self) -> None:
        # Pixel scrolling normally repaints just the newly exposed strip.
        top = self.table.rowViewportPosition(_BAND_ROW)
        if top + self.table.rowHeight(_BAND_ROW) > 0:
            self.table.viewport().update(0, top, self.table.width(), self.table.rowHeight(_BAND_ROW))

    def _paint_band_row(self) -> None:
        """Group consecutive fields of the same source, keeping the pinned identifiers separate."""
        start = 0
        for index in range(1, len(self._columns) + 1):
            if (index < len(self._columns) and index != self.table.frozen_count
                    and _source_name(self._columns[index]) == _source_name(self._columns[start])):
                continue

            item = QTableWidgetItem("Pratica" if start == 0 else _source_name(self._columns[start]))
            item.setFlags(QtCore.Qt.ItemFlag.ItemIsEnabled)
            self.table.setItem(_BAND_ROW, start, item)
            if index > start + 1:
                self.table.setSpan(_BAND_ROW, start, 1, index - start)
            start = index

    def _set_cell(self, row: int, col: int, record: PracticeRecord, column: ColumnSpec) -> None:
        if column.schema_key == _PRACTICE_NUMBER:
            item = QTableWidgetItem(record.practice_number or "—")
            item.setFlags(item.flags() & ~QtCore.Qt.ItemFlag.ItemIsEditable)
            self.table.setItem(row, col, item)
            return
        field = record.fields.get(column.schema_key) or {}
        value = field.get("value")
        item = QTableWidgetItem("" if value is None else str(value))
        if record.excluded_reason is not None:
            item.setFlags(item.flags() & ~QtCore.Qt.ItemFlag.ItemIsEditable)
            item.setToolTip(f"Sessione esclusa dalla pratica {record.practice_number}: {record.excluded_reason}")
            self.table.setItem(row, col, item)
            return
        if is_correctable(record, column.schema_key):
            item.setFlags(item.flags() | QtCore.Qt.ItemFlag.ItemIsEditable)
        else:
            item.setFlags(item.flags() & ~QtCore.Qt.ItemFlag.ItemIsEditable)
        if field.get("corrected"):
            # Marked with background, icon and tooltip: never colour alone.
            tokens = theme.current_tokens()
            original = field.get("original_value")
            shown = "(vuoto)" if original is None or str(original).strip() == "" else str(original)
            item.setData(CORRECTED_ROLE, True)
            item.setBackground(QBrush(QColor(tokens.corrected_bg)))
            item.setForeground(QBrush(QColor(tokens.text)))
            item.setIcon(icons.icon("pencil", tokens.corrected_icon, 14))
            item.setToolTip(f"Valore originale: {shown}")
        if column.schema_key == "ndg" and record.practice_number:
            item.setToolTip(f"Numero pratica {record.practice_number}")
        elif not field.get("corrected") and (len(item.text()) > 40 or "\n" in item.text()):
            item.setToolTip("<p>" + escape(item.text()).replace("\n", "<br>") + "</p>")
        self.table.setItem(row, col, item)

    # ------------------------------------------------------------------ Correzioni

    def _show_edit_error(self, exc: OSError | str) -> None:
        self.edit_error.setText(f"Modifica non salvata. {exc}")
        self.edit_error.show()

    def has_pending_writes(self) -> bool:
        return self._active_write is not None

    def _queue_write(self, request: _EditWrite) -> None:
        if self.has_pending_writes():
            # Text supersedes earlier unsent text for this editor only. Confirm
            # and discard are ordered barriers and must never be coalesced.
            if request.action == "draft" and self._queued_writes:
                last = self._queued_writes[-1]
                if last.action == "draft" and last.editor_id == request.editor_id:
                    self._queued_writes.pop()
            self._queued_writes.append(request)
            return
        self.last_write_failed = False
        self.edit_error.hide()
        self.save_status.setText("Salvataggio…")
        self.save_status.show()
        self.draft_bar.hide()
        self._start_write(request)
        self.writes_pending_changed.emit(True)

    def _start_write(self, request: _EditWrite) -> None:
        task = _WriteTask(request)
        task.result.finished.connect(self._on_write_finished, QtCore.Qt.ConnectionType.QueuedConnection)
        self._active_write = task
        QtCore.QThreadPool.globalInstance().start(task)

    @QtCore.pyqtSlot(object, str)
    def _on_write_finished(self, request: _EditWrite, error: str) -> None:
        for view in (self.table, self.table.frozen_view):
            delegate = view.itemDelegate()
            editor = delegate.editor if isinstance(delegate, _DraftDelegate) else None
            if editor is not None and id(editor) == request.editor_id:
                if error:
                    editor.setText(editor.property("savedText"))
                    editor.setReadOnly(True)
                else:
                    editor.setProperty("savedText", request.text)
        if error:
            self.last_write_failed = True
            self._queued_writes.clear()
            self.save_status.hide()
            self._show_edit_error(error)
        elif request.action == "rename":
            self._columns = _table_columns(self._client.get_column_labels())
            self._refresh_headers()
        elif request.action == "confirm" and request.job == self._current_job_id:
            self._reload_current()
        if self._queued_writes:
            self._start_write(self._queued_writes.popleft())
            return
        self._active_write = None
        if not error:
            labels = {"draft": "Bozza salvata.", "discard": "Bozza scartata."}
            self.save_status.setText(labels.get(request.action, "Modifica salvata."))
            self.save_status.setVisible(request.job is None or request.job == self._current_job_id)
        self._refresh_draft()
        self.writes_pending_changed.emit(False)

    def _refresh_draft(self) -> None:
        job_id = self._current_job_id
        others = [job for job in self._client.draft_job_ids() if job != job_id]
        self.other_drafts.setText("Bozza in un’altra sessione" if len(others) == 1 else f"Bozze in altre sessioni ({len(others)})")
        self.other_drafts.setVisible(bool(others))
        draft = self._client.get_cell_draft(job_id) if job_id and self._client.has_recovery else None
        if not draft or self.table.is_editing() or self.has_pending_writes():
            self.draft_bar.hide()
            return
        column = next((c for c in self._columns if c.schema_key == draft["key"]), None)
        label = column.label if column else draft["key"]
        target = draft["ndg"]
        identity = f"pratica {target[4:]}" if target.startswith("pef:") else f"NDG {target}"
        self.draft_label.setText(
            f"Bozza per {label} · {identity}. Conferma la modifica per includerla nell’esportazione."
        )
        self.resume_draft_button.setEnabled(
            column is not None and any(record.edit_key == draft["ndg"] for record in self._records)
        )
        self.draft_bar.show()

    def _open_other_draft(self) -> None:
        jobs = [job for job in self._client.draft_job_ids() if job != self._current_job_id]
        if len(jobs) == 1:
            self.set_job_id(jobs[0])
        elif jobs:
            menu = QMenu(self)
            for job in jobs:
                action = menu.addAction(self._client.session_label(job))
                action.triggered.connect(lambda _checked=False, job_id=job: self.set_job_id(job_id))
            menu.exec(self.other_drafts.mapToGlobal(self.other_drafts.rect().bottomLeft()))
            menu.deleteLater()

    def _resume_draft(self) -> None:
        if not self._current_job_id:
            return
        draft = self._client.get_cell_draft(self._current_job_id)
        if draft:
            col = next(i for i, c in enumerate(self._columns) if c.schema_key == draft["key"])
            for row, record in enumerate(self._records, _FIRST_DATA_ROW):
                if record.edit_key == draft["ndg"]:
                    if self.table.isRowHidden(row):
                        self.search_box.clear()
                    item = self.table.item(row, col)
                    self.table.setCurrentItem(item)
                    self.table.scrollToItem(item)
                    self.table.editItem(item)
                    break

    def _discard_draft(self, job_id: Optional[str]) -> None:
        if job_id:
            self._queue_write(_EditWrite("discard", job_id, partial(self._client.clear_cell_draft, job_id)))

    def _edit_target(self, row: int, col: int) -> Optional[tuple[str, str, str, Optional[str]]]:
        index = row - _FIRST_DATA_ROW
        job_id = self._current_job_id
        if not job_id or not 0 <= index < len(self._records) or not 0 <= col < len(self._columns):
            return None
        record, key = self._records[index], self._columns[col].schema_key
        if not record.ndg or record.excluded_reason is not None or not is_correctable(record, key):
            return None
        field = record.fields[key]
        original = field["original_value"] if field.get("corrected") else field["value"]
        return job_id, record.edit_key, key, None if original is None else str(original)

    def _commit_text(self, job_id: str, ndg: str, key: str, original: Optional[str], text: str) -> None:
        typed = clean_correction(text)
        if typed == clean_correction(original):
            save = partial(self._client.clear_correction, job_id, ndg, key)
        else:
            save = partial(self._client.set_correction, job_id, ndg, key, typed)
        if self._client.has_recovery:
            self._queue_write(_EditWrite("confirm", job_id, save))
            return
        try:
            save()
        except OSError as exc:
            self._show_edit_error(exc)

    def _on_item_changed(self, item: QTableWidgetItem) -> None:
        if self._loading:
            return
        target = self._edit_target(item.row(), item.column())
        if target:
            self._commit_text(*target, item.text())
        # Also for a cell that is not correctable: redraw from the real state.
        QtCore.QTimer.singleShot(0, self._reload_current)

    def _on_editor_closed(self, *_args: object) -> None:
        if self._reload_pending:
            QtCore.QTimer.singleShot(0, self._reload_current)
        else:
            QtCore.QTimer.singleShot(0, self._refresh_draft)

    def _restore_original(self, row: int, col: int) -> None:
        index = row - _FIRST_DATA_ROW
        job_id = self._current_job_id
        if not job_id or not 0 <= index < len(self._records) or not 0 <= col < len(self._columns):
            return
        clear = partial(self._client.clear_correction, job_id, self._records[index].edit_key, self._columns[col].schema_key)
        if self._client.has_recovery:
            self._queue_write(_EditWrite("confirm", job_id, clear))
            return
        try:
            clear()
        except OSError as exc:
            self._show_edit_error(exc)
        self._reload_current()

    def _on_context_menu(self, pos: QtCore.QPoint) -> None:
        self._show_cell_menu(self.table.itemAt(pos), self.table.viewport().mapToGlobal(pos))

    def _on_frozen_context_menu(self, pos: QtCore.QPoint) -> None:
        index = self.table.frozen_view.indexAt(pos)
        item = self.table.item(index.row(), index.column()) if index.isValid() else None
        self._show_cell_menu(item, self.table.frozen_view.viewport().mapToGlobal(pos))

    def _show_cell_menu(self, item: Optional[QTableWidgetItem], global_pos: QtCore.QPoint) -> None:
        if item is None:
            return
        # exec() runs a nested event loop: a frame can land meanwhile and the reload deletes
        # every item, so only plain values read now may be used afterwards.
        row, col = item.row(), item.column()
        menu = QMenu(self)
        restore = menu.addAction("Ripristina originale")
        restore.setEnabled(bool(item.data(CORRECTED_ROLE)))
        if menu.exec(global_pos) is restore:
            self._restore_original(row, col)

    # ------------------------------------------------------------------ Export

    def selected_practice(self) -> Optional[str]:
        """The PEF practice of the selected row; without a selection, the practice of a session of PEF rows."""
        index = self.table.currentRow() - _FIRST_DATA_ROW
        if 0 <= index < len(self._records):
            return self._records[index].practice_number or None
        if not hasattr(self._client, "practice_export_status"):
            return None
        return practice_of_session(self._client, self._current_job_id)

    def _on_export_excel(self) -> None:
        number = self.selected_practice()
        if number is not None:
            self._export.start_practice(self, number)
        else:
            self._export.start(self, self._current_job_id)

    def _show_history(self) -> None:
        number = self.selected_practice()
        if number is not None:
            VersionHistoryDialog(self._client, number, self).exec()

    @QtCore.pyqtSlot(str)
    def _update_export_controls(self, changed_job: str = "") -> None:
        if changed_job and changed_job != self._current_job_id:
            return
        number = self.selected_practice()
        self.history_button.setVisible(number is not None)
        if number is not None:
            self._export.update_practice_controls(self.export_button, self.export_summary, number,
                                                  self._current_job_id)
            self.export_button.setToolTip(f"Esporta la pratica {number} in un nuovo Excel versionato (Ctrl+E)")
        else:
            self._export.update_controls(self.export_button, self.export_summary, self._current_job_id)
            self.export_button.setToolTip("Esporta tutte le pratiche della sessione in Excel (Ctrl+E)")

    @QtCore.pyqtSlot(bool)
    def _update_export_after_edit(self, pending: bool) -> None:
        self._export.set_edits_pending(pending, self.last_write_failed)

    # ------------------------------------------------------------------ Public API

    def leave_draft_open(self) -> None:
        """Close the editor without treating a session change or exit as confirmation."""
        for view in (self.table, self.table.frozen_view):
            delegate = view.itemDelegate()
            if isinstance(delegate, _DraftDelegate) and delegate.editor is not None:
                delegate.closeEditor.emit(delegate.editor, QAbstractItemDelegate.EndEditHint.NoHint)

    def set_job_id(self, job_id: Optional[str]) -> None:
        """Select a session explicitly, for example to recover a draft."""
        if job_id:
            self._job_selection_is_explicit = True
            self._display_job(job_id)

    def follow_capture_job(self, job_id: Optional[str]) -> None:
        if job_id and not self._job_selection_is_explicit:
            self._display_job(job_id)

    def set_capture_job(self, job_id: Optional[str]) -> None:
        """The session the capture writes to (None when it stops): it is shown and the explicit choice resets."""
        self._capture_job_id = job_id or None
        if job_id:
            self._job_selection_is_explicit = False
            self._display_job(job_id)
        self._update_capture_banner()

    def _show_capture_job(self) -> None:
        if self._capture_job_id:
            self._job_selection_is_explicit = False
            self._display_job(self._capture_job_id)

    def _update_capture_banner(self) -> None:
        capture, shown = self._capture_job_id, self._current_job_id
        if capture and shown and capture != shown:
            self.capture_banner_label.setText(
                f"Stai consultando la {self._client.session_label(shown)}. "
                f"La cattura in corso scrive nella {self._client.session_label(capture)}.")
            self.capture_banner.show()
        else:
            self.capture_banner.hide()

    def _display_job(self, job_id: str) -> None:
        self._select_job(job_id)
        if self._reload_pending:
            self._load_table(job_id, results_only=True)
