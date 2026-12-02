"""Behavioral tests enforcing that the edge-agent runs strictly offline with remote mode disabled."""

from __future__ import annotations

import configparser
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from PIL import Image

import app_paths
import bootstrap
import llm_router
import offline_extraction as oe
import page_classifier
from config import AgentConfig
from llm_router import LLMPageRouter, MLPageRouter, REMOTE_DISABLED_REASON


REPO_ROOT = Path(__file__).resolve().parent.parent
SHIPPED_CONFIG_INI = REPO_ROOT / "src" / "edge-agent" / "config.ini"
SHIPPED_ENV_TEMPLATE = REPO_ROOT / "src" / "edge-agent" / "defaults" / "env.template"


# ============================================================
# Shipped config.ini & env.template are offline-only
# ============================================================


def test_shipped_config_ini_uses_ml_router_and_omits_remote_sections() -> None:
    parser = configparser.ConfigParser()
    parser.read(SHIPPED_CONFIG_INI, encoding="utf-8")

    assert parser.get("agent", "router") == "ml"
    assert parser.get("agent", "window_title_contains").strip() == ""
    for forbidden in ("llm", "api", "minio", "dataset"):
        assert not parser.has_section(forbidden), f"sezione remota presente: [{forbidden}]"


def test_shipped_env_template_contains_no_remote_llm_credentials() -> None:
    text = SHIPPED_ENV_TEMPLATE.read_text(encoding="utf-8")

    assert "LLM_API_KEY" not in text
    assert "LLM_PROVIDER" not in text
    assert "LLM_MODEL" not in text
    assert "EDGE_AGENT_MAX_JOBS" in text


@pytest.mark.parametrize("legacy_router", ["llm", "hybrid", "local-first"])
def test_agent_config_overrides_legacy_remote_router_to_ml(
    tmp_path: Path, legacy_router: str,
) -> None:
    ini = tmp_path / "config.ini"
    ini.write_text(
        f"[agent]\nrouter = {legacy_router}\n\n[llm]\nprovider = openai\napi_key = sk-secret\n",
        encoding="utf-8",
    )

    cfg = AgentConfig(config_path=ini)

    assert cfg.router_mode == "ml"
    assert cfg.ignored_remote_router == legacy_router
    assert cfg.resolve_llm_settings() == ("", "", "")


def test_agent_config_save_writes_only_offline_sections(tmp_path: Path) -> None:
    ini = tmp_path / "config.ini"
    cfg = AgentConfig(config_path=ini)
    cfg.router_mode = "llm"  # even if mutated in memory
    cfg.save()

    parser = configparser.ConfigParser()
    parser.read(ini, encoding="utf-8")
    assert set(parser.sections()) == {"agent", "debug"}
    assert parser.get("agent", "router") == "ml"


# ============================================================
# Remote router & remote upload worker are explicitly disabled
# ============================================================


def test_llm_page_router_never_instantiates_openai_and_returns_disabled_reason(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sdk_called = Mock(side_effect=AssertionError("OpenAI SDK must never be called offline"))
    monkeypatch.setattr(llm_router, "OpenAI", sdk_called)

    router = LLMPageRouter(app_paths.templates_dir() / "prompts.json", api_key="sk-any")
    result = router.route(Image.new("RGB", (80, 60)))

    assert sdk_called.call_count == 0
    assert result.page_type is None
    assert result.confidence == 0.0
    assert result.reason == REMOTE_DISABLED_REASON


def test_default_capture_worker_refuses_remote_http_upload(
    qapp: Any, monkeypatch: pytest.MonkeyPatch,
) -> None:
    pytest.importorskip("PyQt6.QtWidgets")
    from workers.capture.default_capture_worker import (
        DefaultCaptureWorker,
        REMOTE_UPLOAD_DISABLED_MESSAGE,
    )

    cfg = AgentConfig(config_path=None)
    worker = DefaultCaptureWorker(cfg, lambda: "job-1")
    errors: list[Exception] = []
    worker.error.connect(errors.append)

    worker._capture_once()

    assert worker._stop_requested is True
    assert len(errors) == 1
    assert REMOTE_UPLOAD_DISABLED_MESSAGE in str(errors[0])


def test_bper_capture_worker_always_initializes_ml_router_even_if_mutated(
    qapp: Any, monkeypatch: pytest.MonkeyPatch,
) -> None:
    pytest.importorskip("PyQt6.QtWidgets")
    from workers.capture.bper_capture_worker import BPERCaptureWorker

    fake_classifier = SimpleNamespace(
        info=lambda: {"pages": 9, "rejects": 2, "threshold": 0.65, "device": "cpu"},
        classify_detailed=lambda _img: SimpleNamespace(label=None, score=0.0, margin=0.0, rejected_by=None),
    )
    monkeypatch.setattr(page_classifier, "BPERPagePrototypeClassifier", lambda **_kw: fake_classifier)
    sdk_called = Mock(side_effect=AssertionError("remote router must never initialize"))
    monkeypatch.setattr(llm_router, "OpenAI", sdk_called)

    cfg = AgentConfig(config_path=None)
    cfg.router_mode = "llm"
    worker = BPERCaptureWorker(cfg, lambda: "job-1")
    ticks: list[str] = []
    worker.tick.connect(ticks.append)

    worker._init_router()

    assert isinstance(worker.router, MLPageRouter)
    assert worker.classifier is fake_classifier
    assert sdk_called.call_count == 0
    assert any("disabilitata" in line.lower() for line in ticks)


# ============================================================
# Bootstrap preflight: no API key prompt, no downloads, fail-closed models
# ============================================================


def test_bootstrap_preflight_succeeds_without_api_key_when_local_models_are_valid(
    qapp: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    QtWidgets = pytest.importorskip("PyQt6.QtWidgets")
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("EDGE_AGENT_SMOKE", raising=False)

    cfg_path = tmp_path / "config.ini"
    cfg_path.write_text("[agent]\nrouter = ml\n", encoding="utf-8")
    monkeypatch.setattr(app_paths, "env_file", lambda: tmp_path / ".env")
    monkeypatch.setattr(app_paths, "config_ini", lambda: cfg_path)
    monkeypatch.setattr(app_paths, "torch_cache_dir", lambda: tmp_path / "torch-cache")
    monkeypatch.setattr(oe, "validate_offline_models", lambda: Mock())
    monkeypatch.setattr(bootstrap, "_weights_present", lambda: True)
    monkeypatch.setattr(bootstrap, "_hub_repo_present", lambda: True)
    monkeypatch.setattr(page_classifier, "cache_is_valid", lambda _tdir: True)

    input_dialog = Mock(side_effect=AssertionError("API key prompt must not appear offline"))
    monkeypatch.setattr(QtWidgets.QInputDialog, "getText", input_dialog)
    critical = Mock()
    monkeypatch.setattr(QtWidgets.QMessageBox, "critical", critical)

    cfg = bootstrap.run_preflight()

    assert cfg is not None
    assert cfg.router_mode == "ml"
    assert input_dialog.call_count == 0
    assert critical.call_count == 0


def test_bootstrap_preflight_fails_closed_when_offline_models_are_missing(
    qapp: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    QtWidgets = pytest.importorskip("PyQt6.QtWidgets")
    monkeypatch.delenv("EDGE_AGENT_SMOKE", raising=False)
    cfg_path = tmp_path / "config.ini"
    cfg_path.write_text("[agent]\nrouter = ml\n", encoding="utf-8")
    monkeypatch.setattr(app_paths, "env_file", lambda: tmp_path / ".env")
    monkeypatch.setattr(app_paths, "config_ini", lambda: cfg_path)
    monkeypatch.setattr(app_paths, "torch_cache_dir", lambda: tmp_path / "torch-cache")
    monkeypatch.setattr(
        oe,
        "validate_offline_models",
        Mock(side_effect=oe.OfflineModelsError("Modelli OCRia-nano mancanti")),
    )
    monkeypatch.setattr(bootstrap, "_weights_present", lambda: True)
    monkeypatch.setattr(bootstrap, "_hub_repo_present", lambda: True)
    monkeypatch.setattr(page_classifier, "cache_is_valid", lambda _tdir: True)
    critical = Mock()
    monkeypatch.setattr(QtWidgets.QMessageBox, "critical", critical)

    cfg = bootstrap.run_preflight()

    assert cfg is None
    assert critical.call_count == 1
    assert "OCRia-nano" in critical.call_args.args[2]


def test_bootstrap_preflight_fails_closed_when_dinov2_cache_is_missing_without_downloading(
    qapp: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    QtWidgets = pytest.importorskip("PyQt6.QtWidgets")
    monkeypatch.delenv("EDGE_AGENT_SMOKE", raising=False)
    cfg_path = tmp_path / "config.ini"
    cfg_path.write_text("[agent]\nrouter = ml\n", encoding="utf-8")
    monkeypatch.setattr(app_paths, "env_file", lambda: tmp_path / ".env")
    monkeypatch.setattr(app_paths, "config_ini", lambda: cfg_path)
    monkeypatch.setattr(app_paths, "torch_cache_dir", lambda: tmp_path / "torch-cache")
    monkeypatch.setattr(oe, "validate_offline_models", lambda: Mock())
    monkeypatch.setattr(bootstrap, "_weights_present", lambda: False)
    monkeypatch.setattr(bootstrap, "_hub_repo_present", lambda: False)
    critical = Mock()
    monkeypatch.setattr(QtWidgets.QMessageBox, "critical", critical)

    cfg = bootstrap.run_preflight()

    assert cfg is None
    assert critical.call_count == 1
    assert "DINOv2" in critical.call_args.args[2]
