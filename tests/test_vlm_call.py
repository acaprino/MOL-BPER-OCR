"""Tests for extraction/vlm_client.call_vlm: how each model family is asked and read.

The provider SDK is the network boundary, so it is the only thing faked: the
fake returns one canned reply and records how it was asked. Everything between
the pipeline and that boundary (message layout, output strategy, parsing,
_meta) is the real code.
"""

from typing import Any, Dict, List, Optional

import httpx
import openai
import pytest
from google.genai import errors as genai_errors
from langchain_core.messages import AIMessage, SystemMessage

import extraction.vlm_client as vlm_client
from extraction.schemas import ExtractionResponse
from extraction.vlm_client import call_vlm, call_vlm_with_retry

NDG_REPLY = '{"fields": {"ndg": {"value": "26871394", "confidence": 0.97}}}'


class FakeProviderModel:
    """Stands in for the provider SDK: one canned reply, records how it was asked."""

    def __init__(self, reply_text: str, input_tokens: int = 1000, output_tokens: int = 500) -> None:
        self.reply = AIMessage(
            content=reply_text,
            usage_metadata={
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
                "total_tokens": input_tokens + output_tokens,
            },
        )
        self.bound: Dict[str, Any] = {}
        self.structured_method: Optional[str] = "not used"
        self.messages: List[Any] = []

    def bind(self, **kwargs: Any) -> "FakeProviderModel":
        self.bound = kwargs
        return self

    def invoke(self, messages: List[Any]) -> AIMessage:
        self.messages = messages
        return self.reply

    def with_structured_output(self, schema: Any, include_raw: bool = False, method: Optional[str] = None) -> Any:
        self.structured_method = method
        fake = self

        class _Structured:
            def invoke(self, messages: List[Any]) -> Dict[str, Any]:
                fake.messages = messages
                return {
                    "parsed": schema.model_validate_json(fake.reply.content),
                    "raw": fake.reply,
                    "parsing_error": None,
                }

        return _Structured()


def _call(fake: FakeProviderModel, model: str) -> Dict[str, Any]:
    return call_vlm(
        chat_model=fake,
        image_bytes=b"\x89PNG fake",
        prompt="Leggi la schermata.",
        screen_id="screen 1",
        attempt="CONTENT_MAIN",
        model=model,
        schema=ExtractionResponse,
    )


def test_gemini_3_reply_is_read_from_fenced_free_form_json() -> None:
    fake = FakeProviderModel("```json\n" + NDG_REPLY + "\n```\nfine risposta")

    out = _call(fake, "gemini-3.8-flash")

    assert out["fields"]["ndg"]["value"] == "26871394"


def test_gemini_3_request_asks_for_a_json_reply() -> None:
    fake = FakeProviderModel(NDG_REPLY)

    _call(fake, "gemini-3.8-flash")

    assert fake.bound["generation_config"]["response_mime_type"] == "application/json"


def test_gemini_1_5_uses_json_mode_structured_output() -> None:
    fake = FakeProviderModel(NDG_REPLY)

    out = _call(fake, "gemini-1.5-flash")

    assert fake.structured_method == "json_mode"
    assert out["fields"]["ndg"]["value"] == "26871394"


def test_openai_sends_the_prompt_as_system_message() -> None:
    fake = FakeProviderModel(NDG_REPLY)

    _call(fake, "gpt-4o")

    assert isinstance(fake.messages[0], SystemMessage)
    assert fake.messages[0].content == "Leggi la schermata."


def test_call_meta_carries_tokens_and_cost() -> None:
    fake = FakeProviderModel(NDG_REPLY, input_tokens=1000, output_tokens=500)

    meta = _call(fake, "gemini-3.8-flash")["_meta"]

    assert (meta["prompt_tokens"], meta["completion_tokens"]) == (1000, 500)
    assert meta["estimated_cost_usd"] == pytest.approx(1000 / 1e6 * 0.75 + 500 / 1e6 * 3.75)


def test_unparseable_reply_raises_value_error() -> None:
    fake = FakeProviderModel("non ho trovato dati")

    with pytest.raises(ValueError):
        _call(fake, "gemini-3.8-flash")


# ============================================================
# Retry policy: what is retried, and how long it waits
# ============================================================

class FailingProviderModel(FakeProviderModel):
    """Stands in for the provider SDK: every request fails with `error`."""

    def __init__(self, error: Exception) -> None:
        super().__init__(NDG_REPLY)
        self.error = error
        self.requests = 0

    def invoke(self, messages: List[Any]) -> AIMessage:
        self.requests += 1
        raise self.error

    def with_structured_output(self, schema: Any, include_raw: bool = False, method: Optional[str] = None) -> Any:
        return self


@pytest.fixture
def recorded_sleeps(monkeypatch: pytest.MonkeyPatch) -> List[float]:
    """The clock is the boundary: record every backoff instead of waiting it out."""
    sleeps: List[float] = []
    monkeypatch.setattr(vlm_client.time, "sleep", sleeps.append)
    return sleeps


def _call_with_retry(fake: FakeProviderModel, model: str) -> Dict[str, Any]:
    return call_vlm_with_retry(
        chat_model=fake,
        image_bytes=b"\x89PNG fake",
        prompt="Leggi la schermata.",
        screen_id="screen 1",
        attempt="CONTENT_MAIN",
        model=model,
        schema=ExtractionResponse,
        max_retries=3,
    )


def _openai_error(error_type: type, status: int) -> Exception:
    request = httpx.Request("POST", "https://api.openai.com/v1/chat/completions")
    return error_type("refused", response=httpx.Response(status, request=request), body=None)


def test_openai_authentication_error_is_not_retried(recorded_sleeps: List[float]) -> None:
    fake = FailingProviderModel(_openai_error(openai.AuthenticationError, 401))

    with pytest.raises(openai.AuthenticationError):
        _call_with_retry(fake, "gpt-4o")

    assert (fake.requests, recorded_sleeps) == (1, [])


def test_openai_rate_limit_is_retried(recorded_sleeps: List[float]) -> None:
    fake = FailingProviderModel(_openai_error(openai.RateLimitError, 429))

    with pytest.raises(openai.RateLimitError):
        _call_with_retry(fake, "gpt-4o")

    assert fake.requests == 3


def test_gemini_permission_denied_is_not_retried(recorded_sleeps: List[float]) -> None:
    # langchain-google-genai re-raises the google-genai ClientError as its own
    # error type, keeping the SDK error (with its HTTP code) as the cause.
    try:
        try:
            raise genai_errors.ClientError(403, {"error": {"code": 403, "status": "PERMISSION_DENIED"}})
        except genai_errors.ClientError as sdk_error:
            raise RuntimeError("Gemini refused the request") from sdk_error
    except RuntimeError as wrapped:
        fake = FailingProviderModel(wrapped)

    with pytest.raises(RuntimeError):
        _call_with_retry(fake, "gemini-3.8-flash")

    assert (fake.requests, recorded_sleeps) == (1, [])


def test_no_backoff_follows_the_final_attempt(recorded_sleeps: List[float]) -> None:
    fake = FailingProviderModel(TimeoutError("read timed out"))

    with pytest.raises(TimeoutError):
        _call_with_retry(fake, "gpt-4o")

    assert (fake.requests, len(recorded_sleeps)) == (3, 2)
