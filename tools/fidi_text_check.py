"""The desktop's Gestione Fidi text rule (src/edge-agent/text_views.py, ADR 0050) on its own reader's lines.

Each record is one control screenshot labelled 5-8 by content, as tools/modal_shape_extraction.py --fidi-check returns
it: the reader's lines (text and four-corner box in the prepared image), its status, the view it gave
(result["_fidi_view"], absent when the reader stopped early) and the tooltip the DOM truth says the page drew. The
rule is read, never changed. The tooltip line of a frame is the line most like the truth tooltip (tooltip_score); the
cuts were fixed before the first run. A credit tooltip other than M. CONSAP fills no field, so the truth has no text
for it: there the tooltip is a line its base view (the same practice and window, no tooltip) does not have.
"""

from __future__ import annotations

import re
import sys
from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any

EDGE_AGENT = str(Path(__file__).resolve().parents[1] / "src" / "edge-agent")
if EDGE_AGENT not in sys.path:
    sys.path.append(EDGE_AGENT)

from text_views import CODE_DIGITS, TOOLTIP, _tooltip, fidi_view, line_top  # noqa: E402

from tools.window_shape_corpus import aspect_bucket, lot_width_bucket  # noqa: E402

FIDI_TOOLTIP_FIELDS = ("tooltip_descrizione_m_consap", "tooltip_descrizione_consap_dr_bis",
                       "tooltip_descrizione_ipoteca")
TOOLTIP_VIEWS = frozenset({"6", "7", "8"})
AT_LEAST = 0.75  # a line this like the truth tooltip is the tooltip
NEAR = 0.50  # below it a line is not the tooltip; between the two it is left unclassified
MIN_CHARS = 4  # shorter lines (a code cell, "G2") are never the tooltip
_CODE = re.compile(r"\s*(\d+)")


def tooltip_truth(rows: Sequence[Mapping[str, str]]) -> dict[str, str] | None:
    """The Gestione Fidi tooltip field that holds a value in a frame's DOM truth, with its outcome."""
    found = [{"field": row["field"], "value": row["value"], "outcome": row["outcome"]}
             for row in rows if row["field"] in FIDI_TOOLTIP_FIELDS and row["outcome"] != "VUOTO"]
    if len(found) > 1:
        raise ValueError(f"Two Gestione Fidi tooltips in one frame: {found}")
    return found[0] if found else None


def _norm(text: str) -> str:
    return "".join(text.upper().split())


def tooltip_score(text: str, truth: str) -> float:
    """How like the truth tooltip a line reads: a shorter line against the tooltip's start (the code part of a split
    tooltip), a longer one at its best window (a tooltip merged with a cell beside it)."""
    line, tooltip = _norm(text), _norm(truth)
    if len(line) < MIN_CHARS or not tooltip:
        return 0.0
    if len(line) <= len(tooltip):
        return SequenceMatcher(None, line, tooltip[:len(line)], autojunk=False).ratio()
    return max(SequenceMatcher(None, line[start:start + len(tooltip)], tooltip, autojunk=False).ratio()
               for start in range(len(line) - len(tooltip) + 1))


def read_view(record: Mapping[str, Any]) -> str:
    """The view the reader gave: "5" to "8", or none with the reader's status when it stopped before the rule."""
    view = record["fidi_view"]
    return f"none:{record['status']}" if view is None else view.split()[-1]


def cells_of(record: Mapping[str, Any]) -> list[str]:
    """The overall count holds v2 and the lot's random sizes; the lot's control column repeats v2's practices at
    1912 x 1012 and is counted apart. A named shape is its own cell, a random size goes by width and by proportion."""
    if record["shape"] == "control":
        return ["control lot"] if record["panel"] == "lot" else ["overall", "control v2"]
    if record["family"] == "random":
        width, height = record["size"]
        return ["overall", f"random width {lot_width_bucket(width)}", f"random aspect {aspect_bucket((width, height))}"]
    return ["overall", record["shape"]]


def confusions(records: Sequence[Mapping[str, Any]]) -> dict[str, dict[str, dict[str, int]]]:
    """Per cell: each content label against the views the reader gave."""
    counts: dict[str, dict[str, Counter[str]]] = defaultdict(lambda: defaultdict(Counter))
    for record in records:
        for cell in cells_of(record):
            counts[cell][record["label"]][read_view(record)] += 1
    return {cell: {label: dict(sorted(found.items())) for label, found in sorted(labels.items())}
            for cell, labels in counts.items()}


BaseLines = dict[tuple[str, str, str], list[Mapping[str, Any]]]


def _base_lines(records: Sequence[Mapping[str, Any]]) -> BaseLines:
    """The base view's lines of each practice at each window, by (panel, practice, shape)."""
    return {(r["panel"], r["practice"], r["shape"]): r["lines"] for r in records if r["kind"] == "fidi-base"}


def _new_on(record: Mapping[str, Any], line: Mapping[str, Any], base: BaseLines) -> bool | None:
    """Whether a line of a tooltip frame is missing from its base view; None without a base view."""
    lines = base.get((record["panel"], record["practice"], record["shape"]))
    if lines is None:
        return None
    text = _norm(line["text"])
    return not any(SequenceMatcher(None, text, _norm(other["text"]), autojunk=False).ratio() >= AT_LEAST
                   for other in lines)


def _where(record: Mapping[str, Any], line: Mapping[str, Any]) -> dict[str, Any]:
    top = line_top(line)
    return {"id": record["id"], "panel": record["panel"], "shape": record["shape"], "size": list(record["size"]),
            "label": record["label"], "read": read_view(record), "top": top,
            "top_share": round(top / record["image_height"], 4)}


def _matches(record: Mapping[str, Any], base: BaseLines) -> list[dict[str, Any]]:
    """Every line the TOOLTIP pattern matches, whether the rule took it (the topmost) and whether it is the tooltip:
    True, False, or None when its likeness to the truth tooltip falls between NEAR and AT_LEAST, or when a tooltip
    without truth text has no base view to compare with."""
    picked = _tooltip(record["lines"])
    truth = record["truth"]
    rows = []
    for line in record["lines"]:
        if not TOOLTIP.match(line["text"]):
            continue
        score = None
        if truth is not None:
            score = tooltip_score(line["text"], truth["value"])
            verdict = True if score >= AT_LEAST else False if score < NEAR else None
        else:
            verdict = _new_on(record, line, base) if record["label"] in TOOLTIP_VIEWS else False
        rows.append({**_where(record, line), "text": line["text"], "topmost": picked is not None and picked[0] is line,
                     "score": None if score is None else round(score, 3), "is_tooltip": verdict})
    return rows


def false_tooltips(records: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """The lines the TOOLTIP pattern matches that are not the tooltip the page drew."""
    base = _base_lines(records)
    return [row for record in records for row in _matches(record, base) if row["is_tooltip"] is False]


def unclassified_matches(records: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    base = _base_lines(records)
    return [row for record in records for row in _matches(record, base) if row["is_tooltip"] is None]


def tooltip_problems(records: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """The tooltip frames (6, 7, 8) where the tooltip line is missing, the pattern misses it, its code or meaning reads
    wrong, another match lies above it, or the view read differs from the label."""
    base = _base_lines(records)
    rows = []
    for record in records:
        if record["label"] not in TOOLTIP_VIEWS:
            continue
        truth = record["truth"]
        if truth is not None:
            scored = sorted(((tooltip_score(line["text"], truth["value"]), index)
                             for index, line in enumerate(record["lines"])), reverse=True)
        else:  # the topmost line its base view lacks, the TOOLTIP pattern's lines first
            new = [index for index, line in enumerate(record["lines"]) if _new_on(record, line, base)]
            new.sort(key=lambda index: (not TOOLTIP.match(record["lines"][index]["text"]),
                                        line_top(record["lines"][index])))
            scored = [(1.0, index) for index in new]
        best = record["lines"][scored[0][1]] if scored else None
        tooltip = best if scored and scored[0][0] >= AT_LEAST else None
        match = TOOLTIP.match(tooltip["text"]) if tooltip is not None else None
        code_true = _CODE.match(truth["value"]).group(1) if truth is not None and _CODE.match(truth["value"]) else None
        code_read = match.group(1).translate(CODE_DIGITS) if match else None
        line_view = fidi_view([tooltip]) if tooltip is not None else None
        picked = _tooltip(record["lines"])
        reasons = [reason for reason, failed in (
            ("no base view to compare", truth is None and _new_on(record, {"text": ""}, base) is None),
            ("no tooltip line", tooltip is None),
            ("pattern misses the tooltip", tooltip is not None and match is None),
            ("code misread", match is not None and code_true is not None and code_read != code_true),
            ("meaning misread", match is not None and line_view != record["label"]),
            ("another match above", match is not None and (picked is None or picked[0] is not tooltip)),
            ("view differs", read_view(record) != record["label"])) if failed]
        if reasons:
            line = tooltip or best
            rows.append({**(_where(record, line) if line is not None else
                            {"id": record["id"], "panel": record["panel"], "shape": record["shape"],
                             "size": list(record["size"]), "label": record["label"], "read": read_view(record)}),
                         "reference": "base view" if truth is None else "truth",
                         "outcome": None if truth is None else truth["outcome"],
                         "truth": None if truth is None else truth["value"],
                         "tooltip_text": None if tooltip is None else tooltip["text"],
                         "best_text": None if best is None else best["text"],
                         "best_score": round(scored[0][0], 3) if scored else None,
                         "matches_pattern": match is not None, "code_read": code_read, "code_true": code_true,
                         "line_view": line_view, "reasons": reasons})
    return rows


def group_by_text(rows: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Matching lines grouped by their text: frames, times topmost, label against read view."""
    groups: dict[str, list[Mapping[str, Any]]] = defaultdict(list)
    for row in rows:
        groups[row["text"]].append(row)
    return sorted(({"text": text, "frames": len(found), "topmost": sum(row["topmost"] for row in found),
                    "label_read": dict(Counter(f"{row['label']}->{row['read']}" for row in found)),
                    "tops": sorted({round(row["top_share"], 2) for row in found})}
                   for text, found in groups.items()), key=lambda group: (-group["frames"], group["text"]))


__all__ = ["AT_LEAST", "FIDI_TOOLTIP_FIELDS", "NEAR", "cells_of", "confusions", "false_tooltips", "group_by_text",
           "read_view", "tooltip_problems", "tooltip_score", "tooltip_truth", "unclassified_matches"]
