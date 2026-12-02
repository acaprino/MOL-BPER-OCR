"""Behavioral tests for system tray, 3-tier notification policy, and MainWindow daemon flow."""

from __future__ import annotations

import os
import sys
import threading
import time
from pathlib import Path
from typing import Any, Callable, Iterator

import pytest

pytestmark = pytest.mark.usefixtures("isolated_edge_backup")
pytest.importorskip("PyQt6.QtWidgets")

os.environ.setdefault("LLM_API_KEY", "test-key")

from PIL import Image
from PyQt6 import QtCore, QtGui, QtWidgets
from PyQt6.QtGui import QCloseEvent

import error_report
import local_extraction_client as lec
from config import AgentConfig
import ui.capture_tab as capture_tab_module
from ui import win_effects
from ui.main_window import MainWindow
from ui.tray_alerts import (
    AlertEvent,
    AlertSeverity,
    NotificationPolicy,
    QtSystemTrayAdapter,
    TrayState,
    tray_icon,
)


class ScriptedPipeline:
    def extract_from_image(self, img: Image.Image, screen_id: str) -> dict[str, Any]:
        fields = {"ndg": {"value": "123", "confidence": 1.0}, "tipo": {"value": "BPI Mutui", "confidence": 1.0}}
        return {"screen_id": screen_id, "fields": fields, "_status": "OK"}


class FakeTrayBackend:
    """In-memory TrayBackend seam for deterministic testing offscreen."""

    def __init__(self, *, available: bool = True) -> None:
        self.available = available
        self.visible = False
        self.icon: QtGui.QIcon | None = None
        self.tooltip = ""
        self.menu: QtWidgets.QMenu | None = None
        self.messages: list[tuple[str, str, str, int]] = []
        self._on_activated: Callable[[], None] | None = None
        self._on_message_clicked: Callable[[], None] | None = None

    def is_available(self) -> bool:
        return self.available

    def show(self) -> None:
        self.visible = True

    def hide(self) -> None:
        self.visible = False

    def set_icon(self, icon: QtGui.QIcon) -> None:
        self.icon = icon

    def set_tooltip(self, text: str) -> None:
        self.tooltip = text

    def set_menu(self, menu: QtWidgets.QMenu) -> None:
        self.menu = menu

    def show_message(self, title: str, message: str, severity: AlertSeverity, timeout_ms: int = 6000) -> None:
        self.messages.append((title, message, severity.value, timeout_ms))

    def bind_callbacks(
        self,
        on_activated: Callable[[], None],
        on_message_clicked: Callable[[], None],
    ) -> None:
        self._on_activated = on_activated
        self._on_message_clicked = on_message_clicked

    def trigger_click(self) -> None:
        if self._on_activated is not None:
            self._on_activated()

    def click_last_message(self) -> None:
        if self._on_message_clicked is not None:
            self._on_message_clicked()


class FakeStartupController:
    def __init__(self, *, supported: bool = True, enabled: bool = False) -> None:
        self.supported = supported
        self.enabled = enabled
        self.calls: list[bool] = []

    def is_supported(self) -> bool:
        return self.supported

    def is_enabled(self) -> bool:
        return self.enabled

    def set_enabled(self, enabled: bool) -> bool:
        self.calls.append(enabled)
        self.enabled = enabled
        return True


class FakeWorker(QtCore.QObject):
    tick = QtCore.pyqtSignal(str)
    error = QtCore.pyqtSignal(Exception)
    llm_debug = QtCore.pyqtSignal(str)
    navigation_changed = QtCore.pyqtSignal(str, dict)
    alert = QtCore.pyqtSignal(str, str, str, str)
    health_changed = QtCore.pyqtSignal(str, str)
    finished = QtCore.pyqtSignal()

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(kwargs.get("parent"))
        self.started = False
        self.stopped = False

    def start_capture(self) -> None:
        self.started = True

    def stop(self) -> None:
        self.stopped = True
        self.finished.emit()

    def wait(self, _ms: int) -> bool:
        return True


# ============================================================
# NotificationPolicy (pure 3-tier rules)
# ============================================================


def test_policy_keeps_info_silent_unless_explicit() -> None:
    now = [100.0]
    policy = NotificationPolicy(clock=lambda: now[0])
    event = AlertEvent(code="page_ok", severity=AlertSeverity.INFO, title="Acquisita", message="Pagina 1")
    decision = policy.evaluate(event)
    assert not decision.notify
    assert not decision.surface_window_no_focus
    assert not decision.flash_taskbar


def test_policy_routes_warning_to_notification_only_without_opening_window() -> None:
    now = [100.0]
    policy = NotificationPolicy(clock=lambda: now[0])
    event = AlertEvent(
        code="practice_conflict",
        severity=AlertSeverity.WARNING,
        title="Conflitto pratica/NDG",
        message="NDG diverso",
        cooldown_seconds=60.0,
    )
    first = policy.evaluate(event)
    assert first.notify is True
    assert first.surface_window_no_focus is False
    assert first.flash_taskbar is False
    assert first.tray_state is TrayState.WARNING

    # Duplicate warning inside cooldown is deduplicated.
    now[0] += 10.0
    duplicate = policy.evaluate(event)
    assert duplicate.notify is False

    # After cooldown expires, warning notifies again.
    now[0] += 55.0
    later = policy.evaluate(event)
    assert later.notify is True


def test_policy_snooze_mutes_warnings_but_never_mutes_critical_alerts() -> None:
    now = [200.0]
    policy = NotificationPolicy(clock=lambda: now[0])
    policy.snooze(minutes=30)
    assert policy.is_snoozed()

    warn = AlertEvent(code="framing", severity=AlertSeverity.WARNING, title="Avviso", message="Finestra non trovata")
    crit = AlertEvent(code="recovery_error", severity=AlertSeverity.CRITICAL, title="Errore critico", message="Disco pieno")

    warn_decision = policy.evaluate(warn)
    assert warn_decision.notify is False
    assert warn_decision.surface_window_no_focus is False
    assert warn_decision.tray_state is TrayState.WARNING

    crit_decision = policy.evaluate(crit)
    assert crit_decision.notify is True
    assert crit_decision.surface_window_no_focus is True
    assert crit_decision.flash_taskbar is True
    assert crit_decision.tray_state is TrayState.ERROR

    now[0] += 30 * 60 + 1
    assert not policy.is_snoozed()
    assert policy.evaluate(warn).notify is True


@pytest.mark.parametrize("state", list(TrayState))
def test_tray_icon_renders_non_empty_pixmap_for_every_state(qapp: QtWidgets.QApplication, state: TrayState) -> None:
    rendered = tray_icon(state, size=32)
    image = rendered.pixmap(32, 32).toImage()
    opaque = sum(
        1
        for y in range(image.height())
        for x in range(image.width())
        if image.pixelColor(x, y).alpha() > 128
    )
    assert opaque > 20


# ============================================================
# MainWindow + TrayController integration
# ============================================================


@pytest.fixture
def tray_window(
    qapp: QtWidgets.QApplication, tmp_path: Path,
) -> Iterator[tuple[MainWindow, FakeTrayBackend, FakeStartupController]]:
    backend = FakeTrayBackend(available=True)
    startup = FakeStartupController(supported=True, enabled=False)
    client = lec.LocalExtractionClient(pipeline=ScriptedPipeline())
    cfg = AgentConfig(config_path=tmp_path / "config.ini")
    win = MainWindow(
        cfg,
        extraction_client=client,
        tray_backend=backend,
        startup_controller=startup,
    )
    yield win, backend, startup
    win.tray.shutdown()
    win.hide()
    client.shutdown()


def test_close_button_minimizes_to_tray_keeping_capture_alive_and_notifies_once(
    tray_window: tuple[MainWindow, FakeTrayBackend, FakeStartupController],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    win, backend, _startup = tray_window
    monkeypatch.setattr(capture_tab_module, "BPERCaptureWorker", FakeWorker)
    win.config.show_capture_border = False
    win.show()
    win.header.toggle_button.click()
    assert win.capture_tab.is_running()
    assert backend.visible

    # First X hides to tray and emits one-time background notice.
    event = QCloseEvent()
    win.closeEvent(event)
    assert not event.isAccepted()
    assert not win.isVisible()
    assert win.capture_tab.is_running()
    assert len(backend.messages) == 1
    assert "background" in backend.messages[0][0].lower() or "background" in backend.messages[0][1].lower()

    # Re-open via tray click and hide again: one-time notice does not repeat.
    backend.trigger_click()
    assert win.isVisible()
    win.header.tray_button.click()
    assert not win.isVisible()
    assert len(backend.messages) == 1


def test_tray_quit_action_performs_real_shutdown_and_hides_tray_icon(
    tray_window: tuple[MainWindow, FakeTrayBackend, FakeStartupController],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    win, backend, _startup = tray_window
    monkeypatch.setattr(capture_tab_module, "BPERCaptureWorker", FakeWorker)
    win.config.show_capture_border = False
    win.show()
    win.header.toggle_button.click()
    win.hide_to_tray()
    assert not win.isVisible() and win.capture_tab.is_running()

    win.tray.quit_action.trigger()
    assert not win.capture_tab.is_running()
    assert not backend.visible


def test_warning_notifies_without_opening_hidden_window_and_click_opens_target_tab(
    tray_window: tuple[MainWindow, FakeTrayBackend, FakeStartupController],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    win, backend, _startup = tray_window
    surfaced: list[QtWidgets.QWidget] = []
    focused: list[QtWidgets.QWidget] = []
    monkeypatch.setattr(win_effects, "show_without_activating", lambda w: surfaced.append(w) or True)
    monkeypatch.setattr(win_effects, "flash_taskbar", lambda w, count=3: True)
    monkeypatch.setattr(win_effects, "bring_to_front", lambda w: (focused.append(w), w.show()))

    win.hide_to_tray()
    backend.messages.clear()

    win.handle_alert(
        AlertEvent(
            code="practice_conflict",
            severity=AlertSeverity.WARNING,
            title="Conflitto pratica/NDG",
            message="Il numero pratica ha un NDG diverso.",
            target_tab=0,
        )
    )
    assert not win.isVisible()
    assert surfaced == []
    assert len(backend.messages) == 1
    assert backend.messages[0][2] == "warning"

    # Clicking the system notification brings the window to front on the target tab.
    win.nav.set_current(1)
    backend.click_last_message()
    assert focused == [win]
    assert win.isVisible()
    assert win.stack.currentWidget() is win.capture_tab


def test_critical_alert_surfaces_window_without_stealing_focus_and_flashes_taskbar(
    tray_window: tuple[MainWindow, FakeTrayBackend, FakeStartupController],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    win, backend, _startup = tray_window
    surfaced: list[QtWidgets.QWidget] = []
    flashed: list[QtWidgets.QWidget] = []
    brought_front: list[QtWidgets.QWidget] = []
    monkeypatch.setattr(win_effects, "show_without_activating", lambda w: (surfaced.append(w), w.show())[1] or True)
    monkeypatch.setattr(win_effects, "flash_taskbar", lambda w, count=3: flashed.append(w) or True)
    monkeypatch.setattr(win_effects, "bring_to_front", lambda w: brought_front.append(w))

    win.hide_to_tray()
    backend.messages.clear()

    win.extraction_client.recovery_error.emit("Spazio esaurito")
    assert surfaced == [win]
    assert flashed == [win]
    assert brought_front == []
    assert len(backend.messages) == 1
    assert backend.messages[0][2] == "critical"
    assert "Spazio esaurito" in win.recovery_notice.text()


def test_tray_menu_controls_snooze_startup_and_status_text(
    tray_window: tuple[MainWindow, FakeTrayBackend, FakeStartupController],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    win, backend, startup = tray_window
    monkeypatch.setattr(capture_tab_module, "BPERCaptureWorker", FakeWorker)
    win.config.show_capture_border = False

    assert "ferma" in win.tray.status_action.text().lower()
    win.tray.toggle_capture_action.trigger()
    assert win.capture_tab.is_running()
    assert "ascolto" in win.tray.status_action.text().lower()

    win.tray.snooze_action.trigger()
    assert win.tray.policy.is_snoozed()
    win.tray.snooze_action.trigger()
    assert not win.tray.policy.is_snoozed()

    win.tray.startup_action.trigger()
    assert startup.calls == [True]
    assert win.tray.startup_action.isChecked()
    win.tray.startup_action.trigger()
    assert startup.calls == [True, False]
    assert not win.tray.startup_action.isChecked()


def test_header_hides_tray_button_and_closes_normally_when_tray_unavailable(
    qapp: QtWidgets.QApplication, tmp_path: Path,
) -> None:
    backend = FakeTrayBackend(available=False)
    client = lec.LocalExtractionClient(pipeline=ScriptedPipeline())
    win = MainWindow(
        AgentConfig(config_path=tmp_path / "config.ini"),
        extraction_client=client,
        tray_backend=backend,
    )
    try:
        assert not win.tray.is_active
        assert win.header.tray_button.isHidden()
        event = QCloseEvent()
        win.closeEvent(event)
        assert event.isAccepted()
    finally:
        client.shutdown()


def test_error_report_routes_to_non_modal_presenter_safely_from_worker_thread(
    tray_window: tuple[MainWindow, FakeTrayBackend, FakeStartupController],
    qapp: QtWidgets.QApplication,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    win, backend, _startup = tray_window
    modal_boxes: list = []
    monkeypatch.setattr(QtWidgets.QMessageBox, "critical", lambda *a, **k: modal_boxes.append(a))
    monkeypatch.setattr(win_effects, "show_without_activating", lambda w: True)
    monkeypatch.setattr(win_effects, "flash_taskbar", lambda w, count=3: True)
    monkeypatch.setattr(sys, "excepthook", sys.excepthook)

    error_report.install_excepthook(min_interval=0.0)
    error_report.set_presenter(win.report_unexpected_error)
    try:
        worker = threading.Thread(
            target=lambda: sys.excepthook(RuntimeError, RuntimeError("boom secret-123"), None),
        )
        worker.start()
        worker.join(timeout=3.0)
        qapp.processEvents()
    finally:
        error_report.set_presenter(None)

    assert modal_boxes == []
    # OS toast is critical and sanitized (no raw exception detail leaked to Action Center).
    assert any(msg[2] == "critical" and "secret-123" not in msg[1] for msg in backend.messages)
    # Full technical detail stays inside the local log.
    assert "boom secret-123" in win.capture_tab.log_text.toPlainText()


def test_tray_double_click_after_trigger_keeps_window_open_without_flicker(
    qapp: QtWidgets.QApplication,
) -> None:
    events: list[str] = []
    adapter = QtSystemTrayAdapter()
    adapter.bind_callbacks(
        lambda: events.append("toggle"),
        lambda: events.append("msg"),
        lambda: events.append("open"),
    )
    adapter._handle_activated(QtWidgets.QSystemTrayIcon.ActivationReason.Trigger)
    adapter._handle_activated(QtWidgets.QSystemTrayIcon.ActivationReason.DoubleClick)
    assert events == ["toggle", "open"]


def test_recoverable_critical_error_clears_when_capture_restarts_cleanly(
    tray_window: tuple[MainWindow, FakeTrayBackend, FakeStartupController],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    win, _backend, _startup = tray_window
    monkeypatch.setattr(capture_tab_module, "BPERCaptureWorker", FakeWorker)
    monkeypatch.setattr(win_effects, "show_without_activating", lambda w: True)
    monkeypatch.setattr(win_effects, "flash_taskbar", lambda w, count=3: True)
    win.config.show_capture_border = False

    win.handle_alert(
        AlertEvent(
            code="worker_stopped",
            severity=AlertSeverity.CRITICAL,
            title="Cattura interrotta",
            message="Arresto imprevisto",
        )
    )
    assert "errore critico" in win.tray.status_action.text().lower()
    assert not win.recovery_notice.isHidden()

    win.header.toggle_button.click()
    assert win.capture_tab.is_running()
    assert "in ascolto" in win.tray.status_action.text().lower()
    assert win.recovery_notice.isHidden()


def test_quit_while_hidden_with_unexported_data_restores_window_and_cancel_resets_quit_flag(
    tray_window: tuple[MainWindow, FakeTrayBackend, FakeStartupController],
    qapp: QtWidgets.QApplication,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    win, backend, _startup = tray_window
    client = win.extraction_client
    job = client.start_job()
    client.ingest_frame(job, Image.new("RGB", (10, 10)), page_type="p1")
    deadline = time.monotonic() + 5
    while not client.get_results(job) and time.monotonic() < deadline:
        qapp.processEvents()
        time.sleep(0.01)

    restored: list[bool] = []
    monkeypatch.setattr(win_effects, "bring_to_front", lambda w: (restored.append(True), w.show()))
    win._ask_leave_unexported = lambda labels, pending: False

    win.hide_to_tray()
    assert not win.isVisible()
    win.tray.quit_action.trigger()
    # Window was restored to show confirmation, user cancelled -> still alive.
    assert restored == [True] and win.isVisible()

    # Clicking X afterwards still hides to tray (cancel reset _quit_requested).
    event = QCloseEvent()
    win.closeEvent(event)
    assert not event.isAccepted() and not win.isVisible()


def test_close_to_tray_false_closes_directly_even_with_active_tray(
    tray_window: tuple[MainWindow, FakeTrayBackend, FakeStartupController],
) -> None:
    win, backend, _startup = tray_window
    win.config.close_to_tray = False
    event = QCloseEvent()
    win.closeEvent(event)
    assert event.isAccepted()
    assert not backend.visible


def test_extraction_failures_notification_click_opens_queue_tab(
    tray_window: tuple[MainWindow, FakeTrayBackend, FakeStartupController],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    win, backend, _startup = tray_window
    monkeypatch.setattr(win_effects, "bring_to_front", lambda w: w.show())
    win.hide_to_tray()
    win.handle_alert(
        AlertEvent(
            code="extraction_failures",
            severity=AlertSeverity.WARNING,
            title="Estrazioni fallite",
            message="Verifica coda",
            target_tab="queue",
        )
    )
    backend.click_last_message()
    assert win.stack.currentWidget() is win.queue_tab


def test_startup_toggle_oserror_reverts_checkbox_and_emits_dedicated_warning(
    tray_window: tuple[MainWindow, FakeTrayBackend, FakeStartupController],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    win, backend, startup = tray_window
    monkeypatch.setattr(startup, "set_enabled", lambda _v: (_ for _ in ()).throw(OSError("access denied")))
    win.tray.startup_action.trigger()
    assert not win.tray.startup_action.isChecked()
    assert any(msg[0] == "Avvio automatico" and msg[2] == "warning" for msg in backend.messages)


def test_autostart_respects_recovery_failed_and_uses_non_modal_alert_on_job_failure(
    tray_window: tuple[MainWindow, FakeTrayBackend, FakeStartupController],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    win, backend, _startup = tray_window
    modal_boxes: list = []
    monkeypatch.setattr(QtWidgets.QMessageBox, "critical", lambda *a, **k: modal_boxes.append(a))
    monkeypatch.setattr(win_effects, "show_without_activating", lambda w: True)
    monkeypatch.setattr(win_effects, "flash_taskbar", lambda w, count=3: True)

    # Failing start_job during autostart emits non-modal critical alert instead of QMessageBox.
    monkeypatch.setattr(win.extraction_client, "start_job", lambda: "")
    win.auto_start_capture()
    assert modal_boxes == []
    assert any(msg[2] == "critical" for msg in backend.messages)

    # With _recovery_failed=True, autostart does nothing at all.
    backend.messages.clear()
    win._recovery_failed = True
    win.auto_start_capture()
    assert backend.messages == [] and not win.capture_tab.is_running()


def test_session_commit_stops_capture_and_hides_tray_idempotently(
    tray_window: tuple[MainWindow, FakeTrayBackend, FakeStartupController],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    win, backend, _startup = tray_window
    monkeypatch.setattr(capture_tab_module, "BPERCaptureWorker", FakeWorker)
    win.config.show_capture_border = False
    win.header.toggle_button.click()
    assert win.capture_tab.is_running() and backend.visible

    win.handle_session_commit()
    win.prepare_shutdown()  # second call is a safe no-op
    assert not win.capture_tab.is_running()
    assert not backend.visible
