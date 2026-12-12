"""Tests for extraction/llm_factory.create_chat_model: one adapter per model family.

What each family can be told (reasoning depth, output strategy) is decided by
the family the model name belongs to, in one place. A requested thinking level
must reach the families that support it and must never vanish silently on the
ones that do not. Building a model makes no network call.
"""

import pytest

from extraction.llm_factory import create_chat_model, resolve_api_key


def test_thinking_level_reaches_gemini_3_models() -> None:
    model = create_chat_model("gemini", model="gemini-3.8-flash", api_key="test-key", thinking_level="low")

    assert model.thinking_level == "low"


def test_unset_thinking_level_leaves_the_model_default() -> None:
    model = create_chat_model("gemini", model="gemini-3.8-flash", api_key="test-key", thinking_level="")

    assert model.thinking_level is None


def test_thinking_level_on_a_family_without_it_warns() -> None:
    with pytest.warns(UserWarning, match="LLM_THINKING_LEVEL"):
        create_chat_model("gemini", model="gemini-2.0-flash", api_key="test-key", thinking_level="low")


def test_invalid_thinking_level_is_refused() -> None:
    with pytest.raises(ValueError, match="LLM_THINKING_LEVEL"):
        create_chat_model("gemini", model="gemini-3.8-flash", api_key="test-key", thinking_level="lwo")


def test_model_outside_every_family_is_refused() -> None:
    with pytest.raises(ValueError, match="claude-sonnet"):
        create_chat_model("gemini", model="claude-sonnet", api_key="test-key")


def test_model_of_another_provider_is_refused() -> None:
    with pytest.raises(ValueError, match="gemini-3.8-flash"):
        create_chat_model("openai", model="gemini-3.8-flash", api_key="test-key")


# ============================================================
# API key resolution: one rule for the CLI and the Tkinter GUI
# ============================================================

@pytest.fixture
def key_env(monkeypatch: pytest.MonkeyPatch) -> pytest.MonkeyPatch:
    """Start from no key variable at all; each test sets the ones it needs."""
    for name in ("LLM_API_KEY", "OPENAI_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(name, raising=False)
    return monkeypatch


def test_gemini_provider_resolves_the_gemini_key(key_env: pytest.MonkeyPatch) -> None:
    key_env.setenv("OPENAI_API_KEY", "oa-key")
    key_env.setenv("GEMINI_API_KEY", "gem-key")

    assert resolve_api_key("gemini") == "gem-key"


def test_empty_llm_api_key_falls_through_to_the_provider_key(key_env: pytest.MonkeyPatch) -> None:
    key_env.setenv("LLM_API_KEY", "")
    key_env.setenv("OPENAI_API_KEY", "oa-key")

    assert resolve_api_key("openai") == "oa-key"


def test_llm_api_key_wins_over_the_provider_key(key_env: pytest.MonkeyPatch) -> None:
    key_env.setenv("LLM_API_KEY", "llm-key")
    key_env.setenv("GEMINI_API_KEY", "gem-key")

    assert resolve_api_key("gemini") == "llm-key"


def test_explicit_key_wins_over_the_environment(key_env: pytest.MonkeyPatch) -> None:
    key_env.setenv("LLM_API_KEY", "llm-key")

    assert resolve_api_key("openai", "typed-key") == "typed-key"


def test_no_key_resolves_to_an_empty_string(key_env: pytest.MonkeyPatch) -> None:
    key_env.setenv("OPENAI_API_KEY", "oa-key")

    assert resolve_api_key("gemini") == ""
