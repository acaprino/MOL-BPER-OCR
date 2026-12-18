"""What the screen head decides about a captured frame (screen_decision.py, ADR 0071)."""

import json
from pathlib import Path

import pytest
from PIL import Image

from screen_decision import (
    FRAMING_DISAGREES, HEAD_UNAVAILABLE, OUTSIDE_PROCESS, ScreenDecision, box_to_pixels, decide_screen, iou,
)
from screen_head import ScreenReading
from screen_identity import ScreenIdentity

SIZE = (1000, 800)
BOX = (0.2, 0.25, 0.8, 0.75)  # (200, 200, 800, 600) in a frame of SIZE


def _reading(page: str | None, application: str | None = "bper-pef", box: tuple | None = BOX) -> ScreenReading:
    return ScreenReading(ScreenIdentity(application, page), 0.42, box)


def test_a_box_in_fractions_lands_on_the_pixels_of_the_frame() -> None:
    assert box_to_pixels(BOX, SIZE) == (200, 200, 800, 600)


@pytest.mark.parametrize(("first", "second", "expected"), [
    ((0, 0, 10, 10), (0, 0, 10, 10), 1.0),
    ((0, 0, 10, 10), (5, 0, 15, 10), 1 / 3),
    ((0, 0, 10, 10), (20, 20, 30, 30), 0.0),
    ((0, 0, 0, 0), (0, 0, 0, 0), 0.0),
])
def test_overlap_is_the_shared_area_over_the_joined_area(first, second, expected) -> None:
    assert iou(first, second) == pytest.approx(expected)


def test_a_page_the_head_names_where_the_frame_is_framed_is_acquired() -> None:
    decision = decide_screen(_reading("screen 4"), SIZE, (190, 150, 810, 610))

    assert decision == ScreenDecision("screen 4", 0.42, None)


def test_a_page_that_fills_the_frame_agrees_with_a_box_near_the_whole_frame() -> None:
    decision = decide_screen(_reading("screen 5", box=(0.0, 0.1, 1.0, 1.0)), SIZE, None)

    assert decision.page == "screen 5"


def test_another_program_is_never_acquired() -> None:
    decision = decide_screen(_reading(None, application=None, box=None), SIZE, (0, 0, 1000, 800))

    assert decision == ScreenDecision(None, 0.42, OUTSIDE_PROCESS)


@pytest.mark.parametrize("application", ["bper-pef", "as400"])
def test_a_screen_of_an_application_with_no_catalogue_page_is_outside_the_process(application: str) -> None:
    decision = decide_screen(_reading(None, application=application), SIZE, (200, 200, 800, 600))

    assert (decision.page, decision.reason) == (None, OUTSIDE_PROCESS)


def test_a_framing_elsewhere_than_the_page_the_head_sees_acquires_nothing() -> None:
    decision = decide_screen(_reading("screen 1"), SIZE, (0, 0, 300, 250))

    assert (decision.page, decision.reason) == (None, FRAMING_DISAGREES)


def test_a_page_without_a_box_acquires_nothing() -> None:
    decision = decide_screen(_reading("screen 1", box=None), SIZE, (200, 200, 800, 600))

    assert (decision.page, decision.reason) == (None, FRAMING_DISAGREES)


def test_without_a_reading_nothing_is_acquired() -> None:
    assert decide_screen(None, SIZE, (200, 200, 800, 600)) == ScreenDecision(None, 0.0, HEAD_UNAVAILABLE)


@pytest.mark.parametrize(("right", "acquired"), [(650, True), (649, False), (512, False), (488, False)])
def test_the_framed_page_must_contain_at_least_75_percent_of_the_head_box(right: int, acquired: bool) -> None:
    # The box is (200, 200, 800, 600); a framed page from x=200 to `right` overlaps it by (right - 200) / 600.
    decision = decide_screen(_reading("screen 1"), SIZE, (200, 200, right, 600))

    assert (decision.page is not None) is acquired

def test_containment_cannot_replace_the_minimum_iou_for_oversized_crops() -> None:
    assert decide_screen(_reading("screen 1"), SIZE, (0, 0, *SIZE)).reason == FRAMING_DISAGREES


def _list_frame(uid: int) -> Image.Image:
    root = Path(__file__).parents[1] / "data/desktop-multiapp"
    with (root / "examples.jsonl").open(encoding="utf-8") as file:
        row = next(r for r in map(json.loads, file) if r["id"] == f"desktop-{uid:06d}")
    assert row["split"] == "addestramento"
    with Image.open(root / row["content"]) as monitor:
        return monitor.crop(row["window_box"]).convert("RGB")


@pytest.mark.parametrize("uid", [1392, 4531, 4591])
def test_two_empty_tables_veto_a_proposed_list(uid: int) -> None:
    from screen_decision import decide_page

    image = _list_frame(uid)
    reading = _reading("screen 1", box=(0., 0., 1., 1.))
    assert decide_page(image, reading, (0, 0, *image.size)).page is None


@pytest.mark.parametrize("uid", [1592, 1593, 4590, 4650])
def test_the_open_action_menu_vetoes_a_proposed_list(uid: int) -> None:
    from screen_decision import decide_page

    image = _list_frame(uid)
    reading = _reading("screen 1", box=(0., 0., 1., 1.))
    assert decide_page(image, reading, (0, 0, *image.size)).page is None


@pytest.mark.parametrize("uid", [1428, 4787, 4789, 4792, 4794])
def test_one_empty_table_does_not_veto_a_populated_list(uid: int) -> None:
    from screen_decision import decide_page

    image = _list_frame(uid)
    reading = _reading("screen 1", box=(0., 0., 1., 1.))
    assert decide_page(image, reading, (0, 0, *image.size)).page == "screen 1"


def test_short_two_action_menu_is_also_excluded() -> None:
    from PIL import ImageDraw
    from screen_decision import decide_page

    image = Image.new("RGB", (880, 660), (254, 252, 250))
    draw = ImageDraw.Draw(image)
    draw.rectangle((722, 238, 849, 297), fill=(236, 236, 236))
    draw.rectangle((724, 240, 847, 267), fill=(221, 221, 221))
    draw.rectangle((724, 268, 847, 295), fill="white")
    draw.text((736, 248), "Visualizza pratica", fill="black")
    draw.text((736, 276), "Monitoraggio pratica", fill="black")
    reading = _reading("screen 1", box=(0., 0., 1., 1.))
    assert decide_page(image, reading, (0, 0, *image.size)).page is None


@pytest.mark.parametrize(("step", "expected"), [(1, None), (2, "screen 1"), (3, "screen 1")])
def test_a_truncated_name_only_blocks_the_initial_list_view(step: int, expected: str | None) -> None:
    from screen_decision import decide_page

    path = Path(__file__).parents[1] / "data/pef-beta/confirm-probe" / f"confirm-pef-03-p{step}.png"
    with Image.open(path) as monitor:
        page = monitor.crop((185, 78, 1920, 1040))
    reading = _reading("screen 1", box=(0., 0., 1., 1.))
    assert decide_page(page, reading, (0, 0, *page.size)).page == expected


def test_a_selection_box_does_not_hide_the_truncated_name() -> None:
    from screen_decision import decide_page

    path = Path(__file__).parents[1] / "data/pef-beta/panel-probe/edge-pef-04-p1.png"
    with Image.open(path) as monitor:
        page = monitor.crop((185, 78, 1792, 1164))
    reading = _reading("screen 1", box=(0., 0., 1., 1.))
    assert decide_page(page, reading, (0, 0, *page.size)).page is None
