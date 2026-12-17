"""Spatial reference grids, visibility checks and verdicts for the local page router."""

from __future__ import annotations

import base64
import hashlib
import zlib
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from PIL import Image, ImageStat

LOCALIZE_ASPECTS = (0.9, 1.1, 1.3, 1.6, 1.9, 2.2)
DIRECT_WINDOW_CONFIDENCE = 0.70
# A browser's viewport fills its OS window but for the toolbar above it: at most this share of a side, or
# OS_VIEWPORT_MIN_PX, to the left, right and bottom. Measured: 18 px at most around a framed window, 60 px at least
# around one nested in a remote desktop (outputs/shape-router-v2/app-probes/nested-window.json).
OS_VIEWPORT_INSET = 0.01
OS_VIEWPORT_MIN_PX = 16
# Grey-level spread, at 256 px wide, under which a frame shows nothing to read. A uniform frame is 0; the flattest
# control screenshots are 5.5 (a Home page in a 3654 px window) and 6.3 (a target page), so 2 keeps every one of them
# (outputs/shape-router-v2/app-probes/blank-stddev.json).
EMPTY_FRAME_MAX_STDDEV = 2.0

PATCH_GRID_SIDE = 336  # 21 x 21 patch tokens at 16 pixels per patch
PATCH_GRID_DIM = 96    # sottospazio ortogonale SVD condiviso sulle pagine di riferimento
PARTIAL_ALIGN_FRACTIONS = (0.0, 0.05, 0.08, 0.10, 0.12, 0.15, 0.20, 0.25, 0.30, 0.35)
PARTIAL_MIN_ALIGN = 0.60


@dataclass
class Classification:
    """A page, an explicit rejection or an uncertain result.

    Margin compares the two leading pages. Reject margin compares the leading
    page with the outside-process class, independently of the next page.
    """

    label: Optional[str]
    score: float
    margin: float
    runner_up: Optional[str]
    rejected_by: Optional[str]
    reject_margin: Optional[float] = None


@dataclass(frozen=True)
class WindowLocation:
    """Esito della localizzazione della finestra dal contenuto del fotogramma."""

    rect: Optional[Tuple[int, int, int, int]]
    page: Optional[str]
    score: float
    sweep_score: float
    reason: str
    from_cache: bool = False
    partial: bool = False
    clipped_sides: Tuple[str, ...] = ()
    verdict: Optional[Classification] = field(default=None, compare=False)
    verdict_clipped_sides: Tuple[str, ...] = field(default=(), compare=False)


def _encode_patch_grids(
    page_grids: Dict[str, Any], side: int = PATCH_GRID_SIDE, dim: int = PATCH_GRID_DIM
) -> Dict[str, Any]:
    """Compress [G, G, D] per-page patch grids into a shared SVD basis + int8 per-cell tensors."""
    import numpy as np
    import torch

    labels = sorted(page_grids.keys())
    if not labels:
        return {}
    stacked = torch.stack([page_grids[lbl].float() for lbl in labels], dim=0)  # [N, G, G, D]
    grid_size = int(stacked.shape[1])
    emb_dim = int(stacked.shape[-1])
    flat = stacked.reshape(-1, emb_dim)
    _, _, vh = torch.linalg.svd(flat, full_matrices=False)
    out_dim = min(dim, int(vh.shape[0]))
    basis = vh[:out_dim].T.contiguous()  # [D, out_dim]
    proj = stacked @ basis  # [N, G, G, out_dim]

    basis_b64 = base64.b64encode(zlib.compress(basis.numpy().astype(np.float16).tobytes(), level=9)).decode("ascii")
    pages_payload: Dict[str, Dict[str, str]] = {}
    for idx, lbl in enumerate(labels):
        cell = proj[idx]
        scale = cell.abs().amax(dim=-1, keepdim=True).clamp(min=1e-6)
        q = torch.clamp(torch.round(cell / scale * 127.0), -127, 127).to(torch.int8).numpy()
        s = scale.squeeze(-1).numpy().astype(np.float16)
        pages_payload[lbl] = {
            "q": base64.b64encode(zlib.compress(q.tobytes(), level=9)).decode("ascii"),
            "scale": base64.b64encode(zlib.compress(s.tobytes(), level=9)).decode("ascii"),
        }
    return {
        "side": int(side),
        "grid": grid_size,
        "dim": out_dim,
        "emb_dim": emb_dim,
        "basis": basis_b64,
        "pages": pages_payload,
    }


def _decode_patch_grids(
    payload: Dict[str, Any], torch_mod: Any
) -> Tuple[List[str], Any, Any]:
    """Reconstruct (labels, basis [D, k], grids [N, k, G, G]) from serialized patch_grids."""
    import numpy as np

    grid_size = int(payload["grid"])
    out_dim = int(payload["dim"])
    emb_dim = int(payload["emb_dim"])
    basis_np = np.frombuffer(
        zlib.decompress(base64.b64decode(payload["basis"])), dtype=np.float16
    ).reshape(emb_dim, out_dim).astype(np.float32)
    basis = torch_mod.from_numpy(basis_np.copy())

    pages = payload.get("pages") or {}
    labels = sorted(pages.keys())
    if not labels:
        return [], None, None
    grids = []
    for lbl in labels:
        entry = pages[lbl]
        q_np = np.frombuffer(
            zlib.decompress(base64.b64decode(entry["q"])), dtype=np.int8
        ).reshape(grid_size, grid_size, out_dim).astype(np.float32)
        s_np = np.frombuffer(
            zlib.decompress(base64.b64decode(entry["scale"])), dtype=np.float16
        ).reshape(grid_size, grid_size, 1).astype(np.float32)
        grids.append(torch_mod.from_numpy((q_np * (s_np / 127.0)).copy()))
    stacked = torch_mod.stack(grids, dim=0).permute(0, 3, 1, 2).contiguous()  # [N, k, G, G]
    return labels, basis, stacked


def shows_nothing(image: Image.Image) -> bool:
    """A frame of one colour, as a blank monitor or a page still loading shows it."""
    grey = image.convert("L")
    if not grey.width or not grey.height:
        return False
    grey = grey.resize((256, max(1, round(256 * grey.height / grey.width))), Image.Resampling.BICUBIC)
    return ImageStat.Stat(grey).stddev[0] < EMPTY_FRAME_MAX_STDDEV


def _fills_os_window(rect: Tuple[int, int, int, int], size: Tuple[int, int]) -> bool:
    """Whether a located window is the OS window's own viewport: flush with its left, right and bottom edges."""
    left, _top, right, bottom = rect
    width, height = size
    side = max(OS_VIEWPORT_MIN_PX, round(OS_VIEWPORT_INSET * width))
    foot = max(OS_VIEWPORT_MIN_PX, round(OS_VIEWPORT_INSET * height))
    return left <= side and width - right <= side and height - bottom <= foot


def _toolbar_digest(image: Image.Image, viewport: Tuple[int, int, int, int]) -> bytes:
    """The pixels above a browser viewport: the same toolbar is the same window, showing the same kind of page."""
    return hashlib.blake2b(image.crop((0, 0, image.width, viewport[1])).tobytes(), digest_size=16).digest()


def _shows_pef_table_sections(image: Image.Image) -> bool:
    """Detect the additional navy table headers that contradict the Notes layout."""
    import numpy as np

    thumbnail = image.convert("RGB")
    thumbnail.thumbnail((900, 900), Image.Resampling.BILINEAR)
    red, green, blue = np.asarray(thumbnail).transpose(2, 0, 1)
    # OCR contrast stretching can turn the navy virtually black.
    dark = (red < 80) & (green < 90) & (blue < 155)
    height, width = dark.shape
    coverage = dark.sum(axis=1)
    rows = np.flatnonzero(coverage > 0.20 * width)
    rows = rows[rows > 0.17 * height]  # exclude the browser toolbar
    if not rows.size:
        return False

    # Text can interrupt a bar for a few scan lines. Group them into one header.
    breaks = np.flatnonzero(np.diff(rows) > max(2, round(0.008 * height))) + 1
    right_edges = []
    for band in np.split(rows, breaks):
        if len(band) < 2 or band[-1] - band[0] > 0.06 * height:
            continue
        row = dark[band[coverage[band].argmax()]]
        runs = np.flatnonzero(np.diff(np.r_[False, row, False])).reshape(-1, 2)
        left, right = max(runs, key=lambda span: span[1] - span[0])
        if right - left > 0.20 * width:
            right_edges.append(right)

    # Notes has the common navigation and identity bars. A third aligned header
    # belongs to a content table (Elenco Soggetti, FIDI or GARANZIE).
    return any(sum(abs(x - right) < 0.025 * width for x in right_edges) >= 3
               for right in right_edges)
