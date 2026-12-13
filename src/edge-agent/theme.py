"""Visual theme of the edge-agent: design tokens, stylesheet, light/dark.

Top-level on purpose (not in `ui/`): `ui/__init__.py` imports `main_window`, which
pulls in `extraction` and reads the environment at import time. The theme is applied
before `bootstrap.run_preflight()`, so it must not import either.
"""

from __future__ import annotations

import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path
from string import Template
from typing import Optional

from PyQt6 import QtCore, QtGui, QtWidgets
from PyQt6.QtCore import Qt

import app_paths

# ============================================================
# Tokens
# ============================================================


@dataclass(frozen=True)
class Tokens:
    """Every colour of the interface, in one place."""

    name: str
    background: str       # window
    surface: str          # cards, inputs, table
    surface_alt: str      # headers, hover
    border: str           # decorative separators
    input_border: str     # boundary of an input or button (>= 3:1 on surface)
    text: str
    text_muted: str
    primary: str
    primary_hover: str
    on_primary: str
    focus: str            # keyboard focus ring
    selection_bg: str
    danger: str
    corrected_bg: str     # cell the operator corrected
    corrected_icon: str


LIGHT = Tokens(
    name="light",
    background="#F3F6F8",
    surface="#FFFFFF",
    surface_alt="#EDF2F5",
    border="#D8E1E6",
    input_border="#819198",
    text="#132C3C",
    text_muted="#526775",
    primary="#006E60",
    primary_hover="#005A4F",
    on_primary="#FFFFFF",
    focus="#008576",
    selection_bg="#DFF4EE",
    danger="#DC2626",
    corrected_bg="#FEF3C7",
    corrected_icon="#B45309",
)

DARK = Tokens(
    name="dark",
    background="#101A22",
    surface="#192731",
    surface_alt="#263A46",
    border="#344852",
    input_border="#8097A3",
    text="#EDF5F7",
    text_muted="#AEC1CB",
    primary="#65DFBE",
    primary_hover="#93ECCF",
    on_primary="#0C302C",
    focus="#71DFC6",
    selection_bg="#19453F",
    danger="#F87171",
    corrected_bg="#422006",
    corrected_icon="#FBBF24",
)


# ============================================================
# Contrast (WCAG 2.x)
# ============================================================


def _luminance(color: str) -> float:
    digits = color.lstrip("#")
    red, green, blue = (int(digits[i:i + 2], 16) / 255 for i in (0, 2, 4))

    def linear(channel: float) -> float:
        return channel / 12.92 if channel <= 0.03928 else ((channel + 0.055) / 1.055) ** 2.4

    return 0.2126 * linear(red) + 0.7152 * linear(green) + 0.0722 * linear(blue)


def contrast_ratio(foreground: str, background: str) -> float:
    """WCAG contrast ratio between two #RRGGBB colours (1.0 to 21.0)."""
    lighter, darker = sorted((_luminance(foreground), _luminance(background)), reverse=True)
    return (lighter + 0.05) / (darker + 0.05)


# ============================================================
# Stylesheet
# ============================================================

# `$name` is a token; string.Template leaves the QSS braces alone.
_QSS = Template("""
QMainWindow, QDialog, QMessageBox { background: $background; }
QWidget { color: $text; }
QLabel { background: transparent; }
QLabel[muted="true"] { color: $text_muted; }

QFrame#card { background: $surface; border: 1px solid $border; border-radius: 14px; }
QLabel#pageTitle { font-size: 20pt; font-weight: 700; }
QLabel#introTitle { font-size: 16pt; font-weight: 600; }
QLabel#cardTitle { font-size: 13pt; font-weight: 600; }
QLabel#currentView { font-size: 14pt; font-weight: 600; }
QLabel#nextStep { background: $selection_bg; border-radius: 10px; padding: 18px; }
QLabel#editError { color: $danger; font-weight: 600; }
QLabel#statValue { font-size: 18pt; font-weight: 600; }
QFrame#statIcon { background: $selection_bg; border-radius: 10px; }
QGroupBox { border: 1px solid $border; border-radius: 8px; margin-top: 12px; padding-top: 8px; }
QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 4px; }

QFrame#brandMark { background: $primary; border-radius: 10px; }
QLabel#brand { font-size: 14pt; font-weight: 700; }
QToolButton[nav="true"] {
    background: transparent; color: $text_muted; border: none; border-bottom: 3px solid transparent;
    padding: 3px 14px 0px 14px; font-weight: 600;
}
QToolButton[nav="true"]:hover { background: $surface_alt; }
QToolButton[nav="true"]:checked { color: $primary; border-bottom: 3px solid $primary; }
QToolButton[nav="true"]:focus { background: $selection_bg; border-top: 2px solid $focus; }
QFrame#statusHeader { background: $surface; border: none; border-bottom: 1px solid $border; }
QLabel#headerState { color: $text_muted; font-weight: 600; }
QLabel#headerState[active="true"] { color: $primary; }

QToolTip { background: $surface; color: $text; border: 1px solid $input_border; padding: 4px 6px; }

QPushButton {
    background: $surface; color: $text; border: 1px solid $input_border;
    border-radius: 8px; padding: 9px 16px; min-height: 20px; font-weight: 600;
}
QPushButton:hover { background: $surface_alt; }
QPushButton:pressed { background: $selection_bg; }
QPushButton:focus { border: 2px solid $focus; padding: 8px 15px; }
QPushButton::menu-indicator { image: url($arrow_down); width: 14px; height: 14px; right: 7px; }
QPushButton:disabled { color: $text_muted; background: $background; border-color: $border; }
QPushButton[primary="true"] { background: $primary; color: $on_primary; border: 1px solid $primary; }
QPushButton[primary="true"]:hover { background: $primary_hover; }
/* the ring is the text colour: it stands out from the page around the button */
QPushButton[primary="true"]:focus { border: 2px solid $text; }
QPushButton[primary="true"]:disabled { background: $surface_alt; color: $text_muted; border-color: $border; }

QLineEdit, QSpinBox, QComboBox, QTextEdit, QPlainTextEdit {
    background: $surface; color: $text; border: 1px solid $input_border;
    border-radius: 8px; padding: 9px 10px;
    selection-background-color: $selection_bg; selection-color: $text;
}
QLineEdit:focus, QSpinBox:focus, QComboBox:focus, QTextEdit:focus, QPlainTextEdit:focus {
    border: 2px solid $focus; padding: 8px 9px;
}
QTableView QLineEdit, QTableView QLineEdit:focus { padding: 2px; border-radius: 2px; }
QLineEdit:disabled, QSpinBox:disabled, QComboBox:disabled {
    background: $background; color: $text_muted; border-color: $border;
}
QComboBox::drop-down { border: none; width: 28px; }
QComboBox::down-arrow { image: url($arrow_down); width: 16px; height: 16px; }
QToolButton#panelToggle { background: transparent; border: none; font-weight: 600; padding: 4px 6px; }
QToolButton#panelToggle:focus { border: 2px solid $focus; border-radius: 6px; }
QComboBox QAbstractItemView {
    background: $surface; color: $text; border: 1px solid $input_border;
    selection-background-color: $selection_bg; selection-color: $text;
}

QTableView {
    background: $surface; alternate-background-color: $background; color: $text;
    gridline-color: $border; border: 1px solid $border;
    selection-background-color: $selection_bg; selection-color: $text;
}
QTableView:focus { border: 2px solid $focus; }
QTableView::item { padding: 0px 6px; }
QTableView#frozenColumns { border: none; border-right: 2px solid $input_border; }
QHeaderView::section {
    background: $surface_alt; color: $text; padding: 10px 12px; font-weight: 600;
    border: none; border-right: 1px solid $border; border-bottom: 1px solid $border;
}

QMenu { background: $surface; color: $text; border: 1px solid $input_border; padding: 4px; }
QMenu::item { padding: 6px 20px; border-radius: 4px; }
QMenu::item:selected { background: $selection_bg; color: $text; }

QScrollBar:vertical { background: transparent; width: 12px; margin: 0; }
QScrollBar:horizontal { background: transparent; height: 12px; margin: 0; }
QScrollBar::handle:vertical { background: $input_border; border-radius: 5px; min-height: 28px; margin: 2px; }
QScrollBar::handle:horizontal { background: $input_border; border-radius: 5px; min-width: 28px; margin: 2px; }
QScrollBar::add-line, QScrollBar::sub-line { height: 0; width: 0; }
""")


def _tinted_icon_path(name: str, color: str) -> str:
    """Path of a bundled icon drawn in `color`, for a stylesheet `url()`.

    QSS cannot tint an image, so a coloured copy is written once to the temp folder.
    Empty when the icon is not bundled: the arrow is then simply absent.
    """
    source = app_paths.bundled_assets_dir() / "icons" / f"{name}.svg"
    if not source.is_file():
        return ""
    try:
        folder = Path(tempfile.gettempdir()) / "edge-agent-theme"
        folder.mkdir(parents=True, exist_ok=True)
        target = folder / f"{name}-{color.lstrip('#')}.svg"
        if not target.is_file():
            target.write_text(source.read_text(encoding="utf-8").replace("currentColor", color), encoding="utf-8")
    except OSError:
        return ""  # a locked-down temp folder must not stop the app: the arrow is just absent
    return target.as_posix()


def build_stylesheet(tokens: Tokens) -> str:
    """The application stylesheet for one set of tokens."""
    values = {**asdict(tokens), "arrow_down": _tinted_icon_path("chevron-down", tokens.text)}
    return _QSS.substitute(values)


# ============================================================
# Applying
# ============================================================

_current: Tokens = LIGHT
_pinned: Optional[Qt.ColorScheme] = None
_following: bool = False


class _Notifier(QtCore.QObject):
    """Tells the widgets that tint their own icons or cells that the tokens changed."""

    changed = QtCore.pyqtSignal()


_notifier = _Notifier()


def notifier() -> _Notifier:
    return _notifier


def current_tokens() -> Tokens:
    return _current


def _palette(tokens: Tokens) -> QtGui.QPalette:
    """Palette for what the stylesheet does not cover (dialog icons, scroll areas)."""
    palette = QtGui.QPalette()
    roles = {
        QtGui.QPalette.ColorRole.Window: tokens.background,
        QtGui.QPalette.ColorRole.WindowText: tokens.text,
        QtGui.QPalette.ColorRole.Base: tokens.surface,
        QtGui.QPalette.ColorRole.AlternateBase: tokens.background,
        QtGui.QPalette.ColorRole.Text: tokens.text,
        QtGui.QPalette.ColorRole.PlaceholderText: tokens.text_muted,
        QtGui.QPalette.ColorRole.Button: tokens.surface,
        QtGui.QPalette.ColorRole.ButtonText: tokens.text,
        QtGui.QPalette.ColorRole.Highlight: tokens.selection_bg,
        QtGui.QPalette.ColorRole.HighlightedText: tokens.text,
        QtGui.QPalette.ColorRole.ToolTipBase: tokens.surface,
        QtGui.QPalette.ColorRole.ToolTipText: tokens.text,
    }
    for role, color in roles.items():
        palette.setColor(role, QtGui.QColor(color))
    return palette


def _apply(app: QtWidgets.QApplication) -> Tokens:
    global _current
    scheme = _pinned if _pinned is not None else app.styleHints().colorScheme()
    _current = DARK if scheme == Qt.ColorScheme.Dark else LIGHT
    # Fusion: a predictable base for the stylesheet, same on every Windows build.
    app.setStyle("Fusion")
    app.setFont(QtGui.QFont("Segoe UI", 11))
    app.setPalette(_palette(_current))
    app.setStyleSheet(build_stylesheet(_current))
    _notifier.changed.emit()
    return _current


def apply_theme(app: QtWidgets.QApplication, scheme: Optional[Qt.ColorScheme] = None) -> Tokens:
    """Apply the theme and keep following the system light/dark setting.

    `scheme` pins one scheme (review screenshots, tests); None follows Windows.
    """
    global _pinned, _following
    _pinned = scheme
    tokens = _apply(app)
    if not _following:
        _following = True
        app.styleHints().colorSchemeChanged.connect(lambda _scheme: _apply(app))
    return tokens
