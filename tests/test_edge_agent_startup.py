"""Startup from the desktop entry point with an unavailable recovery directory."""

import os
import subprocess
import sys
from pathlib import Path
from unittest.mock import Mock

import pytest

QtWidgets = pytest.importorskip("PyQt6.QtWidgets")


def test_gui_launcher_shows_the_desktop_error_when_offline_models_are_missing(tmp_path: Path) -> None:
    launcher = Path(__file__).resolve().parents[1] / "main.py"
    script = """
import runpy, sys
from PyQt6.QtWidgets import QMessageBox
QMessageBox.critical = lambda owner, title, message: print("DIALOG", title, message)
sys.argv = [sys.argv[1], "--gui"]
runpy.run_path(sys.argv[0], run_name="__main__")
"""
    env = {
        k: v
        for k, v in os.environ.items()
        if k not in ("LLM_API_KEY", "OPENAI_API_KEY", "GEMINI_API_KEY", "EDGE_AGENT_SMOKE")
    }
    env.update(
        QT_QPA_PLATFORM="offscreen",
        EDGE_AGENT_MODELS_DIR=str(tmp_path / "missing-models"),
        EDGE_AGENT_DET_MODEL=str(tmp_path / "missing-det.onnx"),
        EDGE_AGENT_RECOVERY_DIR=str(tmp_path / "unused"),
    )
    result = subprocess.run([sys.executable, "-c", script, str(launcher)], env=env,
                            capture_output=True, timeout=45)
    assert result.returncode == 1
    assert b"DIALOG Edge Agent" in result.stdout


def test_inaccessible_recovery_directory_stops_startup_with_an_operator_message(
    qapp: QtWidgets.QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import bootstrap
    import edge_agent
    from config import AgentConfig

    blocked = tmp_path / "occupied"
    blocked.write_text("occupied", encoding="utf-8")
    monkeypatch.setenv("EDGE_AGENT_RECOVERY_DIR", str(blocked / "recovery"))
    monkeypatch.setenv("EDGE_AGENT_BACKUP_DIR", str(tmp_path / "backup"))
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    monkeypatch.setenv("EDGE_AGENT_SMOKE", "1")
    monkeypatch.delenv("EDGE_AGENT_PRIORITY", raising=False)
    monkeypatch.setattr(sys, "excepthook", sys.excepthook)
    config = AgentConfig(config_path=tmp_path / "config.ini")
    monkeypatch.setattr(bootstrap, "run_preflight", lambda _parent: config)
    dialog = Mock()
    monkeypatch.setattr(QtWidgets.QMessageBox, "critical", dialog)

    assert edge_agent.main() == 1
    assert "recupero" in dialog.call_args.args[2].lower()
    assert blocked.read_text(encoding="utf-8") == "occupied"


# ============================================================
# The operator at launch (ADR 0057)
# ============================================================


@pytest.fixture
def launch(qapp: QtWidgets.QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict[str, object]:
    """main() up to the window, with the preflight passed and the window recorded instead of shown."""
    import bootstrap
    import edge_agent
    from config import AgentConfig
    import ui.main_window as main_window

    recovery = tmp_path / "recovery"
    monkeypatch.setenv("EDGE_AGENT_RECOVERY_DIR", str(recovery))
    monkeypatch.setenv("EDGE_AGENT_BACKUP_DIR", str(tmp_path / "backup"))
    monkeypatch.delenv("EDGE_AGENT_SMOKE", raising=False)
    monkeypatch.delenv("EDGE_AGENT_PRIORITY", raising=False)
    monkeypatch.setattr(sys, "excepthook", sys.excepthook)
    monkeypatch.setattr(sys, "argv", ["edge_agent.py"])
    config = AgentConfig(config_path=tmp_path / "config.ini")
    monkeypatch.setattr(bootstrap, "run_preflight", lambda _parent: config)
    seen: dict[str, object] = {"recovery": recovery}

    class Window:
        def __init__(self, *_args: object, operator: str | None = None, **_kwargs: object) -> None:
            seen["operator"] = operator
            raise RuntimeError("finestra registrata dal test")

    monkeypatch.setattr(main_window, "MainWindow", Window)
    monkeypatch.setattr(QtWidgets.QMessageBox, "critical", Mock())
    seen["main"] = edge_agent.main
    return seen


def test_cancelled_operator_quits_before_opening_store(launch: dict[str, object],
                                                       monkeypatch: pytest.MonkeyPatch) -> None:
    import operator_dialog

    monkeypatch.setattr(operator_dialog, "ask_operator_name", lambda *_args, **_kwargs: None)

    assert launch["main"]() == 0
    assert "operator" not in launch and not (launch["recovery"] / "sessions.sqlite3").exists()


def test_operator_reaches_main_window(launch: dict[str, object], monkeypatch: pytest.MonkeyPatch) -> None:
    import operator_dialog

    monkeypatch.setattr(operator_dialog, "ask_operator_name", lambda *_args, **_kwargs: "Mario Rossi")

    launch["main"]()

    assert launch["operator"] == "Mario Rossi"


def test_smoke_mode_uses_automatic_operator(launch: dict[str, object], monkeypatch: pytest.MonkeyPatch) -> None:
    import operator_dialog

    monkeypatch.setenv("EDGE_AGENT_SMOKE", "1")
    monkeypatch.setattr(operator_dialog, "ask_operator_name", Mock(side_effect=AssertionError("dialog opened")))

    launch["main"]()

    assert launch["operator"] == "verifica automatica"


def test_tray_autostart_still_asks_the_operator(launch: dict[str, object], monkeypatch: pytest.MonkeyPatch) -> None:
    import operator_dialog

    asked = Mock(return_value=None)
    monkeypatch.setattr(operator_dialog, "ask_operator_name", asked)
    monkeypatch.setattr(sys, "argv", ["edge_agent.py", "--tray", "--autostart"])

    assert launch["main"]() == 0
    assert asked.called
