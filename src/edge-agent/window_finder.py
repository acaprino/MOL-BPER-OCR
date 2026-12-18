"""Where a window's sides are, read from the pixels around a point known to be inside it.

A backbone can say where the content of a PEF page is, not where its window ends: the empty part of
a page looks like any empty surface (.scratch/monitor-schermo/selezione-software.md, fourth measure).
A window's side is a different kind of evidence: a straight line where the colour changes along the
whole side and meets the perpendicular sides at the corners. This module reads only that. It names
no page and loads no model.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from PIL import Image

Rect = tuple[int, int, int, int]


@dataclass(frozen=True)
class WindowVisibility:
    """Whether a located window is completely visible or partially clipped/covered."""

    partial: bool
    clipped_sides: tuple[str, ...] = ()
    covered_sides: tuple[str, ...] = ()

COLOUR_STEP = 8    # colour change between neighbouring pixels (catches light header [246,248,250] on white)
LINE_GAP = 2       # lines within this distance are one line; smaller than a 4 px window border
CANDIDATES = 8     # lines kept by side_candidates() (used by probe_windows)
LOCAL_K = 12       # candidate lines per side from the content band
GLOBAL_K = 4       # extra candidate lines per side from the full monitor
ENDPOINT_K = 3     # strongest perpendicular walls whose run endpoints seed the orthogonal sides
ENDPOINT_GAP = 10  # max pixel gap when tracing a wall's continuous run to find its corner
MIN_SIDE_COV = 0.35
CORNER_COV = 0.80  # effective score for a weak side where both strong (>=0.85) perpendicular walls stop
MONITOR_COV = 0.90 # below a full edge (1.0), above an overhanging internal edge so off-edge beats inner panels
OVERHANG_PENALTY = 0.10  # per overhanging end on a side (discriminates internal panels from true window corners)
CONTENT_WEIGHT = 0.45  # reward enclosing the backbone's content box (prevents internal panels winning)
AREA_WEIGHT = 0.08     # tie-breaker: among equally closed enclosures of the content, innermost wins
EXTEND_THRESHOLD = 0.5
MIN_WINDOW_SIDE = 200
BORDER_SNAP = 6    # max width (px) of a window's own outer frame/bezel snapped onto the closed rect
TASKBAR_MARGIN = 64  # height margin under which a top-to-bottom window counts as full usable height
COVER_PROBE_OFFSET = 10  # skip past the window's own bezel when testing if an edge overhangs a corner
COVER_PROBE_LEN = 20
BEZEL_AGREE = 0.75  # a border inset into the page must closely match the patch box
WORK_AREA_MARGIN = 96  # deepest a panel or taskbar reaches from the monitor's edge: a 48 px taskbar at 200 %
WORK_AREA_COVER = 0.97  # a panel's edge runs across the whole monitor; a window's edge seldom does
WORK_AREA_AGREE = 0.5  # the work area's framing overrides the monitor's only when it overlaps the content this much
PATCH_COLUMNS = 32  # width of the shipped screen grid


def _channel_step(a: np.ndarray, b: np.ndarray, threshold: int) -> np.ndarray:
    """True where any RGB channel of uint8 arrays `a` and `b` differs by more than `threshold`."""
    diff = np.maximum(a, b) - np.minimum(a, b)
    return (diff[:, :, 0] > threshold) | (diff[:, :, 1] > threshold) | (diff[:, :, 2] > threshold)


def colour_steps(image: Image.Image) -> tuple[np.ndarray, np.ndarray]:
    """Where the colour changes between horizontal neighbours and between vertical ones.

    `across[y, x]` is a change between columns x-1 and x: a vertical line at x. `down[y, x]` is a change
    between rows y-1 and y: a horizontal line at y. Both have the size of the image; row and column 0 are empty.
    """
    pixels = np.asarray(image.convert("RGB"), dtype=np.uint8)
    across = np.zeros(pixels.shape[:2], dtype=bool)
    down = np.zeros(pixels.shape[:2], dtype=bool)
    across[:, 1:] = _channel_step(pixels[:, 1:], pixels[:, :-1], COLOUR_STEP)
    down[1:, :] = _channel_step(pixels[1:, :], pixels[:-1, :], COLOUR_STEP)
    return across, down


def _region_steps(pixels: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Neighbouring colour steps that also differ across a 4 px span, rejecting 1-2 px UI hairlines."""
    height, width = pixels.shape[:2]
    across = np.zeros((height, width), dtype=bool)
    down = np.zeros((height, width), dtype=bool)
    across[:, 1:] = _channel_step(pixels[:, 1:], pixels[:, :-1], COLOUR_STEP)
    down[1:, :] = _channel_step(pixels[1:, :], pixels[:-1, :], COLOUR_STEP)
    if width >= 5:
        across[:, 2:-2] &= _channel_step(pixels[:, 4:], pixels[:, :-4], COLOUR_STEP)
    if height >= 5:
        down[2:-2, :] &= _channel_step(pixels[4:, :], pixels[:-4, :], COLOUR_STEP)
    return across, down


def _strongest(counts: np.ndarray, start: int, stop: int, limit: int = CANDIDATES) -> list[int]:
    """The positions in [start, stop) with the most changes, strongest first, no two within LINE_GAP."""
    if start >= stop:
        return []
    sub = counts[start:stop]
    nonzero = np.flatnonzero(sub)
    if len(nonzero) == 0:
        return []
    order = nonzero[np.argsort(-sub[nonzero], kind="stable")]
    kept: list[int] = []
    for offset in order:
        pos = start + int(offset)
        if all(abs(pos - other) > LINE_GAP for other in kept):
            kept.append(pos)
            if len(kept) == limit:
                break
    return kept


def side_candidates(across: np.ndarray, down: np.ndarray, seed: tuple[int, int]) -> dict[str, list[int]]:
    """For each side of the seed, the lines most likely to be a window's side, strongest first."""
    x, y = seed
    height, width = across.shape
    columns, rows = across.sum(axis=0), down.sum(axis=1)
    return {
        "left": _strongest(columns, 1, x),
        "right": _strongest(columns, x + 1, width),
        "top": _strongest(rows, 1, y),
        "bottom": _strongest(rows, y + 1, height),
    }


def _run_bounds(line: np.ndarray, at: int) -> tuple[int, int]:
    """Start and end (exclusive) of the continuous edge run on `line` spanning `at` (gaps <= ENDPOINT_GAP)."""
    length = len(line)
    lo = max(0, at - ENDPOINT_GAP)
    hi = min(length, at + ENDPOINT_GAP + 1)
    hits = np.flatnonzero(line[lo:hi])
    if len(hits) == 0:
        return at, at
    anchor = lo + int(hits[np.argmin(np.abs(lo + hits - at))])
    start = end = anchor
    gap = 0
    for pos in range(anchor - 1, -1, -1):
        if line[pos]:
            start = pos
            gap = 0
        else:
            gap += 1
            if gap > ENDPOINT_GAP:
                break
    gap = 0
    for pos in range(anchor + 1, length):
        if line[pos]:
            end = pos
            gap = 0
        else:
            gap += 1
            if gap > ENDPOINT_GAP:
                break
    return start, end + 1


def _merge_candidates(groups: list[list[int]], monitor_edge: int, lo: int, hi: int) -> np.ndarray:
    """Combine candidate lists (deduped within LINE_GAP, clamped to (lo, hi)) plus the monitor boundary."""
    merged: list[int] = []
    for group in groups:
        for pos in group:
            if lo < pos < hi and all(abs(pos - other) > LINE_GAP for other in merged):
                merged.append(pos)
    if monitor_edge not in merged:
        merged.append(monitor_edge)
    return np.array(sorted(merged), dtype=np.int32)


def _side_arrays(
    step_across: np.ndarray,
    step_down: np.ndarray,
    seed: tuple[int, int],
    content: Rect,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Candidate coordinates on each side of `seed`: content-band, full-monitor, and wall-endpoint lines."""
    sx, sy = seed
    cl, ct, cr, cb = content
    height, width = step_across.shape
    y0, y1 = max(0, min(ct, sy)), min(height, max(cb, sy + 1))
    x0, x1 = max(0, min(cl, sx)), min(width, max(cr, sx + 1))
    loc_c, glob_c = step_across[y0:y1, :].sum(axis=0), step_across.sum(axis=0)
    loc_r, glob_r = step_down[:, x0:x1].sum(axis=1), step_down.sum(axis=1)

    l_loc = _strongest(loc_c, 1, sx, LOCAL_K)
    r_loc = _strongest(loc_c, sx + 1, width, LOCAL_K)
    t_loc = _strongest(loc_r, 1, sy, LOCAL_K)
    b_loc = _strongest(loc_r, sy + 1, height, LOCAL_K)

    # Strongest vertical walls reveal top/bottom corners even when a white edge blends into a white background.
    t_end: list[int] = []
    b_end: list[int] = []
    for x in (*l_loc[:ENDPOINT_K], *r_loc[:ENDPOINT_K]):
        s, e = _run_bounds(step_across[:, x], sy)
        if s < sy:
            t_end.append(s)
        if e > sy:
            b_end.append(e)

    l_end: list[int] = []
    r_end: list[int] = []
    for y in (*t_loc[:ENDPOINT_K], *b_loc[:ENDPOINT_K]):
        s, e = _run_bounds(step_down[y, :], sx)
        if s < sx:
            l_end.append(s)
        if e > sx:
            r_end.append(e)

    lefts = _merge_candidates([l_loc, _strongest(glob_c, 1, sx, GLOBAL_K), l_end], 0, 0, sx)
    rights = _merge_candidates([r_loc, _strongest(glob_c, sx + 1, width, GLOBAL_K), r_end], width, sx, width)
    tops = _merge_candidates([t_loc, _strongest(glob_r, 1, sy, GLOBAL_K), t_end], 0, 0, sy)
    bottoms = _merge_candidates([b_loc, _strongest(glob_r, sy + 1, height, GLOBAL_K), b_end], height, sy, height)
    return lefts, rights, tops, bottoms


def _line_cumsums(edges: np.ndarray, lines: np.ndarray, monitor_val: int, axis: int) -> np.ndarray:
    """Zero-prefixed cumsums only for `lines` (shape: (span + 1, len(lines))), zero column for monitor_val."""
    span = edges.shape[0] if axis == 0 else edges.shape[1]
    out = np.zeros((span + 1, len(lines)), dtype=np.int32)
    mask = lines != monitor_val
    if mask.any():
        idx = lines[mask]
        selected = edges[:, idx] if axis == 0 else edges[idx, :].T
        out[1:, mask] = np.cumsum(selected, axis=0, dtype=np.int32)
    return out


def _segment_coverage(cumsum: np.ndarray, lines: np.ndarray, starts: np.ndarray, ends: np.ndarray, monitor_val: int) -> np.ndarray:
    """Fraction of pixels along each segment [start, end) that have a step at `line` (shape: S x E x L)."""
    is_monitor = lines == monitor_val
    lengths = np.maximum(1, ends[None, :] - starts[:, None]).astype(np.float32)
    counts = cumsum[ends[None, :], :] - cumsum[starts[:, None], :]
    cov = counts.astype(np.float32) / lengths[:, :, None]
    cov[:, :, is_monitor] = MONITOR_COV
    return cov


def _extension(cumsum: np.ndarray, lines: np.ndarray, bounds: np.ndarray, direction: int, limit: int, monitor_val: int) -> np.ndarray:
    """Edge density in a short strip just outside `bound` along each `line` (shape: len(bounds) x len(lines))."""
    is_monitor = lines == monitor_val
    strip = 16
    if direction < 0:
        a = np.maximum(0, bounds - strip)
        b = bounds
    else:
        a = bounds
        b = np.minimum(limit, bounds + strip)
    span = np.maximum(1, b - a).astype(np.float32)
    density = (cumsum[b, :] - cumsum[a, :]).astype(np.float32) / span[:, None]
    density[b == a, :] = 0.0
    density[:, is_monitor] = 0.0
    return density


def _strip_coverage(image: Image.Image, box: Rect, *, vertical: bool) -> float:
    """Fraction of pixels along a 1-pixel edge line inside a narrow 2-pixel crop that step by > COLOUR_STEP."""
    strip = np.asarray(image.crop(box).convert("RGB"), dtype=np.uint8)
    if vertical:
        if strip.shape[1] < 2 or strip.shape[0] == 0:
            return 0.0
        return float(_channel_step(strip[:, 1:2], strip[:, 0:1], COLOUR_STEP).mean())
    if strip.shape[0] < 2 or strip.shape[1] == 0:
        return 0.0
    return float(_channel_step(strip[1:2, :], strip[0:1, :], COLOUR_STEP).mean())


def iou(first: Rect, second: Rect) -> float:
    """Intersection over union of two rectangles; 0 when either is empty."""
    across = max(0, min(first[2], second[2]) - max(first[0], second[0]))
    down = max(0, min(first[3], second[3]) - max(first[1], second[1]))
    shared = across * down
    union = (
        max(0, first[2] - first[0]) * max(0, first[3] - first[1])
        + max(0, second[2] - second[0]) * max(0, second[3] - second[1])
        - shared
    )
    return shared / union if union > 0 else 0.0


def work_area(image: Image.Image) -> Rect:
    """The monitor less a desktop panel or taskbar along its top or bottom edge.

    A panel ends at a line across the whole width of the monitor, from one side to the other, near its edge; a
    window docked against it or maximized under it starts there. Of such lines the one nearest the edge is the
    panel's. The caller uses content geometry and the walls of other
    windows to distinguish the application's own bars from desktop panels.
    """
    pixels = np.asarray(image.convert("RGB"), dtype=np.uint8)
    height, width = pixels.shape[:2]
    band = min(WORK_AREA_MARGIN, height // 4)
    if band < 2:
        return (0, 0, width, height)

    def lines(strip: np.ndarray) -> np.ndarray:
        """Indices i of the rows of `strip` whose change to the next row runs across the whole width."""
        steps = _channel_step(strip[1:], strip[:-1], COLOUR_STEP)
        edge = min(3, width)
        reach = steps[:, :edge].all(axis=1) & steps[:, -edge:].all(axis=1)  # from one side of the monitor to the other
        return np.flatnonzero((steps.mean(axis=1) >= WORK_AREA_COVER) & reach)

    tops = lines(pixels[: band + 1])
    # A light taskbar can have little contrast against a white page.
    # A thin bezel may interrupt the seam at either end.
    strip = pixels[height - band - 1:]
    changes = _channel_step(strip[1:], strip[:-1], 1)
    # A centered dock can hide the middle of the boundary. Require both ends.
    span = max(1, width // 4)
    ends = ((changes[:, :span].mean(axis=1) >= WORK_AREA_COVER) &
            (changes[:, -span:].mean(axis=1) >= WORK_AREA_COVER))
    bottoms = np.flatnonzero(ends)
    top = int(tops[0]) + 1 if len(tops) else 0
    bottom = height - band + int(bottoms[-1]) if len(bottoms) else height
    return (0, top, width, bottom) if bottom - top >= MIN_WINDOW_SIDE else (0, 0, width, height)


def _walls(image: Image.Image, content: Rect) -> dict[int, tuple[int, int]] | None:
    """The vertical lines that cross the page's band and run on, nearly unbroken, above and below it, by column, with
    where each run starts and ends; None when the band is out of the image or crossed by too many lines."""
    width, height = image.size
    x0, y0, x1, y1 = content
    if not (0 <= x0 < x1 <= width and 0 <= y0 < y1 <= height):
        return None
    pixels = np.asarray(image.convert("RGB"), dtype=np.uint8)
    across = np.zeros((height, width), dtype=bool)
    across[:, 1:] = _channel_step(pixels[:, 1:], pixels[:, :-1], COLOUR_STEP)
    # Include hairlines here. A single such line could just be a table rule.
    counts = across[y0:y1].sum(axis=0)
    columns = np.flatnonzero(counts >= CORNER_COV * (y1 - y0))
    if len(columns) > 2 * LOCAL_K:
        return None
    walls: dict[int, tuple[int, int]] = {}
    for column in columns:
        x = int(column)
        top, bottom = _run_bounds(across[:, x], (y0 + y1) // 2)
        if bottom - top >= MIN_WINDOW_SIDE and across[top:bottom, x].mean() >= WORK_AREA_COVER:
            walls[x] = top, bottom
    return walls


def _paired_edges(image: Image.Image, content: Rect, rect: Rect, area: Rect) -> Rect | None:
    """Recover a bezel the region filter dropped, only with two matching, continuous vertical edges.

    A free window must close on all four sides. A snapped pane can share its bottom with the taskbar: then
    `_snapped_pane` must find it with the same sides as `rect`. The same inset border can surround a side panel of a
    maximized application.
    """
    walls = _walls(image, content)
    if walls is None:
        return None
    width, height = image.size
    # Tiled applications can share a single divider. It must terminate
    # precisely at both work-area edges and agree with the named pane.
    if area[3] < height and rect[1] > 0 and (rect[0] == 0) != (rect[2] == width):
        for x, ends in walls.items():
            if ends != (0, area[3]) or min(x, width-x) < width // 4:
                continue
            pane = (0, 0, x, area[3]) if rect[0] == 0 else (x, 0, width, area[3])
            if iou(pane, content) >= BEZEL_AGREE and contains_content(pane, content):
                return pane

    # A status bar or panel can extend past the page. A flush window can
    # instead have just an inset frame, a few pixels inside the desktop.
    for left, (top, bottom) in walls.items():
        if not 0 < top < bottom < height:
            continue
        for right, ends in walls.items():
            if right - left < MIN_WINDOW_SIDE:
                continue
            # A second window behind the page can continue its top edge.
            # Both walls of the foreground window must terminate together at
            # a strong bottom seam. Their tops may blend with the other bar.
            upper, lower = sorted((top, ends[0]))
            if (left == rect[0] and right <= rect[2] and ends[1] == bottom and upper > 0
                    and lower - upper <= COVER_PROBE_LEN and lower < content[1] + WORK_AREA_MARGIN):
                # With ambiguous upper corners an interrupted internal
                # toolbar is not an independent confirmation of the seam.
                if (upper != lower and rect[1] > 0 and
                        _strip_coverage(image, (left, rect[1]-1, right, rect[1]+1),
                                        vertical=False) < WORK_AREA_COVER):
                    continue
                candidate = left, upper, right, bottom
                if (iou(candidate, content) >= BEZEL_AGREE and contains_content(candidate, content)
                        and _strip_coverage(image, (left, bottom-1, right, bottom+1), vertical=False) >= WORK_AREA_COVER
                        and _strip_coverage(image, (left, upper-1, right, upper+1), vertical=False) >= MIN_SIDE_COV
                        and not _staggered_cover(image, content, candidate, walls)):
                    return candidate
            if ends != (top, bottom):
                continue
            encloses = left <= rect[0] and top <= rect[1] and right >= rect[2] and bottom >= rect[3]
            inset = max(abs(left - rect[0]), abs(right - rect[2])) <= 2 * BORDER_SNAP
            if not (encloses or inset):
                continue
            candidate = left, top, right, bottom
            agreement = WORK_AREA_AGREE if encloses else BEZEL_AGREE
            if (iou(candidate, content) >= agreement and edges_hold(image, candidate, min_cov=WORK_AREA_COVER)
                    and not assess_visibility(image, candidate).partial):
                return candidate
    return _snapped_pane(image.size, content, walls, rect, merged=False)


def _snapped_pane(
    size: tuple[int, int], content: Rect, walls: dict[int, tuple[int, int]], rect: Rect, *, merged: bool,
) -> Rect | None:
    """A window snapped between the monitor's side and a divider, wherever the layout puts the divider (a half, a
    third, a quarter), or the page beside a panel of a maximized application.

    The pane needs a wall at the monitor's side, its foot near the monitor's bottom and its head in the top fifth,
    and a divider with the same ends doubled by a second parallel line. A strip narrower than a third of the monitor
    can instead be a panel whose page is the other side: the head's box, which must cover the pane closely, tells
    the two apart, and of the panes that fit, the one it covers best is kept. Without `merged` the pane has `rect`'s
    sides; with it `rect` closed the pane together with a window beside it, and the pane need only lie inside `rect`.
    """
    width, height = size
    best: Rect | None = None
    best_agreement = BEZEL_AGREE
    for edge, (top, bottom) in walls.items():
        if min(edge, width - edge) > BORDER_SNAP or height - bottom > WORK_AREA_MARGIN:
            continue
        if not 0 < top <= height // 5:
            continue
        for divider, ends in walls.items():
            if abs(edge - divider) <= BORDER_SNAP or ends != (top, bottom):
                continue
            if not any(0 < abs(x - divider) <= BORDER_SNAP for x in walls):
                continue
            pane = min(edge, divider), max(edge, divider)
            beyond = (divider, width) if edge < divider else (0, divider)
            for left, right in (pane, beyond) if abs(edge - divider) < width // 3 else (pane,):
                if merged:
                    fits = rect[0] - BORDER_SNAP <= left and right <= rect[2] + BORDER_SNAP
                else:
                    fits = abs(left - rect[0]) <= BORDER_SNAP and abs(right - rect[2]) <= BORDER_SNAP
                candidate = left, top, right, bottom
                agreement = iou(candidate, content)
                if fits and agreement >= best_agreement:
                    best, best_agreement = candidate, agreement
    return best


def _staggered_cover(image: Image.Image, content: Rect, rect: Rect,
                     walls: dict[int, tuple[int, int]]) -> str | None:
    """Two offset windows can close a single rectangle over the visible parts of both.

    The foreground pair starts and ends lower than the far wall of the background
    window. Its bottom edge and a header line must close on that same pair of sides.
    """
    if len(walls) < 3:
        return None
    for divider, (start, end) in walls.items():
        if not (max(rect[0], content[0]) < divider < min(rect[2], content[2])):
            continue
        for outer, (other_start, other_end) in walls.items():
            if (abs(outer - divider) < MIN_WINDOW_SIDE or end != other_end
                    or abs(start - other_start) > COVER_PROBE_LEN):
                continue
            side = "right" if outer > divider else "left"
            for far, (top, bottom) in walls.items():
                if not (rect[0] - BORDER_SNAP <= min(far, outer) < divider < max(far, outer) <= rect[2] + BORDER_SNAP):
                    continue
                if abs(far - divider) < MIN_WINDOW_SIDE or top + BORDER_SNAP >= min(start, other_start):
                    continue
                if not max(start, other_start) < bottom < end - BORDER_SNAP:
                    continue
                # The outer top can be white on white. A full-width line
                # inside the toolbar still joins the two vertical edges.
                left, right = sorted((divider, outer))
                if end >= image.height or _strip_coverage(
                        image, (left, end - 1, right, end + 1), vertical=False) < CORNER_COV:
                    continue
                header = np.asarray(image.crop((left, min(start, other_start) - 1, right,
                                                min(max(start, other_start) + WORK_AREA_MARGIN, end))).convert("RGB"))
                if (_channel_step(header[1:], header[:-1], COLOUR_STEP).mean(axis=1) >= WORK_AREA_COVER).any():
                    return side
    return None


def contains_content(rect: Rect, content: Rect) -> bool:
    left, top, right, bottom = content
    dx = max(0, min(rect[2], right) - max(rect[0], left))
    dy = max(0, min(rect[3], bottom) - max(rect[1], top))
    return dx * dy >= BEZEL_AGREE * max(1, (right-left) * (bottom-top))


def _blended_sidebar(image: Image.Image, content: Rect, rect: Rect, area: Rect,
                     visibility: WindowVisibility) -> Rect | None:
    """Recover a spanning pane when the sidebar blends into the taskbar.

    The ordinary frame can start at the first table row if the header has
    very little contrast with the sidebar. Trace only the known divider at
    lower contrast. It must join a shared top bar and the foot of the page.
    """
    width, height = image.size
    left, _, right, bottom = rect
    if (area[3] != height or not 0 < height - bottom <= WORK_AREA_MARGIN
            or (left == 0) == (right == width)):
        return None
    divider, clipped = (left, "right") if left else (right, "left")
    patch = round(width / PATCH_COLUMNS)
    # The head can point only to a grid line. Compare a one-patch
    # displacement with the nearest line, not with a sub-patch border.
    snapped = round(round(divider * PATCH_COLUMNS / width) * width / PATCH_COLUMNS)
    estimate = content[0] if left else content[2]
    outer_gap = width - content[2] if left else content[0]
    if (visibility.clipped_sides != (clipped,) or not patch < min(divider, width-divider) < width // 6
            or max(abs(estimate-snapped), outer_gap, abs(content[3]-bottom)) > patch):
        return None
    walls = _walls(image, content)
    if not walls or set(walls) != {divider} or walls[divider][1] < bottom:
        return None
    strip = np.asarray(image.crop((divider-1, 0, divider+1, height)).convert("RGB"))
    line = _channel_step(strip[:, 1:], strip[:, :1], 1)[:, 0]
    # Do not bridge a gap into a taskbar icon. The divider must stop
    # at the validated horizontal seam, with a clear break below it.
    if not line[bottom-1] or line[bottom:bottom+BORDER_SNAP].any():
        return None
    top, end = _run_bounds(line[:bottom], bottom-1)
    if (end != bottom or not 0 < top <= WORK_AREA_MARGIN or abs(top-content[1]) > patch
            or line[top:bottom].mean() < WORK_AREA_COVER):
        return None
    # With a dark sidebar the common toolbar and divider overhang
    # the pane. Only these two coincident seams can explain a cover.
    inner = "left" if left else "right"
    if visibility.covered_sides and not (
            "top" in visibility.covered_sides and set(visibility.covered_sides) <= {inner, "top"}
            and 0 < area[1] <= rect[1] == top == walls[divider][0]):
        return None
    if (_strip_coverage(image, (0, top-1, width, top+1), vertical=False) < WORK_AREA_COVER
            or _strip_coverage(image, (left, bottom-1, right, bottom+1), vertical=False) < WORK_AREA_COVER):
        return None
    return left, top, right, bottom


def frame_window_in_work_area(image: Image.Image, content: Rect, *, within_os_window: bool = False) -> tuple[Rect, WindowVisibility]:
    """Retry a partial framing only when the thin outer borders agree on both corners.

    A whole framing that the head's box covers loosely can close two windows snapped side by side, whose bars and
    feet line up: the head's page is then the pane on its side of the divider.
    """
    area = work_area(image)
    maximized = _maximized_page(image, content, area, within_os_window)
    if maximized is not None:
        return maximized
    rect, visibility = _frame_with_panel(image, content, area)
    if visibility.partial or (rect[1] == 0 and 0 < rect[0] < rect[2] < image.width):
        recovered = _paired_edges(image, content, rect, area)
        if recovered is None and visibility.partial:
            recovered = _blended_sidebar(image, content, rect, area, visibility)
        if recovered is not None:
            return recovered, WindowVisibility(partial=False)
    else:
        walls = _walls(image, content)
        if walls:
            side = _staggered_cover(image, content, rect, walls)
            if side:
                return rect, WindowVisibility(partial=True, covered_sides=(side,))
            if iou(rect, content) < BEZEL_AGREE:
                pane = _snapped_pane(image.size, content, walls, rect, merged=True)
                if pane is not None:
                    return pane, visibility
    # The work area's bottom also terminates a pane tiled to one side.
    if (not visibility.partial and rect[1] == 0 and rect[3] == image.height and
            (rect[0] == 0) != (rect[2] == image.width) and area[3] < image.height):
        rect = (*rect[:3], area[3])
    return rect, visibility


def _maximized_page(image: Image.Image, content: Rect, area: Rect,
                    within_os_window: bool) -> tuple[Rect, WindowVisibility] | None:
    """Resolve spanning pages before looking for panels inside the application.

    Accept one patch of localization jitter. A container can put a toolbar on
    one side. A narrower page within an OS window still needs pixel framing
    (for instance a floating application inside a remote desktop).
    """
    _, top, width, bottom = area
    left, y, right, foot = content
    patch = round(width / PATCH_COLUMNS)
    gaps = sorted((left, width - right))
    if (gaps[0] > patch or right - left < width // 2 or
            y > WORK_AREA_MARGIN + 2 * patch or bottom - foot > 2 * patch):
        return None
    if gaps[1] > width // 6:
        # A page may be narrower than its maximized host. The open space is
        # only part of that host if there is no wall delimiting a second pane.
        if bottom == image.height or _walls(image, content) != {}:
            return None
    if within_os_window and bottom == image.height:
        rect = (0, 0, *image.size)
    elif bottom < image.height:
        # A window's chrome may be indistinguishable from a top panel.
        # Keep it when in doubt. Never start the crop at an internal row.
        rect = (0, top, width, bottom)
    else:
        return None
    if not top and bottom < image.height:
        # An almost maximized free window also spans most of the width. Its
        # title bar cannot, however, cross both edges of the desktop.
        strip = np.asarray(image.crop((0, 0, width, min(bottom, 2 * WORK_AREA_MARGIN))).convert("RGB"))
        seams = _channel_step(strip[1:], strip[:-1], 1)
        both = seams[:, :BORDER_SNAP].any(axis=1) & seams[:, -BORDER_SNAP:].any(axis=1)
        if not (seams[both].mean(axis=1) >= CORNER_COV).any():
            # A sidebar can interrupt the title strip if it reaches the
            # taskbar. Require its wall to meet the same bottom edge.
            walls = _walls(image, content) or {}
            for x, (start, end) in walls.items():
                if start <= WORK_AREA_MARGIN and end == bottom and min(x, width-x) >= width // 4:
                    side = "left" if x < width // 2 else "right"
                    return (0, 0, width, bottom), WindowVisibility(partial=True, covered_sides=(side,))
            if not any(start <= WORK_AREA_MARGIN and end == bottom and min(x, width-x) < width // 6
                       for x, (start, end) in walls.items()):
                return None
    across, down = colour_steps(image)
    # Two successive full-width seams in the top band can be the window's
    # tab strip. Preserve both when the work area ends at a bottom bar.
    if top and bottom < image.height and (down[top+1:WORK_AREA_MARGIN].mean(axis=1) >= WORK_AREA_COVER).any():
        rect = (0, 0, width, bottom)
    # Some remote desktops have a one-pixel outer matte.
    if image.height - bottom == 1 and across[:bottom, -1].mean() >= WORK_AREA_COVER:
        rect = (0, top, width - 1, bottom)
    dividers = np.flatnonzero(across[top:bottom].mean(axis=0) >= CORNER_COV)
    if len(dividers):
        side = _staggered_cover(image, content, rect, _walls(image, content) or {})
        if side:
            return rect, WindowVisibility(partial=True, covered_sides=(side,))
    # A long divider meeting a header on just one side outlines a covering window.
    for x in dividers:
        if min(x, width - x) < MIN_WINDOW_SIDE:
            continue
        start, end = _run_bounds(across[:, x], bottom - 1)
        if end == bottom and start <= max(top, WORK_AREA_MARGIN) and min(x, width - x) >= width // 4:
            # The box spans two independently tiled applications.
            return rect, WindowVisibility(partial=True, covered_sides=("left" if x < width // 2 else "right",))
        if end != bottom or start <= top or bottom - start < MIN_WINDOW_SIDE:
            continue
        first = down[start, :x].mean() >= WORK_AREA_COVER
        second = down[start, x:].mean() >= WORK_AREA_COVER
        if first != second:
            return rect, WindowVisibility(partial=True, covered_sides=("left" if first else "right",))
    return rect, WindowVisibility(partial=False)


def _frame_with_panel(image: Image.Image, content: Rect, area: Rect) -> tuple[Rect, WindowVisibility]:
    """`frame_window` and `assess_visibility`, then, if the window looks cut, again within the work area.

    A window docked under a top panel, or maximized under it, meets the panel's edge and not the monitor's: framed
    on the whole monitor it can look cut. Within the work area the panel's edge is the screen's top, so that side
    is not a cut. A taskbar along the bottom is not such an edge: a window can run behind it, and the pixels cannot
    tell that from a window resting on it, so a window that only fits once the taskbar is ignored stays partial.
    A framing that starts at the panel's edge is read again within the work area too: the panel's edge, the
    monitor's sides and its bottom can close a rectangle around the desktop that looks whole, and a window inside
    it can be covered.
    """
    rect = frame_window(image, content)
    visibility = assess_visibility(image, rect)
    left, top, right, bottom = area
    at_panel = abs(rect[1] - top) <= BORDER_SNAP
    if top == 0 or not (visibility.partial or at_panel):
        return rect, visibility
    usable = image.crop((left, top, right, bottom))
    local = (
        min(max(content[0] - left, 0), right - left), min(max(content[1] - top, 0), bottom - top),
        min(max(content[2] - left, 0), right - left), min(max(content[3] - top, 0), bottom - top),
    )
    found = frame_window(usable, local, under_panel=True)
    inner = assess_visibility(usable, found)
    clipped = tuple(side for side in inner.clipped_sides if side != "top")
    shifted = (found[0] + left, found[1] + top, found[2] + left, found[3] + top)
    if clipped or inner.covered_sides:
        # Whole on the monitor at the panel's edge: the cut holds only where the work area frames what was pointed at.
        if visibility.partial or iou(found, local) < WORK_AREA_AGREE:
            return rect, visibility
        return shifted, WindowVisibility(partial=True, clipped_sides=clipped, covered_sides=inner.covered_sides)
    if not visibility.partial:
        return rect, visibility
    return shifted, WindowVisibility(partial=False)


def edges_hold(image: Image.Image, rect: Rect, *, min_cov: float = 0.50) -> bool:
    """Fast O(perimeter) check that a cached window rectangle's interior edges still hold.

    Reads only a 2-pixel strip per non-monitor side of `rect` so steady-window revalidation costs
    under 1 ms on CPU without scanning the full monitor.
    """
    width, height = image.size
    left, top, right, bottom = rect
    if not (0 <= left < right <= width and 0 <= top < bottom <= height):
        return False
    checks: list[float] = []
    if left > 0:
        checks.append(_strip_coverage(image, (left - 1, top, left + 1, bottom), vertical=True))
    if right < width:
        checks.append(_strip_coverage(image, (right - 1, top, right + 1, bottom), vertical=True))
    if top > 0:
        checks.append(_strip_coverage(image, (left, top - 1, right, top + 1), vertical=False))
    if bottom < height:
        checks.append(_strip_coverage(image, (left, bottom - 1, right, bottom + 1), vertical=False))
    return all(cov >= min_cov for cov in checks)


def assess_visibility(image: Image.Image, rect: Rect) -> WindowVisibility:
    """Classify a located window rectangle as full or partial (clipped off-edge or covered).

    A window is clipped when one non-snapped side touches the monitor border while the opposite side
    does not. A window is covered when an interior edge continues well past its corner (overhang of
    an overlapping window).
    """
    width, height = image.size
    left, top, right, bottom = rect
    if not (0 <= left < right <= width and 0 <= top < bottom <= height):
        return WindowVisibility(partial=False)

    # A maximized window's own border can stop the framing a pixel or two inside the monitor's edge. The slack also
    # lets through a window within a few pixels of the monitor's width dragged past its top or bottom, as the exact
    # width always did: requiring the exact edges stopped 19 maximized windows of 136 on lot 02.
    full_width = left <= BORDER_SNAP and right >= width - BORDER_SNAP
    full_height = top <= BORDER_SNAP and bottom >= height - TASKBAR_MARGIN
    clipped: list[str] = []
    if not full_width and not full_height:
        if left == 0:
            clipped.append("left")
        if right == width:
            clipped.append("right")
        if top == 0:
            clipped.append("top")
        if bottom == height:
            clipped.append("bottom")

    covered: list[str] = []

    def extends(probe: Rect, gap: Rect, *, vertical: bool) -> bool:
        # A detached icon can occupy just over half a probe. For short runs
        # require some continuation towards the corner. A strong wall still
        # counts across a gap in its bezel.
        coverage = _strip_coverage(image, probe, vertical=vertical)
        return coverage >= CORNER_COV or (
            coverage > EXTEND_THRESHOLD and _strip_coverage(image, gap, vertical=vertical) > 0
        )

    def _vertical_overhang(x: int) -> bool:
        up_hi = top - COVER_PROBE_OFFSET
        up_lo = max(0, up_hi - COVER_PROBE_LEN)
        if up_hi - up_lo >= 6 and extends(
                (x - 1, up_lo, x + 1, up_hi), (x - 1, up_hi, x + 1, top), vertical=True):
            return True
        dn_lo = bottom + COVER_PROBE_OFFSET
        dn_hi = min(height, dn_lo + COVER_PROBE_LEN)
        return dn_hi - dn_lo >= 6 and extends(
            (x - 1, dn_lo, x + 1, dn_hi), (x - 1, bottom, x + 1, dn_lo), vertical=True)

    def _horizontal_overhang(y: int) -> bool:
        lt_hi = left - COVER_PROBE_OFFSET
        lt_lo = max(0, lt_hi - COVER_PROBE_LEN)
        if lt_hi - lt_lo >= 6 and extends(
                (lt_lo, y - 1, lt_hi, y + 1), (lt_hi, y - 1, left, y + 1), vertical=False):
            return True
        rt_lo = right + COVER_PROBE_OFFSET
        rt_hi = min(width, rt_lo + COVER_PROBE_LEN)
        return rt_hi - rt_lo >= 6 and extends(
            (rt_lo, y - 1, rt_hi, y + 1), (right, y - 1, rt_lo, y + 1), vertical=False)

    if left > 0 and _vertical_overhang(left):
        covered.append("left")
    if right < width and _vertical_overhang(right):
        covered.append("right")
    if top > 0 and _horizontal_overhang(top):
        covered.append("top")
    if bottom < height and _horizontal_overhang(bottom):
        covered.append("bottom")

    return WindowVisibility(
        partial=bool(clipped or covered),
        clipped_sides=tuple(clipped),
        covered_sides=tuple(covered),
    )


def frame_window(image: Image.Image, content: Rect, *, under_panel: bool = False) -> Rect:
    """The window whose content a model located at `content`, framed by the lines of colour change around it.

    A side with no line that matches the perpendicular sides is the edge of the image: a window past the
    monitor's edge or filling it. Among closed rectangles that pass corner-termination checks, prefers high
    edge coverage and enclosing the model's content box, then the innermost (smallest) enclosure.
    """
    pixels = np.asarray(image.convert("RGB"), dtype=np.uint8)
    height, width, _ = pixels.shape
    step_across, step_down = _region_steps(pixels)

    cl, ct, cr, cb = content
    seed = (max(1, min(width - 2, (cl + cr) // 2)), max(1, min(height - 2, (ct + cb) // 2)))
    lefts, rights, tops, bottoms = _side_arrays(step_across, step_down, seed, content)

    cs_l = _line_cumsums(step_across, lefts, 0, axis=0)
    cs_r = _line_cumsums(step_across, rights, width, axis=0)
    cs_t = _line_cumsums(step_down, tops, 0, axis=1)
    cs_b = _line_cumsums(step_down, bottoms, height, axis=1)

    # Coverage arrays: shape (L, R, T, B).
    cov_l = _segment_coverage(cs_l, lefts, tops, bottoms, 0).transpose(2, 0, 1)[:, None, :, :]
    cov_r = _segment_coverage(cs_r, rights, tops, bottoms, width).transpose(2, 0, 1)[None, :, :, :]
    cov_t = _segment_coverage(cs_t, tops, lefts, rights, 0)[:, :, :, None]
    cov_b = _segment_coverage(cs_b, bottoms, lefts, rights, height)[:, :, None, :]

    # Corner extensions: if every present perpendicular wall continues past a side, that side is an internal bar.
    ext_l_up = _extension(cs_l, lefts, tops, -1, height, 0).T[:, None, :, None] > EXTEND_THRESHOLD
    ext_r_up = _extension(cs_r, rights, tops, -1, height, width).T[None, :, :, None] > EXTEND_THRESHOLD
    ext_l_dn = _extension(cs_l, lefts, bottoms, 1, height, 0).T[:, None, None, :] > EXTEND_THRESHOLD
    ext_r_dn = _extension(cs_r, rights, bottoms, 1, height, width).T[None, :, None, :] > EXTEND_THRESHOLD
    ext_t_lt = _extension(cs_t, tops, lefts, -1, width, 0)[:, None, :, None] > EXTEND_THRESHOLD
    ext_b_lt = _extension(cs_b, bottoms, lefts, -1, width, height)[:, None, None, :] > EXTEND_THRESHOLD
    ext_t_rt = _extension(cs_t, tops, rights, 1, width, 0)[None, :, :, None] > EXTEND_THRESHOLD
    ext_b_rt = _extension(cs_b, bottoms, rights, 1, width, height)[None, :, None, :] > EXTEND_THRESHOLD

    has_l, has_r = (lefts > 0)[:, None, None, None], (rights < width)[None, :, None, None]
    has_t, has_b = (tops > 0)[None, None, :, None], (bottoms < height)[None, None, None, :]

    int_t = has_t & (has_l | has_r) & (~has_l | ext_l_up) & (~has_r | ext_r_up)
    int_b = has_b & (has_l | has_r) & (~has_l | ext_l_dn) & (~has_r | ext_r_dn)
    int_l = has_l & (has_t | has_b) & (~has_t | ext_t_lt) & (~has_b | ext_b_lt)
    int_r = has_r & (has_t | has_b) & (~has_t | ext_t_rt) & (~has_b | ext_b_rt)

    # A side whose own contrast is weak (white page on white background) is still valid if both perpendicular
    # walls are strong (>= 0.85) and terminate right at it (the corner itself defines the side).
    corner_t = has_t & has_l & has_r & (cov_l >= 0.85) & (cov_r >= 0.85) & (~ext_l_up) & (~ext_r_up)
    corner_b = has_b & has_l & has_r & (cov_l >= 0.85) & (cov_r >= 0.85) & (~ext_l_dn) & (~ext_r_dn)
    corner_l = has_l & has_t & has_b & (cov_t >= 0.85) & (cov_b >= 0.85) & (~ext_t_lt) & (~ext_b_lt)
    corner_r = has_r & has_t & has_b & (cov_t >= 0.85) & (cov_b >= 0.85) & (~ext_t_rt) & (~ext_b_rt)

    widths = (rights[None, :] - lefts[:, None])[:, :, None, None]
    heights = (bottoms[None, :] - tops[:, None])[None, None, :, :]
    min_w = min(MIN_WINDOW_SIDE, max(1, cr - cl))
    min_h = min(MIN_WINDOW_SIDE, max(1, cb - ct))

    valid = (
        ~(int_t | int_b | int_l | int_r)
        & ((cov_l >= MIN_SIDE_COV) | (~has_l) | corner_l)
        & ((cov_r >= MIN_SIDE_COV) | (~has_r) | corner_r)
        & ((cov_t >= MIN_SIDE_COV) | (~has_t) | corner_t)
        & ((cov_b >= MIN_SIDE_COV) | (~has_b) | corner_b)
        & (widths >= min_w)
        & (heights >= min_h)
    )

    # When a monitor has no side walls, two internal horizontal bars cannot
    # establish a window. Only the work-area path may infer its outer sides.
    if not under_panel:
        valid &= has_l | has_r | (~has_t & ~has_b)

    # Reward enclosing the model's content box so internal shaded panels never beat the true window.
    ix = np.maximum(0, np.minimum(rights[None, :], cr) - np.maximum(lefts[:, None], cl))
    iy = np.maximum(0, np.minimum(bottoms[None, :], cb) - np.maximum(tops[:, None], ct))
    content_area = float(max(1, (cr - cl) * (cb - ct)))
    content_recall = (ix[:, :, None, None] * iy[None, None, :, :]).astype(np.float32) / content_area

    # Retain evidence of clipping when no enclosing rectangle is visible.
    enclosing = valid & (content_recall >= BEZEL_AGREE) & (has_l | has_r | has_t | has_b)
    if enclosing.any():
        valid &= enclosing

    # Corner-defined sides on white-on-white backgrounds earn CORNER_COV when both walls terminate there.
    # Sides that overhang a corner (covering windows or internal panel bars) pay OVERHANG_PENALTY per end.
    eff_l = np.where(corner_l, np.maximum(cov_l, CORNER_COV), cov_l) - OVERHANG_PENALTY * (
        ext_l_up.astype(np.float32) + ext_l_dn.astype(np.float32)
    )
    eff_r = np.where(corner_r, np.maximum(cov_r, CORNER_COV), cov_r) - OVERHANG_PENALTY * (
        ext_r_up.astype(np.float32) + ext_r_dn.astype(np.float32)
    )
    eff_t = np.where(corner_t, np.maximum(cov_t, CORNER_COV), cov_t) - OVERHANG_PENALTY * (
        ext_t_lt.astype(np.float32) + ext_t_rt.astype(np.float32)
    )
    eff_b = np.where(corner_b, np.maximum(cov_b, CORNER_COV), cov_b) - OVERHANG_PENALTY * (
        ext_b_lt.astype(np.float32) + ext_b_rt.astype(np.float32)
    )

    mean_cov = 0.25 * (eff_l + eff_r + eff_t + eff_b)
    area_frac = (widths.astype(np.float32) * heights.astype(np.float32)) / float(width * height)
    score = np.where(valid, mean_cov + CONTENT_WEIGHT * content_recall - AREA_WEIGHT * area_frac, -1e9)
    # The all-monitor rectangle (0, 0, W, H) is only a fallback when no rectangle with interior edges fits.
    if lefts[0] == 0 and rights[-1] == width and tops[0] == 0 and bottoms[-1] == height and valid[0, -1, 0, -1]:
        score[0, -1, 0, -1] = -1.0
    il, ir, it, ib = np.unravel_index(int(np.argmax(score)), score.shape)
    rect = (int(lefts[il]), int(tops[it]), int(rights[ir]), int(bottoms[ib]))
    return _snap_outer_border(pixels, rect)


def _snap_outer_border(pixels: np.ndarray, rect: Rect) -> Rect:
    """Expand `rect` across a thin (<= BORDER_SNAP px) outer window frame that terminates at the same corners."""
    height, width = pixels.shape[:2]
    left, top, right, bottom = rect
    across = np.zeros((height, width), dtype=bool)
    down = np.zeros((height, width), dtype=bool)
    across[:, 1:] = _channel_step(pixels[:, 1:], pixels[:, :-1], COLOUR_STEP)
    down[1:, :] = _channel_step(pixels[1:, :], pixels[:-1, :], COLOUR_STEP)

    def _vertical_ok(x: int) -> bool:
        if float(across[top:bottom, x].mean()) < 0.85:
            return False
        up = across[max(0, top - BORDER_SNAP - 16) : max(0, top - BORDER_SNAP), x]
        dn = across[min(height, bottom + BORDER_SNAP) : min(height, bottom + BORDER_SNAP + 16), x]
        return (len(up) == 0 or float(up.mean()) <= 0.30) and (len(dn) == 0 or float(dn.mean()) <= 0.30)

    def _horizontal_ok(y: int) -> bool:
        if float(down[y, left:right].mean()) < 0.85:
            return False
        lt = down[y, max(0, left - BORDER_SNAP - 16) : max(0, left - BORDER_SNAP)]
        rt = down[y, min(width, right + BORDER_SNAP) : min(width, right + BORDER_SNAP + 16)]
        return (len(lt) == 0 or float(lt.mean()) <= 0.30) and (len(rt) == 0 or float(rt.mean()) <= 0.30)

    if left > 0:
        for x in range(max(1, left - BORDER_SNAP), left):
            if _vertical_ok(x):
                left = x
                break
    if right < width:
        for x in range(min(width - 1, right + BORDER_SNAP), right, -1):
            if _vertical_ok(x):
                right = x
                break
    if top > 0:
        for y in range(max(1, top - BORDER_SNAP), top):
            if _horizontal_ok(y):
                top = y
                break
    if bottom < height:
        for y in range(min(height - 1, bottom + BORDER_SNAP), bottom, -1):
            if _horizontal_ok(y):
                bottom = y
                break
    return (left, top, right, bottom)
