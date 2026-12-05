"""Control-only probes of the promoted DINOv3 router (ADR 0050): how flat a real frame can be, and whether a BPER
window nested in a remote desktop is located.

``blank_stddev`` is the statistic a blank-frame check would read: the grey spread of the frame at 256 px wide.
``nested_recipes`` plans remote-desktop frames: a control screenshot, unscaled, as a non-maximized window covering
30-80 % of a 1920 x 1080, 2560 x 1440 or 3840 x 2160 desktop, uniform or busy, bare (as the simulator draws it) or
framed by a title bar and border. The rectangle of the page viewport is known by construction. Pure Python and
Pillow; the Modal runs are tools/modal_train_shape_router.py ::blank and ::nested.
"""

from __future__ import annotations

import hashlib
import math
import random
import statistics
from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from functools import lru_cache
from typing import Any

from PIL import Image, ImageStat

from tools.dino_router_benchmark import PAGES
from tools.make_framing_corpus import _background, _wrap

BLANK_WIDTH = 256
NESTED_MONITORS = ((1920, 1080), (2560, 1440), (3840, 2160))
NESTED_SHARE = (0.30, 0.80)  # of the desktop's area the window covers, title bar and border included
NESTED_MARGIN = 16
BACKGROUNDS = ("uniform", "busy")
CHROMES = ("bare", "framed")
UNIFORM_COLOURS = ((0, 0, 0), (32, 34, 38), (222, 226, 232))  # black, dark and light desktops
FAMILY = {"2": "1", "6": "5", "7": "5", "8": "5"}  # Elenco and Gestione Fidi views as one page each
STEPS = ("direct", "sweep", "frame_window", "localized", "locate_window")


# ============================================================
# Blank frames
# ============================================================


def blank_stddev(image: Image.Image) -> float:
    """The grey standard deviation of the frame: convert("L"), resized to 256 px wide (Pillow's default bicubic),
    ImageStat stddev."""
    grey = image.convert("L")
    small = grey.resize((BLANK_WIDTH, max(1, round(BLANK_WIDTH * grey.height / grey.width))))
    return float(ImageStat.Stat(small).stddev[0])


def _quantile(values: Sequence[float], share: float) -> float:
    """Nearest rank: the smallest value with at least ``share`` of the values at or below it."""
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, max(0, math.ceil(share * len(ordered)) - 1))]


def stddev_summary(rows: Sequence[Mapping[str, Any]], lowest: int = 5) -> dict[str, Any]:
    """Frames, minimum, 0.1 % quantile (nearest rank: the minimum under 1000 frames) and the lowest frames."""
    ordered = sorted(rows, key=lambda row: (row["stddev"], row["file"]))
    return {"frames": len(rows), "min": round(ordered[0]["stddev"], 3),
            "q0.001": round(_quantile([row["stddev"] for row in rows], 0.001), 3),
            "lowest": [{"file": row["file"], "label": row["label"], "stddev": round(row["stddev"], 3)}
                       for row in ordered[:lowest]]}


# ============================================================
# Nested windows
# ============================================================


@dataclass(frozen=True)
class Window:
    key: str
    view: str  # a page of PAGES, or a negative ("home", "negative")
    size: tuple[int, int]


@lru_cache(maxsize=None)
def _framed(size: tuple[int, int]) -> tuple[tuple[int, int], tuple[int, int]]:
    """The size of the framed window and where its viewport sits in it (make_framing_corpus._wrap)."""
    container, inner = _wrap(Image.new("L", size), "window")
    return container.size, inner[:2]


def _outer(window: Window, chrome: str) -> tuple[tuple[int, int], tuple[int, int]]:
    return _framed(window.size) if chrome == "framed" else (window.size, (0, 0))


def _fits(window: Window, chrome: str, monitor: tuple[int, int]) -> bool:
    (width, height), _ = _outer(window, chrome)
    share = width * height / (monitor[0] * monitor[1])
    return (NESTED_SHARE[0] <= share <= NESTED_SHARE[1]
            and width + 2 * NESTED_MARGIN <= monitor[0] and height + 2 * NESTED_MARGIN <= monitor[1])


def nested_recipes(windows: Sequence[Window], seed: str) -> list[dict[str, Any]]:
    """One frame per desktop size, background, chrome and view where a window of the view covers 30-80 % of it: the
    window by a salted hash of its key, its place and the uniform colour from the seed."""
    views = sorted({window.view for window in windows})
    recipes = []
    for monitor in NESTED_MONITORS:
        for background in BACKGROUNDS:
            for chrome in CHROMES:
                cell = f"{seed}/{monitor[0]}x{monitor[1]}/{background}/{chrome}"
                for view in views:
                    fitting = [w for w in windows if w.view == view and _fits(w, chrome, monitor)]
                    if not fitting:
                        continue
                    window = min(fitting, key=lambda w: hashlib.sha256(f"{cell}/{w.key}".encode()).hexdigest())
                    rng = random.Random(f"{cell}/{view}")
                    (width, height), (inset_x, inset_y) = _outer(window, chrome)
                    x = rng.randint(NESTED_MARGIN, monitor[0] - width - NESTED_MARGIN)
                    y = rng.randint(NESTED_MARGIN, monitor[1] - height - NESTED_MARGIN)
                    colour = list(rng.choice(UNIFORM_COLOURS)) if background == "uniform" else None
                    left, top = x + inset_x, y + inset_y
                    recipes.append({
                        "file": f"{window.key}__{monitor[0]}x{monitor[1]}__{background}__{chrome}",
                        "key": window.key, "view": view, "monitor": list(monitor), "background": background,
                        "colour": colour, "chrome": chrome, "viewport": list(window.size),
                        "rect": [left, top, left + window.size[0], top + window.size[1]],
                        "outer": [x, y, x + width, y + height],
                        "share": round(width * height / (monitor[0] * monitor[1]), 3)})
    return recipes


def compose_nested(recipe: Mapping[str, Any], window: Image.Image) -> Image.Image:
    """The desktop of a recipe with the window pasted unscaled, framed or bare."""
    if window.size != tuple(recipe["viewport"]):
        raise ValueError(f"{recipe['key']}: the window is {window.size}, the recipe was made for {recipe['viewport']}")
    monitor = (recipe["monitor"][0], recipe["monitor"][1])
    frame = (Image.new("RGB", monitor, tuple(recipe["colour"])) if recipe["background"] == "uniform"
             else _background(monitor, "busy", random.Random(recipe["file"])))
    if recipe["chrome"] == "framed":
        container, _ = _wrap(window.convert("RGB"), "window")
        frame.paste(container, tuple(recipe["outer"][:2]))
    else:
        frame.paste(window.convert("RGB"), tuple(recipe["rect"][:2]))
    return frame


def _page(view: str | None) -> str | None:
    return FAMILY.get(view, view) if view is not None else None


def _right(view: str, page: str | None) -> bool:
    """A target answered with its page, Elenco and Gestione Fidi as one page each; a negative refused."""
    return _page(page) == _page(view) if view in PAGES else page is None


def nested_summary(rows: Sequence[Mapping[str, Any]]) -> dict[str, dict[str, Any]]:
    """Over all and per case, desktop size, background and chrome: crops framed whole, IoU of frame_window's rect and
    of the rect locate_window leaves the app with (the whole crop when it gives none), the direct and the localized
    answers (targets right with Elenco and Gestione Fidi as one page each; negatives
    accepted), locate_window's reasons and median seconds per step."""
    groups: dict[str, list[Mapping[str, Any]]] = defaultdict(list)
    for row in rows:
        groups["all"].append(row)
        for key in ("case", "monitor", "background", "chrome"):
            if key in row:
                value = row[key]
                groups[f"{key} {'x'.join(map(str, value)) if isinstance(value, list) else value}"].append(row)
    summary = {}
    for name, members in groups.items():
        targets = [row for row in members if row["view"] in PAGES]
        found: dict[str, Any] = {
            "frames": len(members), "targets": len(targets),
            "whole_crop": sum(bool(row["whole_crop"]) for row in members),
            "iou_median": round(statistics.median(row["iou"] for row in members), 3),
            "iou_at_least_0.9": sum(row["iou"] >= 0.9 for row in members),
            "locate_iou_at_least_0.9": sum(row["locate_iou"] >= 0.9 for row in members)}
        for step in ("direct", "localized"):
            found[f"{step}_right"] = f"{sum(_right(row['view'], row[step]['page']) for row in targets)}/{len(targets)}"
            found[f"{step}_false_accepts"] = sum(row["view"] not in PAGES and row[step]["page"] is not None
                                                 for row in members)
        found["locate_reasons"] = dict(Counter(row["locate"]["reason"] for row in members))
        found["seconds_median"] = {step: round(statistics.median(row["seconds"][step] for row in members), 3)
                                   for step in STEPS if all(step in row["seconds"] for row in members)}
        summary[name] = found
    return summary


def locate_summary(calls: Sequence[Mapping[str, Any]]) -> dict[str, dict[str, Any]]:
    """locate_window's calls per pass, and per pass with case and desktop size: targets on their page (Elenco and
    Gestione Fidi as one page each), answers without a rect, negatives given a page, rects at IoU 0.9 or more with the
    true window (the whole image when there is no rect), memo hits, reasons and the spread of seconds per call."""
    groups: dict[str, list[Mapping[str, Any]]] = defaultdict(list)
    for call in calls:
        groups[call["pass"]].append(call)
        groups[f"{call['pass']} / {call['case']} {'x'.join(map(str, call['monitor']))}"].append(call)
    summary = {}
    for name, members in groups.items():
        targets = [call for call in members if call["view"] in PAGES]
        seconds = [call["seconds"] for call in members]
        summary[name] = {
            "frames": len(members), "targets": len(targets),
            "right": f"{sum(_right(call['view'], call['page']) for call in targets)}/{len(targets)}",
            "rect_none": sum(call["rect"] is None for call in members),
            "negatives_accepted": sum(call["view"] not in PAGES and call["page"] is not None for call in members),
            "iou_at_least_0.9": sum(call["iou"] >= 0.9 for call in members),
            "memo_hits": sum(bool(call["memo_hit"]) for call in members),
            "reasons": dict(Counter(call["reason"] for call in members)),
            "seconds": {"min": min(seconds), "median": round(statistics.median(seconds), 3),
                        "p95": _quantile(seconds, 0.95), "max": max(seconds)}}
    return summary


__all__ = ["BACKGROUNDS", "BLANK_WIDTH", "CHROMES", "NESTED_MARGIN", "NESTED_MONITORS", "NESTED_SHARE", "STEPS",
           "UNIFORM_COLOURS", "Window", "blank_stddev", "compose_nested", "locate_summary", "nested_recipes",
           "nested_summary", "stddev_summary"]
