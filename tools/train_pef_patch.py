"""Fit only PEF patch classifiers on cached frozen DINOv3 tokens. Never install a head.

Use tools.train_screen_head embed first. Compare fixed seeds on the validation
monitors after framing. Held-out images are evaluated separately by capture_gate.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
from typing import Any

import numpy as np

from tools.capture_gate import CORPUS, INSTALLED, digest, observe, records, sample, summary
from tools.train_screen_head import (
    EXTRANEOUS, PATCH_HIDDEN, SPLITS, Tokens, corpus_rows, fit_classifier, patch_head,
    read_tokens, save_head, training_patches, tune_threshold,
)
from dinov3_router import screen_geometry
from screen_head import ScreenHead, read_head

Row = dict[str, Any]
SEEDS = (0, 1, 2)


def verify_split(rows: list[Row], embedded: list[Row], split: str) -> None:
    expected = [r["id"] for r in rows if r["split"] == split]
    if split not in SPLITS[:2] or not expected or [r["id"] for r in embedded] != expected:
        raise ValueError(f"{split}: missing, reordered or out-of-split tokens")


def ranking(report: Row) -> tuple[int, int, int, int]:
    """Prioritize paired regressions, unsafe outputs and mandatory coverage."""
    misses = report["counts"]["total"]["candidate"].get("result_miss", 0)
    return len(report["regressions"]), len(report["unsafe"]), len(report["required_misses"]), misses


def fit_one(features: np.ndarray, labels: np.ndarray, validation: Tokens, seed: int) -> ScreenHead:
    classifier = fit_classifier(features, labels, epochs=12, hidden=PATCH_HIDDEN, seed=seed)
    opened = patch_head(classifier, 0.0)
    shares = np.array([opened.read(*validation.of(i)).share for i in range(len(validation.rows))])
    outside = np.array([r["label"] == EXTRANEOUS for r in validation.rows])
    return patch_head(classifier, tune_threshold(shares[~outside], shares[outside]))


def compare(validation: Tokens, heads: dict[int, ScreenHead]) -> dict[int, Row]:
    folder, rows = records("validation", None)
    verify_split(rows, validation.rows, SPLITS[1])
    deployed = read_head(INSTALLED, screen_geometry())

    def pair(i: int) -> dict[int, Row]:
        image, window, page, meta = sample(folder, rows[i], "monitor")
        tokens = validation.of(i)

        def evaluate(head: ScreenHead) -> Row:
            return observe(image, head.read(*tokens), meta["expected"], page, window,
                           meta["monitor"], meta["clipped"])

        reference = evaluate(deployed)
        return {seed: dict(**meta, installed=reference, candidate=evaluate(head)) for seed, head in heads.items()}

    runs: dict[int, list[Row]] = {seed: [] for seed in heads}
    with ThreadPoolExecutor(max_workers=3) as pool:
        for i, batch in enumerate(pool.map(pair, range(len(rows)))):
            for seed, result in batch.items():
                runs[seed].append(result)
            if i % 100 == 0:
                print("Validation", i + 1, "/", len(rows), flush=True)
    return {seed: summary(data) | {"rows": data} for seed, data in runs.items()}


def train(embeddings: Path, out: Path) -> None:
    if out.exists() and any(out.iterdir()):
        raise ValueError("Choose an empty candidate directory")
    rows = corpus_rows(CORPUS)
    fit, val = (read_tokens(embeddings / (s + ".npz"), rows) for s in SPLITS[:2])
    for split, tokens in zip(SPLITS[:2], (fit, val), strict=True):
        verify_split(rows, tokens.rows, split)
    features, labels = training_patches(fit)
    info = dict(examples_sha256=digest(CORPUS / "examples.jsonl"), train=len(fit.rows), validation=len(val.rows),
                epochs=12, hidden=PATCH_HIDDEN, sampling_seed=0, patch_counts=np.bincount(labels).tolist())
    out.mkdir(parents=True, exist_ok=True)
    heads = {}
    for seed in SEEDS:
        head = fit_one(features, labels, val, seed)
        print("Seed", seed, "threshold", head.min_share, flush=True)
        path = out / f"patch-{seed}.json"
        save_head(path, head, screen_geometry(), dict(info, seed=seed))
        heads[seed] = read_head(path, screen_geometry())
    reports = compare(val, heads)
    # A tie is resolved by seed order. Selection is never a promotion decision.
    choice = min(SEEDS, key=lambda seed: ranking(reports[seed]))
    path = out / "screen-head-patch.json"
    path.write_bytes((out / f"patch-{choice}.json").read_bytes())
    for seed, run in reports.items():
        (out / f"rows-{seed}.json").write_text(json.dumps(run.pop("rows")), encoding="utf-8")
        run.update(threshold=heads[seed].min_share, rank=ranking(run), sha256=digest(out / f"patch-{seed}.json"))
        print("Validation", seed, run["rank"], flush=True)
    result = dict(training=info, installed=digest(INSTALLED), selected_seed=choice, sha256=digest(path),
                  validation=reports)
    (out / "validation.json").write_text(json.dumps(result, indent=2)+"\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--embeddings", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    train(args.embeddings, args.out)
