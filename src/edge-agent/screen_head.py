"""Name a whole screen by a trained head over its patch tokens (ADR 0071).

One forward of the frozen DINOv3 on the whole screen gives a token per patch. A small head names each patch: a program
outside the process, or an application and page. The screen shows the process when enough of its patches do; the page
has the greatest summed probability on process patches, which also locate it. What each class names is data in
the artifact, so the head carries its own vocabulary and the code no list of pages.

The desktop uses this reading for automatic capture. Only the nearest-example vote is observational.
"""

from __future__ import annotations

import base64
import binascii
import json
import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from screen_identity import ScreenIdentity

ARTIFACT_NAME = "screen-head.json"
ROW_SHARE = 0.5  # a row or column of patches is in the page's box with this share of the fullest one

Identity = tuple[str | None, str | None]  # application and page; neither for a program outside the process
Box = tuple[float, float, float, float]  # left, top, right, bottom as fractions of the screen


@dataclass(frozen=True)
class Classifier:
    """Layers over tokens centred and divided by one scale, a ReLU between them: one layer is a linear head."""

    centre: np.ndarray
    scale: float
    layers: tuple[tuple[np.ndarray, np.ndarray], ...]  # weight (outputs by inputs) and bias of each

    def probabilities(self, tokens: np.ndarray) -> np.ndarray:
        logits = (np.asarray(tokens, dtype=np.float32) - self.centre) / self.scale
        for index, (weight, bias) in enumerate(self.layers):
            logits = logits @ weight.T + bias
            if index < len(self.layers) - 1:
                logits = np.maximum(logits, 0.0)
        logits -= logits.max(axis=-1, keepdims=True)
        exponent = np.exp(logits)
        return exponent / exponent.sum(axis=-1, keepdims=True)


@dataclass(frozen=True)
class ScreenReading:
    identity: ScreenIdentity  # neither application nor page for a screen outside the process
    share: float  # of the screen's patches, those that name the process
    box: Box | None  # where the page is; None for a screen outside the process


@dataclass(frozen=True)
class ScreenHead:
    """Per patch a class, what each class names (the first: a program outside the process), and the share of
    patches a screen of the process needs."""

    classifier: Classifier
    identities: tuple[Identity, ...]
    min_share: float

    def read(self, patches: np.ndarray, grid: tuple[int, int]) -> ScreenReading:
        """What the screen shows from its patch tokens, rows by columns in reading order."""
        probabilities = self.classifier.probabilities(patches)
        on_page = probabilities.argmax(axis=1) != 0
        share = float(on_page.mean())
        if share < self.min_share:
            return ScreenReading(ScreenIdentity(), share, None)
        winner = 1 + int(probabilities[on_page, 1:].sum(axis=0).argmax())
        application, page = self.identities[winner]
        return ScreenReading(ScreenIdentity(application, page), share, _box(on_page.reshape(grid)))


def _box(mask: np.ndarray) -> Box:
    """The rectangle of the rows and columns that hold at least ROW_SHARE of the fullest one's patches."""
    rows, columns = mask.sum(axis=1), mask.sum(axis=0)
    in_rows = np.flatnonzero(rows >= ROW_SHARE * rows.max())
    in_columns = np.flatnonzero(columns >= ROW_SHARE * columns.max())
    return (float(in_columns[0] / mask.shape[1]), float(in_rows[0] / mask.shape[0]),
            float((in_columns[-1] + 1) / mask.shape[1]), float((in_rows[-1] + 1) / mask.shape[0]))


# ============================================================
# The artifact
# ============================================================

def _pack(values: np.ndarray) -> dict[str, Any]:
    raw = np.ascontiguousarray(values, dtype=np.float32)
    return {"shape": list(raw.shape), "float32": base64.b64encode(raw.tobytes()).decode("ascii")}


def _unpack(packed: Mapping[str, Any]) -> np.ndarray:
    raw = np.frombuffer(base64.b64decode(packed["float32"], validate=True), dtype=np.float32)
    values = raw.reshape(packed["shape"])
    if not np.isfinite(values).all():
        raise ValueError("a value that is not finite")
    return values


def write_head(path: Path, head: ScreenHead, geometry: Mapping[str, Any], provenance: Mapping[str, Any]) -> None:
    classifier = head.classifier
    path.write_text(json.dumps({
        "geometry": dict(geometry),
        "identities": [list(identity) for identity in head.identities],
        "min_share": head.min_share,
        "scale": classifier.scale,
        "centre": _pack(classifier.centre),
        "layers": [{"weight": _pack(weight), "bias": _pack(bias)} for weight, bias in classifier.layers],
        "provenance": dict(provenance),
    }), encoding="utf-8")


def _identities(values: Sequence[Any]) -> tuple[Identity, ...]:
    identities: list[Identity] = []
    for value in values:
        if (not isinstance(value, list) or len(value) != 2
                or any(part is not None and (type(part) is not str or not part) for part in value)):
            raise ValueError("an identity is not an application and a page")
        application, page = value
        if page is not None and application is None:
            raise ValueError("a class names a page without its application")
        identities.append((application, page))
    if not identities or identities[0] != (None, None) or (None, None) in identities[1:]:
        raise ValueError("the first class, and only it, is a program outside the process")
    if len(set(identities)) != len(identities):
        raise ValueError("two classes name the same screen")
    return tuple(identities)


def read_head(path: Path, geometry: Mapping[str, Any]) -> ScreenHead:
    """Read a head, refusing a missing or damaged file and one trained on another backbone or width."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if data["geometry"] != dict(geometry):
            raise ValueError("trained on another geometry (backbone, revision or width)")
        identities = _identities(data["identities"])
        min_share, scale = float(data["min_share"]), float(data["scale"])
        if not 0.0 < min_share < 1.0 or not math.isfinite(scale) or scale <= 0.0:
            raise ValueError("share or scale out of range")
        centre = _unpack(data["centre"])
        layers = tuple((_unpack(layer["weight"]), _unpack(layer["bias"])) for layer in data["layers"])
        if centre.ndim != 1:
            raise ValueError("the centre is not one token")
        width = centre.shape[0]
        for weight, bias in layers:
            if weight.ndim != 2 or weight.shape[1] != width or bias.shape != (weight.shape[0],):
                raise ValueError("layers that do not follow one another")
            width = weight.shape[0]
        if not layers or width != len(identities):
            raise ValueError("not one output per class")
        return ScreenHead(Classifier(centre, scale, layers), identities, min_share)
    except (OSError, KeyError, TypeError, ValueError, binascii.Error) as exc:
        raise ValueError(f"Screen head not valid in {path}: {exc}") from exc
