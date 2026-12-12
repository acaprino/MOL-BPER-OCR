from __future__ import annotations

from PyQt6 import QtCore, QtGui, QtWidgets

from .widgets import Card


class CaptureBorderOverlay(QtWidgets.QWidget):
    """
    Finestra trasparente e click-through che disegna un bordo rosso attorno
    all'area del monitor selezionato per indicare quale schermo viene catturato.
    """

    def __init__(self, geometry: QtCore.QRect, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self.setAttribute(QtCore.Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(QtCore.Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(QtCore.Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setWindowFlag(QtCore.Qt.WindowType.WindowDoesNotAcceptFocus, True)
        self.setWindowFlag(QtCore.Qt.WindowType.WindowTransparentForInput, True)
        self.setWindowFlag(QtCore.Qt.WindowType.FramelessWindowHint, True)
        self.setWindowFlag(QtCore.Qt.WindowType.WindowStaysOnTopHint, True)
        self.setWindowFlag(QtCore.Qt.WindowType.Tool, True)
        # Evita taskbar
        self.setWindowFlag(QtCore.Qt.WindowType.BypassWindowManagerHint, True)

        self.set_screen_geometry(geometry)

    def set_screen_geometry(self, geometry: QtCore.QRect) -> None:
        self.setGeometry(geometry)
        outer = QtGui.QRegion(self.rect())
        self.setMask(outer.subtracted(QtGui.QRegion(self.rect().adjusted(7, 7, -7, -7))))
        self.update()

    def paintEvent(self, event: QtGui.QPaintEvent) -> None:  # noqa: N802
        painter = QtGui.QPainter(self)
        painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing, True)
        pen = QtGui.QPen(QtGui.QColor(255, 0, 0))
        pen.setWidth(6)
        painter.setPen(pen)
        # Rettangolo leggermente inset per non essere tagliato dai bordi schermo
        rect = self.rect().adjusted(3, 3, -3, -3)
        painter.drawRect(rect)
        painter.end()


class CaptureLockOverlay(QtWidgets.QDialog):
    """Full-screen warning with explicit resume and stop actions."""

    resume_requested = QtCore.pyqtSignal()
    stop_requested = QtCore.pyqtSignal()

    def __init__(self, title: str, message: str) -> None:
        flags = (
            QtCore.Qt.WindowType.Dialog
            | QtCore.Qt.WindowType.FramelessWindowHint
            | QtCore.Qt.WindowType.WindowStaysOnTopHint
        )
        super().__init__(flags=flags)
        self.setObjectName("captureLockOverlay")
        self.setWindowTitle("Cattura in pausa")
        self.setWindowModality(QtCore.Qt.WindowModality.ApplicationModal)
        self.setAutoFillBackground(True)
        self.setFocusPolicy(QtCore.Qt.FocusPolicy.StrongFocus)

        card = Card(parent=self)
        card.setMaximumWidth(640)
        card.content.setContentsMargins(28, 24, 28, 24)
        card.content.setSpacing(14)

        heading = QtWidgets.QLabel("Cattura in pausa", card)
        heading_font = heading.font()
        heading_font.setPointSize(24)
        heading_font.setBold(True)
        heading.setFont(heading_font)
        heading.setWordWrap(True)

        warning = QtWidgets.QLabel(card)
        warning_icon = self.style().standardIcon(QtWidgets.QStyle.StandardPixmap.SP_MessageBoxWarning)
        warning.setPixmap(warning_icon.pixmap(32, 32))
        head = QtWidgets.QHBoxLayout()
        head.setSpacing(12)
        head.addWidget(warning)
        head.addWidget(heading, stretch=1)
        card.content.addLayout(head)

        reason = QtWidgets.QLabel(title, card)
        reason.setTextFormat(QtCore.Qt.TextFormat.PlainText)
        reason.setWordWrap(True)
        reason.setObjectName("cardTitle")
        card.content.addWidget(reason)

        detail = QtWidgets.QLabel(message, card)
        detail.setTextFormat(QtCore.Qt.TextFormat.PlainText)
        detail.setWordWrap(True)
        card.content.addWidget(detail)

        instruction = QtWidgets.QLabel(
            "Premi Verifica e riprendi, poi mostra la testata PEF con il numero pratica.",
            card,
        )
        instruction.setWordWrap(True)
        card.content.addWidget(instruction)

        stop = QtWidgets.QPushButton("Ferma cattura", card)
        stop.setObjectName("stopCapture")
        stop.setAutoDefault(False)
        stop.clicked.connect(self.stop_requested)
        resume = QtWidgets.QPushButton("Verifica e riprendi", card)
        resume.setObjectName("resumeCapture")
        resume.setProperty("primary", True)
        resume.setAutoDefault(False)
        resume.clicked.connect(self.resume_requested)
        actions = QtWidgets.QHBoxLayout()
        actions.addStretch(1)
        actions.addWidget(stop)
        actions.addWidget(resume)
        card.content.addLayout(actions)

        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.addStretch(1)
        layout.addWidget(card, alignment=QtCore.Qt.AlignmentFlag.AlignHCenter)
        layout.addStretch(1)

    def present(self, screen: QtGui.QScreen | None) -> None:
        if screen is not None:
            self.setScreen(screen)
            self.setGeometry(screen.geometry())
        self.showFullScreen()
        self.raise_()
        self.activateWindow()
        self.setFocus()

    def reject(self) -> None:
        # Escape must leave the warning visible and the capture locked.
        pass

    def closeEvent(self, event: QtGui.QCloseEvent) -> None:  # noqa: N802
        event.ignore()
