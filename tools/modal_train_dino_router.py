"""Train a linear head on frozen DINOv3 ViT-S/16 and benchmark it against the two prototype baselines.

    modal run tools/modal_train_dino_router.py --sides 224,448

Train, calibrate, and evaluate on native HD screenshots from the emulator corpus.
The benchmark starts at the browser viewport and uses practice-disjoint splits.
"""

from __future__ import annotations

import json
import statistics
import sys
import time
from collections import Counter
from collections.abc import Callable
from pathlib import Path
from typing import Any

import modal

from tools.dino_router_benchmark import Example, PAGES, REJECTS, calibrate, route_metrics, routing_examples
from tools.emulator_hd_corpus import HD_MARKER, HD_ROOT, read_hd_corpus

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs" / "emulator-hd-v1" / "dinov3-routing"
EDGE = "/repo/edge-agent"
ARCHIVE = Path(HD_ROOT) / "archive"
BACKBONE = "vit_small_patch16_dinov3.lvd1689m"
BACKBONE_REVISION = "3bf4720a82ec2066db88137180ff1f83a675cef0"
LABELS = PAGES + REJECTS
SEED = 7
THREADS = 4

app = modal.App("bper-dinov3-routing")
archive_volume = modal.Volume.from_name("ocria-nano-train").with_mount_options(read_only=True)
image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install("torch==2.12.0", "torchvision", "timm==1.0.31", "Pillow>=10.0.0")
    .add_local_python_source("tools.dino_router_benchmark", "tools.emulator_hd_corpus", "tools.content_labels")
)

if modal.is_local():
    for module in ("page_classifier.py", "page_registry.py", "image_ops.py"):
        image = image.add_local_file(ROOT / "src" / "edge-agent" / module, f"{EDGE}/{module}")
    image = image.add_local_dir(ROOT / "src" / "edge-agent" / "assets" / "templates" / "bper",
                                f"{EDGE}/assets/templates/bper", ignore=["*.png", "*.pt"])


def load_backbone() -> Any:
    """Use the same pinned upstream checkpoint for all artifacts of this router."""
    import timm
    from huggingface_hub import hf_hub_download

    weights = hf_hub_download(f"timm/{BACKBONE}", "model.safetensors", revision=BACKBONE_REVISION)
    return timm.create_model(BACKBONE, pretrained=False, checkpoint_path=weights, dynamic_img_size=True).eval()


def open_screen(example: Example) -> Any:
    from PIL import Image

    with Image.open(ARCHIVE / example.file) as source:
        if source.size != example.size:
            raise ValueError(f"Unexpected emulator screenshot size: {example.file} ({source.size})")
        return source.convert("RGB")


def fit_heads(features: Any, targets: Any) -> tuple[Any, dict[str, Callable[[Any], Any]], dict[str, Any]]:
    """Use identical normalized inputs and labels for class means and the supervised head."""
    import torch
    from torch import nn
    from torch.nn import functional as F

    unit_features = F.normalize(features, dim=1)
    centre = unit_features.mean(0)
    train = F.normalize(unit_features - centre, dim=1)
    counts = targets.bincount(minlength=len(LABELS))
    if not torch.all(counts > 0):
        raise ValueError(f"Absent training classes: {[label for label, count in zip(LABELS, counts) if not count]}")
    means = torch.stack([unit_features[targets == index].mean(0) for index in range(len(LABELS))])
    prototypes = F.normalize(means - centre, dim=1)
    linear = nn.Linear(train.shape[1], len(LABELS))
    optimizer = torch.optim.LBFGS(linear.parameters(), max_iter=75, line_search_fn="strong_wolfe")
    class_weights = counts.float().reciprocal()

    def objective() -> Any:
        optimizer.zero_grad()
        loss = F.cross_entropy(linear(train), targets, weight=class_weights) + 1e-4 * linear.weight.square().sum()
        loss.backward()
        return loss

    optimizer.step(objective)
    return centre, {"prototype": lambda vectors: vectors @ prototypes.T, "linear": linear.eval()}, {
        "centre": centre.tolist(), "labels": list(LABELS), "prototypes": prototypes.tolist(),
        "weight": linear.weight.detach().tolist(), "bias": linear.bias.detach().tolist(),
    }


def score_panels(examples: list[Example], predictions: list[str | None]) -> dict[str, Any]:
    panels: dict[str, list[tuple[Example, str | None]]] = {}
    for example, prediction in zip(examples, predictions, strict=True):
        panels.setdefault(example.split, []).append((example, prediction))
    return {
        panel: {"groups": len({example.group for example, _ in rows}),
                **route_metrics([example.label for example, _ in rows], [got for _, got in rows])}
        for panel, rows in panels.items()
    }


@app.function(image=image, cpu=(THREADS, THREADS), memory=8192, timeout=3600, volumes={"/recvol": archive_volume})
def train_and_benchmark(side: int) -> tuple[dict[str, Any], dict[str, Any]]:
    import timm
    import torch
    from PIL import Image
    from torch.nn.functional import normalize
    from torchvision.transforms import Compose, Normalize, ToTensor

    torch.manual_seed(SEED)
    torch.set_num_threads(THREADS)
    examples = routing_examples(read_hd_corpus(ARCHIVE))
    train = [row for row in examples if row.split == "train"]
    evaluation = [row for row in examples if row.split != "train"]
    model = load_backbone()
    cfg = model.pretrained_cfg
    to_tensor = Compose([ToTensor(), Normalize(cfg["mean"], cfg["std"])])

    @torch.no_grad()
    def encode(batch: list[Example]) -> Any:
        pixels = torch.stack([to_tensor(open_screen(row).resize((side, side), Image.Resampling.BICUBIC))
                              for row in batch])
        return model.forward_features(pixels)[:, 0]

    print(f"DINOv3 {side}px: embedding {len(train)} training frames on {THREADS} CPU threads", flush=True)
    vectors = torch.cat([encode(train[start:start + 8]) for start in range(0, len(train), 8)])
    centre, heads, checkpoint = fit_heads(vectors, torch.tensor([LABELS.index(row.label) for row in train]))
    for _ in range(3):
        encode(evaluation[:1])
    features, durations = [], []
    for row in evaluation:
        started = time.perf_counter()
        features.append(encode([row])[0])
        if row.split == "test":
            durations.append(1000 * (time.perf_counter() - started))
    vectors = normalize(normalize(torch.stack(features), dim=1) - centre, dim=1)
    calibration = [index for index, row in enumerate(evaluation) if row.split == "calibration"]
    results = {}
    with torch.no_grad():
        for name, head in heads.items():
            logits = head(vectors)
            scores, leading = logits[:, :len(PAGES)].max(1)
            margins = (scores - logits[:, len(PAGES):].max(1).values).tolist()
            threshold = calibrate([evaluation[i].label for i in calibration], [margins[i] for i in calibration])
            predictions = [PAGES[index] if margin >= threshold else None for index, margin in zip(leading.tolist(), margins)]
            results[name] = {"threshold": threshold, "panels": score_panels(evaluation, predictions)}
    settings = {"backbone": cfg.get("hf_hub_id", f"timm/{BACKBONE}"), "side": side, "mean": cfg["mean"], "std": cfg["std"],
                "timm": timm.__version__, "torch": torch.__version__, "seed": SEED, "dataset": HD_MARKER}
    checkpoint.update(settings, thresholds={name: row["threshold"] for name, row in results.items()})
    return {
        **settings, "parameters": sum(param.numel() for param in model.parameters()), "cpu_threads": THREADS,
        "decode_encode_ms_p50": statistics.median(durations), "train_frames": dict(Counter(row.label for row in train)),
        "results": results,
    }, checkpoint


@app.function(image=image, cpu=(THREADS, THREADS), memory=8192, timeout=3600, volumes={"/recvol": archive_volume})
def benchmark_production() -> dict[str, Any]:
    import torch

    sys.path.insert(0, EDGE)
    from image_ops import preprocess_for_ocr
    from page_classifier import BPERPagePrototypeClassifier, DEFAULT_CROP_ROI, DEFAULT_REJECT_MARGIN, DEFAULT_SIMILARITY_THRESHOLD

    torch.set_num_threads(THREADS)
    classifier = BPERPagePrototypeClassifier(
        Path(EDGE) / "assets/templates/bper", crop_roi=DEFAULT_CROP_ROI, min_reject_margin=DEFAULT_REJECT_MARGIN,
        similarity_threshold=DEFAULT_SIMILARITY_THRESHOLD, device="cpu",
    )
    evaluation = [row for row in routing_examples(read_hd_corpus(ARCHIVE)) if row.split == "test"]
    for _ in range(3):
        classifier.classify(preprocess_for_ocr(open_screen(evaluation[0])))
    info = classifier.info()
    if info["disabled"] or info["num_prototypes"] == 0:
        raise RuntimeError(f"DINOv2 production baseline unavailable: {info}")
    predictions, durations = [], []
    for row in evaluation:
        started = time.perf_counter()
        label, _ = classifier.classify(preprocess_for_ocr(open_screen(row)))
        durations.append(1000 * (time.perf_counter() - started))
        predictions.append(label.split()[-1] if label else None)
    return {"decode_route_ms_p50": statistics.median(durations), "cpu_threads": THREADS, "dataset": HD_MARKER,
            "panels": score_panels(evaluation, predictions)}


@app.function(image=image, cpu=(THREADS, THREADS), memory=8192, timeout=900, volumes={"/recvol": archive_volume})
def build_spatial_references() -> dict[str, Any]:
    """Build window and clipped-page references only from native HD training practices."""
    import torch
    from PIL import Image
    from torch.nn.functional import normalize
    from torchvision.transforms import Compose, Normalize, ToTensor

    sys.path.insert(0, EDGE)
    from page_classifier import PATCH_GRID_SIDE, _encode_patch_grids

    torch.set_num_threads(THREADS)
    model = load_backbone()
    cfg = model.pretrained_cfg
    transform = Compose([ToTensor(), Normalize(cfg["mean"], cfg["std"])])
    samples = routing_examples(read_hd_corpus(ARCHIVE))
    grid_side = PATCH_GRID_SIDE // 16
    grids = {}
    with torch.inference_mode():
        for label in PAGES:
            candidates = [row for row in samples if row.split == "train" and row.label == label]
            total = torch.zeros(grid_side, grid_side, model.num_features)
            for start in range(0, len(candidates), 8):
                pixels = torch.stack([
                    transform(open_screen(row).resize((PATCH_GRID_SIDE, PATCH_GRID_SIDE), Image.Resampling.BICUBIC))
                    for row in candidates[start:start + 8]
                ])
                patches = model.forward_features(pixels)[:, model.num_prefix_tokens:]
                total += normalize(patches, dim=-1).sum(dim=0).reshape_as(total)
            grids[f"screen {label}"] = normalize(total, dim=-1)
        detector = normalize(torch.stack(list(grids.values())).mean(dim=(0, 1, 2)), dim=0)
        return {"patch_detector": detector.tolist(), "patch_grids": _encode_patch_grids(grids)}


@app.local_entrypoint()
def spatial(head: str = "", destination: str = "") -> None:
    """Combine the evaluated 224px linear head with its spatial references."""
    source = Path(head) if head else OUT / "dinov3-224-head.json"
    dest = Path(destination) if destination else ROOT / "src/edge-agent/assets/templates/bper/dinov3-router.json"
    result = json.loads(source.read_text(encoding="utf-8"))
    if result["side"] != 224 or result["backbone"] != f"timm/{BACKBONE}" or result["dataset"] != HD_MARKER:
        raise ValueError(f"Head must be the 224px DINOv3 candidate trained on the native HD emulator corpus: {source}")
    call = build_spatial_references.spawn()
    print(f"DINOv3 spatial references call: {call.object_id}", flush=True)
    result.update(call.get(), backbone_revision=BACKBONE_REVISION)
    result.pop("prototypes")
    dest.write_text(json.dumps(result, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"DINOv3 router artifact: {dest}")


@app.local_entrypoint()
def main(sides: str = "224,448") -> None:
    requested = tuple(dict.fromkeys(int(value) for value in sides.split(",")))
    if not all(side in (224, 448) for side in requested):
        raise ValueError("Choose one or both measured resolutions: 224,448")
    OUT.mkdir(parents=True, exist_ok=True)
    print(f"Modal will load pretrained timm/{BACKBONE} from Hugging Face and the pinned DINOv2 baseline.", flush=True)
    baseline = benchmark_production.spawn()
    candidates = {side: train_and_benchmark.spawn(side) for side in requested}
    print(f"DINOv2 call: {baseline.object_id}", flush=True)
    for side, call in candidates.items():
        print(f"DINOv3 {side}px call: {call.object_id}", flush=True)
    failures = []
    for side, call in candidates.items():
        try:
            report, checkpoint = call.get()
        except Exception as failure:
            failures.append(f"DINOv3 {side}px: {failure}")
            continue
        (OUT / f"dinov3-{side}-head.json").write_text(json.dumps(checkpoint, indent=2), encoding="utf-8")
        (OUT / f"dinov3-{side}-metrics.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    try:
        (OUT / "dinov2-production-metrics.json").write_text(json.dumps(baseline.get(), indent=2), encoding="utf-8")
    except Exception as failure:
        failures.append(f"DINOv2: {failure}")
    if failures:
        raise SystemExit("\n".join(failures))
    print(f"Reports and trained heads: {OUT}")
