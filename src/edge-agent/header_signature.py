"""OCR-free fingerprint of the practice identity strip of PEF detail views.

Every detail view of a practice (Elenco Soggetti, Gestione Fidi e Garanzie, the
Note tabs) shows the same strip under the navy menu bar:

    CRUSCOTTO PRATICHE | DETTAGLIO PRATICA | POLITICHE CREDITIZIE | ...   (menu bar)
    Filiale: ... Proponente: ...     Abi: 5387 - Tipo Pratica: ... - N° Pratica: 51350695
    v NDG: 26871394 - LUNARDI GIANMARCO                                   (NDG bar)

`header_signature()` finds that pair of navy bars structurally and keeps two
small grey maps: the right-aligned block of the line between the bars (Abi,
Tipo Pratica, N° Pratica) and the text of the NDG bar. `same_practice()` compares
two signatures pixel by pixel after a small alignment search and answers
"same" (True), "different" (False) or "not comparable" (None). It runs on the
capture thread, on the window-normalized raw frame, before OCR preprocessing.

What it covers, measured on data/dataset (138 detail screenshots that show the
strip, 33 practices):

- The N° Pratica block decides. It is right-aligned on a stable pixel edge, so a
  browser draws it identically on every detail page of a practice. Two practices
  of the same customer (same NDG bar) still differ there.
- The NDG bar only confirms: its text is positioned on sub-pixels and redrawn
  slightly differently from page to page, so it cannot prove sameness alone.
- The clock, the browser tabs and the application tabs sit above the menu bar and
  are never read. The left cells of the line (Filiale, Istruttore, Proponente) are
  excluded: they reflow by a few pixels between pages and do not identify a
  practice.

Limits:

- It abstains (None) on the practice list, on a detail view scrolled past the
  strip, on Scheda Privati and on anything that does not show the two bars.
- Signatures taken at different zoom levels or window scales are not comparable.
- A "same" needs a pixel-stable capture. Frames resampled between captures (a
  remote-desktop viewer scaled to a different window size each time, as in half of
  the archive) come out as "different" or None, never as a wrong "same".
- It is a change detector, not a reader: it never yields the practice number.
"""

from __future__ import annotations

import base64
import zlib
from dataclasses import dataclass
from typing import Optional, Tuple

import numpy as np
from PIL import Image

# ============================================================
# Detection constants
# ============================================================

# Columns sampled when looking for navy rows. One in four keeps the scan of a
# 1920x1080 frame near 2 ms; the bars are located again at full resolution.
_SCAN_STEP = 4

# A bar row must be navy over this share of the frame width. The NDG bar covers
# 0.34 of the frame at 80% zoom (655 of 1913 px) and 0.70 in the 848 px window.
_MIN_ROW_COVERAGE = 0.15

# NDG bar heights seen in the archive: 16 px (848 px window) to 28 px.
_MIN_BAR_HEIGHT = 10
_MAX_BAR_HEIGHT = 48

# NDG bar widths seen in the archive: 591 px (848 px window) to 1020 px.
_MIN_BAR_WIDTH = 300

# The line between the bars is 0.8 to 2.3 bar heights tall (one to three text
# lines when a long Istruttore or Tipo Pratica wraps).
_MIN_GAP_RATIO = 0.4
_MAX_GAP_RATIO = 6

# Navy share of a row, measured between the bar edges: below the first value the
# row belongs to the white line, the menu bar averages 0.45-0.75 (the selected
# tab and the labels are white).
_GAP_MAX_NAVY = 0.10
_MENU_MIN_MEAN_NAVY = 0.35

# The menu bar is as tall as the NDG bar (ratio 0.9-1.1 in the archive).
_MENU_MIN_HEIGHT_RATIO = 0.6
_MENU_MAX_HEIGHT_RATIO = 1.8

# Rows and columns dropped at the bar edges, where antialiasing leaks navy.
_EDGE_TRIM = 2

# Share of the bar width kept from the line, counted from the right edge. The
# right-aligned cell "Abi ... N° Pratica" spans about 0.35 of the width.
_RIGHT_FRACTION = 0.34

# The last digit of the N° Pratica overhangs the bar edge by up to 3 px.
_RIGHT_OVERHANG = 6

# Grey levels kept per pixel. 16 levels move the measured distances by less
# than 0.5 against 256 levels and halve the stored size.
_LEVELS = 16

# Contrast against the background that counts as full ink (white on navy is
# about 215, black on white about 250, the red "BPI Mutui" about 180).
_FULL_INK = 160.0

# Least ink, in full-ink pixels, for a strip to count as drawn. The emptiest
# real strips of the archive hold 384 (line) and 471 (NDG bar); an empty strip
# would otherwise compare as "same" with any other empty strip.
_MIN_LINE_INK = 80.0
_MIN_BAR_INK = 60.0

_LUMA = np.array([0.299, 0.587, 0.114], dtype=np.float32)

# ============================================================
# Comparison constants
# ============================================================

# Two signatures are compared only at the same scale. The Note tabs draw the
# bar 5-6 px wider than the other pages at 90% zoom; the two bar heights added
# together move by up to 2 px with antialiasing, and by 3 or more between zooms.
_MAX_WIDTH_DELTA = 6
_MAX_BARS_DELTA = 2

# Alignment search, per tile of _TILE_WIDTH columns.
_SHIFT_X = 6
_SHIFT_Y = 2
_TILE_WIDTH = 96

# Distance = largest sum of absolute grey differences inside any window about
# one digit wide (0.30 x 0.45 bar heights), in full-ink pixels.
_WINDOW_HEIGHT_RATIO = 0.45
_WINDOW_WIDTH_RATIO = 0.30

# Line distance at or below which the N° Pratica block is the same. Measured on
# data/dataset: same practice on pixel-stable captures 0.00-0.67 for 169 pairs
# of 174 (0.20 at most on sharp frames, 0.67 on the lossy 848 px frames) and
# 1.47 for the 5 pairs of one slightly lossy screenshot; one replaced digit
# 2.87 at least on sharp frames (1,066 synthetic pairs) and 1.33 on the lossy
# 848 px frames (300 digit swaps). 1.0 leaves a factor 1.5 above the noise and
# 1.3 below the weakest digit in the worst case (lossy small frames), and a
# factor 5 and 2.8 on sharp frames.
LINE_SAME_MAX = 1.0

# Line distance from which the block is different. Different practices of the
# archive start at 12.7, a whole replaced number at 13.3; between the two
# thresholds (the 1.47 and 1.33 cases above) the answer is None unless the NDG
# bar differs too.
LINE_DIFF_MIN = 1.5

# NDG bar distance from which the bar text is different. Measured: same
# practice on pixel-stable captures up to 10.1, different practices from 23.4.
BAR_DIFF_MIN = 18.0


# ============================================================
# Signature
# ============================================================

@dataclass(frozen=True)
class HeaderSignature:
    """Grey maps of the identity strip, with the geometry that makes two of them comparable."""

    bar_width: int     # width of the NDG bar in pixels
    bars_height: int   # menu bar height + NDG bar height in pixels
    line_rows: int
    line_cols: int
    line: bytes        # line_rows * line_cols grey levels (0.._LEVELS - 1), row-major
    ndg_rows: int
    ndg_cols: int
    ndg: bytes         # ndg_rows * ndg_cols grey levels, row-major


# ============================================================
# Detection
# ============================================================

def _navy_mask(pixels: np.ndarray) -> np.ndarray:
    """Mark the navy of the PEF bars: (0, 38, 99), down to (0, 33, 85) in the menu gradient."""
    red, green, blue = pixels[..., 0], pixels[..., 1], pixels[..., 2]
    return ((red < 70) & (green < 85) & (blue > 60) & (blue < 175)
            & (blue.astype(np.int16) - red > 40))


def _longest_run(row: np.ndarray) -> Optional[Tuple[int, int]]:
    """Return [start, stop) of the longest run of True values in a row."""
    edges = np.flatnonzero(np.diff(np.concatenate(([False], row, [False]))))
    if not edges.size:
        return None
    starts, stops = edges[0::2], edges[1::2]
    longest = int(np.argmax(stops - starts))
    return int(starts[longest]), int(stops[longest])


def _locate_strip(
    pixels: np.ndarray, *, allow_right_crop: bool = False,
) -> Optional[Tuple[int, int, int, int, int, int]]:
    """Find the menu bar and the NDG bar under it.

    Returns (menu_bottom, menu_height, bar_top, bar_bottom, bar_left, bar_right),
    or None when no pair of bars has the layout of a detail view.
    """
    height, width = pixels.shape[:2]
    coverage = _navy_mask(pixels[:, ::_SCAN_STEP]).sum(axis=1) * _SCAN_STEP
    rows = np.flatnonzero(coverage > _MIN_ROW_COVERAGE * width)
    if rows.size < _MIN_BAR_HEIGHT:
        return None

    for band in np.split(rows, np.flatnonzero(np.diff(rows) > 1) + 1):
        top, bottom = int(band[0]), int(band[-1]) + 1
        bar_height = bottom - top
        if not _MIN_BAR_HEIGHT <= bar_height <= _MAX_BAR_HEIGHT:
            continue
        # The last rows of the bar hold no text: one run spans the whole bar.
        run = _longest_run(_navy_mask(pixels[bottom - 2]))
        if run is None:
            continue
        left, right = run
        bar_width = right - left
        if bar_width < _MIN_BAR_WIDTH or bar_width < _MIN_ROW_COVERAGE * width:
            continue

        # Above the bar: the white line, then the menu bar. The menu bar ends
        # on the same right edge and starts further left, over the navigator.
        y0 = max(0, top - _MAX_GAP_RATIO * bar_height)
        x0 = max(0, left - bar_width // 4)
        above = _navy_mask(pixels[y0:top, x0:min(width, right + 12)])
        offset = left - x0
        inside = above[:, offset:offset + bar_width].mean(axis=1)
        y = top - y0 - 1
        while y >= 0 and inside[y] < _GAP_MAX_NAVY:
            y -= 1
        gap = (top - y0 - 1) - y
        if y < 0 or gap < _MIN_GAP_RATIO * bar_height:
            continue
        menu_bottom = y + 1
        while y >= 0 and inside[y] >= _GAP_MAX_NAVY:
            y -= 1
        menu_height = menu_bottom - (y + 1)
        if not _MENU_MIN_HEIGHT_RATIO * bar_height <= menu_height <= _MENU_MAX_HEIGHT_RATIO * bar_height:
            continue
        if inside[y + 1:menu_bottom].mean() < _MENU_MIN_MEAN_NAVY:
            continue
        lower_half = above[menu_bottom - 1 - menu_height // 2:menu_bottom]
        truncated = above.shape[1] < offset + bar_width + 10
        if offset <= 8 or (truncated and not allow_right_crop):
            continue
        extends_left = lower_half[:, max(0, offset - bar_width // 8):offset].mean() >= 0.5
        reaches_right = lower_half[:, offset + bar_width - 8:offset + bar_width - 2].mean() >= 0.5
        stops_right = truncated or lower_half[:, offset + bar_width + 3:offset + bar_width + 10].mean() <= 0.3
        if extends_left and reaches_right and stops_right:
            return menu_bottom + y0, menu_height, top, bottom, left, right
    return None


INSTRUCTION_TAB = "Note a Istruttoria"


def visible_detail_page(image: Image.Image) -> str | None:
    """Read an active PEF detail tab relative to the NDG strip, in units of its height.

    At high zoom the right end of the bar can be outside the viewport. This is
    enough to locate a tab, never to compare practice numbers. Only a selected
    navigator entry (navy row with orange badge) or a complete highlighted tab
    counts. INSTRUCTION_TAB explicitly excludes the middle tab from capture.
    None means that the pixels cannot settle the decision.
    """
    pixels = np.asarray(image if image.mode == "RGB" else image.convert("RGB"))
    strip = _locate_strip(pixels, allow_right_crop=True)
    if strip is None:
        return None
    _, _, top, bottom, left, right = strip
    unit = bottom - top

    def orange(area: np.ndarray) -> np.ndarray:
        red, green, blue = area.transpose(2, 0, 1)
        return (red > 220) & (green > 75) & (green < 185) & (blue < 80)

    # The first selected row under Verifica Preliminare is Elenco Soggetti.
    nav = pixels[bottom:bottom + round(1.25 * unit), max(0, left - 5 * unit):left]
    subjects = (nav.shape[1] >= 4 * unit and nav.shape[0] >= unit
                and _navy_mask(nav[:, :-unit]).mean() > 0.55
                and orange(nav[:, -2 * unit:]).sum() > 0.1 * unit ** 2)
    # In a short viewport the toolbar above the tabs wraps, shifting the
    # highlight down. Include the last line of the label before counting ink.
    tabs = orange(pixels[bottom + round(2.8 * unit):bottom + round(4.65 * unit), left:right])
    columns = np.flatnonzero(tabs.sum(axis=0) >= 2)
    if subjects:
        return "screen 4" if not columns.size else None
    if columns.size < unit or tabs.sum() < 0.15 * unit ** 2:
        return None
    start, end = columns[0] / unit, columns[-1] / unit
    if start < 1 and 5 < end < 8:
        return "screen 5"
    if 6 < start < 7.5 and 10 < end < 12 and 4 < end - start < 5:
        return INSTRUCTION_TAB
    if 10 < start < 13 and 14 < end < 18:
        return "screen 9"
    return None


def _quantize(contrast: np.ndarray) -> np.ndarray:
    """Map a contrast against the background to 0.._LEVELS - 1."""
    scaled = np.clip(contrast / _FULL_INK, 0.0, 1.0) * (_LEVELS - 1)
    return np.rint(scaled).astype(np.uint8)


def header_signature(image: Image.Image) -> HeaderSignature | None:
    """Fingerprint the identity strip of a detail view; None when the strip is not shown."""
    if image.mode != "RGB":
        image = image.convert("RGB")
    pixels = np.asarray(image)
    if pixels.ndim != 3 or pixels.shape[0] < 4 * _MIN_BAR_HEIGHT or pixels.shape[1] < _MIN_BAR_WIDTH:
        return None
    strip = _locate_strip(pixels)
    if strip is None:
        return None
    menu_bottom, menu_height, top, bottom, left, right = strip
    bar_width = right - left
    bar_height = bottom - top
    if right + _RIGHT_OVERHANG > pixels.shape[1]:
        return None  # the right-aligned number would be cut by the frame edge

    line_left = right - int(round(bar_width * _RIGHT_FRACTION))
    line_luma = pixels[menu_bottom + _EDGE_TRIM:top - _EDGE_TRIM,
                       line_left:right + _RIGHT_OVERHANG].astype(np.float32) @ _LUMA
    # The first bar_height columns hold the chevron (open or closed box) and
    # the tip of the navigator selection, which change without the practice.
    ndg_luma = pixels[top + _EDGE_TRIM:bottom - _EDGE_TRIM,
                      left + bar_height:right - _EDGE_TRIM].astype(np.float32) @ _LUMA
    if line_luma.size == 0 or ndg_luma.size == 0:
        return None
    line = _quantize(np.median(line_luma) - line_luma)   # dark text on white
    ndg = _quantize(ndg_luma - np.median(ndg_luma))      # white text on navy
    full = float(_LEVELS - 1)
    if line.sum() / full < _MIN_LINE_INK or ndg.sum() / full < _MIN_BAR_INK:
        return None
    return HeaderSignature(
        bar_width=bar_width,
        bars_height=menu_height + bar_height,
        line_rows=int(line.shape[0]),
        line_cols=int(line.shape[1]),
        line=line.tobytes(),
        ndg_rows=int(ndg.shape[0]),
        ndg_cols=int(ndg.shape[1]),
        ndg=ndg.tobytes(),
    )


# ============================================================
# Comparison
# ============================================================

def _window_sums(values: np.ndarray, rows: int, cols: int) -> np.ndarray:
    """Sum of every rows x cols window of a 2-D array."""
    total = np.cumsum(np.cumsum(np.pad(values, ((1, 0), (1, 0))), axis=0), axis=1)
    return total[rows:, cols:] - total[:-rows, cols:] - total[rows:, :-cols] + total[:-rows, :-cols]


def _zone_distance(first: np.ndarray, second: np.ndarray, window: Tuple[int, int]) -> float:
    """Largest local difference between two grey maps, in full-ink pixels.

    Both maps are anchored bottom-right and cut to their common size. Each tile
    of columns is aligned on its own (the NDG bar text is left-aligned in a bar
    whose width changes by a few pixels), then the worst digit-sized window of
    the absolute difference is kept, so one replaced digit weighs as much as a
    different line. The first _SHIFT_X columns are not scored: the left cut
    falls in the middle of the text and would differ under any shift.
    """
    rows = min(first.shape[0], second.shape[0])
    cols = min(first.shape[1], second.shape[1])
    scale = np.float32(1.0 / (_LEVELS - 1))
    reference = first[first.shape[0] - rows:, first.shape[1] - cols:].astype(np.float32) * scale
    padded = np.zeros((rows + 2 * _SHIFT_Y, cols + 2 * _SHIFT_X), dtype=np.float32)
    padded[_SHIFT_Y:_SHIFT_Y + rows, _SHIFT_X:_SHIFT_X + cols] = (
        second[second.shape[0] - rows:, second.shape[1] - cols:].astype(np.float32) * scale)
    window_rows, window_cols = min(window[0], rows), min(window[1], cols)

    worst = 0.0
    stop = cols
    while stop > _SHIFT_X:
        start = max(_SHIFT_X, stop - _TILE_WIDTH)
        tile = reference[:, start:stop]
        best_sum = float("inf")
        best_difference = tile
        for shift_y in range(2 * _SHIFT_Y + 1):
            for shift_x in range(2 * _SHIFT_X + 1):
                difference = np.abs(tile - padded[shift_y:shift_y + rows,
                                                  start + shift_x:stop + shift_x])
                difference_sum = float(difference.sum())
                if difference_sum < best_sum:
                    best_sum, best_difference = difference_sum, difference
        if best_sum > 0.0 and best_difference.shape[1] >= window_cols:
            worst = max(worst, float(_window_sums(best_difference, window_rows, window_cols).max()))
        stop = start
    return worst


def header_distance(a: HeaderSignature, b: HeaderSignature) -> Tuple[float, float] | None:
    """Return (line distance, NDG bar distance), or None when the scales differ."""
    if abs(a.bar_width - b.bar_width) > _MAX_WIDTH_DELTA or abs(a.bars_height - b.bars_height) > _MAX_BARS_DELTA:
        return None
    bar_height = (a.bars_height + b.bars_height) / 4.0
    window = (max(4, round(_WINDOW_HEIGHT_RATIO * bar_height)), max(3, round(_WINDOW_WIDTH_RATIO * bar_height)))
    line = _zone_distance(
        np.frombuffer(a.line, dtype=np.uint8).reshape(a.line_rows, a.line_cols),
        np.frombuffer(b.line, dtype=np.uint8).reshape(b.line_rows, b.line_cols),
        window,
    )
    ndg = _zone_distance(
        np.frombuffer(a.ndg, dtype=np.uint8).reshape(a.ndg_rows, a.ndg_cols),
        np.frombuffer(b.ndg, dtype=np.uint8).reshape(b.ndg_rows, b.ndg_cols),
        window,
    )
    return line, ndg


def same_practice(a: HeaderSignature | None, b: HeaderSignature | None) -> bool | None:
    """Tell whether two detail views show the same practice.

    True: the N° Pratica block is identical and the NDG bar agrees.
    False: the N° Pratica block differs (or is uncertain while the NDG bar differs).
    None: not comparable (a strip is missing, the scales differ, or the evidence is
    contradictory or too weak either way).
    """
    if a is None or b is None:
        return None
    distance = header_distance(a, b)
    if distance is None:
        return None
    line, ndg = distance
    if line >= LINE_DIFF_MIN:
        return False
    if line <= LINE_SAME_MAX:
        return True if ndg < BAR_DIFF_MIN else None
    return False if ndg >= BAR_DIFF_MIN else None


# ============================================================
# Serialization
# ============================================================

_FORMAT = "hs1"


def signature_to_string(signature: HeaderSignature) -> str:
    """Serialize a signature to an ASCII string safe inside JSON (1.3-3.4 kB on the archive, median 1.6 kB)."""
    levels = np.frombuffer(signature.line + signature.ndg, dtype=np.uint8)
    if levels.size % 2:
        levels = np.concatenate((levels, np.zeros(1, dtype=np.uint8)))
    packed = ((levels[0::2] << 4) | levels[1::2]).astype(np.uint8).tobytes()
    payload = base64.urlsafe_b64encode(zlib.compress(packed, 9)).decode("ascii")
    header = (signature.bar_width, signature.bars_height, signature.line_rows, signature.line_cols,
              signature.ndg_rows, signature.ndg_cols)
    return ".".join([_FORMAT, *(str(value) for value in header), payload])


def signature_from_string(text: str) -> HeaderSignature:
    """Rebuild a signature written by signature_to_string(); ValueError when the text is not one."""
    parts = text.split(".")
    if len(parts) != 8 or parts[0] != _FORMAT:
        raise ValueError("not a header signature")
    try:
        bar_width, bars_height, line_rows, line_cols, ndg_rows, ndg_cols = (int(part) for part in parts[1:7])
        packed = np.frombuffer(zlib.decompress(base64.urlsafe_b64decode(parts[7])), dtype=np.uint8)
    except (ValueError, zlib.error) as exc:
        raise ValueError("corrupt header signature") from exc
    if min(bar_width, bars_height, line_rows, line_cols, ndg_rows, ndg_cols) <= 0:
        raise ValueError("corrupt header signature")
    line_size, ndg_size = line_rows * line_cols, ndg_rows * ndg_cols
    levels = np.stack((packed >> 4, packed & 0x0F), axis=1).reshape(-1)
    if levels.size not in (line_size + ndg_size, line_size + ndg_size + 1):
        raise ValueError("corrupt header signature")
    return HeaderSignature(
        bar_width=bar_width,
        bars_height=bars_height,
        line_rows=line_rows,
        line_cols=line_cols,
        line=levels[:line_size].astype(np.uint8).tobytes(),
        ndg_rows=ndg_rows,
        ndg_cols=ndg_cols,
        ndg=levels[line_size:line_size + ndg_size].astype(np.uint8).tobytes(),
    )
