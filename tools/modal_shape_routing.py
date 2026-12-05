"""Route every screenshot of the window-shape test set through the shipped desktop router, on Modal.

    env -u HTTPS_PROXY -u HTTP_PROXY .venv/Scripts/python.exe -m modal run tools/modal_shape_routing.py [--root <smoke root>]

The router is built as tests/test_dinov3_router.py builds it: MLPageRouter over the shipped templates, with the
DINOv3 weights prepared by tools/bundle_dinov3.py. It measures the frozen head; nothing is trained or tuned.
Writes outputs/emulator-shapes-v2/router-by-shape.json (router-by-shape-<root name>.json for another root):
route_metrics per shape and role, the random family in width and aspect buckets per role, the Home page apart, the
states each window could not show, the answers by emulator state, and the router's answer for every screenshot. The
reader scores a whole-table Elenco pair once, as view 1.
"""

from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import modal

from tools.dino_router_benchmark import REJECTS, route_metrics
from tools.window_shape_corpus import (
    HOME_KIND, NAMED, RANDOM, SHAPES_MARKER, SHAPES_ROOT, aspect_bucket, output_path,
    read_shape_corpus, read_shape_dropped, shape_label, shape_spec, width_bucket,
)

ROOT = Path(__file__).resolve().parents[1]
REPO = "/repo"
DINO_WEIGHTS = Path("models/dinov3/model.safetensors")
RANDOM_SHAPES_PER_JOB = 10

app = modal.App("bper-shape-routing")
image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install("torch==2.12.0", "torchvision", "timm==1.0.31", "Pillow>=10.0.0")
    .add_local_dir(str(ROOT / "src" / "edge-agent"), f"{REPO}/src/edge-agent",
                   ignore=["backup/**", "assets/**/*.pt", "assets/**/*.png", "**/__pycache__/**"])
    .add_local_python_source("tools.window_shape_corpus", "tools.dino_router_benchmark", "tools.emulator_hd_corpus",
                             "tools.content_labels")
)
if modal.is_local():  # app_paths.models_dir() resolves to /repo/models in the container
    image = image.add_local_file(ROOT / DINO_WEIGHTS, f"{REPO}/{DINO_WEIGHTS.as_posix()}")
volume = modal.Volume.from_name("ocria-nano-train").with_mount_options(read_only=True)


@app.function(image=image, cpu=1.0, memory=1024, timeout=300, volumes={"/recvol": volume})
def set_layout(root: str) -> tuple[list[str], list[dict[str, str]]]:
    """The shapes the published set holds, named first, and the states it could not show."""
    shapes = sorted({s.shape for s in read_shape_corpus(Path(root))}, key=lambda s: (s.startswith("random-"), s))
    return shapes, read_shape_dropped(Path(root))


@app.function(image=image, cpu=2.0, memory=4096, timeout=1800, retries=0, volumes={"/recvol": volume})
def route_shapes(root: str, shapes: list[str]) -> list[dict[str, Any]]:
    """The desktop router's answer for every labelled screenshot of some window shapes."""
    sys.path.insert(0, f"{REPO}/src/edge-agent")
    import torch
    from PIL import Image

    import app_paths
    from dinov3_router import DINOv3PageClassifier
    from llm_router import MLPageRouter

    def check_loaded() -> None:  # a classifier that fails to load rejects every frame instead of raising
        if not isinstance(router.classifier, DINOv3PageClassifier) or router.classifier._disabled:
            raise RuntimeError("The desktop router did not load its DINOv3 classifier")

    torch.set_num_threads(2)
    router = MLPageRouter(app_paths.templates_dir())
    check_loaded()
    rows = []
    for screen in read_shape_corpus(Path(root)):
        if screen.shape not in shapes or screen.label is None:
            continue
        with Image.open(Path(root) / screen.file) as source:
            if source.size != screen.size:
                raise ValueError(f"Unexpected screenshot size: {screen.file} {source.size}")
            frame = source.convert("RGB")
        result = router.route(frame)
        rows.append({
            "id": screen.id, "shape": screen.shape, "family": screen.family, "size": list(screen.size),
            "practice": screen.practice, "role": screen.role, "kind": screen.kind, "label": screen.label,
            "sha256": screen.sha256,
            "page": result.page_type.split()[-1] if result.page_type else None,
            "confidence": round(result.confidence, 4),
            "margin": None if result.margin is None else round(float(result.margin), 4),
            "runner_up": result.runner_up, "reason": result.reason,
        })
    check_loaded()
    return rows


def _by_kind(rows: list[dict[str, Any]]) -> dict[str, Any]:
    counts: dict[str, Counter[str]] = defaultdict(Counter)
    for row in rows:
        counts[row["kind"]][row["page"] or "reject"] += 1
    return {kind: {"label": shape_label(kind), "frames": found.total(), "predictions": dict(found)}
            for kind, found in sorted(counts.items())}


def _panel(rows: list[dict[str, Any]], dropped: list[dict[str, str]]) -> dict[str, Any]:
    """route_metrics per role without the Home page, which is reported apart.

    ``dropped`` are the states of these shapes the window could not show: no frame, so no score, listed per role.
    """
    report: dict[str, Any] = {}
    shapes = {row["shape"] for row in rows}
    for role in sorted({row["role"] for row in rows if row["role"]}):
        panel = [row for row in rows if row["role"] == role]
        lost = Counter(d["kind"] for d in dropped if d["shape"] in shapes and d["role"] == role)
        report[role] = {**route_metrics([row["label"] for row in panel], [row["page"] for row in panel]),
                        "by_kind": _by_kind(panel), "dropped": dict(lost)}
    home = Counter(row["page"] or "reject" for row in rows if row["kind"] == HOME_KIND)
    report["home"] = {"frames": home.total(), "predictions": dict(home)}
    return report


def _shape_report(shape: str, rows: list[dict[str, Any]], dropped: list[dict[str, str]]) -> dict[str, Any]:
    spec = shape_spec(shape)
    return {"family": rows[0]["family"], "viewport": list(spec.viewport), "scale": spec.scale,
            "pixels": list(spec.pixels), **_panel(rows, dropped)}


def _bucket_reports(rows: list[dict[str, Any]], dropped: list[dict[str, str]]) -> dict[str, Any]:
    """The random family by width and by aspect bucket: the sizes and practices behind each cell, then the panel."""
    random_rows = [row for row in rows if row["family"] == RANDOM]
    reports: dict[str, Any] = {}
    for axis, bucket_of in (("width", lambda size: width_bucket(size[0])), ("aspect", aspect_bucket)):
        cells: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for row in random_rows:
            cells[bucket_of(tuple(row["size"]))].append(row)
        reports[axis] = {bucket: {"sizes": len({row["shape"] for row in cell}),
                                  "practices": len({row["practice"] for row in cell if row["practice"]}),
                                  **_panel(cell, dropped)}
                         for bucket, cell in sorted(cells.items())}
    return reports


def _confusions(metrics: dict[str, Any]) -> str:
    """Wrong answers as label->answer xN, rejects included."""
    return ", ".join(f"{label}->{got} x{count}" for label, entry in metrics["by_label"].items()
                     for got, count in sorted(entry["predictions"].items())
                     if got != label and not (label in REJECTS and got == "reject"))


def _print_panel(name: str, report: dict[str, Any]) -> None:
    home = report["home"]
    home_text = "rejected" if home["predictions"] == {"reject": home["frames"]} else str(home["predictions"])
    for role in ("controllo", "test"):
        metrics = report.get(role)
        if metrics is None:
            continue
        drops = sum(metrics["dropped"].values())
        print(f"{name:18} {role:10} {metrics['target_frames']:7} {metrics['correct_page']:7} "
              f"{metrics['false_rejects']:5} {metrics['false_accepts']:5} {home_text:>9} {drops:5}  "
              f"{_confusions(metrics)}")


@app.local_entrypoint()
def main(root: str = SHAPES_ROOT) -> None:
    shapes, dropped = set_layout.remote(root)
    named = [shape for shape in shapes if not shape.startswith("random-")]
    randoms = [shape for shape in shapes if shape.startswith("random-")]
    jobs = [[shape] for shape in named] + [randoms[i:i + RANDOM_SHAPES_PER_JOB]
                                            for i in range(0, len(randoms), RANDOM_SHAPES_PER_JOB)]
    rows = [row for batch in route_shapes.starmap([(root, job) for job in jobs]) for row in batch]
    role_of = {row["practice"]: row["role"] for row in rows if row["practice"]}
    dropped = [{**d, "role": role_of[d["practice"]]} for d in dropped]
    by_shape = {shape: _shape_report(shape, [row for row in rows if row["shape"] == shape], dropped)
                for shape in shapes}
    buckets = _bucket_reports(rows, dropped)
    out = output_path("router-by-shape", root)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"corpus": SHAPES_MARKER, "root": root, "shapes": by_shape, "random_buckets": buckets,
                               "dropped": dropped, "rows": rows}, ensure_ascii=False, indent=1), encoding="utf-8")
    header = (f"{'':18} {'role':10} {'targets':>7} {'correct':>7} {'f.rej':>5} {'f.acc':>5} {'home':>9}"
              f" {'drop':>5}  confusions")
    print(f"Named shapes\n{header}")
    for shape in named:
        _print_panel(shape, by_shape[shape])
    for axis, cells in buckets.items():
        print(f"\nRandom family by {axis} ({NAMED} shapes excluded)\n{header}")
        for bucket, report in cells.items():
            _print_panel(f"{bucket} ({report['sizes']} sizes)", report)
    print(f"Wrote {out}")
