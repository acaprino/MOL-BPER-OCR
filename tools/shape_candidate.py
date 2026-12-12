"""Which router head goes to the single test measurement (ADR 0049): the rule of tools/shape_candidate_rule.json.

The scorer lives in tools/modal_train_shape_router.py (``candidate``); this module holds what it decides with, so the
suite can check it: the F2 answer of a frame, the panel the choice reads, its cells, the choice, and the monitor frames
the desktop path is measured on. Pure Python and Pillow; the Gestione Fidi text rule is the desktop's own
(src/edge-agent/text_views.py).
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
import math
import random
import statistics
import sys
from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from PIL import Image

from tools.dino_router_benchmark import PAGES, REJECTS
from tools.make_framing_corpus import _wrap
from tools.window_shape_corpus import HOME_KIND, NAMED, RANDOM, ShapeScreen, aspect_bucket, lot_width_bucket

EDGE_AGENT = str(Path(__file__).resolve().parents[1] / "src" / "edge-agent")
if EDGE_AGENT not in sys.path:
    sys.path.append(EDGE_AGENT)

from frame_normalize import CONTENT_RECT, WINDOW_RECT  # noqa: E402
from dinov3_router import DATASETS  # noqa: E402
from text_views import fidi_screen  # noqa: E402

Rect = tuple[int, int, int, int]
RULE = Path(__file__).with_name("shape_candidate_rule.json")
CANDIDATES = ("frozen", "retrained")  # in this order: a tie keeps the frozen head
FIDI = frozenset({"5", "6", "7", "8"})
NO_LINES = "no-ocr-lines"  # the answer of a Gestione Fidi frame whose OCR lines are missing: never a label
LOT_PREFIX = "lot:"


# ============================================================
# The F2 answer, the panel and its cells
# ============================================================


def f2_answer(page: str | None, label: str | None, lines: Sequence[Mapping[str, Any]] | None) -> str | None:
    """The head's page; for a Gestione Fidi frame the head routes to Gestione Fidi, the view its OCR text shows."""
    if page in FIDI and label in FIDI:
        return NO_LINES if lines is None else fidi_screen(lines).split()[-1]
    return page


def choice_panel(v2_control: Sequence[ShapeScreen], lot: Sequence[ShapeScreen]) -> list[ShapeScreen]:
    """The v2 control panel and the lot's random sizes; lot ids are prefixed, the lot's control column left out."""
    return [*v2_control, *(dataclasses.replace(s, id=f"{LOT_PREFIX}{s.id}") for s in lot if s.family == RANDOM)]


def candidate_cells(screens: Sequence[ShapeScreen]) -> dict[str, list[ShapeScreen]]:
    """Each named shape, and the random sizes by width (cut at 3500) and by aspect."""
    cells: dict[str, list[ShapeScreen]] = defaultdict(list)
    for screen in screens:
        if screen.family == RANDOM:
            cells[f"random width {lot_width_bucket(screen.size[0])}"].append(screen)
            cells[f"random aspect {aspect_bucket(screen.size)}"].append(screen)
        else:
            cells[screen.shape].append(screen)
    return dict(sorted(cells.items(), key=lambda item: (item[0].startswith("random"), item[0])))


def panel_errors(report: Mapping[str, Any]) -> int:
    """Each frame of the panel once: wrong or refused targets, false accepts, Home accepted."""
    overall = report["overall"]
    homes = sum(count for answer, count in overall["homes"].items() if answer != "reject")
    return overall["target_frames"] - overall["correct_page"] + overall["false_accepts"] + homes


def f2_errors(screens: Sequence[ShapeScreen], answers: Mapping[str, str | None]) -> dict[str, Any]:
    """Every frame answered wrong, as label -> answer: a refusal is ``reject``, an accepted Home ``home``."""
    frames = []
    for screen in screens:
        answer = answers[screen.id]
        if answer == (None if screen.label in REJECTS else screen.label):
            continue
        frames.append({"id": screen.id, "shape": screen.shape, "size": list(screen.size),
                       "label": "home" if screen.kind == HOME_KIND else screen.label, "answer": answer or "reject"})
    return {"counts": dict(Counter(f"{row['label']}->{row['answer']}" for row in frames)), "frames": frames}


def changed_keys(recorded: Mapping[str, Any], found: Mapping[str, Any]) -> list[str]:
    """The keys of a preregistration whose value differs now, or that only one side has."""
    return sorted(key for key in {*recorded, *found} if recorded.get(key) != found.get(key))


def choose(reports: Mapping[str, Mapping[str, Any]]) -> dict[str, Any]:
    """Every cell accepted, then the higher lowest cell, then fewer errors; a tie keeps the frozen head."""
    keys = {name: (bool(reports[name]["accepted"]), float(reports[name]["min_cell_rate"]), -panel_errors(reports[name]))
            for name in CANDIDATES}
    chosen = sorted(CANDIDATES, key=keys.__getitem__, reverse=True)[0]  # stable: equal keys keep CANDIDATES order
    return {"chosen": chosen, "accepted": keys[chosen][0],
            "keys": {name: {"accepted": key[0], "min_cell_rate": key[1], "errors": -key[2]} for name, key in keys.items()}}


# ============================================================
# Desktop compositions (tools/window_corpus.compose draws them)
# ============================================================

DESKTOP_MONITORS = ((1920, 1080), (2560, 1440), (3840, 2160))
DESKTOP_MARGIN = 16
HIDDEN_SHARE = (0.15, 0.35)  # of the window's side past the monitor's edge
# case -> (window_corpus scene, drawn background): a uniform desktop is the branch detect_app_rect() takes; other
# windows on a desktop whose corners still agree (busy) take it too and crop them along; a taskbar makes the corners
# disagree, so the window is left to the router's locate_window(); os-window gives the OS rectangle of a window with a
# title bar (the 0.70 shortcut).
DESKTOP_CASES = {"uniform": ("plain", "black"), "busy": ("busy", "busy"), "taskbar": ("plain", "light-desktop"),
                 "os-window": ("remote", "busy"), "off-edge": ("off-edge", "busy")}


def _desktop_recipe(key: str, size: tuple[int, int], case: str, rng: random.Random) -> dict[str, Any] | None:
    width, height = size
    outer, inset = size, (0, 0)
    if case == "os-window":
        container, inner = _wrap(Image.new("L", size), "window")
        outer, inset = container.size, inner[:2]
    full = (outer[0] + 2 * DESKTOP_MARGIN, outer[1] + 2 * DESKTOP_MARGIN)
    options: dict[str | None, tuple[int, tuple[int, int]]] = {None: (0, full)}
    if case == "off-edge":  # past one edge a monitor can take, the visible part kept clear of the other edges
        share = rng.uniform(*HIDDEN_SHARE)
        options = {}
        for side in ("left", "top", "right", "bottom"):
            cut = round(share * (width if side in ("left", "right") else height))
            options[side] = (cut, (full[0] - cut - DESKTOP_MARGIN, full[1]) if side in ("left", "right")
                             else (full[0], full[1] - cut - DESKTOP_MARGIN))
    monitors = {side: next((m for m in DESKTOP_MONITORS if need[0] <= m[0] and need[1] <= m[1]), None)
                for side, (_, need) in options.items()}
    feasible = [side for side, found in monitors.items() if found is not None]
    if not feasible:
        return None
    edge = rng.choice(feasible)
    hidden, monitor = options[edge][0], monitors[edge]
    assert monitor is not None
    x =rng.randint(DESKTOP_MARGIN, monitor[0] - outer[0] - DESKTOP_MARGIN) + inset[0] if edge not in ("left", "right") \
        else (-hidden if edge == "left" else monitor[0] - width + hidden)
    y = rng.randint(DESKTOP_MARGIN, monitor[1] - outer[1] - DESKTOP_MARGIN) + inset[1] if edge not in ("top", "bottom") \
        else (-hidden if edge == "top" else monitor[1] - height + hidden)
    scene, drawn = DESKTOP_CASES[case]
    return {"key": key, "case": case, "scene": scene, "drawn": drawn, "background": "", "cover": None,
            "file": f"{key}__{case}", "capture": key, "monitor": list(monitor), "viewport": [width, height],
            "origin": [x, y],
            "rect": [max(0, x), max(0, y), min(monitor[0], x + width), min(monitor[1], y + height)],
            "os_rect": [x - inset[0], y - inset[1], x - inset[0] + outer[0], y - inset[1] + outer[1]]
            if case == "os-window" else None}


def desktop_recipes(key: str, size: tuple[int, int], seed: str) -> list[dict[str, Any]]:
    """The monitor frames of one window: each case whose monitor can hold it, the same for the same seed."""
    found = (_desktop_recipe(key, size, case, random.Random(f"{seed}/{key}/{case}")) for case in DESKTOP_CASES)
    return [recipe for recipe in found if recipe is not None]


def final_rect(strategy: str, monitor: tuple[int, int], os_rect: Rect | None,
               located: tuple[bool, Rect | None] | None, app_rect: Rect | None) -> Rect:
    """The rectangle of the monitor frame normalize_frame() handed on, from the strategy that acted and what the
    locator returned (inside the OS window or the whole frame); a content rectangle without one is detect_app_rect's."""
    width, height = monitor
    if strategy == WINDOW_RECT and os_rect is not None:
        return (max(0, os_rect[0]), max(0, os_rect[1]), min(width, os_rect[2]), min(height, os_rect[3]))
    if strategy == CONTENT_RECT:
        if located is not None and located[1] is not None:
            within, rect = located
            if within and os_rect is not None:
                left, top = max(0, os_rect[0]), max(0, os_rect[1])
                return (left + rect[0], top + rect[1], left + rect[2], top + rect[3])
            return tuple(rect)  # type: ignore[return-value]
        if app_rect is not None:
            return tuple(app_rect)  # type: ignore[return-value]
    return (0, 0, width, height)


def desktop_sample(screens: Sequence[ShapeScreen], per_group: int, seed: str) -> list[ShapeScreen]:
    """Up to ``per_group`` screens of each width bucket and view (Home and the other negatives apart), by a salted
    hash of their ids."""
    groups: dict[tuple[str, str], list[ShapeScreen]] = defaultdict(list)
    for screen in screens:
        view = screen.label if screen.label in PAGES else ("home" if screen.kind == HOME_KIND else "negative")
        groups[(lot_width_bucket(screen.size[0]), view)].append(screen)
    picked = []
    for _, members in sorted(groups.items()):
        members.sort(key=lambda s: hashlib.sha256(f"{seed}/{s.id}".encode()).hexdigest())
        picked += members[:per_group]
    return picked


def _right(row: Mapping[str, Any]) -> bool:
    """A target answered with its page, Gestione Fidi as one page; a negative refused."""
    label, page = row["label"], row["page"]
    if label in PAGES:
        return page == label or (label in FIDI and page in FIDI)
    return page is None


def _path(row: Mapping[str, Any]) -> str:
    if row["reason"] == "no-locator":
        return "detect_app_rect"
    return "localized, aligned" if row["clipped"] else str(row["reason"]).split(":")[0]


def _quantile(values: Sequence[float], share: float) -> float:
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, max(0, math.ceil(share * len(ordered)) - 1))]


def desktop_summary(rows: Sequence[Mapping[str, Any]]) -> dict[str, dict[str, Any]]:
    """Per case and over all: strategies, paths, IoU with the visible page, targets answered right with Gestione Fidi
    as one page (the text rule is not rerun on composed frames), false accepts, seconds per frame by path."""
    cases: dict[str, list[Mapping[str, Any]]] = defaultdict(list)
    for row in rows:
        cases[row["case"]].append(row)
        cases["all"].append(row)
    summary = {}
    for case, members in cases.items():
        targets = [row for row in members if row["label"] in PAGES]
        timing: dict[str, list[float]] = defaultdict(list)
        for row in members:
            timing[_path(row)].append(row["seconds"])
        summary[case] = {
            "frames": len(members), "strategies": dict(Counter(row["strategy"] for row in members)),
            "paths": {path: len(spent) for path, spent in sorted(timing.items())},
            "iou_median": round(statistics.median(row["iou"] for row in members), 3),
            "iou_at_least_0.9": sum(row["iou"] >= 0.9 for row in members),
            "right": f"{sum(_right(row) for row in targets)}/{len(targets)}",
            "false_accepts": sum(row["label"] not in PAGES and row["page"] is not None for row in members),
            "seconds": {path: {"median": round(statistics.median(spent), 3), "p95": round(_quantile(spent, 0.95), 3)}
                        for path, spent in sorted(timing.items())}}
    return summary


def intersection_over_union(found: Sequence[int], truth: Sequence[int]) -> float:
    left, top = max(found[0], truth[0]), max(found[1], truth[1])
    right, bottom = min(found[2], truth[2]), min(found[3], truth[3])
    inner = max(0, right - left) * max(0, bottom - top)
    area = (found[2] - found[0]) * (found[3] - found[1]) + (truth[2] - truth[0]) * (truth[3] - truth[1]) - inner
    return inner / area if area else 0.0


# ============================================================
# Promotion: the measured head into the desktop router artifact
# ============================================================

SHIPPED_INPUTS = {"squash-224": 224, "squash-448": 448}  # the desktop router squashes the frame to its side


def _head_shape(head: Mapping[str, Any]) -> tuple[int, int, frozenset[int], int]:
    """Centre length, weight rows, their lengths and bias length of a linear head."""
    return len(head["centre"]), len(head["weight"]), frozenset(map(len, head["weight"])), len(head["bias"])


def promoted_artifact(shipped: Mapping[str, Any], head: bytes, head_sha256: str) -> dict[str, Any]:
    """The desktop router artifact with a measured head in it, as _app_router() measured it (ADR 0050): the head's
    centre, weights, bias, input side and threshold. The backbone and the spatial references that locate_window()
    reads (patch grids and detector, built on the native HD corpus) stay the shipped ones."""
    if hashlib.sha256(head).hexdigest() != head_sha256:
        raise ValueError(f"Not the measured head: its sha256 differs from {head_sha256}")
    data = json.loads(head)
    if (data["input"] not in SHIPPED_INPUTS or data["labels"] != shipped["labels"]
            or data["train_corpus"] not in DATASETS or _head_shape(data) != _head_shape(shipped)):
        raise ValueError(f"The desktop router cannot run a head with input {data['input']}, labels {data['labels']}, "
                         f"training corpus {data['train_corpus']} and shape {_head_shape(data)}")
    return {
        **shipped,
        "centre": data["centre"], "weight": data["weight"], "bias": data["bias"],
        "side": SHIPPED_INPUTS[data["input"]], "thresholds": {"linear": data["threshold"]},
        "torch": data["torch"], "seed": data["seed"],
        "dataset": data["train_corpus"], "selection_dataset": data["selection_corpus"],
        "spatial_dataset": shipped.get("spatial_dataset", shipped["dataset"]), "head_sha256": head_sha256,
    }


__all__ = ["CANDIDATES", "DESKTOP_MARGIN", "FIDI", "LOT_PREFIX", "NAMED", "NO_LINES", "RULE", "candidate_cells",
           "choice_panel", "choose", "desktop_recipes", "desktop_sample", "desktop_summary", "f2_answer", "final_rect",
           "intersection_over_union", "panel_errors", "promoted_artifact"]
