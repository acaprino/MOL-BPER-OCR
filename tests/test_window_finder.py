"""A window is framed from the lines of pixels around the content a model pointed at."""

from __future__ import annotations

from PIL import Image, ImageDraw

from tools.window_finder import Rect, assess_visibility, edges_hold, frame_window

MONITOR = (1280, 800)
DESKTOP = (30, 32, 36)
PAGE = (252, 251, 249)


def _window(size: tuple[int, int] = (640, 420)) -> Image.Image:
    """A page as a browser shows it: full-width bands on top, a bordered block of content, empty page around it."""
    width, height = size
    window = Image.new("RGB", size, PAGE)
    draw = ImageDraw.Draw(window)
    draw.rectangle((0, 40, width - 1, 62), fill=(236, 232, 224))   # the tab bar, as wide as the window
    draw.rectangle((40, 90, 360, 104), fill=(10, 40, 100))         # a title bar of the content
    draw.rectangle((40, 104, 360, 250), outline=(150, 150, 150))   # the content: a bordered block, top left
    for row in range(120, 240, 16):
        draw.rectangle((56, row, 200 + row % 90, row + 5), fill=(90, 90, 90))
    return window


def _content(at: tuple[int, int]) -> Rect:
    """What a model returns: about the block of content, never the empty page."""
    return (at[0] + 30, at[1] + 80, at[0] + 370, at[1] + 260)


def _close(found: Rect, wanted: Rect) -> bool:
    return all(abs(a - b) <= 2 for a, b in zip(found, wanted))


def test_a_window_on_a_desktop_is_framed_whole_with_its_empty_page() -> None:
    frame = Image.new("RGB", MONITOR, DESKTOP)
    frame.paste(_window(), (300, 200))
    assert _close(frame_window(frame, _content((300, 200))), (300, 200, 940, 620))


def test_a_window_lying_over_a_larger_one_is_framed_alone() -> None:
    frame = Image.new("RGB", MONITOR, DESKTOP)
    ImageDraw.Draw(frame).rectangle((100, 60, 1100, 740), fill=(120, 122, 128))
    frame.paste(_window(), (300, 200))
    assert _close(frame_window(frame, _content((300, 200))), (300, 200, 940, 620))


def test_a_window_partly_past_the_monitor_is_framed_on_its_visible_part() -> None:
    frame = Image.new("RGB", MONITOR, DESKTOP)
    frame.paste(_window(), (900, 200))
    assert _close(frame_window(frame, _content((900, 200))), (900, 200, 1280, 620))


def test_a_window_partly_covered_is_framed_on_its_visible_part() -> None:
    frame = Image.new("RGB", MONITOR, DESKTOP)
    frame.paste(_window(), (300, 200))
    ImageDraw.Draw(frame).rectangle((760, 150, 1000, 700), fill=(70, 72, 80))
    assert _close(frame_window(frame, _content((300, 200))), (300, 200, 760, 620))


def test_a_window_that_fills_the_monitor_is_the_whole_frame() -> None:
    frame = _window(MONITOR)
    assert _close(frame_window(frame, _content((0, 0))), (0, 0, *MONITOR))


def test_content_that_spills_a_little_past_the_window_still_frames_the_window() -> None:
    frame = Image.new("RGB", MONITOR, DESKTOP)
    frame.paste(_window(), (300, 200))
    left, top, right, bottom = _content((300, 200))
    assert _close(frame_window(frame, (left - 60, top, right, bottom)), (300, 200, 940, 620))


def test_a_window_with_a_thin_dark_bezel_includes_its_bezel() -> None:
    frame = Image.new("RGB", MONITOR, (0, 120, 124))
    window = _window()
    draw = ImageDraw.Draw(window)
    draw.rectangle((0, 0, window.width - 1, window.height - 1), outline=(0, 0, 0), width=3)
    frame.paste(window, (300, 200))
    assert frame_window(frame, _content((300, 200))) == (300, 200, 940, 620)


def test_edges_hold_accepts_a_stationary_window_when_page_content_changes() -> None:
    frame = Image.new("RGB", MONITOR, DESKTOP)
    changed = _window()
    ImageDraw.Draw(changed).rectangle((80, 120, 560, 360), fill=(220, 235, 250))
    frame.paste(changed, (300, 200))
    assert edges_hold(frame, (300, 200, 940, 620)) is True


def test_edges_hold_rejects_a_window_that_moved_or_disappeared() -> None:
    moved = Image.new("RGB", MONITOR, DESKTOP)
    moved.paste(_window(), (340, 230))
    assert edges_hold(moved, (300, 200, 940, 620)) is False
    assert edges_hold(Image.new("RGB", MONITOR, DESKTOP), (300, 200, 940, 620)) is False


def test_assess_visibility_marks_an_uncovered_window_as_full() -> None:
    frame = Image.new("RGB", MONITOR, DESKTOP)
    frame.paste(_window(), (300, 200))
    vis = assess_visibility(frame, (300, 200, 940, 620))
    assert vis.partial is False
    assert vis.clipped_sides == ()
    assert vis.covered_sides == ()


def test_assess_visibility_treats_a_maximized_window_as_full() -> None:
    frame = _window(MONITOR)
    vis = assess_visibility(frame, (0, 0, *MONITOR))
    assert vis.partial is False
    assert vis.clipped_sides == ()


def test_assess_visibility_reports_clipped_side_when_window_passes_monitor_edge() -> None:
    frame = Image.new("RGB", MONITOR, DESKTOP)
    frame.paste(_window(), (-80, 200))
    vis = assess_visibility(frame, (0, 200, 560, 620))
    assert vis.partial is True
    assert vis.clipped_sides == ("left",)


def test_assess_visibility_reports_covered_side_when_another_window_overlaps() -> None:
    frame = Image.new("RGB", MONITOR, DESKTOP)
    frame.paste(_window(), (300, 200))
    ImageDraw.Draw(frame).rectangle((760, 150, 1000, 700), fill=(70, 72, 80))
    vis = assess_visibility(frame, (300, 200, 760, 620))
    assert vis.partial is True
    assert "right" in vis.covered_sides
