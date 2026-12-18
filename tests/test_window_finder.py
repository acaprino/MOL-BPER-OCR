"""A window is framed from the lines of pixels around the content a model pointed at."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from PIL import Image, ImageDraw

from tools.window_finder import (
    Rect,
    assess_visibility,
    edges_hold,
    frame_window,
    frame_window_in_work_area,
    work_area,
)

if TYPE_CHECKING:
    from tools.desktop_scenes import Scene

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


def test_a_detached_icon_aligned_with_a_corner_does_not_cover_the_page() -> None:
    # A short line of the desktop icon lies in the overhang probe, separated by a bare gap.
    frame = Image.new("RGB", MONITOR, DESKTOP)
    frame.paste(_window(), (300, 200))
    draw = ImageDraw.Draw(frame)
    draw.rectangle((272, 200, 282, 218), fill=PAGE)
    rect = (300, 200, 940, 620)
    assert not assess_visibility(frame, rect).partial
    assert not assess_visibility(frame.transpose(Image.Transpose.TRANSPOSE), (200, 300, 620, 940)).partial

    # A short overhang with the same outer pixels but joined to the edge still counts.
    draw.rectangle((283, 200, 299, 218), fill=PAGE)
    assert assess_visibility(frame, rect).covered_sides == ("top",)
    assert assess_visibility(frame.transpose(Image.Transpose.TRANSPOSE), (200, 300, 620, 940)).covered_sides == ("left",)


def test_assess_visibility_treats_a_maximized_window_as_full() -> None:
    frame = _window(MONITOR)
    vis = assess_visibility(frame, (0, 0, *MONITOR))
    assert vis.partial is False
    assert vis.clipped_sides == ()


def test_assess_visibility_treats_a_maximized_window_framed_a_pixel_short_of_the_edge_as_full() -> None:
    # A maximized window's own 1-2 px border can stop the framing just inside the monitor's edge.
    frame = _window(MONITOR)
    vis = assess_visibility(frame, (0, 1, MONITOR[0] - 1, MONITOR[1]))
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


# ------------------------------------------- the work area: the monitor less a desktop panel or taskbar


def _panel(frame: Image.Image, top: int, bottom: int, fill: tuple[int, int, int] = (246, 245, 244)) -> None:
    """A desktop panel as wide as the monitor, with a few icons on it."""
    draw = ImageDraw.Draw(frame)
    draw.rectangle((0, top, frame.width - 1, bottom - 1), fill=fill)
    for x in (8, 40, 72, frame.width - 60):
        draw.rectangle((x, top + 6, x + 18, bottom - 7), fill=(60, 120, 200))


def test_a_panel_along_the_top_of_the_monitor_is_left_out_of_the_work_area() -> None:
    frame = Image.new("RGB", MONITOR, DESKTOP)
    _panel(frame, 0, 28)
    frame.paste(_window(), (300, 200))

    assert work_area(frame) == (0, 28, 1280, 800)


def test_a_taskbar_along_the_bottom_of_the_monitor_is_left_out_of_the_work_area() -> None:
    frame = Image.new("RGB", MONITOR, DESKTOP)
    _panel(frame, 752, 800)
    frame.paste(_window(), (300, 200))

    assert work_area(frame) == (0, 0, 1280, 752)


def test_a_monitor_without_panels_is_all_work_area() -> None:
    frame = Image.new("RGB", MONITOR, DESKTOP)
    frame.paste(_window(), (300, 200))

    assert work_area(frame) == (0, 0, 1280, 800)


def test_a_full_width_band_deeper_than_a_panel_is_not_a_panel() -> None:
    frame = Image.new("RGB", MONITOR, DESKTOP)
    _panel(frame, 0, 150)

    assert work_area(frame) == (0, 0, 1280, 800)


def test_a_window_docked_under_a_top_panel_is_framed_whole_and_not_cut() -> None:
    frame = Image.new("RGB", MONITOR, DESKTOP)
    _panel(frame, 0, 28, fill=(70, 70, 80))  # a dark panel: its edge shows against the window's light top
    frame.paste(_window((1240, 600)), (20, 28))

    rect, visibility = frame_window_in_work_area(frame, (50, 108, 1230, 600))

    assert _close(rect, (20, 28, 1260, 628))
    assert not visibility.partial


def test_a_window_docked_under_a_top_panel_and_covered_is_still_partial() -> None:
    # On the whole monitor the panel's edge, the monitor's sides and bottom close a rectangle around the desktop.
    frame = Image.new("RGB", MONITOR, DESKTOP)
    _panel(frame, 0, 28, fill=(70, 70, 80))
    frame.paste(_window((800, 500)), (100, 28))
    frame.paste(_window((450, 400)).transpose(Image.Transpose.FLIP_LEFT_RIGHT), (700, 200))

    _rect, visibility = frame_window_in_work_area(frame, (100, 68, 900, 528))  # the page, as the head boxes it

    assert visibility.partial


def test_a_window_under_a_top_panel_running_behind_a_bottom_taskbar_is_still_partial() -> None:
    # The work area is read here, as the top panel is there: only the panel's side is not a cut.
    frame = Image.new("RGB", MONITOR, DESKTOP)
    _panel(frame, 0, 28, fill=(70, 70, 80))
    frame.paste(_window(), (300, 380))  # 380 + 420 runs past the taskbar's top
    _panel(frame, 752, 800, fill=(70, 70, 80))

    _rect, visibility = frame_window_in_work_area(frame, _content((300, 380)))

    assert visibility.partial


def test_a_window_past_the_side_of_the_monitor_under_a_panel_is_still_cut() -> None:
    frame = Image.new("RGB", MONITOR, DESKTOP)
    _panel(frame, 0, 28)
    frame.paste(_window(), (900, 200))

    _rect, visibility = frame_window_in_work_area(frame, _content((900, 200)))

    assert visibility.clipped_sides == ("right",)


def test_a_window_running_behind_a_bottom_taskbar_is_still_partial() -> None:
    frame = Image.new("RGB", MONITOR, DESKTOP)
    frame.paste(_window(), (300, 420))  # 420 + 420 runs 40 px past the taskbar's top
    _panel(frame, 752, 800, fill=(70, 70, 80))  # the taskbar stays on top of every window

    _rect, visibility = frame_window_in_work_area(frame, _content((300, 420)))

    assert visibility.partial


def test_a_window_almost_as_wide_as_the_monitor_past_its_top_is_still_cut() -> None:
    # Without a panel, the full-width lines of a window 98% as wide as the monitor are its own, not a panel's.
    frame = Image.new("RGB", MONITOR, DESKTOP)
    frame.paste(_window((1256, 600)), (12, -60))

    _rect, visibility = frame_window_in_work_area(frame, (42, 20, 1240, 500))

    assert visibility.clipped_sides == ("top",)


def test_a_maximized_window_above_a_bottom_taskbar_keeps_its_own_bars() -> None:
    # A maximized window's tab bar runs across the monitor too: it is the window's, not a top panel's.
    frame = Image.new("RGB", MONITOR, DESKTOP)
    frame.paste(_window((1280, 752)), (0, 0))
    _panel(frame, 752, 800, fill=(70, 70, 80))

    rect, visibility = frame_window_in_work_area(frame, (30, 80, 1250, 740))

    assert _close(rect, (0, 0, 1280, 752))
    assert not visibility.partial


LIVE_MAXIMIZED = Path(__file__).parent / "fixtures" / "desktop" / "chromium-massimizzato-sotto-pannello.png"


def test_a_maximized_browser_under_a_live_top_panel_frames_its_page_and_is_not_cut() -> None:
    # A frame of the live test on an Xfce desktop: Chromium maximized under the panel, the head's box from its log.
    frame = Image.open(LIVE_MAXIMIZED).convert("RGB")
    width, height = frame.size
    box = (0, round(0.11 * height), width, height)
    assert assess_visibility(frame, frame_window(frame, box)).partial  # the cut the monitor alone gives

    rect, visibility = frame_window_in_work_area(frame, box)

    assert not visibility.partial
    assert rect == (0, 170, width, height)  # the page, below the browser's bars and its banner


def test_half_screen_window_keeps_its_page_above_the_taskbar() -> None:
    from tools.desktop_scenes import compose, sample_scene

    scene = sample_scene(301040)
    frame = compose(scene, _window(scene.content_size))
    rect, visibility = frame_window_in_work_area(frame, (0, 58, 928, 1102))

    assert not visibility.partial
    assert rect[0] <= 2 and rect[2] >= 925
    assert rect[1] <= 86 and 1110 <= rect[3] <= 1112


def test_internal_table_edges_do_not_cut_off_a_maximized_page_spanning_the_work_area() -> None:
    import json

    root = Path(__file__).parents[1] / "data/desktop-multiapp"
    # Actual head boxes on synthetic training monitors, including top and side toolbars.
    cases = {"desktop-004191": (0, 60, 1920, 1140), "desktop-004196": (0, 0, 2304, 1368),
             "desktop-004208": (0, 0, 2304, 1368), "desktop-004216": (0, 72, 2304, 1368),
             "desktop-004224": (0, 72, 2304, 1368)}
    with (root / "examples.jsonl").open(encoding="utf-8") as file:
        rows = {r["id"]:r for r in map(json.loads, file) if r["split"]=="addestramento"}
    for key, content in cases.items():
        frame = Image.open(root / rows[key]["content"]).convert("RGB")
        rect, visibility = frame_window_in_work_area(frame, content)
        assert not visibility.partial, key
        assert rect == work_area(frame), key


def test_an_overlapping_side_window_is_not_a_maximized_page_despite_a_wide_head_box() -> None:
    frame = _window(MONITOR)
    _panel(frame, 752, 800, fill=(70, 70, 80))
    ImageDraw.Draw(frame).rectangle((940, 80, 1279, 751), fill=(42, 48, 65))
    rect, visibility = frame_window_in_work_area(frame, (0, 40, 1280, 748))
    assert visibility.partial or rect[2] <= 940


def test_staggered_desktop_windows_are_not_one_complete_page() -> None:
    import json

    root = Path(__file__).parents[1] / "data/desktop-multiapp"
    cases = {"desktop-001477": (128, 212, 1323, 765), "desktop-001932": (60, 120, 1920, 1020),
             "desktop-001982": (100, 250, 1550, 950)}
    with (root / "examples.jsonl").open(encoding="utf-8") as file:
        rows = {r["id"]:r for r in map(json.loads, file) if r["split"]=="addestramento"}
    for key, content in cases.items():
        frame = Image.open(root / rows[key]["content"]).convert("RGB")
        for side in ("right", "left"):
            _, visibility = frame_window_in_work_area(frame, content)
            assert visibility.partial, (key, side)
            frame = frame.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            content = (frame.width-content[2], content[1], frame.width-content[0], content[3])


def test_a_docked_window_whose_browser_border_runs_into_the_taskbar_stops_at_the_taskbar() -> None:
    from tools.desktop_scenes import compose, sample_scene

    scene = sample_scene(301074)
    frame = compose(scene, _window(scene.content_size))
    rect, visibility = frame_window_in_work_area(frame, (0, 0, 1240, 1318))

    assert not visibility.partial
    assert abs(rect[3] - scene.window[3]) <= 2


def test_the_outer_edges_enclose_the_status_bar_of_a_free_window() -> None:
    from tools.desktop_scenes import compose, sample_scene

    scene = sample_scene(301049)
    frame = compose(scene, _window(scene.content_size))
    rect, visibility = frame_window_in_work_area(frame, (231, 462, 2002, 1463))

    assert not visibility.partial
    assert _close(rect, scene.window)


def test_a_side_panel_ending_at_the_same_bars_as_the_page_is_not_an_occlusion() -> None:
    from tools.desktop_scenes import compose, sample_scene

    scene = sample_scene(330158)
    frame = compose(scene, _window(scene.content_size))
    rect, visibility = frame_window_in_work_area(frame, (83, 124, 1328, 830))

    assert not visibility.partial
    assert _close(rect, scene.content)


def test_half_a_screen_of_a_window_dragged_off_the_monitor_is_still_cut() -> None:
    frame = Image.new("RGB", MONITOR, DESKTOP)
    frame.paste(_window((800, 540)), (-160, 130))
    _rect, visibility = frame_window_in_work_area(frame, (0, 164, 640, 660))
    assert visibility.partial


def test_a_complete_inner_frame_can_end_exactly_one_pixel_before_the_right_edge() -> None:
    from tools.desktop_scenes import compose, sample_scene

    scene = sample_scene(301023)
    frame = compose(scene, _window(scene.content_size))
    rect, visibility = frame_window_in_work_area(frame, (872, 156, 2536, 1326))

    assert not visibility.partial
    assert _close(rect, scene.content)


def test_a_wide_bezel_on_the_divider_does_not_hide_the_top_of_a_snapped_window() -> None:
    from tools.desktop_scenes import compose, sample_scene

    scene = sample_scene(330155)
    frame = compose(scene, _window(scene.content_size))
    rect, visibility = frame_window_in_work_area(frame, (0, 130, 1044, 1109))

    assert not visibility.partial
    assert rect[1] <= scene.content[1] and rect[3] >= scene.content[3] - 1



def _snapped_beside(seed: int, page: tuple[float, float], same_program: bool) -> tuple[Image.Image, Rect]:
    """The desktop of the sampled half-screen scene `seed` with its page snapped between the fractions `page` of the
    width and another window snapped over the rest: a second window of the same program, its bars in line with the
    page's, or another program with bars of its own. Returns the desktop and the page."""
    from dataclasses import replace

    from tools.desktop_scenes import THEMES, compose, sample_scene, terminal

    scene = sample_scene(seed)
    top, bottom = scene.window[1], scene.window[3]

    def snapped(program: Scene, left: int, right: int) -> Scene:
        inset = (program.content[0] - program.window[0], program.content[1] - program.window[1],
                 program.window[2] - program.content[2], program.window[3] - program.content[3])
        return replace(program, window=(left, top, right, bottom),
                       content=(left + inset[0], top + inset[1], right - inset[2], bottom - inset[3]))

    width = scene.monitor[0]
    left, right = round(page[0] * width), round(page[1] * width)
    rest = (right, width) if left == 0 else (0, left)
    framed = snapped(scene, left, right)
    if same_program:
        other = replace(snapped(scene, *rest), theme=sorted(set(THEMES) - {scene.theme})[seed % 3])
    else:
        donor = sample_scene(seed + 7919)
        other = snapped(replace(donor, monitor=scene.monitor, taskbar=scene.taskbar, remote=scene.remote), *rest)
    desktop = compose(framed, _window(framed.content_size), compose(other, terminal(other.content_size, seed)))
    return desktop, framed.content


def _head_box(page: Rect) -> Rect:
    """The head's box of a page: whole patches, reaching into the bars above it and short of its foot."""
    return page[0], page[1] - 20, page[2], page[3] - 8


def _same_sides(found: Rect, page: Rect) -> bool:
    """The left and right sides of `found` are the page's, give or take a window's border."""
    return abs(found[0] - page[0]) <= 8 and abs(found[2] - page[2]) <= 8


def test_two_windows_of_one_program_snapped_side_by_side_are_framed_apart() -> None:
    frame, page = _snapped_beside(400004, (0, 1 / 2), same_program=True)
    rect, visibility = frame_window_in_work_area(frame, _head_box(page))

    assert not visibility.partial
    assert _same_sides(rect, page)


def test_a_page_on_two_thirds_of_the_monitor_is_not_framed_with_the_window_beside_it() -> None:
    frame, page = _snapped_beside(400004, (0, 2 / 3), same_program=True)
    rect, visibility = frame_window_in_work_area(frame, _head_box(page))

    assert not visibility.partial
    assert _same_sides(rect, page)


def test_a_page_snapped_on_a_third_of_the_monitor_beside_another_program_is_framed_whole() -> None:
    frame, page = _snapped_beside(400019, (0, 1 / 3), same_program=False)
    rect, visibility = frame_window_in_work_area(frame, _head_box(page))

    assert not visibility.partial
    assert _same_sides(rect, page)


def test_maximized_validation_pages_keep_the_whole_viewport_under_patch_jitter():
    from tools.capture_gate import crop_complete, patch_boxes, records, sample

    root, rows = records("validation", None)
    cases = {"001460", "003532", "003602", "003368", "003566", "003647", "003798", "003818"}
    for row in rows:
        key = row["id"].removeprefix("desktop-")
        if key in cases:
            frame, window, page, _ = sample(root, row, "monitor")
            crops = set()
            for box in patch_boxes(frame.size, page):
                rect, visibility = frame_window_in_work_area(frame, box)
                assert not visibility.partial and crop_complete(rect, page, window), (key, box, rect)
                crops.add(rect)
            assert len(crops) == 1
            cases.remove(key)
    assert not cases


def test_system_window_holds_its_own_chrome_but_can_contain_another_desktop():
    frame = _window()
    rect, visibility = frame_window_in_work_area(frame, (0, 60, 640, 420), within_os_window=True)
    assert rect == (0, 0, *frame.size) and not visibility.partial
    nested = Image.new("RGB", MONITOR, DESKTOP)
    nested.paste(frame, (300, 200))
    rect, visibility = frame_window_in_work_area(nested, (310, 260, 940, 620), within_os_window=True)
    assert rect == (300, 200, 940, 620) and not visibility.partial


def test_nearly_full_and_tiled_pages_do_not_absorb_the_desktop_or_other_pane():
    from tools.capture_gate import records, patch_boxes, sample

    folder, rows = records("validation", None)
    for key in ("desktop-001451", "desktop-001456"):
        frame, window, page, _ = sample(folder, next(r for r in rows if r["id"] == key), "monitor")
        rect, visibility = frame_window_in_work_area(frame, patch_boxes(frame.size, page)[0])
        assert not visibility.partial and rect == tuple(window)


def test_a_short_head_box_still_keeps_the_spanning_page_when_there_is_no_divider():
    from tools.capture_gate import crop_complete, records, sample
    root, rows = records("validation", None)
    for suffix, box in (("002031", (0, 0, 1050, 950)), ("003735", (0, 64, 1664, 1024))):
        frame, window, page, _ = sample(root, next(r for r in rows if r["id"].endswith(suffix)), "monitor")
        rect, visibility = frame_window_in_work_area(frame, box)
        assert not visibility.partial and crop_complete(rect, page, window)


def test_a_background_application_does_not_extend_the_foreground_capture():
    from tools.capture_gate import crop_complete, patch_boxes, records, sample
    root, rows = records("validation", None)
    for suffix in ("001452", "001455", "001458", "001722", "001807", "002028"):
        frame, window, page, _ = sample(root, next(r for r in rows if r["id"].endswith(suffix)), "monitor")
        rect, visibility = frame_window_in_work_area(frame, patch_boxes(frame.size, page)[0])
        assert not visibility.partial and crop_complete(rect, page, window), (suffix, rect)


def test_a_broken_internal_bar_cannot_confirm_misaligned_corners():
    from tools.capture_gate import records, sample
    root, rows = records("validation", None)
    frame, *_ = sample(root, next(r for r in rows if r["id"] == "desktop-001602"), "monitor")
    _, visibility = frame_window_in_work_area(frame, (60, 120, 1620, 1020))
    assert visibility.partial


def test_a_tiled_page_stops_at_the_divider_after_vertical_patch_jitter():
    from tools.capture_gate import records, sample
    root, rows = records("validation", None)
    frame, window, *_ = sample(root, next(r for r in rows if r["id"] == "desktop-001863"), "monitor")
    rect, visibility = frame_window_in_work_area(frame, (0, 128, 1216, 1088))
    assert not visibility.partial and rect == tuple(window)
    # A head spanning the neighbouring application must still be rejected.
    _, visibility = frame_window_in_work_area(frame, (0, 0, 2048, 1088))
    assert visibility.partial


def _blended_sidebar(divider: int = 132) -> Image.Image:
    # The sidebar and taskbar share a colour. The top of the page has
    # lower contrast with the sidebar than the table below it.
    frame = Image.new("RGB", (1440, 960), (238, 243, 250))
    frame.paste("white", (0, 36, 1440, 74))
    frame.paste((246, 248, 250), (divider, 74, 1440, 150))
    frame.paste("white", (divider, 150, 1440, 920))
    return frame


def test_a_blended_sidebar_keeps_the_entire_low_contrast_header() -> None:
    for divider in (132, 194):
        frame = _blended_sidebar(divider)
        edge = round(divider / 45) * 45
        for flipped in (False, True):
            if flipped:
                frame = frame.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            left, right = (0, 1440 - edge) if flipped else (edge, 1440)
            rect, visibility = frame_window_in_work_area(frame, (left, 90, right, 914))
            assert not visibility.partial
            assert rect == ((0, 74, 1440 - divider, 920) if flipped else (divider, 74, 1440, 920))


def test_a_second_window_over_a_blended_sidebar_layout_remains_partial() -> None:
    frame = _blended_sidebar()
    frame.paste((23, 40, 64), (902, 120, 1440, 920))
    _, visibility = frame_window_in_work_area(frame, (135, 90, 1440, 914))
    assert visibility.partial


def test_a_wide_neighbour_is_not_a_blended_sidebar() -> None:
    frame = _blended_sidebar(365)
    _, visibility = frame_window_in_work_area(frame, (360, 90, 1440, 914))
    assert visibility.partial


def test_a_head_box_spanning_the_sidebar_does_not_authorize_a_cut_window() -> None:
    # One patch into the desktop, still two patches away from the divider.
    _, visibility = frame_window_in_work_area(_blended_sidebar(), (45, 90, 1440, 914))
    assert visibility.partial


def test_an_already_complete_frame_including_the_sidebar_is_preserved() -> None:
    rect, visibility = frame_window_in_work_area(_blended_sidebar(), (0, 90, 1440, 914))
    assert not visibility.partial
    assert rect == (0, 74, 1440, 920)


def test_a_dark_sidebar_continuous_from_the_common_toolbar_is_not_a_cover() -> None:
    frame = Image.new("RGB", (1440, 960), (37, 41, 50))
    frame.paste((53, 57, 62), (0, 36, 1440, 74))
    frame.paste((246, 248, 250), (132, 74, 1440, 150))
    frame.paste("white", (132, 150, 1440, 920))
    rect, visibility = frame_window_in_work_area(frame, (135, 90, 1440, 914))
    assert not visibility.partial
    assert rect == (132, 74, 1440, 920)


def test_a_detached_taskbar_icon_does_not_extend_the_sidebar() -> None:
    frame = _blended_sidebar()
    frame.paste("black", (132, 928, 142, 939))
    rect, visibility = frame_window_in_work_area(frame, (135, 90, 1440, 914))
    assert not visibility.partial
    assert rect == (132, 74, 1440, 920)


def test_sidebar_allows_one_patch_from_the_nearest_grid_line() -> None:
    frame = _blended_sidebar(148)
    rect, visibility = frame_window_in_work_area(frame, (90, 90, 1440, 914))
    assert not visibility.partial
    assert rect == (148, 74, 1440, 920)
