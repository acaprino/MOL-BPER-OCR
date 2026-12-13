"""Window chrome: page navigation and capture status."""

from __future__ import annotations

from typing import List

from PyQt6 import QtCore, QtGui, QtWidgets

import theme
from operator_identity import display_operator

from . import icons

# ============================================================
# Navigation
# ============================================================


class NavBar(QtWidgets.QFrame):
    """Horizontal list of pages; one is always selected."""

    page_selected = QtCore.pyqtSignal(int)

    def __init__(self, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self._layout = QtWidgets.QHBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setSpacing(6)

        self._group = QtWidgets.QButtonGroup(self)
        self._group.setExclusive(True)
        self._buttons: List[QtWidgets.QToolButton] = []

    def add_page(self, label: str, icon_name: str) -> int:
        """Append a page and return its index; the first one starts selected."""
        index = len(self._buttons)
        button = QtWidgets.QToolButton(self)
        button.setText(label)
        icons.bind_icon(button, icon_name, "text", 18)
        button.setIconSize(QtCore.QSize(18, 18))
        button.setToolButtonStyle(QtCore.Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        button.setSizePolicy(QtWidgets.QSizePolicy.Policy.Preferred, QtWidgets.QSizePolicy.Policy.Expanding)
        button.setCheckable(True)
        button.setProperty("nav", True)
        self._group.addButton(button, index)
        self._layout.insertWidget(index, button)
        button.clicked.connect(lambda _checked=False, i=index: self.page_selected.emit(i))
        self._buttons.append(button)
        if index == 0:
            button.setChecked(True)
        return index

    def set_current(self, index: int) -> None:
        self._buttons[index].setChecked(True)
        self.page_selected.emit(index)


# ============================================================
# Status header
# ============================================================


class StatusHeader(QtWidgets.QFrame):
    """What the capture is doing, always visible, with the one primary action."""

    toggle_requested = QtCore.pyqtSignal()
    tray_requested = QtCore.pyqtSignal()
    operator_change_requested = QtCore.pyqtSignal()

    def __init__(self, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("statusHeader")

        rows = QtWidgets.QVBoxLayout(self)
        rows.setContentsMargins(28, 12, 28, 0)
        rows.setSpacing(4)
        layout = QtWidgets.QHBoxLayout()
        layout.setSpacing(16)
        rows.addLayout(layout)

        mark = QtWidgets.QFrame(self)
        mark.setObjectName("brandMark")
        inset = QtWidgets.QHBoxLayout(mark)
        inset.setContentsMargins(6, 6, 6, 6)
        inset.addWidget(icons.Illustration("edge-mark", 24, 24, "on_primary"))
        layout.addWidget(mark, 0, QtCore.Qt.AlignmentFlag.AlignVCenter)
        brand = QtWidgets.QLabel("Edge Agent", self)
        brand.setObjectName("brand")
        layout.addWidget(brand)
        layout.addStretch(1)

        self.state_label = QtWidgets.QLabel(self)
        self.state_label.setObjectName("headerState")
        self.counters_label = QtWidgets.QLabel(self)
        self.counters_label.setProperty("muted", True)
        # Who signs captures, corrections and exports: always visible (ADR 0057).
        self.operator_label = QtWidgets.QLabel(self)
        self.operator_label.setTextFormat(QtCore.Qt.TextFormat.PlainText)
        self.operator_label.setWordWrap(True)
        self.operator_button = QtWidgets.QPushButton("Cambia operatore", self)
        self.operator_button.setToolTip("Indica chi lavora ora su questa postazione")
        self.operator_button.clicked.connect(self.operator_change_requested)
        self.tray_button = QtWidgets.QPushButton("Riduci in tray", self)
        self.tray_button.setAccessibleName("Riduci nell'area di notifica")
        self.tray_button.setToolTip("Riduci nell'area di notifica mantenendo attiva la cattura")
        self.tray_button.clicked.connect(self.tray_requested)
        self.tray_button.hide()
        self.toggle_button = QtWidgets.QPushButton(self)
        self.toggle_button.setProperty("primary", True)
        self.toggle_button.setAccessibleName("Avvia o ferma la cattura")
        # Not setShortcut() on the button: QAbstractButton.setText() replaces it, and the
        # text changes with the state (Avvia/Ferma). A window-level shortcut survives.
        QtGui.QShortcut(QtGui.QKeySequence("F9"), self, activated=self.toggle_button.click)
        self.toggle_button.clicked.connect(self.toggle_requested)

        status = QtWidgets.QVBoxLayout()
        status.setSpacing(2)
        status.setAlignment(QtCore.Qt.AlignmentFlag.AlignVCenter)
        status.addWidget(self.state_label, 0, QtCore.Qt.AlignmentFlag.AlignRight)
        status.addWidget(self.counters_label, 0, QtCore.Qt.AlignmentFlag.AlignRight)
        layout.addLayout(status)
        self.toggle_button.setMinimumWidth(118)
        layout.addWidget(self.toggle_button)
        layout.addWidget(self.tray_button)

        navigation = QtWidgets.QHBoxLayout()
        self.nav = NavBar(self)
        self.nav.setMinimumHeight(50)
        navigation.addWidget(self.nav)
        navigation.addStretch()
        navigation.addWidget(self.operator_label)
        navigation.addWidget(self.operator_button)
        rows.addLayout(navigation)

        self._running = False
        self._resume = False
        theme.notifier().changed.connect(self._retint)
        self.set_running(False)
        self.set_counters(0, 0, 0)
        self.set_operator(None)

    def _retint(self) -> None:
        self.toggle_button.setIcon(
            icons.icon("square" if self._running else "play", theme.current_tokens().on_primary, 16)
        )

    def set_stopping(self) -> None:
        self.state_label.setText("Arresto in corso")
        self.toggle_button.setEnabled(False)
        self.toggle_button.setText("Arresto…")
        self.toggle_button.setToolTip("Attendi il termine della cattura")

    def set_running(self, running: bool) -> None:
        self._running = running
        self.toggle_button.setEnabled(True)
        # State is spelled out in words, never carried by the glyph alone.
        self.state_label.setText("●  Cattura in corso" if running else "○  Cattura ferma")
        self.state_label.setProperty("active", running)
        self.state_label.style().polish(self.state_label)
        self.toggle_button.setText("Ferma" if running else ("Riprendi" if self._resume else "Avvia"))
        self._retint()
        self.toggle_button.setToolTip(f"{self.toggle_button.text()} la cattura (F9)")

    def set_resume_selected(self, selected: bool) -> None:
        self._resume = selected
        if not self._running:
            self.toggle_button.setText("Riprendi" if selected else "Avvia")
            self.toggle_button.setToolTip(f"{self.toggle_button.text()} la cattura (F9)")

    def set_counters(self, queued: int, done: int, practices: int, session: str = "") -> None:
        total = "1 pratica" if practices == 1 else f"{practices} pratiche"
        counts = f"{done} elaborati su {queued} · {total}"
        self.counters_label.setVisible(bool(queued or session))
        self.counters_label.setText(f"{session} · {counts}" if session else counts)

    def set_operator(self, name: str | None, *, missing: bool = False) -> None:
        """The name that signs; "non indicato" while a declared operator is missing (ADR 0060)."""
        self.operator_label.setText("Operatore: non indicato" if missing else f"Operatore: {display_operator(name)}")

    def set_tray_available(self, available: bool) -> None:
        self.tray_button.setVisible(available)
