"""Tab per la cattura degli screenshot."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from PyQt6 import QtCore, QtGui
from PyQt6 import QtWidgets
from PyQt6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTextEdit,
    QComboBox,
    QMessageBox,
)
from config import AgentConfig
from workers.capture import (
    BaseCaptureWorker,
    BPERCaptureWorker,
)

from . import icons
from .navigation_card import NavigationCard
from .overlay import CaptureBorderOverlay, CaptureLockOverlay
from .queue_tab import reading_status
from .tray_alerts import AlertEvent, AlertSeverity
from .widgets import Card, CollapsiblePanel, session_picker
from .workbook_export import WorkbookExport, practice_of_session


class CaptureTab(QWidget):
    """Run the selected session with the installation's capture settings."""

    MAX_WATCHDOG_RESTARTS = 3
    WATCHDOG_BACKOFF_MS = (2000, 5000, 10000)
    WATCHDOG_HEALTHY_RESET_MS = 60_000

    running_changed = QtCore.pyqtSignal(bool)        # cattura avviata / fermata
    stopping = QtCore.pyqtSignal()
    counters_changed = QtCore.pyqtSignal(int, int)   # (frame inviati, risultati elaborati)
    resume_selected = QtCore.pyqtSignal(bool)
    alert_raised = QtCore.pyqtSignal(object)         # AlertEvent
    health_changed = QtCore.pyqtSignal(str, str)     # (state, detail)
    process_updated = QtCore.pyqtSignal(str, dict)

    def __init__(
            self,
            config: AgentConfig,
            api_client: Any,
            parent: Optional[QtWidgets.QWidget] = None,
            debug_tab: Optional[QtWidgets.QWidget] = None,
            workbook_export: Optional[WorkbookExport] = None,
    ) -> None:
        super().__init__(parent)

        self.config = config
        self.api_client = api_client
        self._export = workbook_export or WorkbookExport(api_client, self)

        self.worker: Optional[BaseCaptureWorker] = None
        self._stopping = False
        self._intentional_stop = False
        self._watchdog_restarts = 0
        self._job_id: Optional[str] = None
        self._overlay: Optional[CaptureBorderOverlay] = None
        self._capture_lock_overlay: CaptureLockOverlay | None = None
        self._capture_lock: tuple[str, int] | None = None
        self._acknowledged_capture_lock: tuple[str, int] | None = None
        self._debug_tab: Optional[QtWidgets.QWidget] = debug_tab
        self._n_results: int = 0
        self._n_queued: int = 0
        self._error_messages: set[str] = set()  # distinct errors since the capture started
        self._manual_page: str = ""
        self._manual_timer = QtCore.QTimer(self)
        self._manual_timer.setSingleShot(True)
        self._manual_timer.timeout.connect(self._submit_manual_capture)
        self._watchdog_timer = QtCore.QTimer(self)
        self._watchdog_timer.setSingleShot(True)
        self._watchdog_timer.timeout.connect(self._restart_from_watchdog)
        self._healthy_timer = QtCore.QTimer(self)
        self._healthy_timer.setSingleShot(True)
        self._healthy_timer.timeout.connect(self._reset_watchdog_budget)

        self._init_ui()
        self._export.changed.connect(self._update_export_controls)
        self._update_export_controls()
        if getattr(self.api_client, "has_recovery", False):
            # Recovered sessions are listed with their date; a launch starts a new one unless
            # the operator picks one to resume (ADR 0056).
            for job_id in self.api_client.recovered_jobs:
                self.session_combo.addItem(self.api_client.session_label(job_id), job_id)
        # A running capture keeps its original session.
        self.running_changed.connect(self.settings_card.setDisabled)
        self.running_changed.connect(self.navigation_card.set_live)

        # Connessioni uniche al client (vive quanto la finestra): i contatori
        # filtrano per job_id, quindi nessun connect/disconnect per sessione.
        if hasattr(self.api_client, "result_ready"):
            self.api_client.result_ready.connect(self._on_result_ready_count)
        if hasattr(self.api_client, "frame_queued"):
            self.api_client.frame_queued.connect(self._on_frame_queued)

    # ------------------------------------------------------------------ UI setup

    def _init_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QtWidgets.QScrollArea(self)
        scroll.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
        scroll.setWidgetResizable(True)
        outer.addWidget(scroll)
        body = QWidget()
        scroll.setWidget(body)
        layout = QVBoxLayout(body)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(18)

        heading = QHBoxLayout()
        title = QLabel("Cattura pratiche", self)
        title.setObjectName("pageTitle")
        heading.addWidget(title)
        heading.addStretch(1)

        self.settings_card = QWidget(self)
        controls = QHBoxLayout(self.settings_card)
        controls.setContentsMargins(0, 0, 0, 0)
        controls.setSpacing(12)
        self.session_combo = session_picker(self.settings_card)
        self.session_combo.addItem("Nuova sessione", None)
        self.session_combo.currentIndexChanged.connect(self._select_capture_session)
        session_label = QLabel("Sessione", self.settings_card)
        session_label.setBuddy(self.session_combo)
        controls.addWidget(session_label)
        controls.addWidget(self.session_combo)
        if not getattr(self.api_client, "has_recovery", False):
            session_label.hide()
            self.session_combo.hide()
        heading.addWidget(self.settings_card)
        layout.addLayout(heading)

        workspace = QHBoxLayout()
        workspace.setSpacing(18)
        self.intro = Card(parent=self)
        self.intro.content.addStretch()
        center = QtCore.Qt.AlignmentFlag.AlignCenter
        self.intro.content.addWidget(icons.Illustration("capture-guide", 270, 153), 0, center)
        self.intro_title = QLabel(self.intro)
        self.intro_title.setObjectName("introTitle")
        self.intro_hint = QLabel(self.intro)
        self.intro_hint.setProperty("muted", True)
        for label in (self.intro_title, self.intro_hint):
            label.setWordWrap(True)
            label.setAlignment(center)
            self.intro.content.addWidget(label)
        self.intro.content.addStretch()
        workspace.addWidget(self.intro, 3)

        self.navigation_card = NavigationCard(self)
        self.navigation_card.hide()
        self.navigation_card.availability_requested.connect(self._set_view_available)
        self.navigation_card.reopen_requested.connect(self._reopen_view)
        workspace.addWidget(self.navigation_card, 3)
        workspace.addWidget(self._summary_card(), 2)
        layout.addLayout(workspace, 3)
        self.verification_notice = QLabel("Verifica in corso. Tieni visibile la testata PEF con il numero pratica.", self)
        self.verification_notice.setWordWrap(True)
        self.verification_notice.hide()
        layout.addWidget(self.verification_notice)
        self._show_intro()

        self.manual = Card(parent=self)
        actions = QHBoxLayout()
        actions.setSpacing(12)
        self.manual.content.addLayout(actions)
        self.force_page_combo = QComboBox(self.manual)
        self.force_page_combo.setAccessibleName("Vista da acquisire manualmente")
        self.force_page_combo.setEnabled(False)
        self.force_page_combo.setMinimumContentsLength(16)
        self.force_page_combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.force_page_combo.setToolTip("Pagina da acquisire subito")
        manual_label = QLabel("Acquisizione manuale", self.manual)
        manual_label.setBuddy(self.force_page_combo)
        self.force_capture_button = QPushButton("Acquisisci ora", self.manual)
        icons.bind_icon(self.force_capture_button, "camera", "text", 18)
        self.force_capture_button.setToolTip("Se l’app copre la pagina, si riduce a icona. Hai tre secondi per mostrare PEF.")
        self.force_capture_button.clicked.connect(self._on_force_capture)
        actions.addWidget(manual_label)
        actions.addWidget(self.force_page_combo, 1)
        actions.addWidget(self.force_capture_button)
        self.force_capture_button.setEnabled(False)
        self.manual_feedback = QLabel(self.manual)
        self.manual_feedback.setProperty("muted", True)
        self.manual_feedback.setWordWrap(True)
        self.manual_feedback.hide()
        self.manual.content.addWidget(self.manual_feedback)
        layout.addWidget(self.manual)
        self.manual.hide()

        self.log_text = QTextEdit(self)
        self.log_text.setReadOnly(True)
        self.log_text.document().setMaximumBlockCount(1000)
        self.log_text.setLineWrapMode(QTextEdit.LineWrapMode.NoWrap)
        self.log_text.setFont(QtGui.QFont("Consolas", 9))
        self.log_panel = CollapsiblePanel("Registro attività", self.log_text, self)
        self.log_panel.set_summary("Nessuna attività")
        layout.addWidget(self.log_panel, 2)

    def _summary_card(self) -> Card:
        card = Card("Riepilogo sessione", self)
        card.content.addStretch()
        self._totals: list[QLabel] = []
        for icon, name in (("monitor", "Schermate acquisite"), ("clock", "In elaborazione"),
                           ("sheets", "Pratiche estratte")):
            row = QHBoxLayout()
            row.setSpacing(14)
            tile = QtWidgets.QFrame(card)
            tile.setObjectName("statIcon")
            inset = QHBoxLayout(tile)
            inset.setContentsMargins(10, 10, 10, 10)
            inset.addWidget(icons.Illustration(icon, 22, 22))
            row.addWidget(tile, 0, QtCore.Qt.AlignmentFlag.AlignVCenter)
            row.addWidget(QLabel(name, card), 1)
            count = QLabel("0", card)
            count.setAccessibleName(name)
            count.setObjectName("statValue")
            self._totals.append(count)
            row.addWidget(count)
            card.content.addLayout(row)
            card.content.addStretch()

        self.export_button = QPushButton("Esporta Excel", card)
        icons.bind_icon(self.export_button, "download", "text", 18)
        self._export.bind_shortcut(self.export_button)
        self.export_button.setToolTip("Esporta in Excel (Ctrl+E)")
        self.export_button.clicked.connect(self._on_export_excel)
        self.export_summary = QLabel(card)
        self.export_summary.setProperty("muted", True)
        self.export_summary.setWordWrap(True)
        card.content.addWidget(self.export_summary)
        card.content.addWidget(self.export_button)
        self.set_summary(0, 0, 0)
        return card

    def set_summary(self, queued: int, done: int, practices: int) -> None:
        for label, value in zip(self._totals, (queued, max(0, queued - done), practices)):
            label.setText(str(value))

    def _show_intro(self) -> None:
        self.navigation_card.hide()
        self.intro.show()
        resume = self.session_combo.currentData() is not None
        self.intro_title.setText("Continua la sessione" if resume else "Apri una pratica in PEF")
        action = "Riprendi" if resume else "Avvia"
        self.intro_hint.setText(
            f"Premi {action} o F9, poi porta PEF in primo piano.\n"
            "Qui vedrai quale schermata aprire a ogni passo."
        )

    # ------------------------------------------------------------------ Helpers

    @property
    def job_id(self) -> Optional[str]:
        return self._job_id

    @job_id.setter
    def job_id(self, value: Optional[str]) -> None:
        self._job_id = value
        self._update_export_controls()

    @staticmethod
    def _load_bper_page_names(router_mode: str) -> list:
        """Nomi pagina acquisibili dal registro (per il combo 'Acquisisci ora')."""
        try:
            import app_paths
            from page_registry import PageRegistry
            registry = PageRegistry.load(app_paths.templates_dir() / "prompts.json")
            return registry.names(router_mode)
        except Exception:
            return []

    def _log(self, message: str, summary: Optional[str] = None) -> None:
        """Append a technical line to the log; `summary` is what the closed panel shows."""
        ts = datetime.now().strftime("%H:%M:%S")
        self.log_text.append(f"[{ts}] {message}")
        self.log_text.ensureCursorVisible()
        if "[ERROR]" in message or message.startswith("[WORKER ERROR]"):
            # Distinct messages: a failing backend repeats itself every loop.
            self._error_messages.add(message)
        if summary != "":
            self.log_panel.set_summary(self._summary_line(message if summary is None else summary))

    def _summary_line(self, text: str) -> str:
        line = text if len(text) <= 90 else text[:87] + "…"
        if self._error_messages:
            word = "errore" if len(self._error_messages) == 1 else "errori"
            line += f"  ·  {len(self._error_messages)} {word}"
        return line

    def log_error_count(self) -> int:
        return len(self._error_messages)

    def log_warning(self, message: str) -> None:
        self._log(f"[AVVISO] {message}")

    def _create_job_id(self) -> Optional[str]:
        """Avvia un nuovo job locale e ritorna il job_id."""
        job_id = self.api_client.start_job()
        if not job_id:
            self._log("[ERROR] Impossibile creare un nuovo job.")
            return None
        self._log(f"Nuovo job avviato: {job_id}", summary="Nuova sessione avviata.")
        return job_id

    def _select_capture_session(self, _index: int) -> None:
        self.job_id = self.session_combo.currentData()
        self._show_intro()
        self.resume_selected.emit(self.job_id is not None)
        self.refresh_counters()

    def refresh_counters(self) -> None:
        # Worker signals can predate the window or arrive after a newer snapshot.
        self._n_queued, self._n_results = (
            self.api_client.capture_counts(self.job_id) if self.job_id else (0, 0)
        )
        self.counters_changed.emit(self._n_queued, self._n_results)

    @QtCore.pyqtSlot(str, dict)
    def _on_navigation(self, job_id: str, progress: dict[str, Any]) -> None:
        if self.sender() is self.worker and job_id == self.job_id:
            if not self._stopping and "capture_lock" in progress:
                self._update_capture_lock(job_id, progress["capture_lock"])
            if progress.get("screen_practice_number"):
                self.verification_notice.hide()
            self.navigation_card.show_progress(progress)
            self.process_updated.emit(job_id, progress)

    def _update_capture_lock(self, job_id: str, lock: dict[str, Any] | None) -> None:
        if lock is None:
            if self._capture_lock is not None and self._capture_lock == self._acknowledged_capture_lock:
                self._capture_lock = None
                can_force = self.force_page_combo.count() > 0 and hasattr(self.worker, "force_capture")
                self.force_page_combo.setEnabled(can_force)
                self.force_capture_button.setEnabled(can_force)
            return

        lock_id = lock["id"]
        current = (job_id, lock_id)
        if self._acknowledged_capture_lock is not None and (
            current == self._acknowledged_capture_lock or lock_id < self._acknowledged_capture_lock[1]
        ):
            return
        if self._capture_lock is not None:
            if lock_id < self._capture_lock[1]:
                return
            if lock_id == self._capture_lock[1] and self._capture_lock_overlay is not None:
                # The same worker lock can follow a selection into another job.
                self._capture_lock = current
                return

        self._hide_capture_lock_overlay()
        self._capture_lock = current
        self._manual_timer.stop()
        self._manual_page = ""
        self.manual_feedback.hide()
        self.verification_notice.hide()
        self.force_page_combo.setEnabled(False)
        self.force_capture_button.setEnabled(False)
        overlay = CaptureLockOverlay(lock["title"], lock["message"])
        self._capture_lock_overlay = overlay
        overlay.resume_requested.connect(self._resume_locked_capture)
        overlay.stop_requested.connect(self._stop_locked_capture)
        self.destroyed.connect(overlay.hide)
        self.destroyed.connect(overlay.deleteLater)
        overlay.present(self._capture_screen())

    @QtCore.pyqtSlot()
    def _resume_locked_capture(self) -> None:
        if self.sender() is not self._capture_lock_overlay or self._capture_lock is None or self._stopping:
            return
        job_id, lock_id = self._capture_lock
        worker = self.worker
        if job_id != self.job_id or not isinstance(worker, BPERCaptureWorker):
            return
        self._acknowledged_capture_lock = self._capture_lock
        self._hide_capture_lock_overlay()
        self.verification_notice.show()
        worker.resume_capture(job_id, lock_id)

    @QtCore.pyqtSlot()
    def _stop_locked_capture(self) -> None:
        if self.sender() is self._capture_lock_overlay:
            self.stop_capture()

    def _hide_capture_lock_overlay(self) -> None:
        overlay = self._capture_lock_overlay
        self._capture_lock_overlay = None
        if overlay is not None:
            overlay.hide()
            overlay.deleteLater()

    def _capture_screen(self) -> QtGui.QScreen | None:
        screens = QtGui.QGuiApplication.screens()
        if not screens:
            return None
        index = int(self.config.monitor_index or 1) - 1
        # A missing monitor has no stand-in: the worker pauses capture, and no border marks another screen.
        return screens[index] if 0 <= index < len(screens) else None

    def _set_view_available(self, ndg: str, name: str, available: bool) -> None:
        if isinstance(self.worker, BPERCaptureWorker):
            self.worker.set_page_available(ndg, name, available)

    def _reopen_view(self, ndg: str, name: str) -> None:
        if isinstance(self.worker, BPERCaptureWorker):
            self.worker.reopen_page(ndg, name)

    # ------------------------------------------------------------------ Gestione worker

    def start_capture(self, *, from_watchdog: bool = False, silent_errors: bool = False) -> None:
        if self.worker is not None:
            if not from_watchdog and not silent_errors:
                QMessageBox.warning(self, "Avviso", "Cattura già in corso.")
            return

        if not from_watchdog:
            self._watchdog_restarts = 0
            self._watchdog_timer.stop()
        self._intentional_stop = False

        job_id = (self.job_id if from_watchdog and self.job_id else None) or self.session_combo.currentData() or self._create_job_id()
        if not job_id:
            if from_watchdog or silent_errors:
                self._emit_alert(
                    "worker_stopped",
                    AlertSeverity.CRITICAL,
                    "Cattura interrotta",
                    "Impossibile avviare la sessione di cattura. Apri la scheda Cattura e verifica.",
                )
            else:
                QMessageBox.critical(
                    self,
                    "Avvio non riuscito",
                    "Non riesco ad avviare la sessione. Chiudi e riapri l'app; "
                    "se succede ancora, contatta l'assistenza.",
                )
            return

        self.job_id = job_id
        if not from_watchdog:
            self._error_messages.clear()
        if from_watchdog:
            self._log("Riavvio automatico della cattura BPER.")
            self.refresh_counters()
        elif self.session_combo.currentData():
            self._log(f"Ripresa della sessione: {self.api_client.session_label(job_id)}")
            self.refresh_counters()
        else:
            self._n_queued = self._n_results = 0
            self.counters_changed.emit(0, 0)

        self.intro.hide()
        self.navigation_card.show_progress({"status": "recognizing", "action": "Porta in primo piano la schermata PEF da acquisire."})
        self.navigation_card.setVisible(True)

        # A worker belongs to one session. Avoid retaining the tab during deferred deletion.
        def job_id_getter() -> str:
            return job_id

        worker: BaseCaptureWorker = BPERCaptureWorker(
            config=self.config,
            job_id_getter=job_id_getter,
            api_client=self.api_client,
            parent=self,
        )
        worker.navigation_changed.connect(self._on_navigation)
        if not from_watchdog:
            self._log("Avvio cattura BPER.")
        # Popola combo pagine dal registro locale (modalità solo offline: ml)
        pages = self._load_bper_page_names("ml")
        self.force_page_combo.clear()
        for name in pages:
            self.force_page_combo.addItem(name)
        can_force = len(pages) > 0 and hasattr(worker, "force_capture")
        self.force_page_combo.setEnabled(can_force)
        self.force_capture_button.setEnabled(can_force)
        self.manual_feedback.setText("Sullo stesso monitor hai 3 secondi per mostrare PEF dopo aver premuto Acquisisci ora.")
        self.manual_feedback.setVisible(can_force)
        self.manual.setVisible(can_force)

        # Collega segnali del worker
        worker.tick.connect(self._on_worker_tick)
        worker.error.connect(self._on_worker_error)
        worker.finished.connect(self._on_worker_finished)
        if hasattr(worker, "manual_capture_feedback"):
            worker.manual_capture_feedback.connect(self._on_manual_feedback)
        if hasattr(worker, "alert"):
            worker.alert.connect(self._on_worker_alert)
        if hasattr(worker, "health_changed"):
            worker.health_changed.connect(self.health_changed)
        # Debug LLM: collega se tab presente
        try:
            if self._debug_tab is not None:
                if hasattr(self._debug_tab, "append_json"):
                    worker.llm_debug.connect(self._debug_tab.append_json)
                if hasattr(self._debug_tab, "append_log"):
                    worker.tick.connect(self._debug_tab.append_log)
        except Exception:
            pass

        self.worker = worker
        self.worker.start_capture()

        # Mostra overlay bordo rosso sul monitor selezionato (se abilitato)
        try:
            if self.config.show_capture_border:
                screen = self._capture_screen()
                if screen is not None:
                    self._overlay = CaptureBorderOverlay(screen.geometry())
                    self._overlay.show()
        except Exception:
            # l'overlay non è critico; ignora errori
            self._overlay = None

        self._healthy_timer.start(self.WATCHDOG_HEALTHY_RESET_MS)
        self.health_changed.emit("ok", "")
        self.running_changed.emit(True)
        # Aggiorna stato bottoni forza scatto (se non settato sopra)
        if isinstance(self.worker, BPERCaptureWorker):
            has_pages = self.force_page_combo.count() > 0 and self._capture_lock is None
            self.force_page_combo.setEnabled(has_pages)
            self.force_capture_button.setEnabled(has_pages)

    def stop_capture(self) -> None:
        self._intentional_stop = True
        was_waiting_restart = self._watchdog_timer.isActive()
        self._watchdog_timer.stop()
        self._healthy_timer.stop()
        self._watchdog_restarts = 0
        if self.worker is None:
            if was_waiting_restart:
                self._log("Riavvio automatico annullato.")
                self.running_changed.emit(False)
            return
        if self._stopping:
            return

        self._stopping = True
        self._manual_timer.stop()
        self._manual_page = ""
        self.manual_feedback.hide()
        self.verification_notice.hide()
        self._hide_capture_lock_overlay()
        self._log("Richiesta arresto cattura...")
        self.navigation_card.set_live(False)
        self.force_page_combo.setEnabled(False)
        self.force_capture_button.setEnabled(False)
        self.manual.hide()
        self.stopping.emit()
        self.worker.stop()

    @QtCore.pyqtSlot()
    def _on_worker_finished(self) -> None:
        worker = self.worker
        if worker is None or worker is not self.sender():
            return
        unexpected = bool(getattr(worker, "unexpected_exit", False)) and not self._intentional_stop
        capture_was_locked = self._capture_lock is not None
        self._hide_capture_lock_overlay()
        self._capture_lock = self._acknowledged_capture_lock = None
        self.worker = None
        self._manual_timer.stop()
        self._manual_page = ""
        self.manual_feedback.hide()
        self.verification_notice.hide()
        self._healthy_timer.stop()
        self.navigation_card.finish_capture()
        worker.deleteLater()
        self._stopping = False
        self.manual.hide()
        self.force_capture_button.setEnabled(False)
        self.force_page_combo.setEnabled(False)
        if self._overlay is not None:
            self._overlay.hide()
            self._overlay.deleteLater()
            self._overlay = None
        if unexpected:
            if capture_was_locked:
                self._emit_alert(
                    "worker_stopped", AlertSeverity.CRITICAL, "Cattura arrestata",
                    "La cattura si è fermata durante la pausa. Verifica la pratica prima di riavviare.",
                )
                self.running_changed.emit(False)
            else:
                self._handle_unexpected_worker_exit()
            return
        in_flight = self._n_queued - self._n_results
        if in_flight > 0:
            self._log("Cattura terminata. Attendi la fine delle elaborazioni prima di esportare.")
        else:
            self._log("Cattura arrestata.")
        self.running_changed.emit(False)

    def _reset_watchdog_budget(self) -> None:
        if self.worker is not None and not self._stopping:
            self._watchdog_restarts = 0

    def _handle_unexpected_worker_exit(self) -> None:
        if self._watchdog_restarts < self.MAX_WATCHDOG_RESTARTS:
            self._watchdog_restarts += 1
            attempt = self._watchdog_restarts
            delay_ms = self.WATCHDOG_BACKOFF_MS[min(attempt - 1, len(self.WATCHDOG_BACKOFF_MS) - 1)]
            self._log(
                f"[AVVISO] Worker di cattura terminato in modo imprevisto; "
                f"riavvio automatico ({attempt}/{self.MAX_WATCHDOG_RESTARTS}) tra {delay_ms / 1000:.0f}s."
            )
            self._emit_alert(
                "worker_restarting",
                AlertSeverity.WARNING,
                "Ripristino cattura in corso",
                f"Il servizio di cattura si è interrotto in modo imprevisto. "
                f"Riavvio automatico ({attempt}/{self.MAX_WATCHDOG_RESTARTS})…",
                cooldown_seconds=2.0,
            )
            self._watchdog_timer.start(delay_ms)
            return

        self._log("[ERROR] Riavvio automatico della cattura esaurito: intervento richiesto.")
        self._emit_alert(
            "worker_stopped",
            AlertSeverity.CRITICAL,
            "Cattura interrotta",
            "Il servizio di cattura si è arrestato più volte e richiede verifica. "
            "Controlla il registro attività prima di riavviare.",
            cooldown_seconds=5.0,
        )
        self.running_changed.emit(False)

    def _restart_from_watchdog(self) -> None:
        if self._intentional_stop or self.worker is not None:
            return
        self.start_capture(from_watchdog=True)

    def _emit_alert(
        self,
        code: str,
        severity: AlertSeverity,
        title: str,
        message: str,
        *,
        target_tab: int | str = 0,
        cooldown_seconds: float = 60.0,
    ) -> None:
        self.alert_raised.emit(
            AlertEvent(
                code=code,
                severity=severity,
                title=title,
                message=message,
                target_tab=target_tab,
                cooldown_seconds=cooldown_seconds,
            )
        )

    @QtCore.pyqtSlot(str, str, str, str)
    def _on_worker_alert(self, code: str, severity_name: str, title: str, message: str) -> None:
        severity = {
            "critical": AlertSeverity.CRITICAL,
            "warning": AlertSeverity.WARNING,
            "info": AlertSeverity.INFO,
        }.get(severity_name, AlertSeverity.WARNING)
        if code.startswith("workflow_"):
            self._emit_alert(code, severity, title, message, target_tab="process_map", cooldown_seconds=0.0)
        else:
            target_tab: int | str = "queue" if code == "extraction_failures" else 0
            self._emit_alert(code, severity, title, message, target_tab=target_tab)

    def _on_worker_tick(self, message: str) -> None:
        # Keep diagnostics in the expanded log. A warning still needs attention.
        summary = ""
        if "Inquadratura non normalizzata" in message:
            summary = "Cattura automatica sospesa. Porta la finestra PEF in primo piano sul monitor selezionato."
        elif message.startswith("[BPER] Forza scatto"):
            summary = "Acquisizione manuale non riuscita. Mostra la schermata e riprova."
        elif message.startswith(("⚠", "[ERRORE]", "[ERROR]", "[Router] Errore", "[Cattura] Errore")):
            summary = "Controlla il registro attività."
        self._log(message, summary=summary)

    def _on_worker_error(self, exc: Exception) -> None:
        # Technical line in the log; whoever keeps it closed reads a plain sentence.
        self._log(
            f"[WORKER ERROR] {type(exc).__name__}: {exc}",
            # The capture goes on: the worker reports the error every loop and retries.
            summary="Errore durante la cattura. Apri il registro per i dettagli.",
        )

    # ------------------------------------------------------------------ Azioni backend

    def _guided_practice(self) -> Optional[str]:
        if not hasattr(self.api_client, "practice_export_status"):
            return None
        return practice_of_session(self.api_client, self.job_id)

    def _on_export_excel(self) -> None:
        number = self._guided_practice()
        if number is not None:
            self._export.start_practice(self, number, self._log)
        else:
            self._export.start(self, self.job_id, self._log)

    @QtCore.pyqtSlot(str)
    def _update_export_controls(self, changed_job: str = "") -> None:
        if changed_job and changed_job != self.job_id:
            return
        number = self._guided_practice()
        if number is not None:
            self._export.update_practice_controls(self.export_button, self.export_summary, number, self.job_id)
        else:
            self._export.update_controls(self.export_button, self.export_summary, self.job_id)
        self.export_button.setVisible(self.job_id is not None)

    def _on_frame_queued(self, job_id: str, _page_type: str) -> None:
        if job_id == self.job_id:
            if getattr(self.api_client, "has_recovery", False) and self.session_combo.findData(job_id) < 0:
                with QtCore.QSignalBlocker(self.session_combo):
                    self.session_combo.addItem(self.api_client.session_label(job_id), job_id)
                    self.session_combo.setCurrentIndex(self.session_combo.findData(job_id))
                self.resume_selected.emit(True)
            self.refresh_counters()

    def _on_result_ready_count(self, job_id: str, result: dict) -> None:
        if job_id == self.job_id:
            self.refresh_counters()
            # OCR can finish successfully even when the practice still needs this view.
            sequence = result["_capture_sequence"]
            row = next((item for item in self.api_client.queue_snapshot().rows
                        if item.job_id == job_id and item.sequence == sequence), None)
            page = result.get("_page_type") or result.get("screen_id") or "Schermata"
            outcome = reading_status(row) if row else "Verifica esito in Coda"
            self._log(f"{outcome} · {page}")

    # ------------------------------------------------------------------ API pubblica

    def get_current_job_id(self) -> Optional[str]:
        return self.job_id

    def is_running(self) -> bool:
        return self.worker is not None or self._watchdog_timer.isActive()

    # ------------------------------------------------------------------ Forza scatto handler
    def _on_force_capture(self) -> None:
        if self._stopping or self._manual_page or self._capture_lock is not None:
            return
        if not self.worker:
            QMessageBox.warning(self, "Nessun worker", "Avvia prima la cattura.")
            return
        page = self.force_page_combo.currentText().strip()
        if not page:
            QMessageBox.warning(self, "Selezione mancante", "Seleziona una pagina da forzare.")
            return
        if not hasattr(self.worker, "force_capture"):
            QMessageBox.warning(self, "Azione non disponibile", "Lo scatto manuale non è disponibile per questo worker.")
            return
        self._manual_page = page
        self.force_capture_button.setEnabled(False)
        if self._covers_capture_monitor():
            self._show_manual_feedback("Scatto tra 3 secondi. Porta in primo piano la schermata PEF.")
            self.window().showMinimized()
            self._manual_timer.start(3000)
        else:
            self._submit_manual_capture()

    def _covers_capture_monitor(self) -> bool:
        window = self.window()
        target = self._capture_screen()
        return bool(window.isVisible() and not window.isMinimized() and target
                    and target.geometry().intersects(window.frameGeometry()))

    def _submit_manual_capture(self) -> None:
        if self._stopping or self._capture_lock is not None or not isinstance(self.worker, BPERCaptureWorker):
            return
        if self._covers_capture_monitor():
            self._on_manual_feedback("Scatto annullato. Lascia in primo piano la schermata PEF e riprova.")
            return
        # Only the capture thread touches the camera.
        self.worker.force_capture(self._manual_page)
        self._show_manual_feedback(f"Scatto richiesto · {self._manual_page}")

    def _show_manual_feedback(self, message: str) -> None:
        self.manual_feedback.setText(message)
        self.manual_feedback.show()
        self._log(message)

    @QtCore.pyqtSlot(str)
    def _on_manual_feedback(self, message: str) -> None:
        if not self._manual_page or self._stopping or self._capture_lock is not None:
            return
        self._manual_page = ""
        self.force_capture_button.setEnabled(True)
        self._show_manual_feedback(message)
        if self.window().isMinimized():
            QtWidgets.QApplication.alert(self.window(), 3000)
