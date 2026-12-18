"""Offline BPER field extraction using OCRia-nano (`rec_latin.onnx`) + LiLT.

Runs 100% locally on CPU with zero network calls, zero remote VLM/LLM APIs,
and strict fail-closed integrity checks on every local model artifact:

1. Text-box localization via local `PP-OCRv6_det_small.onnx` (`Det.model_path`
   explicitly set; RapidOCR's recognizer and online downloader are never used).
2. Line text recognition via the retrained LlamaIndex OCRia-nano-1 Latin
   recognizer (`models/ocria-nano-rec/rec_latin.onnx`, 7-bit quantized INT8,
   2 px crop margin, height 32 px, width stretch from `meta.json`).
3. Ink-fitted word splitting (`training.alignment._build_words`) + LiLT token
   classification (`models/lilt/`, `local_files_only=True`) + deterministic
   table/column field decoding (`training.evaluation.decode_fields`).
"""

from __future__ import annotations

import functools
import hashlib
import json
import math
import os
import re
import sys
import threading
import time
import unicodedata
from collections import defaultdict
from dataclasses import asdict, dataclass
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any, Mapping, Sequence

import numpy as np
from PIL import Image

import app_paths
from image_ops import note_source

_SRC_DIR = str(app_paths.src_dir())
if not app_paths.is_frozen() and _SRC_DIR not in sys.path:
    sys.path.insert(0, _SRC_DIR)

from extraction.canonical_mapping import build_canonical_field_entries  # noqa: E402
from extraction.fields import FIELD_KEYS  # noqa: E402
from extraction.normalization import apply_pef_coherence, is_nullish, normalize_tipo  # noqa: E402
from training.alignment import _build_words  # noqa: E402
from training.evaluation import decode_fields  # noqa: E402
from training.model import predict as lilt_predict  # noqa: E402
from training.schema import field_role  # noqa: E402

from screen_identity import ApplicationRule, identify  # noqa: E402
from screen_workflow import load_installed_workflow  # noqa: E402
from text_views import CREDIT_ID, elenco_screen, fidi_screen, verify_credit_tips  # noqa: E402

# ============================================================
# Constants & artifact integrity contract
# ============================================================

DET_MODEL_FILENAME = "PP-OCRv6_det_small.onnx"
DET_MODEL_SHA256 = "090f04abcd9d9a7498bc4ebf677e4cb9bdce1fe4197ddb7e529f1ef44e1ff94f"

REQUIRED_REC_FILES: tuple[str, ...] = (
    "rec_latin.onnx",
    "rec_latin.charset.json",
    "meta.json",
)
REQUIRED_LILT_FILES: tuple[str, ...] = (
    "config.json",
    "labelmap.json",
    "model.safetensors",
    "tokenizer.json",
    "tokenizer_config.json",
)
# Git LFS pointer files are ~130 bytes; real model.safetensors is ~1.1 GB.
MIN_SAFETENSORS_BYTES = 1024
REC_BATCH_SIZE = 32
DEFAULT_DECODED_CONFIDENCE = 0.90
MODEL_LABEL = "offline-ocria-nano+lilt"
NOT_BPER_STATUS = "NOT_BPER"

_PRACTICE_TAB_RE = re.compile(r"pef\s*2[\.,]?0?\s*[-–—]\s*pratica\s*:?\s*(\d{5,12})\b", re.IGNORECASE)
_PRACTICE_HEADER_RE = re.compile(r"n[°º\.\s]*pratica\s*:?\s*(\d{5,12})\b", re.IGNORECASE)
_PRACTICE_HEADER_LABEL_RE = re.compile(r"n[°º\.\s]*pratica\s*:?\s*$", re.IGNORECASE)
# A header within this many digit edits of an open tab is taken for a misread of it.
_MAX_MISREAD_EDITS = 2
_DETAIL_MARKERS = (
    "dettaglio pratica",
    "tipo pratica",
    "n° pratica",
    "n. pratica",
    "n pratica",
    "gestione fidi",
    "nota della richiesta",
    "note da richiesta",
    "elenco soggetti",
    "note a istruttoria",
    "note delibere",
    "totale garanzie",
)
_NON_BPER_EXCLUSION_MARKERS = (
    "nota al deliberante",  # Q-Task: external application outside scope
)
_ISTRUTTORIA_PANEL_MARKERS = (
    "precedente nota all'istruttoria",
    "precedente nota all istruttoria",
    "nota all'istruttoria",
    "nota all istruttoria",
    "note al quadro fidi e garanzie",
)
_BPER_SCREEN_MARKERS = (
    *_DETAIL_MARKERS,
    "pef 2.0",
    "pef 3.0",
    "nuova pef",
    "cruscotto pratiche",
    "elenco pratiche",
    "ricerca pratica",
    "pratiche in attesa",
    "filtri attivi",
    "filiale relazione",
    "banca leader",
    "politiche creditizie",
    "scheda privati",
    "entrate continuative",
    "uscite continuative",
    "situazione familiare",
    "cribis class",
    "ultima validazione",
)
_DIGITS_ONLY_RE = re.compile(r"^\d{5,12}$")


class OfflineModelsError(RuntimeError):
    """Raised when local offline OCR/LiLT model files are missing or invalid."""


@dataclass(frozen=True)
class OfflineModelPaths:
    """Verified local paths for the offline OCRia-nano + LiLT pipeline."""

    det_onnx: Path
    rec_dir: Path
    rec_onnx: Path
    rec_charset: Path
    rec_meta: Path
    lilt_dir: Path
    lilt_labelmap: Path
    rec_stretch: float
    rec_run: str


# ============================================================
# Integrity & path validation
# ============================================================


def sha256_file(path: Path) -> str:
    """Compute SHA-256 hex digest of a file without loading it all into RAM."""
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _is_lfs_pointer(path: Path) -> bool:
    try:
        if path.stat().st_size >= MIN_SAFETENSORS_BYTES:
            return False
        head = path.read_bytes()[:64]
        return head.startswith(b"version https://git-lfs.github.com/spec/") or len(head) < MIN_SAFETENSORS_BYTES
    except OSError:
        return True


def _validate_rec_bundle(rec_dir: Path) -> tuple[Path, Path, Path, float, str]:
    missing = [name for name in REQUIRED_REC_FILES if not (rec_dir / name).is_file()]
    if missing:
        raise OfflineModelsError(
            f"Modello OCRia-nano incompleto in {rec_dir}: mancano {', '.join(missing)}."
        )
    rec_onnx = rec_dir / "rec_latin.onnx"
    rec_charset = rec_dir / "rec_latin.charset.json"
    rec_meta = rec_dir / "meta.json"
    try:
        meta = json.loads(rec_meta.read_text(encoding="utf-8"))
        chars = json.loads(rec_charset.read_text(encoding="utf-8"))
    except Exception as exc:
        raise OfflineModelsError(f"Metadati OCRia-nano illeggibili in {rec_dir}: {exc}") from exc
    if not isinstance(meta, dict) or not isinstance(chars, list) or not chars:
        raise OfflineModelsError(f"Metadati o alfabeto OCRia-nano non validi in {rec_dir}.")
    stretch = float(meta.get("stretch", 1.5))
    if not math.isfinite(stretch) or stretch <= 0:
        raise OfflineModelsError(f"Parametro stretch OCRia-nano non valido: {stretch!r}.")
    expected_sha = str(meta.get("sha256") or "").strip().lower()
    if expected_sha:
        actual_sha = sha256_file(rec_onnx)
        if actual_sha != expected_sha:
            raise OfflineModelsError(
                f"Integrità non valida per {rec_onnx.name} (SHA-256 non corrispondente)."
            )
    return rec_onnx, rec_charset, rec_meta, stretch, str(meta.get("run") or "ocria-nano")


def _validate_lilt_bundle(lilt_dir: Path) -> Path:
    missing = [name for name in REQUIRED_LILT_FILES if not (lilt_dir / name).is_file()]
    if missing:
        raise OfflineModelsError(
            f"Modello LiLT incompleto in {lilt_dir}: mancano {', '.join(missing)}."
        )
    weights = lilt_dir / "model.safetensors"
    if _is_lfs_pointer(weights):
        raise OfflineModelsError(
            f"I pesi LiLT in {weights} non sono presenti (puntatore Git LFS o file troncato). "
            "Esegui `git lfs pull` o ripristina il pacchetto completo."
        )
    labelmap = lilt_dir / "labelmap.json"
    try:
        payload = json.loads(labelmap.read_text(encoding="utf-8"))
        roles = payload.get("roles") if isinstance(payload, dict) else None
    except Exception as exc:
        raise OfflineModelsError(f"File labelmap.json LiLT illeggibile: {exc}") from exc
    if not isinstance(roles, list) or "O" not in roles or len(roles) != len(set(roles)):
        raise OfflineModelsError(f"Vocabolario ruoli LiLT non valido in {labelmap}.")
    return labelmap


def _validate_det_model(models_root: Path | None, det_path: Path | None) -> Path:
    resolved = Path(det_path) if det_path is not None else app_paths.det_model_path(models_root)
    if resolved is None or not resolved.is_file():
        expected = (Path(models_root) if models_root is not None else app_paths.models_dir()) / "det" / DET_MODEL_FILENAME
        raise OfflineModelsError(
            f"Modello di rilevamento riquadri mancante ({DET_MODEL_FILENAME}). "
            f"Percorso atteso: {expected}"
        )
    actual_sha = sha256_file(resolved)
    if actual_sha != DET_MODEL_SHA256:
        raise OfflineModelsError(
            f"Integrità non valida per {resolved.name} (SHA-256 non corrispondente)."
        )
    return resolved


def validate_offline_models(
    models_root: Path | None = None,
    det_path: Path | None = None,
) -> OfflineModelPaths:
    """Verify every local model file required for offline extraction; fail closed."""
    rec_dir = app_paths.ocria_rec_dir(models_root)
    lilt_dir = app_paths.lilt_dir(models_root)
    rec_onnx, rec_charset, rec_meta, stretch, run = _validate_rec_bundle(rec_dir)
    labelmap = _validate_lilt_bundle(lilt_dir)
    det_onnx = _validate_det_model(models_root, det_path)
    return OfflineModelPaths(
        det_onnx=det_onnx,
        rec_dir=rec_dir,
        rec_onnx=rec_onnx,
        rec_charset=rec_charset,
        rec_meta=rec_meta,
        lilt_dir=lilt_dir,
        lilt_labelmap=labelmap,
        rec_stretch=stretch,
        rec_run=run,
    )


# ============================================================
# OCRia-nano line preprocessing & CTC decoding (pure)
# ============================================================


_CREDIT_HEADING = re.compile(r"N[°º]*\s*Fido\b", re.I)


def _credit_link_bounds(rgb: np.ndarray, grey: np.ndarray) -> tuple[int, int, int, int] | None:
    """Locate blue glyphs inside a neutral button, excluding its frame and underline."""
    ink = rgb[:, :, 2].astype(np.int16) - rgb[:, :, 0] >= 25
    y, x = np.nonzero(ink)
    if not x.size:
        return None
    left, right = int(x.min()), int(x.max()) + 1
    top, bottom = int(y.min()), int(y.max()) + 1
    # Contrast stretching can turn the center of the underline black. Test
    # its continuity in luminance, keeping the original glyph strokes for OCR.
    band = grey[top:bottom, left:right]
    rules = np.flatnonzero((band < 185).mean(axis=1) >= 0.86)
    if not rules.size or rules[0] < 0.65 * len(band):
        return None
    y, x = np.nonzero(ink[top:top + rules[0], left:right])
    if not x.size or y.max() - y.min() < 3 or x.max() - x.min() < y.max() - y.min():
        return None
    return left + int(x.min()), top + int(y.min()), left + int(x.max()) + 1, top + int(y.max()) + 1


def line_preprocess(grey: np.ndarray, stretch: float = 1.5) -> np.ndarray:
    """Resize a grayscale line crop to 32 px height with width stretch and [-1, 1] norm."""
    picture = Image.fromarray(grey)
    width = min(4096, max(8, round(picture.width * 32 / max(1, picture.height) * stretch)))
    resample = Image.Resampling.BOX if picture.height > 32 else Image.Resampling.BILINEAR
    picture = picture.resize((width, 32), resample)
    return np.asarray(picture, dtype=np.float32) / 127.5 - 1.0


def pack_lines(lines: Sequence[np.ndarray]) -> np.ndarray:
    """Pack variable-width [32, W] lines into a white-padded [N, 1, 32, W_pad] tensor."""
    width = -(-max(line.shape[1] for line in lines) // 128) * 128
    batch = np.ones((len(lines), 1, 32, width), dtype=np.float32)
    for row, line in enumerate(lines):
        batch[row, 0, :, : line.shape[1]] = line
    return batch


def decode_ctc(ids: Sequence[int] | np.ndarray, width: int, stride: int, chars: Sequence[str]) -> str:
    """Greedy CTC decoding matching OCRia-nano's charset (0 = blank, i+1 = chars[i])."""
    text_parts: list[str] = []
    previous = 0
    limit = min(width // max(1, stride), len(ids))
    for step in range(limit):
        code = int(ids[step])
        if code and code != previous and code - 1 < len(chars):
            text_parts.append(chars[code - 1])
        previous = code
    return "".join(text_parts)


def build_ocr_words(lines: list[dict[str, Any]], rgb: np.ndarray) -> list[dict[str, Any]]:
    """Split OCR lines into reading-order words with clamped pixel boxes."""
    if not lines:
        return []
    height, width = rgb.shape[:2]
    raw_words, _ = _build_words(lines, rgb)
    cleaned: list[dict[str, Any]] = []
    for word in raw_words:
        x0 = max(0.0, float(word["x0"]))
        x1 = min(float(width), float(word["x1"]))
        y0 = max(0.0, float(word["y0"]))
        y1 = min(float(height), float(word["y1"]))
        if x1 <= x0 or y1 <= y0:
            continue
        cleaned.append({**word, "x0": x0, "x1": x1, "y0": y0, "y1": y1})
    return cleaned


# ============================================================
# Practice number extraction (for SelectedPracticeFlow)
# ============================================================


def _folded_text(text: str) -> str:
    normalized = unicodedata.normalize("NFKD", text.strip().casefold())
    return "".join(ch for ch in normalized if not unicodedata.combining(ch))


def _folded_marker_text(text: str) -> str:
    return _folded_text(text).replace("\u2019", "'").replace("\u2018", "'")


def _has_elenco_table_header(words: Sequence[dict[str, Any]]) -> bool:
    if not words:
        return False
    by_row: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for word in words:
        by_row[int(word.get("row", 0))].append(word)
    for row_words in by_row.values():
        has_abi = any(_folded_text(str(w.get("text", ""))) == "abi" for w in row_words)
        has_ndg = any(_folded_text(str(w.get("text", ""))) == "ndg" for w in row_words)
        has_denom = any(_is_similar_header(str(w.get("text", "")), "denom") for w in row_words)
        if has_abi and has_denom and (has_ndg or len(row_words) >= 3):
            return True
    return False


@functools.lru_cache(maxsize=1)
def _recognition_rules() -> tuple[ApplicationRule, ...]:
    """How the applications of the installed process are told from their text (ADR 0050)."""
    return tuple(application.recognition for application in load_installed_workflow().applications
                 if application.recognition is not None)


def is_bper_ocr_screen(
    lines: Sequence[dict[str, Any]],
    words: Sequence[dict[str, Any]] = (),
) -> bool:
    """Confirm that recognized OCR text belongs to an in-scope BPER PEF / Scheda screen.

    Guards against visual false positives on non-BPER applications (Outlook, Excel,
    unrelated Chrome tabs, Q-Task) and out-of-scope PEF panels (Note a Istruttoria).
    """
    raw_lines = [str(line.get("text", "")) for line in lines if str(line.get("text", "")).strip()]
    if not raw_lines and not words:
        return False

    folded_lines = [_folded_marker_text(text) for text in raw_lines]

    if any(marker in line for line in folded_lines for marker in _NON_BPER_EXCLUSION_MARKERS):
        return False

    has_note_richiesta = any("nota della richiesta" in line for line in folded_lines)
    if not has_note_richiesta and any(
        marker in line for line in folded_lines for marker in _ISTRUTTORIA_PANEL_MARKERS
    ):
        return False

    if any(marker in line for line in folded_lines for marker in _BPER_SCREEN_MARKERS):
        return True

    if any(_PRACTICE_TAB_RE.search(text) or _PRACTICE_HEADER_RE.search(text) for text in raw_lines):
        return True

    if _has_elenco_table_header(words):
        return True

    has_esporta_excel = any("esporta in excel" in line for line in folded_lines)
    has_ndg_word = any(_folded_text(str(w.get("text", ""))) == "ndg" for w in words)
    return has_esporta_excel and has_ndg_word


def _is_similar_header(text: str, target: str) -> bool:
    plain = _folded_text(text)
    if not plain:
        return False
    return SequenceMatcher(None, plain[: len(target)], target).ratio() >= 0.8


def _detail_practice_number(
    words: Sequence[dict[str, Any]],
    lines: Sequence[dict[str, Any]],
) -> str | None:
    """Extract the active PEF practice number from detail headers/tabs."""
    is_detail = any(
        any(marker in _folded_text(str(line.get("text", ""))) for marker in _DETAIL_MARKERS)
        for line in lines
    )
    if not is_detail:
        return None

    header_number: str | None = None
    for line in lines:
        text = str(line.get("text", ""))
        match = _PRACTICE_HEADER_RE.search(text)
        if match:
            header_number = match.group(1)
            break

    # Handle split OCR box where "N° Pratica:" is followed by the digits on the same row.
    if header_number is None and words:
        for index, word in enumerate(words):
            if _folded_text(str(word.get("text", ""))).rstrip(":") != "pratica":
                continue
            prev_text = _folded_text(str(words[index - 1].get("text", ""))) if index > 0 else ""
            if not (prev_text.startswith("n") or _PRACTICE_HEADER_LABEL_RE.search(prev_text + " pratica:")):
                continue
            row_id = word.get("row")
            for cand in words[index + 1 : index + 4]:
                if cand.get("row") != row_id:
                    break
                token = str(cand.get("text", "")).strip()
                if _DIGITS_ONLY_RE.fullmatch(token):
                    header_number = token
                    break
            if header_number is not None:
                break

    tab_numbers: list[str] = []
    for line in lines:
        match = _PRACTICE_TAB_RE.search(str(line.get("text", "")))
        if match and match.group(1) not in tab_numbers:
            tab_numbers.append(match.group(1))

    if header_number and (not tab_numbers or header_number in tab_numbers):
        return header_number
    # A header far from every tab read is no misread of one: the active
    # practice's own tab was cut or unread, and the tabs read may be others.
    if header_number and all(_edit_distance(header_number, tab) > _MAX_MISREAD_EDITS for tab in tab_numbers):
        return header_number
    # OCR text alone cannot tell whether a tab is active, even when it reads
    # only one. Neither that tab nor an ambiguous near-match proves ownership.
    return None


def _edit_distance(first: str, second: str) -> int:
    """Levenshtein distance between two strings (substitutions, drops, additions)."""
    previous = list(range(len(second) + 1))
    for index, char in enumerate(first, 1):
        current = [index]
        for other_index, other in enumerate(second, 1):
            current.append(min(previous[other_index] + 1, current[other_index - 1] + 1,
                               previous[other_index - 1] + (char != other)))
        previous = current
    return previous[-1]


def _elenco_practice_number(words: Sequence[dict[str, Any]]) -> str | None:
    """Extract practice number from Elenco Pratiche only when a single result row is visible."""
    if not words:
        return None
    by_row: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for word in words:
        by_row[int(word.get("row", 0))].append(word)

    header_rows: list[tuple[float, list[dict[str, Any]]]] = []
    for row_words in by_row.values():
        has_abi = any(_folded_text(str(w["text"])) == "abi" for w in row_words)
        has_denom = any(_is_similar_header(str(w["text"]), "denom") for w in row_words)
        if has_abi and has_denom:
            top = min(float(w["y0"]) for w in row_words)
            header_rows.append((top, sorted(row_words, key=lambda w: float(w["x0"]))))
    if not header_rows:
        return None

    header_rows.sort(key=lambda item: item[0])
    header_top, header = header_rows[0]
    header_bottom = max(float(w["y1"]) for w in header)
    header_height = max(8.0, header_bottom - header_top)

    # Upper bound of the bottom boundary (second table or "ESPORTA IN EXCEL").
    table_bottom = header_rows[1][0] if len(header_rows) > 1 else float("inf")
    for word in words:
        cy = (float(word["y0"]) + float(word["y1"])) / 2.0
        if cy <= header_bottom:
            continue
        folded = _folded_text(str(word["text"]))
        if folded in {"esporta", "attesa"} and cy < table_bottom:
            table_bottom = float(word["y0"])

    denom_hdr = next(w for w in header if _is_similar_header(str(w["text"]), "denom"))
    ndg_hdr = next((w for w in header if _folded_text(str(w["text"])) == "ndg"), None)
    num_hdr = next(
        (
            w for w in header
            if float(w["x0"]) > float(denom_hdr["x0"])
            and _folded_text(str(w["text"])) in {"n°", "nº", "n.", "n"}
        ),
        None,
    )
    next_hdr_x = min(
        (
            float(w["x0"])
            for w in header
            if float(w["x0"]) > (float(num_hdr["x1"]) if num_hdr else float(denom_hdr["x1"]))
            and not _folded_text(str(w["text"])) in {"n°", "nº", "n.", "n"}
        ),
        default=float("inf"),
    )

    body_words = [
        w for w in words
        if header_bottom < (float(w["y0"]) + float(w["y1"])) / 2.0 < table_bottom
    ]
    if not body_words:
        return None

    # Count distinct result rows using visual row clustering of the NDG/ABI column.
    anchor_hdr = ndg_hdr or header[0]
    anchor_reach = max(2.0 * header_height, (float(anchor_hdr["x1"]) - float(anchor_hdr["x0"])) * 1.5)
    anchor_words = [
        w for w in body_words
        if float(anchor_hdr["x0"]) - anchor_reach <= (float(w["x0"]) + float(w["x1"])) / 2.0
        <= float(anchor_hdr["x1"]) + anchor_reach
        and _DIGITS_ONLY_RE.fullmatch(re.sub(r"\D", "", str(w["text"])))
    ]
    if anchor_words:
        y_centers = sorted((float(w["y0"]) + float(w["y1"])) / 2.0 for w in anchor_words)
        row_clusters: list[float] = [y_centers[0]]
        for cy in y_centers[1:]:
            if cy - row_clusters[-1] > 1.2 * header_height:
                row_clusters.append(cy)
        if len(row_clusters) != 1:
            return None
        row_y = row_clusters[0]
    else:
        return None

    row_candidates = [
        w for w in body_words
        if abs((float(w["y0"]) + float(w["y1"])) / 2.0 - row_y) <= header_height
        and _DIGITS_ONLY_RE.fullmatch(str(w["text"]).strip())
    ]
    if num_hdr is not None:
        left = float(num_hdr["x0"]) - 3.0 * header_height
        right = float(num_hdr["x1"]) + 3.0 * header_height
        matches = [
            w for w in row_candidates
            if left <= (float(w["x0"]) + float(w["x1"])) / 2.0 <= right
        ]
    else:
        left = float(denom_hdr["x1"]) - header_height
        matches = [
            w for w in row_candidates
            if left < float(w["x0"]) and (float(w["x0"]) + float(w["x1"])) / 2.0 < next_hdr_x
        ]
    if len(matches) == 1:
        return str(matches[0]["text"]).strip()
    return None


def extract_practice_number(
    words: Sequence[dict[str, Any]],
    lines: Sequence[dict[str, Any]],
) -> tuple[str | None, str | None]:
    """Return `(practice_number, source)` where source is `'dettaglio'`, `'elenco'`, or `None`."""
    detail = _detail_practice_number(words, lines)
    if detail is not None:
        return detail, "dettaglio"
    elenco = _elenco_practice_number(words)
    if elenco is not None:
        return elenco, "elenco"
    return None, None


# ============================================================
# Request note visibility (EA-11, EA-13)
# ============================================================


def _note_expanded(grey: np.ndarray, x: int, y: int, height: int) -> bool:
    """The white chevron above the author row points up only on an expanded note."""
    icon = grey[max(0, y - round(1.15 * height)):y - height // 4,
                x + height // 2:x + round(1.55 * height)]
    rows, cols = np.nonzero(icon > 225)
    if not len(cols):
        return False
    middle = (cols.min() + cols.max()) / 2
    center = np.abs(cols - middle) <= (cols.max() - cols.min()) / 4
    return bool(center.any() and not center.all() and rows[center].mean() < rows[~center].mean())


def _is_request_note_title(text: str) -> bool:
    """Allow one OCR error in the whole title only after the independent BPER check."""
    title = "".join(_folded_text(text).split())
    expected = "notadellarichiesta"
    return abs(len(title) - len(expected)) <= 1 and _edit_distance(title, expected) <= 1


def _note_numbers(lines: list[dict[str, Any]]) -> list[list[str]]:
    """Keep number boundaries, signs and separators, even when OCR inserts spaces around punctuation."""
    numbers = []
    for line in lines:
        text = re.sub(r"\s+(?=[,./%‰])|(?<=[+,./−-])\s+", "", line["text"])
        numbers.append(re.findall(r"[+−-]?\d+(?:[.,/]\d+)*[%‰]?", text))
    return numbers


def _request_note_lines(grey: np.ndarray, lines: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Only trust text between the boxed author row and the visible bottom edge of the note card."""
    heading = next((line for line in lines if _is_request_note_title(line["text"])), None)
    if heading is None:
        return []

    import cv2

    points = np.asarray(heading["box"])
    cx, cy = points.mean(axis=0)
    title_width, title_height = np.ptp(points, axis=0)
    # The author row is a thin, closed rectangle immediately under the grey title bar.
    ink = cv2.threshold(grey, 225, 255, cv2.THRESH_BINARY_INV)[1]
    contours, _ = cv2.findContours(ink, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    for contour in contours:
        x, y, w, h = cv2.boundingRect(contour)
        if not (x < cx < x + w and cy < y < cy + 2 * title_height and w > 2 * title_width
                and title_height / 2 < h < 2 * title_height and cv2.contourArea(contour) > 0.8 * w * h):
            continue
        top = y + h
        # A scaled author border can extend below its inner contour by a few pixels.
        margin = max(1, h // 8)
        body = ink[top + margin:, x:x + w]
        borders = np.flatnonzero(np.count_nonzero(body, axis=1) >= 0.9 * w)
        if not len(borders):
            return []
        depth = margin + int(borders[0])
        # A folded note can occupy two lines even when the browser hides its scrollbar.
        if depth >= 1.4 * h and not _note_expanded(grey, x, y, h):
            return []
        visible = []
        for line in lines:
            line_x, line_y = np.mean(line["box"], axis=0)
            if x < line_x < x + w and top < line_y < top + depth:
                visible.append((line_y, line_x, line))
        return [line for _, _, line in sorted(visible, key=lambda item: item[:2])]
    return []


# ============================================================
# Result assembly (ExtractionPipeline contract)
# ============================================================


def _role_confidences(
    predicted_roles: Sequence[str],
    probabilities: Sequence[float],
) -> dict[str, float]:
    by_role: dict[str, list[float]] = defaultdict(list)
    for role, prob in zip(predicted_roles, probabilities):
        if role != "O" and math.isfinite(float(prob)):
            by_role[role].append(max(0.0, min(1.0, float(prob))))
    return {
        role: round(sum(scores) / len(scores), 4)
        for role, scores in by_role.items()
        if scores
    }


def build_extraction_result(
    screen_id: str,
    decoded: Mapping[str, str],
    role_confidences: Mapping[str, float],
    *,
    practice_number: str | None = None,
    practice_source: str | None = None,
    latency_ms: int = 0,
    ocr_ms: int = 0,
    lilt_ms: int = 0,
    model_name: str = MODEL_LABEL,
    status: str | None = None,
    note_from_ocr: bool = False,
    code_review: set[str] | None = None,
    ocr_tips: Mapping[str, float] | None = None,
) -> dict[str, Any]:
    """Format decoded LiLT fields into the exact dict contract expected by LocalExtractionClient."""
    fields: dict[str, dict[str, Any]] = {}
    field_sources: dict[str, str] = {}
    for key in FIELD_KEYS:
        raw_val = decoded.get(key)
        value: str | None = raw_val.strip() if isinstance(raw_val, str) and raw_val.strip() else None
        if key == "tipo" and value is not None:
            value = normalize_tipo(value)
        if value is not None:
            role = field_role(key)
            conf = float(role_confidences.get(role, DEFAULT_DECODED_CONFIDENCE))
            field_sources[key] = "OFFLINE_OCR_NOTE" if note_from_ocr and key == "note_della_richiesta" else "OFFLINE_LILT"
            if ocr_tips and key in ocr_tips:
                conf = ocr_tips[key]
                field_sources[key] = "OFFLINE_OCR_TOOLTIP"
            conf = max(0.0, min(1.0, conf)) if math.isfinite(conf) else DEFAULT_DECODED_CONFIDENCE
        else:
            conf = 0.0
        fields[key] = {
            "value": value,
            "confidence": conf,
            "evidence_text": None,
            "section": field_sources[key].lower() if value is not None else None,
        }

    apply_pef_coherence(fields)
    # A rejected OCR code must not be re-created by coherence or exported.
    for key in code_review or ():
        fields[key].update(value=None, confidence=0.0, section=None)
        field_sources.pop(key, None)
    if is_nullish(fields["tooltip_descrizione_bmb"]["value"]):
        field_sources.pop("tooltip_descrizione_bmb", None)
    for key in ("evidenze", "tipo"):
        if not is_nullish(fields[key]["value"]) and key not in field_sources:
            field_sources[key] = "OFFLINE_LILT_COHERENCE"

    ndg_val = fields["ndg"]["value"]
    den_val = fields["denominazione"]["value"]
    resolved_status = (
        status
        if status is not None
        else ("OK" if not is_nullish(ndg_val) and not is_nullish(den_val) else "ANCHOR_UNCERTAIN")
    )

    return {
        "screen_id": screen_id,
        "fields": fields,
        "canonical_fields": build_canonical_field_entries(fields),
        "_status": resolved_status,
        **({"_code_review": sorted(code_review), "_missing_required_fields": sorted(code_review)}
           if code_review else {}),
        "_practice_number": practice_number,
        "_practice_number_source": practice_source,
        "_practice_identity_unverified": practice_number is None,
        "_field_sources": field_sources,
        "_meta_agg": {
            "model_main": model_name,
            "model_anchor": model_name,
            "calls": 1,
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "total_tokens": 0,
            "estimated_cost_usd": 0.0,
            "latency_ms": int(latency_ms),
            "ocr_ms": int(ocr_ms),
            "lilt_ms": int(lilt_ms),
        },
    }


# ============================================================
# Thread count resolution & OfflineExtractionPipeline
# ============================================================


def resolve_offline_threads() -> int:
    """Bound CPU thread count for ONNX Runtime and PyTorch (default: min(4, cpu_count))."""
    raw = os.getenv("EDGE_AGENT_OCR_THREADS", "").strip()
    if raw:
        if not raw.isascii() or not raw.isdecimal() or int(raw) < 1:
            raise ValueError("EDGE_AGENT_OCR_THREADS richiede un intero positivo.")
        return int(raw)
    cpus = getattr(os, "process_cpu_count", os.cpu_count)() or 1
    return max(1, min(4, cpus))


class OfflineExtractionPipeline:
    """Local CPU extractor implementing `ImageReader`: PP-OCRv6 det + OCRia-nano + LiLT."""

    def __init__(
        self,
        *,
        models_root: Path | None = None,
        det_path: Path | None = None,
        threads: int | None = None,
        detector: Any = None,
        rec_session: Any = None,
        lilt_model: Any = None,
        tokenizer: Any = None,
        roles: list[str] | None = None,
        chars: list[str] | None = None,
        stretch: float | None = None,
        model_name: str | None = None,
    ) -> None:
        self._infer_lock = threading.Lock()
        self._threads = resolve_offline_threads() if threads is None else max(1, int(threads))
        injected = all(
            obj is not None
            for obj in (detector, rec_session, lilt_model, tokenizer, roles, chars)
        )
        if injected:
            self._detector = detector
            self._rec_session = rec_session
            self._lilt_model = lilt_model
            self._tokenizer = tokenizer
            self._roles = list(roles or [])
            self._chars = list(chars or [])
            self._stretch = float(stretch if stretch is not None else 1.5)
            self._model_name = model_name or MODEL_LABEL
        else:
            paths = validate_offline_models(models_root=models_root, det_path=det_path)
            self._stretch = float(stretch if stretch is not None else paths.rec_stretch)
            self._model_name = model_name or f"offline-{paths.rec_run}+lilt"
            self._chars = json.loads(paths.rec_charset.read_text(encoding="utf-8"))
            self._roles = json.loads(paths.lilt_labelmap.read_text(encoding="utf-8"))["roles"]
            self._detector = detector if detector is not None else self._load_detector(paths.det_onnx)
            self._rec_session = rec_session if rec_session is not None else self._load_recognizer(paths.rec_onnx)
            if lilt_model is not None and tokenizer is not None:
                self._lilt_model = lilt_model
                self._tokenizer = tokenizer
            else:
                self._lilt_model, self._tokenizer = self._load_lilt(paths.lilt_dir)

        self._stride = self._probe_stride(self._rec_session)

    def _load_detector(self, det_onnx: Path) -> Any:
        from rapidocr import RapidOCR
        from rapidocr.utils.typings import ModelType, OCRVersion

        # Explicit local Det.model_path prevents RapidOCR from ever touching the network;
        # use_cls=False and use_rec=False ensure RapidOCR's recognizer is never loaded or invoked.
        engine = RapidOCR(
            params={
                "Global.use_det": True,
                "Global.use_cls": False,
                "Global.use_rec": False,
                "Global.log_level": "warning",
                "Det.ocr_version": OCRVersion.PPOCRV6,
                "Det.model_type": ModelType.SMALL,
                "Det.model_path": str(det_onnx),
                "EngineConfig.onnxruntime.intra_op_num_threads": self._threads,
                "EngineConfig.onnxruntime.inter_op_num_threads": 1,
            }
        )
        # Eagerly initialize detector session so startup errors fail fast.
        if hasattr(engine, "_load_det_model"):
            engine._load_det_model()
        return engine

    def _load_recognizer(self, rec_onnx: Path) -> Any:
        import onnxruntime as ort

        options = ort.SessionOptions()
        options.intra_op_num_threads = self._threads
        options.inter_op_num_threads = 1
        options.log_severity_level = 4
        return ort.InferenceSession(str(rec_onnx), options, providers=["CPUExecutionProvider"])

    def _load_lilt(self, lilt_dir: Path) -> tuple[Any, Any]:
        os.environ.setdefault("HF_HUB_OFFLINE", "1")
        os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
        import torch
        from transformers import AutoTokenizer, LiltForTokenClassification

        torch.set_num_threads(self._threads)
        tokenizer = AutoTokenizer.from_pretrained(str(lilt_dir), use_fast=True, local_files_only=True)
        model = LiltForTokenClassification.from_pretrained(str(lilt_dir), local_files_only=True)
        model.eval()
        return model, tokenizer

    @staticmethod
    def _probe_stride(rec_session: Any) -> int:
        probe = rec_session.run(["ids"], {"x": np.ones((1, 1, 32, 64), dtype=np.float32)})[0]
        steps = max(1, int(probe.shape[1]))
        return max(1, 64 // steps)

    def _detect_boxes(self, rgb: np.ndarray) -> list[Any]:
        output = self._detector(rgb, use_det=True, use_cls=False, use_rec=False)
        boxes = getattr(output, "boxes", output)
        if boxes is None:
            return []
        return list(boxes)

    def _recognize_lines(
        self, rgb: np.ndarray, grey: np.ndarray, *, native_width: int | None = None,
    ) -> list[dict[str, Any]]:
        # The default 2000 px cap loses small labels on wide pages and note lines (ADR 0064).
        limit = getattr(self._detector, "max_side_len", None)
        if (native_width or rgb.shape[1]) >= 2800 and limit is not None and limit < 4096:
            try:
                self._detector.max_side_len = 4096
                boxes = self._detect_boxes(rgb)
            finally:
                self._detector.max_side_len = limit
        else:
            boxes = self._detect_boxes(rgb)
        lines = self._recognize_boxes(boxes, grey)
        headers = [line for line in lines if _CREDIT_HEADING.match(line["text"].strip())]
        if headers:
            self._reread_credit_link(lines, rgb, grey, min(headers, key=lambda line: line["box"][0][0]))
        return lines

    def _reread_credit_link(
        self, lines: list[dict[str, Any]], rgb: np.ndarray, grey: np.ndarray, header: dict[str, Any],
    ) -> None:
        """Retry short damaged links directly below the proposed credit heading."""
        left, top = header["box"][0]
        right, bottom = header["box"][2]
        stop = bottom + 1.8 * (bottom - top)
        candidates = []
        for line in lines:
            (x0, y0), _, (x1, y1), _ = line["box"]
            if left <= (x0 + x1) / 2 <= right and bottom < (y0 + y1) / 2 < stop:
                candidates.append(line)
        if len(candidates) > 1:
            return
        if candidates:
            target = candidates[0]
            text = target["text"].strip()
            if len(text) > 4 or CREDIT_ID.fullmatch(text):
                return
            (x0, y0), _, (x1, y1), _ = target["box"]
        else:
            # The detector sometimes misses the entire button. Read only the
            # first cell of an isolated heading, never a fused pair of columns.
            if not _CREDIT_HEADING.fullmatch(header["text"].strip()):
                return
            x0, y0, x1, y1 = left, bottom, right, stop
        x0, y0 = max(0, int(x0)), max(0, int(y0))
        region = np.s_[y0:int(y1), x0:int(x1)]
        bounds = _credit_link_bounds(rgb[region], grey[region])
        if bounds is None:
            return
        x, y, end_x, end_y = bounds
        glyphs = grey[region][y:end_y, x:end_x]
        crop = np.pad(glyphs, 2, constant_values=255)
        h, w = crop.shape
        retry = self._recognize_boxes([[[0, 0], [w, 0], [w, h], [0, h]]], crop)
        if not retry or not CREDIT_ID.fullmatch(retry[0]["text"].strip()):
            return
        if not candidates:
            x0, x1 = x0 + x, x0 + end_x
            middle = y0 + (y + end_y) / 2
            y0, y1 = middle - (bottom - top) / 2, middle + (bottom - top) / 2
            target = {"box": [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]}
            lines.append(target)
        target.update(text=retry[0]["text"].strip(), score=retry[0]["score"])

    def _recognize_boxes(self, boxes: list[Any], grey: np.ndarray) -> list[dict[str, Any]]:
        if not boxes:
            return []

        crops: list[np.ndarray] = []
        quads: list[list[list[float]]] = []
        height, width = grey.shape[:2]
        for box in boxes:
            arr = np.asarray(box, dtype=np.float32)
            x0 = max(0, int(arr[:, 0].min()) - 2)
            y0 = max(0, int(arr[:, 1].min()) - 2)
            x1 = min(width, int(arr[:, 0].max()) + 2)
            y1 = min(height, int(arr[:, 1].max()) + 2)
            if x1 - x0 < 2 or y1 - y0 < 2:
                continue
            crops.append(line_preprocess(grey[y0:y1, x0:x1], stretch=self._stretch))
            quads.append([[float(v) for v in point] for point in arr.tolist()])

        if not crops:
            return []

        recognized: list[dict[str, Any] | None] = [None] * len(crops)
        order = sorted(range(len(crops)), key=lambda idx: crops[idx].shape[1])
        for start in range(0, len(order), REC_BATCH_SIZE):
            batch = order[start : start + REC_BATCH_SIZE]
            ids, conf = self._rec_session.run(["ids", "conf"], {"x": pack_lines([crops[i] for i in batch])})
            for row, idx in enumerate(batch):
                line_width = crops[idx].shape[1]
                used = max(1, line_width // self._stride)
                text = decode_ctc(ids[row], line_width, self._stride, self._chars)
                score = float(np.asarray(conf[row, :used], dtype=np.float32).mean())
                if not math.isfinite(score):
                    score = 0.0
                recognized[idx] = {"text": text, "score": score, "box": quads[idx]}

        return [item for item in recognized if item is not None and item["text"].strip()]

    def _read_note(
        self, grey: np.ndarray, lines: list[dict[str, Any]], source: Image.Image | None,
    ) -> tuple[list[dict[str, Any]], bool]:
        visible = _request_note_lines(grey, lines)
        if not visible or source is None:
            return visible, False
        # Map only complete body lines back to the native viewport, before the 2 px crop margin.
        scale = np.array([grey.shape[1] / source.width, grey.shape[0] / source.height])
        boxes = [np.rint(np.asarray(line["box"]) / scale) for line in visible]
        original = self._recognize_boxes(boxes, np.asarray(source))
        if _note_numbers(original) != _note_numbers(visible):
            return [], True
        return original, False

    def extract_from_image(self, img: Image.Image, screen_id: str) -> dict[str, Any]:
        """Run offline OCRia-nano + LiLT extraction on a single PIL image."""
        started = time.perf_counter()
        rgb_img = img.convert("RGB")
        rgb = np.asarray(rgb_img)
        grey = np.asarray(rgb_img.convert("L"))
        source = note_source(img)

        with self._infer_lock:
            ocr_started = time.perf_counter()
            lines = self._recognize_lines(rgb, grey, native_width=source.width if source is not None else None)
            ocr_ms = round((time.perf_counter() - ocr_started) * 1000)

            words = build_ocr_words(lines, rgb)

            if not words:
                total_ms = round((time.perf_counter() - started) * 1000)
                return build_extraction_result(
                    screen_id,
                    {},
                    {},
                    practice_number=None,
                    practice_source=None,
                    latency_ms=total_ms,
                    ocr_ms=ocr_ms,
                    lilt_ms=0,
                    model_name=self._model_name,
                )

            if not is_bper_ocr_screen(lines, words):
                total_ms = round((time.perf_counter() - started) * 1000)
                return build_extraction_result(
                    screen_id,
                    {},
                    {},
                    practice_number=None,
                    practice_source=None,
                    latency_ms=total_ms,
                    ocr_ms=ocr_ms,
                    lilt_ms=0,
                    model_name=self._model_name,
                    status=NOT_BPER_STATUS,
                )

            practice_number, practice_source = extract_practice_number(words, lines)

            note_started = time.perf_counter()
            visible, conflict = self._read_note(grey, lines, source)
            ocr_ms += round((time.perf_counter() - note_started) * 1000)
            lilt_started = time.perf_counter()
            example = {"image_size": [rgb_img.width, rgb_img.height], "words": words}
            predicted_roles, probabilities = lilt_predict(
                self._lilt_model, self._tokenizer, example, self._roles
            )
            code_review: set[str] = set()
            decoded = decode_fields(example, predicted_roles, probabilities, review=code_review)
            ocr_tips = verify_credit_tips(lines, decoded)
            lilt_ms = round((time.perf_counter() - lilt_started) * 1000)

        confidences = _role_confidences(predicted_roles, probabilities)
        note = "note_della_richiesta"
        note_text = "\n".join(line["text"] for line in visible)
        note_from_ocr = bool(visible) and (
            source is not None or "".join(note_text.split()) != "".join(decoded.get(note, "").split())
        )
        if not visible:
            decoded.pop(note, None)
        elif note_from_ocr:
            # LiLT can miss whole lines of a short note or label text outside the body.
            decoded[note] = note_text
            confidences[note] = min(line["score"] for line in visible)

        total_ms = round((time.perf_counter() - started) * 1000)
        result = build_extraction_result(
            screen_id,
            decoded,
            confidences,
            practice_number=practice_number,
            practice_source=practice_source,
            latency_ms=total_ms,
            ocr_ms=ocr_ms,
            lilt_ms=lilt_ms,
            model_name=self._model_name,
            note_from_ocr=note_from_ocr,
            code_review=code_review,
            ocr_tips=ocr_tips,
        )
        # The application, page and phase the text shows (ADR 0050); the client reads each view only for a frame
        # of that page (ADR 0050).
        result["_screen"] = asdict(identify(lines, _recognition_rules()))
        result["_fidi_view"] = fidi_screen(lines)
        result["_elenco_view"] = elenco_screen(lines)
        if conflict:
            result["_note_digit_conflict"] = True
        return result
