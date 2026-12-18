"""Veto visible empty results, truncated names and open actions on an already named PEF list.

No recognition by absence: an unfamiliar layout, a single empty table, or
an unreadable label alone says nothing about whether a list has data.
"""
from __future__ import annotations

import numpy as np
from PIL import Image


def _runs(mask: np.ndarray) -> np.ndarray:
    return np.flatnonzero(np.diff(np.r_[False, mask, False])).reshape(-1, 2)


def _two_empty_tables(ink: np.ndarray) -> bool:
    """The two tables show the same isolated, centred 'Nessun risultato' line.

    Compare the actual ink between tables. Either table can come first.
    A repeated count beside the margin is not a centred message.
    """
    lines = []
    for top, bottom in _runs(ink.sum(axis=1) >= 2):
        height = bottom - top
        if height < 5:
            continue
        band = ink[top:bottom]
        left, right = np.flatnonzero(band.any(axis=0))[[0, -1]]
        width = right + 1 - left
        if left < ink.shape[1] // 6 or not 7 * height <= width <= 13 * height:
            continue
        message = band[:, left:right+1]
        for y, x, other in lines:
            if (top-y > 10 * height and abs(left-x) <= 1 and message.shape == other.shape
                    and (message != other).mean() < .03):
                return True
        lines.append((top, left, message))
    return False


def _action_menu(grey: np.ndarray) -> bool:
    """Look for the shadowed white stack below the highlighted action.

    There are six actions or, on a restricted practice, only two.
    Require paired side shadows, a highlighted first row and evenly
    spaced labels so that a tooltip or white button cannot veto a list.
    """
    edges = (grey[:, 1:] >= 250) & (grey[:, :-1] < 242)
    for x in np.flatnonzero(edges.sum(axis=0) >= 20):
        for top, bottom in _runs(edges[:, x]):
            height = bottom - top
            if height < 20:
                continue
            start = x + 1
            for count in (2, 6):
                step = height / (count - 1)
                if step < 20 or top < step:
                    continue
                # One menu row is roughly four times wider than tall.
                block = grey[top:bottom, start:start+round(5 * step)]
                if block.shape[1] < 3.8 * step:
                    continue
                shadow = (block[:, :-1] >= 250) & (block[:, 1:] < 242)
                ends = np.flatnonzero(shadow.mean(axis=0) > .85)
                for right in ends[ends >= 3.8 * step]:
                    menu = grey[top-round(step):bottom, start:start+right+1]
                    highlight = menu[:round(step)]
                    if ((highlight >= 200) & (highlight <= 235)).mean() < .6:
                        continue
                    text = menu < 165
                    rows = _runs(text.sum(axis=1) >= 2)
                    if len(rows) != count or np.any(abs(np.diff(rows[:, 0]) - step) > step / 4):
                        continue
                    starts = [np.flatnonzero(text[a:b].any(axis=0))[0] for a, b in rows]
                    if min(starts) > 0 and max(starts) - min(starts) < step / 4:
                        return True
    return False


def _truncated_name(image: Image.Image, grey: np.ndarray, ink: np.ndarray) -> bool:
    """A trailing ellipsis in the identity column blocks the initial list only.

    Use the thumb under the populated row for scale and scroll position.
    After scrolling, the date and evidence tooltip remain useful even if
    the pinned name is abbreviated.
    """
    shaded = (grey >= 190) & (grey <= 225)
    for top, bottom in _runs(shaded.sum(axis=1) > image.width / 3):
        height = bottom - top
        if height < 6 or top < 3 * height:
            continue
        band = np.asarray(image.crop((0, top, image.width, top+1)).convert("RGB"))[0].astype(int)
        teal = (band[:, 2] > band[:, 1]) & (band[:, 1] - band[:, 0] > 16)
        spans = _runs(teal)
        for left, right in spans:
            if right - left < image.width / 3:
                continue
            row = ink[top-3*height:top-height, :image.width//2]
            if row[:, :left].any():
                continue
            # The selection checkbox can be taller than all the letters.
            # Estimate the baseline from the text to its right.
            ys = np.flatnonzero(row[:, left+4*height:].any(axis=1))
            if not len(ys):
                continue
            row = row[ys[0]:ys[-1]+1]
            if not height/2 <= len(row) <= 1.5 * height:
                continue
            depth = max(2, round(len(row) / 4))
            # Three small marks on the baseline, a word immediately to
            # their left and a cell gap before the next value.
            dots = _runs(row[-depth:].any(axis=0) & ~row[:-depth].any(axis=0))
            for i in range(len(dots) - 2):
                group = dots[i:i+3]
                start, end = group[0, 0], group[-1, 1]
                if not 14 * height < start-left < 30 * height or end + height >= row.shape[1]:
                    continue
                gaps = group[1:, 0] - group[:-1, 1]
                if (max(gaps) <= depth and max(group[:, 1] - group[:, 0]) <= depth+1
                        and row[:-depth, start-height:start].any() and not row[:, end:end+height].any()
                        and row[:, end+height:].any()):
                    return True
    return False


def blocked_list(image: Image.Image) -> bool:
    grey = np.asarray(image.convert("L"))
    ink = grey < 165
    # Ignore a dark host border or sidebar spanning the text rows.
    ink[:, ink.mean(axis=0) > .55] = False
    return _two_empty_tables(ink) or _action_menu(grey) or _truncated_name(image, grey, ink)
