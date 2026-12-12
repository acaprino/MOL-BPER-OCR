"""extraction — AI-powered data extraction from banking screenshots.

Public API re-exports for backward compatibility with main.py and gui_app.py.

Re-exports are loaded lazily via PEP 562 ``__getattr__`` so stdlib-only
submodules (``extraction.fields``, ``extraction.normalization``,
``extraction.canonical_mapping``, ``extraction.field_definitions``,
``extraction.page_definitions``) can be imported by the offline edge-agent
without pulling in LangChain, OpenAI, or prompt-catalog runtime dependencies.
"""

import importlib
import warnings
from typing import Any

# Suppress Pydantic V1 / LangChain compatibility warnings (mostly relevant for Python 3.14+)
warnings.filterwarnings("ignore", category=UserWarning, module="pydantic")
warnings.filterwarnings("ignore", category=UserWarning, module="langchain_core")

_EXPORTS: dict[str, tuple[str, str]] = {
    # Config
    "INPUT_DIR": ("extraction.config", "INPUT_DIR"),
    "GROUND_TRUTH_CSV": ("extraction.config", "GROUND_TRUTH_CSV"),
    "OUTPUT_DIR": ("extraction.config", "OUTPUT_DIR"),
    "PARALLEL_WORKERS": ("extraction.config", "PARALLEL_WORKERS"),
    "PARALLEL_ENABLED": ("extraction.config", "PARALLEL_ENABLED"),
    "MAX_CALLS_PER_SCREEN": ("extraction.config", "MAX_CALLS_PER_SCREEN"),
    "PRICING_PER_1M": ("extraction.config", "PRICING_PER_1M"),
    "CONTENT_CROP": ("extraction.config", "CONTENT_CROP"),
    "HEADER_IN_CONTENT": ("extraction.config", "HEADER_IN_CONTENT"),
    "ANCHOR_CONF_MIN": ("extraction.config", "ANCHOR_CONF_MIN"),
    "DEBUG_SAVE_CROPS": ("extraction.config", "DEBUG_SAVE_CROPS"),
    "DEBUG_CROP_DIR": ("extraction.config", "DEBUG_CROP_DIR"),
    "STOP_ON_ANCHOR_UNCERTAIN": ("extraction.config", "STOP_ON_ANCHOR_UNCERTAIN"),
    "LLM_PROVIDER": ("extraction.config", "LLM_PROVIDER"),
    "LLM_MODEL": ("extraction.config", "LLM_MODEL"),
    "LLM_MODEL_ANCHOR": ("extraction.config", "LLM_MODEL_ANCHOR"),
    "LLM_THINKING_LEVEL": ("extraction.config", "LLM_THINKING_LEVEL"),
    "PROVIDER_MODELS": ("extraction.config", "PROVIDER_MODELS"),
    # LLM factory
    "create_chat_model": ("extraction.llm_factory", "create_chat_model"),
    # Fields
    "FIELD_KEYS": ("extraction.fields", "FIELD_KEYS"),
    "CSV_TO_SCHEMA": ("extraction.fields", "CSV_TO_SCHEMA"),
    # Prompts
    "PROMPT": ("extraction.prompts", "PROMPT"),
    "ANCHOR_PROMPT": ("extraction.prompts", "ANCHOR_PROMPT"),
    # Schemas
    "FieldResult": ("extraction.schemas", "FieldResult"),
    "Soggetto": ("extraction.schemas", "Soggetto"),
    "ExtractionResponse": ("extraction.schemas", "ExtractionResponse"),
    "AnchorResponse": ("extraction.schemas", "AnchorResponse"),
    "RESPONSE_SCHEMA": ("extraction.schemas", "RESPONSE_SCHEMA"),
    "ANCHOR_SCHEMA": ("extraction.schemas", "ANCHOR_SCHEMA"),
    # Normalization
    "TIPO_MAPPING": ("extraction.normalization", "TIPO_MAPPING"),
    "normalize_tipo": ("extraction.normalization", "normalize_tipo"),
    "is_nullish": ("extraction.normalization", "is_nullish"),
    "norm_text": ("extraction.normalization", "norm_text"),
    "norm_number_str": ("extraction.normalization", "norm_number_str"),
    "safe_field": ("extraction.normalization", "safe_field"),
    "safe_set_field": ("extraction.normalization", "safe_set_field"),
    "pick_best": ("extraction.normalization", "pick_best"),
    "merge_field_sources": ("extraction.normalization", "merge_field_sources"),
    "classify_field": ("extraction.normalization", "classify_field"),
    "get_pred_value_for_gt_key": ("extraction.normalization", "get_pred_value_for_gt_key"),
    "dataset_mismatch_guard": ("extraction.normalization", "dataset_mismatch_guard"),
    # Imaging
    "normalize_image": ("extraction.imaging", "normalize_image"),
    "crop_relative": ("extraction.imaging", "crop_relative"),
    "img_to_png_bytes": ("extraction.imaging", "img_to_png_bytes"),
    # VLM client
    "estimate_cost_usd": ("extraction.vlm_client", "estimate_cost_usd"),
    "call_vlm": ("extraction.vlm_client", "call_vlm"),
    "call_vlm_with_retry": ("extraction.vlm_client", "call_vlm_with_retry"),
    # Pipeline
    "ExtractionPipeline": ("extraction.pipeline", "ExtractionPipeline"),
    "extract_anchors": ("extraction.pipeline", "extract_anchors"),
    "extract_from_screen": ("extraction.pipeline", "extract_from_screen"),
    # Evaluation
    "Evaluator": ("extraction.evaluation", "Evaluator"),
    "load_ground_truth": ("extraction.evaluation", "load_ground_truth"),
    "load_practice_truth": ("extraction.evaluation", "load_practice_truth"),
    "resolve_ground_truth": ("extraction.evaluation", "resolve_ground_truth"),
    "eval_outputs": ("extraction.evaluation", "eval_outputs"),
    "build_debug_report": ("extraction.evaluation", "build_debug_report"),
    "print_cost_summary": ("extraction.evaluation", "print_cost_summary"),
    "export_to_csv": ("extraction.evaluation", "export_to_csv"),
    # CLI
    "BatchRunner": ("extraction.cli", "BatchRunner"),
    "main": ("extraction.cli", "main"),
    "run_extraction_batch": ("extraction.cli", "run_extraction_batch"),
}

__all__ = list(_EXPORTS)


def __getattr__(name: str) -> Any:
    target = _EXPORTS.get(name)
    if target is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    module_name, attr_name = target
    value = getattr(importlib.import_module(module_name), attr_name)
    globals()[name] = value
    return value


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(__all__))
