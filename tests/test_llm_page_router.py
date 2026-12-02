"""Page decision validation from the shipped catalog and disabled remote route contract."""

from collections.abc import Callable
from unittest.mock import Mock

import pytest
from PIL import Image

import app_paths
import llm_router
from llm_router import LLMPageRouter, REMOTE_DISABLED_REASON, RouterResult


CATALOG = app_paths.templates_dir() / "prompts.json"
SEARCH = "Risultato ricerca"
NOTES = "Note da Richiesta"
GUARANTEE = "Gestione Fidi e Garanzie - Tooltip Descrizione Garanzie"
CONSAP = f"{GUARANTEE} (riga 1)"
MORTGAGE = f"{GUARANTEE} (riga 2)"
OTHER = "Altro / Non riconosciuto"


@pytest.fixture
def route_reply() -> Callable[..., RouterResult]:
    router = LLMPageRouter(CATALOG, api_key="")

    def decide(page: str, confidence: object = 0.95, evidence: object = None) -> RouterResult:
        response: dict[str, object] = {"page_type": page, "confidence": confidence, "reason": "Riscontro visivo"}
        if evidence is not None:
            response["evidence"] = evidence
        return router._read_decision(response)

    return decide


@pytest.mark.parametrize("confidence", [0.59, 95, "NaN", True])
def test_unusable_confidence_abstains(route_reply: Callable[..., RouterResult], confidence: object) -> None:
    assert route_reply(SEARCH, confidence).page_type == OTHER


def test_confidence_floor_is_inclusive(route_reply: Callable[..., RouterResult]) -> None:
    assert route_reply(SEARCH, 0.60).page_type == SEARCH


def test_uncatalogued_label_is_an_abstention(route_reply: Callable[..., RouterResult]) -> None:
    assert route_reply("Gestione Documentale").page_type == OTHER


@pytest.mark.parametrize("heading", ["Gestione Documentale", "Nota all'istruttoria", "Note da Richiesta", None])
def test_notes_requires_its_content_heading(route_reply: Callable[..., RouterResult], heading: str | None) -> None:
    # The tab named "Note da Richiesta" is also visible beside the active istruttoria tab.
    assert route_reply(NOTES, evidence=heading).page_type == OTHER


def test_collapsed_notes_heading_suffices(route_reply: Callable[..., RouterResult]) -> None:
    assert route_reply(NOTES, evidence="Nota della richiesta").page_type == NOTES


@pytest.mark.parametrize("page, text", [
    (CONSAP, "55-IPOTECA DI PRIMO GRADO"),  # The curated tooltip-3a has a mortgage in row 1.
    (MORTGAGE, "457-IMP. FID. F.DO 1 CASA DR SOSTEGNI BIS"),
    (MORTGAGE, None),
])
def test_guarantee_row_alone_cannot_decide(route_reply: Callable[..., RouterResult], page: str, text: str | None) -> None:
    assert route_reply(page, evidence=text).page_type == OTHER


@pytest.mark.parametrize("page, text", [
    (CONSAP, "457 - IMP. FID. F.DO 1 CASA DR SOSTEGNI BIS"),
    (MORTGAGE, "55–Ipoteca di primo grado"),
])
def test_guarantee_accepts_its_visible_tooltip(route_reply: Callable[..., RouterResult], page: str, text: str) -> None:
    assert route_reply(page, evidence=text).page_type == page


def test_remote_router_is_disabled_and_never_calls_provider(monkeypatch: pytest.MonkeyPatch) -> None:
    sdk = Mock(side_effect=AssertionError("remote provider must never be instantiated offline"))
    monkeypatch.setattr(llm_router, "OpenAI", sdk)

    result = LLMPageRouter(CATALOG, api_key="sk-any").route(Image.new("RGB", (80, 60)))

    assert sdk.call_count == 0
    assert result.page_type is None
    assert result.confidence == 0.0
    assert result.reason == REMOTE_DISABLED_REASON
