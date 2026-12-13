"""Finestra principale dell'applicazione Edge Agent."""

from __future__ import annotations

from typing import List, Optional, Sequence

from PyQt6 import QtCore, QtGui, QtWidgets
import app_paths
import operator_dialog
import theme
import win_startup
from config import AgentConfig
from local_extraction_client import LocalExtractionClient

from .capture_tab import CaptureTab
from .data_table_tab import DataTableTab
from .debug_tab import DebugTab
from .process_map import ProcessMap
from .queue_tab import QueueTab
from .shell import StatusHeader
from .tray_alerts import (
    AlertEvent,
    AlertSeverity,
    StartupController,
    TrayBackend,
    TrayController,
    TrayState,
    tray_icon,
)
from .workbook_export import WorkbookExport
from . import win_effects

# ============================================================
# Closing with unexported data
# ============================================================


def leave_message(labels: Sequence[str], pending: int, *, recoverable: bool = False) -> str:
    """Text of the dialog shown when closing with sessions not exported yet."""
    parts = []
    if labels:
        parts.append("Ci sono dati non ancora esportati:\n" + "\n".join(f"• {label}" for label in labels))
    if recoverable:
        if pending:
            parts.append(f"{pending} frame ancora in elaborazione. Il lavoro salvato riprenderà alla riapertura.")
        parts.append("Le sessioni salvate resteranno disponibili alla riapertura, anche per l’esportazione.")
        return "\n\n".join(parts)
    if pending > 0:
        note = "il loro risultato non sarà incluso" if labels else "se esci ora andranno persi"
        parts.append(f"{pending} frame ancora in elaborazione: {note}.")
    if labels:
        parts.append("Se esci ora andranno persi.")
    return "\n\n".join(parts)


# ============================================================
# Window
# ============================================================

OPERATOR_MISSING_NOTICE = ("Operatore non indicato. Premi «Cambia operatore» e inserisci nome e cognome: "
                           "fino ad allora cattura, correzioni, decisioni ed export sono sospesi.")


class MainWindow(QtWidgets.QMainWindow):
    """
    Finestra principale dell'app Edge Agent.

    Contiene:
        - una barra di navigazione in alto (Cattura, Dati estratti, Coda, Mappa, Debug LLM con --debug);
        - una barra di stato sempre visibile con Avvia/Ferma e riduzione in system tray;
        - la tab "Cattura" per gestire job e worker di screenshot BPER;
        - la tab "Dati estratti" con una riga per pratica consolidata;
        - il controller di system tray e notifiche non invasive a 3 livelli.
    """

    quit_completed = QtCore.pyqtSignal()
    _unexpected_error_signal = QtCore.pyqtSignal(str)

    def __init__(
        self,
        config: AgentConfig,
        show_debug: bool = False,
        parent: Optional[QtWidgets.QWidget] = None,
        extraction_client: Optional[LocalExtractionClient] = None,
        tray_backend: Optional[TrayBackend] = None,
        startup_controller: Optional[StartupController] = None,
        *,
        operator: Optional[str] = None,
    ) -> None:
        super().__init__(parent)
        if extraction_client is None and operator is None:
            raise ValueError("L'operatore è obbligatorio: chiedilo prima di aprire la finestra.")

        self.config = config
        self._show_debug = show_debug
        self._close_pending = False
        self._close_after_export = False
        self._close_after_write = False
        self._discard_confirmed = False
        self._quit_requested = False
        self._shutdown_done = False
        self._recovery_failed = False
        self._resume_selected = False
        self._queue_tab_index = 2
        # The name given at launch covers the first capture; every later capture asks again (ADR 0057).
        self._operator_confirmed = True
        self.extraction_client = extraction_client or LocalExtractionClient(
            parent=self, recovery_dir=app_paths.recovery_dir(), operator=operator,
        )
        self.workbook_export = WorkbookExport(self.extraction_client, self)
        self.workbook_export.settled.connect(self._after_export)

        self.tray = TrayController(
            self,
            backend=tray_backend,
            startup_controller=startup_controller if startup_controller is not None else win_startup,
        )

        self.setWindowTitle("BPER Edge Agent")
        self.setWindowIcon(tray_icon(TrayState.IDLE))
        self.resize(1180, 760)
        self._init_ui()

        # Marshal uncaught exceptions safely onto the Qt GUI thread.
        self._unexpected_error_signal.connect(
            self._handle_unexpected_error_queued,
            QtCore.Qt.ConnectionType.QueuedConnection,
        )

        # Title bar (and Mica, if enabled) follow the theme, also when Windows switches.
        # A bound method, not a lambda: Qt drops the connection with the window.
        self._effects_applied = False
        QtWidgets.QApplication.instance().styleHints().colorSchemeChanged.connect(self._on_scheme_changed)

    # ------------------------------------------------------------------ UI setup

    def _init_ui(self) -> None:
        # Tab opzionale di debug LLM (visibile solo con --debug)
        self.debug_tab = None
        if self._show_debug:
            self.debug_tab = DebugTab(parent=self)

        # Tab di cattura
        self.capture_tab = CaptureTab(
            config=self.config,
            api_client=self.extraction_client,
            parent=self,
            debug_tab=self.debug_tab,
            workbook_export=self.workbook_export,
        )

        # Tab dati estratti (spreadsheet)
        self.data_tab = DataTableTab(
            extraction_client=self.extraction_client,
            parent=self,
            workbook_export=self.workbook_export,
        )

        self.header = StatusHeader(self)
        self.header.set_tray_available(self.tray.is_active)
        self.nav = self.header.nav
        self.stack = QtWidgets.QStackedWidget(self)

        self.stack.addWidget(self.capture_tab)
        self.nav.add_page("Cattura", "scan")
        self.stack.addWidget(self.data_tab)
        self.nav.add_page("Dati estratti", "table")
        if self.debug_tab is not None:
            self.stack.addWidget(self.debug_tab)
            self.nav.add_page("Debug", "bug")
        self.queue_tab = QueueTab(self.extraction_client, self)
        self.stack.addWidget(self.queue_tab)
        self._queue_tab_index = self.nav.add_page("Coda", "refresh-cw")
        self.process_map = ProcessMap(self, debug=self._show_debug)
        self.stack.addWidget(self.process_map)
        self.nav.add_page("Mappa", "search")

        root = QtWidgets.QWidget(self)
        layout = QtWidgets.QVBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self.header)
        self.recovery_notice = QtWidgets.QLabel(self)
        self.recovery_notice.setTextFormat(QtCore.Qt.TextFormat.PlainText)
        self.recovery_notice.setWordWrap(True)
        self.recovery_notice.setMargin(10)
        self.recovery_notice.hide()
        layout.addWidget(self.recovery_notice)
        # Shown while the declared operator is missing: the pages below are locked (ADR 0060).
        self.operator_notice = QtWidgets.QLabel(OPERATOR_MISSING_NOTICE, self)
        self.operator_notice.setTextFormat(QtCore.Qt.TextFormat.PlainText)
        self.operator_notice.setWordWrap(True)
        self.operator_notice.setMargin(10)
        self.operator_notice.hide()
        layout.addWidget(self.operator_notice)
        layout.addWidget(self.stack, stretch=1)
        self.setCentralWidget(root)

        self.nav.page_selected.connect(self._on_page_selected)
        self.data_tab.capture_requested.connect(self._show_capture)
        self.header.toggle_requested.connect(self._toggle_capture)
        self.header.tray_requested.connect(self.hide_to_tray)
        self.header.operator_change_requested.connect(self.change_operator)
        self._sync_operator()
        self.capture_tab.running_changed.connect(self._on_running_changed)
        self.capture_tab.running_changed.connect(self.process_map.set_running)
        self.capture_tab.process_updated.connect(self.process_map.show_progress)
        self.capture_tab.stopping.connect(self._on_capture_stopping)
        self.capture_tab.counters_changed.connect(self._on_counters)
        self.capture_tab.alert_raised.connect(self.handle_alert)
        self.capture_tab.health_changed.connect(self._on_capture_health)
        self.data_tab.writes_pending_changed.connect(self._on_writes_pending)
        self.capture_tab.resume_selected.connect(self._on_resume_selected)

        self.tray.open_requested.connect(self.restore_from_tray)
        self.tray.hide_requested.connect(self.hide_to_tray)
        self.tray.toggle_capture_requested.connect(self._toggle_capture)
        self.tray.export_requested.connect(self._export_from_tray)
        self.workbook_export.changed.connect(self._sync_tray_export)
        self.tray.quit_requested.connect(self.request_quit)
        self.tray.notification_clicked.connect(self._open_for_alert)
        self.tray.startup_error.connect(self._on_startup_error)
        QtGui.QShortcut(QtGui.QKeySequence("Ctrl+Q"), self, activated=self.request_quit)

        self._on_resume_selected(self.capture_tab.get_current_job_id() is not None)
        self.capture_tab.refresh_counters()
        self.extraction_client.history_warning.connect(self._on_history_warning)
        self.extraction_client.recovery_error.connect(self._on_recovery_error)
        if self.extraction_client.recovered_from_backup:
            self._on_history_warning(
                "Sessioni ripristinate dalla copia di riserva. Verifica gli ultimi dati acquisiti."
            )
        if self.extraction_client.history_problem:
            self._on_history_warning(self.extraction_client.history_problem)
        if self.extraction_client.recovery_problem:
            self._on_recovery_error(self.extraction_client.recovery_problem)

    # ------------------------------------------------------------------ Tray & Alerts

    def hide_to_tray(self) -> None:
        """Hide the window into the system tray while keeping background capture alive."""
        if not self.tray.is_active:
            self.showMinimized()
            return
        self.hide()
        self.tray.set_window_visible(False)
        self.tray.notify_minimized_to_tray()

    def restore_from_tray(self) -> None:
        """Explicitly show and focus the window following a user action."""
        win_effects.bring_to_front(self)
        self.tray.set_window_visible(True)
        self.tray.clear_non_fatal_alert()

    def surface_without_focus(self) -> None:
        """Reveal the window for a critical alert without stealing focus from the browser."""
        win_effects.show_without_activating(self)
        win_effects.flash_taskbar(self, count=3)
        self.tray.set_window_visible(True)

    # ------------------------------------------------------------------ Operator (ADR 0057)

    def _ask_operator(self) -> Optional[str]:
        if (not self.isVisible() or self.isMinimized()) and self.tray.is_active:
            self.restore_from_tray()
        return operator_dialog.ask_operator_name(self, exit_label="Annulla")

    def _set_operator(self, name: Optional[str]) -> None:
        self.extraction_client.set_operator(name)
        self._sync_operator()

    def _sync_operator(self) -> None:
        """Show who signs. While the declared operator is missing the pages are locked: nothing is signed
        "non registrato" by someone who did not give a name (ADR 0060)."""
        missing = self.extraction_client.operator_missing
        self.header.set_operator(self.extraction_client.operator, missing=missing)
        self.stack.setEnabled(not missing)
        self.operator_notice.setVisible(missing)

    def change_operator(self) -> None:
        """«Cambia operatore»: from now on captures, corrections and exports are signed by the new name."""
        name = self._ask_operator()
        if name is not None:
            self._set_operator(name)
            self._operator_confirmed = True

    def handle_relaunch(self) -> None:
        """The app launched again while open: show it and ask who is working now.

        Leaving the question unanswered clears the operator, stops the capture and locks the pages
        until «Cambia operatore» gives a name: nothing is captured, corrected, decided or exported
        without one (ADR 0060).
        """
        self.restore_from_tray()
        name = self._ask_operator()
        if name is None:
            self._set_operator(None)
            self._operator_confirmed = False
            if self.capture_tab.is_running():
                self.capture_tab.stop_capture()
            return
        self._set_operator(name)
        self._operator_confirmed = True

    def _confirm_operator_for_capture(self) -> bool:
        """Each capture after the first asks the name again; without a name the capture does not start."""
        if self._operator_confirmed and self.extraction_client.operator is not None:
            return True
        name = self._ask_operator()
        if name is None:
            return False
        self._set_operator(name)
        return True

    def auto_start_capture(self) -> None:
        """Start capture automatically on daemon launch unless recovery is halted."""
        if self._recovery_failed or self.capture_tab.is_running():
            return
        if not self._confirm_operator_for_capture():
            return
        self._operator_confirmed = False
        self.capture_tab.start_capture(silent_errors=True)

    @QtCore.pyqtSlot(object)
    def handle_alert(self, event: AlertEvent) -> None:
        """Route a domain alert through the 3-tier tray and non-focus surfacing policy."""
        decision = self.tray.handle_alert(event)
        if event.severity is AlertSeverity.CRITICAL and not self._recovery_failed:
            self.recovery_notice.setText(f"{event.title}. {event.message}")
            self.recovery_notice.show()
        if decision.surface_window_no_focus:
            self.surface_without_focus()
        if decision.notify and event.code.startswith("workflow_") and not self.tray.is_active:
            self.statusBar().showMessage(f"{event.title}. {event.message}", 6000)

    def report_unexpected_error(self, text: str) -> None:
        """Thread-safe entry point for uncaught exceptions from error_report."""
        self._unexpected_error_signal.emit(text)

    @QtCore.pyqtSlot(str)
    def _handle_unexpected_error_queued(self, text: str) -> None:
        """Non-modal critical handler on the GUI thread; avoids leaking raw text to OS toasts."""
        self.capture_tab.log_warning(f"[UNCAUGHT] {text}")
        self.handle_alert(
            AlertEvent(
                code="uncaught_exception",
                severity=AlertSeverity.CRITICAL,
                title="Errore imprevisto",
                message="Si è verificato un errore imprevisto. Controlla lo stato del salvataggio e il registro attività.",
                target_tab=0,
                cooldown_seconds=5.0,
            )
        )

    def request_quit(self) -> None:
        """Perform a real application exit (used by tray 'Esci' and Ctrl+Q)."""
        self._quit_requested = True
        self.close()

    def handle_session_commit(self, _manager: object = None) -> None:
        """Release worker, recovery client, and tray icon cleanly on OS logoff/shutdown."""
        self._quit_requested = True
        self.prepare_shutdown()

    def prepare_shutdown(self, *, stop_capture: bool = True) -> None:
        """Idempotent resource teardown for app.quit() / OS session end / closeEvent."""
        if self._shutdown_done:
            return
        self._shutdown_done = True
        if stop_capture:
            worker = self.capture_tab.worker
            self.capture_tab.stop_capture()
            if worker is not None and hasattr(worker, "wait"):
                try:
                    worker.wait(1500)
                except RuntimeError:
                    pass
        self.data_tab.leave_draft_open()
        self.extraction_client.shutdown()
        self.tray.shutdown()

    def _open_for_alert(self, target_tab: object) -> None:
        self.restore_from_tray()
        if target_tab == "queue":
            self.nav.set_current(self._queue_tab_index)
        elif target_tab == "process_map":
            self.nav.set_current(self.stack.indexOf(self.process_map))
        elif isinstance(target_tab, int) and 0 <= target_tab < self.stack.count():
            self.nav.set_current(target_tab)

    def _export_from_tray(self) -> None:
        self.restore_from_tray()
        if self.extraction_client.operator_missing:
            self.change_operator()
            if self.extraction_client.operator_missing:
                return
        self.capture_tab._on_export_excel()

    @QtCore.pyqtSlot()
    def _sync_tray_export(self) -> None:
        self.tray.export_action.setEnabled(self.capture_tab.export_button.isEnabled())

    @QtCore.pyqtSlot(str, str)
    def _on_capture_health(self, health: str, detail: str) -> None:
        self.tray.set_health(health, detail)

    @QtCore.pyqtSlot(str)
    def _on_startup_error(self, message: str) -> None:
        self.capture_tab.log_warning(message)
        self.handle_alert(
            AlertEvent(
                code="startup_error",
                severity=AlertSeverity.WARNING,
                title="Avvio automatico",
                message=message,
                target_tab=0,
            )
        )

    @QtCore.pyqtSlot(str)
    def _on_history_warning(self, message: str) -> None:
        self.capture_tab.log_warning(message)
        if not self._recovery_failed:
            self.recovery_notice.setText(message)
            self.recovery_notice.show()
        self.handle_alert(
            AlertEvent(
                code="history_warning",
                severity=AlertSeverity.WARNING,
                title="Avviso copia di sicurezza",
                message=message,
                target_tab=0,
            )
        )

    @QtCore.pyqtSlot(str)
    def _on_recovery_error(self, message: str) -> None:
        self._recovery_failed = True
        self.capture_tab.stop_capture()
        self.header.toggle_button.setEnabled(False)
        self.tray.set_fatal_error(True)
        self.tray.set_capture_enabled(False)
        full_message = f"Salvataggio della sessione interrotto. {message}"
        self.recovery_notice.setText(full_message)
        self.recovery_notice.show()
        self.handle_alert(
            AlertEvent(
                code="recovery_error",
                severity=AlertSeverity.CRITICAL,
                title="Salvataggio interrotto",
                message=full_message,
                target_tab=0,
            )
        )

    # ------------------------------------------------------------------ Eventi

    def _on_scheme_changed(self, _scheme: QtCore.Qt.ColorScheme) -> None:
        self._apply_window_effects()

    def _show_capture(self) -> None:
        self.nav.set_current(0)

    def showEvent(self, event: QtGui.QShowEvent) -> None:  # type: ignore[override]
        super().showEvent(event)
        self.tray.set_window_visible(True)
        if not self._effects_applied:
            self._effects_applied = True
            self._apply_window_effects()

    def hideEvent(self, event: QtGui.QHideEvent) -> None:  # type: ignore[override]
        super().hideEvent(event)
        self.tray.set_window_visible(False)

    def _apply_window_effects(self) -> None:
        win_effects.apply_window_effects(self, dark=theme.current_tokens().name == "dark")

    @QtCore.pyqtSlot(int)
    def _on_page_selected(self, index: int) -> None:
        if self.stack.widget(index) is self.data_tab:
            self.data_tab.follow_capture_job(self.capture_tab.get_current_job_id())
        self.stack.setCurrentIndex(index)

    def _toggle_capture(self) -> None:
        if self._recovery_failed:
            return
        if self.capture_tab.is_running():
            self.capture_tab.stop_capture()
        elif self._confirm_operator_for_capture():
            self._operator_confirmed = False
            self.capture_tab.start_capture()

    def _on_capture_stopping(self) -> None:
        self.header.set_stopping()
        self.tray.set_capture_state(True, resume_selected=self._resume_selected, stopping=True)

    def _on_resume_selected(self, selected: bool) -> None:
        self._resume_selected = selected
        self.header.set_resume_selected(selected)
        self.tray.set_capture_state(self.capture_tab.is_running(), resume_selected=selected)

    def _on_running_changed(self, running: bool) -> None:
        self.header.set_running(running)
        self.data_tab.set_capture_job(self.capture_tab.get_current_job_id() if running else None)
        if running and not self._recovery_failed:
            self.tray.clear_recoverable_alerts()
            self.recovery_notice.hide()
        self.tray.set_capture_state(running, resume_selected=self._resume_selected)
        if self._recovery_failed:
            self.header.toggle_button.setEnabled(False)
            self.tray.set_capture_enabled(False)
        if self._close_pending and not running:
            self._close_pending = False
            self.close()

    def _on_counters(self, queued: int, done: int) -> None:
        job_id = self.capture_tab.get_current_job_id()
        practices = self.extraction_client.practice_count(job_id) if job_id else 0
        session = self.extraction_client.session_label(job_id) if job_id else ""
        self.header.set_counters(queued, done, practices, session)
        self.capture_tab.set_summary(queued, done, practices)
        self.tray.set_counters(queued, done, practices)
        self._sync_tray_export()

    # ------------------------------------------------------------------ Chiusura finestra

    def _on_writes_pending(self, pending: bool) -> None:
        if pending or not self._close_after_write:
            return
        self._close_after_write = False
        self.statusBar().clearMessage()
        if self.data_tab.last_write_failed:
            self._quit_requested = False
            if not self.isVisible() or self.isMinimized():
                self.restore_from_tray()
            self.nav.set_current(1)
        else:
            QtCore.QTimer.singleShot(0, self.close)

    def _ask_leave_unexported(self, labels: List[str], pending: int) -> bool:
        """True if the operator chooses to leave without exporting."""
        box = QtWidgets.QMessageBox(self)
        box.setIcon(QtWidgets.QMessageBox.Icon.Warning)
        box.setWindowTitle("Dati non esportati")
        durable = self.extraction_client.has_recovery
        box.setText(leave_message(labels, pending, recoverable=durable))
        back = box.addButton("Torna all'app", QtWidgets.QMessageBox.ButtonRole.RejectRole)
        if durable:
            leave = box.addButton("Esci e conserva le sessioni", QtWidgets.QMessageBox.ButtonRole.AcceptRole)
        else:
            leave = box.addButton("Esci senza esportare", QtWidgets.QMessageBox.ButtonRole.DestructiveRole)
        box.setDefaultButton(back)
        box.setEscapeButton(back)
        box.exec()
        return box.clickedButton() is leave

    @QtCore.pyqtSlot(bool)
    def _after_export(self, success: bool) -> None:
        if self._close_after_export:
            self._close_after_export = False
            self.statusBar().clearMessage()
            if success:
                QtCore.QTimer.singleShot(0, self.close)
            else:
                self._discard_confirmed = False
                self._quit_requested = False

    def closeEvent(self, event: QtGui.QCloseEvent) -> None:  # type: ignore[override]
        if not self._quit_requested and self.tray.is_active and self.config.close_to_tray:
            event.ignore()
            self.hide_to_tray()
            return
        if self.workbook_export.busy:
            self._close_after_export = True
            self.statusBar().showMessage("La finestra si chiuderà al termine dell'esportazione.")
            event.ignore()
            return
        if self._close_pending:
            event.ignore()
            return
        if self.data_tab.has_pending_writes():
            self._close_after_write = True
            self.data_tab.leave_draft_open()
            self.statusBar().showMessage("Chiusura in attesa del salvataggio delle modifiche…")
            event.ignore()
            return
        # Before stopping the capture: whoever goes back must lose nothing.
        if not self._discard_confirmed:
            # A frame that finishes during the export check must appear in at least one count.
            pending = self.extraction_client.frames_in_progress()
            unexported = self.extraction_client.unexported_jobs()
            practices = self.extraction_client.unexported_practices()
            if unexported or practices or pending > 0:
                if (not self.isVisible() or self.isMinimized()) and self.tray.is_active:
                    self.restore_from_tray()
                labels = [f"Pratica {number}" for number in practices]
                labels += [self.extraction_client.session_label(job_id) for job_id in unexported]
                if not self._ask_leave_unexported(labels, pending):
                    self._quit_requested = False
                    event.ignore()
                    return
                self._discard_confirmed = True
        self.capture_tab.stop_capture()
        if self.capture_tab.is_running():
            # Keep the QThread and its window alive while an outstanding capture returns.
            self._close_pending = True
            event.ignore()
            return
        self.prepare_shutdown(stop_capture=False)
        self._discard_confirmed = False
        self._quit_requested = False
        super().closeEvent(event)
        self.quit_completed.emit()
