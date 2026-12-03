"""The desktop router must use the promoted offline model."""

from collections.abc import Iterator
from pathlib import Path
from typing import Any
from unittest.mock import Mock

import pytest
from PIL import Image, ImageDraw

import app_paths
import bootstrap
import offline_extraction
from dinov3_router import WEIGHTS_NAME, DINOv3PageClassifier
from llm_router import MLPageRouter
from tools.dino_router_benchmark import Example, route_metrics, routing_examples
from tools.emulator_hd_corpus import HD_ROOT, read_hd_corpus

ARCHIVE = Path(HD_ROOT) / "archive"


def test_preflight_names_the_missing_dinov3_weights(
    qapp: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    from PyQt6.QtWidgets import QMessageBox

    monkeypatch.delenv("EDGE_AGENT_SMOKE", raising=False)
    config = tmp_path / "config.ini"
    config.write_text("[agent]\nrouter = ml\n", encoding="utf-8")
    monkeypatch.setattr(app_paths, "config_ini", lambda: config)
    monkeypatch.setattr(app_paths, "env_file", lambda: tmp_path / ".env")
    monkeypatch.setattr(app_paths, "models_dir", lambda: tmp_path / "models")
    monkeypatch.setattr(offline_extraction, "validate_offline_models", Mock())
    critical = Mock()
    monkeypatch.setattr(QMessageBox, "critical", critical)

    assert bootstrap.run_preflight() is None
    assert "DINOv3" in critical.call_args.args[2]


@pytest.fixture(scope="module")
def router() -> Iterator[MLPageRouter]:
    torch = pytest.importorskip("torch")
    if not (app_paths.models_dir() / "dinov3" / WEIGHTS_NAME).is_file():
        pytest.skip("Prepare the local DINOv3 weights with tools/bundle_dinov3.py before running Modal tests")
    previous_threads = torch.get_num_threads()
    torch.set_num_threads(2)
    try:
        result = MLPageRouter(app_paths.templates_dir())
        assert isinstance(result.classifier, DINOv3PageClassifier)
        yield result
    finally:
        torch.set_num_threads(previous_threads)


@pytest.fixture(scope="module")
def evaluation() -> list[Example]:
    if not (ARCHIVE / "corpus.json").is_file():
        pytest.skip("The versioned HD corpus is mounted by tools/modal_tests.py")
    return [row for row in routing_examples(read_hd_corpus(ARCHIVE)) if row.split == "test"]


def _read(row: Example) -> Image.Image:
    with Image.open(ARCHIVE / row.file) as source:
        assert source.size == row.size
        return source.convert("RGB")


@pytest.mark.slow
def test_desktop_router_preserves_the_promoted_head_on_held_out_emulator_pages(
    router: MLPageRouter, evaluation: list[Example],
) -> None:
    predictions: list[str | None] = []
    for row in evaluation:
        result = router.route(_read(row))
        predictions.append(result.page_type.split()[-1] if result.page_type else None)
    metrics = route_metrics([row.label for row in evaluation], predictions)
    assert metrics["correct_page"] >= 131, metrics
    assert metrics["false_accepts"] == 0, metrics


@pytest.mark.slow
def test_desktop_router_rejects_an_empty_monitor(router: MLPageRouter) -> None:
    assert router.route(Image.new("RGB", (1920, 1080), (32, 34, 38))).page_type is None


@pytest.mark.slow
def test_router_locates_a_nested_emulator_window(router: MLPageRouter, evaluation: list[Example]) -> None:
    window = _read(next(row for row in evaluation if row.label == "4"))
    desktop = Image.new("RGB", (2560, 1440), (25, 68, 127))
    ImageDraw.Draw(desktop).rectangle((15, 20, 522, 800), fill=(240, 240, 248))
    rect = (550, 170, 550 + window.width, 170 + window.height)
    desktop.paste(window, rect[:2])

    result = router.locate_window(desktop, within_os_window=True)

    assert result.page == "screen 4", result
    assert result.rect is not None, result
    assert all(abs(got - want) <= 35 for got, want in zip(result.rect, rect, strict=True)), result


@pytest.mark.slow
def test_worker_keeps_a_clipped_emulator_window_out_of_extraction(
    router: MLPageRouter, evaluation: list[Example],
) -> None:
    from test_screen_monitor import _sight, dragged_past_the_left_edge

    row = next(item for item in evaluation if item.label == "4")
    sighting = _sight(router, "screen 4", dragged_past_the_left_edge(_read(row)))

    assert sighting.recognized == sighting.expected, sighting
    assert sighting.acquired == []
