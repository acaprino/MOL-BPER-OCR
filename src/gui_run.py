"""One Tkinter GUI run, without Tk: the selection it works on and where it saves.

The GUI reads the selection once, on the Tk thread, into a RunRequest; the
worker thread sees only that snapshot, so a file picked while a run is in
progress cannot reach it. Each run saves into its own new directory, and each
file appears there whole or not at all, the JSON last.
"""

from dataclasses import dataclass
from datetime import datetime, timezone
import json
import os
from pathlib import Path
from typing import AbstractSet, Any, Callable, Dict, Optional, Tuple

from extraction import (
    build_debug_report,
    eval_outputs,
    export_to_csv,
    load_ground_truth,
    run_extraction_batch,
)
from extraction.imaging import screen_id_from_path

RESULTS_CSV = "poc_results_gui.csv"
DEBUG_REPORT_CSV = "poc_debug_gui.csv"
OUTPUTS_JSON = "poc_outputs_gui.json"


@dataclass(frozen=True)
class RunRequest:
    """What a GUI run works on, read once when it starts."""

    image_paths: Tuple[str, ...]
    csv_path: str
    provider: str
    model: str
    api_key: str


@dataclass(frozen=True)
class RunResult:
    """What a finished GUI run produced and where it was saved."""

    outputs: Dict[str, Dict[str, Any]]
    metrics: Optional[Dict[str, Any]]
    run_dir: Path


# ============================================================
# Run
# ============================================================

def run_request(request: RunRequest, output_root: Path, log: Callable[[str], None]) -> RunResult:
    """Extract, save and evaluate the snapshot; `log` receives the progress lines."""
    log(f"Inizio elaborazione di {len(request.image_paths)} immagini...")

    gt = None
    if request.csv_path:
        log("Caricamento Ground Truth...")
        gt = load_ground_truth(request.csv_path)

    outputs = run_extraction_batch(
        list(request.image_paths),
        api_key=request.api_key,
        provider_name=request.provider,
        model_main=request.model,
        parallel=True,
        max_workers=min(len(request.image_paths), 12),
        on_complete=lambda sid, res: log(f"Completato: {sid}"),
        on_error=lambda sid, err: log(f"Errore su {sid}: {err}"),
    )

    # Only the uploaded screens are scored: the rest of the CSV was never submitted.
    attempted = {screen_id_from_path(path) for path in request.image_paths}
    run_dir = save_run_outputs(outputs, gt, output_root, attempted)
    log(f"Risultati salvati in {run_dir}")

    metrics = None
    if gt is not None:
        metrics = eval_outputs(outputs, gt, attempted)
        log(f"Valutazione completata. Accuratezza (Filtered): {metrics.get('acc_filt', 0):.2%}")
    return RunResult(outputs=outputs, metrics=metrics, run_dir=run_dir)


# ============================================================
# Saving
# ============================================================

def save_run_outputs(
    outputs: Dict[str, Dict[str, Any]],
    gt: Optional[Dict[str, Dict[str, Any]]],
    output_root: Path,
    attempted: Optional[AbstractSet[str]] = None,
) -> Path:
    """Save one run into a new directory under `output_root` and return it.

    The results CSV and, with a truth, the debug report come first; the JSON
    is published last, so its presence means the run's files are complete.
    """
    run_dir = _new_run_dir(Path(output_root))
    _publish(run_dir / RESULTS_CSV, lambda tmp: export_to_csv(outputs, str(tmp)))
    if gt is not None:
        _publish(run_dir / DEBUG_REPORT_CSV, lambda tmp: build_debug_report(outputs, gt, str(tmp), attempted))
    _publish(run_dir / OUTPUTS_JSON, lambda tmp: _write_json(outputs, tmp))
    return run_dir


def _new_run_dir(output_root: Path) -> Path:
    """A directory no earlier run used, named by the UTC start time."""
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
    attempt = 0
    while True:
        run_dir = output_root / (stamp if attempt == 0 else f"{stamp}-{attempt}")
        try:
            run_dir.mkdir(parents=True)
            return run_dir
        except FileExistsError:
            attempt += 1


def _publish(target: Path, write: Callable[[Path], None]) -> None:
    """Write `target` through a temporary file in its directory, then rename it into place."""
    tmp = target.with_name(f".{target.name}.tmp")
    try:
        write(tmp)
        os.replace(tmp, target)
    finally:
        tmp.unlink(missing_ok=True)


def _write_json(outputs: Dict[str, Dict[str, Any]], path: Path) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(outputs, f, indent=2, ensure_ascii=False)
