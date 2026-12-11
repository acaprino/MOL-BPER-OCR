"""Screen latency: how long one screen took, not the sum of its VLM calls.

The retry areas are read in parallel, so adding up the calls overstates the
time an operator waited. The fake VLM reports a fixed per-call latency and
waits that long, as a provider call would; nothing else is faked.
"""

import time
from typing import Any, Dict, Optional

import pytest
from PIL import Image

from conftest import install_fake_vlm
from extraction.config import AREA_TO_FIELDS, MAX_CALLS_PER_SCREEN
from extraction.fields import FIELD_KEYS
from extraction.pipeline import ExtractionPipeline

CALL_SECONDS = 0.2
CALL_MS = int(CALL_SECONDS * 1000)


def _all_areas_weak(kwargs: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Every call answers in CALL_SECONDS; the main pass leaves every retry area weak."""
    time.sleep(CALL_SECONDS)
    fields: Dict[str, Any] = {}
    if kwargs["attempt"] == "CONTENT_MAIN":
        fields = {key: {"value": None, "confidence": 0.0, "section": None} for key in FIELD_KEYS}
    return {"fields": fields, "soggetti": [], "fidi": [], "garanzie": [],
            "_meta": {"latency_ms": CALL_MS}}


@pytest.fixture
def screen_meta(monkeypatch: pytest.MonkeyPatch) -> Dict[str, Any]:
    install_fake_vlm(monkeypatch, lambda kwargs: None, responder=_all_areas_weak)
    pipeline = ExtractionPipeline(None, None, "test-model", "test-model")
    result = pipeline.extract_from_image(Image.new("RGB", (400, 300), "white"), "Note da Richiesta")
    return result["_meta_agg"]


def test_screen_latency_is_wall_clock_when_retries_run_in_parallel(screen_meta: Dict[str, Any]) -> None:
    retries = min(len(AREA_TO_FIELDS), MAX_CALLS_PER_SCREEN - 2)
    assert retries > 1, "the parallel retries are what separates wall clock from the call sum"
    sequential_ms = (2 + 1) * CALL_MS  # anchor, main, then the retries side by side

    assert sequential_ms <= screen_meta["latency_ms"] < (2 + retries) * CALL_MS


def test_call_latency_sum_is_reported_separately(screen_meta: Dict[str, Any]) -> None:
    assert screen_meta["call_latency_sum_ms"] == screen_meta["calls"] * CALL_MS
