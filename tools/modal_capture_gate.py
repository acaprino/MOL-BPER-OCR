"""Optional remote runner. Mount only synthetic evaluation lots and local models.

    python -m modal run tools/modal_capture_gate.py --source validation --mode heads --route monitor --out metrics.json
"""
from pathlib import Path
import subprocess
import sys

import modal

ROOT = Path(__file__).resolve().parents[1]
app = modal.App("pef-capture-gate")
image = (
    modal.Image.debian_slim(python_version="3.12")
    .apt_install("libgl1", "libegl1", "libglib2.0-0", "libdbus-1-3", "libxkbcommon0", "libfontconfig1")
    .pip_install("PyQt6", "imagehash", "mss", "openpyxl", "pandas", "python-dotenv")
    .pip_install("numpy", "Pillow", "torch==2.12.0", "torchvision", "timm==1.0.31", "safetensors")
    .env({"OMP_NUM_THREADS": "1", "HF_HUB_OFFLINE": "1", "QT_QPA_PLATFORM": "offscreen"})
    .add_local_dir(ROOT / "src", "/repo/src", ignore=["**/backup/**", "**/__pycache__/**"])
    .add_local_dir(ROOT / "tools", "/repo/tools", ignore=["**/__pycache__/**"])
    .add_local_dir(ROOT / "models/dinov3", "/repo/models/dinov3")
    .add_local_file(ROOT / "models/pef-beta/screen-head-patch.json", "/repo/models/pef-beta/screen-head-patch.json")
)
if modal.is_local():
    import json
    corpus = ROOT / "data/desktop-multiapp"
    pictures = {r["content"] for r in map(json.loads, (corpus / "examples.jsonl").read_text().splitlines())
                if r["split"] == "validazione"}
    allowed = pictures | {"manifest.jsonl", "examples.jsonl", "rapporto.json"}
    def skip(path):
        relative = path.relative_to(corpus) if path.is_absolute() else path
        return relative.as_posix() not in allowed and relative.as_posix() not in (".", "immagini")

    image = image.add_local_dir(corpus, "/repo/data/desktop-multiapp", ignore=skip)
    for lot in ("desktop", "capture-probe"):
        source = ROOT / "data/pef-beta" / lot
        if source.exists():
            image = image.add_local_dir(source, f"/repo/data/pef-beta/{lot}")


@app.function(image=image, cpu=4, memory=8192, timeout=10800)
def run(source, mode, route):
    out = Path("/tmp/measurement.json")
    proc = subprocess.run([sys.executable, "-m", "tools.capture_gate", "--mode", mode, "--source", source,
                           "--fresh", "data/pef-beta/capture-probe", "--route", route, "--out", str(out)],
                          cwd="/repo")
    if not out.exists():
        proc.check_returncode()
    return proc.returncode, out.read_bytes()


@app.local_entrypoint()
def main(out: str, source: str = "validation", mode: str = "locator", route: str = "monitor"):
    status, data = run.remote(source, mode, route)
    Path(out).write_bytes(data)
    if status:
        raise SystemExit(status)
