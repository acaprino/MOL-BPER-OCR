"""Per-user Windows logon auto-start via HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Run.

Top-level and stdlib-only (no `ui` or `extraction` imports): safe to import anywhere.
Requires no administrator privileges and is a safe no-op off Windows.
"""

from __future__ import annotations

import os
from pathlib import Path
import sys
from typing import Optional

import app_paths

RUN_KEY_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_VALUE_NAME = "BPEREdgeAgent"
_FORBIDDEN_PATH_CHARS = ('"', "\r", "\n", "\0")


def is_supported() -> bool:
    """True on Windows where HKCU Run entries are available."""
    return sys.platform == "win32"


def _validate_path(path: Path) -> str:
    normalized = os.path.abspath(str(path))
    if any(ch in normalized for ch in _FORBIDDEN_PATH_CHARS):
        raise ValueError(f"Unsafe path for Windows startup entry: {normalized!r}")
    return normalized


def build_startup_command(frozen: bool, executable: Path, entry_script: Path) -> str:
    """Build the command registered at Windows logon to start silently in tray."""
    if frozen:
        exe_str = _validate_path(executable)
        return f'"{exe_str}" --tray --autostart'
    runner = executable
    if runner.name.lower() == "python.exe":
        pythonw = runner.with_name("pythonw.exe")
        if pythonw.is_file():
            runner = pythonw
    runner_str = _validate_path(runner)
    script_str = _validate_path(entry_script)
    return f'"{runner_str}" "{script_str}" --tray --autostart'


def startup_command() -> str:
    """Return the startup command for the current installation (portable exe or source)."""
    entry = Path(__file__).resolve().with_name("edge_agent.py")
    return build_startup_command(app_paths.is_frozen(), Path(os.path.abspath(sys.executable)), entry)


def _read_run_value(name: str) -> Optional[str]:
    import winreg  # type: ignore[import-not-found]

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY_PATH, 0, winreg.KEY_READ) as key:
            value, _kind = winreg.QueryValueEx(key, name)
            return str(value) if value else None
    except FileNotFoundError:
        return None


def _write_run_value(name: str, value: str) -> None:
    import winreg  # type: ignore[import-not-found]

    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, RUN_KEY_PATH, 0, winreg.KEY_SET_VALUE) as key:
        winreg.SetValueEx(key, name, 0, winreg.REG_SZ, value)


def _delete_run_value(name: str) -> None:
    import winreg  # type: ignore[import-not-found]

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY_PATH, 0, winreg.KEY_SET_VALUE) as key:
            winreg.DeleteValue(key, name)
    except FileNotFoundError:
        return


def is_enabled() -> bool:
    """True when Edge Agent is registered for this exact installation at Windows logon."""
    if not is_supported():
        return False
    try:
        registered = _read_run_value(RUN_VALUE_NAME)
        if not registered:
            return False
        return os.path.normcase(registered.strip()) == os.path.normcase(startup_command().strip())
    except (OSError, ValueError):
        return False


def set_enabled(enabled: bool) -> bool:
    """Register or remove the per-user Windows startup entry; returns False off Windows."""
    if not is_supported():
        return False
    if enabled:
        _write_run_value(RUN_VALUE_NAME, startup_command())
    else:
        _delete_run_value(RUN_VALUE_NAME)
    return True
