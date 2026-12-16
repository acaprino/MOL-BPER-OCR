"""Name a whole screen by the examples it most resembles (ADR 0067).

The examples are data: one embedding of a whole screenshot each, with the application and page it shows, or neither for
a program outside the process. Adding an application means adding examples of its screens, not code or training.
"""

from __future__ import annotations

import base64
import binascii
import json
import zlib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from screen_identity import ScreenIdentity

ARTIFACT_NAME = "screen-references.json"
NEIGHBOURS = 5  # measured with five (ADR 0067)

Identity = tuple[str | None, str | None]  # application and page; neither for a program outside the process


@dataclass(frozen=True)
class ScreenMatch:
    identity: ScreenIdentity
    similarity: float  # cosine to the nearest example
    votes: int  # how many of the nearest examples show that identity


class ScreenReferences:
    """Examples of whole screens and the nearest-example answer over them."""

    def __init__(
        self, embeddings: np.ndarray, identities: Sequence[Identity], geometry: Mapping[str, Any],
    ) -> None:
        raw = np.asarray(embeddings, dtype=np.float32)
        if raw.ndim != 2 or not len(raw) or raw.shape[1] < 1 or len(identities) != len(raw):
            raise ValueError("Screen references need one identity for each example embedding")
        if not np.isfinite(raw).all():
            raise ValueError("Screen references hold an embedding that is not finite")
        for application, page in identities:
            if page is not None and application is None:
                raise ValueError("A screen reference names a page without its application")
        self.embeddings = raw
        self.identities: tuple[Identity, ...] = tuple((application, page) for application, page in identities)
        self.geometry = dict(geometry)
        self._labels = sorted(set(self.identities), key=lambda identity: (identity[0] or "", identity[1] or ""))
        self._label_of = np.array([self._labels.index(identity) for identity in self.identities])
        self._centre = raw.mean(axis=0)
        self._unit = _unit(raw - self._centre)

    def match(self, embedding: Any) -> ScreenMatch:
        """The identity most of the nearest examples show; an even vote goes to the closer examples."""
        vector = np.asarray(embedding, dtype=np.float32).reshape(-1)
        if vector.shape[0] != self.embeddings.shape[1]:
            raise ValueError("The screen embedding has another dimension than the references")
        similarity = self._unit @ _unit(vector - self._centre)
        nearest = np.argsort(-similarity)[:NEIGHBOURS]
        votes = np.bincount(self._label_of[nearest], minlength=len(self._labels))
        weight = np.bincount(self._label_of[nearest], weights=similarity[nearest], minlength=len(self._labels))
        winner = max(range(len(self._labels)), key=lambda label: (votes[label], weight[label]))
        application, page = self._labels[winner]
        return ScreenMatch(ScreenIdentity(application, page), float(similarity[nearest[0]]), int(votes[winner]))


def _unit(vectors: np.ndarray) -> np.ndarray:
    return vectors / np.maximum(np.linalg.norm(vectors, axis=-1, keepdims=True), 1e-12)


def write_references(path: Path, references: ScreenReferences) -> None:
    labels = references._labels
    payload = zlib.compress(references.embeddings.astype(np.float16).tobytes(), level=9)
    path.write_text(json.dumps({
        "geometry": references.geometry,
        "dimension": int(references.embeddings.shape[1]),
        "labels": [list(label) for label in labels],
        "examples": [labels.index(identity) for identity in references.identities],
        "embeddings": base64.b64encode(payload).decode("ascii"),
    }), encoding="utf-8")


def read_references(path: Path, geometry: Mapping[str, Any]) -> ScreenReferences:
    """Read the examples, refusing a damaged file and one embedded by another backbone or at another width."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if data["geometry"] != dict(geometry):
            raise ValueError("embedded with another geometry (backbone, revision or width)")
        dimension, examples = data["dimension"], data["examples"]
        labels = [(label[0], label[1]) for label in data["labels"] if len(label) == 2]
        if type(dimension) is not int or dimension < 1 or len(labels) != len(data["labels"]):
            raise ValueError("dimension or labels malformed")
        if any(type(index) is not int or not 0 <= index < len(labels) for index in examples):
            raise ValueError("an example names an unknown label")
        raw = np.frombuffer(zlib.decompress(base64.b64decode(data["embeddings"], validate=True)), dtype=np.float16)
        if raw.size != len(examples) * dimension:
            raise ValueError("the embeddings do not match the examples")
        return ScreenReferences(raw.reshape(len(examples), dimension), [labels[index] for index in examples], geometry)
    except (OSError, KeyError, TypeError, IndexError, ValueError, binascii.Error, zlib.error) as exc:
        raise ValueError(f"Screen references not valid in {path}: {exc}") from exc
