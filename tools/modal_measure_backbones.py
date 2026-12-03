"""Historical page-separation and localization experiment for the reports in .scratch/monitor-schermo.

The current model benchmark is tools/modal_train_dino_router.py and uses the native HD emulator corpus.

`main` measures the pages; `where` measures, for the two DINOv3 finalists, how well their dense
features find the window on a monitor frame (see "Where the window is" below).

This answers one question of the software selection, the one that can disqualify a candidate: with
reference screens only and no training, does one global vector separate the pages, including the
ones that differ by an open tooltip? Where the application is and whether it is there at all are
other measures: they need the corpus with known rectangles and labelled foreign screens.

In the original experiment, the CPU containers received the training and control screenshots and
loaded the candidates' public weights from Hugging Face.

Protocol, the same for every candidate: leave one practice out; the class means of the other
practices are the prototypes; each held-out screen goes to the nearest prototype by centred cosine,
the scoring rule of page_classifier.py. A screen whose class appears in no other practice has no
reference and is not scored. The row "produzione" is the shipped classifier with the shipped
prototypes on the same screens, the reference practice excluded: it knows each page from one image.
"""

from __future__ import annotations

import csv
import inspect
import json
import statistics
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Any

import modal

ROOT = Path(__file__).resolve().parents[1]
DATASET = ROOT / "data" / "dataset"
REPO = "/repo"
REPORT = ROOT / ".scratch" / "monitor-schermo" / "misura-pagine.json"

# name -> public Hugging Face repository: transformers format, or `timm:<model>` for a timm model.
# A gated or unsupported repository shows up as "not_measured" with the refusal as its reason.
CANDIDATES: dict[str, str] = {
    "dinov2-vits14": "facebook/dinov2-small",
    "dinov2-vits14-reg": "facebook/dinov2-with-registers-small",
    "pe-spatial-s16": "timm:vit_pe_spatial_small_patch16_512.fb",
    "pe-spatial-t16": "timm:vit_pe_spatial_tiny_patch16_512.fb",
    # DINOv3 License, accepted by the owner on 2026-12-02 for measuring; shipping needs a legal reading.
    "dinov3-vits16": "timm:vit_small_patch16_dinov3.lvd1689m",
    "dinov3-convnext-tiny": "timm:convnext_tiny.dinov3_lvd1689m",
}
CONVNEXT_STRIDE = 32
SIDES = (224, 448)
WARMUP = 3


def _closed_practices() -> list[str]:
    """The test practices stay on this machine."""
    if not modal.is_local():
        return []
    with (DATASET / "pratiche.csv").open(encoding="utf-8-sig", newline="") as table:
        return [row["Pratica"] for row in csv.DictReader(table, delimiter=";") if row["Ruolo"] == "test"]


app = modal.App("bper-measure-backbones")
image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install("torch==2.12.0", "torchvision", "transformers==5.15.0", "safetensors", "huggingface_hub",
                 "timm", "Pillow>=10.0.0", "numpy")
    .add_local_dir(str(DATASET / "pratiche"), f"{REPO}/data/dataset/pratiche",
                   ignore=[f"{practice}/**" for practice in _closed_practices()])
    .add_local_file(str(DATASET / "pratiche.csv"), f"{REPO}/data/dataset/pratiche.csv")
    .add_local_file(str(DATASET / "schermate.csv"), f"{REPO}/data/dataset/schermate.csv")
    .add_local_file(str(ROOT / "tools" / "reference" / "fotogrammi.json"), f"{REPO}/tools/reference/fotogrammi.json")
    .add_local_dir(str(ROOT / "src" / "edge-agent"), f"{REPO}/src/edge-agent",
                   ignore=["backup/**", "assets/**/*.pt", "assets/**/*.png", "**/__pycache__/**"])
)


# ============================================================
# Screens and scoring (no model)
# ============================================================

def _label(row: dict[str, str]) -> str:
    return f"{row['Pagina']}/{row['Variante']}" if row["Variante"] else row["Pagina"]


def open_screens(dataset: Path) -> list[dict[str, str]]:
    """Every screen of a training or control practice: practice, label, path."""
    with (dataset / "pratiche.csv").open(encoding="utf-8-sig", newline="") as table:
        role = {row["Pratica"]: row["Ruolo"] for row in csv.DictReader(table, delimiter=";")}
    with (dataset / "schermate.csv").open(encoding="utf-8-sig", newline="") as table:
        rows = [row for row in csv.DictReader(table, delimiter=";") if role[row["Pratica"]] != "test"]
    return [{"practice": row["Pratica"], "label": _label(row), "path": str(dataset / row["File"])} for row in rows]


def summarize(truth: list[str], predicted: list[str | None]) -> dict[str, Any]:
    """Accuracy on the full label and on the page alone, per label, and the commonest confusions."""
    scored = [(want, got) for want, got in zip(truth, predicted) if got != "-"]
    per_label: dict[str, list[int]] = {}
    for want, got in scored:
        per_label.setdefault(want, []).append(int(want == got))
    wrong = Counter(f"{want} -> {got}" for want, got in scored if want != got)
    return {
        "scored": len(scored),
        "without_reference": len(truth) - len(scored),
        "label_accuracy": round(sum(want == got for want, got in scored) / len(scored), 3) if scored else None,
        "page_accuracy": round(
            sum(got is not None and want.split("/")[0] == got.split("/")[0] for want, got in scored) / len(scored), 3
        ) if scored else None,
        "per_label": {label: f"{sum(hits)}/{len(hits)}" for label, hits in sorted(per_label.items())},
        "confusions": dict(wrong.most_common(6)),
    }


def leave_one_practice_out(vectors: Any, labels: list[str], practices: list[str]) -> list[str | None]:
    """Nearest class mean by centred cosine, the references never from the screen's own practice.

    "-" marks a screen whose label no other practice shows.
    """
    import torch
    from torch.nn.functional import normalize

    vectors = normalize(vectors, dim=1)
    predicted: list[str | None] = ["-"] * len(labels)
    for held in sorted(set(practices)):
        others = [i for i, practice in enumerate(practices) if practice != held]
        centre = vectors[others].mean(0)
        classes = sorted({labels[i] for i in others})
        prototypes = normalize(torch.stack([
            vectors[[i for i in others if labels[i] == name]].mean(0) - centre for name in classes
        ]), dim=1)
        for i, practice in enumerate(practices):
            if practice == held and labels[i] in classes:
                predicted[i] = classes[int(torch.argmax(prototypes @ normalize(vectors[i] - centre, dim=0)))]
    return predicted


def _self_check() -> None:
    """The scoring must separate what is separable and leave an unreferenced label unscored."""
    import torch

    vectors = torch.tensor([[1.0, 0.0, 0.1], [0.0, 1.0, 0.1], [0.9, 0.1, 0.1], [0.1, 0.9, 0.1], [0.0, 0.0, 1.0]])
    labels, practices = ["a", "b", "a", "b", "c"], ["p1", "p1", "p2", "p2", "p2"]
    assert leave_one_practice_out(vectors, labels, practices) == ["a", "b", "a", "b", "-"]
    assert summarize(labels, ["a", "b", "b", "b", "-"])["label_accuracy"] == 0.75
    # A window clipped by the left edge keeps column 0; a stray cell elsewhere is not the window.
    grid = [[False] * 6 for _ in range(5)]
    for row in (1, 2, 3):
        grid[row][0] = grid[row][1] = grid[row][2] = True
    grid[0][5] = True
    assert largest_region(grid) == (1, 0, 4, 3)
    assert largest_region([[False, False]]) is None
    assert framing((100, 100, 948, 779), (100, 100, 948, 779)) == {"within": True, "edge": 0, "iou": 1.0}
    assert framing((0, 0, 1920, 1080), (536, 200, 1384, 879))["within"] is False
    assert framing(None, (0, 0, 10, 10)) == {"within": False, "edge": None, "iou": 0.0}
    assert separation([0.9, 0.8], [0.1, 0.2, 0.3]) == 1.0 and separation([0.1], [0.9]) == 0.0


# ============================================================
# Candidates
# ============================================================

def _load(repository: str) -> dict[str, Any]:
    """A backbone as `encode(pixels) -> (global vector, patch tokens)`, with what its input must look like."""
    if repository.startswith("timm:"):
        import timm

        model = timm.create_model(repository[5:], pretrained=True).eval()
        config = model.pretrained_cfg
        prefix = int(getattr(model, "num_prefix_tokens", 0))
        convolutional = not hasattr(model, "patch_embed")

        def encode(pixels: Any) -> tuple[Any, Any]:
            features = model.forward_features(pixels)
            if convolutional:  # a feature map, not a token sequence
                return model.forward_head(features, pre_logits=True)[0], features[0].flatten(1).T
            # The class token where the model has one, else the model's own pooling.
            head = features[0, 0] if prefix else model.forward_head(features, pre_logits=True)[0]
            return head, features[0, prefix:]

        return {
            "model": model, "encode": encode,
            "patch": CONVNEXT_STRIDE if convolutional else int(model.patch_embed.patch_size[0]),
            "mean": config["mean"], "std": config["std"],
            "sides": SIDES if convolutional or getattr(model, "dynamic_img_size", False) or not config.get(
                "fixed_input_size") else (int(config["input_size"][-1]),),
            "global_vector": "pooled feature map" if convolutional else "class token" if prefix else "model pooling",
            "prefix_tokens": prefix,
        }

    from transformers import AutoImageProcessor, AutoModel

    loaded = AutoModel.from_pretrained(repository)
    model = getattr(loaded, "vision_model", loaded).eval()
    processor = AutoImageProcessor.from_pretrained(repository)
    patch = int(model.config.patch_size)
    accepts_any_size = "interpolate_pos_encoding" in inspect.signature(model.forward).parameters
    extra = {"interpolate_pos_encoding": True} if accepts_any_size else {}

    def encode(pixels: Any) -> tuple[Any, Any]:
        out = model(pixel_values=pixels, **extra)
        tokens = out.last_hidden_state[0]
        head = getattr(out, "pooler_output", None)
        patches = (pixels.shape[-2] // patch) * (pixels.shape[-1] // patch)
        return (head[0] if head is not None else tokens[0]), tokens[-patches:]

    return {"model": model, "encode": encode, "patch": patch, "mean": processor.image_mean,
            "std": processor.image_std, "sides": SIDES, "global_vector": "class token", "prefix_tokens": None}


@app.function(image=image, cpu=4.0, memory=8192, timeout=3600, retries=0)
def measure(name: str, repository: str) -> dict[str, Any]:
    import torch
    from PIL import Image
    from torchvision import transforms as T

    _self_check()
    torch.set_num_threads(4)
    screens = open_screens(Path(REPO) / "data" / "dataset")
    labels, practices = [s["label"] for s in screens], [s["practice"] for s in screens]
    try:
        backbone = _load(repository)
    except Exception as exc:  # noqa: BLE001 - a gated or unsupported repository is a result, not a crash
        return {"name": name, "repository": repository, "not_measured": f"{type(exc).__name__}: {str(exc)[:200]}"}

    normalize = T.Normalize(mean=backbone["mean"], std=backbone["std"])
    result: dict[str, Any] = {
        "name": name, "repository": repository, "screens": len(screens),
        "parameters_millions": round(sum(p.numel() for p in backbone["model"].parameters()) / 1e6, 1),
        "global_vector": backbone["global_vector"], "prefix_tokens": backbone["prefix_tokens"],
        "mean": list(backbone["mean"]), "std": list(backbone["std"]), "sides": {},
    }
    for requested in backbone["sides"]:
        side = round(requested / backbone["patch"]) * backbone["patch"]
        pooled, mean_patch, seconds = [], [], []
        try:
            for screen in screens:
                with Image.open(screen["path"]) as picture:
                    squashed = picture.convert("RGB").resize((side, side), Image.Resampling.BICUBIC)
                pixels = normalize(T.ToTensor()(squashed)).unsqueeze(0)
                started = time.perf_counter()
                with torch.no_grad():
                    vector, patches = backbone["encode"](pixels)
                seconds.append(time.perf_counter() - started)
                pooled.append(vector)
                mean_patch.append(patches.mean(0))
        except Exception as exc:  # noqa: BLE001 - a size the model refuses is reported for that size only
            result["sides"][str(side)] = {"not_measured": f"{type(exc).__name__}: {str(exc)[:200]}"}
            continue
        result["sides"][str(side)] = {
            "ms_per_frame": round(1000 * statistics.median(seconds[WARMUP:]), 1),
            "pooled": summarize(labels, leave_one_practice_out(torch.stack(pooled), labels, practices)),
            "mean_patch": summarize(labels, leave_one_practice_out(torch.stack(mean_patch), labels, practices)),
        }
    return result


@app.function(image=image, cpu=4.0, memory=8192, timeout=3600, retries=0)
def measure_production() -> dict[str, Any]:
    """The shipped classifier and prototypes, as the capture worker calls them."""
    import torch
    from PIL import Image

    sys.path.insert(0, f"{REPO}/src/edge-agent")
    from image_ops import preprocess_for_ocr
    from page_classifier import (
        BPERPagePrototypeClassifier, DEFAULT_CROP_ROI, DEFAULT_REJECT_MARGIN, DEFAULT_SIMILARITY_THRESHOLD,
    )

    torch.set_num_threads(4)
    dataset = Path(REPO) / "data" / "dataset"
    frames = json.loads((Path(REPO) / "tools" / "reference" / "fotogrammi.json").read_text(encoding="utf-8"))
    screens = open_screens(dataset)
    by_path = {Path(s["path"]).as_posix(): s["label"] for s in screens}
    page_of = {
        screen: by_path[(dataset / "pratiche" / frames["pratica"] / f"{stem}.png").as_posix()]
        for screen, stem in frames["fotogrammi"].items()
    }
    classifier = BPERPagePrototypeClassifier(
        templates_dir=Path(REPO) / "src" / "edge-agent" / "assets" / "templates" / "bper",
        crop_roi=DEFAULT_CROP_ROI, similarity_threshold=DEFAULT_SIMILARITY_THRESHOLD,
        min_reject_margin=DEFAULT_REJECT_MARGIN, device="cpu",
    )
    truth, predicted, seconds, own_pages = [], [], [], 0
    for screen in screens:
        if screen["label"] not in page_of.values():
            continue
        with Image.open(screen["path"]) as picture:
            prepared = preprocess_for_ocr(
                picture.convert("RGB"), scale=None, unsharp_amount=0.8, unsharp_radius=1.2,
                unsharp_threshold=2, contrast_stretch=True,
            )
        started = time.perf_counter()
        label, _score = classifier.classify(prepared)
        if screen["practice"] == frames["pratica"]:
            # The pages the prototypes were built from: anything short of all of them means this row is miswired.
            own_pages += int(page_of.get(label) == screen["label"])
            continue
        seconds.append(time.perf_counter() - started)
        truth.append(screen["label"])
        predicted.append(page_of.get(label) if label else None)
    return {
        "name": "produzione", "repository": "dinov2_vits14 (torch.hub) + prototipi distribuiti",
        "reference_practice_recognized": f"{own_pages}/{len(page_of)}",
        "ms_per_frame": round(1000 * statistics.median(seconds[WARMUP:]), 1),
        "unrecognized": sum(got is None for got in predicted),
        "pooled": summarize(truth, predicted),
    }


# ============================================================
# Where the window is (the two DINOv3 finalists)
# ============================================================
#
# A monitor frame goes through the backbone once. Each cell of its feature map is scored by its
# nearest reference token (centred cosine against a bank of window tokens from other practices);
# cells that score like a real window form a mask, and the bounding box of the largest connected
# region is the answer. This is a minimal rule, the same for both models, not the product's
# algorithm: it compares what the dense features of each model make possible.
#
# No practice scores against its own tokens: the practices other than the reference one are split
# in two groups, and a scene is read with the knowledge of the other group (the reference practice
# with the first group's). The threshold comes from calibration practices that are in no bank.
#
# Limits: the windows are pasted screenshots, so nothing here says how a resized (reflowed) browser
# behaves; the frames without a window are three drawn backgrounds, so "is it there" is only hinted
# at; the rectangle is the screenshot, browser frame included.

LOCATE_REPORT = ROOT / ".scratch" / "monitor-schermo" / "misura-posizione.json"
# The owner narrowed the selection to these two on 2026-12-02.
LOCATORS: dict[str, str] = {name: CANDIDATES[name] for name in ("dinov3-vits16", "dinov3-convnext-tiny")}
FRAMING_TOLERANCE = 0.04  # the tolerance of tests/test_screen_monitor.py
BANK_TOKENS = 20_000
BANK_PRACTICES, CALIBRATION_PRACTICES = 3, 2
THRESHOLD_QUANTILE = 0.10  # fixed before the first run, not tuned on any result
LARGE_SCREENS_PER_PRACTICE = 4
PAGE_SIDE = 448
DESKTOP = (32, 34, 38)
Rect = tuple[int, int, int, int]


def largest_region(mask: list[list[bool]]) -> tuple[int, int, int, int] | None:
    """Bounding box (top, left, bottom, right; ends excluded) of the largest 4-connected region."""
    rows, cols = len(mask), len(mask[0])
    seen = [[False] * cols for _ in range(rows)]
    best: tuple[int, tuple[int, int, int, int]] | None = None
    for row in range(rows):
        for col in range(cols):
            if not mask[row][col] or seen[row][col]:
                continue
            seen[row][col], stack, cells = True, [(row, col)], []
            while stack:
                r, c = stack.pop()
                cells.append((r, c))
                for nr, nc in ((r - 1, c), (r + 1, c), (r, c - 1), (r, c + 1)):
                    if 0 <= nr < rows and 0 <= nc < cols and mask[nr][nc] and not seen[nr][nc]:
                        seen[nr][nc] = True
                        stack.append((nr, nc))
            if best is None or len(cells) > best[0]:
                rs, cs = [r for r, _ in cells], [c for _, c in cells]
                best = (len(cells), (min(rs), min(cs), max(rs) + 1, max(cs) + 1))
    return best[1] if best else None


def framing(found: Rect | None, visible: Rect) -> dict[str, Any]:
    """The size check of tests/test_screen_monitor.py, the worst edge in pixels and the overlap."""
    if found is None:
        return {"within": False, "edge": None, "iou": 0.0}
    sizes = ((found[2] - found[0], visible[2] - visible[0]), (found[3] - found[1], visible[3] - visible[1]))
    shared = (max(0, min(found[2], visible[2]) - max(found[0], visible[0]))
              * max(0, min(found[3], visible[3]) - max(found[1], visible[1])))
    union = sizes[0][0] * sizes[1][0] + sizes[0][1] * sizes[1][1] - shared
    return {
        "within": all(abs(got - want) <= FRAMING_TOLERANCE * want for got, want in sizes),
        "edge": max(abs(got - want) for got, want in zip(found, visible)),
        "iou": round(shared / union, 3),
    }


def separation(inside: list[float], outside: list[float]) -> float | None:
    """Chance that a cell of the window outscores a cell outside it (area under the ROC curve)."""
    if not inside or not outside:
        return None
    order = sorted([(score, 1) for score in inside] + [(score, 0) for score in outside])
    rank_sum = sum(rank for rank, (_, is_inside) in enumerate(order) if is_inside)
    return round((rank_sum - len(inside) * (len(inside) - 1) / 2) / (len(inside) * len(outside)), 4)


def _another_application(draw: Any, rect: Rect) -> None:
    """A light window with a title bar and rows of content, like a mail client."""
    left, top, right, bottom = rect
    draw.rectangle(rect, fill=(246, 246, 248))
    draw.rectangle((left, top, right, top + 34), fill=(0, 99, 177))
    for row in range(top + 60, bottom - 20, 28):
        draw.rectangle((left + 24, row, right - 40 - (row * 7) % 220, row + 9), fill=(120, 124, 130))


def compose(kind: str, window: Any, size: tuple[int, int]) -> tuple[Any, Rect | None]:
    """A monitor frame and the visible part of the window in it: the scenes of tests/test_screen_monitor.py,
    plus a maximized window. `window=None` gives the same frame with no window."""
    from PIL import Image, ImageDraw, ImageOps

    width, height = size
    frame = Image.new("RGB", size, DESKTOP)
    at = (0, 0)
    if kind == "busy":
        frame = ImageOps.colorize(Image.linear_gradient("L").resize(size), (18, 52, 110), (176, 92, 44))
        draw = ImageDraw.Draw(frame)
        _another_application(draw, (60, 70, 1010, 760))
        draw.rectangle((0, height - 40, width, height), fill=(24, 24, 28))
        at = (760, 150) if width <= 1920 else (500, 200)
    elif kind == "remote":
        session = (160, 50, width - 160, height - 50)
        draw = ImageDraw.Draw(frame)
        draw.rectangle(session, fill=(0, 120, 124))
        draw.rectangle((session[0], session[1], session[2], session[1] + 30), fill=(240, 240, 240))
        draw.rectangle((session[0], session[3] - 40, session[2], session[3]), fill=(24, 24, 28))
        at = (session[0] + 420, session[1] + 110)
    elif kind == "maximized":
        ImageDraw.Draw(frame).rectangle((0, height - 40, width, height), fill=(24, 24, 28))
    if window is None:
        return frame, None
    if kind == "plain":
        at = ((width - window.width) // 2, (height - window.height) // 2)
    elif kind == "off-edge":
        at = (-(window.width // 10), (height - window.height) // 2)
    elif kind == "corner":
        at = (0, 0)
    frame.paste(window, at)
    return frame, (max(at[0], 0), max(at[1], 0), min(at[0] + window.width, width), min(at[1] + window.height, height))


def _load_dense(repository: str) -> dict[str, Any]:
    """A timm backbone as `encode(pixels) -> (global vector, {layer: rows x cols x channels})`."""
    import timm

    model = timm.create_model(repository[5:], pretrained=True).eval()
    config = model.pretrained_cfg
    if hasattr(model, "patch_embed"):
        prefix, multiple = int(model.num_prefix_tokens), int(model.patch_embed.patch_size[0])

        def encode(pixels: Any) -> tuple[Any, dict[str, Any]]:
            tokens = model.forward_features(pixels)[0]
            rows, cols = pixels.shape[-2] // multiple, pixels.shape[-1] // multiple
            return tokens[0], {"last layer": tokens[prefix:].reshape(rows, cols, -1)}
    else:
        multiple = CONVNEXT_STRIDE

        def encode(pixels: Any) -> tuple[Any, dict[str, Any]]:
            maps, x = [], model.stem(pixels)
            for stage in model.stages:
                x = stage(x)
                maps.append(x)
            head = model.forward_head(model.norm_pre(x), pre_logits=True)[0]
            return head, {"stage 3": maps[-2][0].permute(1, 2, 0), "last stage": maps[-1][0].permute(1, 2, 0)}

    return {"model": model, "encode": encode, "multiple": multiple, "mean": config["mean"], "std": config["std"]}


def _median(values: list[float]) -> float | None:
    return round(statistics.median(values), 3) if values else None


@app.function(image=image, cpu=4.0, memory=16384, timeout=3600, retries=0)
def locate(name: str, repository: str, control: bool = False) -> dict[str, Any]:
    import torch
    from PIL import Image
    from torch.nn.functional import normalize
    from torchvision import transforms as T

    _self_check()
    torch.set_num_threads(4)
    torch.manual_seed(0)
    screens = open_screens(Path(REPO) / "data" / "dataset")
    reference = json.loads(Path(f"{REPO}/tools/reference/fotogrammi.json").read_text(encoding="utf-8"))["pratica"]
    try:
        backbone = _load_dense(repository)
    except Exception as exc:  # noqa: BLE001 - an unsupported repository is a result, not a crash
        return {"name": name, "repository": repository, "not_measured": f"{type(exc).__name__}: {str(exc)[:200]}"}
    to_tensor = T.Compose([T.ToTensor(), T.Normalize(mean=backbone["mean"], std=backbone["std"])])
    multiple = backbone["multiple"]

    def encode(picture: Any, scale: float | None = None) -> tuple[Any, dict[str, Any], float]:
        """Global vector, dense maps and the seconds of the forward pass; no scale means the page square."""
        size = (PAGE_SIDE, PAGE_SIDE) if scale is None else tuple(
            max(multiple, round(side * scale / multiple) * multiple) for side in picture.size)
        pixels = to_tensor(picture.resize(size, Image.Resampling.BICUBIC)).unsqueeze(0)
        started = time.perf_counter()
        with torch.no_grad():
            vector, maps = backbone["encode"](pixels)
        return vector, maps, time.perf_counter() - started

    def window(screen: dict[str, str]) -> Any:
        with Image.open(screen["path"]) as picture:
            return picture.convert("RGB")

    def page(screen: dict[str, str]) -> str:
        return screen["label"].split("/")[0]

    def of(practices: list[str]) -> list[dict[str, str]]:
        return [screen for screen in screens if screen["practice"] in practices]

    def nearest(tokens: Any, centre: Any, bank: Any) -> Any:
        tokens = normalize(tokens - centre, dim=1)
        return torch.cat([(part @ bank.T).max(1).values for part in tokens.split(2048)])

    others = sorted({screen["practice"] for screen in screens} - {reference})
    groups = (others[0::2], others[1::2])
    known: dict[tuple[int, float], dict[str, dict[str, Any]]] = {}
    known_pages: dict[int, tuple[list[str], Any, Any]] = {}

    def tokens_of(chosen: list[dict[str, str]], scale: float) -> dict[str, Any]:
        per_layer: dict[str, list[Any]] = {}
        for screen in chosen:
            for layer, grid in encode(window(screen), scale)[1].items():
                flat = grid.reshape(-1, grid.shape[-1])
                keep = torch.randperm(len(flat))[: BANK_TOKENS // len(chosen)]
                per_layer.setdefault(layer, []).append(flat[keep])
        return {layer: torch.cat(parts) for layer, parts in per_layer.items()}

    def knowledge(group: int, scale: float) -> dict[str, dict[str, Any]]:
        """Per layer: reference tokens, their centre, and the score nine in ten tokens of a real window reach."""
        if (group, scale) not in known:
            bank = tokens_of(of(groups[group][:BANK_PRACTICES]), scale)
            calibration = tokens_of(of(groups[group][BANK_PRACTICES:BANK_PRACTICES + CALIBRATION_PRACTICES]), scale)
            known[group, scale] = {}
            for layer, tokens in bank.items():
                centre = tokens.mean(0)
                tokens = normalize(tokens - centre, dim=1)
                reached = nearest(calibration[layer], centre, tokens)
                known[group, scale][layer] = {
                    "centre": centre, "bank": tokens, "threshold": float(torch.quantile(reached, THRESHOLD_QUANTILE)),
                    "calibration_quantiles": {str(q): round(float(torch.quantile(reached, q)), 3) for q in (0.05, 0.1, 0.25, 0.5)},
                }
        return known[group, scale]

    def pages(group: int) -> tuple[list[str], Any, Any]:
        """Page prototypes from the five practices of a group: class means, centred, as page_classifier.py scores."""
        if group not in known_pages:
            chosen = of(groups[group][:BANK_PRACTICES + CALIBRATION_PRACTICES])
            vectors = torch.stack([encode(window(screen))[0] for screen in chosen])
            centre, names = vectors.mean(0), sorted({page(screen) for screen in chosen})
            means = [vectors[[i for i, screen in enumerate(chosen) if page(screen) == n]].mean(0) - centre for n in names]
            known_pages[group] = (names, centre, normalize(torch.stack(means), dim=1))
        return known_pages[group]

    def page_of(picture: Any, group: int) -> str:
        names, centre, prototypes = pages(group)
        return names[int(torch.argmax(prototypes @ normalize(encode(picture)[0] - centre, dim=0)))]

    def inside_of(rows: int, cols: int, frame: Any, visible: Rect) -> Any:
        """The cells whose centre falls in the visible part of the window."""
        ys, xs = (torch.arange(rows) + 0.5) * frame.height / rows, (torch.arange(cols) + 0.5) * frame.width / cols
        return ((ys >= visible[1]) & (ys < visible[3]))[:, None] & ((xs >= visible[0]) & (xs < visible[2]))[None, :]

    def read(frame: Any, visible: Rect | None, group: int, scale: float) -> dict[str, dict[str, Any]]:
        _, maps, forward = encode(frame, scale)
        out: dict[str, dict[str, Any]] = {}
        for layer, grid in maps.items():
            rows, cols = grid.shape[:2]
            sy, sx = frame.height / rows, frame.width / cols
            reference_tokens = knowledge(group, scale)[layer]
            started = time.perf_counter()
            scores = nearest(grid.reshape(rows * cols, -1), reference_tokens["centre"], reference_tokens["bank"])
            scores = scores.reshape(rows, cols)
            mask = scores >= reference_tokens["threshold"]
            region = largest_region(mask.tolist())
            out[layer] = {
                "found": region and (round(region[1] * sx), round(region[0] * sy), round(region[3] * sx), round(region[2] * sy)),
                "step": round(sx), "forward": forward, "match": time.perf_counter() - started,
                "region_share": (region[2] - region[0]) * (region[3] - region[1]) / (rows * cols) if region else 0.0,
                "above": float(mask.float().mean()),
            }
            if visible is not None:
                inside = inside_of(rows, cols, frame, visible)
                out[layer]["separation"] = separation(scores[inside].tolist(), scores[~inside].tolist())
        return out

    small, hd, qhd = of([reference]), (1920, 1080), (2560, 1440)
    if control:
        # The small-window scenes read twice: with tokens of other practices, and with tokens of the
        # practice's own other screens. The second is an upper bound (it shares practice content): it
        # tells a rule that cannot work from references that do not look like the window.
        own = [{layer: grid.reshape(-1, grid.shape[-1]) for layer, grid in encode(window(screen), 0.5)[1].items()}
               for screen in small]
        seen: dict[tuple[str, str, str], list[float]] = {}
        for index, screen in enumerate(small):
            for kind in ("plain", "busy", "remote", "off-edge"):
                frame, visible = compose(kind, window(screen), hd)
                for layer, grid in encode(frame, 0.5)[1].items():
                    rows, cols = grid.shape[:2]
                    cells_in = inside_of(rows, cols, frame, visible).flatten()
                    theirs = knowledge(0, 0.5)[layer]
                    mine = torch.cat([tokens[layer] for other, tokens in enumerate(own) if other != index])
                    centre = mine.mean(0)
                    flat = grid.reshape(rows * cols, -1)
                    for bank, scores in (
                        ("other practices", nearest(flat, theirs["centre"], theirs["bank"])),
                        ("same practice, other screens", nearest(flat, centre, normalize(mine - centre, dim=1))),
                    ):
                        value = separation(scores[cells_in].tolist(), scores[~cells_in].tolist())
                        seen.setdefault((kind, layer, bank), []).append(value)
        return {
            "name": name, "repository": repository,
            "calibration_quantiles": {layer: value["calibration_quantiles"] for layer, value in knowledge(0, 0.5).items()},
            "separation": [{"scene": kind, "layer": layer, "bank": bank, "frames": len(values),
                            "median": _median(values), "lowest": min(values)}
                           for (kind, layer, bank), values in seen.items()],
        }
    plan: list[tuple[str, str, tuple[int, int], float, dict[str, str], int]] = [
        (kind, "finestra 848x679", hd, scale, screen, 0)
        for scale in (0.5, 1.0) for kind in ("plain", "busy", "remote", "off-edge") for screen in small
    ]
    for index, group in enumerate(groups):
        for practice in group:
            for screen in of([practice])[:LARGE_SCREENS_PER_PRACTICE]:
                plan += [("maximized", "finestra larga", hd, 0.5, screen, 1 - index),
                         ("busy", "finestra larga", qhd, 0.5, screen, 1 - index)]

    cells: dict[tuple[str, str, str, float, str], list[dict[str, Any]]] = {}
    for kind, family, size, scale, screen, group in plan:
        frame, visible = compose(kind, window(screen), size)
        scored = page(screen) in pages(group)[0]
        on_true = page_of(frame.crop(visible), group) == page(screen) if scored else None
        for layer, got in read(frame, visible, group, scale).items():
            on_found = page_of(frame.crop(got["found"]), group) == page(screen) if scored and got["found"] else None
            cells.setdefault((kind, family, f"{size[0]}x{size[1]}", scale, layer), []).append({
                **got, **framing(got["found"], visible), "on_true": on_true,
                "on_found": on_found if got["found"] or not scored else False,
                "whole": framing((0, 0, *size), visible)["within"],
            })

    rows = []
    for (kind, family, monitor, scale, layer), seen in cells.items():
        edges = sorted(cell["edge"] for cell in seen if cell["edge"] is not None)
        pages_scored = [cell for cell in seen if cell["on_true"] is not None]
        rows.append({
            "scene": kind, "window": family, "monitor": monitor, "scale": scale, "layer": layer,
            "step_screen_px": seen[0]["step"], "frames": len(seen),
            "found": sum(cell["found"] is not None for cell in seen),
            "framed_within_tolerance": sum(cell["within"] for cell in seen),
            "whole_monitor_within_tolerance": sum(cell["whole"] for cell in seen),
            "edge_error_px_median": _median(edges), "edge_error_px_p90": edges[int(0.9 * (len(edges) - 1))] if edges else None,
            "iou_median": _median([cell["iou"] for cell in seen]),
            "separation_median": _median([cell["separation"] for cell in seen if cell.get("separation") is not None]),
            "largest_region_share_median": _median([cell["region_share"] for cell in seen]),
            "page_on_found": f"{sum(bool(cell['on_found']) for cell in pages_scored)}/{len(pages_scored)}",
            "page_on_true_window": f"{sum(bool(cell['on_true']) for cell in pages_scored)}/{len(pages_scored)}",
            "forward_ms_median": round(1000 * statistics.median(cell["forward"] for cell in seen)),
            "match_ms_median": round(1000 * statistics.median(cell["match"] for cell in seen)),
        })

    absent = [
        {"scene": kind, "scale": scale, "layer": layer, "cells_above_threshold": round(got["above"], 3),
         "largest_region_share": round(got["region_share"], 3)}
        for scale in (0.5, 1.0) for kind in ("plain", "busy", "remote")
        for layer, got in read(compose(kind, None, hd)[0], None, 0, scale).items()
    ]
    # The token grid must be read in the right order: a window in the top-left corner is found there.
    corner_frame, corner = compose("corner", window(small[0]), hd)
    corner_check = {layer: {"found": got["found"], "window": corner}
                    for layer, got in read(corner_frame, corner, 0, 0.5).items()}
    return {
        "name": name, "repository": repository,
        "parameters_millions": round(sum(p.numel() for p in backbone["model"].parameters()) / 1e6, 1),
        "groups": {"bank": [group[:BANK_PRACTICES] for group in groups],
                   "calibration": [group[BANK_PRACTICES:BANK_PRACTICES + CALIBRATION_PRACTICES] for group in groups]},
        "thresholds": {f"group {group}, scale {scale}": {layer: round(value["threshold"], 3) for layer, value in layers.items()}
                       for (group, scale), layers in known.items()},
        "corner_check": corner_check, "rows": rows, "absent": absent,
    }


@app.local_entrypoint()
def where(control: bool = False) -> None:
    """Where the window is, for the two DINOv3 finalists; `--control` runs only the reference-bank control."""
    rows = list(locate.starmap((name, repository, control) for name, repository in LOCATORS.items()))
    report = LOCATE_REPORT.with_name("misura-posizione-controllo.json") if control else LOCATE_REPORT
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")
    sys.stdout.buffer.write(f"report -> {report}\n".encode("utf-8"))


@app.local_entrypoint()
def main(only: str = "") -> None:
    """`--only name1,name2` restricts the candidates; the production row always runs."""
    chosen = {name: repo for name, repo in CANDIDATES.items() if not only or name in only.split(",")}
    production = measure_production.spawn()
    rows = list(measure.starmap(chosen.items())) + [production.get()]
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")
    sys.stdout.buffer.write((json.dumps(rows, indent=2, ensure_ascii=False) + f"\n\nreport -> {REPORT}\n").encode("utf-8"))
