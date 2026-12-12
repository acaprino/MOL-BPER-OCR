"""Labels and scoring for the BPER PEF routing experiment on Modal."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from math import inf, nextafter
from pathlib import Path
from typing import Any

from tools.content_labels import DROPPED, apply_labels, read_labels
from tools.emulator_hd_corpus import HD_MARKER, HDScreen

PAGES = tuple(str(step) for step in range(1, 10))
REJECTS = ("altro-bper",)
EMULATOR_LABELS = {
    "elenco-base": "1",
    "elenco-esteso": "2",
    "elenco-tip-b": "3",
    "soggetti-8col": "4",
    "soggetti-10col": "4",
    "fidi-base": "5",
    "fidi-tip-6": "6",
    "fidi-tip-7": "7",
    "fidi-tip-8": "8",
    "note-richiesta": "9",
    "note-distractor-istruttoria": "altro-bper",
}
SPLIT_OF_ROLE = {"addestramento": "train", "controllo": "calibration", "test": "test"}


@dataclass(frozen=True)
class Example:
    file: str
    label: str
    split: str
    group: str
    size: tuple[int, int]


def emulator_label(kind: str) -> str | None:
    return EMULATOR_LABELS.get(kind)


def routing_examples(screens: list[HDScreen], labels: Path | None = None) -> list[Example]:
    """Use only the emulator states explicitly labeled for the PEF router. With ``labels``, the corpus's
    tools/content_labels.py manifest, a row-labelled Fidi tooltip takes its content label; a field-less one is left
    out."""
    content = {} if labels is None else apply_labels(
        ((shot.file, shot.sha256, shot.kind, emulator_label(shot.kind)) for shot in screens),
        read_labels(labels, HD_MARKER))
    examples = [
        Example(shot.file, content.get(shot.file, label), SPLIT_OF_ROLE[shot.role], shot.practice, shot.size)
        for shot in screens
        if (label := emulator_label(shot.kind)) is not None and content.get(shot.file) != DROPPED
    ]
    for split in SPLIT_OF_ROLE.values():
        missing = set(PAGES + REJECTS) - {row.label for row in examples if row.split == split}
        if missing:
            raise ValueError(f"{split} missing emulator states: {sorted(missing)}")
    return examples


def route_metrics(truth: list[str], predicted: list[str | None]) -> dict[str, Any]:
    by_label: dict[str, Counter[str]] = {}
    for want, got in zip(truth, predicted, strict=True):
        by_label.setdefault(want, Counter())[got or "reject"] += 1
    return {
        "target_frames": sum(label in PAGES for label in truth),
        "negative_frames": sum(label in REJECTS for label in truth),
        "correct_page": sum(counts[label] for label, counts in by_label.items() if label in PAGES),
        "false_rejects": sum(counts["reject"] for label, counts in by_label.items() if label in PAGES),
        "false_accepts": sum(counts.total() - counts["reject"] for label, counts in by_label.items() if label in REJECTS),
        "by_label": {label: {"frames": counts.total(), "predictions": dict(counts)}
                     for label, counts in sorted(by_label.items())},
    }


def calibrate(truth: list[str], margins: list[float]) -> float:
    """Minimize balanced presence errors, preferring fewer false accepts on ties."""
    pairs = [(want in PAGES, score) for want, score in zip(truth, margins, strict=True)]
    positives = sum(present for present, _ in pairs)
    negatives = len(pairs) - positives
    if not positives or not negatives:
        raise ValueError("Presence calibration needs both target views and negative frames")

    def errors(threshold: float) -> tuple[int, int]:
        false_rejects = sum(present and score < threshold for present, score in pairs)
        false_accepts = sum(not present and score >= threshold for present, score in pairs)
        return false_rejects * negatives + false_accepts * positives, false_accepts

    candidates = sorted(set(margins) | {nextafter(max(margins), inf)})
    return min(candidates, key=errors)
