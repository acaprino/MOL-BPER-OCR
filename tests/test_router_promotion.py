"""A measured head reaches the desktop router as it was measured (ADR 0050)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import pytest

import app_paths
from dinov3_router import ARTIFACT_NAME, read_router_artifact
from tools.shape_candidate import promoted_artifact

SHAPES_TRAIN = {"source": "bper-emulator-window-shapes-train", "version": 1}
HD = {"source": "bper-emulator-native-hd", "version": 1}


@pytest.fixture
def shipped() -> dict[str, Any]:
    return json.loads((app_paths.templates_dir() / ARTIFACT_NAME).read_text(encoding="utf-8"))


def _head(shipped: dict[str, Any], **changes: Any) -> bytes:
    """A head as tools/modal_train_shape_router.py freezes it."""
    head = {
        "input": "squash-448", "centre": [0.5] * 384, "weight": [[0.25] * 384] * 10, "bias": [0.125] * 10,
        "labels": shipped["labels"], "threshold": 0.0, "rule": "split", "seed": 7, "torch": "2.12.0+cu130",
        "train_corpus": SHAPES_TRAIN, "selection_corpus": {"source": "bper-emulator-window-shapes", "version": 2},
    }
    return json.dumps({**head, **changes}).encode("utf-8")


def _promote(shipped: dict[str, Any], head: bytes) -> dict[str, Any]:
    return promoted_artifact(shipped, head, hashlib.sha256(head).hexdigest())


def test_a_promoted_head_is_read_by_the_desktop_router_at_its_input_side(
    shipped: dict[str, Any], tmp_path: Path,
) -> None:
    path = tmp_path / ARTIFACT_NAME
    path.write_text(json.dumps(_promote(shipped, _head(shipped))), encoding="utf-8")

    assert read_router_artifact(path)["side"] == 448


def test_a_promoted_head_replaces_only_the_linear_head(shipped: dict[str, Any]) -> None:
    head = _head(shipped, threshold=0.25)

    promoted = _promote(shipped, head)

    measured = json.loads(head)
    assert [promoted[key] for key in ("centre", "weight", "bias")] == [measured[key] for key in ("centre", "weight", "bias")]
    assert promoted["thresholds"] == {"linear": 0.25}
    kept = ("backbone", "backbone_revision", "labels", "mean", "std", "patch_detector", "patch_grids")
    assert {key: promoted[key] for key in kept} == {key: shipped[key] for key in kept}


def test_a_promoted_head_names_its_training_corpus_and_the_origin_of_the_spatial_references(
    shipped: dict[str, Any],
) -> None:
    first = {**{key: value for key, value in shipped.items() if key != "spatial_dataset"}, "dataset": HD}
    once = _promote(first, _head(shipped))

    twice = _promote(once, _head(shipped))

    assert (twice["dataset"], twice["spatial_dataset"]) == (SHAPES_TRAIN, HD)


def test_promotion_refuses_a_head_other_than_the_one_measured(shipped: dict[str, Any]) -> None:
    head = _head(shipped)

    with pytest.raises(ValueError, match="sha256"):
        promoted_artifact(shipped, head, hashlib.sha256(head + b" ").hexdigest())


@pytest.mark.parametrize("changes", [
    {"input": "letterbox-224"},
    {"labels": ["1", "2"]},
    {"train_corpus": {"source": "bper-video-frames", "version": 1}},
    {"weight": [[0.25] * 384] * 9},
], ids=["input", "labels", "corpus", "weight-shape"])
def test_promotion_refuses_a_head_the_desktop_router_cannot_run(
    shipped: dict[str, Any], changes: dict[str, Any],
) -> None:
    with pytest.raises(ValueError, match="cannot run"):
        _promote(shipped, _head(shipped, **changes))
