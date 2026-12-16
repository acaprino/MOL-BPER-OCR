"""Capture acknowledgement and manual commands across the real worker loop."""

from __future__ import annotations

import json
import os
import threading
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import Mock

import pytest
from PIL import Image, ImageDraw
from PyQt6 import QtCore

from header_signature import header_signature, same_practice, signature_from_string
from llm_router import RouterResult
from page_registry import PageDef, PageRegistry
from workers.capture.bper_capture_worker import BPERCaptureWorker


class CaptureClient(QtCore.QObject):
    result_ready = QtCore.pyqtSignal(str, dict)

    def __init__(self) -> None:
        super().__init__()
        self.frames: list[dict[str, Any]] = []
        self.results: dict[tuple[str, int], dict] = {}
        self.reject = False
        self.submitted = threading.Event()

    def ingest_frame(self, **kwargs: Any) -> int:
        if self.reject:
            raise RuntimeError("queue closed")
        sequence = sum(frame["job_id"] == kwargs["job_id"] for frame in self.frames)
        self.frames.append(kwargs)
        self.submitted.set()
        return sequence

    def complete(
        self, sequence: int, status: str = "OK", job: str = "job", ndg: str | None = None, page: str | None = None,
    ) -> None:
        # `page` is the view the reader resolved from the text (ADR 0050); without it the submitted view is kept.
        frames = [frame for frame in self.frames if frame["job_id"] == job]
        result = {
            "_capture_sequence": sequence, "_status": status,
            "_page_type": page or frames[sequence]["page_type"], "fields": {"ndg": {"value": ndg}},
        }
        self.results[job, sequence] = result
        self.result_ready.emit(job, result)

    def get_results(self, job: str) -> list[dict]:
        published = []
        while (job, len(published)) in self.results:
            published.append(self.results[job, len(published)])
        return published

    def results_since(self, job: str, start: int) -> list[dict]:
        return self.get_results(job)[start:]


class PracticeCaptureClient(CaptureClient):
    tracks_practice_selection = True


class RecoverableCaptureClient(CaptureClient):
    def __init__(self) -> None:
        super().__init__()
        self.decisions: list[dict] = []

    def record_navigation_decision(self, job: str, ndg: str, page: str, action: str, sequence: int) -> None:
        self.decisions.append(dict(job=job, ndg=ndg, page=page, action=action, sequence=sequence))

    def navigation_decisions(self, job: str) -> list[dict]:
        return [item for item in self.decisions if item["job"] == job]

    def last_accepted_sequence(self, job: str) -> int:
        return sum(frame["job_id"] == job for frame in self.frames) - 1


class Camera:
    def __init__(self) -> None:
        self.image = Image.new("RGB", (400, 300), "white")
        self.image.paste((20, 40, 80), (0, 0, 400, 30))
        self.monitors = [{}, {"left": 0, "top": 0, "width": 400, "height": 300}]
        self.grab_threads: list[int] = []
        self.close_threads: list[int] = []
        self.entered = threading.Event()
        self.release = threading.Event()
        self.block = False

    def grab(self, _monitor: dict[str, int]) -> SimpleNamespace:
        self.grab_threads.append(threading.get_ident())
        self.entered.set()
        if self.block:
            assert self.release.wait(5), "camera was not released"
        return SimpleNamespace(size=self.image.size, rgb=self.image.tobytes())

    def close(self) -> None:
        self.close_threads.append(threading.get_ident())


class Router:
    def __init__(self) -> None:
        self.page = "Pagina A"
        self.fields: dict[str, Any] = {}
        self.calls = 0

    def route(self, _img: Image.Image) -> RouterResult:
        self.calls += 1
        return RouterResult(self.page, 0.99, self.fields)


@pytest.fixture
def app() -> QtCore.QCoreApplication:
    return QtCore.QCoreApplication.instance() or QtCore.QCoreApplication([])


@pytest.fixture
def capture(app: QtCore.QCoreApplication, monkeypatch: pytest.MonkeyPatch, request: pytest.FixtureRequest) -> SimpleNamespace:
    config = SimpleNamespace(
        fps=100, monitor_index=1, window_title_contains="PEF",
        image_scale=None, unsharp_amount=0.8, unsharp_radius=1.2,
        unsharp_threshold=2, router_mode="ml", dedup_threshold=3,
        route_retry_seconds=1.0, show_llm_debug_tab=False,
    )
    client, camera, router = getattr(request, "param", CaptureClient)(), Camera(), Router()
    # The synthetic camera has its own desktop, independent of the operator's focus.
    monkeypatch.setattr("workers.capture.bper_capture_worker.capture_window", lambda monitor: None)
    monkeypatch.setattr("workers.capture.bper_capture_worker.find_window_rect", lambda title: (0, 0, *camera.image.size))
    worker = BPERCaptureWorker(config, lambda: "job", api_client=client)
    worker._mss_ctx = camera
    worker.router = router
    worker.registry = PageRegistry([
        PageDef("Pagina A", 1, None, "a"), PageDef("Pagina B", 2, None, "b"),
    ], None)
    worker._router_ready = True
    clock = SimpleNamespace(now=1000.0)
    monkeypatch.setattr("workers.capture.bper_capture_worker.time.time", lambda: clock.now)
    return SimpleNamespace(worker=worker, client=client, camera=camera, router=router, clock=clock)


def acquire(capture: SimpleNamespace) -> None:
    capture.worker._capture_once()
    capture.clock.now += 3
    capture.worker._capture_once()


def frame_by_the_window_in_front(capture: SimpleNamespace) -> None:
    """The shipped filter (config.ini) names no title: the window in front frames the capture, whatever its title.

    Under the fixture's "PEF" filter a window titled otherwise frames nothing, and an unframed frame is
    never routed (ADR 0050).
    """
    capture.worker.config.window_title_contains = ""


def test_queued_page_is_not_reported_as_completed(capture: SimpleNamespace) -> None:
    acquire(capture)
    assert len(capture.client.frames) == 1
    assert "Pagina A" not in capture.worker.captured_page_types


def test_stationary_page_is_not_rerouted_after_completion(capture: SimpleNamespace) -> None:
    acquire(capture)
    capture.client.complete(0)
    for _ in range(4):
        capture.clock.now += 3
        capture.worker._capture_once()
    assert len(capture.client.frames) == 1
    assert capture.router.calls == 1
    assert "Pagina A" in capture.worker.captured_page_types


def test_failed_extraction_rearms_the_stationary_page(capture: SimpleNamespace) -> None:
    acquire(capture)
    capture.client.complete(0, "ERROR")
    capture.worker._capture_once()
    assert len(capture.client.frames) == 1
    capture.clock.now += 3
    capture.worker._capture_once()
    assert len(capture.client.frames) == 2


def test_rejected_enqueue_does_not_consume_the_page(capture: SimpleNamespace) -> None:
    capture.client.reject = True
    acquire(capture)
    assert not capture.worker.captured_page_types
    capture.client.reject = False
    acquire(capture)
    assert len(capture.client.frames) == 1


def test_small_identity_change_on_the_same_page_can_be_acquired(capture: SimpleNamespace) -> None:
    acquire(capture)
    capture.client.complete(0)
    capture.worker._capture_once()
    # A tiny change can stay below the global pHash threshold.
    ImageDraw.Draw(capture.camera.image).text((80, 45), "NDG 222", fill="black")
    acquire(capture)
    assert len(capture.client.frames) == 2


def test_returning_to_a_page_is_a_new_visit(capture: SimpleNamespace) -> None:
    acquire(capture)
    capture.client.complete(0)
    capture.router.page = "Pagina B"
    original = capture.camera.image.copy()
    capture.camera.image.paste("gray", (30, 80, 300, 180))
    acquire(capture)
    capture.client.complete(1)
    capture.router.page = "Pagina A"
    capture.camera.image = original
    acquire(capture)
    assert [f["page_type"] for f in capture.client.frames] == ["Pagina A", "Pagina B", "Pagina A"]


class CountingCaptureClient(CaptureClient):
    """Counts the published results the worker reads back from the client."""

    def __init__(self) -> None:
        super().__init__()
        self.read = 0

    def get_results(self, job: str) -> list[dict]:
        published = super().get_results(job)
        self.read += len(published)
        return published

    def results_since(self, job: str, start: int) -> list[dict]:
        published = CaptureClient.get_results(self, job)[start:]
        self.read += len(published)
        return published


@pytest.mark.parametrize("capture", [CountingCaptureClient], indirect=True)
def test_each_completion_reads_only_the_results_navigation_has_not_seen(capture: SimpleNamespace) -> None:
    original = capture.camera.image.copy()
    for sequence in range(8):
        capture.router.page = "Pagina B" if sequence % 2 else "Pagina A"
        capture.camera.image = original.copy()
        capture.camera.image.paste((sequence * 30, 90, 90), (30, 80, 300, 180))
        acquire(capture)
        capture.client.complete(sequence)
        capture.worker._capture_once()

    assert len(capture.client.frames) == 8
    assert capture.worker.captured_page_types == {"Pagina A", "Pagina B"}
    assert capture.client.read == 8


def test_old_failure_does_not_release_the_current_pending_visit(capture: SimpleNamespace) -> None:
    acquire(capture)
    capture.router.page = "Pagina B"
    capture.camera.image.paste("gray", (30, 80, 300, 180))
    acquire(capture)
    capture.client.complete(0, "ERROR")
    acquire(capture)
    assert [f["page_type"] for f in capture.client.frames] == ["Pagina A", "Pagina B"]


def test_uncertain_anchor_does_not_trigger_endless_recapture(capture: SimpleNamespace) -> None:
    acquire(capture)
    capture.client.complete(0, "ANCHOR_UNCERTAIN")
    acquire(capture)
    assert len(capture.client.frames) == 1
    assert "Pagina A" in capture.worker.captured_page_types


def test_manual_request_waits_for_the_capture_thread(capture: SimpleNamespace) -> None:
    capture.camera.block = True
    capture.worker.start()
    try:
        assert capture.camera.entered.wait(2)
        capture.worker.force_capture("Pagina B")
        assert not capture.client.frames
        capture.camera.release.set()
        assert capture.client.submitted.wait(2)
    finally:
        capture.worker.stop()
        capture.camera.release.set()
        assert capture.worker.wait(3000)
    assert capture.client.frames[0]["page_type"] == "Pagina B"
    assert len(set(capture.camera.grab_threads)) == 1
    assert threading.get_ident() not in capture.camera.grab_threads
    assert capture.camera.close_threads == [capture.camera.grab_threads[0]]


def test_stop_discards_queued_manual_requests(capture: SimpleNamespace) -> None:
    capture.worker.force_capture("Pagina A")
    capture.worker.stop()
    capture.worker.run()
    assert not capture.camera.grab_threads
    assert not capture.client.frames


def test_manual_request_during_pending_extraction_is_coalesced(capture: SimpleNamespace) -> None:
    acquire(capture)
    capture.worker.force_capture("Pagina A")
    capture.worker._capture_once()
    assert len(capture.client.frames) == 1


def test_manual_request_after_success_can_capture_again(capture: SimpleNamespace) -> None:
    acquire(capture)
    capture.client.complete(0)
    capture.worker._capture_once()
    capture.worker.force_capture("Pagina A")
    capture.worker._capture_once()
    assert len(capture.client.frames) == 2


def test_first_manual_capture_retries_the_operator_page_after_error(capture: SimpleNamespace) -> None:
    capture.worker.force_capture("Pagina B")
    capture.worker._capture_once()
    capture.client.complete(0, "ERROR")
    capture.worker._capture_once()
    assert len(capture.client.frames) == 1
    capture.clock.now += 3
    capture.worker._capture_once()
    assert [frame["page_type"] for frame in capture.client.frames] == ["Pagina B", "Pagina B"]


def test_manual_retry_does_not_reuse_automatic_route_metadata(capture: SimpleNamespace) -> None:
    capture.router.fields = {"ndg": "111"}
    acquire(capture)
    capture.client.complete(0)
    capture.worker._capture_once()
    capture.worker.force_capture("Pagina B")
    capture.worker._capture_once()
    capture.client.complete(1, "ERROR")
    acquire(capture)
    assert len(capture.client.frames) == 3
    retry = capture.client.frames[-1]
    assert (retry["page_type"], retry["confidence"], retry["fields_json"]) == ("Pagina B", 0.0, "{}")


@pytest.fixture
def guided(capture: SimpleNamespace) -> SimpleNamespace:
    capture.worker._load_registry()
    capture.names = {page.order: page.name for page in capture.worker.registry.pages}
    capture.events = []
    capture.worker.navigation_changed.connect(lambda job, state: capture.events.append((job, state)))
    capture.step = 0
    return capture


def visit(capture: SimpleNamespace, screen: int) -> None:
    capture.router.page = f"screen {screen}"
    capture.step += 1
    capture.camera.image.paste((capture.step, 20, 90), (30, 40, 180, 110))
    acquire(capture)


def finish(capture: SimpleNamespace, sequence: int, ndg: str | None = None, page: str | None = None) -> dict:
    capture.client.complete(sequence, ndg=ndg, page=page)
    capture.worker._capture_once()
    return capture.events[-1][1]


def verify_practice(
    capture: SimpleNamespace,
    sequence: int,
    *,
    number: str = "31",
    ndg: str = "100",
    owner: str | None = None,
) -> dict:
    capture_frame = capture.client.frames[sequence]
    view = capture_frame["practice_view"]
    context = max(index for index, frame in enumerate(capture.client.frames[:sequence + 1])
                  if frame["practice_view"] != "detail")
    result = {
        "_capture_sequence": sequence,
        "_capture_context": context,
        "_practice_view": view,
        "_page_type": capture_frame["page_type"],
        "_status": "OK",
        "_practice_number": number,
        "_practice_number_source": "elenco" if view == "list" else "dettaglio",
        "fields": {"ndg": {"value": ndg}},
    }
    if owner is not None:
        result["_capture_practice"] = owner
    capture.client.results["job", sequence] = result
    capture.client.result_ready.emit("job", result)
    capture.worker._capture_once()
    return capture.events[-1][1]


def resume_locked_capture(capture: SimpleNamespace) -> None:
    job, paused = capture.events[-1]
    assert paused["process_state"] == "paused"
    capture.worker.resume_capture(job, paused["capture_lock"]["id"])
    acquire(capture)
    acquire(capture)


@pytest.mark.parametrize("capture", [PracticeCaptureClient], indirect=True)
def test_jump_locks_before_acquisition_until_acknowledged_and_reverified(guided: SimpleNamespace) -> None:
    visit(guided, 4)
    assert verify_practice(guided, 0)["screen_practice_number"] == "31"

    visit(guided, 9)

    job, paused = guided.events[-1]
    lock = paused["capture_lock"]
    assert paused["process_state"] == "paused"
    assert paused["screen_practice_number"] is None
    assert lock["title"] == "Salto nel flusso"
    assert guided.names[5] in lock["message"]
    assert len(guided.client.frames) == 1
    grabs = len(guided.camera.grab_threads)

    guided.worker.force_capture(guided.names[9])
    guided.worker.resume_capture(job, lock["id"] + 1)
    guided.worker.resume_capture("other-job", lock["id"])
    acquire(guided)

    assert guided.events[-1][1]["capture_lock"] == lock
    assert len(guided.camera.grab_threads) == grabs
    assert len(guided.client.frames) == 1

    guided.worker.resume_capture(job, lock["id"])
    acquire(guided)
    acquire(guided)

    assert guided.events[-1][1]["capture_lock"] is None
    assert guided.events[-1][1]["screen_practice_number"] is None
    assert [frame["practice_view"] for frame in guided.client.frames] == ["selection", "selection"]
    assert verify_practice(guided, 1, number="42")["screen_practice_number"] == "42"


@pytest.mark.parametrize("capture", [PracticeCaptureClient], indirect=True)
def test_resuming_waits_for_the_fresh_identity_result_before_acquiring_a_second_frame(
    guided: SimpleNamespace,
) -> None:
    visit(guided, 4)
    verify_practice(guided, 0)
    visit(guided, 9)
    resume_locked_capture(guided)
    assert [frame["practice_view"] for frame in guided.client.frames] == ["selection", "selection"]

    visit(guided, 5)
    guided.worker.force_capture(guided.names[5])
    acquire(guided)

    assert [frame["page_type"] for frame in guided.client.frames] == [guided.names[4], guided.names[9]]
    assert guided.events[-1][1]["screen_practice_number"] is None


@pytest.mark.parametrize("capture", [PracticeCaptureClient], indirect=True)
def test_manual_capture_cannot_bypass_a_workflow_jump(guided: SimpleNamespace) -> None:
    visit(guided, 4)
    verify_practice(guided, 0)

    guided.worker.force_capture(guided.names[9])
    guided.worker._capture_once()

    assert guided.events[-1][1]["capture_lock"]["title"] == "Salto nel flusso"
    assert [frame["page_type"] for frame in guided.client.frames] == [guided.names[4]]


@pytest.mark.parametrize("capture", [PracticeCaptureClient], indirect=True)
def test_jump_still_locks_when_the_previous_read_lacks_a_number(guided: SimpleNamespace) -> None:
    visit(guided, 4)
    verify_practice(guided, 0)
    visit(guided, 5)
    result = {
        "_capture_sequence": 1, "_capture_context": 0, "_capture_practice": "31",
        "_practice_view": "detail", "_page_type": guided.names[5], "_status": "OK", "fields": {},
    }
    guided.client.results["job", 1] = result
    guided.client.result_ready.emit("job", result)
    guided.worker._capture_once()

    visit(guided, 9)

    assert guided.events[-1][1]["capture_lock"]["title"] == "Salto nel flusso"
    assert [frame["page_type"] for frame in guided.client.frames] == [guided.names[4], guided.names[5]]


@pytest.mark.parametrize("capture", [PracticeCaptureClient], indirect=True)
def test_stable_view_outside_workflow_locks_a_verified_practice(
    guided: SimpleNamespace, monkeypatch: pytest.MonkeyPatch,
) -> None:
    visit(guided, 4)
    assert verify_practice(guided, 0)["screen_practice_number"] == "31"
    monkeypatch.setattr(guided.router, "route",
                        lambda _image: RouterResult(None, 0.6, {}, reason="SCARTO-fuori-processo"))
    guided.camera.image.paste("pink", (30, 40, 180, 110))

    acquire(guided)

    state = guided.events[-1][1]
    assert state["process_state"] == "paused"
    assert state["capture_lock"]["title"] == "Vista imprevista"
    assert [frame["page_type"] for frame in guided.client.frames] == [guided.names[4]]


@pytest.mark.parametrize("capture", [PracticeCaptureClient], indirect=True)
def test_another_window_locks_during_a_verified_practice(guided: SimpleNamespace, foreground: list) -> None:
    from frame_normalize import CaptureWindow

    visit(guided, 4)
    assert verify_practice(guided, 0)["screen_practice_number"] == "31"
    foreground[0] = CaptureWindow(18, OTHER_PROCESS, BROWSER[0], (0, 0, 400, 300), BROWSER[1])

    acquire(guided)

    state = guided.events[-1][1]
    assert state["process_state"] == "paused"
    assert state["capture_lock"] is not None
    assert [frame["page_type"] for frame in guided.client.frames] == [guided.names[4]]


@pytest.mark.parametrize("capture", [PracticeCaptureClient], indirect=True)
def test_backtracking_does_not_lock_a_verified_practice(guided: SimpleNamespace) -> None:
    visit(guided, 4)
    verify_practice(guided, 0)
    visit(guided, 5)
    verify_practice(guided, 1)

    visit(guided, 4)

    assert guided.events[-1][1]["capture_lock"] is None
    assert [frame["page_type"] for frame in guided.client.frames] == [
        guided.names[4], guided.names[5], guided.names[4],
    ]


@pytest.mark.parametrize("capture", [PracticeCaptureClient], indirect=True)
def test_same_number_with_a_different_ndg_locks_the_active_capture(guided: SimpleNamespace) -> None:
    visit(guided, 4)
    assert verify_practice(guided, 0)["screen_practice_number"] == "31"
    visit(guided, 5)

    state = verify_practice(guided, 1, ndg="200")

    assert state["process_state"] == "paused"
    assert state["capture_lock"] is not None
    assert state["screen_practice_number"] is None


@pytest.mark.parametrize("capture", [PracticeCaptureClient], indirect=True)
def test_delayed_owner_conflict_locks_after_pixels_change_in_the_same_context(guided: SimpleNamespace) -> None:
    visit(guided, 4)
    assert verify_practice(guided, 0)["screen_practice_number"] == "31"
    visit(guided, 5)
    assert guided.client.frames[1]["practice_view"] == "detail"

    guided.camera.image.paste("pink", (30, 40, 180, 110))
    guided.worker._capture_once()
    assert len(guided.client.frames) == 2
    assert guided.events[-1][1]["status"] == "observed"

    state = verify_practice(guided, 1, number="42", ndg="200", owner="31")

    assert state["process_state"] == "paused"
    assert state["capture_lock"] is not None
    assert state["screen_practice_number"] is None
    assert len(guided.client.frames) == 2


@pytest.mark.parametrize("capture", [PracticeCaptureClient], indirect=True)
def test_new_number_after_list_requires_one_acknowledgement(guided: SimpleNamespace) -> None:
    visit(guided, 4)
    assert verify_practice(guided, 0)["screen_practice_number"] == "31"
    visit(guided, 1)
    assert verify_practice(guided, 1, number="42", ndg="200")["capture_lock"] is None
    visit(guided, 5)
    assert guided.client.frames[2]["practice_view"] == "selection"

    state = verify_practice(guided, 2, number="42", ndg="200")

    assert state["capture_lock"] is not None
    assert state["screen_practice_number"] is None
    resume_locked_capture(guided)
    assert guided.client.frames[3]["practice_view"] == "selection"
    confirmed = verify_practice(guided, 3, number="42", ndg="200")
    assert confirmed["capture_lock"] is None
    assert confirmed["screen_practice_number"] == "42"


@pytest.mark.parametrize("capture", [PracticeCaptureClient], indirect=True)
def test_search_observed_between_details_starts_a_selection_even_before_a_list_capture(
    guided: SimpleNamespace,
) -> None:
    visit(guided, 5)
    visit(guided, 9)
    guided.router.page = "screen 1"
    guided.camera.image.paste("pink", (30, 40, 180, 110))
    guided.worker._capture_once()  # The operator opens the result before the list stabilizes.
    visit(guided, 4)
    visit(guided, 6)
    assert [f["practice_view"] for f in guided.client.frames] == ["selection", "detail", "selection", "detail"]


def test_guidance_follows_a_backwards_jump_to_the_current_content_tab(guided: SimpleNamespace) -> None:
    visit(guided, 9)
    state = finish(guided, 0, "100")
    assert state["next_page"] == guided.names[5]
    assert not state.get("action")
    visit(guided, 5)
    state = finish(guided, 1, "100")
    assert state["current_page"] == guided.names[5]
    assert state["next_page"] == guided.names[6]
    assert not state.get("action")


def test_guidance_marks_unacquired_views_before_the_first_verified_visit(guided: SimpleNamespace) -> None:
    visit(guided, 4)
    state = finish(guided, 0, "100")
    assert state["current_step"] == "screen 4"
    assert state["workflow_status"] == "active"
    assert state["active_application_id"] == "bper-pef"
    assert state["skipped"] == [guided.names[1], guided.names[2], guided.names[3]]
    assert guided.names[2] in state["missing"]
    assert guided.names[3] in state["optional"]


def test_forward_jump_notifies_before_ocr_finishes(guided: SimpleNamespace) -> None:
    alerts: list[tuple[str, str, str, str]] = []
    guided.worker.alert.connect(lambda *args: alerts.append(args))
    visit(guided, 4)
    finish(guided, 0, "100")

    visit(guided, 9)

    assert (guided.events[-1][1]["status"], len(guided.client.get_results("job"))) == ("pending", 1)
    [alert] = [alert for alert in alerts if alert[0] == "workflow_jump"]
    assert guided.names[5] in alert[3]


def test_stable_view_outside_the_workflow_notifies_during_a_practice(guided: SimpleNamespace) -> None:
    alerts: list[tuple[str, str, str, str]] = []
    guided.worker.alert.connect(lambda *args: alerts.append(args))
    registry = guided.worker.registry
    extra = PageDef("Pagina esterna al flusso", 10, "screen 10", "extra")
    guided.worker.registry = PageRegistry([*registry.pages, extra], registry.catchall_name)
    visit(guided, 4)
    finish(guided, 0, "100")

    visit(guided, 10)

    [alert] = [alert for alert in alerts if alert[0] == "workflow_unexpected"]
    assert extra.name in alert[3]


def test_stable_outside_process_rejection_is_notified_without_enqueuing(
    guided: SimpleNamespace, monkeypatch: pytest.MonkeyPatch,
) -> None:
    alerts: list[tuple[str, str, str, str]] = []
    guided.worker.alert.connect(lambda *args: alerts.append(args))
    visit(guided, 4)
    finish(guided, 0, "100")
    monkeypatch.setattr(guided.router, "route", lambda _image: RouterResult(None, 0.6, {}, reason="SCARTO-fuori-processo"))
    guided.camera.image.paste("pink", (30, 40, 180, 110))

    acquire(guided)

    assert len(guided.client.frames) == 1
    assert [alert[0] for alert in alerts] == ["workflow_unexpected"]


@pytest.mark.parametrize("capture", [PracticeCaptureClient], indirect=True)
def test_context_conflict_holds_fullscreen_lock_without_an_additional_toast(guided: SimpleNamespace) -> None:
    alerts: list[tuple[str, str, str, str]] = []
    guided.worker.alert.connect(lambda *args: alerts.append(args))
    visit(guided, 4)
    result = {
        "_capture_sequence": 0, "_capture_context": 0, "_practice_view": "selection",
        "_page_type": guided.names[4], "_status": "OK", "_practice_context_conflict": True, "fields": {},
    }
    guided.client.results["job", 0] = result
    guided.client.result_ready.emit("job", result)

    acquire(guided)
    acquire(guided)

    assert len(guided.client.frames) == 1
    assert guided.events[-1][1]["capture_lock"] is not None
    assert not alerts


def test_revisiting_a_completed_page_does_not_notify_a_jump(guided: SimpleNamespace) -> None:
    alerts: list[tuple[str, str, str, str]] = []
    guided.worker.alert.connect(lambda *args: alerts.append(args))
    visit(guided, 4)
    finish(guided, 0, "100")
    visit(guided, 5)
    finish(guided, 1, "100")

    visit(guided, 4)

    assert not [alert for alert in alerts if alert[0] == "workflow_jump"]


@pytest.mark.parametrize("capture", [PracticeCaptureClient], indirect=True)
@pytest.mark.parametrize("new_source", [(18, 2, "VDI 1"), (17, 2, "VDI 2")])
def test_switching_windows_rechecks_identical_pixels_before_a_late_completion(
    guided: SimpleNamespace, monkeypatch: pytest.MonkeyPatch, new_source: tuple,
) -> None:
    from frame_normalize import CaptureWindow
    frame_by_the_window_in_front(guided)
    source = [CaptureWindow(17, 2, "VDI 1", (0, 0, 400, 300))]
    monkeypatch.setattr("workers.capture.bper_capture_worker.capture_window", lambda monitor: source[0])
    visit(guided, 5)
    source[0] = CaptureWindow(*new_source, (0, 0, 400, 300))
    guided.worker._capture_once()
    assert guided.events[-1][1]["context_changed"]
    state = finish(guided, 0, "100")
    assert state["coverage_ndg"] is None and state["captured"] == []
    acquire(guided)
    assert [f["practice_view"] for f in guided.client.frames] == ["selection", "selection"]


@pytest.mark.parametrize("capture", [PracticeCaptureClient], indirect=True)
def test_switch_during_pixel_grab_discards_the_mixed_frame(
    guided: SimpleNamespace, monkeypatch: pytest.MonkeyPatch,
) -> None:
    from frame_normalize import CaptureWindow
    frame_by_the_window_in_front(guided)
    first = CaptureWindow(17, 2, "VDI 1", (0, 0, 400, 300))
    second = CaptureWindow(18, 2, "VDI 2", first.rect)
    source = iter([first, first, first, second])
    monkeypatch.setattr("workers.capture.bper_capture_worker.capture_window", lambda monitor: next(source, second))
    guided.router.page = "screen 5"
    acquire(guided)
    assert not guided.client.frames
    acquire(guided)
    assert [f["practice_view"] for f in guided.client.frames] == ["selection"]


@pytest.mark.parametrize("capture", [PracticeCaptureClient], indirect=True)
def test_capture_resumes_after_a_gap_even_on_the_same_page(
    guided: SimpleNamespace, monkeypatch: pytest.MonkeyPatch,
) -> None:
    clock = [100.0]
    monkeypatch.setattr("workers.capture.bper_capture_worker.monotonic", lambda: clock[0])
    visit(guided, 5)
    finish(guided, 0, "100")
    clock[0] += 120
    acquire(guided)
    assert [f["practice_view"] for f in guided.client.frames] == ["selection", "selection"]


@pytest.mark.parametrize("capture", [PracticeCaptureClient], indirect=True)
def test_a_slow_route_can_still_submit_the_verified_pixels_after_a_gap(
    guided: SimpleNamespace, monkeypatch: pytest.MonkeyPatch,
) -> None:
    clock = [100.0]
    monkeypatch.setattr("workers.capture.bper_capture_worker.monotonic", lambda: clock[0])
    guided.router.page = "screen 4"
    guided.worker._capture_once()
    clock[0] += 90
    guided.clock.now += 90
    guided.worker._capture_once()
    assert [f["practice_view"] for f in guided.client.frames] == ["selection"]


def test_late_note_from_another_vdi_cannot_follow_the_operator_back_to_the_first_file(
    guided: SimpleNamespace, monkeypatch: pytest.MonkeyPatch,
) -> None:
    from frame_normalize import CaptureWindow
    from local_extraction_client import LocalExtractionClient

    monkeypatch.setenv("EDGE_AGENT_MAX_JOBS", "2")
    frame_by_the_window_in_front(guided)
    release = threading.Event()
    complete = [threading.Event() for _ in range(4)]
    # A Gestione Fidi tooltip is captured as its page; the reader names it from its text (ADR 0050).
    numbers = {guided.names[4]: "31", guided.names[5]: "42"}
    views = {guided.names[5]: "screen 8"}

    class Reader:
        def extract_from_image(self, image: Image.Image, screen_id: str) -> dict:
            if screen_id == guided.names[9]:
                assert release.wait(10)
                return {"fields": {"note_della_richiesta": {"value": "Solo B"}}}
            return {"_practice_number": numbers[screen_id], "_practice_number_source": "dettaglio",
                    "fields": {"ndg": {"value": "100", "confidence": 1}}, "_fidi_view": views.get(screen_id)}

    client = LocalExtractionClient(pipeline=Reader())
    worker = BPERCaptureWorker(guided.worker.config, lambda: "job", api_client=client)
    worker._load_registry()
    worker._mss_ctx, worker.router, worker._router_ready = guided.camera, guided.router, True
    guided.worker = worker
    source = [CaptureWindow(17, 2, "VDI 1", (0, 0, 400, 300))]
    monkeypatch.setattr("workers.capture.bper_capture_worker.capture_window", lambda monitor: source[0])
    worker.navigation_changed.connect(lambda job, state: guided.events.append((job, state)))
    client.result_ready.connect(lambda job, row: complete[row["_capture_sequence"]].set(),
                                QtCore.Qt.ConnectionType.DirectConnection)
    try:
        visit(guided, 4)
        assert complete[0].wait(10)
        source[0] = CaptureWindow(18, 2, "VDI 2", source[0].rect)
        visit(guided, 8)
        resume_locked_capture(guided)
        assert complete[1].wait(10)
        visit(guided, 9)
        source[0] = CaptureWindow(17, 2, "VDI 1", source[0].rect)
        visit(guided, 4)
        resume_locked_capture(guided)
        assert complete[3].wait(10)
        release.set()
        assert complete[2].wait(10)
        worker._capture_once()
        state = guided.events[-1][1]
        assert (state["resumed_practice"], state["previous_practice"]) == ("31", "42")
        assert guided.names[9] in state["missing"]
        assert [(r.practice_number, r.fields["note_della_richiesta"]["value"])
                for r in client.get_practices("job")] == [("31", None), ("42", None)]
        assert next(r.state for r in client.queue_snapshot().rows if r.sequence == 2) == "unassigned"
    finally:
        release.set()
        client.shutdown()


def test_new_header_inside_the_same_vdi_reacquires_the_page_in_its_own_practice(
    guided: SimpleNamespace,
) -> None:
    from local_extraction_client import LocalExtractionClient

    complete = [threading.Event() for _ in range(3)]

    class Reader:
        def extract_from_image(self, image: Image.Image, screen_id: str) -> dict:
            number = "31" if screen_id == guided.names[4] else "42"
            fields = {"ndg": {"value": "100"}}
            if number == "42":
                fields["note_della_richiesta"] = {"value": "Solo B"}
                fields.update({key: {"value": value} for key, value in {
                    "n_fido": "1", "descrizione": "Mutuo", "importo_euro": "1000",
                }.items()})
            else:
                fields.update({key: {"value": value} for key, value in {
                    "ndg_1": "100", "denominazione_1": "Cliente sintetico", "ruolo_1": "Intestatario",
                }.items()})
            result = {"_practice_number": number, "_practice_number_source": "dettaglio", "fields": fields}
            if screen_id == guided.names[5]:
                result["_fidi_view"] = "screen 5"
            return result

    client = LocalExtractionClient(pipeline=Reader())
    worker = BPERCaptureWorker(guided.worker.config, lambda: "job", api_client=client)
    worker._load_registry()
    worker._mss_ctx, worker.router, worker._router_ready = guided.camera, guided.router, True
    guided.worker = worker
    worker.navigation_changed.connect(lambda job, state: guided.events.append((job, state)))
    client.result_ready.connect(lambda job, row: complete[row["_capture_sequence"]].set(),
                                QtCore.Qt.ConnectionType.DirectConnection)
    try:
        visit(guided, 4)
        assert complete[0].wait(8)
        visit(guided, 5)
        assert complete[1].wait(8)
        assert [(r.practice_number, r.fields["note_della_richiesta"]["value"])
                for r in client.get_practices("job")] == [("31", None)]
        worker._capture_once()
        assert guided.events[-1][1]["screen_practice_number"] is None
        resume_locked_capture(guided)
        assert complete[2].wait(8)
        assert [(r.practice_number, r.fields["note_della_richiesta"]["value"])
                for r in client.get_practices("job")] == [("31", None), ("42", "Solo B")]
        assert {row.sequence: row.state for row in client.queue_snapshot().rows} == {0: "done", 1: "conflict", 2: "done"}
    finally:
        client.shutdown()


def test_revisit_restores_only_that_practices_successful_pages(guided: SimpleNamespace) -> None:
    visit(guided, 1)
    finish(guided, 0, "001.000")
    visit(guided, 4)
    b = finish(guided, 1, "2000")
    assert b["captured"] == [guided.names[4]]
    visit(guided, 9)
    a = finish(guided, 2, "1000")
    assert a["practice_ndg"] == "1000"
    assert a["captured"] == [guided.names[1], guided.names[9]]
    assert guided.names[4] in a["missing"]


def test_late_results_attach_anonymous_views_using_capture_order(guided: SimpleNamespace) -> None:
    visit(guided, 1)
    finish(guided, 0, "100")
    visit(guided, 4)
    visit(guided, 9)
    early = finish(guided, 2)
    assert early["practice_ndg"] is None
    assert early["status"] == "pending"
    current = finish(guided, 1, "200")
    assert current["current_page"] == guided.names[9]
    assert current["practice_ndg"] == "200"
    assert current["identity_source"] == "preceding"
    assert current["captured"] == [guided.names[4], guided.names[9]]


def test_initial_anonymous_view_joins_the_first_identified_practice(guided: SimpleNamespace) -> None:
    visit(guided, 3)
    first = finish(guided, 0, page=guided.names[3])  # The reader names the Elenco view from its text (ADR 0065).
    assert first["practice_ndg"] is None
    assert first["captured"] == [guided.names[3]]
    visit(guided, 1)
    current = finish(guided, 1, "100")
    assert current["captured"] == [guided.names[1], guided.names[3]]


def test_a_new_visit_keeps_the_previous_checklist_explicitly_attributed(guided: SimpleNamespace) -> None:
    visit(guided, 1)
    finish(guided, 0, "100")
    visit(guided, 5)
    state = guided.events[-1][1]
    assert state["current_page"] == guided.names[5]
    assert state["status"] == "pending"
    assert state["practice_ndg"] is None and state["coverage_ndg"] == "100"
    assert state["captured"] == [guided.names[1]]
    assert state["next_page"] is None


def test_unknown_route_clears_the_current_page(guided: SimpleNamespace) -> None:
    visit(guided, 4)
    finish(guided, 0, "100")
    ticks = []
    guided.worker.tick.connect(ticks.append)
    guided.router.page = guided.worker.registry.catchall_name
    guided.camera.image.paste("pink", (45, 50, 100, 95))
    acquire(guided)
    state = guided.events[-1][1]
    assert state["status"] == "unrecognized" and state["current_page"] is None
    assert not any("Riconosciuta:" in line for line in ticks)
    assert len(guided.client.frames) == 1


def test_operator_can_update_the_last_identified_practice_from_an_unknown_screen(guided: SimpleNamespace) -> None:
    visit(guided, 5)
    finish(guided, 0, "100")
    visit(guided, 50)
    guided.worker.set_page_available("100", guided.names[8], False)
    guided.worker._capture_once()
    state = guided.events[-1][1]
    assert state["coverage_ndg"] == "100" and state["practice_ndg"] is None
    assert state["unavailable"] == [guided.names[8]]
    assert state["status"] == "unrecognized" and state["next_page"] is None


def test_changed_pixels_clear_current_identity_before_a_slow_route(
    guided: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    visit(guided, 5)
    finish(guided, 0, "100")
    before_answer = []

    def route(_image: Image.Image) -> RouterResult:
        before_answer.append(guided.events[-1][1])
        return RouterResult("screen 9", 0.95, {})

    monkeypatch.setattr(guided.router, "route", route)
    visit(guided, 9)
    state = before_answer[0]
    assert state["status"] == "recognizing" and state["current_page"] is None
    assert state["practice_ndg"] is None and state["coverage_ndg"] == "100"


def test_a_failed_manual_override_cannot_be_confirmed_by_the_older_capture(guided: SimpleNamespace) -> None:
    visit(guided, 1)
    guided.client.reject = True
    guided.worker.force_capture(guided.names[5])
    guided.worker._capture_once()
    assert guided.events[-1][1]["status"] == "error"
    state = finish(guided, 0, "100")
    assert state["status"] == "error" and state["current_page"] == guided.names[5]
    guided.client.reject = False
    acquire(guided)
    assert [f["page_type"] for f in guided.client.frames] == [guided.names[1], guided.names[5]]


def test_unavailable_tooltips_are_scoped_to_the_identified_practice(guided: SimpleNamespace) -> None:
    visit(guided, 5)
    state = finish(guided, 0, "100")
    tooltip = guided.names[8]
    assert tooltip in state["optional"] and tooltip not in state["missing"]
    guided.worker.set_page_available("100", tooltip, False)
    guided.worker._capture_once()
    state = guided.events[-1][1]
    assert state["unavailable"] == [tooltip] and tooltip not in state["optional"]
    visit(guided, 5)
    other = finish(guided, 1, "200")
    assert tooltip in other["optional"] and not other["unavailable"]
    visit(guided, 8)
    restored = finish(guided, 2, "100", page=tooltip)  # The reader names the tooltip from its text.
    assert tooltip in restored["captured"] and not restored["unavailable"]


# The views of Elenco Pratiche, and those of Gestione Fidi, are one page for the router; the reader names the view
# from its text (ADR 0050, 0065).


@pytest.mark.parametrize("screen", [5, 6, 7, 8])
def test_a_gestione_fidi_view_is_submitted_as_its_page_for_the_reader(guided: SimpleNamespace, screen: int) -> None:
    visit(guided, screen)

    [frame] = guided.client.frames
    assert (frame["page_type"], frame["page_no"], frame.get("view_from_text")) == (guided.names[5], 5, True)


@pytest.mark.parametrize("screen", [1, 2, 3])
def test_an_elenco_view_is_submitted_as_its_page_for_the_reader(guided: SimpleNamespace, screen: int) -> None:
    visit(guided, screen)

    [frame] = guided.client.frames
    assert (frame["page_type"], frame["page_no"], frame.get("view_from_text")) == (guided.names[1], 1, True)


@pytest.mark.parametrize("manual", [False, True])
def test_note_capture_retains_the_original_greyscale_before_enlargement(
    guided: SimpleNamespace, manual: bool,
) -> None:
    from image_ops import note_source

    if manual:
        guided.worker.force_capture(guided.names[9])
        guided.worker._capture_once()
    else:
        visit(guided, 9)

    [frame] = guided.client.frames
    source = note_source(frame["img"])
    assert source is not None and source.size == guided.camera.image.size
    assert frame["img"].width > source.width
    assert source.tobytes() == guided.camera.image.convert("L").tobytes()


@pytest.mark.parametrize("screen", [4, 9])
def test_every_automatic_capture_leaves_its_page_to_the_text(guided: SimpleNamespace, screen: int) -> None:
    """The router proposes the page of a capture; the reader's text names it (ADR 0066)."""
    visit(guided, screen)

    [frame] = guided.client.frames
    assert (frame["page_type"], frame.get("view_from_text")) == (guided.names[screen], True)


@pytest.mark.parametrize("screen", [4, 9])
def test_a_manual_shot_keeps_the_page_the_operator_chose(guided: SimpleNamespace, screen: int) -> None:
    guided.worker.force_capture(guided.names[screen])
    guided.worker._capture_once()

    [frame] = guided.client.frames
    assert (frame["page_type"], frame.get("view_from_text")) == (guided.names[screen], None)


@pytest.mark.parametrize("screen", [5, 8])
def test_a_manual_gestione_fidi_capture_keeps_the_chosen_view(guided: SimpleNamespace, screen: int) -> None:
    guided.worker.force_capture(guided.names[screen])
    guided.worker._capture_once()

    [frame] = guided.client.frames
    assert (frame["page_type"], frame.get("view_from_text")) == (guided.names[screen], None)


@pytest.mark.parametrize("screen", [1, 2, 3])
def test_a_manual_elenco_capture_keeps_the_chosen_view(guided: SimpleNamespace, screen: int) -> None:
    guided.worker.force_capture(guided.names[screen])
    guided.worker._capture_once()

    [frame] = guided.client.frames
    assert (frame["page_type"], frame.get("view_from_text")) == (guided.names[screen], None)


def test_a_manual_base_view_shot_is_queued_while_the_text_names_the_pending_capture(
    guided: SimpleNamespace,
) -> None:
    visit(guided, 8)

    guided.worker.force_capture(guided.names[5])
    guided.worker._capture_once()

    assert [(f["page_type"], f.get("view_from_text")) for f in guided.client.frames] == [
        (guided.names[5], True), (guided.names[5], None)]


def test_a_manual_shot_of_the_pending_view_is_still_coalesced(guided: SimpleNamespace) -> None:
    visit(guided, 4)

    guided.worker.force_capture(guided.names[4])
    guided.worker._capture_once()

    assert len(guided.client.frames) == 1


def test_the_map_shows_the_view_the_reader_names(guided: SimpleNamespace) -> None:
    visit(guided, 8)

    state = finish(guided, 0, "100", page=guided.names[7])

    assert state["current_page"] == guided.names[7]
    assert guided.names[7] in state["captured"] and guided.names[5] not in state["captured"]


def test_the_map_shows_the_elenco_view_the_reader_names(guided: SimpleNamespace) -> None:
    visit(guided, 2)  # The router's own choice among the Elenco views does not count.

    state = finish(guided, 0, "100", page=guided.names[3])

    assert state["current_page"] == guided.names[3]
    assert guided.names[3] in state["captured"] and guided.names[1] not in state["captured"]


def test_a_tooltip_opening_on_gestione_fidi_restarts_the_stability_wait(guided: SimpleNamespace) -> None:
    guided.router.page = "screen 5"
    guided.camera.image.paste((101, 20, 90), (30, 40, 180, 110))
    guided.worker._capture_once()
    guided.clock.now += 1.5
    guided.router.page = "screen 8"
    guided.camera.image.paste((102, 20, 90), (30, 40, 180, 110))  # The tooltip opens on the same page.
    guided.worker._capture_once()
    guided.clock.now += 1.0
    guided.worker._capture_once()

    assert guided.client.frames == []


def test_optional_view_can_be_restored_before_recapture(guided: SimpleNamespace) -> None:
    visit(guided, 5)
    finish(guided, 0, "100")
    page = guided.names[6]
    guided.worker.set_page_available("100", page, False)
    guided.worker._capture_once()
    assert guided.events[-1][1]["next_page"] != page
    guided.worker.set_page_available("100", page, True)
    guided.worker._capture_once()
    assert guided.events[-1][1]["next_page"] == page


def test_failed_capture_does_not_remove_a_required_view(guided: SimpleNamespace) -> None:
    visit(guided, 1)
    finish(guided, 0, "100")
    visit(guided, 5)
    guided.client.complete(1, status="ERROR")
    guided.worker._capture_once()
    assert guided.events[-1][1]["status"] == "error"
    visit(guided, 4)
    current = finish(guided, 2, "100")
    assert guided.names[5] in current["missing"]


def test_operator_can_reopen_a_wrongly_recognized_view_until_it_is_captured_again(guided: SimpleNamespace) -> None:
    visit(guided, 9)
    finish(guided, 0, "100")
    guided.worker.reopen_page("100", guided.names[9])
    guided.worker._capture_once()
    reopened = guided.events[-1][1]
    assert reopened["status"] == "review" and guided.names[9] in reopened["missing"]
    assert not reopened["captured"]
    visit(guided, 5)
    away = finish(guided, 1, "100")
    assert guided.names[9] in away["missing"]
    visit(guided, 9)
    back = finish(guided, 2, "100")
    assert guided.names[9] in back["captured"]


def test_new_job_ignores_late_completions_on_an_identical_frame(guided: SimpleNamespace) -> None:
    visit(guided, 1)
    guided.worker.job_id_getter = lambda: "new-job"
    guided.client.complete(0, job="job", ndg="100")
    acquire(guided)
    assert [frame["job_id"] for frame in guided.client.frames] == ["job", "new-job"]
    guided.client.complete(0, job="new-job", ndg="200")
    guided.worker._capture_once()
    job, state = guided.events[-1]
    assert job == "new-job" and state["practice_ndg"] == "200"
    assert state["captured"] == [guided.names[1]]


def test_old_inflight_result_cannot_close_a_view_reopened_by_the_operator(guided: SimpleNamespace) -> None:
    visit(guided, 9)
    finish(guided, 0, "100")
    visit(guided, 9)
    guided.worker.reopen_page("100", guided.names[9])
    guided.worker._capture_once()
    late = finish(guided, 1, "100")
    assert guided.names[9] in late["missing"]


@pytest.mark.parametrize("capture", [RecoverableCaptureClient], indirect=True)
def test_resumed_guidance_replays_decisions_at_their_capture_sequence(guided: SimpleNamespace) -> None:
    c = guided
    # These frames were completed before the new worker connected.
    with QtCore.QSignalBlocker(c.client):
        for screen in (9, 9, 5):
            sequence = c.client.ingest_frame(job_id="job", page_type=c.names[screen])
            c.client.complete(sequence, ndg="100")
    record = c.client.record_navigation_decision
    record("job", "100", c.names[9], "reopen", 0)
    record("job", "100", c.names[8], "skip", 0)
    record("job", "100", c.names[3], "skip", 0)
    record("job", "100", c.names[3], "restore", 0)
    record("job", "100", c.names[5], "reopen", 2)
    c.router.page = c.worker.registry.catchall_name
    c.worker._capture_once()
    state = c.events[-1][1]
    assert state["coverage_ndg"] == "100"
    assert state["current_page"] is None and state["practice_ndg"] is None
    assert state["captured"] == [c.names[9]]
    assert c.names[5] in state["missing"] and c.names[3] in state["optional"]
    assert state["unavailable"] == [c.names[8]]


@pytest.mark.parametrize("capture", [RecoverableCaptureClient], indirect=True)
def test_reopening_after_resume_covers_precrash_frames_still_in_flight(guided: SimpleNamespace) -> None:
    c = guided
    with QtCore.QSignalBlocker(c.client):
        for screen in (9, 4, 9):
            c.client.ingest_frame(job_id="job", page_type=c.names[screen])
        c.client.complete(0, ndg="100")
    c.router.page = c.worker.registry.catchall_name
    c.worker._capture_once()
    c.worker.reopen_page("100", c.names[9])
    c.worker._capture_once()
    assert c.client.navigation_decisions("job") == [
        dict(job="job", ndg="100", page=c.names[9], action="reopen", sequence=2)
    ]
    c.client.complete(2)
    c.client.complete(1, ndg="100")
    c.worker._capture_once()
    state = c.events[-1][1]
    assert state["captured"] == [c.names[4]] and c.names[9] in state["missing"]
    assert state["current_page"] is None and state["practice_ndg"] is None


@pytest.mark.parametrize("capture", [RecoverableCaptureClient], indirect=True)
def test_failed_navigation_write_leaves_the_optional_view_available(
    guided: SimpleNamespace, monkeypatch: pytest.MonkeyPatch,
) -> None:
    c = guided
    visit(c, 5)
    finish(c, 0, "100")
    monkeypatch.setattr(c.client, "record_navigation_decision", Mock(side_effect=OSError("disk full")))
    errors = []
    c.worker.error.connect(errors.append)
    c.worker.set_page_available("100", c.names[6], False)
    c.worker._capture_once()
    assert errors and "disk full" in str(errors[-1])
    assert c.names[6] in c.events[-1][1]["optional"]


@pytest.fixture
def routing_models(guided: SimpleNamespace, monkeypatch: pytest.MonkeyPatch) -> SimpleNamespace:
    import dinov3_router
    import llm_router

    sdk = Mock(side_effect=AssertionError("remote LLM router must never be called offline"))
    local = Mock()
    local.classify_detailed.return_value = SimpleNamespace(
        label="screen 4", score=0.72, margin=0.01, rejected_by=None,
    )
    local.classify.return_value = ("screen 4", 0.72)
    local.reads_screen_head.return_value = None  # a classifier without a screen head: the router decides
    monkeypatch.setattr(dinov3_router, "DINOv3PageClassifier", lambda *_args, **_kwargs: local)
    monkeypatch.setattr(llm_router, "OpenAI", sdk)
    guided.worker.config.resolve_llm_settings = lambda: ("", "", "")
    guided.sdk = sdk
    guided.local = local
    return guided


@pytest.mark.parametrize("legacy_mode", ["local-first", "hybrid", "llm"])
def test_remote_router_modes_always_run_locally_via_ml_classifier(
    routing_models: SimpleNamespace, legacy_mode: str,
) -> None:
    c = routing_models
    c.worker.config.router_mode = legacy_mode
    c.worker._init_router()
    acquire(c)
    assert c.sdk.call_count == 0
    assert [frame["page_type"] for frame in c.client.frames] == [c.names[4]]


def test_local_classifier_rejection_leaves_frame_unrecognized_without_remote_fallback(
    routing_models: SimpleNamespace,
) -> None:
    c = routing_models
    c.local.classify_detailed.return_value = SimpleNamespace(
        label=None, score=0.45, margin=0.20, rejected_by="SCARTO-fuori-processo",
    )
    c.local.classify.return_value = (None, 0.45)
    c.worker.config.router_mode = "hybrid"
    c.worker._init_router()
    acquire(c)
    assert c.sdk.call_count == 0
    assert not c.client.frames
    assert c.events[-1][1]["status"] == "unrecognized"


def test_failed_camera_read_clears_stale_guidance_until_next_good_frame(
    guided: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    visit(guided, 5)
    finish(guided, 0, "100")
    with monkeypatch.context() as camera:
        camera.setattr(guided.camera, "grab", Mock(side_effect=OSError("not available")))
        guided.worker._capture_once()
        state = guided.events[-1][1]
        assert state["status"] == "error" and state["current_page"] is None
    guided.worker._capture_once()
    assert guided.events[-1][1]["current_page"] == guided.names[5]
    assert len(guided.client.frames) == 1


def test_not_bper_result_is_ignored_without_polluting_practice_or_retrying_same_frame(
    guided: SimpleNamespace, monkeypatch: pytest.MonkeyPatch,
) -> None:
    from frame_normalize import CaptureWindow
    from local_extraction_client import LocalExtractionClient

    frame_by_the_window_in_front(guided)
    done = [threading.Event(), threading.Event()]

    class Reader:
        def extract_from_image(self, _image: Image.Image, screen_id: str) -> dict:
            if screen_id == guided.names[4]:
                return {
                    "_status": "OK",
                    "_practice_number": "51350695",
                    "_practice_number_source": "dettaglio",
                    "fields": {"ndg": {"value": "100", "confidence": 1.0}},
                }
            return {"_status": "NOT_BPER", "_practice_number": None, "fields": {}}

    client = LocalExtractionClient(pipeline=Reader())
    worker = BPERCaptureWorker(guided.worker.config, lambda: "job", api_client=client)
    worker._load_registry()
    worker._mss_ctx, worker.router, worker._router_ready = guided.camera, guided.router, True
    guided.worker = worker
    worker.navigation_changed.connect(lambda job, state: guided.events.append((job, state)))

    source = [CaptureWindow(17, 2, "Nuova PEF - Google Chrome", (0, 0, 400, 300), "Chrome_WidgetWin_1")]
    monkeypatch.setattr("workers.capture.bper_capture_worker.capture_window", lambda _mon: source[0])
    alerts: list[tuple] = []
    worker.alert.connect(lambda *args: alerts.append(args))
    client.result_ready.connect(
        lambda _job, row: done[row["_capture_sequence"]].set(),
        QtCore.Qt.ConnectionType.DirectConnection,
    )
    try:
        # 1. Legitimate BPER practice captured in Chrome without "BPER" in window title.
        visit(guided, 4)
        assert done[0].wait(10)
        worker._capture_once()

        # 2. User switches to Outlook; rare visual false positive reaches offline OCR -> NOT_BPER.
        source[0] = CaptureWindow(18, 3, "Posta in arrivo - Outlook", (0, 0, 400, 300), "rctrl_renwnd32")
        visit(guided, 5)
        resume_locked_capture(guided)
        assert done[1].wait(10)
        worker._capture_once()

        # 3. Staying motionless on Outlook must not re-route or re-enqueue in a loop.
        guided.clock.now += 5.0
        worker._capture_once()
        guided.clock.now += 5.0
        worker._capture_once()

        assert len(client.get_results("job")) == 2
        assert [(r.practice_number, r.ndg) for r in client.get_practices("job")] == [("51350695", "100")]
        assert next(r.state for r in client.queue_snapshot().rows if r.sequence == 1) == "ignored"
        assert worker._requires_selection is True
        assert worker._consecutive_extraction_errors == 0
        assert not [a for a in alerts if a[0] == "extraction_failures"]
    finally:
        client.shutdown()


# ------------------------------------------------------ process state: active / paused

BROWSER = ("Nuova PEF - Google Chrome", "Chrome_WidgetWin_1")
# Never the test process itself: the worker skips its own windows.
OTHER_PROCESS = os.getpid() + 1


@pytest.fixture
def foreground(guided: SimpleNamespace, monkeypatch: pytest.MonkeyPatch) -> list:
    """The window in front of the monitor, replaceable while the worker runs."""
    from frame_normalize import CaptureWindow

    source = [CaptureWindow(17, OTHER_PROCESS, BROWSER[0], (0, 0, 400, 300), BROWSER[1])]
    monkeypatch.setattr("workers.capture.bper_capture_worker.capture_window", lambda _monitor: source[0])
    return source


def minimize_browser(guided: SimpleNamespace, foreground: list) -> dict:
    from frame_normalize import CaptureWindow

    foreground[0] = CaptureWindow(7, OTHER_PROCESS, "", (0, 0, 400, 300), "WorkerW")
    guided.worker._capture_once()
    return guided.events[-1][1]


@pytest.mark.parametrize("capture", [PracticeCaptureClient], indirect=True)
def test_a_recognized_page_reports_the_process_as_active(guided: SimpleNamespace, foreground: list) -> None:
    visit(guided, 5)
    assert guided.events[-1][1].get("process_state") == "active"


@pytest.mark.parametrize("capture", [PracticeCaptureClient], indirect=True)
def test_minimizing_the_browser_pauses_the_process(guided: SimpleNamespace, foreground: list) -> None:
    visit(guided, 5)
    finish(guided, 0, "100")
    assert minimize_browser(guided, foreground).get("process_state") == "paused"


@pytest.mark.parametrize("capture", [PracticeCaptureClient], indirect=True)
def test_a_pause_is_not_reported_as_a_capture_error(guided: SimpleNamespace, foreground: list) -> None:
    # The operator did nothing wrong by lowering the browser: no monitor to verify.
    visit(guided, 5)
    finish(guided, 0, "100")
    assert minimize_browser(guided, foreground)["status"] != "error"


@pytest.mark.parametrize("capture", [PracticeCaptureClient], indirect=True)
def test_another_application_in_front_pauses_the_process(
    guided: SimpleNamespace, foreground: list, monkeypatch: pytest.MonkeyPatch,
) -> None:
    from frame_normalize import CaptureWindow

    frame_by_the_window_in_front(guided)
    visit(guided, 5)
    finish(guided, 0, "100")
    foreground[0] = CaptureWindow(18, OTHER_PROCESS, "Posta in arrivo - Outlook", (0, 0, 400, 300), "rctrl_renwnd32")
    monkeypatch.setattr(
        guided.router, "route", lambda _image: RouterResult(None, 0.4, {}, reason="SCARTO-altro-applicativo"),
    )
    guided.camera.image.paste("pink", (45, 50, 100, 95))
    acquire(guided)
    assert guided.events[-1][1].get("process_state") == "paused"


@pytest.mark.parametrize("capture", [PracticeCaptureClient], indirect=True)
def test_returning_to_the_application_after_a_pause_is_active_again(
    guided: SimpleNamespace, foreground: list,
) -> None:
    from frame_normalize import CaptureWindow

    visit(guided, 5)
    finish(guided, 0, "100")
    minimize_browser(guided, foreground)
    foreground[0] = CaptureWindow(17, OTHER_PROCESS, BROWSER[0], (0, 0, 400, 300), BROWSER[1])
    visit(guided, 6)
    assert guided.events[-1][1].get("process_state") == "active"


OUTLOOK = ("Posta in arrivo - Outlook", "rctrl_renwnd32")
# Everything the DINOv3 router can answer when it names no page: no reason at
# all, or its single rejection class (a BPER screen outside the process).
DINOV3_REJECTIONS = [None, "SCARTO-fuori-processo"]


def show_unrecognized_view(guided: SimpleNamespace, monkeypatch: pytest.MonkeyPatch, reason: str | None) -> dict:
    monkeypatch.setattr(guided.router, "route", lambda _image: RouterResult(None, 0.4, {}, reason=reason))
    guided.camera.image.paste("pink", (45, 50, 100, 95))
    acquire(guided)
    return guided.events[-1][1]


@pytest.mark.parametrize("capture", [PracticeCaptureClient], indirect=True)
@pytest.mark.parametrize("reason", DINOV3_REJECTIONS)
def test_another_application_in_front_pauses_whatever_the_local_router_answers(
    guided: SimpleNamespace, foreground: list, monkeypatch: pytest.MonkeyPatch, reason: str | None,
) -> None:
    from frame_normalize import CaptureWindow

    frame_by_the_window_in_front(guided)
    visit(guided, 5)
    finish(guided, 0, "100")
    foreground[0] = CaptureWindow(18, OTHER_PROCESS, OUTLOOK[0], (0, 0, 400, 300), OUTLOOK[1])

    state = show_unrecognized_view(guided, monkeypatch, reason)

    assert (state["process_state"], state["status"]) == ("paused", "paused")
    assert [frame["page_type"] for frame in guided.client.frames] == [guided.names[5]]


@pytest.mark.parametrize("capture", [PracticeCaptureClient], indirect=True)
@pytest.mark.parametrize("reason", DINOV3_REJECTIONS)
def test_returning_from_another_application_is_active_again(
    guided: SimpleNamespace, foreground: list, monkeypatch: pytest.MonkeyPatch, reason: str | None,
) -> None:
    from frame_normalize import CaptureWindow

    frame_by_the_window_in_front(guided)
    visit(guided, 5)
    finish(guided, 0, "100")
    foreground[0] = CaptureWindow(18, OTHER_PROCESS, OUTLOOK[0], (0, 0, 400, 300), OUTLOOK[1])
    with monkeypatch.context() as away:
        assert show_unrecognized_view(guided, away, reason)["process_state"] == "paused"

    foreground[0] = CaptureWindow(17, OTHER_PROCESS, BROWSER[0], (0, 0, 400, 300), BROWSER[1])
    visit(guided, 6)

    assert guided.events[-1][1].get("process_state") == "active"


@pytest.mark.parametrize("capture", [PracticeCaptureClient], indirect=True)
@pytest.mark.parametrize("reason", DINOV3_REJECTIONS)
def test_an_unrecognized_view_in_the_flow_window_does_not_pause_the_process(
    guided: SimpleNamespace, foreground: list, monkeypatch: pytest.MonkeyPatch, reason: str | None,
) -> None:
    # Same browser window as the flow: a BPER screen outside the process is a
    # view to report, not another application in front.
    visit(guided, 5)
    finish(guided, 0, "100")

    state = show_unrecognized_view(guided, monkeypatch, reason)

    assert (state["process_state"], state["status"]) == ("active", "unrecognized")



@pytest.mark.parametrize("capture", [PracticeCaptureClient], indirect=True)
@pytest.mark.parametrize("reason", DINOV3_REJECTIONS)
def test_a_new_title_of_the_flow_window_is_not_another_application(
    guided: SimpleNamespace, foreground: list, monkeypatch: pytest.MonkeyPatch, reason: str | None,
) -> None:
    from frame_normalize import CaptureWindow

    # The browser renames its window with the page it shows.
    frame_by_the_window_in_front(guided)
    visit(guided, 5)
    finish(guided, 0, "100")
    foreground[0] = CaptureWindow(17, OTHER_PROCESS, "Altra pagina - Google Chrome", (0, 0, 400, 300), BROWSER[1])

    state = show_unrecognized_view(guided, monkeypatch, reason)

    assert (state["process_state"], state["status"]) == ("active", "unrecognized")


@pytest.mark.parametrize("capture", [PracticeCaptureClient], indirect=True)
def test_a_failed_manual_shot_does_not_make_its_window_the_flow_window(
    guided: SimpleNamespace, foreground: list, monkeypatch: pytest.MonkeyPatch,
) -> None:
    from frame_normalize import CaptureWindow

    visit(guided, 5)
    finish(guided, 0, "100")
    foreground[0] = CaptureWindow(18, OTHER_PROCESS, OUTLOOK[0], (0, 0, 400, 300), OUTLOOK[1])
    guided.client.reject = True
    guided.worker.force_capture(guided.names[5])
    guided.worker._capture_once()
    guided.client.reject = False
    foreground[0] = CaptureWindow(17, OTHER_PROCESS, BROWSER[0], (0, 0, 400, 300), BROWSER[1])

    state = show_unrecognized_view(guided, monkeypatch, None)

    assert (state["process_state"], state["status"]) == ("active", "unrecognized")


# ------------------------------------------------- header signature (ADR 0048)

ARCHIVE = Path(__file__).resolve().parents[1] / "data" / "dataset" / "pratiche"

# Two pixel-stable practices drawn at the same scale (see test_header_signature.py):
# the pages of one compare as the same practice, a page of the other as different.
SUBJECTS_X, CREDIT_X, LIST_X = "52068422/soggetti-01", "52068422/gestione-fidi-01", "52068422/elenco-01"
NOTES_X = "52068422/note-01"
CREDIT_Y = "52102599/gestione-fidi-01"
# A note of Y scrolled past the strip: no header, so nothing proves whose it is.
SCROLLED_NOTE_Y = "52102599/note-02"
MONITOR = (1900, 990)


def archive_view(screen: str) -> Image.Image:
    """An archive screenshot cut to one monitor size, so the capture source never changes."""
    with Image.open(ARCHIVE / f"{screen}.png") as image:
        return image.convert("RGB").crop((0, 0, *MONITOR))


def show_archive_view(capture: SimpleNamespace, screen_number: int, screen: str) -> None:
    capture.router.page = f"screen {screen_number}"
    capture.camera.monitors[1] = {"left": 0, "top": 0, "width": MONITOR[0], "height": MONITOR[1]}
    capture.camera.image = archive_view(screen)
    acquire(capture)


def show_loading_view(capture: SimpleNamespace, monkeypatch: pytest.MonkeyPatch) -> None:
    """A frame the router does not recognize, as a page that is still loading: its progress bar, no header. A
    frame of one colour would never reach the router (ADR 0050)."""
    with monkeypatch.context() as loading:
        loading.setattr(capture.router, "route", lambda _image: RouterResult(None, 0.4, {}))
        capture.camera.image = Image.new("RGB", MONITOR, "white")
        capture.camera.image.paste((80, 80, 80), (650, 480, 1250, 510))
        acquire(capture)


def sent_views(capture: SimpleNamespace) -> list[str]:
    return [frame["practice_view"] for frame in capture.client.frames]


@pytest.mark.parametrize("capture", [PracticeCaptureClient], indirect=True)
def test_unrecognized_frame_keeps_the_context_when_the_same_header_returns(
    guided: SimpleNamespace, monkeypatch: pytest.MonkeyPatch,
) -> None:
    show_archive_view(guided, 4, SUBJECTS_X)
    assert verify_practice(guided, 0)["screen_practice_number"] == "31"
    show_loading_view(guided, monkeypatch)

    show_archive_view(guided, 5, CREDIT_X)

    assert sent_views(guided) == ["selection", "detail"]


@pytest.mark.parametrize("capture", [PracticeCaptureClient], indirect=True)
def test_unrecognized_frame_opens_a_selection_when_another_header_follows(
    guided: SimpleNamespace, monkeypatch: pytest.MonkeyPatch,
) -> None:
    show_archive_view(guided, 4, SUBJECTS_X)
    assert verify_practice(guided, 0)["screen_practice_number"] == "31"
    show_loading_view(guided, monkeypatch)

    show_archive_view(guided, 5, CREDIT_Y)

    assert sent_views(guided) == ["selection", "selection"]


@pytest.mark.parametrize("capture", [PracticeCaptureClient], indirect=True)
def test_a_headerless_capture_in_the_context_forbids_keeping_it_across_unrecognized_frames(
    guided: SimpleNamespace, monkeypatch: pytest.MonkeyPatch,
) -> None:
    # The operator may have opened another practice's tab, already scrolled:
    # the note cannot be placed, so the return to X must not claim it.
    show_archive_view(guided, 9, NOTES_X)
    assert verify_practice(guided, 0)["screen_practice_number"] == "31"
    show_archive_view(guided, 9, SCROLLED_NOTE_Y)
    show_loading_view(guided, monkeypatch)

    show_archive_view(guided, 5, CREDIT_X)

    assert sent_views(guided) == ["selection", "detail", "selection"]


@pytest.mark.parametrize("capture", [PracticeCaptureClient], indirect=True)
def test_list_between_details_opens_a_selection_even_under_the_same_header(
    guided: SimpleNamespace, monkeypatch: pytest.MonkeyPatch,
) -> None:
    show_archive_view(guided, 4, SUBJECTS_X)
    assert verify_practice(guided, 0)["screen_practice_number"] == "31"
    show_loading_view(guided, monkeypatch)
    show_archive_view(guided, 1, LIST_X)

    show_archive_view(guided, 5, CREDIT_X)

    assert sent_views(guided) == ["selection", "list", "selection"]


@pytest.mark.parametrize("capture", [PracticeCaptureClient], indirect=True)
def test_acquired_frame_carries_the_header_signature_of_the_unprocessed_frame(guided: SimpleNamespace) -> None:
    show_archive_view(guided, 4, SUBJECTS_X)

    sent = signature_from_string(guided.client.frames[0]["header_signature"])

    # The preprocessed image is upscaled and sharpened: its strip no longer compares.
    assert same_practice(sent, header_signature(guided.camera.image)) is True


@pytest.mark.parametrize("capture", [PracticeCaptureClient], indirect=True)
def test_manual_capture_carries_the_header_signature_of_the_unprocessed_frame(guided: SimpleNamespace) -> None:
    guided.camera.monitors[1] = {"left": 0, "top": 0, "width": MONITOR[0], "height": MONITOR[1]}
    guided.camera.image = archive_view(SUBJECTS_X)
    guided.worker.force_capture(guided.names[4])

    guided.worker._capture_once()

    sent = signature_from_string(guided.client.frames[0]["header_signature"])
    assert same_practice(sent, header_signature(guided.camera.image)) is True


# ------------------------------------- frames without the BPER window (owner's decision, 05/12/2026, ADR 0050)


def lose_the_window(monkeypatch: pytest.MonkeyPatch) -> None:
    """No window rectangle and no uniform border around the content: normalize_frame leaves the whole monitor."""
    monkeypatch.setattr("workers.capture.bper_capture_worker.find_window_rect", lambda _title: None)


def test_a_frame_without_the_bper_window_never_reaches_the_router(
    capture: SimpleNamespace, monkeypatch: pytest.MonkeyPatch,
) -> None:
    lose_the_window(monkeypatch)

    for _ in range(3):
        capture.worker._capture_once()
        capture.clock.now += 3

    assert (capture.router.calls, capture.client.frames) == (0, [])


def test_a_view_is_not_acquired_from_the_same_pixels_once_its_window_is_lost(
    capture: SimpleNamespace, monkeypatch: pytest.MonkeyPatch,
) -> None:
    capture.worker._capture_once()  # routed through its window: the view is the stability candidate
    lose_the_window(monkeypatch)  # a maximized window: the whole monitor shows the very same pixels

    capture.clock.now += 3
    capture.worker._capture_once()

    assert capture.client.frames == []


def test_a_pending_view_is_confirmed_when_its_window_returns_with_the_same_pixels(
    guided: SimpleNamespace, monkeypatch: pytest.MonkeyPatch,
) -> None:
    visit(guided, 4)
    with monkeypatch.context() as lost:
        lose_the_window(lost)
        guided.worker._capture_once()

    state = finish(guided, 0)

    assert (state["process_state"], state["status"]) == ("active", "captured")


def test_a_captured_view_is_not_acquired_again_when_its_window_returns_with_the_same_pixels(
    guided: SimpleNamespace, monkeypatch: pytest.MonkeyPatch,
) -> None:
    visit(guided, 4)
    finish(guided, 0)
    with monkeypatch.context() as lost:
        lose_the_window(lost)
        guided.worker._capture_once()

    acquire(guided)

    assert [frame["page_type"] for frame in guided.client.frames] == [guided.names[4]]


def show_a_blank_frame(capture: SimpleNamespace) -> None:
    """One capture of a blank window, as a page that is still loading shows it, then the same pixels as before."""
    before = capture.camera.image.copy()
    capture.camera.image.paste((255, 255, 255), (0, 0, *capture.camera.image.size))
    capture.worker._capture_once()
    capture.camera.image.paste(before)


def test_a_pending_view_is_confirmed_when_its_pixels_return_after_a_blank_frame(guided: SimpleNamespace) -> None:
    visit(guided, 4)
    show_a_blank_frame(guided)

    state = finish(guided, 0)

    assert (state["process_state"], state["status"]) == ("active", "captured")


def test_a_captured_view_is_not_acquired_again_when_its_pixels_return_after_a_blank_frame(
    guided: SimpleNamespace,
) -> None:
    visit(guided, 4)
    finish(guided, 0)
    show_a_blank_frame(guided)

    acquire(guided)

    assert [frame["page_type"] for frame in guided.client.frames] == [guided.names[4]]


def test_capture_waits_in_pause_while_the_bper_window_is_missing(
    guided: SimpleNamespace, monkeypatch: pytest.MonkeyPatch,
) -> None:
    lose_the_window(monkeypatch)

    guided.worker._capture_once()

    state = guided.events[-1][1]
    assert (state["process_state"], state["status"]) == ("paused", "paused")


def test_acquisition_waits_for_the_bper_window_and_resumes_when_it_returns(
    capture: SimpleNamespace, monkeypatch: pytest.MonkeyPatch,
) -> None:
    with monkeypatch.context() as lost:
        lose_the_window(lost)
        acquire(capture)
    acquired_while_lost = len(capture.client.frames)

    acquire(capture)

    assert (acquired_while_lost, [frame["page_type"] for frame in capture.client.frames]) == (0, ["Pagina A"])


def test_a_manual_shot_is_taken_while_the_bper_window_is_missing(
    capture: SimpleNamespace, monkeypatch: pytest.MonkeyPatch,
) -> None:
    lose_the_window(monkeypatch)

    capture.worker.force_capture("Pagina B")
    capture.worker._capture_once()

    assert [frame["page_type"] for frame in capture.client.frames] == ["Pagina B"]


@pytest.mark.parametrize("capture", [PracticeCaptureClient], indirect=True)
def test_a_gap_without_the_bper_window_opens_a_selection_when_another_header_follows(
    guided: SimpleNamespace, monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Unseen, the operator may have opened another practice: the gap counts as an unrecognized frame.
    show_archive_view(guided, 4, SUBJECTS_X)
    assert verify_practice(guided, 0)["screen_practice_number"] == "31"
    with monkeypatch.context() as lost:
        lose_the_window(lost)
        acquire(guided)

    show_archive_view(guided, 5, CREDIT_Y)

    assert sent_views(guided) == ["selection", "selection"]


class CrossSessionCaptureClient(PracticeCaptureClient):
    """A client that also knows the practice from other sessions (ADR 0056)."""

    def practice_sessions(self, number: str) -> tuple[SimpleNamespace, ...]:
        return (SimpleNamespace(ref=SimpleNamespace(job="older", label="Sessione 1 · 09/12/2026 09:14")),
                SimpleNamespace(ref=SimpleNamespace(job="job", label="Sessione 2 · 11/12/2026 09:14")))

    def practice_missing_views(self, number: str) -> tuple[str, ...]:
        return ("Gestione Fidi e Garanzie",)


@pytest.mark.parametrize("capture", [CrossSessionCaptureClient], indirect=True)
def test_worker_state_carries_other_sessions(guided: SimpleNamespace) -> None:
    visit(guided, 4)

    state = verify_practice(guided, 0)

    assert state["other_sessions"] == ["Sessione 1 · 09/12/2026 09:14"]


@pytest.mark.parametrize("capture", [CrossSessionCaptureClient], indirect=True)
def test_worker_state_carries_missing_views_of_the_practice(guided: SimpleNamespace) -> None:
    visit(guided, 4)

    state = verify_practice(guided, 0)

    assert state["practice_missing"] == ["Gestione Fidi e Garanzie"]
