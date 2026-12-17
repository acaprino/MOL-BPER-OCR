"""The BPER worker must hand a window-framed image to routing and extraction."""

from pathlib import Path
from typing import Any, Dict
from types import SimpleNamespace

import pytest
from PIL import Image
from PyQt6.QtCore import QCoreApplication

from page_registry import PageDef, PageRegistry
from workers.capture.bper_capture_worker import BPERCaptureWorker

MONITOR: Dict[str, int] = {"left": 0, "top": 0, "width": 1200, "height": 900}
DESKTOP = (32, 34, 38)
WINDOW_SIZE = (600, 480)
WINDOW_AT = (200, 150)


class _FakeConfig:
    fps = 3
    monitor_index = 1
    # A title no window on the test machine can match, so the worker has to fall
    # back to detecting the app rectangle from the frame itself.
    window_title_contains = "zzz-no-such-window-zzz"
    image_scale = None
    unsharp_amount = 0.8
    unsharp_radius = 1.2
    unsharp_threshold = 2
    router_mode = "ml"
    dedup_threshold = 3
    route_retry_seconds = 1.0


class _FakeShot:
    def __init__(self, img: Image.Image) -> None:
        self.size = img.size
        self.rgb = img.convert("RGB").tobytes()


class _FakeMss:
    """Minimal stand-in for an mss context: monitors list plus grab()."""

    def __init__(self, img: Image.Image) -> None:
        self._img = img
        self.monitors = [MONITOR, MONITOR]

    def grab(self, _mon: Dict[str, int]) -> _FakeShot:
        return _FakeShot(self._img)

    def close(self) -> None:
        pass


def _page(size: tuple[int, int], fill: tuple[int, int, int] | str = "white") -> Image.Image:
    """A page with a line of text away from its edges: a frame of one colour shows nothing and is never routed
    (ADR 0050), and the edges stay the window's own."""
    page = Image.new("RGB", size, fill)
    width, height = size
    page.paste((20, 40, 80), (width // 5, height // 3, width * 3 // 5, height // 3 + max(2, height // 20)))
    return page


def _monitor_with_window() -> Image.Image:
    frame = Image.new("RGB", (MONITOR["width"], MONITOR["height"]), DESKTOP)
    frame.paste(_page(WINDOW_SIZE), WINDOW_AT)
    return frame


def _worker(frame: Image.Image) -> Any:
    QCoreApplication.instance() or QCoreApplication([])
    worker = BPERCaptureWorker(_FakeConfig(), lambda: "job")
    worker._mss_ctx = _FakeMss(frame)
    return worker


def test_grab_raw_crops_the_monitor_down_to_the_app_window():
    """Routing and extraction are both calibrated on window-sized screenshots.

    A full-monitor frame puts every relative crop (the classifier ROI, the
    pipeline's CONTENT_CROP) over different content, so the framing has to be
    normalized at the point of capture rather than in each consumer.
    """
    grabbed = _worker(_monitor_with_window())._grab_raw()

    assert grabbed.size == WINDOW_SIZE


def _maximized_app() -> Image.Image:
    filled = Image.new("RGB", (MONITOR["width"], MONITOR["height"]), "white")
    filled.paste(Image.new("RGB", (MONITOR["width"], 60), (10, 40, 90)), (0, 0))
    return filled


def test_grab_raw_keeps_the_full_frame_when_no_window_can_be_located():
    grabbed = _worker(_maximized_app())._grab_raw()

    assert grabbed.size == (MONITOR["width"], MONITOR["height"])


def _ticks_from(worker: Any, frames: int) -> list:
    captured: list = []
    worker.tick.connect(captured.append)
    for _ in range(frames):
        worker._grab_raw()
    return captured


def test_grab_raw_announces_which_framing_strategy_ran():
    """The operator must be able to read the framing decision, not infer it.

    A frame that was never cropped is out of distribution for the classifier,
    and the only symptom is a plausible-looking but wrong page at a mediocre
    score. That is unreadable from the capture feed unless the decision is
    stated.
    """
    ticks = _ticks_from(_worker(_monitor_with_window()), 1)

    assert any("content-rect" in t for t in ticks), ticks


def test_the_framing_announcement_is_not_repeated_every_frame():
    # At 3 FPS a per-frame line would bury the feed.
    ticks = _ticks_from(_worker(_monitor_with_window()), 4)

    assert len([t for t in ticks if "content-rect" in t]) == 1


def test_grab_raw_warns_when_the_frame_is_passed_through_uncropped():
    ticks = _ticks_from(_worker(_maximized_app()), 1)

    assert any("unchanged" in t for t in ticks), ticks


# ------------------------------------------------- confirmation on unchanged frames

def _routing_worker(frame: Image.Image, monkeypatch) -> Any:
    """A worker whose router answers once and counts how often it is asked."""
    worker = _worker(frame)
    worker.registry = PageRegistry([PageDef("Risultato ricerca", 1, "screen 1", "risultato_ricerca")], None)
    worker.routes = 0

    def fake_detect(_img):
        worker.routes += 1
        return "Risultato ricerca", 0.95, {}

    monkeypatch.setattr(worker, "_detect_page", fake_detect)
    worker.queued = []
    def enqueue(**frame: Any) -> int:
        worker.queued.append(frame["page_type"])
        return len(worker.queued) - 1
    worker.api_client = SimpleNamespace(ingest_frame=enqueue)
    return worker


def test_an_unchanged_screen_is_acquired_without_a_second_route(monkeypatch):
    """The router costs one VLM call per answer.

    Requiring two concordant answers means requiring the operator to hold a
    screen still for two routing round-trips. An identical frame already proves
    the page has not changed, so it must be able to close the stability gate.
    """
    worker = _routing_worker(_monitor_with_window(), monkeypatch)
    clock = {"t": 1000.0}
    monkeypatch.setattr("workers.capture.bper_capture_worker.time.time", lambda: clock["t"])

    worker._capture_once()          # routes once, adopts the candidate
    clock["t"] += 3.0
    worker._capture_once()          # same frame: confirmation, no new route

    assert worker.queued == ["Risultato ricerca"]
    assert worker.routes == 1, f"il router è stato interrogato {worker.routes} volte"


# ---------------------------------------------------- offline-only local routing

class _FakeRouter:
    def __init__(self, page_type, confidence=0.8, reason=None):
        self.page_type = page_type
        self.confidence = confidence
        self.reason = reason
        self.calls = 0

    def route(self, _img):
        self.calls += 1

        class R:
            page_type = self.page_type
            confidence = self.confidence
            fields = {}
            reason = self.reason

        return R()


def _offline_worker(page_type, confidence=0.8, reason=None):
    worker = _worker(_monitor_with_window())
    worker.router = _FakeRouter(page_type, confidence=confidence, reason=reason)
    worker.registry = PageRegistry([PageDef("Elenco Soggetti", 4, "screen 4", "elenco_soggetti")], None)
    worker.config.router_mode = "ml"
    return worker


def test_offline_routing_returns_the_local_router_page_label() -> None:
    worker = _offline_worker("Elenco Soggetti", confidence=0.82)

    label, score, _fields = worker._detect_page(_monitor_with_window())

    assert label == "Elenco Soggetti"
    assert abs(score - 0.82) < 1e-6
    assert worker.router.calls == 1


def test_offline_routing_returns_none_for_unrecognized_or_rejected_frames() -> None:
    worker = _offline_worker(None, confidence=0.40, reason="SCARTO-fuori-processo")

    label, _score, _fields = worker._detect_page(_monitor_with_window())

    assert label is None
    assert worker.router.calls == 1


def test_offline_routing_ignores_remote_mode_on_config() -> None:
    worker = _offline_worker("Elenco Soggetti", confidence=0.80)
    worker.config.router_mode = "local-first"

    label, _score, _fields = worker._detect_page(_monitor_with_window())

    assert label == "Elenco Soggetti"
    assert worker.router.calls == 1


# -------------------------------------------- title-free active window framing

def _tracking_worker(frame: Image.Image, window_filter: str = "") -> Any:
    QCoreApplication.instance() or QCoreApplication([])
    cfg = _FakeConfig()
    cfg.window_title_contains = window_filter
    client = SimpleNamespace(tracks_practice_selection=True)
    worker = BPERCaptureWorker(cfg, lambda: "job", api_client=client)
    worker._mss_ctx = _FakeMss(frame)
    return worker


def test_active_chrome_window_without_bper_in_title_is_framed_when_filter_is_empty(monkeypatch) -> None:
    from frame_normalize import CaptureWindow

    chrome_rect = (100, 50, 1100, 850)
    chrome = CaptureWindow(42, 9999, "Nuova PEF 3.0 - Google Chrome", chrome_rect, "Chrome_WidgetWin_1")
    monkeypatch.setattr("workers.capture.bper_capture_worker.capture_window", lambda _mon: chrome)

    worker = _tracking_worker(_maximized_app(), window_filter="")
    ticks: list[str] = []
    alerts: list[tuple] = []
    worker.tick.connect(ticks.append)
    worker.alert.connect(lambda *args: alerts.append(args))

    grabbed = worker._grab_raw()

    assert grabbed is not None
    assert grabbed.size == (1000, 800)
    assert any("window-rect" in t for t in ticks)
    assert alerts == []


def test_minimized_browser_showing_desktop_shell_is_skipped_without_framing_alert(monkeypatch) -> None:
    from frame_normalize import CaptureWindow

    desktop = CaptureWindow(7, 500, "", (0, 0, 1200, 900), "WorkerW")
    monkeypatch.setattr("workers.capture.bper_capture_worker.capture_window", lambda _mon: desktop)

    worker = _tracking_worker(_maximized_app(), window_filter="")
    alerts: list[tuple] = []
    worker.alert.connect(lambda *args: alerts.append(args))

    grabbed = worker._grab_raw()

    assert grabbed is None
    assert worker._context_interrupted is True
    assert alerts == []


def test_optional_title_filter_still_restricts_active_window_when_configured(monkeypatch) -> None:
    from frame_normalize import CaptureWindow

    chrome = CaptureWindow(42, 9999, "Nuova PEF 3.0 - Google Chrome", (50, 40, 950, 740), "Chrome_WidgetWin_1")
    outlook = CaptureWindow(43, 8888, "Posta in arrivo - Outlook", (50, 40, 950, 740), "rctrl_renwnd32")

    worker = _tracking_worker(_maximized_app(), window_filter="PEF")
    assert worker._window_rect(chrome) == (50, 40, 950, 740)
    assert worker._window_rect(outlook) is None


def test_unchanged_framing_warning_omits_empty_quotes_when_filter_is_blank(monkeypatch) -> None:
    monkeypatch.setattr("workers.capture.bper_capture_worker.capture_window", lambda _mon: None)
    monkeypatch.setattr("workers.capture.bper_capture_worker.find_window_rect", lambda _title: None)

    worker = _tracking_worker(_maximized_app(), window_filter="")
    ticks: list[str] = []
    alerts: list[tuple] = []
    worker.tick.connect(ticks.append)
    worker.alert.connect(lambda *args: alerts.append(args))

    grabbed = worker._grab_raw()

    assert grabbed is not None
    assert any("unchanged" in t and "«»" not in t for t in ticks)
    assert len(alerts) == 1
    assert alerts[0][0] == "framing_unchanged"
    assert "«»" not in alerts[0][3]


# ------------------------------------------- cached content-based localization

class _LocatingRouter:
    """Minimal router boundary with locate_window() and verify_window() call counters."""

    def __init__(
        self,
        rect: tuple[int, int, int, int],
        *,
        verified: bool = True,
        partial: bool = False,
        clipped_sides: tuple[str, ...] = (),
        page: str | None = "screen 1",
    ) -> None:
        self.rect = rect
        self.page = page
        self.verified = verified
        self.partial = partial
        self.clipped_sides = clipped_sides
        self.locate_calls = 0
        self.verify_calls = 0
        self.aligned_calls = 0

    def route(self, _img: Image.Image) -> Any:
        return SimpleNamespace(page_type="screen 1", confidence=0.9, fields={}, reason=None)

    def route_aligned(self, _img: Image.Image, clipped_sides: tuple[str, ...]) -> Any:
        self.aligned_calls += 1
        return SimpleNamespace(page_type="screen 1", confidence=0.9, fields={}, reason=None)

    def locate_window(self, _img: Image.Image, *, within_os_window: bool = False) -> Any:
        self.locate_calls += 1
        return SimpleNamespace(
            rect=self.rect,
            page=self.page,
            score=0.91,
            sweep_score=0.84,
            reason="localized",
            from_cache=False,
            partial=self.partial,
            clipped_sides=self.clipped_sides,
        )

    def verify_window(self, _img: Image.Image) -> Any:
        self.verify_calls += 1
        return SimpleNamespace(label="screen 4" if self.verified else None, score=0.88)


def _busy_frame_with_window(at: tuple[int, int], fill: tuple[int, int, int] = (252, 251, 249)) -> Image.Image:
    """A monitor whose corners differ (so detect_app_rect returns None) containing one sharp window."""
    frame = Image.new("RGB", (MONITOR["width"], MONITOR["height"]), DESKTOP)
    frame.paste(Image.new("RGB", (MONITOR["width"], 40), (15, 60, 110)), (0, 0))
    frame.paste(_page(WINDOW_SIZE, fill), at)
    return frame


def test_cached_window_rect_skips_full_localization_on_identical_frames(monkeypatch) -> None:
    monkeypatch.setattr("workers.capture.bper_capture_worker.capture_window", lambda _mon: None)
    monkeypatch.setattr("workers.capture.bper_capture_worker.find_window_rect", lambda _title: None)
    rect = (WINDOW_AT[0], WINDOW_AT[1], WINDOW_AT[0] + WINDOW_SIZE[0], WINDOW_AT[1] + WINDOW_SIZE[1])
    router = _LocatingRouter(rect)
    worker = _tracking_worker(_busy_frame_with_window(WINDOW_AT), window_filter="")
    worker.router = router

    first = worker._grab_raw()
    second = worker._grab_raw()

    assert first is not None and first.size == WINDOW_SIZE
    assert second is not None and second.size == WINDOW_SIZE
    assert router.locate_calls == 1
    assert router.verify_calls == 0


def test_cached_window_rect_revalidates_cheaply_when_page_changes_in_stationary_window(monkeypatch) -> None:
    monkeypatch.setattr("workers.capture.bper_capture_worker.capture_window", lambda _mon: None)
    monkeypatch.setattr("workers.capture.bper_capture_worker.find_window_rect", lambda _title: None)
    rect = (WINDOW_AT[0], WINDOW_AT[1], WINDOW_AT[0] + WINDOW_SIZE[0], WINDOW_AT[1] + WINDOW_SIZE[1])
    router = _LocatingRouter(rect, verified=True)
    worker = _tracking_worker(_busy_frame_with_window(WINDOW_AT), window_filter="")
    worker.router = router

    assert worker._grab_raw().size == WINDOW_SIZE
    # New page inside the exact same stationary window: borders hold, pixels inside change.
    worker._mss_ctx = _FakeMss(_busy_frame_with_window(WINDOW_AT, fill=(240, 245, 252)))
    second = worker._grab_raw()

    assert second is not None and second.size == WINDOW_SIZE
    assert router.locate_calls == 1
    assert router.verify_calls == 1


def test_a_window_found_but_rejected_is_searched_again_when_its_pixels_change(monkeypatch) -> None:
    # A rejected window (PEF Home in a remote desktop) is no page: once it shows one, the locator decides again
    # where the page is and whether it is whole, not a quick check of the old rectangle.
    monkeypatch.setattr("workers.capture.bper_capture_worker.capture_window", lambda _mon: None)
    monkeypatch.setattr("workers.capture.bper_capture_worker.find_window_rect", lambda _title: None)
    rect = (WINDOW_AT[0], WINDOW_AT[1], WINDOW_AT[0] + WINDOW_SIZE[0], WINDOW_AT[1] + WINDOW_SIZE[1])
    router = _LocatingRouter(rect, page=None)
    worker = _tracking_worker(_busy_frame_with_window(WINDOW_AT), window_filter="")
    worker.router = router
    worker._grab_raw()
    worker._mss_ctx = _FakeMss(_busy_frame_with_window(WINDOW_AT, fill=(240, 245, 252)))

    worker._grab_raw()

    assert (router.locate_calls, router.verify_calls) == (2, 0)


def test_cached_window_rect_runs_full_search_when_window_moves_and_logs_decision(monkeypatch, caplog) -> None:
    monkeypatch.setattr("workers.capture.bper_capture_worker.capture_window", lambda _mon: None)
    monkeypatch.setattr("workers.capture.bper_capture_worker.find_window_rect", lambda _title: None)
    rect1 = (WINDOW_AT[0], WINDOW_AT[1], WINDOW_AT[0] + WINDOW_SIZE[0], WINDOW_AT[1] + WINDOW_SIZE[1])
    moved_at = (WINDOW_AT[0] + 80, WINDOW_AT[1] + 50)
    rect2 = (moved_at[0], moved_at[1], moved_at[0] + WINDOW_SIZE[0], moved_at[1] + WINDOW_SIZE[1])
    router = _LocatingRouter(rect1)
    worker = _tracking_worker(_busy_frame_with_window(WINDOW_AT), window_filter="")
    worker.router = router

    with caplog.at_level("INFO", logger="workers.capture.bper_capture_worker"):
        assert worker._grab_raw().size == WINDOW_SIZE
        router.rect = rect2
        worker._mss_ctx = _FakeMss(_busy_frame_with_window(moved_at))
        second = worker._grab_raw()

    assert second is not None and second.size == WINDOW_SIZE
    assert router.locate_calls == 2
    assert any(
        "screen_monitor.locate" in rec.message and "rect=" in rec.message and "score=" in rec.message
        for rec in caplog.records
    )


class _RecognizingRouter(_LocatingRouter):
    """A locating router that also names the whole frame by its examples (ADR 0071)."""

    def recognize_screen(self, image: Image.Image) -> Any:
        self.recognized_size = image.size
        return SimpleNamespace(
            identity=SimpleNamespace(application="bper-pef", page="screen 5"), similarity=0.83, votes=5,
        )


def test_what_the_whole_frame_shows_is_logged_beside_the_located_page(monkeypatch, caplog) -> None:
    monkeypatch.setattr("workers.capture.bper_capture_worker.capture_window", lambda _mon: None)
    monkeypatch.setattr("workers.capture.bper_capture_worker.find_window_rect", lambda _title: None)
    rect = (WINDOW_AT[0], WINDOW_AT[1], WINDOW_AT[0] + WINDOW_SIZE[0], WINDOW_AT[1] + WINDOW_SIZE[1])
    router = _RecognizingRouter(rect)
    frame = _busy_frame_with_window(WINDOW_AT)
    worker = _tracking_worker(frame, window_filter="")
    worker.router = router

    with caplog.at_level("INFO", logger="workers.capture.bper_capture_worker"):
        grabbed = worker._grab_raw()

    shown = [rec.getMessage() for rec in caplog.records if "screen_monitor.shows" in rec.message]
    assert shown == ["screen_monitor.shows application=bper-pef page=screen 5 similarity=0.83 votes=5 located=screen 1"]
    assert router.recognized_size == frame.size  # the whole frame, not the located window
    assert grabbed is not None and grabbed.size == WINDOW_SIZE  # the capture is framed as before


class _ObservingRouter(_RecognizingRouter):
    """A router that reads the whole frame once, by its examples and by its trained head (ADR 0071)."""

    def __init__(self, rect: tuple[int, int, int, int], *, with_examples: bool = True) -> None:
        super().__init__(rect)
        self.with_examples = with_examples
        self.observed = 0

    def observe_screen(self, image: Image.Image) -> Any:
        self.observed += 1
        reading = SimpleNamespace(
            identity=SimpleNamespace(application="bper-pef", page="screen 4"), share=0.4123,
            box=(0.25, 0.125, 0.75, 0.875),
        )
        return (super().recognize_screen(image) if self.with_examples else None), reading


def test_what_the_trained_head_reads_is_logged_beside_the_examples(monkeypatch, caplog) -> None:
    monkeypatch.setattr("workers.capture.bper_capture_worker.capture_window", lambda _mon: None)
    monkeypatch.setattr("workers.capture.bper_capture_worker.find_window_rect", lambda _title: None)
    rect = (WINDOW_AT[0], WINDOW_AT[1], WINDOW_AT[0] + WINDOW_SIZE[0], WINDOW_AT[1] + WINDOW_SIZE[1])
    router = _ObservingRouter(rect)
    frame = _busy_frame_with_window(WINDOW_AT)
    worker = _tracking_worker(frame, window_filter="")
    worker.router = router

    with caplog.at_level("INFO", logger="workers.capture.bper_capture_worker"):
        grabbed = worker._grab_raw()

    messages = [rec.getMessage() for rec in caplog.records]
    assert "screen_monitor.head application=bper-pef page=screen 4 share=0.41 box=0.25,0.12,0.75,0.88 located=screen 1" \
        in messages
    assert "screen_monitor.shows application=bper-pef page=screen 5 similarity=0.83 votes=5 located=screen 1" in messages
    assert router.observed == 1 and router.recognized_size == frame.size  # one reading of the whole frame
    assert grabbed is not None and grabbed.size == WINDOW_SIZE  # the capture is framed as before


def test_the_trained_head_is_logged_without_screen_examples(monkeypatch, caplog) -> None:
    monkeypatch.setattr("workers.capture.bper_capture_worker.capture_window", lambda _mon: None)
    monkeypatch.setattr("workers.capture.bper_capture_worker.find_window_rect", lambda _title: None)
    rect = (WINDOW_AT[0], WINDOW_AT[1], WINDOW_AT[0] + WINDOW_SIZE[0], WINDOW_AT[1] + WINDOW_SIZE[1])
    worker = _tracking_worker(_busy_frame_with_window(WINDOW_AT), window_filter="")
    worker.router = _ObservingRouter(rect, with_examples=False)

    with caplog.at_level("INFO", logger="workers.capture.bper_capture_worker"):
        worker._grab_raw()

    assert [rec for rec in caplog.records if "screen_monitor.head" in rec.message]
    assert not [rec for rec in caplog.records if "screen_monitor.shows" in rec.message]


class _FailingObserver(_LocatingRouter):
    """A router whose whole-screen observation fails."""

    def observe_screen(self, image: Image.Image) -> Any:
        raise ValueError("operands could not be broadcast together")


def test_a_failing_observation_changes_no_capture(monkeypatch, caplog) -> None:
    monkeypatch.setattr("workers.capture.bper_capture_worker.capture_window", lambda _mon: None)
    monkeypatch.setattr("workers.capture.bper_capture_worker.find_window_rect", lambda _title: None)
    rect = (WINDOW_AT[0], WINDOW_AT[1], WINDOW_AT[0] + WINDOW_SIZE[0], WINDOW_AT[1] + WINDOW_SIZE[1])
    worker = _tracking_worker(_busy_frame_with_window(WINDOW_AT), window_filter="")
    worker.router = _FailingObserver(rect)

    with caplog.at_level("INFO", logger="workers.capture.bper_capture_worker"):
        grabbed = worker._grab_raw()

    assert grabbed is not None and grabbed.size == WINDOW_SIZE  # framed on the located window, as without it
    assert any("screen_monitor.observe failed" in rec.getMessage() for rec in caplog.records)


def test_a_router_without_screen_examples_logs_no_screen(monkeypatch, caplog) -> None:
    monkeypatch.setattr("workers.capture.bper_capture_worker.capture_window", lambda _mon: None)
    monkeypatch.setattr("workers.capture.bper_capture_worker.find_window_rect", lambda _title: None)
    rect = (WINDOW_AT[0], WINDOW_AT[1], WINDOW_AT[0] + WINDOW_SIZE[0], WINDOW_AT[1] + WINDOW_SIZE[1])
    worker = _tracking_worker(_busy_frame_with_window(WINDOW_AT), window_filter="")
    worker.router = _LocatingRouter(rect)

    with caplog.at_level("INFO", logger="workers.capture.bper_capture_worker"):
        grabbed = worker._grab_raw()

    assert grabbed is not None and grabbed.size == WINDOW_SIZE
    assert not [rec for rec in caplog.records if "screen_monitor.shows" in rec.message]
    assert not [rec for rec in caplog.records if "screen_monitor.head" in rec.message]


def test_partial_window_is_recognized_without_acquiring_until_uncovered(monkeypatch) -> None:
    monkeypatch.setattr("workers.capture.bper_capture_worker.capture_window", lambda _mon: None)
    monkeypatch.setattr("workers.capture.bper_capture_worker.find_window_rect", lambda _title: None)
    clock = SimpleNamespace(now=1000.0)
    monkeypatch.setattr("workers.capture.bper_capture_worker.time.time", lambda: clock.now)

    ingested: list[dict[str, Any]] = []
    client = SimpleNamespace(
        tracks_practice_selection=False,
        ingest_frame=lambda **kw: (ingested.append(kw), len(ingested) - 1)[1],
    )
    partial_rect = (0, WINDOW_AT[1], WINDOW_SIZE[0] - 80, WINDOW_AT[1] + WINDOW_SIZE[1])
    full_rect = (WINDOW_AT[0], WINDOW_AT[1], WINDOW_AT[0] + WINDOW_SIZE[0], WINDOW_AT[1] + WINDOW_SIZE[1])

    QCoreApplication.instance() or QCoreApplication([])
    cfg = _FakeConfig()
    cfg.window_title_contains = ""
    worker = BPERCaptureWorker(cfg, lambda: "job", api_client=client)
    worker._load_registry()
    router = _LocatingRouter(partial_rect, partial=True, clipped_sides=("left",))
    worker.router = router
    worker._router_ready = True
    worker._mss_ctx = _FakeMss(_busy_frame_with_window((0, WINDOW_AT[1])))

    states: list[dict[str, Any]] = []
    worker.navigation_changed.connect(lambda _job, state: states.append(state))

    worker._capture_once()
    clock.now += 5.0
    worker._capture_once()

    assert states[-1]["status"] == "partial"
    assert states[-1]["current_page"] == worker.registry.resolve("screen 1").name
    assert "Scoprila" in states[-1]["action"]
    assert ingested == []
    assert router.aligned_calls >= 1

    # Uncover the window: next stable observation acquires normally.
    router.rect = full_rect
    router.partial = False
    router.clipped_sides = ()
    worker._mss_ctx = _FakeMss(_busy_frame_with_window(WINDOW_AT, fill=(242, 246, 252)))
    clock.now += 1.0
    worker._capture_once()
    clock.now += 5.0
    worker._capture_once()

    assert len(ingested) == 1
    assert ingested[0]["page_type"] == worker.registry.resolve("screen 1").name


# ------------------------------------ reuse of locate_window verdict and digest

class _CountingPageClassifier:
    """Real DINOv3 window localization over deterministic verdicts."""

    from dinov3_router import DINOv3PageClassifier as _Base

    locate_window = _Base.locate_window

    def __init__(
        self,
        verdicts_by_size: dict[tuple[int, int], Any],
        *,
        sweep_box: tuple[int, int, int, int] | None = None,
        aligned_verdict: Any = None,
    ) -> None:
        self._disabled = False
        self.model = object()
        self._patch_detector = object()
        self._os_viewport = None
        self._verdicts_by_size = verdicts_by_size
        self._sweep_box = sweep_box
        self._aligned_verdict = aligned_verdict
        self.classify_calls: list[tuple[int, int]] = []
        self.aligned_calls: list[tuple[tuple[int, int], tuple[str, ...]]] = []

    def classify_detailed(self, image: Image.Image) -> Any:
        self.classify_calls.append(image.size)
        return self._verdicts_by_size[image.size]

    def _sweep_content_box(self, _image: Image.Image) -> tuple[float, tuple[int, int, int, int]] | None:
        if self._sweep_box is None:
            return None
        return (0.85, self._sweep_box)

    def classify_detailed_aligned(self, image: Image.Image, clipped_sides: tuple[str, ...] = ()) -> Any:
        if not clipped_sides:
            return self.classify_detailed(image)
        self.aligned_calls.append((image.size, clipped_sides))
        return self._aligned_verdict if self._aligned_verdict is not None else self._verdicts_by_size[image.size]


def test_capture_once_reuses_direct_os_window_verdict_without_reclassifying(monkeypatch) -> None:
    from frame_normalize import CaptureWindow
    from llm_router import MLPageRouter
    from page_classifier import Classification

    chrome_rect = (100, 50, 1100, 850)
    chrome = CaptureWindow(42, 9999, "Nuova PEF 3.0", chrome_rect, "Chrome_WidgetWin_1")
    monkeypatch.setattr("workers.capture.bper_capture_worker.capture_window", lambda _mon: chrome)

    verdict = Classification(
        label="screen 4", score=0.88, margin=0.31, runner_up="screen 5", rejected_by=None, reject_margin=0.42
    )
    clf = _CountingPageClassifier({(1000, 800): verdict}, sweep_box=None)
    worker = _tracking_worker(_maximized_app(), window_filter="")
    worker._load_registry()
    worker.router = MLPageRouter(Path("unused"), classifier=clf)
    worker._router_ready = True

    states: list[dict[str, Any]] = []
    worker.navigation_changed.connect(lambda _job, state: states.append(state))

    worker._capture_once()

    assert clf.classify_calls == [(1000, 800)]
    assert states[-1]["current_page"] == worker.registry.resolve("screen 4").name
    assert states[-1]["route_result"].margin == 0.31
    assert states[-1]["route_result"].runner_up == "screen 5"


def test_capture_once_reuses_localized_rejection_reason_without_reclassifying(monkeypatch) -> None:
    from frame_normalize import CaptureWindow
    from llm_router import MLPageRouter
    from page_classifier import Classification

    vdi = CaptureWindow(77, 4444, "Remote Desktop", (0, 0, MONITOR["width"], MONITOR["height"]), "TscShellContainerClass")
    monkeypatch.setattr("workers.capture.bper_capture_worker.capture_window", lambda _mon: vdi)

    outer_uncertain = Classification(
        label=None, score=0.32, margin=0.04, runner_up="screen 1", rejected_by=None, reject_margin=0.02
    )
    inner_rejected = Classification(
        label=None,
        score=0.42,
        margin=0.12,
        runner_up="screen 1",
        rejected_by="SCARTO-altro-applicativo",
        reject_margin=-0.15,
    )
    sweep_box = (
        WINDOW_AT[0] + 30,
        WINDOW_AT[1] + 30,
        WINDOW_AT[0] + WINDOW_SIZE[0] - 30,
        WINDOW_AT[1] + WINDOW_SIZE[1] - 30,
    )
    clf = _CountingPageClassifier(
        {(MONITOR["width"], MONITOR["height"]): outer_uncertain, WINDOW_SIZE: inner_rejected},
        sweep_box=sweep_box,
    )
    worker = _tracking_worker(_busy_frame_with_window(WINDOW_AT), window_filter="")
    worker._load_registry()
    worker.router = MLPageRouter(Path("unused"), classifier=clf)
    worker._router_ready = True

    states: list[dict[str, Any]] = []
    worker.navigation_changed.connect(lambda _job, state: states.append(state))

    worker._capture_once()

    assert clf.classify_calls.count(WINDOW_SIZE) == 1
    assert states[-1]["status"] == "paused"


def test_capture_once_reclassifies_when_final_crop_clamps_located_rect(monkeypatch) -> None:
    from page_classifier import Classification, WindowLocation

    monkeypatch.setattr("workers.capture.bper_capture_worker.capture_window", lambda _mon: None)
    monkeypatch.setattr("workers.capture.bper_capture_worker.find_window_rect", lambda _title: None)

    out_of_bounds_rect = (-20, WINDOW_AT[1], WINDOW_SIZE[0] - 20, WINDOW_AT[1] + WINDOW_SIZE[1])
    stale_verdict = Classification("screen 4", 0.91, 0.30, "screen 5", None, 0.40)

    class _ClampedRouter:
        def __init__(self) -> None:
            self.route_sizes: list[tuple[int, int]] = []

        def locate_window(self, _img: Image.Image, *, within_os_window: bool = False) -> WindowLocation:
            return WindowLocation(
                rect=out_of_bounds_rect,
                page="screen 4",
                score=0.91,
                sweep_score=0.80,
                reason="localized",
                verdict=stale_verdict,
                verdict_clipped_sides=(),
            )

        def route(self, img: Image.Image) -> Any:
            self.route_sizes.append(img.size)
            return SimpleNamespace(page_type="screen 1", confidence=0.86, fields={}, reason=None)

    router = _ClampedRouter()
    worker = _tracking_worker(_busy_frame_with_window((0, WINDOW_AT[1])), window_filter="")
    worker._load_registry()
    worker.router = router
    worker._router_ready = True

    worker._capture_once()

    assert router.route_sizes == [(WINDOW_SIZE[0] - 20, WINDOW_SIZE[1])]


def test_capture_once_reclassifies_when_clipped_sides_differ_from_verdict(monkeypatch) -> None:
    from page_classifier import Classification, WindowLocation

    monkeypatch.setattr("workers.capture.bper_capture_worker.capture_window", lambda _mon: None)
    monkeypatch.setattr("workers.capture.bper_capture_worker.find_window_rect", lambda _title: None)
    clock = SimpleNamespace(now=1000.0)
    monkeypatch.setattr("workers.capture.bper_capture_worker.time.time", lambda: clock.now)
    partial_rect = (0, WINDOW_AT[1], WINDOW_SIZE[0] - 80, WINDOW_AT[1] + WINDOW_SIZE[1])
    aligned = Classification("screen 1", 0.89, 0.25, "screen 2", None, 0.30)
    unaligned = Classification("screen 4", 0.75, 0.11, "screen 5", None, 0.14)

    class _PartialRevalidatingRouter:
        def __init__(self) -> None:
            self.verify_calls = 0
            self.aligned_calls = 0

        def locate_window(self, _img: Image.Image, *, within_os_window: bool = False) -> WindowLocation:
            return WindowLocation(
                rect=partial_rect,
                page="screen 1",
                score=0.89,
                sweep_score=0.82,
                reason="localized",
                partial=True,
                clipped_sides=("left",),
                verdict=aligned,
                verdict_clipped_sides=("left",),
            )

        def verify_window(self, _img: Image.Image) -> Classification:
            self.verify_calls += 1
            return unaligned

        def route_aligned(self, _img: Image.Image, clipped_sides: tuple[str, ...]) -> Any:
            assert clipped_sides == ("left",)
            self.aligned_calls += 1
            return SimpleNamespace(page_type="screen 1", confidence=0.90, fields={}, reason=None)

        def route(self, _img: Image.Image) -> Any:
            raise AssertionError("unaligned route must not run on a clipped window")

    router = _PartialRevalidatingRouter()
    # Paste at x=-80 so the window's true right edge sits at partial_rect[2] and edges_hold() is True.
    worker = _tracking_worker(_busy_frame_with_window((-80, WINDOW_AT[1])), window_filter="")
    worker._load_registry()
    worker.router = router
    worker._router_ready = True

    worker._capture_once()
    assert router.aligned_calls == 0

    # Inner pixels change while the clipped window edges stay in place: verify_window runs unaligned,
    # so _detect_page must re-run route_aligned("left") instead of reusing the unaligned verdict.
    clock.now += 2.0
    worker._mss_ctx = _FakeMss(_busy_frame_with_window((-80, WINDOW_AT[1]), fill=(240, 245, 252)))
    worker._capture_once()

    assert router.verify_calls == 1
    assert router.aligned_calls == 1


def test_capture_once_hashes_located_window_pixels_only_once(monkeypatch) -> None:
    import hashlib as _hashlib
    from page_classifier import Classification, WindowLocation

    monkeypatch.setattr("workers.capture.bper_capture_worker.capture_window", lambda _mon: None)
    monkeypatch.setattr("workers.capture.bper_capture_worker.find_window_rect", lambda _title: None)

    rect = (WINDOW_AT[0], WINDOW_AT[1], WINDOW_AT[0] + WINDOW_SIZE[0], WINDOW_AT[1] + WINDOW_SIZE[1])
    frame = _busy_frame_with_window(WINDOW_AT)
    expected_crop_bytes = frame.crop(rect).tobytes()
    real_blake2b = _hashlib.blake2b
    crop_hashes = 0

    def counting_blake2b(data: bytes = b"", *args: Any, **kwargs: Any) -> Any:
        nonlocal crop_hashes
        if data == expected_crop_bytes:
            crop_hashes += 1
        return real_blake2b(data, *args, **kwargs)

    monkeypatch.setattr("workers.capture.bper_capture_worker.hashlib.blake2b", counting_blake2b)

    verdict = Classification("screen 1", 0.91, 0.28, "screen 2", None, 0.35)

    class _SinglePassRouter:
        def locate_window(self, _img: Image.Image, *, within_os_window: bool = False) -> WindowLocation:
            return WindowLocation(
                rect=rect,
                page="screen 1",
                score=0.91,
                sweep_score=0.84,
                reason="localized",
                verdict=verdict,
                verdict_clipped_sides=(),
            )

        def route(self, _img: Image.Image) -> Any:
            return SimpleNamespace(page_type="screen 1", confidence=0.91, fields={}, reason=None)

    worker = _tracking_worker(frame, window_filter="")
    worker._load_registry()
    worker.router = _SinglePassRouter()
    worker._router_ready = True

    worker._capture_once()

    assert crop_hashes == 1


def test_capture_once_reuses_verify_window_verdict_on_unclipped_stationary_window(monkeypatch) -> None:
    from page_classifier import Classification, WindowLocation

    monkeypatch.setattr("workers.capture.bper_capture_worker.capture_window", lambda _mon: None)
    monkeypatch.setattr("workers.capture.bper_capture_worker.find_window_rect", lambda _title: None)
    clock = SimpleNamespace(now=1000.0)
    monkeypatch.setattr("workers.capture.bper_capture_worker.time.time", lambda: clock.now)

    rect = (WINDOW_AT[0], WINDOW_AT[1], WINDOW_AT[0] + WINDOW_SIZE[0], WINDOW_AT[1] + WINDOW_SIZE[1])
    first_verdict = Classification("screen 1", 0.90, 0.25, "screen 2", None, 0.30)
    second_verdict = Classification("screen 4", 0.88, 0.29, "screen 5", None, 0.35)

    class _UnclippedRevalidatingRouter:
        def __init__(self) -> None:
            self.verify_calls = 0
            self.route_calls = 0

        def locate_window(self, _img: Image.Image, *, within_os_window: bool = False) -> WindowLocation:
            return WindowLocation(
                rect=rect,
                page="screen 1",
                score=0.90,
                sweep_score=0.84,
                reason="localized",
                verdict=first_verdict,
                verdict_clipped_sides=(),
            )

        def verify_window(self, _img: Image.Image) -> Classification:
            self.verify_calls += 1
            return second_verdict

        def route(self, _img: Image.Image) -> Any:
            self.route_calls += 1
            return SimpleNamespace(page_type="screen 4", confidence=0.88, fields={}, reason=None)

    router = _UnclippedRevalidatingRouter()
    worker = _tracking_worker(_busy_frame_with_window(WINDOW_AT), window_filter="")
    worker._load_registry()
    worker.router = router
    worker._router_ready = True
    states: list[dict[str, Any]] = []
    worker.navigation_changed.connect(lambda _job, state: states.append(state))

    worker._capture_once()
    clock.now += 2.0
    worker._mss_ctx = _FakeMss(_busy_frame_with_window(WINDOW_AT, fill=(240, 245, 252)))
    worker._capture_once()

    assert router.verify_calls == 1
    assert router.route_calls == 0
    assert states[-1]["current_page"] == worker.registry.resolve("screen 4").name
    assert states[-1]["route_result"].margin == 0.29


def test_capture_once_reclassifies_clipped_rejected_nested_window(monkeypatch) -> None:
    from frame_normalize import CaptureWindow
    from llm_router import MLPageRouter
    from page_classifier import Classification

    vdi = CaptureWindow(77, 4444, "Remote Desktop", (0, 0, MONITOR["width"], MONITOR["height"]), "TscShellContainerClass")
    monkeypatch.setattr("workers.capture.bper_capture_worker.capture_window", lambda _mon: vdi)

    # Paste window shifted past the right edge of the monitor so assess_visibility marks clipped_sides=("right",).
    clipped_x = MONITOR["width"] - (WINDOW_SIZE[0] - 80)
    clipped_size = (WINDOW_SIZE[0] - 80, WINDOW_SIZE[1])
    frame = _busy_frame_with_window((clipped_x, WINDOW_AT[1]))
    sweep_box = (
        clipped_x + 30,
        WINDOW_AT[1] + 30,
        MONITOR["width"] - 20,
        WINDOW_AT[1] + WINDOW_SIZE[1] - 30,
    )
    outer_uncertain = Classification(None, 0.30, 0.03, "screen 1", None, 0.01)
    aligned_rejected = Classification(None, 0.42, 0.12, "screen 1", "SCARTO-fuori-processo", -0.15)
    unaligned_rejected = Classification(None, 0.41, 0.10, "screen 1", "SCARTO-fuori-processo", -0.12)

    clf = _CountingPageClassifier(
        {(MONITOR["width"], MONITOR["height"]): outer_uncertain, clipped_size: unaligned_rejected},
        sweep_box=sweep_box,
        aligned_verdict=aligned_rejected,
    )
    worker = _tracking_worker(frame, window_filter="")
    worker._load_registry()
    worker.router = MLPageRouter(Path("unused"), classifier=clf)
    worker._router_ready = True

    worker._capture_once()

    # locate_window classified with align_sides=("right",) while WindowLocation cleared clipped_sides to (),
    # so _detect_page must re-run unaligned classify_detailed() on the cropped window.
    assert any(sides == ("right",) for _size, sides in clf.aligned_calls)
    assert clf.classify_calls.count(clipped_size) == 1


def test_manual_capture_does_not_retain_prepared_frame_in_memory(monkeypatch) -> None:
    import gc
    import weakref
    from page_classifier import Classification, WindowLocation

    monkeypatch.setattr("workers.capture.bper_capture_worker.capture_window", lambda _mon: None)
    monkeypatch.setattr("workers.capture.bper_capture_worker.find_window_rect", lambda _title: None)

    rect = (WINDOW_AT[0], WINDOW_AT[1], WINDOW_AT[0] + WINDOW_SIZE[0], WINDOW_AT[1] + WINDOW_SIZE[1])
    verdict = Classification("screen 1", 0.91, 0.28, "screen 2", None, 0.35)

    class _Locator:
        def locate_window(self, _img: Image.Image, *, within_os_window: bool = False) -> WindowLocation:
            return WindowLocation(rect, "screen 1", 0.91, 0.84, "localized", verdict=verdict, verdict_clipped_sides=())

        def route(self, _img: Image.Image) -> Any:
            return SimpleNamespace(page_type="screen 1", confidence=0.91, fields={}, reason=None)

    worker = _tracking_worker(_busy_frame_with_window(WINDOW_AT), window_filter="")
    worker._load_registry()
    worker.router = _Locator()
    worker._router_ready = True
    worker.api_client = SimpleNamespace(tracks_practice_selection=False, ingest_frame=lambda **_kw: 0)

    grabbed_refs: list[weakref.ReferenceType[Image.Image]] = []
    real_grab = worker._grab_raw

    def spy_grab() -> Image.Image | None:
        img = real_grab()
        if img is not None:
            grabbed_refs.append(weakref.ref(img))
        return img

    monkeypatch.setattr(worker, "_grab_raw", spy_grab)

    msg = worker._execute_manual_capture(worker.registry.resolve("screen 1").name)
    gc.collect()

    assert "accodato" in msg.lower()
    assert len(grabbed_refs) == 1
    assert grabbed_refs[0]() is None




# ------------------------------------------------- the screen head decides (ADR 0071)

WINDOW_RECT = (WINDOW_AT[0], WINDOW_AT[1], WINDOW_AT[0] + WINDOW_SIZE[0], WINDOW_AT[1] + WINDOW_SIZE[1])
# Where the window of _busy_frame_with_window(WINDOW_AT) is, in fractions of the monitor.
WINDOW_BOX = (
    WINDOW_RECT[0] / MONITOR["width"], WINDOW_RECT[1] / MONITOR["height"],
    WINDOW_RECT[2] / MONITOR["width"], WINDOW_RECT[3] / MONITOR["height"],
)


class _DecidingRouter(_LocatingRouter):
    """A router whose trained head reads every frame and decides what is acquired (ADR 0071)."""

    def __init__(
        self,
        rect: tuple[int, int, int, int] | None = WINDOW_RECT,
        *,
        application: str | None = "bper-pef",
        page: str | None = "screen 4",
        box: tuple[float, float, float, float] | None = WINDOW_BOX,
        has_head: bool = True,
    ) -> None:
        super().__init__(rect, page="screen 1")
        self.reading = SimpleNamespace(
            identity=SimpleNamespace(application=application, page=page), share=0.61, box=box,
        )
        self.has_head = has_head
        self.observed: list[tuple[int, int]] = []
        self.route_calls = 0
        self.failing = False

    def reads_screen_head(self) -> bool:
        return self.has_head

    def observe_screen(self, image: Image.Image) -> Any:
        self.observed.append(image.size)
        if self.failing:
            raise ValueError("operands could not be broadcast together")
        return None, self.reading

    def route(self, _img: Image.Image) -> Any:
        self.route_calls += 1
        return super().route(_img)

    def route_aligned(self, _img: Image.Image, clipped_sides: tuple[str, ...]) -> Any:
        self.route_calls += 1
        return super().route_aligned(_img, clipped_sides)


def _deciding_worker(monkeypatch, router: _DecidingRouter, frame: Image.Image | None = None) -> Any:
    """A worker on a monitor with no window the system names, whose router is `router`, and its clock."""
    monkeypatch.setattr("workers.capture.bper_capture_worker.capture_window", lambda _mon: None)
    monkeypatch.setattr("workers.capture.bper_capture_worker.find_window_rect", lambda _title: None)
    clock = SimpleNamespace(now=1000.0)
    monkeypatch.setattr("workers.capture.bper_capture_worker.time.time", lambda: clock.now)
    QCoreApplication.instance() or QCoreApplication([])
    cfg = _FakeConfig()
    cfg.window_title_contains = ""
    worker = BPERCaptureWorker(cfg, lambda: "job")
    worker.ingested = []
    worker.api_client = SimpleNamespace(
        ingest_frame=lambda **kw: (worker.ingested.append(kw["page_type"]), len(worker.ingested) - 1)[1],
    )
    worker._load_registry()
    worker.router = router
    worker._router_ready = True
    worker._mss_ctx = _FakeMss(frame if frame is not None else _busy_frame_with_window(WINDOW_AT))
    worker.clock = clock
    worker.alerts = []
    worker.alert.connect(lambda *args: worker.alerts.append(args))
    return worker


def _hold(worker: Any) -> None:
    """Show the same screen long enough for a stable view."""
    worker._capture_once()
    worker.clock.now += 5.0
    worker._capture_once()


def test_a_page_the_head_names_is_acquired_without_asking_the_router(monkeypatch) -> None:
    router = _DecidingRouter(page="screen 4")
    worker = _deciding_worker(monkeypatch, router)

    _hold(worker)

    assert worker.ingested == [worker.registry.resolve("screen 4").name]
    assert (router.route_calls, router.locate_calls) == (0, 0)


def test_the_head_box_is_snapped_to_the_window_edges(monkeypatch) -> None:
    # The head sees the page by patches of 16 pixels of a picture 512 wide: its box is coarse, the window is not.
    coarse = (WINDOW_BOX[0] + 0.03, WINDOW_BOX[1] - 0.02, WINDOW_BOX[2] - 0.04, WINDOW_BOX[3] + 0.01)
    worker = _deciding_worker(monkeypatch, _DecidingRouter(box=coarse))

    grabbed = worker._grab_raw()

    assert grabbed is not None and grabbed.size == WINDOW_SIZE


def test_the_head_reads_the_whole_frame_the_locator_reads(monkeypatch) -> None:
    router = _DecidingRouter()
    worker = _deciding_worker(monkeypatch, router)

    worker._grab_raw()

    assert router.observed == [(MONITOR["width"], MONITOR["height"])]


def test_a_screen_the_head_reads_as_another_program_is_not_acquired_whatever_the_router_names(monkeypatch) -> None:
    router = _DecidingRouter(application=None, page=None, box=None)
    worker = _deciding_worker(monkeypatch, router)

    _hold(worker)

    assert worker.ingested == []
    assert router.locate_calls == 0  # nothing to frame: no search for a window
    assert worker._process_state == "paused"


def test_a_pef_screen_with_no_catalogue_page_is_outside_the_process(monkeypatch) -> None:
    from frame_normalize import CaptureWindow

    router = _DecidingRouter(page=None)
    worker = _deciding_worker(monkeypatch, router)
    browser = CaptureWindow(42, 9999, "Nuova PEF 3.0 - Google Chrome", (100, 50, 1100, 850), "Chrome_WidgetWin_1")
    monkeypatch.setattr("workers.capture.bper_capture_worker.capture_window", lambda _mon: browser)
    worker._tracks_selection = True

    _hold(worker)

    assert worker.ingested == []
    assert worker._last_route_reason == "SCARTO-fuori-processo"


def test_a_framing_that_disagrees_with_the_head_box_acquires_nothing(monkeypatch) -> None:
    # The head sees the page in a third of the window its edges frame: where the page is, is not proven.
    third = (WINDOW_BOX[0], WINDOW_BOX[1], WINDOW_BOX[0] + (WINDOW_BOX[2] - WINDOW_BOX[0]) / 3, WINDOW_BOX[3])
    router = _DecidingRouter(box=third)
    worker = _deciding_worker(monkeypatch, router)

    _hold(worker)

    assert worker.ingested == []
    assert worker._last_route_reason == "SCARTO-inquadratura-discorde"


def test_a_window_on_a_plain_desktop_is_read_and_framed_by_the_head(monkeypatch) -> None:
    router = _DecidingRouter()
    worker = _deciding_worker(monkeypatch, router, _monitor_with_window())

    grabbed = worker._grab_raw()

    assert router.observed == [(MONITOR["width"], MONITOR["height"])]
    assert grabbed is not None and grabbed.size == WINDOW_SIZE


def test_another_program_on_a_plain_desktop_is_not_acquired(monkeypatch) -> None:
    router = _DecidingRouter(application=None, page=None, box=None)
    worker = _deciding_worker(monkeypatch, router, _monitor_with_window())

    _hold(worker)

    assert worker.ingested == []


def test_an_unchanged_page_is_not_read_again_by_the_head(monkeypatch) -> None:
    router = _DecidingRouter()
    worker = _deciding_worker(monkeypatch, router)

    worker._grab_raw()
    worker._grab_raw()

    assert len(router.observed) == 1


def test_without_a_shipped_screen_head_nothing_is_acquired_automatically_and_the_operator_is_told(
    monkeypatch,
) -> None:
    router = _DecidingRouter(has_head=False)
    worker = _deciding_worker(monkeypatch, router)

    _hold(worker)

    assert worker.ingested == []
    head_alerts = [alert[:2] for alert in worker.alerts if alert[0] == "screen_head_unavailable"]
    assert head_alerts == [("screen_head_unavailable", "critical")]  # once, not at every frame


def test_a_failing_head_acquires_nothing_and_reads_again_at_the_next_attempt(monkeypatch, caplog) -> None:
    router = _DecidingRouter()
    router.failing = True
    worker = _deciding_worker(monkeypatch, router)

    with caplog.at_level("INFO", logger="workers.capture.bper_capture_worker"):
        _hold(worker)

    assert worker.ingested == []
    assert len(router.observed) == 2
    assert any("screen_monitor.observe failed" in rec.getMessage() for rec in caplog.records)


def test_the_decision_is_logged_with_the_framed_window(monkeypatch, caplog) -> None:
    worker = _deciding_worker(monkeypatch, _DecidingRouter(page="screen 4"))

    with caplog.at_level("INFO", logger="workers.capture.bper_capture_worker"):
        worker._grab_raw()

    assert "screen_monitor.decide application=bper-pef page=screen 4 share=0.61 box=0.17,0.17,0.67,0.70 reason=- " \
        "framed=(200, 150, 800, 630)" in [
        rec.getMessage() for rec in caplog.records
    ]


def test_a_manual_shot_is_taken_even_when_the_head_reads_another_program(monkeypatch) -> None:
    router = _DecidingRouter(application=None, page=None, box=None)
    worker = _deciding_worker(monkeypatch, router)

    feedback = worker._execute_manual_capture(worker.registry.resolve("screen 4").name)

    assert worker.ingested == [worker.registry.resolve("screen 4").name]
    assert feedback.startswith("Scatto accodato")


def _manual_shot(worker: Any) -> tuple[str, list[tuple[int, int]]]:
    """Take a manual shot of Elenco Soggetti; the feedback and the size of every frame acquired."""
    sizes: list[tuple[int, int]] = []
    acquire = worker._acquire

    def recording(job_id: str, raw: Image.Image, *args: Any) -> Any:
        sizes.append(raw.size)
        return acquire(job_id, raw, *args)

    worker._acquire = recording
    return worker._execute_manual_capture(worker.registry.resolve("screen 4").name), sizes


def test_a_manual_shot_without_a_screen_head_is_framed_on_the_window(monkeypatch) -> None:
    worker = _deciding_worker(monkeypatch, _DecidingRouter(has_head=False), _monitor_with_window())

    feedback, sizes = _manual_shot(worker)

    assert feedback.startswith("Scatto accodato")
    assert sizes == [WINDOW_SIZE]


def test_a_manual_shot_of_a_screen_the_head_does_not_name_is_framed_by_the_locator(monkeypatch) -> None:
    router = _DecidingRouter(application=None, page=None, box=None)
    worker = _deciding_worker(monkeypatch, router)

    feedback, sizes = _manual_shot(worker)

    assert feedback.startswith("Scatto accodato")
    assert sizes == [WINDOW_SIZE]
    assert router.locate_calls == 1


def test_without_a_screen_head_a_framed_window_is_not_acquired_automatically(monkeypatch) -> None:
    # On a plain desktop the window is framed without the head; with no head to read it, nothing is acquired.
    router = _DecidingRouter(has_head=False)
    worker = _deciding_worker(monkeypatch, router, _monitor_with_window())

    _hold(worker)

    assert worker.ingested == []
    assert (router.route_calls, worker._last_route_reason) == (0, "SCARTO-testa-non-disponibile")


def test_without_a_screen_head_the_operator_is_told_on_a_plain_desktop_too(monkeypatch, caplog) -> None:
    worker = _deciding_worker(monkeypatch, _DecidingRouter(has_head=False), _monitor_with_window())

    with caplog.at_level("INFO", logger="workers.capture.bper_capture_worker"):
        _hold(worker)

    head_alerts = [alert[:2] for alert in worker.alerts if alert[0] == "screen_head_unavailable"]
    assert head_alerts == [("screen_head_unavailable", "critical")]
    assert any(
        "screen_monitor.decide" in rec.getMessage() and "reason=SCARTO-testa-non-disponibile" in rec.getMessage()
        for rec in caplog.records
    )


def test_after_a_manual_shot_another_program_is_not_framed_by_the_locator(monkeypatch) -> None:
    router = _DecidingRouter(page="screen 4")
    worker = _deciding_worker(monkeypatch, router)
    worker._execute_manual_capture(worker.registry.resolve("screen 4").name)
    router.reading = SimpleNamespace(identity=SimpleNamespace(application=None, page=None), share=0.0, box=None)
    worker._mss_ctx = _FakeMss(_busy_frame_with_window(WINDOW_AT, fill=(240, 245, 252)))

    _hold(worker)

    assert worker.ingested == [worker.registry.resolve("screen 4").name]  # the manual shot only
    assert router.locate_calls == 0
    assert worker._process_state == "paused"


def test_a_manual_shot_not_taken_does_not_leave_the_previous_page_on_new_pixels(monkeypatch) -> None:
    router = _DecidingRouter(page="screen 4")
    worker = _deciding_worker(monkeypatch, router)
    worker._tracks_selection = True
    worker._capture_once()  # the head names screen 4 in the window
    worker._rechecking_after_lock = True  # capture just resumed after a lock: a list view is not taken
    router.reading = SimpleNamespace(identity=SimpleNamespace(application=None, page=None), share=0.0, box=None)
    worker._mss_ctx = _FakeMss(_busy_frame_with_window(WINDOW_AT, fill=(240, 245, 252)))
    feedback = worker._execute_manual_capture(worker.registry.resolve("screen 1").name)

    _hold(worker)

    assert not feedback.startswith("Scatto accodato")
    assert worker.ingested == []  # the new pixels are read by the head, which names no page


def test_a_new_page_in_the_same_window_is_read_again_by_the_head(monkeypatch) -> None:
    router = _DecidingRouter(page="screen 4")
    worker = _deciding_worker(monkeypatch, router)
    _hold(worker)
    router.reading = SimpleNamespace(
        identity=SimpleNamespace(application="bper-pef", page="screen 5"), share=0.58, box=WINDOW_BOX,
    )
    worker._mss_ctx = _FakeMss(_busy_frame_with_window(WINDOW_AT, fill=(240, 245, 252)))

    _hold(worker)

    assert len(router.observed) == 2
    assert worker.ingested == [worker.registry.resolve("screen 4").name, worker.registry.resolve("screen 5").name]


def test_a_new_page_in_a_window_whose_edges_hold_keeps_the_window(monkeypatch) -> None:
    router = _DecidingRouter()
    worker = _deciding_worker(monkeypatch, router)
    worker._grab_raw()
    snapped: list[Any] = []
    monkeypatch.setattr(
        "workers.capture.bper_capture_worker.frame_window_in_work_area",
        lambda *args: snapped.append(args) or ((0, 0, 10, 10), SimpleNamespace(partial=False)),
    )
    worker._mss_ctx = _FakeMss(_busy_frame_with_window(WINDOW_AT, fill=(240, 245, 252)))

    grabbed = worker._grab_raw()

    assert grabbed is not None and grabbed.size == WINDOW_SIZE
    assert snapped == []  # framed by the window already found, not snapped again


PANEL = 28  # a desktop panel along the top of the monitor, as wide as the monitor


def _monitor_with_a_top_panel(window: Image.Image, at: tuple[int, int]) -> Image.Image:
    frame = Image.new("RGB", (MONITOR["width"], MONITOR["height"]), DESKTOP)
    frame.paste(Image.new("RGB", (MONITOR["width"], PANEL), (246, 245, 244)), (0, 0))
    frame.paste(Image.new("RGB", (18, 16), (60, 120, 200)), (8, 6))
    frame.paste(window, at)
    return frame


def _browser(size: tuple[int, int]) -> Image.Image:
    """A browser window: tab strip and toolbar on top, a page with a scroll bar along its right side."""
    window = _page(size, (252, 251, 249))
    window.paste(Image.new("RGB", (size[0], 40), (211, 227, 253)), (0, 0))
    window.paste(Image.new("RGB", (size[0], 46), (255, 255, 255)), (0, 40))
    window.paste(Image.new("RGB", (size[0], 2), (200, 200, 200)), (0, 86))
    window.paste(Image.new("RGB", (14, size[1] - 88), (225, 225, 225)), (size[0] - 14, 88))
    return window


def _box_of(rect: tuple[int, int, int, int]) -> tuple[float, float, float, float]:
    width, height = MONITOR["width"], MONITOR["height"]
    return (rect[0] / width, rect[1] / height, rect[2] / width, rect[3] / height)


def test_a_wide_window_right_under_a_top_panel_is_acquired(monkeypatch) -> None:
    size = (MONITOR["width"] - 40, 760)
    router = _DecidingRouter(box=_box_of((20, PANEL + 60, 20 + size[0], PANEL + size[1])))
    worker = _deciding_worker(monkeypatch, router, _monitor_with_a_top_panel(_browser(size), (20, PANEL)))

    _hold(worker)

    assert worker.ingested == [worker.registry.resolve("screen 4").name]


def test_a_maximized_window_under_a_top_panel_is_acquired(monkeypatch) -> None:
    size = (MONITOR["width"], MONITOR["height"] - PANEL)
    router = _DecidingRouter(box=_box_of((0, PANEL + 60, size[0], MONITOR["height"])))
    worker = _deciding_worker(monkeypatch, router, _monitor_with_a_top_panel(_browser(size), (0, PANEL)))

    _hold(worker)

    assert worker.ingested == [worker.registry.resolve("screen 4").name]


def test_a_window_cut_by_the_monitor_edge_is_not_acquired_until_uncovered(monkeypatch) -> None:
    at = (MONITOR["width"] - WINDOW_SIZE[0] // 2, WINDOW_AT[1])
    box = (at[0] / MONITOR["width"], WINDOW_BOX[1], 1.0, WINDOW_BOX[3])
    worker = _deciding_worker(monkeypatch, _DecidingRouter(box=box), _busy_frame_with_window(at))

    _hold(worker)
    worker.clock.now += 5.0
    worker._capture_once()

    assert worker.ingested == []
    assert worker._window_partial and "right" in worker._window_clipped_sides


def test_a_framing_that_disagrees_inside_a_window_the_system_names_acquires_nothing(monkeypatch) -> None:
    from frame_normalize import CaptureWindow

    router = _DecidingRouter(box=(0.3, 0.3, 0.45, 0.7))
    worker = _deciding_worker(monkeypatch, router)
    browser = CaptureWindow(42, 9999, "Nuova PEF 3.0 - Google Chrome", (100, 50, 1100, 850), "Chrome_WidgetWin_1")
    monkeypatch.setattr("workers.capture.bper_capture_worker.capture_window", lambda _mon: browser)
    worker._tracks_selection = True

    _hold(worker)

    assert router.observed[0] == (1000, 800)  # the window the system names, not the monitor
    assert worker.ingested == []
    assert worker._last_route_reason == "SCARTO-inquadratura-discorde"


def test_the_ml_router_lets_its_classifier_head_decide(monkeypatch) -> None:
    from llm_router import MLPageRouter
    from screen_head import ScreenReading
    from screen_identity import ScreenIdentity

    class _HeadClassifier:
        def reads_screen_head(self) -> bool:
            return True

        def observe_screen(self, _image: Image.Image) -> Any:
            return None, ScreenReading(ScreenIdentity("bper-pef", "screen 9"), 0.7, WINDOW_BOX)

        def classify(self, _image: Image.Image) -> Any:
            raise AssertionError("the router is not asked when the head decides")

    worker = _deciding_worker(monkeypatch, _DecidingRouter())
    worker.router = MLPageRouter(Path("unused"), classifier=_HeadClassifier())

    _hold(worker)

    assert worker.ingested == [worker.registry.resolve("screen 9").name]


@pytest.mark.parametrize(("actual", "predicted", "bounds"), [
    (9, 5, (0, 246, 1066, 697)),
    (4, 5, (164, 287, 1230, 697)),
    (5, 9, (0, 200, 1080, 600)),
])
def test_the_visible_detail_corrects_a_conflicting_head_on_a_small_desktop(
    monkeypatch: Any, actual: int, predicted: int, bounds: tuple[int, int, int, int],
) -> None:
    frame = Image.open(Path(__file__).parent / "fixtures" / "desktop" / f"detail-{actual}.png").convert("RGB")
    left, top, right, bottom = bounds
    box = (left / frame.width, top / frame.height, right / frame.width, bottom / frame.height)
    router = _DecidingRouter(page=f"screen {predicted}", box=box)
    worker = _deciding_worker(monkeypatch, router, frame)

    _hold(worker)

    assert worker.ingested == [worker.registry.resolve(f"screen {actual}").name]


@pytest.mark.parametrize(("frame_id", "predicted"), [(2052, 5), (2053, 9), (2054, 5), (2056, 9)])
def test_active_istruttoria_tab_stops_a_conflicting_head_before_enqueue(
    monkeypatch: Any, frame_id: int, predicted: int,
) -> None:
    import json

    root = Path(__file__).parents[1] / "data" / "desktop-multiapp"
    with (root / "manifest.jsonl").open(encoding="utf-8") as records:
        row = next(r for r in map(json.loads, records) if r["id"] == f"desktop-{frame_id:06}")
    assert row["vista"] == "instruction" and row["uso"] == "addestramento"
    frame = Image.open(root / row["file"]).convert("RGB")
    left, top, right, bottom = row["viewport_box"]
    box = (left / frame.width, top / frame.height, right / frame.width, bottom / frame.height)
    worker = _deciding_worker(monkeypatch, _DecidingRouter(page=f"screen {predicted}", box=box), frame)

    _hold(worker)

    assert worker.ingested == []
    assert worker._last_route_reason == "SCARTO-fuori-processo"


def test_a_visible_detail_cannot_promote_a_rejected_screen(monkeypatch: Any) -> None:
    frame = Image.open(Path(__file__).parent / "fixtures" / "desktop" / "detail-9.png").convert("RGB")
    worker = _deciding_worker(monkeypatch, _DecidingRouter(page=None, box=None), frame)
    _hold(worker)
    assert not worker.ingested


def test_a_system_window_clipped_at_the_monitor_never_reaches_the_queue(monkeypatch) -> None:
    from frame_normalize import CaptureWindow

    worker = _deciding_worker(monkeypatch, _DecidingRouter(box=(0, 0.1, 1, 1)), _page((1200, 900)))
    win = CaptureWindow(2, 999999, "Probe", (-40, 0, 1200, 900))
    worker._tracks_selection = True
    monkeypatch.setattr("workers.capture.bper_capture_worker.capture_window", lambda _mon: win)
    _hold(worker)
    assert worker._window_partial and worker._window_clipped_sides == ("left",)
    assert worker.ingested == []
