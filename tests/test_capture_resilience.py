"""Behavioral tests for CaptureTab BPER-only simplification, capture resilience, and watchdog."""

from __future__ import annotations

import os
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Iterator
from unittest.mock import Mock

import pytest

pytestmark = pytest.mark.usefixtures("isolated_edge_backup")
pytest.importorskip("PyQt6.QtWidgets")

os.environ.setdefault("LLM_API_KEY", "test-key")

from PIL import Image
from PyQt6 import QtCore, QtWidgets
from PyQt6.QtTest import QTest

import local_extraction_client as lec
from config import AgentConfig
from llm_router import RouterResult
from page_registry import PageDef, PageRegistry
import ui.capture_tab as capture_tab_module
from ui.capture_tab import CaptureTab
from workers.capture.bper_capture_worker import BPERCaptureWorker


class ScriptedPipeline:
    def extract_from_image(self, img: Image.Image, screen_id: str) -> dict[str, Any]:
        return {"screen_id": screen_id, "fields": {"ndg": {"value": "123", "confidence": 1.0}}, "_status": "OK"}


class FakeCamera:
    def __init__(self) -> None:
        self.image = Image.new("RGB", (400, 300), "white")
        self.image.paste((20, 40, 80), (0, 0, 400, 30))
        self.monitors = [{}, {"left": 0, "top": 0, "width": 400, "height": 300}]
        self.fail_times = 0
        self.closed = 0
        self.grabbed: list[dict[str, int]] = []

    def grab(self, monitor: dict[str, int]) -> SimpleNamespace:
        self.grabbed.append(monitor)
        if self.fail_times > 0:
            self.fail_times -= 1
            raise OSError("desktop locked (Win+L)")
        return SimpleNamespace(size=self.image.size, rgb=self.image.tobytes())

    def close(self) -> None:
        self.closed += 1


class FakeClient(QtCore.QObject):
    result_ready = QtCore.pyqtSignal(str, dict)

    def __init__(self) -> None:
        super().__init__()
        self.frames: list[dict[str, Any]] = []
        self.results: dict[tuple[str, int], dict] = {}

    def ingest_frame(self, **kwargs: Any) -> int:
        seq = len(self.frames)
        self.frames.append(kwargs)
        return seq

    def complete(self, seq: int, status: str = "OK", ndg: str | None = None, practice_number: str | None = None) -> None:
        frame = self.frames[seq]
        row: dict[str, Any] = {
            "_capture_sequence": seq,
            "_status": status,
            "_page_type": frame["page_type"],
            "fields": {"ndg": {"value": ndg}},
        }
        if frame.get("practice_view"):
            row["_practice_view"] = frame["practice_view"]
        if practice_number is not None:
            row["_practice_number"] = practice_number
            row["_practice_number_source"] = "dettaglio"
        self.results["job", seq] = row
        self.result_ready.emit("job", row)

    def get_results(self, job: str) -> list[dict]:
        out = []
        while (job, len(out)) in self.results:
            out.append(self.results[job, len(out)])
        return out

    def results_since(self, job: str, start: int) -> list[dict]:
        return self.get_results(job)[start:]


class FakeRouter:
    def __init__(self, page: str | None = "Pagina A", reason: str | None = None) -> None:
        self.page = page
        self.reason = reason

    def route(self, _img: Image.Image) -> RouterResult:
        return RouterResult(self.page, 0.95 if self.page else 0.0, {}, reason=self.reason)


@pytest.fixture
def resilient_worker(
    qapp: QtWidgets.QApplication, monkeypatch: pytest.MonkeyPatch,
) -> SimpleNamespace:
    config = SimpleNamespace(
        fps=10, monitor_index=1, window_title_contains="BPER",
        image_scale=None, unsharp_amount=0.8, unsharp_radius=1.2,
        unsharp_threshold=2, router_mode="ml", dedup_threshold=3,
        route_retry_seconds=0.0, show_llm_debug_tab=False,
    )
    client = FakeClient()
    cameras: list[FakeCamera] = []
    desktop_locked = [False]

    def make_camera() -> FakeCamera:
        cam = FakeCamera()
        if desktop_locked[0]:
            cam.fail_times = 10
        cameras.append(cam)
        return cam

    initial_camera = make_camera()
    router = FakeRouter()
    monkeypatch.setattr("workers.capture.bper_capture_worker.capture_window", lambda monitor: None)
    monkeypatch.setattr("workers.capture.bper_capture_worker.find_window_rect", lambda title: (0, 0, 400, 300))
    clock = SimpleNamespace(now=1000.0, mono=100.0)
    monkeypatch.setattr("workers.capture.bper_capture_worker.time.time", lambda: clock.now)
    monkeypatch.setattr("workers.capture.bper_capture_worker.monotonic", lambda: clock.mono)

    worker = BPERCaptureWorker(config, lambda: "job", api_client=client)
    worker._mss_ctx = initial_camera
    worker.router = router
    worker.registry = PageRegistry([PageDef("Pagina A", 1, "screen 5", "a")], None)
    worker._router_ready = True
    waits: list[float] = []
    monkeypatch.setattr(worker._stop_event, "wait", lambda timeout=None: waits.append(float(timeout or 0.0)) or False)
    monkeypatch.setattr(worker, "_create_mss_context", make_camera)

    alerts: list[tuple[str, str, str, str]] = []
    health: list[tuple[str, str]] = []
    worker.alert.connect(lambda code, sev, title, msg: alerts.append((code, sev, title, msg)))
    worker.health_changed.connect(lambda state, detail: health.append((state, detail)))
    return SimpleNamespace(
        worker=worker, client=client, cameras=cameras, desktop_locked=desktop_locked,
        router=router, clock=clock, waits=waits, alerts=alerts, health=health,
    )


def test_transient_capture_errors_backoff_reset_camera_and_recover_without_stopping(
    resilient_worker: SimpleNamespace,
) -> None:
    rw = resilient_worker
    rw.desktop_locked[0] = True
    rw.cameras[0].fail_times = 10
    # 7 consecutive failures (> old limit of 5): worker stays alive and backs off.
    for _ in range(7):
        rw.clock.mono += 6.0  # total 42s > 30s threshold
        rw.worker._capture_once()

    assert not rw.worker._stop_requested
    assert rw.cameras[0].closed == 1
    assert rw.waits[:4] == [1.0, 2.0, 4.0, 8.0]
    assert rw.waits[4] == 15.0  # capped at 15s
    assert any(state == "waiting_screen" for state, _ in rw.health)
    # Alert emitted once after threshold (>30s), not spammed every tick.
    screen_alerts = [a for a in rw.alerts if a[0] == "screen_unavailable"]
    assert len(screen_alerts) == 1 and screen_alerts[0][1] == "warning"

    # Monitor comes back: worker recovers silently and clears waiting_screen health.
    rw.desktop_locked[0] = False
    rw.cameras[-1].fail_times = 0
    rw.worker._capture_once()
    assert rw.health[-1][0] == "ok"


def test_backoff_never_overflows_after_thousands_of_locked_screen_errors(
    resilient_worker: SimpleNamespace,
) -> None:
    rw = resilient_worker
    rw.desktop_locked[0] = True
    rw.cameras[0].fail_times = 10
    rw.worker._consecutive_capture_errors = 1500
    rw.worker._capture_once()
    assert not rw.worker._stop_requested
    assert rw.waits[-1] == 15.0


def test_mss_import_error_emits_critical_and_stops_cleanly_without_watchdog(
    resilient_worker: SimpleNamespace, monkeypatch: pytest.MonkeyPatch,
) -> None:
    rw = resilient_worker
    rw.worker._mss_ctx = None
    monkeypatch.setattr(rw.worker, "_create_mss_context", Mock(side_effect=ImportError("No module named mss")))
    rw.worker._capture_once()
    assert rw.worker._stop_requested is True
    assert rw.worker.unexpected_exit is False
    assert any(code == "mss_missing" and sev == "critical" for code, sev, _t, _m in rw.alerts)


@pytest.mark.parametrize("missing", ["torchvision", "dinov3_router"])
def test_unavailable_page_recognition_stops_before_capture_with_a_critical_alert(
    qapp: QtWidgets.QApplication, monkeypatch: pytest.MonkeyPatch, missing: str,
) -> None:
    monkeypatch.setitem(sys.modules, missing, None)
    worker = BPERCaptureWorker(AgentConfig(config_path=None), lambda: "job")
    camera = FakeCamera()
    monkeypatch.setattr(worker, "_create_mss_context", lambda: camera)
    alerts = []
    worker.alert.connect(lambda *args: alerts.append(args))

    worker.start_capture()
    try:
        assert worker.wait(10_000), "The worker kept capturing without page recognition"
        qapp.processEvents()
    finally:
        worker.stop()
        worker.wait()

    assert not camera.grabbed
    assert not worker.unexpected_exit
    assert len(alerts) == 1
    assert alerts[0][1] == "critical"
    assert "riconoscimento" in alerts[0][2].lower()


def test_offline_router_errors_never_emit_remote_auth_alerts_and_log_without_spam(
    resilient_worker: SimpleNamespace,
) -> None:
    rw = resilient_worker
    ticks: list[str] = []
    rw.worker.tick.connect(ticks.append)

    rw.router.page = None
    rw.router.reason = "Error code: 401 - Invalid API key"
    rw.worker._capture_once()
    rw.clock.now += 2.0
    rw.worker._capture_once()

    assert not any(a[0] == "router_auth" for a in rw.alerts)
    router_error_ticks = [t for t in ticks if "Errore riconoscimento:" in t]
    assert len(router_error_ticks) == 1

    # Recovery clears the suppressed router error so a later distinct error logs again.
    rw.clock.now += 2.0
    rw.router.page = "Pagina A"
    rw.router.reason = None
    rw.worker._capture_once()
    rw.clock.now += 2.0
    rw.router.page = None
    rw.router.reason = "Modello DINOv3 non disponibile"
    rw.cameras[0].image.paste((10, 20, 30), (10, 10, 100, 100))
    rw.worker._capture_once()
    assert len([t for t in ticks if "Errore riconoscimento:" in t]) == 2
    assert not any(a[0] == "router_auth" for a in rw.alerts)


def test_framing_unchanged_emits_warning_alert_once(
    resilient_worker: SimpleNamespace, monkeypatch: pytest.MonkeyPatch,
) -> None:
    rw = resilient_worker
    monkeypatch.setattr("workers.capture.bper_capture_worker.find_window_rect", lambda title: None)
    # Make image fill frame with non-uniform borders so content-rect falls back to UNCHANGED.
    rw.cameras[0].image = Image.effect_noise((400, 300), 100).convert("RGB")
    rw.worker._capture_once()
    rw.worker._capture_once()
    framing_alerts = [a for a in rw.alerts if a[0] == "framing_unchanged"]
    assert len(framing_alerts) == 1
    assert framing_alerts[0][1] == "warning"


def test_framing_unchanged_alert_says_capture_is_suspended(
    resilient_worker: SimpleNamespace, monkeypatch: pytest.MonkeyPatch,
) -> None:
    rw = resilient_worker
    monkeypatch.setattr("workers.capture.bper_capture_worker.find_window_rect", lambda title: None)
    rw.cameras[0].image = Image.effect_noise((400, 300), 100).convert("RGB")

    rw.worker._capture_once()

    [alert] = [a for a in rw.alerts if a[0] == "framing_unchanged"]
    assert "sospesa" in alert[3]


def test_three_consecutive_extraction_errors_emit_warning_and_reset_on_success(
    resilient_worker: SimpleNamespace,
) -> None:
    rw = resilient_worker
    for idx in range(2):
        rw.worker._capture_once()
        rw.clock.now += 3.0
        rw.worker._capture_once()
        rw.client.complete(idx, status="ERROR")
        rw.worker._capture_once()
        rw.clock.now += 3.0
    assert not [a for a in rw.alerts if a[0] == "extraction_failures"]

    # 3rd consecutive error triggers warning.
    rw.worker._capture_once()
    rw.clock.now += 3.0
    rw.worker._capture_once()
    rw.client.complete(2, status="ERROR")
    rw.worker._capture_once()
    rw.clock.now += 3.0
    extraction_alerts = [a for a in rw.alerts if a[0] == "extraction_failures"]
    assert len(extraction_alerts) == 1
    assert "modelli locali" in extraction_alerts[0][3].lower()
    assert "api" not in extraction_alerts[0][3].lower()

    # Successful completion resets the consecutive failure counter.
    rw.worker._capture_once()
    rw.clock.now += 3.0
    rw.worker._capture_once()
    rw.client.complete(3, status="OK")
    rw.worker._capture_once()
    rw.clock.now += 3.0

    # A single new error after recovery does NOT re-trigger.
    rw.cameras[0].image.paste((90, 90, 90), (20, 20, 120, 100))
    rw.worker._capture_once()
    rw.clock.now += 3.0
    rw.worker._capture_once()
    rw.client.complete(4, status="ERROR")
    rw.worker._capture_once()
    extraction_alerts = [a for a in rw.alerts if a[0] == "extraction_failures"]
    assert len(extraction_alerts) == 1
    assert "modelli locali" in extraction_alerts[0][3].lower()
    assert "api" not in extraction_alerts[0][3].lower()


def test_practice_ndg_conflict_locks_the_capture_without_a_toast(
    resilient_worker: SimpleNamespace,
) -> None:
    rw = resilient_worker
    rw.client.tracks_practice_selection = True
    rw.worker._tracks_selection = True
    rw.worker._load_registry()
    rw.router.page = "screen 5"
    rw.worker._attach_job("job")
    states: list[dict[str, Any]] = []
    rw.worker.navigation_changed.connect(lambda _job, state: states.append(state))

    # First detail capture binds practice 31 to NDG 100.
    rw.worker._capture_once()
    rw.clock.now += 3.0
    rw.worker._capture_once()
    rw.client.complete(0, status="OK", ndg="100", practice_number="31")
    rw.worker._capture_once()
    assert states[-1]["screen_practice_number"] == "31"

    # Re-open the same practice with a conflicting identifier.
    rw.worker._interrupt_context()
    rw.cameras[-1].image.paste((50, 90, 120), (30, 40, 180, 110))
    rw.worker._capture_once()
    rw.clock.now += 3.0
    rw.worker._capture_once()
    rw.client.complete(1, status="OK", ndg="200", practice_number="31")
    rw.worker._capture_once()

    lock = states[-1]["capture_lock"]
    assert states[-1]["process_state"] == "paused"
    assert lock is not None

    rw.worker.resume_capture("job", lock["id"])
    rw.worker._capture_once()
    rw.worker._capture_once()
    rw.clock.now += 3.0
    rw.worker._capture_once()
    assert len(rw.client.frames) == 3
    assert rw.client.frames[-1]["practice_view"] == "selection"
    assert states[-1]["capture_lock"] is None

    # Acknowledging the first warning cannot authorize the same disputed identity.
    rw.client.complete(2, status="OK", ndg="200", practice_number="31")
    rw.worker._capture_once()

    assert states[-1]["process_state"] == "paused"
    assert states[-1]["capture_lock"]["id"] != lock["id"]
    assert not [alert for alert in rw.alerts if alert[0] == "practice_conflict"]


def test_missing_configured_monitor_grabs_no_other_monitor(
    resilient_worker: SimpleNamespace,
) -> None:
    rw = resilient_worker
    rw.worker.config.monitor_index = 2

    for _ in range(3):
        rw.clock.now += 3.0
        rw.worker._capture_once()

    assert [cam.grabbed for cam in rw.cameras if cam.grabbed] == []
    assert rw.client.frames == []


def test_missing_configured_monitor_raises_one_alert_and_pauses_capture(
    resilient_worker: SimpleNamespace,
) -> None:
    rw = resilient_worker
    rw.worker.config.monitor_index = 2
    states: list[dict[str, Any]] = []
    rw.worker.navigation_changed.connect(lambda _job, state: states.append(state))

    for _ in range(3):
        rw.worker._capture_once()

    [alert] = [a for a in rw.alerts if a[0] == "monitor_missing"]
    assert alert[1] == "warning" and "2" in alert[3]
    assert states[-1]["process_state"] == "paused"
    assert rw.health[-1][0] == "waiting_screen"


def test_monitor_missing_during_a_verified_practice_locks_the_capture(
    resilient_worker: SimpleNamespace,
) -> None:
    rw = resilient_worker
    rw.client.tracks_practice_selection = True
    rw.worker._tracks_selection = True
    rw.worker._load_registry()
    rw.router.page = "screen 5"
    rw.worker._attach_job("job")
    states: list[dict[str, Any]] = []
    rw.worker.navigation_changed.connect(lambda _job, state: states.append(state))
    rw.worker._capture_once()
    rw.clock.now += 3.0
    rw.worker._capture_once()
    rw.client.complete(0, status="OK", ndg="100", practice_number="31")
    rw.worker._capture_once()
    assert states[-1]["screen_practice_number"] == "31"

    rw.worker.config.monitor_index = 2
    rw.worker._capture_once()

    assert states[-1]["capture_lock"] is not None


def test_capture_resumes_on_the_configured_monitor_when_it_returns(
    resilient_worker: SimpleNamespace, monkeypatch: pytest.MonkeyPatch,
) -> None:
    rw = resilient_worker
    rw.worker.config.monitor_index = 2
    rw.worker._capture_once()
    second = {"left": 400, "top": 0, "width": 400, "height": 300}
    grabbed: list[dict[str, int]] = []
    for cam in rw.cameras:
        cam.monitors = [{}, cam.monitors[1], second]
        cam.grabbed.clear()
        grabbed = cam.grabbed
    reconnected = FakeCamera()
    reconnected.monitors = [{}, reconnected.monitors[1], second]
    monkeypatch.setattr(rw.worker, "_create_mss_context", lambda: reconnected)

    rw.worker._capture_once()

    assert grabbed + reconnected.grabbed == [second]
    assert rw.health[-1][0] == "ok"


# ============================================================
# CaptureTab: BPER-only GUI & Watchdog auto-restart
# ============================================================


def test_capture_tab_has_no_mode_selector_in_gui(
    qapp: QtWidgets.QApplication, tmp_path: Path,
) -> None:
    client = lec.LocalExtractionClient(pipeline=ScriptedPipeline())
    tab = CaptureTab(config=AgentConfig(config_path=tmp_path / "config.ini"), api_client=client)
    try:
        assert not hasattr(tab, "mode_combo")
        labels = [lbl.text() for lbl in tab.settings_card.findChildren(QtWidgets.QLabel)]
        assert not any("modalità" in text.lower() for text in labels)
    finally:
        client.shutdown()


class CrashingWorker(QtCore.QObject):
    """Simulates a capture worker that exits unexpectedly without stop() being called."""

    tick = QtCore.pyqtSignal(str)
    error = QtCore.pyqtSignal(Exception)
    llm_debug = QtCore.pyqtSignal(str)
    navigation_changed = QtCore.pyqtSignal(str, dict)
    alert = QtCore.pyqtSignal(str, str, str, str)
    health_changed = QtCore.pyqtSignal(str, str)
    finished = QtCore.pyqtSignal()

    instances: list[CrashingWorker] = []

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(kwargs.get("parent"))
        self.unexpected_exit = False
        self.stopped = False
        self.instances.append(self)

    def start_capture(self) -> None:
        pass

    def crash(self) -> None:
        self.unexpected_exit = True
        self.finished.emit()

    def stop(self) -> None:
        self.stopped = True
        self.unexpected_exit = False
        self.finished.emit()

    def wait(self, _ms: int) -> bool:
        return True


def test_capture_tab_watchdog_restarts_unexpected_exit_and_alerts_critical_after_limit(
    qapp: QtWidgets.QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    CrashingWorker.instances.clear()
    monkeypatch.setattr(capture_tab_module, "BPERCaptureWorker", CrashingWorker)
    monkeypatch.setattr(CaptureTab, "WATCHDOG_BACKOFF_MS", (10, 10, 10))
    monkeypatch.setattr(CaptureTab, "MAX_WATCHDOG_RESTARTS", 2)

    client = lec.LocalExtractionClient(pipeline=ScriptedPipeline())
    cfg = AgentConfig(config_path=tmp_path / "config.ini")
    cfg.show_capture_border = False
    tab = CaptureTab(config=cfg, api_client=client)
    alerts: list[Any] = []
    tab.alert_raised.connect(alerts.append)
    try:
        tab.start_capture()
        assert len(CrashingWorker.instances) == 1

        # Crash 1 -> watchdog auto-restarts
        CrashingWorker.instances[-1].crash()
        QTest.qWait(50)
        assert len(CrashingWorker.instances) == 2
        assert any(a.code == "worker_restarting" and a.severity.value == "warning" for a in alerts)

        # Crash 2 -> watchdog auto-restarts
        CrashingWorker.instances[-1].crash()
        QTest.qWait(50)
        assert len(CrashingWorker.instances) == 3

        # Crash 3 -> limit exhausted -> critical alert, no further restart
        CrashingWorker.instances[-1].crash()
        QTest.qWait(50)
        assert len(CrashingWorker.instances) == 3
        assert any(a.code == "worker_stopped" and a.severity.value == "critical" for a in alerts)
        assert not tab.is_running()
    finally:
        tab.stop_capture()
        client.shutdown()


def test_capture_tab_watchdog_allows_cancel_during_countdown_and_resets_after_healthy_uptime(
    qapp: QtWidgets.QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    CrashingWorker.instances.clear()
    monkeypatch.setattr(capture_tab_module, "BPERCaptureWorker", CrashingWorker)
    monkeypatch.setattr(CaptureTab, "WATCHDOG_BACKOFF_MS", (500, 500, 500))
    monkeypatch.setattr(CaptureTab, "WATCHDOG_HEALTHY_RESET_MS", 30)
    monkeypatch.setattr(CaptureTab, "MAX_WATCHDOG_RESTARTS", 1)

    client = lec.LocalExtractionClient(pipeline=ScriptedPipeline())
    cfg = AgentConfig(config_path=tmp_path / "config.ini")
    cfg.show_capture_border = False
    tab = CaptureTab(config=cfg, api_client=client)
    try:
        tab.start_capture()
        CrashingWorker.instances[-1].crash()
        assert tab.is_running()  # watchdog timer armed: operator can still cancel
        tab.stop_capture()
        assert not tab.is_running()
        QTest.qWait(60)
        assert len(CrashingWorker.instances) == 1

        # Healthy uptime resets restart counter so a later crash can recover again.
        tab._watchdog_restarts = 1
        tab.start_capture(from_watchdog=True)
        QTest.qWait(60)
        assert tab._watchdog_restarts == 0
    finally:
        tab.stop_capture()
        client.shutdown()
