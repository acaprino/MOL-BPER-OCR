"""What the screen head decides about a captured frame (ADR 0071): the catalogue page to acquire, or why none.

The head (screen_head.py) reads the frame the locator reads: the window the system names, or the whole monitor. It
says whether the frame shows the process and which page; the locator still frames the page to the pixel, and the
frame is acquired only when the two agree on where the page is. Pure: no model, no Qt.
"""

from __future__ import annotations

from dataclasses import dataclass

from PIL import Image

from header_signature import INSTRUCTION_TAB, visible_detail_page
from list_visibility import blocked_list
from screen_head import ScreenReading
from window_finder import contains_content, iou

Rect = tuple[int, int, int, int]

HEAD_BOX_MIN_IOU = 0.5  # the framed page and the head's box overlap at least this much, or nothing is acquired
OUTSIDE_PROCESS = "SCARTO-fuori-processo"  # the router's own reason for a frame with no catalogue page
FRAMING_DISAGREES = "SCARTO-inquadratura-discorde"
HEAD_UNAVAILABLE = "SCARTO-testa-non-disponibile"


@dataclass(frozen=True)
class ScreenDecision:
    """The page key to acquire (a catalogue page of the head) with the head's share, or the reason for none."""

    page: str | None
    score: float
    reason: str | None


def box_to_pixels(box: tuple[float, float, float, float], size: tuple[int, int]) -> Rect:
    """A box in fractions of a picture, in pixels of a picture of `size`."""
    width, height = size
    left, top, right, bottom = box
    return round(left * width), round(top * height), round(right * width), round(bottom * height)


def decide_screen(reading: ScreenReading | None, size: tuple[int, int], framed: Rect | None) -> ScreenDecision:
    """Decide on a frame of `size` that the head read as `reading` and the locator framed at `framed`.

    `framed` is the page the capture would acquire, in the frame's pixels; None means the whole frame. No reading
    (the head missing or failing) acquires nothing.
    """
    if reading is None:
        return ScreenDecision(None, 0.0, HEAD_UNAVAILABLE)
    share = float(reading.share)
    if reading.identity.page is None:
        return ScreenDecision(None, share, OUTSIDE_PROCESS)
    page = framed if framed is not None else (0, 0, size[0], size[1])
    box = box_to_pixels(reading.box, size) if reading.box else None
    if box is None or iou(box, page) < HEAD_BOX_MIN_IOU or not contains_content(page, box):
        return ScreenDecision(None, share, FRAMING_DISAGREES)
    return ScreenDecision(reading.identity.page, share, None)


def decide_page(frame: Image.Image, reading: ScreenReading | None, rect: Rect | None) -> ScreenDecision:
    """Apply the same agreement and visible-tab checks in the client and on saved frames."""
    decision = decide_screen(reading, frame.size, rect)
    if decision.page == "screen 1" and reading.identity.application == "bper-pef":
        if blocked_list(frame.crop(rect) if rect is not None else frame):
            return ScreenDecision(None, decision.score, OUTSIDE_PROCESS)
    # Only disambiguate an accepted PEF detail. A visible tab cannot admit
    # an unknown application, a missing head or a disagreement on framing.
    if (rect is not None and decision.page in ("screen 4", "screen 5", "screen 9")
            and reading.identity.application == "bper-pef"):
        visible = visible_detail_page(frame.crop(rect))
        if visible == INSTRUCTION_TAB:
            decision = ScreenDecision(None, decision.score, OUTSIDE_PROCESS)
        elif visible is not None and visible != decision.page:
            decision = ScreenDecision(visible, decision.score, None)
    return decision
