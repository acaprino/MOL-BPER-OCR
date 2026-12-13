"""Bundled SVG artwork, tinted at render time.

One style for the whole app: an icon is a file in `assets/icons/` drawn with
`currentColor`, so a theme change only needs another colour, not other files.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Final, Tuple

from PyQt6 import QtCore, QtGui, QtWidgets
from PyQt6.QtSvg import QSvgRenderer

import app_paths
import theme

# Original artwork followed by Lucide icons (assets/icons/LICENSE-lucide.txt).
ICON_NAMES: Final[Tuple[str, ...]] = (
    "edge-mark",
    "capture-guide",
    "sheets",
    "clock",
    "guide",
    "monitor",
    "play",
    "square",
    "download",
    "camera",
    "search",
    "refresh-cw",
    "pencil",
    "undo-2",
    "chevron-down",
    "chevron-right",
    "table",
    "scan",
    "bug",
    "check",
    "triangle-exclamation-point",
)

ICONS_DIR = app_paths.bundled_assets_dir() / "icons"


@lru_cache(maxsize=None)
def _svg_source(name: str) -> str:
    if name not in ICON_NAMES:
        raise KeyError(f"Unknown icon: {name!r}")
    return (ICONS_DIR / f"{name}.svg").read_text(encoding="utf-8")


def icon(name: str, color: str, size: int = 20) -> QtGui.QIcon:
    """The icon `name` drawn in `color` (#RRGGBB), `size` logical pixels square."""
    svg = _svg_source(name).replace("currentColor", color)
    renderer = QSvgRenderer(QtCore.QByteArray(svg.encode("utf-8")))

    screen = QtGui.QGuiApplication.primaryScreen()
    ratio = screen.devicePixelRatio() if screen is not None else 1.0
    pixmap = QtGui.QPixmap(round(size * ratio), round(size * ratio))
    pixmap.fill(QtCore.Qt.GlobalColor.transparent)
    painter = QtGui.QPainter(pixmap)
    renderer.render(painter)
    painter.end()
    pixmap.setDevicePixelRatio(ratio)
    return QtGui.QIcon(pixmap)


class _IconBinder(QtCore.QObject):
    """Keeps an icon in the colour of a theme token, also after the theme changes."""

    def __init__(self, target: QtCore.QObject, name: str, token: str, size: int) -> None:
        super().__init__(target)  # child of the target: it goes away with it
        self._target = target
        self._name, self._token, self._size = name, token, size
        theme.notifier().changed.connect(self.refresh)
        self.refresh()

    def refresh(self) -> None:
        colour = getattr(theme.current_tokens(), self._token)
        self._target.setIcon(icon(self._name, colour, self._size))  # type: ignore[attr-defined]


def bind_icon(target: QtCore.QObject, name: str, token: str = "text", size: int = 20) -> None:
    """Give a button or an action the icon `name` in the colour of `token`, kept in step with the theme."""
    _IconBinder(target, name, token, size)


class Illustration(QtWidgets.QWidget):
    """Render a decorative SVG at the size and pixel density of the window."""

    def __init__(self, name: str, width: int, height: int, token: str = "primary") -> None:
        super().__init__()
        self._source = _svg_source(name)
        self._token = token
        self._renderer = QSvgRenderer(self)
        self.setFixedSize(width, height)
        theme.notifier().changed.connect(self._retint)
        self._retint()

    def _retint(self) -> None:
        color = getattr(theme.current_tokens(), self._token)
        self._renderer.load(QtCore.QByteArray(self._source.replace("currentColor", color).encode()))
        self.update()

    def paintEvent(self, event: QtGui.QPaintEvent) -> None:
        painter = QtGui.QPainter(self)
        self._renderer.render(painter)
        painter.end()
