"""The window corpus: the simulator's own windows on a monitor, with the rectangle known by construction.

tools/make_framing_corpus.py scales nine screenshots to place them. A browser does not scale a page
when its window changes size, it lays it out again. Here every window is a screenshot the simulator
drew at that size (bper-emulator/capture_window_sizes.cjs), pasted unscaled, so the page inside a
small window is the page a small window really shows.

A recipe says where a captured window goes and what lies around it; `compose()` draws the frame from
it. The corpus is the captures plus the recipes: no composed frame is kept.

What the stated rectangle is: the visible part of the page viewport. The simulator draws no browser
tabs, address bar or remote-desktop bar, so a rectangle found on a real session, which includes
them, is another kind of rectangle and is scored apart.
"""

from __future__ import annotations

import random
from typing import Any, Mapping, Optional, Sequence

from PIL import Image, ImageDraw

from tools.make_framing_corpus import _background, _wrap

OPEN_ROLES = frozenset({"sintetica", "addestramento", "controllo"})  # never a test practice (ADR 0027)
SCENES = ("plain", "busy", "real", "covered", "off-edge", "remote")
MONITORS = ((1920, 1080), (2560, 1440))
HIDDEN_SHARE = (0.15, 0.35)  # of the window's side, for a covered window and for one past the monitor's edge
COVER_OVERHANG = 40


def refuse_closed(captures: Sequence[Mapping[str, Any]]) -> None:
    """Raise when a capture comes from a practice whose role is not open."""
    for capture in captures:
        if capture.get("role") not in OPEN_ROLES:
            raise ValueError(f"{capture.get('practice')}: role {capture.get('role')!r} is not open "
                             f"(open: {', '.join(sorted(OPEN_ROLES))})")


def _place(capture: Mapping[str, Any], scene: str, backgrounds: Sequence[str], rng: random.Random) -> dict[str, Any]:
    width, height = capture["viewport"]
    inset_x = inset_y = 0
    outer_w, outer_h = width, height
    if scene == "remote":  # the window sits inside another one, as in a remote-desktop client
        container, inner = _wrap(Image.new("RGB", (width, height)), "window")
        (outer_w, outer_h), (inset_x, inset_y) = container.size, inner[:2]
    fitting = [monitor for monitor in MONITORS if outer_w <= monitor[0] and outer_h <= monitor[1]] or [MONITORS[-1]]
    monitor_w, monitor_h = fitting[0] if scene == "real" else rng.choice(fitting)
    x = rng.randint(0, max(0, monitor_w - outer_w)) + inset_x
    y = rng.randint(0, max(0, monitor_h - outer_h)) + inset_y

    cover: Optional[list[int]] = None
    visible = [x, y, x + width, y + height]
    if scene in ("covered", "off-edge"):
        edge = rng.choice(("left", "top", "right", "bottom"))
        hidden = round(rng.uniform(*HIDDEN_SHARE) * (width if edge in ("left", "right") else height))
        if scene == "off-edge":
            x = {"left": -hidden, "right": monitor_w - width + hidden}.get(edge, x)
            y = {"top": -hidden, "bottom": monitor_h - height + hidden}.get(edge, y)
            visible = [x, y, x + width, y + height]
        else:
            side = ("left", "top", "right", "bottom").index(edge)
            visible[side] += hidden if side < 2 else -hidden
            # Another window lies over the hidden band and a little beyond it, except towards the visible part.
            band = [x, y, x + width, y + height]
            band[(side + 2) % 4] = visible[side]
            grown = [band[0] - COVER_OVERHANG, band[1] - COVER_OVERHANG, band[2] + COVER_OVERHANG, band[3] + COVER_OVERHANG]
            grown[(side + 2) % 4] = visible[side]
            cover = [max(0, grown[0]), max(0, grown[1]), min(monitor_w, grown[2]), min(monitor_h, grown[3])]

    if scene == "real":
        drawn = ""
    elif scene in ("busy", "remote"):
        drawn = "busy"
    else:
        drawn = rng.choice(("dark-desktop", "light-desktop") if scene == "plain" else ("dark-desktop", "light-desktop", "busy"))
    stem = str(capture["file"]).rsplit(".", 1)[0]
    return {
        "file": f"{stem}__{scene}.png",
        "capture": capture["file"],
        "practice": capture["practice"],
        "role": capture["role"],
        "step": capture["step"],
        "viewport": [width, height],
        "zoom": capture["zoom"],
        "scene": scene,
        "monitor": [monitor_w, monitor_h],
        "origin": [x, y],
        "rect": [max(0, visible[0]), max(0, visible[1]), min(monitor_w, visible[2]), min(monitor_h, visible[3])],
        "rect_kind": "page viewport, visible part",
        "background": rng.choice(sorted(backgrounds)) if scene == "real" else "",
        "drawn": drawn,
        "cover": cover,
    }


def recipes(captures: Sequence[Mapping[str, Any]], backgrounds: Sequence[str], per_capture: int = 2,
            seed: int = 0) -> list[dict[str, Any]]:
    """`per_capture` scenes for each captured window; the same inputs give the same recipes.

    Every run of len(SCENES) captures starts once from each scene, in an order drawn anew for that run: a plain turn
    would give a practice with as many pages as there are scenes the same scenes for the same page, every time.
    """
    refuse_closed(captures)
    order = random.Random(f"{seed}/scenes")
    starts: list[int] = []
    while len(starts) < len(captures):
        starts += order.sample(range(len(SCENES)), len(SCENES))
    return [
        _place(capture, scene, backgrounds, random.Random(f"{seed}/{capture['file']}/{scene}"))
        for capture, start in zip(captures, starts)
        for scene in (SCENES[(start + turn) % len(SCENES)] for turn in range(min(per_capture, len(SCENES))))
    ]


def compose(recipe: Mapping[str, Any], window: Image.Image, background: Optional[Image.Image] = None) -> Image.Image:
    """The monitor of a recipe: its background, the captured window unscaled at its origin, and what covers it."""
    monitor = (recipe["monitor"][0], recipe["monitor"][1])
    if window.size != tuple(recipe["viewport"]):
        raise ValueError(f"{recipe['capture']}: the capture is {window.size}, the recipe was made for {recipe['viewport']}")
    if recipe["background"]:
        if background is None:
            raise ValueError(f"{recipe['file']}: the recipe needs the background {recipe['background']}")
        frame = background.convert("RGB")
        frame = frame if frame.size == monitor else frame.resize(monitor, Image.Resampling.LANCZOS)
    else:
        frame = _background(monitor, recipe["drawn"], random.Random(recipe["file"]))
    x, y = recipe["origin"]
    if recipe["scene"] == "remote":
        container, inner = _wrap(window, "window")
        frame.paste(container, (x - inner[0], y - inner[1]))
    else:
        frame.paste(window.convert("RGB"), (x, y))
    if recipe["cover"]:
        left, top, right, bottom = recipe["cover"]
        draw = ImageDraw.Draw(frame)
        draw.rectangle([left, top, right - 1, bottom - 1], fill=(70, 72, 80))
        draw.rectangle([left, top, right - 1, min(bottom, top + 24) - 1], fill=(52, 54, 60))
    return frame
