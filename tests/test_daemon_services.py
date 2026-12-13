"""Behavioral tests for non-focus Windows helpers, single-instance IPC, startup toggle, and daemon CLI."""

from __future__ import annotations

import os
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

pytestmark = pytest.mark.usefixtures("isolated_edge_backup")
pytest.importorskip("PyQt6.QtWidgets")

os.environ.setdefault("LLM_API_KEY", "test-key")

from PyQt6 import QtCore, QtNetwork, QtWidgets
from PyQt6.QtTest import QSignalSpy, QTest

import bootstrap
import edge_agent
import single_instance
import win_startup
from config import AgentConfig
from ui import win_effects


# ============================================================
# Non-focus surfacing and taskbar flash (ui/win_effects.py)
# ============================================================


def test_show_without_activating_sets_no_activate_and_calls_win32_noactivate(
    qapp: QtWidgets.QApplication, monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[int, int]] = []
    monkeypatch.setattr(win_effects.sys, "platform", "win32")
    monkeypatch.setattr(win_effects, "_show_window_win32", lambda hwnd, cmd: calls.append((hwnd, cmd)) or True)
    widget = QtWidgets.QWidget()
    try:
        assert win_effects.show_without_activating(widget) is True
        assert widget.isVisible()
        assert calls and calls[-1][1] == win_effects.SW_SHOWNOACTIVATE
        assert not widget.testAttribute(QtCore.Qt.WidgetAttribute.WA_ShowWithoutActivating)
    finally:
        widget.close()


def test_flash_taskbar_uses_tray_and_timernofg_flags_and_noops_off_windows(
    qapp: QtWidgets.QApplication, monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[int, int, int]] = []
    monkeypatch.setattr(win_effects, "_flash_window_ex", lambda hwnd, flags, count: calls.append((hwnd, flags, count)) or True)
    widget = QtWidgets.QWidget()
    try:
        monkeypatch.setattr(win_effects.sys, "platform", "linux")
        assert win_effects.flash_taskbar(widget, count=3) is False
        assert calls == []

        monkeypatch.setattr(win_effects.sys, "platform", "win32")
        assert win_effects.flash_taskbar(widget, count=3) is True
        assert len(calls) == 1
        assert calls[0][1] == (win_effects.FLASHW_TRAY | win_effects.FLASHW_TIMERNOFG)
        assert calls[0][2] == 3
    finally:
        widget.close()


# ============================================================
# Windows Startup toggle (win_startup.py)
# ============================================================


def test_startup_command_uses_tray_and_autostart_for_frozen_and_source(tmp_path: Path) -> None:
    exe = tmp_path / "EdgeAgent.exe"
    script = tmp_path / "edge_agent.py"
    frozen_cmd = win_startup.build_startup_command(frozen=True, executable=exe, entry_script=script)
    assert frozen_cmd == f'"{exe}" --tray --autostart'

    python_exe = tmp_path / "python.exe"
    pythonw_exe = tmp_path / "pythonw.exe"
    python_exe.write_text("", encoding="utf-8")
    pythonw_exe.write_text("", encoding="utf-8")
    source_cmd = win_startup.build_startup_command(frozen=False, executable=python_exe, entry_script=script)
    assert source_cmd == f'"{pythonw_exe}" "{script}" --tray --autostart'


def test_startup_toggle_persists_and_removes_run_entry_via_registry_boundary(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
) -> None:
    registry: dict[str, str] = {}
    monkeypatch.setattr(win_startup.sys, "platform", "win32")
    monkeypatch.setattr(win_startup, "_read_run_value", lambda name: registry.get(name))
    monkeypatch.setattr(win_startup, "_write_run_value", lambda name, value: registry.__setitem__(name, value))
    monkeypatch.setattr(win_startup, "_delete_run_value", lambda name: registry.pop(name, None))
    monkeypatch.setattr(win_startup, "startup_command", lambda: '"C:\\EdgeAgent.exe" --tray --autostart')

    assert win_startup.is_supported() is True
    assert win_startup.is_enabled() is False

    assert win_startup.set_enabled(True) is True
    assert win_startup.is_enabled() is True
    assert registry[win_startup.RUN_VALUE_NAME] == '"C:\\EdgeAgent.exe" --tray --autostart'

    assert win_startup.set_enabled(False) is True
    assert win_startup.is_enabled() is False
    assert win_startup.RUN_VALUE_NAME not in registry

    # A stale entry pointing to an old portable folder is reported as disabled.
    registry[win_startup.RUN_VALUE_NAME] = '"C:\\OldRelease\\EdgeAgent.exe" --tray --autostart'
    assert win_startup.is_enabled() is False


def test_startup_command_rejects_unsafe_characters(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="Unsafe path"):
        win_startup.build_startup_command(
            frozen=True,
            executable=Path('C:\\bad"path\\EdgeAgent.exe'),
            entry_script=tmp_path / "edge_agent.py",
        )


def test_startup_toggle_is_noop_off_windows(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(win_startup.sys, "platform", "linux")
    assert win_startup.is_supported() is False
    assert win_startup.is_enabled() is False
    assert win_startup.set_enabled(True) is False


# ============================================================
# Single-instance wake IPC (single_instance.py)
# ============================================================


def test_single_instance_guard_wakes_running_instance_and_exits_cleanly(
    qapp: QtWidgets.QApplication, tmp_path: Path,
) -> None:
    key = str(tmp_path / "recovery-dir")
    first = single_instance.SingleInstanceGuard(key)
    second = single_instance.SingleInstanceGuard(key)
    woke: list[bool] = []
    first.activation_requested.connect(lambda: woke.append(True))

    try:
        assert first.try_acquire() is True
        assert second.try_acquire() is False
        QTest.qWait(50)
        assert woke == [True]
    finally:
        second.close()
        first.close()

    # After the primary releases the guard, a new instance can acquire it.
    third = single_instance.SingleInstanceGuard(key)
    try:
        assert third.try_acquire() is True
    finally:
        third.close()


def test_relaunch_finishes_the_wake_exchange_while_the_operator_dialog_is_open(
    qapp: QtWidgets.QApplication, tmp_path: Path,
) -> None:
    primary = single_instance.SingleInstanceGuard(str(tmp_path / "recovery"))
    peer = QtNetwork.QLocalSocket()
    dialog = QtWidgets.QDialog()
    reply = bytearray()
    closed_during_dialog: list[bool] = []
    timeout = QtCore.QTimer(dialog)
    timeout.setSingleShot(True)
    timeout.timeout.connect(dialog.reject)

    def ask_operator() -> None:
        timeout.start(2_000)
        closed_during_dialog.append(dialog.exec() == QtWidgets.QDialog.DialogCode.Accepted)
        timeout.stop()

    primary.activation_requested.connect(ask_operator)
    activated = QSignalSpy(primary.activation_requested)
    peer.readyRead.connect(lambda: reply.extend(bytes(peer.readAll())))
    peer.disconnected.connect(dialog.accept)
    assert primary.try_acquire()
    try:
        peer.connectToServer(primary.server_name)
        assert peer.waitForConnected(2_000)
        peer.write(b"SHOW\n")
        peer.flush()
        assert activated.wait(3_000)
        assert reply == b"OK\n"
        assert closed_during_dialog == [True]
    finally:
        peer.abort()
        primary.close()


def test_single_instance_normalizes_equivalent_paths(tmp_path: Path) -> None:
    a = single_instance.server_name_for(str(tmp_path / "recovery"))
    b = single_instance.server_name_for(str(tmp_path / "sub" / ".." / "recovery"))
    assert a == b


# ============================================================
# AgentConfig daemon fields
# ============================================================


def test_agent_config_loads_and_saves_daemon_tray_settings(tmp_path: Path) -> None:
    ini = tmp_path / "config.ini"
    default_cfg = AgentConfig(config_path=ini)
    assert default_cfg.close_to_tray is True
    assert default_cfg.start_in_tray is False
    assert default_cfg.auto_start_capture is False

    default_cfg.close_to_tray = False
    default_cfg.start_in_tray = True
    default_cfg.auto_start_capture = True
    default_cfg.save()

    reloaded = AgentConfig(config_path=ini)
    assert reloaded.close_to_tray is False
    assert reloaded.start_in_tray is True
    assert reloaded.auto_start_capture is True


# ============================================================
# edge_agent.py startup modes (--tray, --autostart, single instance)
# ============================================================


def test_second_edge_agent_launch_wakes_existing_instance_and_returns_zero(
    qapp: QtWidgets.QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    recovery = tmp_path / "recovery"
    monkeypatch.setenv("EDGE_AGENT_RECOVERY_DIR", str(recovery))
    monkeypatch.setenv("EDGE_AGENT_BACKUP_DIR", str(tmp_path / "backup"))
    monkeypatch.setattr(sys, "argv", ["edge_agent.py"])
    monkeypatch.setattr(sys, "excepthook", sys.excepthook)
    preflight = Mock(side_effect=AssertionError("preflight must not run when an instance is already alive"))
    monkeypatch.setattr(bootstrap, "run_preflight", preflight)

    primary = single_instance.SingleInstanceGuard(str(recovery))
    woke: list[bool] = []
    primary.activation_requested.connect(lambda: woke.append(True))
    assert primary.try_acquire() is True
    try:
        assert edge_agent.main() == 0
        QTest.qWait(50)
        assert woke == [True]
    finally:
        primary.close()


def test_edge_agent_cli_parses_tray_and_autostart_flags() -> None:
    opts = edge_agent.parse_launch_options(["edge_agent.py", "--tray", "--autostart", "--debug"])
    assert opts.start_in_tray is True
    assert opts.auto_start_capture is True
    assert opts.show_debug is True
