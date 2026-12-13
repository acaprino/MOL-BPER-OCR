"""Read every practice screenshot of the window-shape test set with the shipped offline extraction, on Modal.

    env -u HTTPS_PROXY -u HTTP_PROXY .venv/Scripts/python.exe -m modal run tools/modal_shape_extraction.py [--root <smoke root>]

The chain is the desktop's: image_ops.preprocess_for_ocr() with the settings of the shipped config.ini (what
BPERCaptureWorker hands the reader), then OfflineExtractionPipeline.extract_from_image() with the PP-OCRv6 small
detector, models/ocria-nano-rec and models/lilt. The model files go from this machine to Modal; only JSON comes back.
Nothing is trained or tuned.

Scored with training.evaluation.evaluate_field_values() against the DOM truth of the set (valori.csv), the outcomes
training.dataset scores: a TRASCRITTO row expects its value, a VUOTO row expects nothing. A PARZIALE row (the window
clips the field) and a field without a row (off screen at that size) are not scored; values the reader gives for them
are counted apart. Measuring the frozen shipped models on the test practices once is allowed (ADR 0027): their
numbers steer nothing. Writes outputs/emulator-shapes-v2/extraction-by-shape.json
(extraction-by-shape-<root name>.json for another root).

    ... modal run tools/modal_shape_extraction.py --lines-role controllo|addestramento [--practices <n>]
        [--lines-root <set of that role, e.g. the control lot>]

The same OCR's lines (text and box) of the top-of-page Elenco and Gestione Fidi screenshots of the control or the
training practices, for the view rules of tools/view_rules.py: outputs/<set>/ocr-lines-<role>.json. The test practices
are refused, and a sealed set cannot be read.

    ... modal run --detach tools/modal_shape_extraction.py --fidi-check [--fidi-jobs <n>]
    ... modal run tools/modal_shape_extraction.py --fidi-report <run>

Control only: every Gestione Fidi screenshot (content labels 5-8, v2 read with its labels-7-8-v1 manifest) of the
control practices of emulator-shapes-v2 and of the control lot, read as the desktop reads it, with the view the
reader gives (result["_fidi_view"], src/edge-agent/text_views.py) and the reader's own lines. The read runs on Modal
end to end and writes /recvol/fidi-text-check-v1/<run>/records.json, so a sleeping client cannot stop it (--detach);
--fidi-report fetches a run and scores it with tools/fidi_text_check.py: outputs/emulator-shapes-v2/
fidi-text-check-<run>.json, the lines in fidi-lines-controllo-<run>.json.

    ... modal run --detach tools/modal_shape_extraction.py --lot-lines control|test

The lines of every Gestione Fidi screenshot of a random lot, read by read_lines() as for the control lot's
measurement, written once to <LOT_MEASURE>/<lot>/ocr-lines.json with the sha256 of the reader and its models. The
sealed test lot is read only after its preregistration (tools/modal_train_shape_router.py::lot_preregister).
"""

from __future__ import annotations

import json
import statistics
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import modal

from tools.window_shape_corpus import (
    CONTROL_LOT, LOT_MEASURE, RANDOM, RANDOM_LOTS, SEALED, SHAPES_MARKER, SHAPES_ROOT, SHAPES_TRAIN_ROOT, TEST_LOT, TOP,
    ShapeScreen, aspect_bucket, output_path, read_shape_corpus, read_shape_dropped, read_shape_values, width_bucket,
)

ROOT = Path(__file__).resolve().parents[1]
REPO = "/repo"
DET_NAME = "PP-OCRv6_det_small.onnx"
DET_TARGET = f"{REPO}/models/det/{DET_NAME}"
SCREENS_PER_JOB = 80
THREADS = 4
ROLES = ("controllo", "test")
VIEW_KINDS = frozenset({"elenco-base", "elenco-esteso", "fidi-base", "fidi-tip-6", "fidi-tip-7", "fidi-tip-8"})
VIEW_ROOTS = {"controllo": SHAPES_ROOT, "addestramento": SHAPES_TRAIN_ROOT}  # never the test practices
FIDI_LABELS = frozenset({"5", "6", "7", "8"})
FIDI_PANELS = {"v2": SHAPES_ROOT, "lot": CONTROL_LOT.root}  # control practices only
EDGE_SOURCES = ("text_views.py", "offline_extraction.py", "image_ops.py", "config.ini")


def _local_detector() -> Path | None:
    """The detector the desktop bundles: models/det when prepared, else the RapidOCR models of .venv-ocr."""
    candidates = [ROOT / "models" / "det" / DET_NAME,
                  ROOT / ".venv-ocr" / "Lib" / "site-packages" / "rapidocr" / "models" / DET_NAME,
                  *sorted(ROOT.glob(f".venv-ocr/lib/python*/site-packages/rapidocr/models/{DET_NAME}"))]
    return next((path for path in candidates if path.is_file()), None)


app = modal.App("bper-shape-extraction")
image = (
    modal.Image.debian_slim(python_version="3.13")
    .apt_install("libgl1", "libglib2.0-0")
    .pip_install_from_requirements(str(ROOT / "requirements-ocr.txt"))
    .pip_install("torch==2.12.0", index_url="https://download.pytorch.org/whl/cpu")
    .pip_install("transformers==5.15.0", "tokenizers==0.22.2", "safetensors")
    .env({"HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1"})
    .add_local_dir(str(ROOT / "src" / "edge-agent"), f"{REPO}/src/edge-agent",
                   ignore=["backup/**", "assets/**/*.pt", "assets/**/*.png", "**/__pycache__/**"])
    .add_local_dir(str(ROOT / "src" / "training"), f"{REPO}/src/training", ignore=["**/__pycache__/**"])
    .add_local_dir(str(ROOT / "src" / "extraction"), f"{REPO}/src/extraction", ignore=["**/__pycache__/**"])
    .add_local_python_source("tools.window_shape_corpus", "tools.dino_router_benchmark", "tools.emulator_hd_corpus",
                             "tools.content_labels", "tools.fidi_text_check")
)
if modal.is_local():
    detector = _local_detector()
    if detector is None:
        raise SystemExit(f"{DET_NAME} not found: prepare models/det or .venv-ocr (requirements-ocr.txt)")
    image = (image.add_local_dir(str(ROOT / "models" / "lilt"), f"{REPO}/models/lilt")
             .add_local_dir(str(ROOT / "models" / "ocria-nano-rec"), f"{REPO}/models/ocria-nano-rec")
             .add_local_file(detector, DET_TARGET))
volume = modal.Volume.from_name("ocria-nano-train").with_mount_options(read_only=True)
results_volume = modal.Volume.from_name("ocria-nano-train")  # fidi_check_run writes its own new folder, nothing else
FIDI_STORE = Path("/recvol/fidi-text-check-v1")


@app.function(image=image, cpu=1.0, memory=2048, timeout=600, volumes={"/recvol": volume})
def plan_jobs(root: str, size: int) -> list[list[str]]:
    """The practice screenshots in jobs of ``size``, shape by shape; the Home page carries no field truth."""
    by_shape: dict[str, list[str]] = defaultdict(list)
    for screen in read_shape_corpus(Path(root)):
        if screen.practice:
            by_shape[screen.shape].append(screen.id)
    ids = [screen_id for shape in sorted(by_shape) for screen_id in by_shape[shape]]
    return [ids[i:i + size] for i in range(0, len(ids), size)]


def _prepared(root: str, screen: ShapeScreen) -> Any:
    """The screenshot as the capture worker hands it to the reader: image_ops.preprocess_for_ocr() with the shipped
    config.ini settings. Runs on Modal, where src/edge-agent is on the path."""
    from PIL import Image

    from config import AgentConfig
    from image_ops import preprocess_for_ocr

    config = AgentConfig(Path(f"{REPO}/src/edge-agent/config.ini"))
    with Image.open(Path(root) / screen.file) as source:
        if source.size != screen.size:
            raise ValueError(f"Unexpected screenshot size: {screen.file} {source.size}")
        frame = source.convert("RGB")
    return preprocess_for_ocr(frame, scale=config.image_scale, unsharp_amount=config.unsharp_amount,
                              unsharp_radius=config.unsharp_radius, unsharp_threshold=config.unsharp_threshold,
                              contrast_stretch=True, keep_note_source=screen.label == "9")


@app.function(image=image, cpu=float(THREADS), memory=8192, timeout=3600, retries=1, volumes={"/recvol": volume})
def read_screens(root: str, ids: list[str]) -> list[dict[str, Any]]:
    """The shipped reader's fields for each screenshot, preprocessed as the capture worker preprocesses a frame."""
    sys.path.insert(0, f"{REPO}/src/edge-agent")
    from offline_extraction import OfflineExtractionPipeline

    pipeline = OfflineExtractionPipeline(models_root=Path(f"{REPO}/models"), det_path=Path(DET_TARGET), threads=THREADS)
    files = {screen.id: screen for screen in read_shape_corpus(Path(root))}
    rows = []
    for screen_id in ids:
        screen = files[screen_id]
        prepared = _prepared(root, screen)
        began = time.perf_counter()
        try:
            result = pipeline.extract_from_image(prepared, screen_id)
        except Exception as error:  # noqa: BLE001 - the desktop records a failed read as ERROR; so does the report
            rows.append({"id": screen_id, "status": "ERROR", "error": f"{type(error).__name__}: {error}", "fields": {},
                         "seconds": round(time.perf_counter() - began, 2)})
            continue
        fields = {key: entry["value"].strip() for key, entry in result["fields"].items()
                  if isinstance(entry.get("value"), str) and entry["value"].strip()}
        rows.append({"id": screen_id, "status": result["_status"], "fields": fields,
                     "seconds": round(time.perf_counter() - began, 2)})
    return rows


@app.function(image=image, cpu=1.0, memory=4096, timeout=900, volumes={"/recvol": volume})
def plan_view_jobs(root: str, role: str, practices: int, size: int) -> list[list[str]]:
    """The top-of-page Elenco and Gestione Fidi screenshots of one role, in jobs of ``size``; with ``practices``, only
    that many practices, evenly spread over the sorted list."""
    screens = [s for s in read_shape_corpus(Path(root)) if s.role == role and s.kind in VIEW_KINDS and s.scroll == TOP]
    chosen = sorted({s.practice for s in screens})
    if practices:
        chosen = chosen[::max(1, len(chosen) // practices)][:practices]
    ids = [s.id for s in screens if s.practice in chosen]
    return [ids[i:i + size] for i in range(0, len(ids), size)]


@app.function(image=image, cpu=float(THREADS), memory=8192, timeout=3600, retries=1, volumes={"/recvol": volume})
def read_lines(root: str, ids: list[str], unseal: bool = False) -> list[dict[str, Any]]:
    """The shipped OCR's lines of each screenshot, text and axis-aligned box in the prepared image's pixels."""
    sys.path.insert(0, f"{REPO}/src/edge-agent")
    import numpy as np

    from offline_extraction import OfflineExtractionPipeline

    pipeline = OfflineExtractionPipeline(models_root=Path(f"{REPO}/models"), det_path=Path(DET_TARGET), threads=THREADS)
    files = {screen.id: screen for screen in read_shape_corpus(Path(root), unseal=unseal)}
    rows = []
    for screen_id in ids:
        screen = files[screen_id]
        prepared = _prepared(root, screen).convert("RGB")
        lines = pipeline._recognize_lines(np.asarray(prepared), np.asarray(prepared.convert("L")))
        rows.append({"id": screen.id, "shape": screen.shape, "family": screen.family, "practice": screen.practice,
                     "kind": screen.kind, "label": screen.label, "size": list(screen.size),
                     "lines": [{"text": line["text"],
                                "box": [round(min(x for x, _ in line["box"])), round(min(y for _, y in line["box"])),
                                        round(max(x for x, _ in line["box"])), round(max(y for _, y in line["box"]))]}
                               for line in lines]})
    return rows


def _fidi_screens(panel: str) -> list[ShapeScreen]:
    """The control practices' screenshots labelled 5-8 by content; v2 is read with its labels-7-8-v1 manifest, the lot
    was captured after the emulator's 7/8 fix."""
    from tools.content_labels import LABELS_ROOT

    root = FIDI_PANELS[panel]
    labels = Path(LABELS_ROOT) / f"{Path(root).name}.json" if panel == "v2" else None
    return [s for s in read_shape_corpus(Path(root), labels) if s.role == "controllo" and s.label in FIDI_LABELS]


@app.function(image=image, cpu=1.0, memory=4096, timeout=900, volumes={"/recvol": volume})
def plan_fidi_jobs(size: int) -> dict[str, Any]:
    """The Gestione Fidi screenshots of both control panels in jobs of ``size``, and how many v2 frames its manifest
    leaves out as a guarantee tooltip that fills no field."""
    jobs = []
    for panel in FIDI_PANELS:
        ids = [s.id for s in _fidi_screens(panel)]
        jobs += [(panel, ids[i:i + size]) for i in range(0, len(ids), size)]
    labelled = {s.id for s in _fidi_screens("v2")}
    by_row = [s for s in read_shape_corpus(Path(SHAPES_ROOT)) if s.role == "controllo" and s.label in FIDI_LABELS]
    return {"jobs": jobs, "v2_left_out_by_manifest": dict(Counter(s.kind for s in by_row if s.id not in labelled))}


@app.function(image=image, cpu=float(THREADS), memory=8192, timeout=3600, retries=1, volumes={"/recvol": volume})
def read_fidi_views(panel: str, ids: list[str]) -> list[dict[str, Any]]:
    """Each frame as the desktop reads it: preprocess_for_ocr(), extract_from_image(), result["_fidi_view"]; with the
    reader's own lines, recorded on their way to the rule (OCR runs once), and the tooltip the DOM truth holds."""
    sys.path.insert(0, f"{REPO}/src/edge-agent")
    from offline_extraction import OfflineExtractionPipeline
    from text_views import fidi_screen

    from tools.fidi_text_check import tooltip_truth

    root = FIDI_PANELS[panel]
    pipeline = OfflineExtractionPipeline(models_root=Path(f"{REPO}/models"), det_path=Path(DET_TARGET), threads=THREADS)
    recorded: list[list[dict[str, Any]]] = []
    recognize = pipeline._recognize_lines

    def recording(rgb: Any, grey: Any) -> list[dict[str, Any]]:
        lines = recognize(rgb, grey)
        recorded.append(lines)
        return lines

    pipeline._recognize_lines = recording  # observed only: the same lines go on to the rule
    screens = {s.id: s for s in _fidi_screens(panel)}
    truth = read_shape_values(Path(root))
    rows = []
    for screen_id in ids:
        screen = screens[screen_id]
        prepared = _prepared(root, screen)
        recorded.clear()
        try:
            result = pipeline.extract_from_image(prepared, screen_id)
            status, view, error = result["_status"], result.get("_fidi_view"), None
        except Exception as failure:  # noqa: BLE001 - the desktop records a failed read as ERROR; so does the report
            status, view, error = "ERROR", None, f"{type(failure).__name__}: {failure}"
        lines = recorded[0] if recorded else []
        rows.append({"id": f"{panel}:{screen.id}", "panel": panel, "shape": screen.shape, "family": screen.family,
                     "size": list(screen.size), "practice": screen.practice, "kind": screen.kind,
                     "label": screen.label, "status": status, "error": error, "fidi_view": view,
                     "rule_agrees": view is None or fidi_screen(lines) == view, "image_height": prepared.height,
                     "lines": [{"text": line["text"], "box": [[round(x, 1), round(y, 1)] for x, y in line["box"]]}
                               for line in lines],
                     "truth": tooltip_truth(truth.get(screen.id, []))})
    return rows


def _compact(report: dict[str, Any], split: str) -> dict[str, Any]:
    summary = report["by_split"][split]
    counts = summary["counts"]
    records = [r for r in report["records"] if r["split"] == split]
    present = [r for r in records if r["expected"] is not None]
    return {
        "fields": summary["total"], "correct": summary["correct"], "accuracy": summary["accuracy"],
        "non_null_fields": len(present),
        "non_null_accuracy": sum(r["status"] == "correct" for r in present) / len(present) if present else None,
        "wrong": counts.get("wrong", 0), "missing": counts.get("missing", 0),
        "hallucinated": counts.get("hallucinated", 0),
        "by_field": {field: {key: entry[key] for key in ("total", "correct", "accuracy")}
                     | {"hallucinated": entry["counts"].get("hallucinated", 0)}
                     for field, entry in summary["by_field"].items() if entry["total"]},
    }


@app.function(image=image, cpu=2.0, memory=4096, timeout=1800, volumes={"/recvol": volume})
def score_shapes(root: str, predictions: list[dict[str, Any]]) -> dict[str, Any]:
    """Whole-field scores per shape, per random-family bucket and per role, with what the score cannot see."""
    sys.path.insert(0, f"{REPO}/src")
    from training.dataset import SCORED_OUTCOMES, SPLIT_OF_ROLE
    from training.evaluation import evaluate_field_values

    screens = {s.id: s for s in read_shape_corpus(Path(root)) if s.practice}
    truth = read_shape_values(Path(root))
    role_of = {s.practice: s.role for s in screens.values()}
    dropped = [{**d, "role": role_of[d["practice"]]} for d in read_shape_dropped(Path(root))]
    read = {row["id"]: row for row in predictions}
    if set(read) != set(screens):
        raise ValueError("The readings do not cover the practice screenshots of the set")
    split_role = {SPLIT_OF_ROLE[role]: role for role in ROLES}
    examples: dict[str, dict[str, Any]] = {}
    unscored: dict[str, Counter[str]] = {}
    for screen_id, screen in screens.items():
        rows = {row["field"]: row for row in truth.get(screen_id, [])}
        values = {field: row["value"] or None for field, row in rows.items() if row["outcome"] in SCORED_OUTCOMES}
        examples[screen_id] = {"id": screen_id, "practice": screen.practice, "split": SPLIT_OF_ROLE[screen.role],
                               "words": [], "values": values}
        emitted = [field for field in read[screen_id]["fields"] if field not in values]
        unscored[screen_id] = Counter("clipped" if field in rows else "no_row" for field in emitted)

    def panel(ids: list[str]) -> dict[str, Any]:
        """The scores of these screenshots per role, and the states of their shapes the windows could not show."""
        shapes = {screens[i].shape for i in ids}
        report = evaluate_field_values([examples[i] for i in ids],
                                       {i: {"fields": read[i]["fields"], "abstained": []} for i in ids})
        out: dict[str, Any] = {"screens": len(ids)}
        for split, role in split_role.items():
            mine = [i for i in ids if examples[i]["split"] == split]
            if not mine:
                continue
            out[role] = {
                **_compact(report, split), "screens": len(mine),
                "unscored_values": dict(sum((unscored[i] for i in mine), Counter())),
                "status": dict(Counter(read[i]["status"] for i in mine)),
                "median_seconds": statistics.median(read[i]["seconds"] for i in mine),
                "dropped": dict(Counter(d["kind"] for d in dropped if d["shape"] in shapes and d["role"] == role)),
            }
        return out

    by_shape: dict[str, list[str]] = defaultdict(list)
    width_cells: dict[str, list[str]] = defaultdict(list)
    aspect_cells: dict[str, list[str]] = defaultdict(list)
    for screen_id, screen in screens.items():
        by_shape[screen.shape].append(screen_id)
        if screen.family == RANDOM:
            width_cells[width_bucket(screen.size[0])].append(screen_id)
            aspect_cells[aspect_bucket(screen.size)].append(screen_id)

    def cells(groups: dict[str, list[str]]) -> dict[str, Any]:
        return {bucket: {"sizes": len({screens[i].shape for i in ids}),
                         "practices": len({screens[i].practice for i in ids}), **panel(ids)}
                for bucket, ids in sorted(groups.items())}

    order = sorted(by_shape, key=lambda shape: (shape != "control", shape.startswith("random-"), shape))
    shapes = {shape: {"family": screens[by_shape[shape][0]].family, "pixels": list(screens[by_shape[shape][0]].size),
                      **panel(by_shape[shape])} for shape in order}
    full = evaluate_field_values(list(examples.values()),
                                 {i: {"fields": read[i]["fields"], "abstained": []} for i in examples})
    errors = [[r["id"], r["field"], r["expected"], r["predicted"], r["status"]]
              for r in full["records"] if r["status"] not in {"correct", "correct_null"}]
    return {
        "metric_version": full["metric_version"], "complete": full["complete"], "shapes": shapes,
        "random_buckets": {"width": cells(width_cells), "aspect": cells(aspect_cells)},
        "dropped": dropped,
        "failed_reads": [[row["id"], row["error"]] for row in predictions if row["status"] == "ERROR"],
        "errors": errors,
    }


def _line(name: str, panel: dict[str, Any]) -> list[str]:
    lines = []
    for role in ROLES:
        cell = panel.get(role)
        if cell is None:
            continue
        accuracy = "-" if cell["accuracy"] is None else f"{100 * cell['accuracy']:.1f}%"
        non_null = "-" if cell["non_null_accuracy"] is None else f"{100 * cell['non_null_accuracy']:.1f}%"
        extra = cell["unscored_values"]
        not_ok = {key: count for key, count in cell["status"].items() if key != "OK"}
        lines.append(f"{name:22} {role:9} {cell['screens']:5} {cell['fields']:6} {accuracy:>7} {non_null:>7} "
                     f"{cell['hallucinated']:5} {extra.get('clipped', 0):5} {extra.get('no_row', 0):5} "
                     f"{sum(cell['dropped'].values()):5} {cell['median_seconds']:5.1f}  {not_ok or ''}")
    return lines


def _sha256_files(paths: list[Path], base: Path) -> dict[str, str]:
    import hashlib

    found = {}
    for path in paths:
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            for block in iter(lambda: stream.read(1 << 20), b""):
                digest.update(block)
        found[path.relative_to(base).as_posix()] = digest.hexdigest()
    return found


@app.function(image=image, cpu=1.0, memory=8192, timeout=6 * 3600, volumes={"/recvol": results_volume})
def fidi_check_run(run: str, first_jobs: int) -> str:
    """The whole read on Modal, written to a new folder of the volume with the sha256 of the app files and models it
    ran: it outlives the local client (modal run --detach). ``first_jobs`` > 0 reads only that many jobs."""
    out = FIDI_STORE / run
    results_volume.reload()
    if out.exists():
        raise FileExistsError(f"{out} exists: a run is written once")
    repo = Path(REPO)
    sources = _sha256_files([repo / "src" / "edge-agent" / name for name in EDGE_SOURCES]
                            + sorted(p for p in (repo / "models").rglob("*") if p.is_file()), repo)
    plan = plan_fidi_jobs.remote(SCREENS_PER_JOB)
    jobs = plan["jobs"][:first_jobs] if first_jobs else plan["jobs"]
    print(f"Reading {sum(len(ids) for _, ids in jobs)} Gestione Fidi screenshots in {len(jobs)} jobs", flush=True)
    results = list(read_fidi_views.starmap(jobs, return_exceptions=True))
    failed = [f"job {index}: {result}" for index, result in enumerate(results) if isinstance(result, BaseException)]
    out.mkdir(parents=True)
    doc = {"run": run, "panels": FIDI_PANELS, "sources": sources, "jobs": len(jobs), "failed_jobs": failed,
           "v2_left_out_by_manifest": plan["v2_left_out_by_manifest"],
           "records": [row for batch in results if not isinstance(batch, BaseException) for row in batch]}
    (out / "records.json").write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    results_volume.commit()
    if failed:
        raise RuntimeError(f"{len(failed)} of {len(jobs)} jobs failed:\n" + "\n\n".join(failed))
    return str(out / "records.json")


LOTS = {"control": CONTROL_LOT, "test": TEST_LOT}


@app.function(image=image, cpu=1.0, memory=8192, timeout=6 * 3600, volumes={"/recvol": results_volume})
def lot_lines_run(name: str) -> dict[str, Any]:
    """read_lines() on every Gestione Fidi screenshot of a random lot, written once to the lot's measurement folder
    with the sha256 of the reader, its models and this script. A sealed lot needs its preregistration first."""
    lot = LOTS[name]
    sealed = lot.marker in SEALED
    folder = Path(LOT_MEASURE) / Path(lot.root).name
    out = folder / "ocr-lines.json"
    results_volume.reload()
    if out.exists():
        raise FileExistsError(f"{out} exists: a lot's lines are read once")
    if sealed and not (folder / "preregistration.json").is_file():
        raise FileNotFoundError(f"Preregister the sealed lot first: {folder / 'preregistration.json'}")
    repo = Path(REPO)
    sources = _sha256_files([repo / "src" / "edge-agent" / file for file in EDGE_SOURCES]
                            + sorted(p for p in (repo / "models").rglob("*") if p.is_file()), repo)
    sources["tools/modal_shape_extraction.py"] = _sha256_files([Path(__file__)], Path(__file__).parent)[Path(__file__).name]
    ids = [s.id for s in read_shape_corpus(Path(lot.root), unseal=sealed) if s.label in FIDI_LABELS]
    jobs = [(lot.root, ids[i:i + SCREENS_PER_JOB], sealed) for i in range(0, len(ids), SCREENS_PER_JOB)]
    print(f"Reading the lines of {len(ids)} Gestione Fidi screenshots of {lot.root} in {len(jobs)} jobs", flush=True)
    rows = [row for batch in read_lines.starmap(jobs) for row in batch]
    folder.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"root": lot.root, "marker": lot.marker, "sources": sources, "screens": rows},
                              ensure_ascii=False), encoding="utf-8")
    results_volume.commit()
    return {"path": str(out), "screens": len(rows), "sources": sources}


@app.function(image=image, cpu=1.0, memory=8192, timeout=900, volumes={"/recvol": volume})
def fetch_fidi_run(run: str) -> dict[str, Any]:
    volume.reload()
    return json.loads((FIDI_STORE / run / "records.json").read_text(encoding="utf-8"))


@app.local_entrypoint()
def main(root: str = SHAPES_ROOT, lines_role: str = "", practices: int = 0, lines_root: str = "",
         fidi_check: bool = False, fidi_jobs: int = 0, fidi_report: str = "", lot_lines: str = "") -> None:
    if lot_lines:
        if lot_lines not in LOTS:
            raise SystemExit(f"--lot-lines must be one of {', '.join(LOTS)}")
        call = lot_lines_run.spawn(lot_lines)
        print(f"Lines of the {lot_lines} lot: Modal call {call.object_id}. If this client stops, the run goes on "
              f"(--detach)", flush=True)
        done = call.get()
        print(json.dumps({key: done[key] for key in ("path", "screens")}))
        return
    if fidi_check:
        run = time.strftime("%Y%m%dT%H%M%S", time.gmtime()) + (f"-smoke-{fidi_jobs}" if fidi_jobs else "")
        call = fidi_check_run.spawn(run, fidi_jobs)
        print(f"Fidi check run {run}: {FIDI_STORE / run}. Modal call: {call.object_id}. If this client stops, the run "
              f"goes on (--detach); score it later with --fidi-report {run}", flush=True)
        call.get()
        _fidi_report(run)
        return
    if fidi_report:
        _fidi_report(fidi_report)
        return
    if lines_role:
        _view_lines(lines_role, practices, lines_root)
        return
    jobs = plan_jobs.remote(root, SCREENS_PER_JOB)
    print(f"Reading {sum(map(len, jobs))} screenshots of {root} in {len(jobs)} jobs", flush=True)
    results = list(read_screens.starmap([(root, ids) for ids in jobs], return_exceptions=True))
    failed = [f"job {index}: {result}" for index, result in enumerate(results) if isinstance(result, BaseException)]
    if failed:
        raise SystemExit(f"{len(failed)} of {len(jobs)} reading jobs failed:\n" + "\n\n".join(failed))
    report = score_shapes.remote(root, [row for batch in results for row in batch])
    out = output_path("extraction-by-shape", root)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"corpus": SHAPES_MARKER, "root": root, **report}, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    header = (f"{'':22} {'role':9} {'scr':>5} {'fields':>6} {'acc':>7} {'nonnull':>7} {'hall':>5} {'clip':>5} "
              f"{'norow':>5} {'drop':>5} {'s/scr':>5}  status")
    print(f"Shapes (scr: screenshots; clip / norow: values given for a clipped field / a field with no row; "
          f"drop: states the window could not show)\n{header}")
    for shape, panel in report["shapes"].items():
        if panel["family"] != RANDOM:
            print("\n".join(_line(shape, panel)))
    for axis, groups in report["random_buckets"].items():
        print(f"\nRandom family by {axis}\n{header}")
        for bucket, panel in groups.items():
            print("\n".join(_line(f"{bucket} ({panel['sizes']} sizes)", panel)))
    print(f"\nFailed reads: {len(report['failed_reads'])}. Wrote {out}")


def _view_lines(role: str, practices: int, root: str = "") -> None:
    if role not in VIEW_ROOTS:
        raise SystemExit(f"--lines-role must be one of {', '.join(VIEW_ROOTS)}: the test practices stay closed")
    root = root or VIEW_ROOTS[role]
    jobs = plan_view_jobs.remote(root, role, practices, SCREENS_PER_JOB)
    print(f"Reading the lines of {sum(map(len, jobs))} screenshots of {root} ({role}) in {len(jobs)} jobs", flush=True)
    results = list(read_lines.starmap([(root, ids) for ids in jobs], return_exceptions=True)) if jobs else []
    failed = [f"job {index}: {result}" for index, result in enumerate(results) if isinstance(result, BaseException)]
    if failed:
        raise SystemExit(f"{len(failed)} of {len(jobs)} reading jobs failed:\n" + "\n\n".join(failed))
    out = output_path(f"ocr-lines-{role}", root)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"root": root, "role": role, "screens": [row for batch in results for row in batch]},
                              ensure_ascii=False), encoding="utf-8")
    print(f"Wrote {out}")


def _fidi_report(run: str) -> None:
    """Score a written run locally: nothing is read again."""
    from tools.fidi_text_check import (  # puts src/edge-agent on the path
        confusions, false_tooltips, group_by_text, tooltip_problems, unclassified_matches,
    )
    from text_views import OTHER_GUARANTEE, fidi_screen, fidi_view

    doc = fetch_fidi_run.remote(run)
    records = doc["records"]
    lines_out = output_path(f"fidi-lines-controllo-{run}", SHAPES_ROOT)
    lines_out.parent.mkdir(parents=True, exist_ok=True)
    lines_out.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")

    with_view = [r for r in records if r["fidi_view"] is not None]
    false = false_tooltips(records)
    report = {
        "run": run, "panels": FIDI_PANELS, "sources": doc["sources"], "failed_jobs": doc["failed_jobs"],
        "v2_left_out_by_manifest": doc["v2_left_out_by_manifest"],
        "frames": dict(Counter(f"{r['panel']} {r['label']}" for r in records)),
        "status": dict(Counter(r["status"] for r in records)),
        "errors": [[r["id"], r["error"]] for r in records if r["error"]],
        "rule_disagrees_on_modal": [r["id"] for r in records if not r["rule_agrees"]],
        "rule_disagrees_on_stored_lines": [r["id"] for r in with_view if fidi_screen(r["lines"]) != r["fidi_view"]],
        "other_guarantee_by_label": dict(Counter(r["label"] for r in with_view
                                                 if fidi_view(r["lines"]) == OTHER_GUARANTEE)),
        "confusion": confusions(records),
        "false_tooltips": {"groups": group_by_text(false), "rows": false},
        "unclassified_matches": unclassified_matches(records),
        "tooltip_problems": tooltip_problems(records),
    }
    out = output_path(f"fidi-text-check-{run}", SHAPES_ROOT)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({key: report[key] for key in ("v2_left_out_by_manifest", "frames", "status",
                                                    "rule_disagrees_on_modal", "rule_disagrees_on_stored_lines",
                                                    "other_guarantee_by_label")}, indent=1))
    print(f"false tooltips: {len(false)} lines in {len(report['false_tooltips']['groups'])} texts; unclassified: "
          f"{len(report['unclassified_matches'])}; tooltip problems: {len(report['tooltip_problems'])}. Wrote {out}")
