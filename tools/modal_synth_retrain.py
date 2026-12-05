"""Capture native HD emulator screenshots and build the OCRia-nano + LiLT datasets on Modal.

Stages (each persists its outputs on Modal volumes ``ocria-nano-train`` and ``bper-lilt-spike``):
    modal run tools/modal_synth_retrain.py --stage capture
    modal run tools/modal_synth_retrain.py --stage ocr-dataset --rec-run h-x1.5-w1-s0
    modal run tools/modal_synth_retrain.py --stage eval-baseline
    modal run tools/modal_synth_retrain.py --stage train-lilt
    modal run tools/modal_synth_retrain.py --stage download --rec-run h-x1.5-w1-s0 --lilt-dir <remote_dir>
    modal run tools/modal_synth_retrain.py --stage shapes-smoke     # 2 control practices, every shape, own root
    modal run tools/modal_synth_retrain.py --stage shapes-capture   # tools/window_shape_corpus.py test set (v2)
    modal run tools/modal_synth_retrain.py --stage shapes-train-smoke    # 2 training practices, training contract
    modal run tools/modal_synth_retrain.py --stage shapes-train-capture  # the training set (emulator-shapes-train-v1)
    modal run tools/modal_synth_retrain.py --stage lot-control-smoke    # 3 control practices at their lot sizes
    modal run tools/modal_synth_retrain.py --stage lot-control-capture  # CONTROL_LOT: control practices, 90 sizes
    modal run tools/modal_synth_retrain.py --stage lot-test-smoke       # 2 test practices, structure only
    modal run tools/modal_synth_retrain.py --stage lot-test-capture     # TEST_LOT, sealed
    modal run tools/modal_synth_retrain.py --stage lot-control-small-capture  # CONTROL_SMALL_LOT: under 1400 px

All browser rendering, OCR, alignment, dataset sealing, and GPU training run on Modal.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import os
import re
import socket
import subprocess
import sys
import tempfile
import time
import zipfile
from collections import Counter, defaultdict
from pathlib import Path, PurePosixPath
from typing import Any

import modal

from tools.emulator_hd_corpus import HD_MARKER, HD_ROOT, read_hd_corpus, validate_geometry

ROOT = Path(__file__).resolve().parents[1]
REPO = "/repo"
OCRIA_MODEL_DIR = "/root/.cache/liteparse/models/ocria-nano"
BASE_LILT_MODEL = "nielsr/lilt-xlm-roberta-base"
DEFAULT_REC_RUN = "h-x1.5-w1-s0"
DEFAULT_PROMOTED_LILT = "synth2_comb-h-x1.5-w1-s0-rw4_s7_e4048510ae85"
DEFAULT_REALONLY_LILT = "synth2_realonly-h-x1.5-w1-s0_s7_38e2bbc5aa17"
BASELINE_LILT_DIR = "model_5094c21c60b5febe"
REQUIRED_LILT_FILES = (
    "model.safetensors",
    "metrics.json",
    "training_log.json",
    "training_manifest.json",
    "validation_predictions.json",
)


def _find_rapidocr_models_dir() -> Path | None:
    """Locate local RapidOCR ONNX models across Windows (.venv-ocr/Lib) and POSIX (.venv-ocr/lib)."""
    candidates = [
        ROOT / ".venv-ocr" / "Lib" / "site-packages" / "rapidocr" / "models",
        *sorted((ROOT / ".venv-ocr" / "lib").glob("python*/site-packages/rapidocr/models")),
    ]
    return next((p for p in candidates if p.is_dir()), None)


LOCAL_RAPIDOCR_MODELS = _find_rapidocr_models_dir()
LOCAL_REC_PORT_SCRIPT = ROOT / "outputs" / "ocria-nano-bench" / "scripts" / "rec_port_modal.py"
LOCAL_OCR_REQUIREMENTS = ROOT / "requirements-ocr.txt"

PROFILES = (
    "bper-emulator/profiles/generated-set-01.json",
    "bper-emulator/profiles/generated-set-02.json",
)

# 15 stratified synthetic validation practices (held out from BOTH Stage A rec training and Stage B LiLT training).
# Covers: all 3 TypeCodes (BMB/BMS/BMM), all states (LAV/APP/ABB/SOSP/ATT), B/V/BM/BC evidences, 6 CONSAP,
# 13 Scheda Privati (indeterminato, determinato, autonomo, pensionato, registered & NON CENSITO, 0/1/2 outgoings).
VAL_SYNTH_PRACTICES: tuple[str, ...] = (
    "sim-013", "sim-014", "sim-018", "sim-021", "sim-040", "sim-045", "sim-052", "sim-064",
    "tip-05", "tip-08", "tip-14",
    "gen-003", "gen-019",
    "gen2-004", "gen2-036",
)
TEST_SYNTH_PRACTICES = (
    "sim-004", "sim-010", "sim-023", "sim-032", "sim-049", "sim-058",
    "tip-02", "tip-07", "tip-11",
    "gen-004", "gen-012", "gen-032",
    "gen2-007", "gen2-021", "gen2-032",
)

SEGOE_AS_SELAWIK = (
    "<?xml version='1.0'?><!DOCTYPE fontconfig SYSTEM 'fonts.dtd'><fontconfig><alias binding='same'>"
    "<family>Segoe UI</family><prefer><family>Selawik</family></prefer></alias></fontconfig>"
)

app = modal.App("bper-synth-retrain-v2")
rec_vol = modal.Volume.from_name("ocria-nano-train", create_if_missing=False)
lilt_vol = modal.Volume.from_name("bper-lilt-spike", create_if_missing=False)

browser_image = (
    modal.Image.debian_slim(python_version="3.12")
    .apt_install("curl", "ca-certificates", "unzip", "fontconfig")
    .run_commands(
        "curl -fsSL https://deb.nodesource.com/setup_22.x | bash -",
        "apt-get install -y nodejs",
        "npm install -g playwright@1.55.0",
        "npx playwright install --with-deps chrome",
        "curl -fsSL -o /tmp/selawik.zip https://github.com/microsoft/Selawik/releases/download/1.01/Selawik_Release.zip",
        "unzip -o -j /tmp/selawik.zip '*.ttf' -d /usr/share/fonts/truetype/selawik",
        f"echo \"{SEGOE_AS_SELAWIK}\" > /etc/fonts/local.conf",
        "fc-cache -f && fc-match 'Segoe UI'",
    )
    .pip_install("Pillow>=10.0.0")
    .env({"PLAYWRIGHT_MODULE": "/usr/lib/node_modules/playwright"})
    .add_local_dir(str(ROOT / "bper-emulator"), f"{REPO}/bper-emulator", ignore=["**/__pycache__/**"])
    .add_local_dir(str(ROOT / "src" / "training"), f"{REPO}/src/training", ignore=["**/__pycache__/**"])
    .add_local_dir(str(ROOT / "src" / "extraction"), f"{REPO}/src/extraction", ignore=["**/__pycache__/**"])
    .add_local_python_source("tools.emulator_hd_corpus")
    .add_local_python_source("tools.window_shape_corpus", "tools.dino_router_benchmark", "tools.content_labels")
)


def _build_ocr_image() -> modal.Image:
    img = modal.Image.debian_slim(python_version="3.13").apt_install("libgl1", "libglib2.0-0")
    if LOCAL_OCR_REQUIREMENTS.is_file():
        img = img.pip_install_from_requirements(str(LOCAL_OCR_REQUIREMENTS))
    else:
        img = img.pip_install("rapidocr", "onnxruntime", "Pillow>=10.0.0", "numpy", "omegaconf")
    if LOCAL_RAPIDOCR_MODELS is not None:
        img = img.add_local_dir(str(LOCAL_RAPIDOCR_MODELS), "/opt/rapidocr-models", copy=True).run_commands(
            "python -c \"import pathlib, shutil, rapidocr; "
            "target = pathlib.Path(rapidocr.__file__).parent / 'models'; "
            "[shutil.copy2(f, target / f.name) for f in pathlib.Path('/opt/rapidocr-models').glob('*.onnx')]\""
        )
    return (
        img.pip_install("liteparse")
        .run_commands("lit models pull ocria-nano")
        .add_local_dir(str(ROOT / "src" / "training"), "/root/training", ignore=["**/__pycache__/**"])
        .add_local_python_source("tools.emulator_hd_corpus")
    )


def _build_rec_train_image() -> modal.Image:
    img = (
        modal.Image.debian_slim(python_version="3.12")
        .pip_install("liteparse", "onnx", "onnxruntime", "torch", "numpy", "pillow")
        .run_commands("lit models pull ocria-nano")
    )
    if LOCAL_REC_PORT_SCRIPT.is_file():
        img = img.add_local_file(str(LOCAL_REC_PORT_SCRIPT), "/root/rec_port_modal.py")
    return img


ocr_image = _build_ocr_image()

seal_image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install("Pillow>=10.0.0", "numpy", "pandas", "openpyxl>=3.1.2", "python-dotenv",
                 "langchain-core", "langchain-openai", "langchain-google-genai", "openai>=1.51.0")
    .add_local_dir(str(ROOT / "prompts"), f"{REPO}/prompts")
    .add_local_dir(str(ROOT / "src" / "training"), f"{REPO}/src/training", ignore=["**/__pycache__/**"])
    .add_local_dir(str(ROOT / "src" / "extraction"), f"{REPO}/src/extraction", ignore=["**/__pycache__/**"])
    .add_local_file(str(ROOT / "src" / "prompt_store.py"), f"{REPO}/src/prompt_store.py")
    .add_local_python_source("tools.emulator_hd_corpus")
)

rec_train_image = _build_rec_train_image()
rec_train_image = rec_train_image.add_local_python_source("tools.emulator_hd_corpus")

lilt_image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install("torch==2.12.0", "transformers==5.15.0", "tokenizers==0.22.2", "huggingface_hub")
    .run_commands(
        "python -c \"from huggingface_hub import snapshot_download; from pathlib import Path; "
        f"p = snapshot_download('{BASE_LILT_MODEL}', "
        "allow_patterns=['config.json', '*.safetensors', 'tokenizer.json', 'tokenizer_config.json', 'special_tokens_map.json']); "
        "Path('/base-path.txt').write_text(p)\""
    )
    .add_local_dir(str(ROOT / "src" / "training"), "/root/training", ignore=["**/__pycache__/**"])
    .add_local_python_source("tools.emulator_hd_corpus")
)


# ============================================================
# Pure validation, serialization, and archive helpers
# ============================================================


def _validate_safe_name(value: str, label: str) -> str:
    """Reject empty names, dot segments, and POSIX/Windows separators to prevent path traversal."""
    if not value or value in (".", "..") or "/" in value or "\\" in value or ".." in value:
        raise ValueError(f"Unsafe {label}: {value!r}")
    return value


def _write_crop_shard(path: Path, rows: list[tuple[str, bytes, str]]) -> None:
    """Write (name, png_bytes, label) crop rows as a data-only ZIP archive (no pickle)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    index: list[dict[str, str]] = []
    with zipfile.ZipFile(tmp, "w", compression=zipfile.ZIP_STORED) as archive:
        for i, (name, png_bytes, label) in enumerate(rows):
            member = f"crops/{i:06d}.png"
            archive.writestr(member, png_bytes)
            index.append({"name": name, "file": member, "label": label})
        archive.writestr("index.json", json.dumps(index, ensure_ascii=False))
    os.replace(tmp, path)


def _read_crop_shard(path: Path) -> list[tuple[str, bytes, str]]:
    """Read (name, png_bytes, label) crop rows from a data-only ZIP archive."""
    with zipfile.ZipFile(path, "r") as archive:
        index = json.loads(archive.read("index.json").decode("utf-8"))
        return [(row["name"], archive.read(row["file"]), row["label"]) for row in index]


def _csv_text(header: list[str], rows: list[list[str]]) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf, delimiter=";", lineterminator="\r\n")
    writer.writerow(header)
    writer.writerows(rows)
    return buf.getvalue()


def _write_csv(path: Path, header: list[str], rows: list[list[str]]) -> str:
    text = _csv_text(header, rows)
    path.write_text(text, encoding="utf-8-sig")
    return text


def _normalize_truth_rows(screen_id_str: str, raw_rows: list[dict[str, Any]], label_of: dict[str, str]) -> list[list[str]]:
    seen_fields: set[str] = set()
    normalized: list[list[str]] = []
    for row in raw_rows:
        key = row["field"]
        if key not in label_of or key in seen_fields:
            continue
        seen_fields.add(key)
        val, outcome = row["value"], row["outcome"]
        if outcome in ("TRASCRITTO", "PARZIALE") and not val:
            outcome, val = "VUOTO", ""
        elif outcome == "VUOTO":
            val = ""
        normalized.append([screen_id_str, label_of[key], key, val, outcome])
    return normalized


def _lilt_run_id(
    run_tag: str, dataset_sha: str, *, seed: int, epochs: int, variants: int, synth_variants: int,
    real_weight: int, batch_size: int, accumulation_steps: int, patience: int,
) -> str:
    digest = hashlib.sha256(json.dumps(
        {"base_model": BASE_LILT_MODEL, "tag": run_tag, "ds": dataset_sha, "seed": seed,
         "epochs": epochs, "variants": variants, "synth_variants": synth_variants,
         "real_weight": real_weight, "batch_size": batch_size, "acc": accumulation_steps,
         "patience": patience},
        sort_keys=True,
    ).encode("utf-8")).hexdigest()[:12]
    return f"synth2_{run_tag}_s{seed}_{digest}"


def _is_lilt_run_complete(dest: Path, *, has_val_synth: bool) -> bool:
    needed = list(REQUIRED_LILT_FILES)
    if has_val_synth:
        needed.append("val_synth_predictions.json")
    return all((dest / fname).is_file() for fname in needed)


def _resolve_eval_real_test_models(rec_run: str, lilt_dir: str, realonly_lilt_dir: str) -> tuple[str, str | None]:
    """Refuse silently pairing a new rec_run with hardcoded h-x1.5-w1-s0 checkpoints."""
    if not lilt_dir:
        if rec_run != DEFAULT_REC_RUN:
            raise ValueError(f"--lilt-dir is required for --stage eval-real-test when --rec-run is {rec_run!r}")
        lilt_dir = DEFAULT_PROMOTED_LILT
    if not realonly_lilt_dir and rec_run == DEFAULT_REC_RUN:
        realonly_lilt_dir = DEFAULT_REALONLY_LILT
    return lilt_dir, (realonly_lilt_dir or None)


def _stream_to_temp(dest: Path, blocks: Any) -> tuple[Path, str]:
    tmp = dest.with_name(dest.name + ".tmp")
    digest = hashlib.sha256()
    with tmp.open("wb") as stream:
        for block in blocks:
            stream.write(block)
            digest.update(block)
    return tmp, digest.hexdigest()


def _download_artifacts(rec_v: Any, lilt_v: Any, rec_run: str, lilt_dir: str, dest: Path) -> None:
    """Download OCRia-nano + LiLT weights with path-traversal checks, atomic rename, and SHA-256 verification."""
    _validate_safe_name(rec_run, "rec_run")
    _validate_safe_name(lilt_dir, "lilt_dir")
    rec_dest = dest / "ocria-nano-rec"
    lilt_dest = dest / "lilt"
    rec_dest.mkdir(parents=True, exist_ok=True)
    lilt_dest.mkdir(parents=True, exist_ok=True)

    meta_tmp, _ = _stream_to_temp(rec_dest / "meta.json", rec_v.read_file(f"{rec_run}/meta.json"))
    onnx_tmp, onnx_sha = _stream_to_temp(rec_dest / "rec_latin.onnx", rec_v.read_file(f"{rec_run}/rec_latin.onnx"))
    try:
        meta = json.loads(meta_tmp.read_text(encoding="utf-8"))
        expected_sha = meta.get("sha256")
        if expected_sha and onnx_sha != expected_sha:
            raise ValueError(f"rec_latin.onnx SHA-256 mismatch: got {onnx_sha}, expected {expected_sha}")
        os.replace(meta_tmp, rec_dest / "meta.json")
        os.replace(onnx_tmp, rec_dest / "rec_latin.onnx")
    except Exception:
        meta_tmp.unlink(missing_ok=True)
        onnx_tmp.unlink(missing_ok=True)
        raise

    for entry in lilt_v.listdir(lilt_dir):
        if entry.type.name == "DIRECTORY":
            continue
        name = _validate_safe_name(PurePosixPath(entry.path).name, "remote model filename")
        tmp, _ = _stream_to_temp(lilt_dest / name, lilt_v.read_file(f"{lilt_dir}/{name}"))
        try:
            os.replace(tmp, lilt_dest / name)
        except Exception:
            tmp.unlink(missing_ok=True)
            raise


# ============================================================
# Shared helpers (inside Modal containers)
# ============================================================


def _line_preprocess(grey: Any, rng: Any = None, stretch: float = 1.5, video: bool = False) -> Any:
    """Identical preprocessing to rec_train_modal._line (height 32, stretch 1.5, video JPEG/blur on 60% synth)."""
    import numpy as np
    from PIL import Image, ImageFilter

    if rng is not None and video and rng.random() < 0.6:
        picture = Image.fromarray(grey)
        if rng.random() < 0.5:
            picture = picture.filter(ImageFilter.GaussianBlur(float(rng.uniform(0.2, 0.6))))
        buffer = io.BytesIO()
        picture.save(buffer, "JPEG", quality=int(rng.uniform(35, 90)))
        grey = np.asarray(Image.open(io.BytesIO(buffer.getvalue())))
    if rng is not None:
        top, bottom, left, right = rng.integers(0, 4, size=4)
        grey = np.pad(grey, ((top, bottom), (left, right)), mode="edge")
        grey = np.clip(grey.astype(np.float32) * rng.uniform(0.85, 1.15) + rng.uniform(-12, 12), 0, 255).astype(np.uint8)
    picture = Image.fromarray(grey)
    width = min(4096, max(8, round(picture.width * 32 / max(1, picture.height) * stretch)))
    picture = picture.resize((width, 32), Image.Resampling.BOX if picture.height > 32 else Image.Resampling.BILINEAR)
    return np.asarray(picture, dtype=np.float32) / 127.5 - 1.0


def _pack_lines(lines: list[Any]) -> Any:
    import numpy as np

    width = -(-max(line.shape[1] for line in lines) // 128) * 128
    x = np.ones((len(lines), 1, 32, width), np.float32)
    for row, line in enumerate(lines):
        x[row, 0, :, :line.shape[1]] = line
    return x


def _decode_ctc(ids: Any, width: int, stride: int, chars: list[str]) -> str:
    text, previous = "", 0
    for step in range(min(width // stride, len(ids))):
        code = int(ids[step])
        if code and code != previous and code - 1 < len(chars):
            text += chars[code - 1]
        previous = code
    return text


def _serve_simulator(port: int) -> subprocess.Popen[bytes]:
    cmd = [
        sys.executable, "bper-emulator/serve_bper_simulator.py",
        "--db", f"/tmp/synth-{port}.sqlite3", "--port", str(port),
    ]
    for profile in PROFILES:
        cmd.extend(["--profiles", profile])
    with tempfile.TemporaryFile() as logs:
        proc = subprocess.Popen(cmd, cwd=REPO, stdout=logs, stderr=subprocess.STDOUT)
        for _ in range(150):
            with socket.socket() as probe:
                if probe.connect_ex(("127.0.0.1", port)) == 0:
                    return proc
            if proc.poll() is not None:
                break
            time.sleep(0.2)
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=5)
        logs.seek(0)
        errors = logs.read()
    raise RuntimeError(f"Simulator did not start on port {port}: {errors.decode(errors='replace')}")


# ============================================================
# Stage 1: Parallel native HD Chrome capture on Modal
# ============================================================


@app.function(image=browser_image, cpu=2.0, memory=4096, timeout=600)
def capture_smoke(practices: list[str]) -> dict[str, Any]:
    """Dry-run capture on 2 practices to verify wide zoom, distractors, 10-col soggetti, and Scheda Privati."""
    from PIL import Image

    port = 8765
    server = _serve_simulator(port)
    with tempfile.TemporaryDirectory(prefix="smoke-") as tmp_dir:
        work = Path(tmp_dir)
        try:
            cmd = [
                "node", "bper-emulator/capture_training_archive.cjs",
                "--url", f"http://127.0.0.1:{port}",
                "--out", str(work),
                "--practices", ",".join(practices),
                "--native-hd",
            ]
            done = subprocess.run(cmd, cwd=REPO, capture_output=True, text=True)
            if done.returncode != 0:
                raise RuntimeError(f"Smoke failed:\n{done.stdout}\n{done.stderr}")
        finally:
            server.terminate()
            server.wait(timeout=10)
        meta = json.loads((work / "shard.json").read_text(encoding="utf-8"))
        summary = []
        for s in meta["screens"]:
            with Image.open(work / s["file"]) as im:
                w, h = im.size
            summary.append({
                "screen": s["screen"], "geom": s["geometry"], "kind": s["kind"], "size": [w, h],
                "trascritto": [r["field"] for r in s["rows"] if r["outcome"] == "TRASCRITTO"],
                "vuoto": [r["field"] for r in s["rows"] if r["outcome"] == "VUOTO"],
                "parziale": [r["field"] for r in s["rows"] if r["outcome"] == "PARZIALE"],
                "text_len": len((work / s["text_file"]).read_text(encoding="utf-8")),
            })
        return {"stdout": done.stdout.strip(), "count": len(summary), "screens": summary}


@app.function(image=browser_image, cpu=2.0, memory=4096, timeout=1800, volumes={"/recvol": rec_vol})
def capture_shard(shard_idx: int, practices: list[str]) -> dict[str, Any]:
    """Capture native HD Chrome screenshots for one shard of synthetic practices."""
    from PIL import Image

    port = 8765
    server = _serve_simulator(port)
    with tempfile.TemporaryDirectory(prefix=f"cap-{shard_idx}-") as tmp_dir:
        work = Path(tmp_dir)
        try:
            cmd = [
                "node", "bper-emulator/capture_training_archive.cjs",
                "--url", f"http://127.0.0.1:{port}",
                "--out", str(work),
                "--practices", ",".join(practices),
                "--native-hd",
            ]
            done = subprocess.run(cmd, cwd=REPO, capture_output=True, text=True)
            if done.returncode != 0:
                raise RuntimeError(f"Shard {shard_idx} failed:\n{done.stdout}\n{done.stderr}")
        finally:
            server.terminate()
            server.wait(timeout=10)

        meta = json.loads((work / "shard.json").read_text(encoding="utf-8"))
        if meta["source"] != HD_MARKER["source"]:
            raise ValueError("Unexpected screenshot provenance in Chrome capture")
        archive_dir = Path(HD_ROOT) / "archive"
        shard_meta_dir = Path(HD_ROOT) / "capture-shards"
        archive_dir.mkdir(parents=True, exist_ok=True)
        shard_meta_dir.mkdir(parents=True, exist_ok=True)
        for entry in meta["screens"]:
            src_img = work / entry["file"]
            dst_img = archive_dir / entry["file"]
            dst_img.parent.mkdir(parents=True, exist_ok=True)
            img_bytes = src_img.read_bytes()
            with Image.open(io.BytesIO(img_bytes)) as im:
                validate_geometry(entry["geometry"], im.size)
                entry["width"], entry["height"] = im.size
            dst_img.write_bytes(img_bytes)
            entry["sha256"] = hashlib.sha256(img_bytes).hexdigest()

            src_txt = work / entry["text_file"]
            dst_txt = archive_dir / entry["text_file"]
            dst_txt.parent.mkdir(parents=True, exist_ok=True)
            dst_txt.write_text(src_txt.read_text(encoding="utf-8"), encoding="utf-8")

        (shard_meta_dir / f"shard-{shard_idx:02d}.json").write_text(
            json.dumps(meta, ensure_ascii=False), encoding="utf-8",
        )
        rec_vol.commit()
        return {"shard": shard_idx, "practices": len(practices), "screens": len(meta["screens"])}


@app.function(image=browser_image, cpu=2.0, memory=4096, timeout=600, volumes={"/recvol": rec_vol})
def finalize_synthetic_archive(captured_shards: int, expected_keys: list[str]) -> dict[str, Any]:
    """Assemble pratiche.csv, schermate.csv, valori.csv, and screen_meta.json from capture shards."""
    sys.path.insert(0, f"{REPO}/src")
    from training.schema import vocabulary

    rec_vol.reload()
    fields_list, csv_to_schema = vocabulary()
    label_of = {key: label.strip() for label, key in csv_to_schema.items()}
    val_set = set(VAL_SYNTH_PRACTICES)
    test_set = set(TEST_SYNTH_PRACTICES)

    shard_dir = Path(HD_ROOT) / "capture-shards"
    archive_dir = Path(HD_ROOT) / "archive"
    all_screens: list[dict[str, Any]] = []
    for index in range(captured_shards):
        path = shard_dir / f"shard-{index:02d}.json"
        shard = json.loads(path.read_text(encoding="utf-8"))
        if shard["source"] != HD_MARKER["source"]:
            raise ValueError(f"Unexpected screenshot provenance: {path}")
        all_screens.extend(shard["screens"])
    all_screens.sort(key=lambda s: s["screen"])

    by_practice: dict[str, list[dict[str, Any]]] = defaultdict(list)
    valori_rows: list[list[str]] = []
    schermate_rows: list[list[str]] = []
    screen_meta: dict[str, dict[str, Any]] = {}
    by_geom: Counter[str] = Counter()
    by_kind: Counter[str] = Counter()

    for s in all_screens:
        validate_geometry(s["geometry"], (s["width"], s["height"]))
        by_practice[s["practice"]].append(s)
        by_geom[s["geometry"]] += 1
        by_kind[s["kind"]] += 1
        schermate_rows.append([
            s["screen"], s["practice"], s["page"], s["numero"], s["variant"],
            s["file"], s["sha256"], str(s["width"]), str(s["height"]),
        ])
        screen_meta[s["screen"].replace("/", "__")] = {
            "practice": s["practice"], "page": s["page"], "variant": s["variant"],
            "geometry": s["geometry"], "kind": s["kind"], "text_file": s["text_file"],
        }
        valori_rows.extend(_normalize_truth_rows(s["screen"], s["rows"], label_of))

    pratiche_rows: list[list[str]] = []
    if set(expected_keys) != by_practice.keys() or len(screen_meta) != len(all_screens):
        raise ValueError("The Chrome capture has missing practices or duplicate screens")
    role_of = {practice: "addestramento" for practice in by_practice}
    role_of.update(dict.fromkeys(val_set, "controllo"))
    role_of.update(dict.fromkeys(test_set, "test"))
    roles_by_hash: dict[str, str] = {}
    for screen in all_screens:
        role = role_of[screen["practice"]]
        if roles_by_hash.setdefault(screen["sha256"], role) != role:
            raise ValueError(f"Identical emulator screenshot crosses splits: {screen['screen']}")
    val_counts = Counter(r[0].split("/")[0] for r in valori_rows)
    for practice in sorted(by_practice):
        pratiche_rows.append([practice, role_of[practice], str(len(by_practice[practice])), str(val_counts[practice])])

    pratiche_csv = _write_csv(archive_dir / "pratiche.csv", ["Pratica", "Ruolo", "Schermate", "Valori"], pratiche_rows)
    schermate_csv = _write_csv(
        archive_dir / "schermate.csv",
        ["Schermata", "Pratica", "Pagina", "Numero", "Variante", "File", "SHA256", "Larghezza", "Altezza"],
        schermate_rows,
    )
    valori_csv = _write_csv(archive_dir / "valori.csv", ["Schermata", "Campo", "Chiave", "Valore", "Esito"], valori_rows)
    (archive_dir / "screen_meta.json").write_text(json.dumps(screen_meta, ensure_ascii=False, indent=1), encoding="utf-8")
    (archive_dir / "corpus.json").write_text(json.dumps(HD_MARKER), encoding="utf-8")
    rec_vol.commit()

    return {
        "practices": len(pratiche_rows),
        "train_practices": sum(1 for r in pratiche_rows if r[1] == "addestramento"),
        "val_synth_practices": sum(1 for r in pratiche_rows if r[1] == "controllo"),
        "test_practices": sum(1 for r in pratiche_rows if r[1] == "test"),
        "screens": len(schermate_rows),
        "values": len(valori_rows),
        "by_geometry": dict(by_geom),
        "by_kind": dict(by_kind),
        "pratiche_csv": pratiche_csv,
        "schermate_csv": schermate_csv,
        "valori_csv": valori_csv,
        "screen_meta": screen_meta,
    }


# ============================================================
# Window-shape test set: the same emulator states at the window shapes an operator can have
# ============================================================


@app.function(image=browser_image, cpu=2.0, memory=4096, timeout=1800, volumes={"/recvol": rec_vol})
def capture_shape_shard(
    root: str, shape: str, shard_idx: int, practices: list[str], home: bool, scroll_bottom: bool = False,
) -> dict[str, Any]:
    """Capture one shard of practices at one window shape, laid out natively by Chrome, into ``root``."""
    from PIL import Image

    from tools.window_shape_corpus import SHAPES_MARKER, screen_file, shape_family, shape_spec

    began = time.time()
    spec = shape_spec(shape)
    port = 8765
    server = _serve_simulator(port)
    with tempfile.TemporaryDirectory(prefix=f"shape-{shape}-{shard_idx}-") as tmp_dir:
        work = Path(tmp_dir)
        try:
            cmd = [
                "node", "bper-emulator/capture_training_archive.cjs",
                "--url", f"http://127.0.0.1:{port}",
                "--out", str(work),
                "--practices", ",".join(practices),
                "--native-hd", "--window-shape",
                "--viewport", f"{spec.viewport[0]}x{spec.viewport[1]}",
                "--scale", str(spec.scale),
                *(["--home"] if home else []),
                *(["--scroll-bottom"] if scroll_bottom else []),
            ]
            done = subprocess.run(cmd, cwd=REPO, capture_output=True, text=True)
            if done.returncode != 0:
                raise RuntimeError(f"Shape {shape} shard {shard_idx} failed:\n{done.stdout}\n{done.stderr}")
        finally:
            server.terminate()
            server.wait(timeout=10)

        meta = json.loads((work / "shard.json").read_text(encoding="utf-8"))
        if meta["source"] != SHAPES_MARKER["source"]:
            raise ValueError("Unexpected screenshot provenance in window-shape capture")
        for entry in meta["screens"]:
            img_bytes = (work / entry["file"]).read_bytes()
            with Image.open(io.BytesIO(img_bytes)) as im:
                entry["width"], entry["height"] = im.size
            practice = entry["practice"] or ""
            entry["file"] = screen_file(shape, practice, entry["screen"].rsplit("/", 1)[-1])
            entry.update(shape=shape, family=shape_family(shape), practice=practice,
                         screen=entry["file"].removesuffix(".png"), sha256=hashlib.sha256(img_bytes).hexdigest())
            del entry["text_file"]
            destination = Path(root) / entry["file"]
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(img_bytes)
        _write_json(Path(root) / "capture-shards" / f"{shape}-{shard_idx:02d}.json", meta)
        rec_vol.commit()
    return {"shape": shape, "shard": shard_idx, "practices": len(practices), "screens": len(meta["screens"]),
            "dropped": len(meta.get("dropped", [])), "seconds": round(time.time() - began)}


def _shape_issues(
    screens: list[dict[str, Any]], dropped: list[dict[str, Any]], roles: dict[str, str], marker: dict[str, Any],
) -> dict[str, list[str]]:
    """Sizes off the contract, states missing at some shape unless recorded as dropped, one image under two labels.

    States at the top are read against the control shape. A state scrolled to the bottom exists only where the page
    scrolls, so it is checked only against its own pair's top states.
    """
    from tools.content_labels import ROW_LABELLED, content_label
    from tools.window_shape_corpus import (
        BOTTOM, HOME_DIR, HOME_KIND, contract_shapes, home_shapes, shape_label, shape_spec,
    )

    kinds: dict[tuple[str, str], list[str]] = defaultdict(list)
    bottoms: dict[tuple[str, str], list[str]] = defaultdict(list)
    labels_of_image: dict[tuple[str, str, str], set[str]] = defaultdict(set)
    sizes = []
    for s in screens:
        (bottoms if s.get("scroll") == BOTTOM else kinds)[s["shape"], s["practice"]].append(s["kind"])
        if (label := shape_label(s["kind"])) is not None:
            labels_of_image[s["shape"], s["practice"] or HOME_DIR, s["sha256"]].add(label)
        if (s["width"], s["height"]) != shape_spec(s["shape"]).pixels:
            sizes.append(f"{s['screen']}: {s['width']}x{s['height']}")
    lost: dict[tuple[str, str], list[str]] = defaultdict(list)
    for d in dropped:
        if d.get("scroll") != BOTTOM:
            lost[d["shape"], d["practice"]].append(d["kind"])
    by_shape = contract_shapes(marker, list(roles))
    expected = {(shape, practice) for shape, practices in by_shape.items() for practice in practices}
    expected |= {(shape, "") for shape in home_shapes(marker, list(by_shape))}
    states = [f"{shape}/{practice or HOME_DIR}: missing" for shape, practice in sorted(expected - set(kinds))]
    states += [f"{shape}/{practice or HOME_DIR}: outside the contract" for shape, practice in sorted(set(kinds) - expected)]
    # The control shape must hold every state: it is the reference the other shapes are read against.
    states += [f"control/{practice}: dropped {kind}" for (shape, practice), found in sorted(lost.items())
               if shape == "control" for kind in found]
    for (shape, practice), found in sorted(kinds.items()):
        # The Home page has one state; the training set has no Home at control to read it against.
        reference = [HOME_KIND] if not practice else list(kinds.get(("control", practice), []))
        for kind in lost[shape, practice]:
            if kind in reference:
                reference.remove(kind)
            else:
                states.append(f"{shape}/{practice}: dropped {kind}, a state control does not have")
        if sorted(found) != sorted(reference):
            states.append(f"{shape}/{practice or HOME_DIR}: {sorted(found)} != control less drops {sorted(reference)}")
    for (shape, practice), found in sorted(bottoms.items()):
        extra = sorted(Counter(found) - Counter(kinds.get((shape, practice), [])) - Counter(lost[shape, practice]))
        if extra:
            states.append(f"{shape}/{practice or HOME_DIR}: bottom states without their top state {extra}")
    conflicts = [f"{shape}/{practice}: one image labelled {sorted(labels)}"
                 for (shape, practice, _), labels in sorted(labels_of_image.items()) if len(labels) > 1]
    # Views 7 and 8 are named by the field their tooltip fills (docs/guida-pef.md 2.7), never by the guarantee's row.
    content = [f"{s['screen']}: view {ROW_LABELLED[s['kind']]}, its tooltip gives {found}"
               for s in screens if s["kind"] in ROW_LABELLED
               and (found := content_label(r["field"] for r in s["rows"] if r["outcome"] != "VUOTO"))
               != ROW_LABELLED[s["kind"]]]
    return {"sizes": sizes, "states": states, "label_conflicts": conflicts, "content_labels": content}


BLOCKING_ISSUES = ("sizes", "states", "content_labels")


def _publishable(issues: dict[str, list[str]]) -> bool:
    """A set is published only without size, state or 7/8 content issues; label conflicts are reported."""
    return not any(issues[name] for name in BLOCKING_ISSUES)


def _control_against_hd(screens: list[dict[str, Any]]) -> dict[str, Any]:
    """Whether the control shape reproduces the published HD corpus byte for byte."""
    from tools.emulator_hd_corpus import _read_csv

    published = {row["Schermata"]: row["SHA256"] for row in _read_csv(Path(HD_ROOT) / "archive" / "schermate.csv")}
    same, different, missing = 0, [], []
    for s in screens:
        if s["shape"] != "control" or not s["practice"]:
            continue
        key = f"{s['practice']}/{s['screen'].rsplit('/', 1)[-1]}"
        if key not in published:
            missing.append(key)
        elif published[key] == s["sha256"]:
            same += 1
        else:
            different.append(f"{key} ({s['kind']})")
    return {"same": same, "different": different, "missing": missing}


@app.function(image=browser_image, cpu=1.0, memory=2048, timeout=600, volumes={"/recvol": rec_vol})
def finalize_shape_corpus(
    root: str, shards: list[tuple[str, int]], roles: dict[str, str], marker: dict[str, Any],
) -> dict[str, Any]:
    """Check the shards, write the tables and the summary, and write the marker last when nothing blocks it."""
    sys.path.insert(0, f"{REPO}/src")
    from tools.window_shape_corpus import HOME_DIR, RANDOM, contract_shapes, shape_family
    from training.schema import vocabulary

    rec_vol.reload()
    out = Path(root)
    screens: list[dict[str, Any]] = []
    dropped: list[dict[str, Any]] = []
    for shape, index in shards:
        meta = json.loads((out / "capture-shards" / f"{shape}-{index:02d}.json").read_text(encoding="utf-8"))
        screens.extend(meta["screens"])
        dropped.extend({"shape": shape, **entry} for entry in meta.get("dropped", []))
    screens.sort(key=lambda s: s["screen"])
    if len({s["screen"] for s in screens}) != len(screens):
        raise ValueError("The window-shape capture has duplicate screens")
    shapes = list(dict.fromkeys(shape for shape, _ in shards))
    issues = _shape_issues(screens, dropped, roles, marker)
    clipped: dict[str, Counter[str]] = defaultdict(Counter)
    for s in screens:
        clipped[s["shape"]].update(r["field"] for r in s["rows"] if r["outcome"] == "PARZIALE")
    label_of = {key: label.strip() for label, key in vocabulary()[1].items()}
    # The Home page shows no practice: its DOM rows are no truth of the 45 fields, so it has none here.
    valori = [row for s in screens if s["practice"] for row in _normalize_truth_rows(s["screen"], s["rows"], label_of)]

    _write_csv(out / "pratiche.csv", ["Pratica", "Ruolo"], [[p, roles[p]] for p in sorted(roles)])
    _write_csv(out / "schermate.csv",
               ["Schermata", "Forma", "Famiglia", "Pratica", "Vista", "Scorrimento", "File", "SHA256", "Larghezza",
                "Altezza"],
               [[s["screen"], s["shape"], s["family"], s["practice"], s["kind"], s.get("scroll", "top"), s["file"],
                 s["sha256"], str(s["width"]), str(s["height"])] for s in screens])
    _write_csv(out / "valori.csv", ["Schermata", "Campo", "Chiave", "Valore", "Esito"], valori)
    # The states a window could not show: read with the scores, so a shape never looks better for skipping them.
    _write_csv(out / "escluse.csv", ["Forma", "Pratica", "Vista", "Scorrimento", "Selettore", "Riquadro"],
               [[d["shape"], d["practice"], d["kind"], d.get("scroll", "top"), d["selector"],
                 json.dumps(d["box"], separators=(",", ":"))]
                for d in sorted(dropped, key=lambda d: (d["shape"], d["practice"], d["kind"]))])
    published = _publishable(issues)
    contract = contract_shapes(marker, list(roles))
    summary = {
        "corpus": marker, "root": root, "published": published, "screens": len(screens), "values": len(valori),
        "by_scroll": dict(Counter(s.get("scroll", "top") for s in screens)),
        "by_shape": dict(Counter(s["shape"] for s in screens)),
        "by_family": dict(Counter(s["family"] for s in screens)),
        "by_role": dict(Counter(roles.get(s["practice"], HOME_DIR) for s in screens)),
        "by_kind": dict(Counter(s["kind"] for s in screens)),
        "by_outcome": dict(Counter(row[4] for row in valori)),
        "sizes": {shape: sorted({f"{s['width']}x{s['height']}" for s in screens if s["shape"] == shape}) for shape in shapes},
        "random_viewports": {practice: [shape.removeprefix("random-") for shape, found in contract.items()
                                        if practice in found and shape_family(shape) == RANDOM]
                             for practice in sorted(roles)},
        "views_by_practice": {practice or HOME_DIR: dict(sorted(Counter(s["kind"] for s in screens
                                                                       if s["practice"] == practice).items()))
                              for practice in sorted({s["practice"] for s in screens})},
        "issues": issues,
        "dropped_by_shape": {shape: dict(Counter(f"{d['kind']}@{d.get('scroll', 'top')}" for d in dropped
                                                 if d["shape"] == shape))
                             for shape in dict.fromkeys(d["shape"] for d in dropped)},
        "dropped": dropped,
        "control_vs_hd": _control_against_hd(screens),
        "clipped_fields": {shape: dict(counts) for shape, counts in clipped.items() if counts},
    }
    summary["tables_sha256"] = {name: hashlib.sha256((out / name).read_bytes()).hexdigest()
                                for name in ("pratiche.csv", "schermate.csv", "valori.csv", "escluse.csv")}
    _write_json(out / "summary.json", summary)
    if published:
        (out / "corpus.json").write_text(json.dumps(marker), encoding="utf-8")
    rec_vol.commit()
    return summary


def _shape_jobs(
    root: str, roles: dict[str, str], shard_size: int, marker: dict[str, Any],
) -> list[tuple[str, str, int, list[str], bool, bool]]:
    """The capture shards of a set: (root, shape, shard, practices, home, scroll_bottom). A named shape takes every
    practice in shards of ``shard_size``; a random size its own practices in one shard. The Home page goes with the
    first shard of each shape that has it; the training set also scrolls each state to the bottom."""
    from tools.window_shape_corpus import NAMED, SHAPES_TRAIN_MARKER, contract_shapes, home_shapes, shape_family

    training = marker == SHAPES_TRAIN_MARKER
    shapes = contract_shapes(marker, list(roles))
    homes = home_shapes(marker, list(shapes))
    jobs = []
    for shape, found in shapes.items():
        keys = sorted(found)
        size = shard_size if shape_family(shape) == NAMED else len(keys)
        jobs += [(root, shape, index, keys[start:start + size], index == 0 and shape in homes, training)
                 for index, start in enumerate(range(0, len(keys), size))]
    return jobs


@app.function(image=browser_image, cpu=1.0, memory=2048, timeout=3600, volumes={"/recvol": rec_vol})
def capture_shape_corpus(root: str, roles: dict[str, str], shard_size: int, marker: dict[str, Any]) -> dict[str, Any]:
    """Named shapes in shards of practices, each random shape with its practices, and the Home page where the set has
    it. The training set (its own marker) also captures each state scrolled to the bottom."""
    from tools.emulator_hd_corpus import _read_csv
    from tools.window_shape_corpus import set_roles

    rec_vol.reload()
    if (Path(root) / "corpus.json").exists():
        raise FileExistsError(f"Window-shape corpus already published at {root}. Use a new version for a new capture.")
    if not roles or not set(roles.values()) <= set_roles(marker):
        raise ValueError(f"Practice roles outside the set {marker}: {roles}")
    hd_roles = {row["Pratica"]: row["Ruolo"] for row in _read_csv(Path(HD_ROOT) / "archive" / "pratiche.csv")}
    if any(hd_roles.get(practice) != role for practice, role in roles.items()):
        raise ValueError("A practice's role differs from its role in the HD corpus")
    jobs = _shape_jobs(root, roles, shard_size, marker)
    results = list(capture_shape_shard.starmap(jobs, return_exceptions=True))
    failed = [f"{job[1]} shard {job[2]}: {result}" for job, result in zip(jobs, results)
              if isinstance(result, BaseException)]
    if failed:  # every failing shard in one run, not one per rerun
        raise RuntimeError(f"{len(failed)} of {len(jobs)} window-shape shards failed:\n" + "\n\n".join(failed))
    summary = finalize_shape_corpus.remote(root, [(job[1], job[2]) for job in jobs], roles, marker)
    return {**summary, "shards": results}


# ============================================================
# Stage 2: RapidOCR A1 lines on synthetic train -> retrain OCRia-nano
# ============================================================


@app.function(image=ocr_image, cpu=(4.0, 4.0), memory=6144, timeout=3600, retries=2, volumes={"/recvol": rec_vol})
def extract_synth_a1_lines(
    shard_idx: int,
    role: str,
    screen_ids: list[str],
) -> dict[str, Any]:
    """Label OCR line crops from one HD split using the emulator's DOM text."""
    from PIL import Image

    sys.path.insert(0, "/root")
    from training.ocr_runner import CONFIGS, _rapidocr_engine

    rec_vol.reload()
    archive_dir = Path(HD_ROOT) / "archive"
    allowed = {shot.id: shot for shot in read_hd_corpus(archive_dir) if shot.role == role}
    out_dir = Path(HD_ROOT) / "lines" / role
    out_path = out_dir / f"shard-{shard_idx:03d}.zip"
    page_reader, _ = _rapidocr_engine(CONFIGS["A1"], {"intra_op": 4, "inter_op": 1})

    def page_index(page_text: str) -> tuple[str, str, list[int]]:
        norm = " ".join(page_text.split())
        origin = [i for i, c in enumerate(norm) if c != " "]
        return norm, norm.replace(" ", ""), origin

    def label_of(reading: str, norm: str, flat: str, origin: list[int]) -> str | None:
        key = "".join(reading.split())
        if len(key) < 2:
            return None
        found = flat.count(key)
        if found == 0 or (len(key) < 4 and found != 1):
            return None
        start = flat.index(key)
        return norm[origin[start]:origin[start + len(key) - 1] + 1]

    rows: list[tuple[str, bytes, str]] = []
    for screen_id in screen_ids:
        shot = allowed[screen_id]
        img_path = archive_dir / shot.file
        txt_path = archive_dir / "texts" / f"{screen_id}.txt"
        items = page_reader(img_path)
        norm, flat, origin = page_index(txt_path.read_text(encoding="utf-8"))
        with Image.open(img_path) as pic:
            if pic.size != shot.size:
                raise ValueError(f"Unexpected emulator screenshot size: {shot.file} ({pic.size})")
            rgb = pic.convert("RGB")
            w, h = rgb.size
            for line_no, (reading, _score, quad) in enumerate(items):
                label = label_of(reading, norm, flat, origin)
                if label is None:
                    continue
                xs, ys = [p[0] for p in quad], [p[1] for p in quad]
                x0, y0 = max(0, round(min(xs)) - 2), max(0, round(min(ys)) - 2)
                x1, y1 = min(w, round(max(xs)) + 2), min(h, round(max(ys)) + 2)
                if x1 - x0 < 2 or y1 - y0 < 2:
                    continue
                buf = io.BytesIO()
                rgb.crop((x0, y0, x1, y1)).save(buf, "PNG")
                rows.append((f"{screen_id}/{line_no:03d}", buf.getvalue(), label))

    _write_crop_shard(out_path, rows)
    rec_vol.commit()
    return {
        "role": role, "file": out_path.name, "screens": len(screen_ids), "crops": len(rows),
    }


@app.function(image=ocr_image, cpu=2.0, memory=4096, timeout=3600, volumes={"/recvol": rec_vol})
def build_hd_line_datasets() -> dict[str, Any]:
    rec_vol.reload()
    root = Path(HD_ROOT)
    splits: dict[str, list[str]] = defaultdict(list)
    for shot in read_hd_corpus(root / "archive"):
        splits[shot.role].append(shot.id)
    jobs = [
        (index, role, ids[start:start + 25])
        for role, ids in sorted(splits.items())
        for index, start in enumerate(range(0, len(ids), 25))
    ]
    report = {"image_corpus": HD_MARKER, "shards": list(extract_synth_a1_lines.starmap(jobs))}
    rec_vol.reload()
    _write_json(root / "lines" / "manifest.json", report)
    rec_vol.commit()
    return report


@app.function(image=rec_train_image, gpu=["A10G", "L4", "L40S"], cpu=8.0, memory=16384, timeout=4 * 3600,
              retries=1, volumes={"/recvol": rec_vol})
def train_ocria_rec(
    run: str,
    epochs: int = 25,
    lr: float = 3e-5,
    seed: int = 0,
    stretch: float = 1.5,
) -> dict[str, Any]:
    """Train OCRia-nano on HD emulator line crops, using the control split for selection."""
    import numpy as np
    import onnxruntime as ort
    import torch
    from PIL import Image

    sys.path.insert(0, "/root")
    if not Path("/root/rec_port_modal.py").is_file():
        raise FileNotFoundError("rec_port_modal.py was not mounted; place it at outputs/ocria-nano-bench/scripts/rec_port_modal.py")
    import rec_port_modal as port

    rec_vol.reload()
    line_dir = Path(HD_ROOT) / "lines"
    manifest = json.loads((line_dir / "manifest.json").read_text(encoding="utf-8"))
    if manifest["image_corpus"] != HD_MARKER:
        raise ValueError("OCRia-nano training requires line crops from the HD emulator corpus")

    began = time.time()
    torch.manual_seed(seed)
    rng = np.random.default_rng(seed)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    folder = Path("/recvol") / _validate_safe_name(run, "run")
    folder.mkdir(parents=True, exist_ok=True)
    original = f"{OCRIA_MODEL_DIR}/rec_latin.onnx"
    with tempfile.TemporaryDirectory(prefix="rec7-") as tmp_dir:
        base = str(Path(tmp_dir) / "base7.onnx")
        port._seven_bit(original, base)
        net = port._module(base, weight_range=(-64, 63)).to(device)
    chars = json.loads(Path(f"{OCRIA_MODEL_DIR}/rec_latin.charset.json").read_text(encoding="utf-8"))
    index = {c: i + 1 for i, c in enumerate(chars)}
    with torch.no_grad():
        stride = 64 // net(torch.ones(1, 1, 32, 64, device=device))["ids"].shape[1]

    grey = lambda data: np.asarray(Image.open(io.BytesIO(data)).convert("L"))
    squash = lambda text: " ".join(text.split())
    usable = lambda rows: [(grey(d), squash(label)) for _, d, label in rows
                           if squash(label) and all(c in index for c in squash(label))]

    copies: Counter[str] = Counter()
    kept = []
    val = []
    for role in ("addestramento", "controllo"):
        for shard in manifest["shards"]:
            if shard["role"] != role:
                continue
            file = _validate_safe_name(shard["file"], "line shard")
            for pixels, label in usable(_read_crop_shard(line_dir / role / file)):
                if role == "controllo":
                    val.append((_line_preprocess(pixels, stretch=stretch), label, label not in copies))
                elif copies[label] < 5:
                    kept.append((pixels, label, True))
                    copies[label] += 1
    if not kept or not val:
        raise ValueError("Both training and control must have usable HD emulator line crops")

    def read_val() -> list[str]:
        out = [""] * len(val)
        with torch.no_grad():
            order = sorted(range(len(val)), key=lambda i: val[i][0].shape[1])
            for start in range(0, len(order), 64):
                batch = order[start:start + 64]
                ids = net(torch.from_numpy(_pack_lines([val[i][0] for i in batch])).to(device))["ids"].cpu().numpy()
                for row, i in enumerate(batch):
                    out[i] = _decode_ctc(ids[row], val[i][0].shape[1], stride, chars)
        return out

    def measure() -> dict[str, float]:
        preds = read_val()
        hit = [squash(t) == label for t, (_, label, _) in zip(preds, val)]
        unseen = [h for h, (_, _, u) in zip(hit, val) if u]
        return {"val_all": round(sum(hit) / max(1, len(hit)), 4),
                "val_unseen": round(sum(unseen) / max(1, len(unseen)), 4)}

    history = [{"epoch": 0, **measure()}]
    print(run, "HD emulator crops:", len(kept), history[-1], flush=True)
    optimizer = torch.optim.AdamW(net.parameters(), lr=lr, weight_decay=0.0)
    schedule = torch.optim.lr_scheduler.OneCycleLR(
        optimizer, max_lr=lr, total_steps=epochs * -(-len(kept) // 32), pct_start=0.1,
    )
    for epoch in range(1, epochs + 1):
        lines = [(_line_preprocess(g, rng, stretch, synthetic), label) for g, label, synthetic in kept]
        lines = [(l, t) for l, t in lines if l.shape[1] // stride >= len(t) + sum(a == b for a, b in zip(t, t[1:]))]
        order = rng.permutation(len(lines))
        chunks = [sorted(order[s:s + 640], key=lambda i: lines[i][0].shape[1]) for s in range(0, len(order), 640)]
        batches = [chunk[s:s + 32] for chunk in chunks for s in range(0, len(chunk), 32)]
        total = 0.0
        for b in rng.permutation(len(batches)):
            batch = batches[b]
            x = torch.from_numpy(_pack_lines([lines[i][0] for i in batch])).to(device)
            log_probs = net(x)["logits"].permute(2, 0, 1).log_softmax(-1)
            loss = torch.nn.functional.ctc_loss(
                log_probs,
                torch.tensor([index[c] for i in batch for c in lines[i][1]]),
                torch.tensor([lines[i][0].shape[1] // stride for i in batch]),
                torch.tensor([len(lines[i][1]) for i in batch]),
                zero_infinity=True,
            )
            optimizer.zero_grad()
            loss.backward()
            torch.nn.utils.clip_grad_norm_(net.parameters(), 5.0)
            optimizer.step()
            schedule.step()
            total += float(loss)
        entry = {"epoch": epoch, "loss": round(total / max(1, len(batches)), 5), **measure()}
        history.append(entry)
        if epoch % 5 == 0 or epoch == epochs:
            print(run, entry, flush=True)

    onnx_path = folder / "rec_latin.onnx"
    changed = net.to("cpu").export(str(onnx_path))
    onnx_sha = hashlib.sha256(onnx_path.read_bytes()).hexdigest()
    meta = {
        "run": run, "stretch": stretch, "seed": seed, "epochs": epochs, "lr": lr,
        "best_epoch": epochs, "max_width": 4096, "image_corpus": HD_MARKER,
        "training_crops": len(kept), "validation_crops": len(val), "sha256": onnx_sha,
    }
    (folder / "meta.json").write_text(json.dumps(meta), encoding="utf-8")
    rec_vol.commit()

    # Score exported ONNX in CPU onnxruntime on the 722 real control crops.
    session = ort.InferenceSession(str(onnx_path), providers=["CPUExecutionProvider"])
    ort_texts: dict[str, str] = {}
    order = sorted(range(len(val)), key=lambda i: val[i][0].shape[1])
    for start in range(0, len(order), 32):
        batch = order[start:start + 32]
        ids = session.run(["ids"], {"x": _pack_lines([val[i][0] for i in batch])})[0]
        for row, i in enumerate(batch):
            ort_texts[val_set[i][0]] = _decode_ctc(ids[row], val[i][0].shape[1], stride, chars)

    digits = lambda t: re.sub(r"\D", "", t)
    all_hit = sum(squash(ort_texts[n]) == squash(lbl) for n, _, lbl, _ in val_set)
    unseen_rows = [(n, lbl) for n, _, lbl, u in val_set if u]
    unseen_hit = sum(squash(ort_texts[n]) == squash(lbl) for n, lbl in unseen_rows)
    digit_rows = [(n, lbl) for n, _, lbl, _ in val_set if len(digits(lbl)) >= 4]
    digit_hit = sum(digits(ort_texts[n]) == digits(lbl) for n, lbl in digit_rows)

    return {
        **meta, "device": device, "integers_changed": changed, "seconds": round(time.time() - began),
        "onnx_control_all": f"{all_hit}/{len(val_set)}",
        "onnx_control_unseen": f"{unseen_hit}/{len(unseen_rows)}",
        "onnx_control_digits": f"{digit_hit}/{len(digit_rows)}",
        "history": history,
    }


# ============================================================
# Stage 3: OCR pair over the HD archive, then build sealed LiLT datasets
# ============================================================


@app.function(image=ocr_image, cpu=(4.0, 4.0), memory=6144, timeout=3600, retries=2, volumes={"/recvol": rec_vol})
def read_pair_shard(rec_run: str, items: list[tuple[str, str]]) -> dict[str, Any]:
    """Read screens with PP-OCRv6 small detector + trained rec_latin ONNX at the run's stretch."""
    import numpy as np
    import onnxruntime as ort
    from PIL import Image

    sys.path.insert(0, "/root")
    from training.ocr_runner import CONFIGS, build_rapidocr_instance

    rec_vol.reload()
    _validate_safe_name(rec_run, "rec_run")
    meta = json.loads(Path(f"/recvol/{rec_run}/meta.json").read_text(encoding="utf-8"))
    stretch = float(meta["stretch"])
    engine = build_rapidocr_instance(CONFIGS["A0"], {"intra_op": 4, "inter_op": 1})
    chars = json.loads(Path(f"{OCRIA_MODEL_DIR}/rec_latin.charset.json").read_text(encoding="utf-8"))
    options = ort.SessionOptions()
    options.intra_op_num_threads = 4
    session = ort.InferenceSession(f"/recvol/{rec_run}/rec_latin.onnx", options, providers=["CPUExecutionProvider"])
    stride = 64 // session.run(["ids"], {"x": np.ones((1, 1, 32, 64), np.float32)})[0].shape[1]

    base = Path(HD_ROOT) / "archive"
    expected = {(shot.id.replace("/", "__"), shot.file): shot.size for shot in read_hd_corpus(base)}
    cache: dict[str, Any] = {}
    for screen_id, rel_file in items:
        with Image.open(base / rel_file) as img:
            if img.size != expected[screen_id, rel_file]:
                raise ValueError(f"Unexpected emulator screenshot size: {rel_file} ({img.size})")
            rgb = img.convert("RGB")
            pixels = np.asarray(rgb)
            grey = np.asarray(rgb.convert("L"))
        clock = time.perf_counter()
        boxes = engine(pixels, use_det=True, use_cls=False, use_rec=False).boxes
        lines, quads = [], []
        for box in ([] if boxes is None else boxes):
            x0, y0 = max(0, int(box[:, 0].min()) - 2), max(0, int(box[:, 1].min()) - 2)
            x1, y1 = min(grey.shape[1], int(box[:, 0].max()) + 2), min(grey.shape[0], int(box[:, 1].max()) + 2)
            if x1 - x0 >= 2 and y1 - y0 >= 2:
                lines.append(_line_preprocess(grey[y0:y1, x0:x1], stretch=stretch))
                quads.append([[float(v) for v in point] for point in box.tolist()])
        out_items: list[Any] = [None] * len(lines)
        order = sorted(range(len(lines)), key=lambda i: lines[i].shape[1])
        for start in range(0, len(order), 32):
            batch = order[start:start + 32]
            ids, conf = session.run(["ids", "conf"], {"x": _pack_lines([lines[i] for i in batch])})
            for row, i in enumerate(batch):
                used = max(1, lines[i].shape[1] // stride)
                out_items[i] = [_decode_ctc(ids[row], lines[i].shape[1], stride, chars),
                                float(conf[row, :used].mean()), quads[i]]
        cache[screen_id] = {
            "seconds": round(time.perf_counter() - clock, 3),
            "items": [item for item in out_items if item[0].strip()],
        }
    return cache


@app.function(image=seal_image, cpu=8.0, memory=12288, timeout=3600, volumes={"/recvol": rec_vol})
def build_hd_ocr_datasets(rec_run: str, reuse_ocr: bool = False) -> dict[str, Any]:
    """Create LiLT training/validation and held-out evaluation bundles from the HD corpus."""
    sys.path.insert(0, f"{REPO}/src")
    from training.dataset import build_dataset, ocr_screens, read_archive

    _validate_safe_name(rec_run, "rec_run")
    rec_vol.reload()
    root = Path(HD_ROOT)
    archive_dir = root / "archive"
    shots = read_hd_corpus(archive_dir)
    scored = set(ocr_screens(read_archive(archive_dir), include_test=True))
    items = [(shot.id.replace("/", "__"), shot.file) for shot in shots if shot.id.replace("/", "__") in scored]
    jobs = [(rec_run, items[i:i + 30]) for i in range(0, len(items), 30)]
    if reuse_ocr:
        cache = {
            key: value
            for mode in ("train", "test")
            for key, value in json.loads((root / f"ocr-{mode}-{rec_run}.json").read_text(encoding="utf-8")).items()
        }
    else:
        print(f"Reading {len(items)} native HD emulator screens with OCRia-nano", flush=True)
        cache = {key: value for shard in read_pair_shard.starmap(jobs) for key, value in shard.items()}
    test_ids = {shot.id.replace("/", "__") for shot in shots if shot.role == "test"}
    result: dict[str, Any] = {}
    for mode, include_test in (("train", False), ("test", True)):
        entries = {key: value for key, value in cache.items() if (key in test_ids) == include_test}
        cache_path = root / f"ocr-{mode}-{rec_run}.json"
        _write_json(cache_path, entries)
        destination = root / f"dataset-{mode}-{rec_run}"
        manifest = build_dataset(
            archive_dir, cache_path, destination, include_test=include_test,
            workers=8, archive_source="synthetic", image_corpus=HD_MARKER, test_only=include_test,
        )
        result[mode] = {"path": str(destination), "manifest": manifest}
    rec_vol.commit()
    return result


# ============================================================
# Stage 4 & 5: Detailed evaluation + LiLT GPU training on Modal
# ============================================================


def _detailed_breakdown(examples: list[dict[str, Any]], predictions: dict[str, Any],
                        screen_meta: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """Break down accuracy by field group, Scheda Privati, CONSAP tooltips, distractors, and geometry."""
    sys.path.insert(0, "/root")
    from training.evaluation import evaluate_predictions

    SCHEDA_FIELDS = {
        "dal", "datore_di_lavoro_anagrafica", "di_cui_percepiscono_reddito",
        "importo_totale_annuo_nucleo", "note_scheda_privati", "nr_altri_componenti_nucleo",
        "numero_mensilita", "professione_principale", "rating_ufficiale",
        "retribuzione_annua_netta", "score_cgs", "tipo_contratto", "ultima_validazione_scheda",
    }
    CONSAP_FIELDS = {"tooltip_descrizione_m_consap", "tooltip_descrizione_consap_dr_bis"}
    CREDIT_FIELDS = {"n_fido", "rapporto", "descrizione", "scadenza", "importo_euro", "tipo_op"}

    report = evaluate_predictions(examples, predictions)
    recs = report["records"]

    def acc(subset: list[dict[str, Any]]) -> dict[str, Any]:
        c = Counter(r["status"] for r in subset)
        ok = c["correct"] + c["correct_null"]
        return {"total": len(subset), "correct": ok,
                "accuracy": round(ok / len(subset), 4) if subset else None, "counts": dict(c)}

    distractor_note = [r for r in recs if screen_meta.get(r["id"], {}).get("kind") == "note-distractor-istruttoria"
                       and r["field"] == "note_della_richiesta"]
    distractor_ev = [r for r in recs if str(screen_meta.get(r["id"], {}).get("kind", "")).startswith("elenco-distractor-")
                     and r["field"] == "tooltip_evidenze_b"]
    by_geom = defaultdict(list)
    by_practice = defaultdict(list)
    for r in recs:
        by_geom[screen_meta.get(r["id"], {}).get("geometry", "real")].append(r)
        by_practice[r["practice"]].append(r)

    return {
        "overall": report["overall"],
        "credit": acc([r for r in recs if r["field"] in CREDIT_FIELDS]),
        "scheda_privati": acc([r for r in recs if r["field"] in SCHEDA_FIELDS]),
        "scheda_non_null": acc([r for r in recs if r["field"] in SCHEDA_FIELDS and r["expected"] is not None]),
        "consap_tooltips": acc([r for r in recs if r["field"] in CONSAP_FIELDS and r["expected"] is not None]),
        "tooltip_bmb": acc([r for r in recs if r["field"] == "tooltip_descrizione_bmb" and r["expected"] is not None]),
        "tooltip_ev_b": acc([r for r in recs if r["field"] == "tooltip_evidenze_b" and r["expected"] is not None]),
        "distractor_note_istruttoria": acc(distractor_note),
        "distractor_evidenze_non_b": acc(distractor_ev),
        "by_geometry": {g: acc(rows) for g, rows in sorted(by_geom.items())},
        "by_practice": {p: acc(rows) for p, rows in sorted(by_practice.items())},
        "by_field": {f: {"accuracy": round(v["accuracy"], 4) if v["accuracy"] is not None else None,
                         "total": v["total"], "counts": v["counts"]}
                     for f, v in report["by_field"].items() if v["total"]},
    }


@app.function(image=lilt_image, gpu=["L4", "A10G", "T4"], cpu=2.0, memory=12288, timeout=1800,
              volumes={"/recvol": rec_vol, "/liltvol": lilt_vol})
def evaluate_checkpoint(
    remote_model_dir: str,
    dataset_dir: str,
    splits: list[str] | None = None,
) -> dict[str, Any]:
    """Evaluate any checkpoint on bper-lilt-spike over requested splits of a dataset on rec_vol."""
    import torch
    from transformers import AutoTokenizer, LiltForTokenClassification

    sys.path.insert(0, "/root")
    from training.model import predict, score_predictions

    print(f"[Modal] Evaluating {remote_model_dir} on {torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'cpu'}", flush=True)
    rec_vol.reload()
    lilt_vol.reload()
    ds = Path(dataset_dir)
    examples = json.loads((ds / "examples.json").read_text(encoding="utf-8"))
    roles = json.loads((ds / "roles.json").read_text(encoding="utf-8"))
    manifest = json.loads((ds / "manifest.json").read_text(encoding="utf-8"))
    if manifest.get("image_corpus") != HD_MARKER:
        raise ValueError("LiLT evaluation requires native HD emulator screenshots")
    meta_path = Path(HD_ROOT) / "archive" / "screen_meta.json"
    screen_meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}

    model_path = Path("/liltvol") / remote_model_dir
    tokenizer = AutoTokenizer.from_pretrained(str(model_path), use_fast=True)
    model = LiltForTokenClassification.from_pretrained(str(model_path)).to("cuda")

    out: dict[str, Any] = {"model": remote_model_dir, "dataset": dataset_dir}
    for split in (splits or ["val", "val_synth"]):
        subset = [e for e in examples if e["split"] == split]
        if not subset:
            continue
        preds = {}
        for ex in subset:
            labels, probs = predict(model, tokenizer, ex, roles)
            preds[ex["id"]] = {"split": split, "practice": ex["practice"], "pred": labels, "prob": probs}
        out[split] = {
            "summary": score_predictions(subset, preds, roles),
            "breakdown": _detailed_breakdown(subset, preds, screen_meta),
        }
    return out


@app.function(image=lilt_image, cpu=1.0, memory=4096, timeout=4 * 3600,
              volumes={"/recvol": rec_vol, "/liltvol": lilt_vol})
def run_train_lilt_pipeline(
    jobs: list[tuple[str, str, int, int, int, int, int, int, int, int]],
    summary_name: str,
) -> list[dict[str, Any]]:
    """Orchestrate parallel LiLT GPU runs inside Modal so --detach survives local disconnects."""
    print(f"[Modal] Spawning {len(jobs)} LiLT GPU runs for {summary_name}", flush=True)
    calls = [train_lilt_run.spawn(*job) for job in jobs]
    replies = [call.get() for call in calls]
    rec_vol.reload()
    out_path = Path(HD_ROOT) / f"{summary_name}.json"
    out_path.write_text(json.dumps(replies, ensure_ascii=False, indent=2), encoding="utf-8")
    rec_vol.commit()
    print(f"[Modal] Saved {out_path} ({len(replies)} runs)", flush=True)
    return replies


@app.function(image=lilt_image, gpu=["L4", "A10G"], cpu=2.0, memory=16384, timeout=7200,
              retries=1, volumes={"/recvol": rec_vol, "/liltvol": lilt_vol})
def train_lilt_run(
    dataset_dir: str,
    run_tag: str,
    epochs: int = 10,
    variants: int = 2,
    synth_variants: int = 0,
    real_weight: int = 4,
    batch_size: int = 4,
    accumulation_steps: int = 2,
    seed: int = 7,
    patience: int = 3,
) -> dict[str, Any]:
    """Train one LiLT run directly from /recvol dataset, save on /liltvol, and return full breakdowns."""
    import shutil
    sys.path.insert(0, "/root")
    from training.model import train_model, validate_reviewed_dataset

    rec_vol.reload()
    lilt_vol.reload()
    ds = Path(dataset_dir)
    examples = json.loads((ds / "examples.json").read_text(encoding="utf-8"))
    roles = json.loads((ds / "roles.json").read_text(encoding="utf-8"))
    manifest = json.loads((ds / "manifest.json").read_text(encoding="utf-8"))
    if manifest.get("image_corpus") != HD_MARKER or manifest["include_test"]:
        raise ValueError("LiLT training requires an HD emulator bundle with the test split sealed")
    validate_reviewed_dataset(examples, roles, manifest)
    meta_path = Path(HD_ROOT) / "archive" / "screen_meta.json"
    screen_meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}

    remote_dir = _lilt_run_id(
        run_tag, manifest["dataset_content_sha256"],
        seed=seed, epochs=epochs, variants=variants, synth_variants=synth_variants,
        real_weight=real_weight, batch_size=batch_size, accumulation_steps=accumulation_steps,
        patience=patience,
    )
    dest = Path("/liltvol") / remote_dir
    val_examples = [e for e in examples if e["split"] == "val"]
    val_synth_examples = [e for e in examples if e["split"] == "val_synth"]

    def _build_summary(
        *, best_epoch: Any, train_seconds: Any, train_sequences: Any, train_log: Any,
        val_preds: dict[str, Any], vs_preds: dict[str, Any] | None,
        metrics: dict[str, Any], model_files: list[str],
    ) -> dict[str, Any]:
        return {
            "remote_model_dir": remote_dir, "run_tag": run_tag, "seed": seed,
            "best_epoch": best_epoch, "train_seconds": train_seconds,
            "train_sequences": train_sequences, "train_log": train_log,
            "val_breakdown": _detailed_breakdown(val_examples, val_preds, screen_meta),
            "val_synth_breakdown": (
                _detailed_breakdown(val_synth_examples, vs_preds, screen_meta)
                if (val_synth_examples and vs_preds) else None
            ),
            "metrics": metrics, "model_files": model_files,
        }

    if _is_lilt_run_complete(dest, has_val_synth=bool(val_synth_examples)):
        print(f"[Modal] Reusing already-completed run {remote_dir}", flush=True)
        tman = json.loads((dest / "training_manifest.json").read_text(encoding="utf-8"))
        vs_path = dest / "val_synth_predictions.json"
        summary = _build_summary(
            best_epoch=tman.get("best_epoch"),
            train_seconds=tman.get("train_seconds", 0.0),
            train_sequences=tman.get("train_sequences_including_augmentation"),
            train_log=json.loads((dest / "training_log.json").read_text(encoding="utf-8")),
            val_preds=json.loads((dest / "validation_predictions.json").read_text(encoding="utf-8")),
            vs_preds=json.loads(vs_path.read_text(encoding="utf-8")) if vs_path.exists() else None,
            metrics=json.loads((dest / "metrics.json").read_text(encoding="utf-8")),
            model_files=sorted(p.name for p in dest.iterdir() if p.is_file()),
        )
    else:
        if dest.exists():
            print(f"[Modal] Cleaning incomplete directory {remote_dir}", flush=True)
            shutil.rmtree(dest)
            lilt_vol.commit()
        base_path = Path("/base-path.txt").read_text().strip()
        print(f"[Modal] Starting training {remote_dir} (epochs={epochs}, rw={real_weight}, seed={seed})", flush=True)
        result = train_model(
            examples, roles, dest, manifest,
            base_path=base_path, base_revision=Path(base_path).name,
            epochs=epochs, variants=variants, synth_variants=synth_variants,
            real_weight=real_weight, seed=seed, batch_size=batch_size,
            accumulation_steps=accumulation_steps, patience=patience,
            device="cuda", final_test=False,
        )
        lilt_vol.commit()
        summary = _build_summary(
            best_epoch=result["best_epoch"],
            train_seconds=result["train_seconds"],
            train_sequences=result["manifest"]["train_sequences_including_augmentation"],
            train_log=result["train_log"],
            val_preds=result["validation_predictions"],
            vs_preds=result["validation_synth_predictions"] or None,
            metrics=result["metrics"],
            model_files=result["model_files"],
        )

    runs_dir = Path(HD_ROOT) / "runs"
    runs_dir.mkdir(parents=True, exist_ok=True)
    (runs_dir / f"{remote_dir}.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    rec_vol.commit()
    print(f"[Modal] Finished and saved {remote_dir}", flush=True)
    return summary


# ============================================================
# Local helpers & entrypoint
# ============================================================


def _local_synthetic_keys() -> list[str]:
    """Read the synthetic practice catalog and verify the split assignments."""
    sys.path.insert(0, str(ROOT / "bper-emulator"))
    from bper_simulator_catalog import ensure_database, read_catalog

    with tempfile.TemporaryDirectory(prefix="synth-catalog-") as tmp_dir:
        tmp_db = Path(tmp_dir) / "synth-catalog.sqlite3"
        ensure_database(tmp_db)
        cat = read_catalog(tmp_db, False, profiles=[ROOT / p for p in PROFILES])
    keys = [p["key"] for p in cat["practices"]]
    val_set, test_set = set(VAL_SYNTH_PRACTICES), set(TEST_SYNTH_PRACTICES)
    missing = (val_set | test_set) - set(keys)
    if val_set & test_set or missing:
        raise ValueError(f"Invalid emulator split keys: {sorted(missing or val_set & test_set)}")
    return keys


def _write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")


@app.function(image=browser_image, cpu=1.0, memory=4096, timeout=3600, volumes={"/recvol": rec_vol})
def capture_hd_corpus(keys: list[str]) -> dict[str, Any]:
    rec_vol.reload()
    if (Path(HD_ROOT) / "archive" / "corpus.json").exists():
        raise FileExistsError(f"Emulator corpus already published at {HD_ROOT}. Use a new version for a new capture.")
    shards = [keys[i:i + 10] for i in range(0, len(keys), 10)]
    list(capture_shard.starmap(list(enumerate(shards))))
    return finalize_synthetic_archive.remote(len(shards), keys)


def _stage_capture() -> None:
    keys = _local_synthetic_keys()
    call = capture_hd_corpus.spawn(keys)
    print(f"Capturing {len(keys)} HD emulator practices. Modal call: {call.object_id}", flush=True)
    summary = call.get()
    meta_dir = ROOT / "outputs" / "emulator-hd-v1" / "archive-meta"
    meta_dir.mkdir(parents=True, exist_ok=True)
    for name in ("pratiche_csv", "schermate_csv", "valori_csv"):
        (meta_dir / name.replace("_csv", ".csv")).write_text(summary.pop(name), encoding="utf-8-sig")
    _write_json(meta_dir / "screen_meta.json", summary.pop("screen_meta"))
    _write_json(meta_dir / "corpus.json", HD_MARKER)
    _write_json(meta_dir / "capture_summary.json", summary)
    print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)


def _shape_roles(smoke: bool) -> dict[str, str]:
    """The window-shape practices: control as development panel, test as held-out panel; no training practice.

    The smoke takes two control practices only: it is where the capture and the scoring get debugged, and test values
    must not steer either (ADR 0027).
    """
    _local_synthetic_keys()  # refuses split keys absent from the emulator catalog
    if smoke:
        return dict.fromkeys(VAL_SYNTH_PRACTICES[:2], "controllo")
    return {**dict.fromkeys(VAL_SYNTH_PRACTICES, "controllo"), **dict.fromkeys(TEST_SYNTH_PRACTICES, "test")}


def _training_roles(smoke: bool) -> dict[str, str]:
    """The training set: the practices of the HD corpus's training split, never a control or test practice."""
    keys = sorted(set(_local_synthetic_keys()) - set(VAL_SYNTH_PRACTICES) - set(TEST_SYNTH_PRACTICES))
    return dict.fromkeys(keys[:2] if smoke else keys, "addestramento")


def _stage_shapes(smoke: bool, shard_size: int, training: bool = False) -> None:
    from tools.window_shape_corpus import (
        SHAPES_MARKER, SHAPES_ROOT, SHAPES_TRAIN_MARKER, SHAPES_TRAIN_ROOT, output_path,
    )

    roles = _training_roles(smoke) if training else _shape_roles(smoke)  # both refuse keys absent from the catalog
    # Each smoke gets its own disposable root, so the measurements (--root) can read it before the set exists.
    kind = "train-smoke" if training else "smoke"
    stamp = time.strftime('%Y%m%dT%H%M%S', time.gmtime())
    root = f"/recvol/emulator-shapes-{kind}-{stamp}" if smoke else SHAPES_TRAIN_ROOT if training else SHAPES_ROOT
    call = capture_shape_corpus.spawn(root, roles, shard_size, SHAPES_TRAIN_MARKER if training else SHAPES_MARKER)
    print(f"Capturing the window-shape set into {root}. Modal call: {call.object_id}", flush=True)
    summary = call.get()
    _write_json(output_path("smoke-summary" if smoke else "capture-summary", root), summary)
    print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)
    if not summary["published"]:
        raise SystemExit(f"{root} was not published: see issues in the summary")


# The lot smokes: views 7 and 8 together (sim-013), IPOTECA only in the first row (sim-014), a guarantee that fills no
# field before IPOTECA (tip-05), each to show only the views its tooltip text supports. The test lot's smoke is read
# for its structure only: no value, image or model touches it (ADR 0027).
LOT_SMOKE_PRACTICES = {"controllo": ("sim-013", "sim-014", "tip-05"), "test": TEST_SYNTH_PRACTICES[:2]}
LOT_PRACTICES = {"controllo": VAL_SYNTH_PRACTICES, "test": TEST_SYNTH_PRACTICES}


# What this machine keeps of a sealed lot's capture: its structure, no value count, outcome, field or selector.
SEALED_SUMMARY_KEYS = ("corpus", "root", "published", "screens", "by_scroll", "by_shape", "by_family", "by_kind",
                       "sizes", "random_viewports", "views_by_practice", "issues", "dropped_by_shape", "tables_sha256",
                       "shards")


def _lot_summary(summary: dict[str, Any], lot: Any) -> dict[str, Any]:
    from tools.window_shape_corpus import SEALED

    if lot.marker not in SEALED:
        return summary
    return {key: summary[key] for key in SEALED_SUMMARY_KEYS if key in summary}


def _lot_stage(stage: str) -> tuple[Any, bool]:
    """The lot a ``lot-<lot>-smoke|capture`` stage captures, and whether it is the smoke."""
    from tools.window_shape_corpus import CONTROL_LOT, CONTROL_SMALL_LOT, TEST_LOT

    lots = {"lot-control": CONTROL_LOT, "lot-test": TEST_LOT, "lot-control-small": CONTROL_SMALL_LOT}
    name, _, step = stage.rpartition("-")
    if name not in lots or step not in ("smoke", "capture"):
        raise ValueError(f"Unknown stage: {stage!r}")
    return lots[name], step == "smoke"


def _stage_lot(lot: Any, smoke: bool, shard_size: int) -> None:
    """Capture a random lot (tools/window_shape_corpus.py CONTROL_LOT, TEST_LOT) into its own root; a smoke into a
    disposable root beside it. Of a sealed lot only its structure comes back here (_lot_summary)."""
    from tools.window_shape_corpus import output_path

    _local_synthetic_keys()  # refuses split keys absent from the emulator catalog
    roles = dict.fromkeys((LOT_SMOKE_PRACTICES if smoke else LOT_PRACTICES)[lot.role], lot.role)
    stamp = time.strftime('%Y%m%dT%H%M%S', time.gmtime())
    root = f"{lot.root}-smoke-{stamp}" if smoke else lot.root
    call = capture_shape_corpus.spawn(root, roles, shard_size, lot.marker)
    print(f"Capturing {lot.marker['source']} into {root}. Modal call: {call.object_id}", flush=True)
    summary = _lot_summary(call.get(), lot)
    _write_json(output_path("smoke-summary" if smoke else "capture-summary", root), summary)
    print(json.dumps({key: summary[key] for key in ("root", "published", "screens", "by_shape", "issues",
                                                     "views_by_practice", "dropped_by_shape")}, indent=2), flush=True)
    if not summary["published"]:
        raise SystemExit(f"{root} was not published: see issues in the summary")


@app.local_entrypoint()
def main(
    stage: str,
    rec_run: str = DEFAULT_REC_RUN,
    lilt_seeds: str = "7,11,13",
    synth_variants: int = 0,
    lilt_epochs: int = 10,
    lilt_patience: int = 3,
    lilt_dir: str = "",
    download_to: str = "",
    shard_size: int = 10,
) -> None:
    output = ROOT / "outputs" / "emulator-hd-v1"
    _validate_safe_name(rec_run, "rec_run")
    if stage == "smoke":
        print(json.dumps(capture_smoke.remote(["demo", "tip-05"]), ensure_ascii=False, indent=2), flush=True)
    elif stage == "capture":
        _stage_capture()
    elif stage in {"shapes-smoke", "shapes-capture"}:
        _stage_shapes(stage == "shapes-smoke", shard_size)
    elif stage in {"shapes-train-smoke", "shapes-train-capture"}:
        _stage_shapes(stage == "shapes-train-smoke", shard_size, training=True)
    elif stage.startswith("lot-"):
        _stage_lot(*_lot_stage(stage), shard_size)
    elif stage == "ocr-lines":
        call = build_hd_line_datasets.spawn()
        print(f"HD OCR line dataset call: {call.object_id}", flush=True)
        report = call.get()
        _write_json(output / "ocr-lines.json", report)
        for role in ("addestramento", "controllo", "test"):
            total = sum(row["crops"] for row in report["shards"] if row["role"] == role)
            print(f"{role}: {total} HD emulator line crops", flush=True)
    elif stage == "train-rec":
        if not rec_run.startswith("emulator-hd-"):
            raise ValueError("--rec-run must be a new emulator-hd-* model name")
        call = train_ocria_rec.spawn(rec_run)
        print(f"HD OCRia-nano training call: {call.object_id}", flush=True)
        _write_json(output / f"ocr-rec-{rec_run}.json", call.get())
    elif stage in {"ocr-dataset", "seal-from-cache"}:
        call = build_hd_ocr_datasets.spawn(rec_run, reuse_ocr=stage == "seal-from-cache")
        print(f"HD OCR dataset call: {call.object_id}", flush=True)
        report = call.get()
        _write_json(output / f"ocr-datasets-{rec_run}.json", report)
        for name, result in report.items():
            print(f"{name}: {result['path']} ({result['manifest']['screens']} screens)", flush=True)
    elif stage in {"eval-baseline", "eval-test"}:
        split = "test" if stage == "eval-test" else "val"
        if split == "test" and not lilt_dir:
            raise ValueError("--lilt-dir must identify the frozen model for evaluation")
        target_model = _validate_safe_name(lilt_dir or BASELINE_LILT_DIR, "lilt_dir")
        dataset = f"{HD_ROOT}/dataset-{'test' if split == 'test' else 'train'}-{rec_run}"
        report = evaluate_checkpoint.remote(target_model, dataset, [split])
        _write_json(output / f"eval-{split}-{target_model}-{rec_run}.json", report)
    elif stage == "train-lilt":
        seeds = [int(s) for s in lilt_seeds.split(",") if s.strip()]
        jobs = [
            (f"{HD_ROOT}/dataset-train-{rec_run}", f"emulator-hd-v1-{rec_run}",
             lilt_epochs, 2, synth_variants, 1, 4, 2, seed, lilt_patience)
            for seed in seeds
        ]
        summary_name = f"lilt_runs_{rec_run}"
        call = run_train_lilt_pipeline.spawn(jobs, summary_name)
        print(f"Spawned detached Modal pipeline {summary_name}: call_id={call.object_id}", flush=True)
    elif stage == "download":
        if not lilt_dir or not download_to:
            raise ValueError("--lilt-dir and --download-to are required for --stage download")
        _download_artifacts(rec_vol, lilt_vol, rec_run, lilt_dir, Path(download_to))
        print(f"Downloaded and verified {rec_run} and {lilt_dir} into {download_to}", flush=True)
    elif stage == "eval-real-test":
        raise ValueError("Use --stage eval-test for the held-out HD emulator practices")
    else:
        raise ValueError(f"Unknown stage: {stage!r}")
