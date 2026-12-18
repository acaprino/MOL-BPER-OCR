"""Fit an opt-in small-window readout on the frozen PEF head's process patches."""
from __future__ import annotations

import argparse
from dataclasses import replace
from pathlib import Path

import numpy as np

from tools.capture_gate import CORPUS, ROOT, digest
from tools.train_pef_patch import verify_split
from tools.train_screen_head import CLASSES, IDENTITIES, Tokens, corpus_rows, read_tokens
from dinov3_router import screen_geometry
from screen_head import CompactReadout, ScreenHead, compact_box, read_head, write_head

BASE = ROOT / "models/pef-beta/compact/screen-head-patch.json"
TARGETS = ("elenco_pratiche", "gestione_fidi")
RIDGE = 0.1
MIN_SCORE = 0.55


def fit_readout(head: ScreenHead, training: Tokens) -> CompactReadout:
    """Regress one indicator per target. Include off-catalogue and obstructed screens as negatives."""
    if head.compact is not None or head.identities != IDENTITIES:
        raise ValueError("Expected the original PEF patch classifier")
    if any(row["split"] != "addestramento" for row in training.rows):
        raise ValueError("Use only addestramento tokens")
    vectors, labels = [], []
    for i, row in enumerate(training.rows):
        patches, grid = training.of(i)
        reading = head.read(patches, grid)
        if reading.box is None or not compact_box(reading.box):
            continue
        mask = head.classifier.probabilities(patches).argmax(axis=1) != 0
        vectors.append(patches[mask].mean(axis=0, dtype=np.float32))
        labels.append(row["label"])
    if not set(TARGETS) <= set(labels) or not set(labels).difference(TARGETS):
        raise ValueError("Missing compact positive or negative examples")
    x = np.asarray(vectors, dtype=np.float64)
    y = np.array([[label == target for target in TARGETS] for label in labels], dtype=np.float64)
    mean = x.mean(axis=0)
    x -= mean
    # Scale the ridge penalty with the mean squared length of a centred token.
    penalty = RIDGE * np.square(x).sum() / len(x)
    weights = np.linalg.solve(x.T @ x + penalty * np.eye(x.shape[1]), x.T @ (y - y.mean(axis=0)))
    bias = y.mean(axis=0) - mean @ weights
    indices = tuple(CLASSES.index(label) for label in TARGETS)
    return CompactReadout(indices, weights.T.astype(np.float32), bias.astype(np.float32), MIN_SCORE)


def train(embeddings: Path, out: Path) -> None:
    if out.exists():
        raise ValueError("Use a new candidate path")
    rows = corpus_rows(CORPUS)
    tokens = read_tokens(embeddings / "addestramento.npz", rows)
    verify_split(rows, tokens.rows, "addestramento")
    head = read_head(BASE, screen_geometry())
    candidate = replace(head, compact=fit_readout(head, tokens))
    out.parent.mkdir(parents=True, exist_ok=True)
    write_head(out, candidate, screen_geometry(), dict(base_sha256=digest(BASE), ridge=RIDGE,
                                                       examples_sha256=digest(CORPUS / "examples.jsonl")))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--embeddings", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    train(args.embeddings, args.out)
