"""Screen monitor: a BPER window is named and framed wherever it sits on the monitor.

The worker sees known screen-head readings at the model boundary. Real DINOv3 inference
uses the native emulator corpus in test_dinov3_router.py. The
compositions only move, cover or nest the window: a window of another size is not built by
scaling a screenshot, because a real browser reflows its content (the simulator measures that).
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Callable

import pytest
from PIL import Image, ImageDraw, ImageOps
from PyQt6 import QtCore

pytestmark = pytest.mark.slow

MONITOR: dict[str, int] = {"left": 0, "top": 0, "width": 1920, "height": 1080}
# Elenco Pratiche and Gestione Fidi are one page each for the router; the reader names their views from the text
# (ADR 0050).
ADOPTED_AS = {"screen 2": "screen 1", "screen 3": "screen 1",
              "screen 6": "screen 5", "screen 7": "screen 5", "screen 8": "screen 5"}
SCREENS = [f"screen {n}" for n in range(1, 10)]
DESKTOP = (32, 34, 38)
FRAMING_TOLERANCE = 0.04

Rect = tuple[int, int, int, int]


@dataclass(frozen=True)
class Scene:
    """A monitor frame, the part of the BPER window visible in it, and the window in front."""

    frame: Image.Image
    visible: Rect
    foreground: Any = None


def _monitor(fill: tuple[int, int, int] = DESKTOP) -> Image.Image:
    return Image.new("RGB", (MONITOR["width"], MONITOR["height"]), fill)


def _another_application(draw: ImageDraw.ImageDraw, rect: Rect) -> None:
    """A light window with a title bar and rows of content, like a mail client."""
    left, top, right, bottom = rect
    draw.rectangle(rect, fill=(246, 246, 248))
    draw.rectangle((left, top, right, top + 34), fill=(0, 99, 177))
    for row in range(top + 60, bottom - 20, 28):
        draw.rectangle((left + 24, row, right - 40 - (row * 7) % 220, row + 9), fill=(120, 124, 130))


def plain_desktop(window: Image.Image) -> Scene:
    frame = _monitor()
    at = ((frame.width - window.width) // 2, (frame.height - window.height) // 2)
    frame.paste(window, at)
    return Scene(frame, (*at, at[0] + window.width, at[1] + window.height))


def busy_desktop(window: Image.Image) -> Scene:
    """A wallpaper, another application behind and a taskbar: no uniform margin around the window."""
    gradient = Image.linear_gradient("L").resize((MONITOR["width"], MONITOR["height"]))
    frame = ImageOps.colorize(gradient, (18, 52, 110), (176, 92, 44))
    draw = ImageDraw.Draw(frame)
    _another_application(draw, (60, 70, 1010, 760))
    draw.rectangle((0, MONITOR["height"] - 40, MONITOR["width"], MONITOR["height"]), fill=(24, 24, 28))
    at = (760, 150)
    frame.paste(window, at)
    return Scene(frame, (*at, at[0] + window.width, at[1] + window.height))


def remote_desktop(window: Image.Image) -> Scene:
    """The browser is a smaller window inside a remote session: the local window is the session."""
    from frame_normalize import CaptureWindow

    session: Rect = (160, 50, 1760, 1030)
    frame = _monitor()
    draw = ImageDraw.Draw(frame)
    draw.rectangle(session, fill=(0, 120, 124))
    draw.rectangle((session[0], session[1], session[2], session[1] + 30), fill=(240, 240, 240))
    draw.rectangle((session[0], session[3] - 40, session[2], session[3]), fill=(24, 24, 28))
    at = (session[0] + 420, session[1] + 110)
    frame.paste(window, at)
    # Never the test process itself: the worker skips its own windows.
    foreground = CaptureWindow(
        21, os.getpid() + 1, "10.0.0.5 - Connessione Desktop remoto", session, "TscShellContainerClass",
    )
    return Scene(frame, (*at, at[0] + window.width, at[1] + window.height), foreground)


def dragged_past_the_left_edge(window: Image.Image) -> Scene:
    """A tenth of the window is off the monitor. No reference page tells itself apart only there."""
    hidden = window.width // 10
    frame = _monitor()
    top = (frame.height - window.height) // 2
    frame.paste(window, (-hidden, top))
    return Scene(frame, (0, top, window.width - hidden, top + window.height))


@dataclass(frozen=True)
class Sighting:
    """What the worker made of one screen held still in front of it."""

    expected: str
    recognized: str | None
    acquired: list[str]
    framed: tuple[int, int]
    visible: tuple[int, int]


class _Client:
    tracks_practice_selection = True

    def __init__(self) -> None:
        self.frames: list[dict[str, Any]] = []

    def ingest_frame(self, **frame: Any) -> int:
        self.frames.append(frame)
        return len(self.frames) - 1


class _Camera:
    def __init__(self, frame: Image.Image) -> None:
        self._frame = frame
        self.monitors = [MONITOR, MONITOR]

    def grab(self, _monitor: dict[str, int]) -> SimpleNamespace:
        return SimpleNamespace(size=self._frame.size, rgb=self._frame.tobytes())

    def close(self) -> None:
        pass


def _reference(screen: str) -> Path:
    from tools.reference_screens import reference_screens

    return reference_screens()[screen]


def _sight(router: Any, screen: str, scene: Scene) -> Sighting:
    from workers.capture.bper_capture_worker import BPERCaptureWorker

    QtCore.QCoreApplication.instance() or QtCore.QCoreApplication([])
    config = SimpleNamespace(
        fps=100, monitor_index=1, window_title_contains="", image_scale=None, unsharp_amount=0.8,
        unsharp_radius=1.2, unsharp_threshold=2, router_mode="ml", dedup_threshold=3,
        route_retry_seconds=1.0, show_llm_debug_tab=False,
    )
    client = _Client()
    worker = BPERCaptureWorker(config, lambda: "job", api_client=client)
    worker._load_registry()
    worker._mss_ctx, worker.router, worker._router_ready = _Camera(scene.frame), router, True
    states: list[dict[str, Any]] = []
    worker.navigation_changed.connect(lambda _job, state: states.append(state))
    clock = SimpleNamespace(now=1000.0)
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr("workers.capture.bper_capture_worker.time.time", lambda: clock.now)
        patch.setattr("workers.capture.bper_capture_worker.capture_window", lambda _monitor: scene.foreground)
        patch.setattr("workers.capture.bper_capture_worker.find_window_rect", lambda _title: None)
        framed = worker._grab_raw()
        worker._capture_once()
        clock.now += 3
        worker._capture_once()
    left, top, right, bottom = scene.visible
    return Sighting(
        expected=worker.registry.resolve(ADOPTED_AS.get(screen, screen)).name,
        recognized=states[-1]["current_page"] if states else None,
        acquired=[frame["page_type"] for frame in client.frames],
        framed=framed.size if framed is not None else (0, 0),
        visible=(right - left, bottom - top),
    )


class _SceneHead:
    """Supply the model's reading in the coordinate system of its input, leaving pixel framing to the worker."""

    def __init__(self, screen: str, scene: Scene) -> None:
        from text_views import text_view_page

        self.page = text_view_page(screen) or screen
        self.scene = scene

    def reads_screen_head(self) -> bool:
        return True

    def observe_screen(self, frame: Image.Image) -> tuple[None, Any]:
        from screen_head import ScreenReading
        from screen_identity import ScreenIdentity

        left, top, right, bottom = self.scene.visible
        if self.scene.foreground and frame.size != self.scene.frame.size:
            x, y = self.scene.foreground.rect[:2]
            left, top, right, bottom = left - x, top - y, right - x, bottom - y
        box = (left / frame.width, top / frame.height, right / frame.width, bottom / frame.height)
        return None, ScreenReading(ScreenIdentity("bper-pef", self.page), 0.75, box)


@pytest.fixture(scope="module")
def sightings() -> Callable[[Callable[[Image.Image], Scene]], dict[str, Sighting]]:
    """Every reference window, with a known reading, once per desktop composition."""
    import app_paths
    from llm_router import MLPageRouter

    seen: dict[str, dict[str, Sighting]] = {}

    def of(scene: Callable[[Image.Image], Scene]) -> dict[str, Sighting]:
        if scene.__name__ not in seen:
            seen[scene.__name__] = {}
            for screen in SCREENS:
                with Image.open(_reference(screen)) as window:
                    desktop = scene(window.convert("RGB"))
                    router = MLPageRouter(app_paths.templates_dir(), classifier=_SceneHead(screen, desktop))
                    seen[scene.__name__][screen] = _sight(router, screen, desktop)
        return seen[scene.__name__]

    return of


def _not_acquired_as_their_page(seen: dict[str, Sighting]) -> dict[str, list[str]]:
    return {screen: s.acquired for screen, s in seen.items() if s.acquired != [s.expected]}


def _not_framed_on_the_window(seen: dict[str, Sighting]) -> dict[str, tuple[int, int]]:
    return {
        screen: s.framed for screen, s in seen.items()
        if any(abs(got - want) > FRAMING_TOLERANCE * want for got, want in zip(s.framed, s.visible))
    }


def test_a_window_on_a_plain_desktop_is_acquired_as_its_page(sightings: Callable) -> None:
    # Already true today: it also proves that this harness drives the worker correctly.
    assert _not_acquired_as_their_page(sightings(plain_desktop)) == {}


def test_a_window_over_a_busy_desktop_is_acquired_as_its_page(sightings: Callable) -> None:
    assert _not_acquired_as_their_page(sightings(busy_desktop)) == {}


def test_a_window_over_a_busy_desktop_reaches_extraction_framed_on_the_window(sightings: Callable) -> None:
    assert _not_framed_on_the_window(sightings(busy_desktop)) == {}


def test_a_window_inside_a_remote_desktop_is_acquired_as_its_page(sightings: Callable) -> None:
    assert _not_acquired_as_their_page(sightings(remote_desktop)) == {}


def test_a_window_inside_a_remote_desktop_reaches_extraction_framed_on_the_window(sightings: Callable) -> None:
    assert _not_framed_on_the_window(sightings(remote_desktop)) == {}


def test_a_window_partly_off_the_monitor_is_still_recognized_as_its_page(sightings: Callable) -> None:
    seen = sightings(dragged_past_the_left_edge)
    assert {screen: s.recognized for screen, s in seen.items() if s.recognized != s.expected} == {}


def test_a_window_partly_off_the_monitor_is_not_acquired(sightings: Callable) -> None:
    seen = sightings(dragged_past_the_left_edge)
    assert {screen: s.acquired for screen, s in seen.items() if s.acquired} == {}
