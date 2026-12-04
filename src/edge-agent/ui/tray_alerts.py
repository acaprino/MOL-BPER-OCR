"""System tray controller, status icons, and 3-tier non-intrusive notification policy."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import time
from typing import Callable, Optional, Protocol

from PyQt6 import QtCore, QtGui, QtWidgets

from . import icons

# ============================================================
# Domain types & notification policy (pure, Qt-free)
# ============================================================


class AlertSeverity(Enum):
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"


class TrayState(Enum):
    IDLE = "idle"
    CAPTURING = "capturing"
    WAITING_SCREEN = "waiting_screen"
    WARNING = "warning"
    ERROR = "error"


@dataclass(frozen=True)
class AlertEvent:
    code: str
    severity: AlertSeverity
    title: str
    message: str
    target_tab: Optional[int | str] = 0
    cooldown_seconds: float = 60.0
    explicit: bool = False


@dataclass(frozen=True)
class AlertDecision:
    notify: bool
    surface_window_no_focus: bool
    flash_taskbar: bool
    tray_state: Optional[TrayState]


class NotificationPolicy:
    """Decide how each alert surfaces without interrupting the operator's browser flow."""

    _MAX_TRACKED_CODES = 64

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._snooze_until: float = 0.0
        self._last_notified: dict[str, float] = {}

    def snooze(self, minutes: float = 30.0) -> None:
        self._snooze_until = self._clock() + max(0.0, float(minutes)) * 60.0

    def unsnooze(self) -> None:
        self._snooze_until = 0.0

    def is_snoozed(self) -> bool:
        return self._clock() < self._snooze_until

    def snooze_remaining_seconds(self) -> float:
        return max(0.0, self._snooze_until - self._clock())

    def _record_sent(self, code: str, now: float, cooldown: float) -> None:
        if cooldown <= 0:
            return
        if len(self._last_notified) >= self._MAX_TRACKED_CODES and code not in self._last_notified:
            oldest = min(self._last_notified, key=self._last_notified.__getitem__)
            self._last_notified.pop(oldest, None)
        self._last_notified[code] = now

    def evaluate(self, event: AlertEvent) -> AlertDecision:
        now = self._clock()
        last = self._last_notified.get(event.code)
        in_cooldown = last is not None and event.cooldown_seconds > 0 and (now - last) < event.cooldown_seconds

        if event.severity is AlertSeverity.CRITICAL:
            notify = not in_cooldown
            if notify:
                self._record_sent(event.code, now, event.cooldown_seconds)
            return AlertDecision(
                notify=notify,
                surface_window_no_focus=notify,
                flash_taskbar=notify,
                tray_state=TrayState.ERROR,
            )

        if event.severity is AlertSeverity.WARNING:
            notify = (not self.is_snoozed()) and (not in_cooldown)
            if notify:
                self._record_sent(event.code, now, event.cooldown_seconds)
            return AlertDecision(
                notify=notify,
                surface_window_no_focus=False,
                flash_taskbar=False,
                tray_state=TrayState.WARNING,
            )

        notify = event.explicit and (not self.is_snoozed()) and (not in_cooldown)
        if notify:
            self._record_sent(event.code, now, event.cooldown_seconds)
        return AlertDecision(
            notify=notify,
            surface_window_no_focus=False,
            flash_taskbar=False,
            tray_state=None,
        )


# ============================================================
# Tray icon rendering
# ============================================================

_ICON_SPEC: dict[TrayState, tuple[str, Optional[str]]] = {
    TrayState.IDLE: ("#64748B", None),
    TrayState.CAPTURING: ("#1E40AF", "#16A34A"),
    TrayState.WAITING_SCREEN: ("#1E40AF", "#D97706"),
    TrayState.WARNING: ("#B45309", "#F59E0B"),
    TrayState.ERROR: ("#DC2626", "#EF4444"),
}


def tray_icon(state: TrayState, size: int = 32) -> QtGui.QIcon:
    """Render the Edge Agent tray icon with a high-contrast status dot for `state`."""
    base_color, badge_color = _ICON_SPEC[state]
    base_pixmap = icons.icon("scan", base_color, size).pixmap(size, size)
    canvas = QtGui.QPixmap(base_pixmap.size())
    canvas.setDevicePixelRatio(base_pixmap.devicePixelRatio())
    canvas.fill(QtCore.Qt.GlobalColor.transparent)

    painter = QtGui.QPainter(canvas)
    painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing, True)
    painter.drawPixmap(0, 0, base_pixmap)
    if badge_color is not None:
        radius = max(4, size // 5)
        cx = size - radius - 1
        cy = size - radius - 1
        painter.setPen(QtGui.QPen(QtGui.QColor("#FFFFFF"), 1.5))
        painter.setBrush(QtGui.QBrush(QtGui.QColor(badge_color)))
        painter.drawEllipse(QtCore.QPointF(cx, cy), radius, radius)
    painter.end()
    return QtGui.QIcon(canvas)


# ============================================================
# Backends (real QSystemTrayIcon + injectable test seam)
# ============================================================


class TrayBackend(Protocol):
    def is_available(self) -> bool: ...
    def show(self) -> None: ...
    def hide(self) -> None: ...
    def set_icon(self, icon: QtGui.QIcon) -> None: ...
    def set_tooltip(self, text: str) -> None: ...
    def set_menu(self, menu: QtWidgets.QMenu) -> None: ...
    def show_message(self, title: str, message: str, severity: AlertSeverity, timeout_ms: int = 6000) -> None: ...
    def bind_callbacks(
        self,
        on_activated: Callable[[], None],
        on_message_clicked: Callable[[], None],
        on_double_click: Optional[Callable[[], None]] = None,
    ) -> None: ...


class StartupController(Protocol):
    def is_supported(self) -> bool: ...
    def is_enabled(self) -> bool: ...
    def set_enabled(self, enabled: bool) -> bool: ...


_QT_MESSAGE_ICON = {
    AlertSeverity.INFO: QtWidgets.QSystemTrayIcon.MessageIcon.Information,
    AlertSeverity.WARNING: QtWidgets.QSystemTrayIcon.MessageIcon.Warning,
    AlertSeverity.CRITICAL: QtWidgets.QSystemTrayIcon.MessageIcon.Critical,
}


class QtSystemTrayAdapter:
    """Thin adapter over QSystemTrayIcon."""

    def __init__(self, parent: Optional[QtCore.QObject] = None) -> None:
        self._tray = QtWidgets.QSystemTrayIcon(parent)
        self._on_activated: Optional[Callable[[], None]] = None
        self._on_message_clicked: Optional[Callable[[], None]] = None
        self._on_double_click: Optional[Callable[[], None]] = None
        self._tray.activated.connect(self._handle_activated)
        self._tray.messageClicked.connect(self._handle_message_clicked)

    def is_available(self) -> bool:
        return QtWidgets.QSystemTrayIcon.isSystemTrayAvailable()

    def show(self) -> None:
        self._tray.show()

    def hide(self) -> None:
        self._tray.hide()

    def set_icon(self, icon: QtGui.QIcon) -> None:
        self._tray.setIcon(icon)

    def set_tooltip(self, text: str) -> None:
        self._tray.setToolTip(text)

    def set_menu(self, menu: QtWidgets.QMenu) -> None:
        self._tray.setContextMenu(menu)

    def show_message(self, title: str, message: str, severity: AlertSeverity, timeout_ms: int = 6000) -> None:
        self._tray.showMessage(title, message, _QT_MESSAGE_ICON[severity], timeout_ms)

    def bind_callbacks(
        self,
        on_activated: Callable[[], None],
        on_message_clicked: Callable[[], None],
        on_double_click: Optional[Callable[[], None]] = None,
    ) -> None:
        self._on_activated = on_activated
        self._on_message_clicked = on_message_clicked
        self._on_double_click = on_double_click

    def _handle_activated(self, reason: QtWidgets.QSystemTrayIcon.ActivationReason) -> None:
        # On Windows double-click fires Trigger followed immediately by DoubleClick.
        # Routing DoubleClick unconditionally to open prevents flashing open-then-closed.
        if reason == QtWidgets.QSystemTrayIcon.ActivationReason.Trigger:
            if self._on_activated is not None:
                self._on_activated()
        elif reason == QtWidgets.QSystemTrayIcon.ActivationReason.DoubleClick:
            target = self._on_double_click or self._on_activated
            if target is not None:
                target()

    def _handle_message_clicked(self) -> None:
        if self._on_message_clicked is not None:
            self._on_message_clicked()


# ============================================================
# Tray controller
# ============================================================

SNOOZE_MINUTES = 30


class TrayController(QtCore.QObject):
    """Manage system tray menu, status icon, snooze, and notification clicks."""

    open_requested = QtCore.pyqtSignal()
    hide_requested = QtCore.pyqtSignal()
    toggle_capture_requested = QtCore.pyqtSignal()
    export_requested = QtCore.pyqtSignal()
    quit_requested = QtCore.pyqtSignal()
    notification_clicked = QtCore.pyqtSignal(object)
    startup_error = QtCore.pyqtSignal(str)

    def __init__(
        self,
        parent: Optional[QtWidgets.QWidget] = None,
        *,
        backend: Optional[TrayBackend] = None,
        startup_controller: Optional[StartupController] = None,
        policy: Optional[NotificationPolicy] = None,
    ) -> None:
        super().__init__(parent)
        self._backend: TrayBackend = backend if backend is not None else QtSystemTrayAdapter(self)
        self._startup = startup_controller
        self.policy = policy if policy is not None else NotificationPolicy()

        self._active = False
        self._window_visible = False
        self._running = False
        self._stopping = False
        self._resume_selected = False
        self._queued = 0
        self._done = 0
        self._practices = 0
        self._health = "ok"
        self._fatal_error = False
        self._alert_override: Optional[TrayState] = None
        self._last_icon_state: Optional[TrayState] = None
        self._last_alert_tab: Optional[int | str] = 0
        self._notified_tray_once = False

        self._snooze_timer = QtCore.QTimer(self)
        self._snooze_timer.setSingleShot(True)
        self._snooze_timer.timeout.connect(self._on_snooze_expired)

        self.menu = QtWidgets.QMenu(parent)
        self.open_action = self.menu.addAction("Apri Edge Agent")
        self.toggle_capture_action = self.menu.addAction("Avvia cattura")
        self.status_action = self.menu.addAction("Cattura ferma · 0 pratiche")
        self.status_action.setEnabled(False)
        self.menu.addSeparator()
        self.export_action = self.menu.addAction("Esporta Excel della sessione di cattura")
        self.snooze_action = self.menu.addAction(f"Silenzia notifiche ({SNOOZE_MINUTES} min)")
        self.startup_action = self.menu.addAction("Avvia all'accesso di Windows")
        self.startup_action.setCheckable(True)
        self.menu.addSeparator()
        self.quit_action = self.menu.addAction("Esci")

        self.open_action.triggered.connect(self._toggle_window)
        self.toggle_capture_action.triggered.connect(self.toggle_capture_requested)
        self.export_action.triggered.connect(self.export_requested)
        self.snooze_action.triggered.connect(self._toggle_snooze)
        self.startup_action.triggered.connect(self._toggle_startup)
        self.quit_action.triggered.connect(self.quit_requested)

        self._sync_startup_action()

        if self._backend.is_available():
            try:
                self._backend.bind_callbacks(self._toggle_window, self._on_message_clicked, self._open_window)
            except TypeError:
                self._backend.bind_callbacks(self._toggle_window, self._on_message_clicked)
            self._backend.set_menu(self.menu)
            self._active = True
            self._refresh_visuals()
            self._backend.show()

    @property
    def is_active(self) -> bool:
        return self._active

    def set_window_visible(self, visible: bool) -> None:
        self._window_visible = visible
        self.open_action.setText("Nascondi nella barra" if visible else "Apri Edge Agent")

    def set_fatal_error(self, fatal: bool) -> None:
        self._fatal_error = fatal
        if fatal:
            self._alert_override = TrayState.ERROR
        self._refresh_visuals()

    def clear_recoverable_alerts(self) -> None:
        if not self._fatal_error and self._alert_override is not None:
            self._alert_override = None
            self._refresh_visuals()

    def set_capture_state(self, running: bool, *, resume_selected: bool = False, stopping: bool = False) -> None:
        self._running = running
        self._resume_selected = resume_selected
        self._stopping = stopping
        if running and not self._fatal_error:
            self._alert_override = None
        if not running:
            self._health = "ok"
        self.toggle_capture_action.setEnabled(not stopping and not self._fatal_error)
        if stopping:
            self.toggle_capture_action.setText("Arresto cattura…")
        elif running:
            self.toggle_capture_action.setText("Ferma cattura")
        else:
            self.toggle_capture_action.setText("Riprendi cattura" if resume_selected else "Avvia cattura")
        self._refresh_visuals()

    def set_capture_enabled(self, enabled: bool) -> None:
        self.toggle_capture_action.setEnabled(enabled and not self._stopping)

    def set_counters(self, queued: int, done: int, practices: int) -> None:
        self._queued, self._done, self._practices = queued, done, practices
        self._refresh_visuals()

    def set_health(self, health: str, detail: str = "") -> None:
        self._health = health or "ok"
        if self._health == "ok" and self._alert_override is TrayState.WARNING:
            self._alert_override = None
        self._refresh_visuals()

    def clear_non_fatal_alert(self) -> None:
        if self._alert_override is TrayState.WARNING:
            self._alert_override = None
            self._refresh_visuals()

    def notify_minimized_to_tray(self) -> None:
        if not self._active or self._notified_tray_once:
            return
        self._notified_tray_once = True
        event = AlertEvent(
            code="minimized_to_tray",
            severity=AlertSeverity.INFO,
            title="Edge Agent continua in background",
            message="L'assistente resta attivo nell'area di notifica. Clicca l'icona per riaprire la finestra.",
            target_tab=None,
            cooldown_seconds=0.0,
            explicit=True,
        )
        decision = self.policy.evaluate(event)
        if decision.notify:
            self._last_alert_tab = None
            self._backend.show_message(event.title, event.message, AlertSeverity.INFO, 4500)

    def handle_alert(self, event: AlertEvent) -> AlertDecision:
        decision = self.policy.evaluate(event)
        if decision.tray_state is not None:
            if decision.tray_state is TrayState.ERROR or self._alert_override is not TrayState.ERROR:
                self._alert_override = decision.tray_state
            self._refresh_visuals()
        if decision.notify and self._active:
            self._last_alert_tab = event.target_tab
            timeout = 8000 if event.severity is AlertSeverity.CRITICAL else 6000
            self._backend.show_message(event.title, event.message, event.severity, timeout)
        return decision

    def shutdown(self) -> None:
        self._snooze_timer.stop()
        if self._active:
            self._backend.hide()
            self._active = False
            self._last_icon_state = None

    # ------------------------------------------------------------------ internals

    def _current_state(self) -> TrayState:
        if self._fatal_error or self._alert_override is TrayState.ERROR:
            return TrayState.ERROR
        if self._alert_override is TrayState.WARNING:
            return TrayState.WARNING
        if self._running and self._health == "waiting_screen":
            return TrayState.WAITING_SCREEN
        if self._running:
            return TrayState.CAPTURING
        return TrayState.IDLE

    def _status_text(self, state: TrayState) -> str:
        in_flight = max(0, self._queued - self._done)
        suffix = f" · {self._practices} pratiche"
        if in_flight > 0:
            suffix += f" · {in_flight} in coda"
        if state is TrayState.ERROR:
            return f"Errore critico · verifica{suffix}"
        if state is TrayState.WAITING_SCREEN:
            return f"In attesa dello schermo…{suffix}"
        if state is TrayState.WARNING:
            return f"Avviso attivo{suffix}"
        if state is TrayState.CAPTURING:
            return f"In ascolto{suffix}"
        return f"Cattura ferma{suffix}"

    def _refresh_visuals(self) -> None:
        state = self._current_state()
        summary = self._status_text(state)
        self.status_action.setText(summary)
        if not self._active:
            return
        if state is not self._last_icon_state:
            self._backend.set_icon(tray_icon(state))
            self._last_icon_state = state
        tooltip = f"BPER Edge Agent — {summary}"
        if self.policy.is_snoozed():
            tooltip += " (notifiche silenziate)"
        self._backend.set_tooltip(tooltip)

    def _open_window(self) -> None:
        self.open_requested.emit()

    def _toggle_window(self) -> None:
        if self._window_visible:
            self.hide_requested.emit()
        else:
            self.open_requested.emit()

    def _on_message_clicked(self) -> None:
        self.notification_clicked.emit(self._last_alert_tab)

    def _toggle_snooze(self) -> None:
        if self.policy.is_snoozed():
            self.policy.unsnooze()
            self._snooze_timer.stop()
            self.snooze_action.setText(f"Silenzia notifiche ({SNOOZE_MINUTES} min)")
        else:
            self.policy.snooze(SNOOZE_MINUTES)
            self._snooze_timer.start(SNOOZE_MINUTES * 60 * 1000)
            self.snooze_action.setText("Riattiva notifiche")
        self._refresh_visuals()

    def _on_snooze_expired(self) -> None:
        self.policy.unsnooze()
        self.snooze_action.setText(f"Silenzia notifiche ({SNOOZE_MINUTES} min)")
        self._refresh_visuals()

    def _sync_startup_action(self) -> None:
        if self._startup is None or not self._startup.is_supported():
            self.startup_action.setVisible(False)
            return
        self.startup_action.setVisible(True)
        with QtCore.QSignalBlocker(self.startup_action):
            self.startup_action.setChecked(self._startup.is_enabled())

    def _toggle_startup(self, checked: bool) -> None:
        if self._startup is None or not self._startup.is_supported():
            return
        try:
            self._startup.set_enabled(checked)
        except OSError as exc:
            with QtCore.QSignalBlocker(self.startup_action):
                self.startup_action.setChecked(self._startup.is_enabled())
            self.startup_error.emit(f"Impossibile aggiornare l'avvio automatico: {exc}")
