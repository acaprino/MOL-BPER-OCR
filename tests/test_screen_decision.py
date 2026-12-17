"""What the screen head decides about a captured frame (screen_decision.py, ADR 0071)."""

import pytest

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
