"""CLI entry point and shared batch extraction runner."""

import json
import os
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Dict, Any, List, Optional, Tuple, Callable

from extraction.llm_factory import create_chat_model
from extraction.config import (
    INPUT_DIR,
    OUTPUT_DIR,
    PARALLEL_ENABLED,
    PARALLEL_WORKERS,
    DEBUG_MODE,
    DEBUG_SAVE_CROPS,
    DEBUG_CROP_DIR,
    LLM_PROVIDER,
    LLM_MODEL,
    LLM_MODEL_ANCHOR,
)
from extraction.imaging import screen_id_from_path
from extraction.pipeline import ExtractionPipeline
from extraction.evaluation import (
    resolve_ground_truth,
    Evaluator,
)
from prompt_store import catalog_source

def _debug_log(message: str) -> None:
    """Print debug logs only when DEBUG_MODE=1."""
    if DEBUG_MODE:
        print(f"[DEBUG] {message}")

# ============================================================
# BatchRunner class
# ============================================================

class BatchRunner:
    """Creates models once and runs extraction over a batch of screenshots.

    Thread-safe: the internal ExtractionPipeline is shared across all workers.
    Callbacks (on_complete, on_error) are invoked from the calling thread.
    """

    def __init__(
        self,
        *,
        api_key: Optional[str] = None,
        provider_name: Optional[str] = None,
        model_main: Optional[str] = None,
        model_anchor: Optional[str] = None,
        parallel: bool = True,
        max_workers: int = 4,
    ) -> None:
        effective_provider = provider_name or LLM_PROVIDER
        self._main_model_name = model_main or LLM_MODEL
        # Fall back to the selected main model (not the env anchor) so a caller
        # that only picks a main model — e.g. the GUI provider dropdown — keeps
        # anchor and main on the same provider. The env anchor override still
        # applies when no explicit main model is passed (the CLI path).
        self._anchor_model_name = model_anchor or model_main or LLM_MODEL_ANCHOR
        self._parallel = parallel
        self._max_workers = max_workers

        # LangChain ChatModels are thread-safe — shared across all workers
        main_model = create_chat_model(
            effective_provider,
            model=self._main_model_name,
            api_key=api_key,
        )
        anchor_model = create_chat_model(
            effective_provider,
            model=self._anchor_model_name,
            api_key=api_key,
        )
        self._pipeline = ExtractionPipeline(
            main_model,
            anchor_model,
            self._main_model_name,
            self._anchor_model_name,
        )
        _debug_log(
            "BatchRunner init: "
            f"provider={effective_provider}, "
            f"model_main={self._main_model_name}, "
            f"model_anchor={self._anchor_model_name}, "
            f"parallel={self._parallel}, "
            f"max_workers={self._max_workers}"
        )

    def run(
        self,
        paths: List[str],
        on_complete: Optional[Callable[[str, Dict[str, Any]], None]] = None,
        on_error: Optional[Callable[[str, Exception], None]] = None,
    ) -> Dict[str, Dict[str, Any]]:
        """Extract from all paths, returns {screen_id: result}.

        Refuses, before any VLM call, two paths with the same screen id (file stem): only one result could be
        kept. A failed screen is reported through on_error (printed without one) and left out of the result;
        the other screens still run.
        """
        existing_paths = [p for p in paths if os.path.exists(p)]
        for p in paths:
            if not os.path.exists(p):
                print(f"Warning: File not found {p}")
        _refuse_colliding_screen_ids(existing_paths)

        outputs: Dict[str, Dict[str, Any]] = {}
        _debug_log(
            f"Batch start: requested_paths={len(paths)}, existing_paths={len(existing_paths)}"
        )

        def _worker(path: str) -> Tuple[str, Dict[str, Any]]:
            screen_id = screen_id_from_path(path)
            _debug_log(f"Extracting screen_id={screen_id} path={path}")
            return screen_id, self._pipeline.extract_from_screen(path)

        if self._parallel and self._max_workers > 1 and len(existing_paths) > 1:
            print(
                f"Parallel enabled: workers={self._max_workers}, screens={len(existing_paths)}"
            )
            with ThreadPoolExecutor(max_workers=self._max_workers) as ex:
                futs = {ex.submit(_worker, p): p for p in existing_paths}
                for fut in as_completed(futs):
                    p = futs[fut]
                    screen_id = screen_id_from_path(p)
                    try:
                        sid, out = fut.result()
                        outputs[sid] = out
                        _debug_log(f"Completed screen_id={sid}")
                        if on_complete:
                            on_complete(sid, out)
                        else:
                            print(f"Done {sid}")
                    except Exception as e:
                        _debug_log(f"Error screen_id={screen_id}: {e}")
                        if on_error:
                            on_error(screen_id, e)
                        else:
                            print(f"ERROR extracting {screen_id}: {e}")
        else:
            for p in existing_paths:
                screen_id = screen_id_from_path(p)
                print(f"Extracting {screen_id} ...")
                try:
                    outputs[screen_id] = self._pipeline.extract_from_screen(p)
                    _debug_log(f"Completed screen_id={screen_id}")
                    if on_complete:
                        on_complete(screen_id, outputs[screen_id])
                except Exception as e:
                    _debug_log(f"Error screen_id={screen_id}: {e}")
                    if on_error:
                        on_error(screen_id, e)
                    else:
                        print(f"ERROR extracting {screen_id}: {e}")

        _debug_log(f"Batch completed: outputs={len(outputs)}")
        return outputs

def _refuse_colliding_screen_ids(paths: List[str]) -> None:
    """Raise ValueError naming the paths that share a screen id (e.g. a.png and a.jpg)."""
    by_screen: Dict[str, List[str]] = defaultdict(list)
    for path in paths:
        by_screen[screen_id_from_path(path)].append(path)
    collisions = {sid: group for sid, group in by_screen.items() if len(group) > 1}
    if collisions:
        detail = "; ".join(f"{sid}: {', '.join(group)}" for sid, group in sorted(collisions.items()))
        raise ValueError(f"Screenshots sharing a screen id, only one result could be kept: {detail}")

# ============================================================
# Backward-compatible module-level wrapper
# ============================================================

def run_extraction_batch(
    paths: List[str],
    *,
    api_key: Optional[str] = None,
    provider_name: Optional[str] = None,
    model_main: Optional[str] = None,
    model_anchor: Optional[str] = None,
    parallel: bool = True,
    max_workers: int = 4,
    on_complete: Optional[Callable[[str, Dict[str, Any]], None]] = None,
    on_error: Optional[Callable[[str, Exception], None]] = None,
) -> Dict[str, Dict[str, Any]]:
    """Backward-compatible wrapper — delegates to BatchRunner.

    Shared by the CLI (main) and the Tkinter GUI (gui_app.py). Callbacks
    (on_complete, on_error) are invoked from the calling thread, not from
    worker threads.
    """
    runner = BatchRunner(
        api_key=api_key,
        provider_name=provider_name,
        model_main=model_main,
        model_anchor=model_anchor,
        parallel=parallel,
        max_workers=max_workers,
    )
    return runner.run(paths, on_complete=on_complete, on_error=on_error)


# ============================================================
# CLI entry point
# ============================================================

def main() -> None:
    gt = resolve_ground_truth(INPUT_DIR)
    evaluator = Evaluator(gt)

    # Process all images in INPUT_DIR (supports 9+ images, not just those in GT)
    all_files = os.listdir(INPUT_DIR)
    screenshot_paths = [
        os.path.join(INPUT_DIR, f) for f in all_files
        if f.lower().endswith(('.png', '.jpg', '.jpeg'))
    ]
    screenshot_paths.sort()

    if not screenshot_paths:
        print(f"No images found in {INPUT_DIR}")
        return

    print(f"[PROMPTS] catalog loaded from {catalog_source()}")

    runner = BatchRunner(parallel=PARALLEL_ENABLED, max_workers=PARALLEL_WORKERS)
    failures: Dict[str, Exception] = {}

    def _on_error(screen_id: str, error: Exception) -> None:
        print(f"ERROR extracting {screen_id}: {error}")
        failures[screen_id] = error

    outputs = runner.run(screenshot_paths, on_error=_on_error)

    # Save outputs
    outputs_path = os.path.join(OUTPUT_DIR, "poc_outputs_improved.json")
    os.makedirs(os.path.dirname(outputs_path), exist_ok=True)
    with open(outputs_path, "w", encoding="utf-8") as f:
        json.dump(outputs, f, ensure_ascii=False, indent=2)

    # Evaluate & report the screens that had an image; a truth row without one is not a failed extraction
    attempted = {screen_id_from_path(path) for path in screenshot_paths}
    evaluator.eval(outputs, attempted)

    debug_csv_path = os.path.join(OUTPUT_DIR, "poc_debug_improved.csv")
    evaluator.build_debug_report(outputs, debug_csv_path, attempted)
    evaluator.print_cost_summary(outputs)

    print(f"Saved outputs: {outputs_path}")
    print(f"Saved debug report: {debug_csv_path}")
    if DEBUG_SAVE_CROPS:
        print(f"Saved debug crops to: {DEBUG_CROP_DIR}")
    if failures:
        print(f"FAILED screens ({len(failures)}): {', '.join(sorted(failures))}")
        sys.exit(1)
