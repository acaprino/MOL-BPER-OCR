"""Windows window effects and non-focus alert helpers through DWM / User32.

No new dependency (not `pywinstyles`): documented DWM and User32 calls through ctypes.
Everything is a no-op off Windows or on a build that does not know the attribute, and a
failing call never raises: these are finishing touches and non-intrusive surfacing helpers.
"""

from __future__ import annotations

import ctypes
from ctypes import wintypes
from functools import lru_cache
import sys
from typing import Any

from PyQt6 import QtCore, QtWidgets

# ============================================================
# DWM & User32 constants
# ============================================================

DWMWA_USE_IMMERSIVE_DARK_MODE = 20
DWMWA_SYSTEMBACKDROP_TYPE = 38
BACKDROP_MICA = 2

MIN_BUILD_DARK_TITLE_BAR = 19041  # Windows 10 2004
MIN_BUILD_MICA = 22621            # Windows 11 22H2

SW_SHOWNOACTIVATE = 4
FLASHW_TRAY = 0x00000002
FLASHW_TIMERNOFG = 0x0000000C

# shortcut: Mica stays off until a real capture shows the captured frames unchanged;
# flip to True after that check. The dark title bar has no such doubt and is always on.
USE_MICA = False


class _FLASHWINFO(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.UINT),
        ("hwnd", wintypes.HWND),
        ("dwFlags", wintypes.DWORD),
        ("uCount", wintypes.UINT),
        ("dwTimeout", wintypes.DWORD),
    ]


@lru_cache(maxsize=1)
def _user32() -> Any:
    api = ctypes.WinDLL("user32")
    api.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
    api.ShowWindow.restype = wintypes.BOOL
    api.FlashWindowEx.argtypes = [ctypes.POINTER(_FLASHWINFO)]
    api.FlashWindowEx.restype = wintypes.BOOL
    return api


def _windows_build() -> int:
    return sys.getwindowsversion().build if sys.platform == "win32" else 0  # type: ignore[attr-defined]


def _set_attribute(hwnd: int, attribute: int, value: int) -> bool:
    """DwmSetWindowAttribute; True when Windows accepted the value."""
    data = ctypes.c_int(value)
    result = ctypes.windll.dwmapi.DwmSetWindowAttribute(  # type: ignore[attr-defined]
        ctypes.c_void_p(hwnd), ctypes.c_uint(attribute), ctypes.byref(data), ctypes.sizeof(data)
    )
    return result == 0


def _show_window_win32(hwnd: int, cmd: int) -> bool:
    """User32 ShowWindow; True when called on a valid HWND without OS error."""
    if not hwnd:
        return False
    _user32().ShowWindow(wintypes.HWND(hwnd), cmd)
    return True


def _flash_window_ex(hwnd: int, flags: int, count: int) -> bool:
    """User32 FlashWindowEx; flashes the taskbar button without activating the window."""
    if not hwnd:
        return False
    info = _FLASHWINFO(
        cbSize=ctypes.sizeof(_FLASHWINFO),
        hwnd=wintypes.HWND(hwnd),
        dwFlags=flags,
        uCount=count,
        dwTimeout=0,
    )
    _user32().FlashWindowEx(ctypes.byref(info))
    return True


def apply_window_effects(window: QtWidgets.QWidget, dark: bool) -> bool:
    """Apply what this Windows build supports; True if anything was applied."""
    if sys.platform != "win32":
        return False
    build = _windows_build()
    try:
        hwnd = int(window.winId())
        if not hwnd:
            return False
        applied = False
        if build >= MIN_BUILD_DARK_TITLE_BAR:
            applied |= _set_attribute(hwnd, DWMWA_USE_IMMERSIVE_DARK_MODE, int(dark))
        if USE_MICA and build >= MIN_BUILD_MICA:
            applied |= _set_attribute(hwnd, DWMWA_SYSTEMBACKDROP_TYPE, BACKDROP_MICA)
        return applied
    except OSError:
        return False


def show_without_activating(window: QtWidgets.QWidget) -> bool:
    """Reveal a hidden or minimized window without stealing foreground keyboard focus."""
    window.setAttribute(QtCore.Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
    try:
        if sys.platform == "win32":
            # Avoid clearing WindowMinimized through Qt before ShowWindow: on Windows
            # setWindowState(~WindowMinimized) triggers SW_RESTORE and steals focus.
            if not window.isVisible():
                window.show()
            try:
                return _show_window_win32(int(window.winId()), SW_SHOWNOACTIVATE)
            except OSError:
                return False
        if window.windowState() & QtCore.Qt.WindowState.WindowMinimized:
            window.setWindowState(window.windowState() & ~QtCore.Qt.WindowState.WindowMinimized)
        window.show()
        return True
    finally:
        window.setAttribute(QtCore.Qt.WidgetAttribute.WA_ShowWithoutActivating, False)


def flash_taskbar(window: QtWidgets.QWidget, count: int = 3) -> bool:
    """Flash the taskbar entry on Windows until the user focuses the window."""
    if sys.platform != "win32":
        return False
    try:
        return _flash_window_ex(
            int(window.winId()),
            FLASHW_TRAY | FLASHW_TIMERNOFG,
            max(1, int(count)),
        )
    except OSError:
        return False


def bring_to_front(window: QtWidgets.QWidget) -> None:
    """Explicitly reveal and focus the window following a user action."""
    window.setAttribute(QtCore.Qt.WidgetAttribute.WA_ShowWithoutActivating, False)
    state = (window.windowState() & ~QtCore.Qt.WindowState.WindowMinimized) | QtCore.Qt.WindowState.WindowActive
    window.setWindowState(state)
    window.show()
    window.raise_()
    window.activateWindow()
