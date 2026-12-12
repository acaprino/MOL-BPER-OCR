"""Run this repository's framing benchmark on Modal: nothing is computed or downloaded on this machine.

    env -u HTTPS_PROXY -u HTTP_PROXY .venv/Scripts/python.exe -m modal run tools/modal_benchmark_framing.py

tools/make_framing_corpus.py composes the nine screenshots of the reference practice into synthetic
desktops with rectangles known to the pixel; tools/benchmark_backbones.py finds them with each
backbone and reports overlap, edge error and seconds per frame. Each backbone runs in its own
container on the same corpus (same seed).

What travels: the nine screenshots of the reference practice (role: training) and the two tools.
The containers download the public weights. The DINOv3 ones come under the DINOv3 License, which
the owner accepted on 2026-12-02 for measuring.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import modal

ROOT = Path(__file__).resolve().parents[1]
REPO = "/repo"
REPORT = ROOT / ".scratch" / "monitor-schermo" / "misura-inquadratura.json"
PAGES = ROOT / "data" / "dataset" / "pratiche" / "51350695"
BACKBONES = (
    "timm:vit_small_patch16_dinov3.lvd1689m",
    "timm:convnext_tiny.dinov3_lvd1689m",
    "timm:convnext_tiny.dinov3_lvd1689m@stage3",
    "dinov2_vits14_reg",  # the fallback if the DINOv3 License cannot be shipped
)

app = modal.App("bper-benchmark-framing")
image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install("torch==2.12.0", "torchvision", "timm", "Pillow>=10.0.0", "numpy")
    .env({"OMP_NUM_THREADS": "4"})
    .add_local_dir(str(PAGES), f"{REPO}/pages", ignore=["*.csv", "*.json"])
    .add_local_file(str(ROOT / "tools" / "make_framing_corpus.py"), f"{REPO}/tools/make_framing_corpus.py")
    .add_local_file(str(ROOT / "tools" / "benchmark_backbones.py"), f"{REPO}/tools/benchmark_backbones.py")
)


@app.function(image=image, cpu=4.0, memory=8192, timeout=3600, retries=0)
def benchmark(backbone: str, per_page: int, seed: int, limit: int) -> dict[str, Any]:
    subprocess.run([sys.executable, "tools/make_framing_corpus.py", "--pages", "pages", "--out", "/tmp/corpus",
                    "--per-page", str(per_page), "--seed", str(seed)], cwd=REPO, check=True)
    done = subprocess.run([sys.executable, "tools/benchmark_backbones.py", "--corpus", "/tmp/corpus", "--pages", "pages",
                           "--backbones", backbone, "--limit", str(limit), "--report", "/tmp/report.json"],
                          cwd=REPO, capture_output=True, text=True)
    report = Path("/tmp/report.json")
    return {"backbone": backbone, "output": (done.stdout + done.stderr)[-1500:],
            "stats": json.loads(report.read_text(encoding="utf-8")).get(backbone) if report.exists() else None}


@app.local_entrypoint()
def main(per_page: int = 8, seed: int = 0, limit: int = 0, only: str = "") -> None:
    """`--limit N` reads the first N compositions only (a quick check); `--only` takes backbone names."""
    chosen = [name for name in BACKBONES if not only or name in only.split(",")]
    rows = list(benchmark.starmap((name, per_page, seed, limit) for name in chosen))
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")
    for row in rows:
        sys.stdout.buffer.write(f"{row['backbone']}: {json.dumps(row['stats'])}\n".encode("utf-8"))
        if row["stats"] is None:
            sys.stdout.buffer.write((row["output"] + "\n").encode("utf-8", "replace"))
