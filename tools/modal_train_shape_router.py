"""Retrain the DINOv3 router head, never the backbone, on the window-shape training set, on Modal (ADR 0049).

    modal run tools/modal_train_shape_router.py::main [--train-root <smoke root> --test-root <smoke root>]
    modal run tools/modal_train_shape_router.py::check --candidate <input> --rule <rule> [--train-root ... --test-root ...]
    modal run tools/modal_train_shape_router.py::freeze --candidate <input> --rule <rule>
    modal run tools/modal_train_shape_router.py::curve    (control only: the frozen fit with 1, 2, 3 random sizes)
    modal run tools/modal_train_shape_router.py::timing   (ms per frame of each input on one 4-core container)
    modal run tools/modal_train_shape_router.py::probe    (control only: the frozen head's swaps, family-merged
        scores, cell sizes and L2 sweep; heads over pooled patch tokens; the emulator-hd-v1 control panel)
    modal run tools/modal_train_shape_router.py::pin_rule   (once: tools/shape_candidate_rule.json to the new store)
    modal run tools/modal_train_shape_router.py::candidate  (control only: frozen head against a head retrained on the
        relabelled training set, F2 per cell on the relabelled v2 control panel and the control lot; freezes the head
        the pinned rule names in /recvol/shape-router-v2/frozen)
    modal run tools/modal_train_shape_router.py::desktop    (control only: both heads through the app's normalize_frame
        on composed monitor frames, at 2 and 4 cores)
    modal run tools/modal_train_shape_router.py::lot_preregister --lot control|test
    modal run --detach tools/modal_train_shape_router.py::lot_measure --lot control|test
    modal run tools/modal_train_shape_router.py::lot_fetch --lot control|test
        (the frozen head and the pinned rule on a random lot, F2 as on the control lot: the control lot first, which
        must reproduce the recorded control result; the sealed test lot once, ADR 0027. The lines come from
        tools/modal_shape_extraction.py --lot-lines)
    modal run tools/modal_train_shape_router.py::promote
        (after the test lot passed: the frozen head, checked against the sha256 that measurement preregistered,
        into src/edge-agent/assets/templates/bper/dinov3-router.json, ADR 0050)
    modal run tools/modal_train_shape_router.py::blank    (control only: the grey spread of every control screenshot)
    modal run tools/modal_train_shape_router.py::nested   (control only: the shipped router, step by step through
        locate_window, on the desktop sample's os-window crops and on composed remote-desktop frames, 2 cores)

(from Git Bash: env -u HTTPS_PROXY -u HTTP_PROXY .venv/Scripts/python.exe -m modal run ...)

Three inputs to the frozen DINOv3 ViT-S/16 are compared, each with its own linear head: ``squash-224`` (today's: the
whole frame squashed to 224 x 224), ``letterbox-224`` (the frame scaled to fit 224 x 224, proportions kept, centred on
the backbone's mean colour) and ``squash-448``.

``main`` trains each head on the training set (tools/window_shape_corpus.py SHAPES_TRAIN_ROOT) and scores it on the
control practices of the test set across every shape, as the app answers (the Notes table-section rule included),
per named shape and per random-size bucket, against the ADR 0049 acceptance. Two threshold rules: ``zero-fa``, the
lowest margin above every control negative (Note a Istruttoria, Home), and ``split``, that plus how far a negative of
half the control practices passes the threshold fitted on the other half. The test practices are not even embedded.
``check`` routes the control panel through the desktop router (MLPageRouter with the candidate's head and input swapped
in, in memory) and lists the cells where it disagrees with ``main``. ``freeze`` does the same, stops on a
disagreement, and only then measures the candidate once on the test panel and the emulator-hd-v1 test.

The Home page shows no practice. The training set has it at its own random sizes only; a training Home byte-identical
to a test-set Home is dropped. In the test set, Home at the named shapes and at the control practices' random sizes
belongs to the control panel, Home at the test practices' random sizes to the test panel.
Writes outputs/emulator-shapes-train-v1/router-head/: <input>-head.json and controllo.json, app-check/, frozen/ and
random-size-curve.json and probes/; the same on the volume under /recvol/shape-router-v1/ (candidates/, app-check/,
frozen/, curves/random-sizes.json, probes/, and the embedding cache features/), a smoke run under a smoke-... folder of
each.
"""

from __future__ import annotations

import json
import math
import sys
from collections import Counter, defaultdict
from collections.abc import Callable
from pathlib import Path
from typing import Any

import modal

from tools.dino_router_benchmark import PAGES, REJECTS, route_metrics, routing_examples
from tools.emulator_hd_corpus import HD_ROOT, read_hd_corpus
from tools.window_shape_corpus import (
    CONTROL_LOT, HOME_KIND, LOT_MEASURE, NAMED, RANDOM, SEALED, SHAPES_MARKER, SHAPES_ROOT, SHAPES_TRAIN_MARKER,
    SHAPES_TRAIN_ROOT, TEST_LOT, ShapeScreen, aspect_bucket, output_path, read_shape_corpus, read_shape_roles,
    read_shape_values, width_bucket,
)

ROOT = Path(__file__).resolve().parents[1]
REPO = "/repo"
EDGE = f"{REPO}/src/edge-agent"
OUT = ROOT / "outputs" / "emulator-shapes-train-v1" / "router-head"
STORE = Path("/recvol/shape-router-v1")
DINO_WEIGHTS = Path("models/dinov3/model.safetensors")
INPUTS = ("squash-224", "letterbox-224", "squash-448")
LABELS = PAGES + REJECTS
SEED = 7
THREADS = 4
SCREENS_PER_JOB = 120
ACCEPTANCE = 0.97
# LBFGS iterations and L2; the first is the shipped one. 500 iterations fit as 2000 did at L2 1e-6.
FITS = ((75, 1e-4), (500, 1e-4), (500, 1e-6), (500, 1e-7), (500, 1e-8), (500, 0.0))
RULES = ("zero-fa", "split")  # threshold rules: no control negative accepted, and that plus the split overshoot

app = modal.App("bper-shape-router-head")
image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install("torch==2.12.0", "torchvision", "timm==1.0.31", "Pillow>=10.0.0", "numpy")
    .add_local_dir(str(ROOT / "src" / "edge-agent"), EDGE,
                   ignore=["backup/**", "assets/**/*.pt", "assets/**/*.png", "**/__pycache__/**"])
    .add_local_python_source("tools.window_shape_corpus", "tools.dino_router_benchmark", "tools.emulator_hd_corpus",
                             "tools.content_labels", "tools.shape_candidate", "tools.make_framing_corpus",
                             "tools.window_corpus", "tools.router_probes")
)
if modal.is_local():  # app_paths.models_dir() resolves to /repo/models in the container
    image = image.add_local_file(ROOT / DINO_WEIGHTS, f"{REPO}/{DINO_WEIGHTS.as_posix()}")
volume = modal.Volume.from_name("ocria-nano-train")


# ============================================================
# Inputs and the backbone, as the app builds them
# ============================================================


def _letterbox(frame: Any, side: int, fill: tuple[int, int, int]) -> Any:
    """The frame scaled to fit a side x side square with its proportions, centred on ``fill``."""
    from PIL import Image

    scale = side / max(frame.size)
    size = max(1, round(frame.width * scale)), max(1, round(frame.height * scale))
    canvas = Image.new("RGB", (side, side), fill)
    canvas.paste(frame.resize(size, Image.Resampling.BICUBIC), ((side - size[0]) // 2, (side - size[1]) // 2))
    return canvas


def _input_image(frame: Any, name: str, fill: tuple[int, int, int]) -> Any:
    from PIL import Image

    if name == "letterbox-224":
        return _letterbox(frame, 224, fill)
    side = int(name.rsplit("-", 1)[-1])
    return frame.resize((side, side), Image.Resampling.BICUBIC)  # what torchvision Resize does to a PIL image


def _backbone() -> tuple[Any, Callable[[Any], Any], tuple[int, int, int]]:
    """The app's DINOv3 (verified weights), its normalizing transform and its mean colour."""
    sys.path.insert(0, EDGE)
    import timm
    import torch
    from torchvision.transforms import Compose, Normalize, ToTensor

    import app_paths
    from dinov3_router import BACKBONE, verify_weights

    torch.manual_seed(SEED)
    torch.set_num_threads(THREADS)
    weights = verify_weights(app_paths.models_dir() / "dinov3")
    model = timm.create_model(BACKBONE, pretrained=False, checkpoint_path=str(weights), dynamic_img_size=True).eval()
    cfg = model.pretrained_cfg
    fill = tuple(round(255 * value) for value in cfg["mean"])
    return model, Compose([ToTensor(), Normalize(cfg["mean"], cfg["std"])]), fill


@app.function(image=image, cpu=(THREADS, THREADS), memory=8192, timeout=1800, volumes={"/recvol": volume})
def time_inputs(root: str, count: int) -> dict[str, float]:
    """Milliseconds per frame of each input (resize and backbone, PNG decoding excluded), on one 4-core container,
    over ``count`` control screens spread across every shape of the set."""
    import time

    import torch
    from PIL import Image

    model, to_tensor, fill = _backbone()
    control = _test_set_panels(read_shape_corpus(Path(root)))["controllo"]
    frames = []
    for screen in control[::max(1, len(control) // count)][:count]:
        with Image.open(Path(root) / screen.file) as source:
            frames.append(source.convert("RGB"))
    spent: dict[str, float] = {}
    with torch.inference_mode():
        model.forward_features(to_tensor(_input_image(frames[0], INPUTS[0], fill)).unsqueeze(0))  # warm-up
        for name in INPUTS:
            start = time.perf_counter()
            for frame in frames:
                model.forward_features(to_tensor(_input_image(frame, name, fill)).unsqueeze(0))
            spent[name] = round(1000 * (time.perf_counter() - start) / len(frames), 1)
    return spent


@app.function(image=image, cpu=(THREADS, THREADS), memory=8192, timeout=3600, retries=1, volumes={"/recvol": volume})
def embed_screens(root: str, screens: list[tuple[str, tuple[int, int]]]) -> dict[str, tuple[Any, bool]]:
    """Per screen, the DINOv3 class token under each input (one row per input in INPUTS) and whether it shows the PEF
    table sections the app's Notes rule looks for: each PNG decoded once."""
    import torch
    from PIL import Image

    model, to_tensor, fill = _backbone()
    from page_classifier import _shows_pef_table_sections  # importable once _backbone() put the app on the path

    found: dict[str, tuple[Any, bool]] = {}
    with torch.inference_mode():
        for file, size in screens:
            with Image.open(Path(root) / file) as source:
                if source.size != tuple(size):
                    raise ValueError(f"Unexpected screenshot size: {file} {source.size}")
                frame = source.convert("RGB")
            tokens = torch.stack([model.forward_features(to_tensor(_input_image(frame, name, fill)).unsqueeze(0))[0, 0]
                                  for name in INPUTS]).numpy()
            found[file] = tokens, _shows_pef_table_sections(frame)
    return found


# ============================================================
# Panels
# ============================================================


def _home_role(screen: ShapeScreen, roles_at: dict[str, set[str]]) -> str:
    """A test-set Home's panel: control at a named shape or a control practice's random size, else test."""
    if screen.family == NAMED:
        return "controllo"
    return "controllo" if roles_at[screen.shape] == {"controllo"} else "test"


def _test_set_panels(screens: list[ShapeScreen]) -> dict[str, list[ShapeScreen]]:
    """The test set's labelled screens by panel, Home included in its panel."""
    roles_at: dict[str, set[str]] = defaultdict(set)
    for screen in screens:
        if screen.practice:
            roles_at[screen.shape].add(screen.role)
    panels: dict[str, list[ShapeScreen]] = {"controllo": [], "test": []}
    for screen in screens:
        if screen.label is not None:
            panels[screen.role or _home_role(screen, roles_at)].append(screen)
    return panels


Cells = Callable[[list[ShapeScreen]], dict[str, list[ShapeScreen]]]


def _cells(screens: list[ShapeScreen]) -> dict[str, list[ShapeScreen]]:
    """Every acceptance cell: each named shape, and the random family by width and by aspect bucket."""
    cells: dict[str, list[ShapeScreen]] = defaultdict(list)
    for screen in screens:
        if screen.family == RANDOM:
            cells[f"random width {width_bucket(screen.size[0])}"].append(screen)
            cells[f"random aspect {aspect_bucket(screen.size)}"].append(screen)
        else:
            cells[screen.shape].append(screen)
    return dict(sorted(cells.items(), key=lambda item: (item[0].startswith("random"), item[0])))


def _cell_report(screens: list[ShapeScreen], pages: dict[str, str | None]) -> dict[str, Any]:
    practice = [s for s in screens if s.kind != HOME_KIND]
    metrics = route_metrics([s.label for s in practice], [pages[s.id] for s in practice])
    homes = Counter(pages[s.id] or "reject" for s in screens if s.kind == HOME_KIND)
    rate = metrics["correct_page"] / metrics["target_frames"] if metrics["target_frames"] else 0.0
    return {"correct_rate": round(rate, 4), "homes": dict(homes),
            "accepted": rate >= ACCEPTANCE and not metrics["false_accepts"] and set(homes) <= {"reject"},
            **metrics}


def _panel_report(screens: list[ShapeScreen], pages: dict[str, str | None], cells_of: Cells = _cells) -> dict[str, Any]:
    cells = {name: _cell_report(members, pages) for name, members in cells_of(screens).items()}
    failing = [name for name, cell in cells.items() if not cell["accepted"]]
    return {"accepted": not failing, "failing_cells": failing,
            "min_cell_rate": min(cell["correct_rate"] for cell in cells.values()),
            "overall": _cell_report(screens, pages), "cells": cells}


# ============================================================
# Training on the training set, selection on the control panel
# ============================================================


def _fit_head(features: Any, targets: Any, weights: Any, iterations: int, l2: float) -> tuple[Any, Any]:
    """The shipped recipe (centred unit features, L2-regularized linear head by LBFGS), with per-frame weights; the
    shipped head used 75 iterations and L2 1e-4 on one window shape."""
    import torch
    from torch import nn
    from torch.nn import functional as F

    torch.manual_seed(SEED)
    unit = F.normalize(features, dim=1)
    centre = unit.mean(0)
    train = F.normalize(unit - centre, dim=1)
    linear = nn.Linear(train.shape[1], len(LABELS))
    optimizer = torch.optim.LBFGS(linear.parameters(), max_iter=iterations, line_search_fn="strong_wolfe")

    def objective() -> Any:
        optimizer.zero_grad()
        loss = (F.cross_entropy(linear(train), targets, reduction="none") * weights).sum() / weights.sum()
        loss = loss + l2 * linear.weight.square().sum()
        loss.backward()
        return loss

    optimizer.step(objective)
    return centre, linear.eval()


def _frame_weights(screens: list[ShapeScreen]) -> list[float]:
    """Each label weighs the same; inside the reject label Home weighs as much as all Note a Istruttoria frames, so a
    few hundred Home frames are not drowned by thousands of Note frames."""
    groups = [s.label if s.label != REJECTS[0] else f"{s.label}/{s.kind == HOME_KIND}" for s in screens]
    counts = Counter(groups)
    share = {group: 0.5 if group.startswith(REJECTS[0]) else 1.0 for group in counts}
    return [share[group] / counts[group] for group in groups]


def _margins(features: Any, centre: Any, linear: Any) -> tuple[list[str], list[float]]:
    import torch
    from torch.nn import functional as F

    with torch.no_grad():
        logits = linear(F.normalize(F.normalize(features, dim=1) - centre, dim=1))
    scores, leading = logits[:, :len(PAGES)].max(1)
    return [PAGES[i] for i in leading.tolist()], (scores - logits[:, -1]).tolist()


def _features(root: str, screens: list[ShapeScreen], store: Path = STORE,
              cached_only: bool = False) -> dict[str, tuple[Any, bool]]:
    """embed_screens() for the screens, from the volume cache of ``store`` when a run embedded them; ``cached_only``
    refuses to embed (and so to write that cache)."""
    import numpy as np

    cache = store / "features" / f"{Path(root).name}.npz"
    volume.reload()
    found: dict[str, tuple[Any, bool]] = {}
    if cache.is_file():
        with np.load(cache) as stored:
            if "tables" in stored:  # a cache written before the table flag is embedded again
                found = {file: (tokens, bool(tables)) for file, tokens, tables
                         in zip(stored["files"].tolist(), stored["tokens"], stored["tables"])}
    missing = sorted({(s.file, s.size) for s in screens if s.file not in found})
    print(f"{root}: {len(found)} screens cached, {len(missing)} to embed", flush=True)
    if missing and cached_only:
        raise ValueError(f"{root}: {len(missing)} screens are not in {cache}, e.g. {missing[:2]}")
    jobs = [(root, missing[i:i + SCREENS_PER_JOB]) for i in range(0, len(missing), SCREENS_PER_JOB)]
    if not jobs:  # starmap over no inputs waits forever
        return found
    for result in embed_screens.starmap(jobs):
        found.update(result)
    cache.parent.mkdir(parents=True, exist_ok=True)
    files = sorted(found)
    with cache.open("wb") as stream:
        np.savez(stream, files=np.array(files), tokens=np.stack([found[f][0] for f in files]),
                 tables=np.array([found[f][1] for f in files]))
    volume.commit()
    return found


def _pages_without_table_sections() -> set[str]:
    """The pages the app refuses when the frame shows PEF table sections (the page catalog's Notes rule)."""
    sys.path.insert(0, EDGE)
    import app_paths
    from page_registry import PageRegistry

    pages = PageRegistry.load(app_paths.templates_dir() / "prompts.json").pages
    return {page.template.split()[-1] for page in pages if page.template and page.ml_excludes_table_sections}


def _zero_false_accepts(negatives: list[float]) -> float:
    """The lowest threshold that accepts none of these negative margins (the app accepts margin >= threshold > 0)."""
    return max(math.nextafter(max(negatives), math.inf), 0.0) if negatives else 0.0


def _split_check(negatives: list[tuple[str, float]]) -> dict[str, Any]:
    """How far the negatives of one half of the control groups pass a threshold fitted on the other half.

    Groups are practices (Note a Istruttoria) and Home shapes, alternated in sorted order. The larger overshoot is the
    margin the ``split`` rule adds to the zero-false-accept threshold of the whole panel.
    """
    groups = sorted({group for group, _ in negatives})
    halves = (set(groups[0::2]), set(groups[1::2]))
    report: dict[str, Any] = {"groups": len(groups), "overshoot": 0.0}
    for fit, held in ((0, 1), (1, 0)):
        fitted = _zero_false_accepts([m for g, m in negatives if g in halves[fit]])
        held_out = [m for g, m in negatives if g in halves[held]]
        report[f"false_accepts_fitted_on_half_{fit}"] = sum(m >= fitted and m > 0 for m in held_out)
        report["overshoot"] = max(report["overshoot"], max(held_out, default=fitted) - fitted)
    return report


def _answers(screens: list[ShapeScreen], leading: list[str], margins: list[float],
             tables: dict[str, bool], no_tables: set[str], threshold: float,
             key: Callable[[ShapeScreen], str] = lambda s: s.file) -> dict[str, str | None]:
    """The app's answer per screen (dinov3_router._classify_single): the leading page when its margin over the
    reject class is positive and clears the threshold, unless the page is drawn without the table sections it shows
    (``tables`` by ``key``, the file unless screens of two sets share one)."""
    return {s.id: page if margin > 0 and margin >= threshold and not (page in no_tables and tables[key(s)]) else None
            for s, page, margin in zip(screens, leading, margins)}


def _run_folder(train_root: str, test_root: str) -> str:
    """'' for the published sets; a smoke run (other roots) writes apart, so it never stands for the candidates."""
    published = train_root == SHAPES_TRAIN_ROOT and test_root == SHAPES_ROOT
    return "" if published else f"smoke-{Path(train_root).name}-{Path(test_root).name}"


@app.function(image=image, cpu=(THREADS, THREADS), memory=32768, timeout=6 * 3600, volumes={"/recvol": volume})
def train_candidates(train_root: str, test_root: str) -> dict[str, Any]:
    import numpy as np
    import torch

    torch.set_num_threads(THREADS)  # torch would otherwise start one thread per host core in a 4-core container
    store = STORE / _run_folder(train_root, test_root) / "candidates"
    training = read_shape_corpus(Path(train_root))
    shapes_set = read_shape_corpus(Path(test_root))
    test_homes = {s.sha256 for s in shapes_set if s.kind == HOME_KIND}
    train = [s for s in training if s.label is not None and not (s.kind == HOME_KIND and s.sha256 in test_homes)]
    control = _test_set_panels(shapes_set)["controllo"]
    if {s.practice for s in train if s.practice} & {s.practice for s in shapes_set if s.practice}:
        raise ValueError("A practice of the test set is in the training set")
    train_features = _features(train_root, train)
    control_features = _features(test_root, control)
    tables = {file: flag for file, (_, flag) in control_features.items()}
    no_tables = _pages_without_table_sections()
    targets = torch.tensor([LABELS.index(s.label) for s in train])
    weights = torch.tensor(_frame_weights(train))
    report: dict[str, Any] = {
        "train": {"corpus": SHAPES_TRAIN_MARKER, "root": train_root, "frames": len(train),
                  "by_label": dict(Counter(s.label for s in train)), "homes": sum(s.kind == HOME_KIND for s in train),
                  "homes_dropped_as_test_images": sum(s.kind == HOME_KIND and s.sha256 in test_homes for s in training)},
        "selection": {"corpus": SHAPES_MARKER, "root": test_root, "panel": "controllo", "frames": len(control),
                      "homes": sum(s.kind == HOME_KIND for s in control), "rules": list(RULES),
                      "pages_without_table_sections": sorted(no_tables)},
        "candidates": {},
    }
    heads = {}
    for name in INPUTS:
        column = INPUTS.index(name)
        train_tokens = torch.tensor(np.stack([train_features[s.file][0][column] for s in train]))
        control_tokens = torch.tensor(np.stack([control_features[s.file][0][column] for s in control]))
        fits = []
        for iterations, l2 in FITS:  # the fit is chosen on control, like the threshold
            centre, linear = _fit_head(train_tokens, targets, weights, iterations, l2)
            train_pages, _ = _margins(train_tokens, centre, linear)
            leading, margins = _margins(control_tokens, centre, linear)
            # The negatives the threshold must hold back: those the Notes rule does not already refuse.
            negatives = [(s.practice or f"home {s.shape}", m) for s, page, m in zip(control, leading, margins)
                         if s.label in REJECTS and not (page in no_tables and tables[s.file])]
            split = _split_check(negatives)
            zero = _zero_false_accepts([m for _, m in negatives])
            thresholds = {"zero-fa": zero, "split": zero + split["overshoot"]}
            pages_trained = [(page, s.label) for page, s in zip(train_pages, train) if s.label in PAGES]
            found = {"iterations": iterations, "l2": l2, "thresholds": thresholds, "split_check": split,
                     "max_negative_margin": max((m for _, m in negatives), default=None),
                     "train_page_accuracy": round(sum(p == want for p, want in pages_trained) / len(pages_trained), 4),
                     **{rule: _panel_report(control, _answers(control, leading, margins, tables, no_tables,
                                                              thresholds[rule])) for rule in RULES}}
            fits.append((found, centre, linear))
        found, centre, linear = max(fits, key=lambda fit: (fit[0]["split"]["accepted"],
                                                           fit[0]["split"]["min_cell_rate"]))
        summaries = [{key: fit[key] for key in ("iterations", "l2", "train_page_accuracy", "thresholds")}
                     | {rule: {"accepted": fit[rule]["accepted"], "min_cell_rate": fit[rule]["min_cell_rate"],
                               "correct_rate": fit[rule]["overall"]["correct_rate"]} for rule in RULES}
                     for fit, _, _ in fits]
        # The chosen fit on its own training screens: low cells here mean the head cannot fit them at all.
        train_leading, train_margins = _margins(train_tokens, centre, linear)
        train_tables = {s.file: train_features[s.file][1] for s in train}
        on_train = _panel_report(train, _answers(train, train_leading, train_margins, train_tables, no_tables,
                                                 found["thresholds"]["split"]))
        report["candidates"][name] = {**found, "fits": summaries,
                                      "train_cells": {cell: row["correct_rate"] for cell, row in on_train["cells"].items()}}
        heads[name] = {"input": name, "centre": centre.tolist(), "weight": linear.weight.detach().tolist(),
                       "bias": linear.bias.detach().tolist(), "labels": list(LABELS),
                       "thresholds": found["thresholds"], "iterations": found["iterations"], "l2": found["l2"],
                       "train_corpus": SHAPES_TRAIN_MARKER, "selection_corpus": SHAPES_MARKER, "seed": SEED,
                       "torch": torch.__version__}
    # Ranked by the split rule: its margin is what the zero-false-accept threshold lacks on unseen practices.
    ranked = sorted(INPUTS, key=lambda n: (report["candidates"][n]["split"]["accepted"],
                                           report["candidates"][n]["split"]["min_cell_rate"]), reverse=True)
    report["ranking"] = ranked
    for name, head in heads.items():
        _write(store / f"{name}-head.json", head)
    _write(store / "controllo.json", report)
    volume.commit()
    return {"report": report, "heads": heads}


def _write(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=1), encoding="utf-8")


CURVE = ("squash-448", 500, 1e-8)  # the frozen candidate's input and fit


@app.function(image=image, cpu=(THREADS, THREADS), memory=32768, timeout=3 * 3600, volumes={"/recvol": volume})
def random_size_curve(train_root: str, test_root: str) -> dict[str, Any]:
    """Control only, no head kept: the frozen candidate's fit trained on 1, 2 and 3 of each practice's random sizes,
    every named shape and training Home kept. Random cells that rise with the sizes back capturing more of them."""
    import numpy as np
    import torch

    torch.set_num_threads(THREADS)
    training = read_shape_corpus(Path(train_root))
    shapes_set = read_shape_corpus(Path(test_root))
    test_homes = {s.sha256 for s in shapes_set if s.kind == HOME_KIND}
    every = [s for s in training if s.label is not None and not (s.kind == HOME_KIND and s.sha256 in test_homes)]
    control = _test_set_panels(shapes_set)["controllo"]
    train_features = _features(train_root, every)
    control_features = _features(test_root, control)
    tables = {file: flag for file, (_, flag) in control_features.items()}
    no_tables = _pages_without_table_sections()
    name, iterations, l2 = CURVE
    column = INPUTS.index(name)
    control_tokens = torch.tensor(np.stack([control_features[s.file][0][column] for s in control]))
    sizes: dict[str, set[str]] = defaultdict(set)
    for s in every:
        if s.family == RANDOM and s.kind != HOME_KIND:
            sizes[s.practice].add(s.shape)
    report: dict[str, Any] = {"input": name, "iterations": iterations, "l2": l2, "panel": "controllo", "points": []}
    for kept in range(1, max(map(len, sizes.values())) + 1):
        allowed = {(practice, shape) for practice, shapes in sizes.items() for shape in sorted(shapes)[:kept]}
        train = [s for s in every if s.family != RANDOM or s.kind == HOME_KIND or (s.practice, s.shape) in allowed]
        tokens = torch.tensor(np.stack([train_features[s.file][0][column] for s in train]))
        targets = torch.tensor([LABELS.index(s.label) for s in train])
        centre, linear = _fit_head(tokens, targets, torch.tensor(_frame_weights(train)), iterations, l2)
        leading, margins = _margins(control_tokens, centre, linear)
        negatives = [m for s, page, m in zip(control, leading, margins)
                     if s.label in REJECTS and not (page in no_tables and tables[s.file])]
        threshold = _zero_false_accepts(negatives)
        panel = _panel_report(control, _answers(control, leading, margins, tables, no_tables, threshold))
        report["points"].append({
            "random_sizes_per_practice": kept, "train_frames": len(train),
            "random_practice_frames": sum(s.family == RANDOM and s.kind != HOME_KIND for s in train),
            "threshold": threshold, "correct_page": panel["overall"]["correct_page"],
            "target_frames": panel["overall"]["target_frames"], "false_accepts": panel["overall"]["false_accepts"],
            "min_cell_rate": panel["min_cell_rate"],
            "cells": {cell: row["correct_rate"] for cell, row in panel["cells"].items()}})
    _write(STORE / _run_folder(train_root, test_root) / "curves" / "random-sizes.json", report)
    volume.commit()
    return report


# ============================================================
# Control-only probes of the frozen candidate (no head kept, the test panel untouched)
# ============================================================

PROBE_FITS = FITS[1:] + ((500, 1e-3), (500, 1e-2))  # the sweep again, with two stronger L2 points
FAMILY = {"2": "1", "6": "5", "7": "5", "8": "5"}  # Elenco 1/2 and Gestione Fidi 5-8 as one page each
POOLED = ("cls", "mean", "max")  # rows of embed_pooled(): class token, mean and max over the patch tokens
APP_MARGIN_MIN = 0.10  # config.ini local_margin_min: the capture worker routes at max(head threshold, this)
# The guide names a guarantee tooltip by its text, not its row (docs/guida-pef.md 2.7); the emulator's v2 labels follow
# the row (detail.js tipButton). A guarantee tooltip filling neither field is no catalogued view.
CONTENT_VIEWS = {"tooltip_descrizione_consap_dr_bis": "7", "tooltip_descrizione_ipoteca": "8"}
GUARANTEE_WITHOUT_FIELD = "guarantee-no-field"


def _cell_extremes(panel: dict[str, Any]) -> dict[str, Any]:
    named = [row["correct_rate"] for cell, row in panel["cells"].items() if not cell.startswith("random")]
    random = [row["correct_rate"] for cell, row in panel["cells"].items() if cell.startswith("random")]
    return {"correct": f"{panel['overall']['correct_page']}/{panel['overall']['target_frames']}",
            "correct_rate": panel["overall"]["correct_rate"], "false_accepts": panel["overall"]["false_accepts"],
            "lowest_named_cell": min(named), "lowest_random_cell": min(random), "accepted": panel["accepted"]}


def _select(screens: list[ShapeScreen], leading: list[str], margins: list[float], tables: dict[str, bool],
            no_tables: set[str]) -> tuple[dict[str, float], dict[str, Any]]:
    """The split-rule threshold of the control negatives and the control panel at that threshold, as main selects."""
    negatives = [(s.practice or f"home {s.shape}", m) for s, page, m in zip(screens, leading, margins)
                 if s.label in REJECTS and not (page in no_tables and tables[s.file])]
    zero = _zero_false_accepts([m for _, m in negatives])
    threshold = zero + _split_check(negatives)["overshoot"]
    return ({"zero-fa": zero, "split": threshold},
            _panel_report(screens, _answers(screens, leading, margins, tables, no_tables, threshold)))


@app.function(image=image, cpu=(THREADS, THREADS), memory=32768, timeout=4 * 3600, volumes={"/recvol": volume})
def frozen_probe(train_root: str, test_root: str) -> dict[str, Any]:
    """Control only: the frozen squash-448 head's swaps frame by frame, its score with each family merged into one
    page, the cell sizes, the training set's random sizes, and the L2 sweep with its lowest cells."""
    import dataclasses

    import numpy as np
    import torch
    from torch.nn import functional as F

    torch.set_num_threads(THREADS)
    training = read_shape_corpus(Path(train_root))
    shapes_set = read_shape_corpus(Path(test_root))
    test_homes = {s.sha256 for s in shapes_set if s.kind == HOME_KIND}
    train = [s for s in training if s.label is not None and not (s.kind == HOME_KIND and s.sha256 in test_homes)]
    control = _test_set_panels(shapes_set)["controllo"]
    train_features = _features(train_root, train)
    control_features = _features(test_root, control)
    tables = {file: flag for file, (_, flag) in control_features.items()}
    no_tables = _pages_without_table_sections()
    volume.reload()
    head = json.loads((STORE / "frozen" / "squash-448-head.json").read_text(encoding="utf-8"))
    column = INPUTS.index(head["input"])
    tokens = torch.tensor(np.stack([control_features[s.file][0][column] for s in control]))
    with torch.no_grad():
        logits = F.linear(F.normalize(F.normalize(tokens, dim=1) - torch.tensor(head["centre"]), dim=1),
                          torch.tensor(head["weight"]), torch.tensor(head["bias"]))
    top, order = logits[:, :len(PAGES)].topk(2)
    leading = [PAGES[i] for i in order[:, 0].tolist()]
    margins = (top[:, 0] - logits[:, -1]).tolist()
    pages = _answers(control, leading, margins, tables, no_tables, float(head["threshold"]))
    frozen = _panel_report(control, pages)

    truth = read_shape_values(Path(test_root))
    tooltips = {"5": [], "6": ["tooltip_descrizione_m_consap", "tooltip_descrizione_consap_dr_bis",
                               "tooltip_descrizione_ipoteca"], "1": [], "2": []}
    tooltips["7"] = tooltips["8"] = tooltips["6"]
    swaps = []
    for i, s in enumerate(control):
        got = pages[s.id]
        if s.label in PAGES and got in PAGES and got != s.label and FAMILY.get(s.label, s.label) == FAMILY.get(got, got):
            shown = {row["field"]: row["outcome"] for row in truth.get(s.id, [])
                     if row["field"] in tooltips[s.label] and row["outcome"] != "VUOTO"}
            swaps.append({"id": s.id, "shape": s.shape, "family": s.family, "size": list(s.size), "kind": s.kind,
                          "true": s.label, "predicted": got, "reject_margin": round(margins[i], 3),
                          "page_margin": round(float(top[i, 0] - top[i, 1]), 3),
                          "tooltip": shown or ("none: base view" if not tooltips[s.label] else "no tooltip text")})
    other_errors = Counter(f"{s.label}->{pages[s.id] or 'reject'}" for s in control
                           if s.label in PAGES and pages[s.id] != s.label and s.id not in {w["id"] for w in swaps})

    app_threshold = max(float(head["threshold"]), APP_MARGIN_MIN)
    app_pages = _answers(control, leading, margins, tables, no_tables, app_threshold)
    family_frames = []
    for s in control:
        if FAMILY.get(s.label, s.label) not in ("1", "5"):
            continue
        shown = [row["field"] for row in truth.get(s.id, [])
                 if row["field"] in CONTENT_VIEWS and row["outcome"] != "VUOTO"]
        content = (CONTENT_VIEWS[shown[0]] if shown else GUARANTEE_WITHOUT_FIELD) if s.label in ("7", "8") else s.label
        family_frames.append({"id": s.id, "shape": s.shape, "family": s.family, "size": list(s.size), "label": s.label,
                              "content": content, "page": pages[s.id], "page_at_app_threshold": app_pages[s.id]})

    merged_screens = [dataclasses.replace(s, label=FAMILY.get(s.label, s.label)) for s in control]
    merged = _panel_report(merged_screens, {key: FAMILY.get(page, page) for key, page in pages.items()})
    merged_app = _panel_report(merged_screens, {key: FAMILY.get(page, page) for key, page in app_pages.items()})

    sizes = {cell: {"targets": sum(s.label in PAGES for s in members),
                    "sizes": len({s.shape for s in members}),
                    "practices": len({s.practice for s in members if s.practice})}
             for cell, members in _cells(control).items()}
    by_size: dict[str, set[str]] = defaultdict(set)
    homes_at: set[str] = set()
    for s in train:
        if s.family == RANDOM and s.kind == HOME_KIND:
            homes_at.add(s.shape)
        elif s.family == RANDOM:
            by_size[s.shape].add(s.practice)
    training_sizes = {"distinct_random_sizes_with_practices": len(by_size),
                      "practices_per_size": dict(Counter(len(p) for p in by_size.values())),
                      "home_sizes": len(homes_at), "home_sizes_shared_with_a_practice": len(homes_at & set(by_size)),
                      "practices": len({s.practice for s in train if s.practice})}

    targets = torch.tensor([LABELS.index(s.label) for s in train])
    weights = torch.tensor(_frame_weights(train))
    sweep = []
    for name in INPUTS:
        column = INPUTS.index(name)
        train_tokens = torch.tensor(np.stack([train_features[s.file][0][column] for s in train]))
        control_tokens = torch.tensor(np.stack([control_features[s.file][0][column] for s in control]))
        for iterations, l2 in PROBE_FITS:
            centre, linear = _fit_head(train_tokens, targets, weights, iterations, l2)
            fit_leading, fit_margins = _margins(control_tokens, centre, linear)
            thresholds, panel = _select(control, fit_leading, fit_margins, tables, no_tables)
            sweep.append({"input": name, "iterations": iterations, "l2": l2, "threshold": thresholds["split"],
                          **_cell_extremes(panel)})
            print(json.dumps(sweep[-1]), flush=True)
    report = {"head": {key: head[key] for key in ("input", "iterations", "l2", "rule", "threshold")},
              "frozen_on_controllo": _cell_extremes(frozen), "swaps": swaps, "other_errors": dict(other_errors),
              "merged_families": {"rule": "Elenco 2 counted as 1, Gestione Fidi 6-8 as 5",
                                  **_cell_extremes(merged), "failing_cells": merged["failing_cells"],
                                  "cells": {cell: row["correct_rate"] for cell, row in merged["cells"].items()}},
              "app_threshold": {"threshold": app_threshold, "frozen": _cell_extremes(_panel_report(control, app_pages)),
                                "merged_families": {**_cell_extremes(merged_app),
                                                    "failing_cells": merged_app["failing_cells"],
                                                    "cells": {cell: f"{row['correct_page']}/{row['target_frames']}"
                                                              for cell, row in merged_app["cells"].items()}},
                                "answers_changed": sum(pages[s.id] != app_pages[s.id] for s in control)},
              "family_frames": family_frames,
              "controllo_cells": sizes, "controllo_practices": len({s.practice for s in control if s.practice}),
              "training_random_sizes": training_sizes, "sweep": sweep}
    _write(STORE / _run_folder(train_root, test_root) / "probes" / "frozen-probe.json", report)
    volume.commit()
    return report


@app.function(image=image, cpu=(THREADS, THREADS), memory=8192, timeout=3600, retries=1, volumes={"/recvol": volume})
def embed_pooled(root: str, screens: list[tuple[str, tuple[int, int]]]) -> dict[str, Any]:
    """Per screen at squash-448, the class token and the mean and max of the patch tokens (rows as in POOLED)."""
    import torch
    from PIL import Image

    model, to_tensor, fill = _backbone()
    found: dict[str, Any] = {}
    with torch.inference_mode():
        for file, size in screens:
            with Image.open(Path(root) / file) as source:
                if source.size != tuple(size):
                    raise ValueError(f"Unexpected screenshot size: {file} {source.size}")
                frame = source.convert("RGB")
            tokens = model.forward_features(to_tensor(_input_image(frame, "squash-448", fill)).unsqueeze(0))[0]
            patches = tokens[model.num_prefix_tokens:]
            found[file] = torch.stack([tokens[0], patches.mean(0), patches.max(0).values]).numpy()
    return found


def _pooled(root: str, screens: list[ShapeScreen]) -> dict[str, Any]:
    """embed_pooled() for the screens, from the volume cache when a run embedded them."""
    import numpy as np

    cache = STORE / "features" / f"{Path(root).name}-squash-448-pooled.npz"
    volume.reload()
    found: dict[str, Any] = {}
    if cache.is_file():
        with np.load(cache) as stored:
            found = dict(zip(stored["files"].tolist(), stored["tokens"]))
    missing = sorted({(s.file, s.size) for s in screens if s.file not in found})
    print(f"{root}: {len(found)} pooled screens cached, {len(missing)} to embed", flush=True)
    jobs = [(root, missing[i:i + SCREENS_PER_JOB]) for i in range(0, len(missing), SCREENS_PER_JOB)]
    if not jobs:  # starmap over no inputs waits forever
        return found
    for result in embed_pooled.starmap(jobs):
        found.update(result)
    cache.parent.mkdir(parents=True, exist_ok=True)
    files = sorted(found)
    with cache.open("wb") as stream:
        np.savez(stream, files=np.array(files), tokens=np.stack([found[f] for f in files]))
    volume.commit()
    return found


def _fit_mlp(features: Any, targets: Any, weights: Any, decay: float) -> tuple[Any, Any]:
    """One hidden layer (512, ReLU) on the same centred unit features, AdamW, 100 epochs of 1024-frame batches."""
    import torch
    from torch import nn
    from torch.nn import functional as F

    torch.manual_seed(SEED)
    unit = F.normalize(features, dim=1)
    centre = unit.mean(0)
    train = F.normalize(unit - centre, dim=1)
    model = nn.Sequential(nn.Linear(train.shape[1], 512), nn.ReLU(), nn.Linear(512, len(LABELS)))
    optimizer = torch.optim.AdamW(model.parameters(), lr=1e-3, weight_decay=decay)
    for _ in range(100):
        for batch in torch.randperm(len(train)).split(1024):
            loss = (F.cross_entropy(model(train[batch]), targets[batch], reduction="none") * weights[batch]).sum()
            optimizer.zero_grad()
            (loss / weights[batch].sum()).backward()
            optimizer.step()
    return centre, model.eval()


@app.function(image=image, cpu=(THREADS, THREADS), memory=32768, timeout=6 * 3600, volumes={"/recvol": volume})
def pooled_heads(train_root: str, test_root: str) -> dict[str, Any]:
    """Control only, no head kept: heads on squash-448 pooled patch tokens, selected on control like main."""
    import numpy as np
    import torch
    from torch.nn import functional as F

    torch.set_num_threads(THREADS)
    training = read_shape_corpus(Path(train_root))
    shapes_set = read_shape_corpus(Path(test_root))
    test_homes = {s.sha256 for s in shapes_set if s.kind == HOME_KIND}
    train = [s for s in training if s.label is not None and not (s.kind == HOME_KIND and s.sha256 in test_homes)]
    control = _test_set_panels(shapes_set)["controllo"]
    cached = _features(test_root, control)
    tables = {file: flag for file, (_, flag) in cached.items()}
    no_tables = _pages_without_table_sections()
    train_pooled = _pooled(train_root, train)
    control_pooled = _pooled(test_root, control)
    # The embedding must be the one main used: its class tokens agree with the cached ones.
    drift = max(float(np.abs(control_pooled[s.file][0] - cached[s.file][0][INPUTS.index("squash-448")]).max())
                for s in control)

    def stack(found: dict[str, Any], screens: list[ShapeScreen], rows: tuple[str, ...]) -> Any:
        blocks = [F.normalize(torch.tensor(np.stack([found[s.file][POOLED.index(r)] for s in screens])), dim=1)
                  for r in rows]
        return torch.cat(blocks, dim=1)

    targets = torch.tensor([LABELS.index(s.label) for s in train])
    weights = torch.tensor(_frame_weights(train))
    variants = {"mean": ("mean",), "cls+mean": ("cls", "mean"), "max": ("max",), "cls+max": ("cls", "max"),
                "mean+max": ("mean", "max"), "cls+mean+max": POOLED}
    report: dict[str, Any] = {"class_token_drift_against_main": drift, "candidates": {}}
    for name, rows in [*variants.items(), ("mlp cls+mean+max", POOLED)]:
        train_x, control_x = stack(train_pooled, train, rows), stack(control_pooled, control, rows)
        grid = [("lbfgs", iterations, l2) for iterations, l2 in FITS[1:]] if not name.startswith("mlp") \
            else [("adamw", 100, decay) for decay in (1e-4, 1e-2)]
        fits = []
        for solver, steps, strength in grid:
            centre, model = (_fit_mlp(train_x, targets, weights, strength) if solver == "adamw"
                             else _fit_head(train_x, targets, weights, steps, strength))
            fit_leading, fit_margins = _margins(control_x, centre, model)
            thresholds, panel = _select(control, fit_leading, fit_margins, tables, no_tables)
            train_leading, _ = _margins(train_x, centre, model)
            on_train = [p == s.label for p, s in zip(train_leading, train) if s.label in PAGES]
            fits.append({"solver": solver, "steps": steps, "strength": strength, "threshold": thresholds["split"],
                         "train_page_accuracy": round(sum(on_train) / len(on_train), 4), **_cell_extremes(panel),
                         "cells": {cell: row["correct_rate"] for cell, row in panel["cells"].items()}})
            print(name, json.dumps({k: v for k, v in fits[-1].items() if k != "cells"}), flush=True)
        best = max(fits, key=lambda fit: (fit["accepted"], fit["lowest_random_cell"], fit["lowest_named_cell"]))
        report["candidates"][name] = {"chosen": best, "fits": [{k: v for k, v in f.items() if k != "cells"}
                                                               for f in fits]}
    _write(STORE / _run_folder(train_root, test_root) / "probes" / "pooled-heads.json", report)
    volume.commit()
    return report


# ============================================================
# The frozen candidate, once, through the desktop router
# ============================================================


def _app_router(head: dict[str, Any] | None, threshold: float | None = None) -> Any:
    """MLPageRouter with the candidate's head and input swapped in (the shipped head when ``head`` is None). With
    ``threshold``, built as the capture worker builds it (min_reject_margin APP_MARGIN_MIN) and routing at it; without,
    at the head's own threshold."""
    sys.path.insert(0, EDGE)
    import torch
    from torchvision.transforms import Compose, Normalize, ToTensor

    import app_paths
    from dinov3_router import DINOv3PageClassifier
    from llm_router import MLPageRouter

    router = MLPageRouter(app_paths.templates_dir(), min_reject_margin=None if threshold is None else APP_MARGIN_MIN)
    classifier = router.classifier
    if not isinstance(classifier, DINOv3PageClassifier) or classifier._disabled:
        raise RuntimeError("The desktop router did not load its DINOv3 classifier")
    if head is None:
        head = {"input": "squash-224"}
    else:
        classifier._centre = torch.tensor(head["centre"], dtype=torch.float32)
        classifier._head_weight = torch.tensor(head["weight"], dtype=torch.float32)
        classifier._head_bias = torch.tensor(head["bias"], dtype=torch.float32)
        classifier._threshold = float(head["threshold"] if threshold is None else threshold)
    if head["input"] != "squash-224":  # the shipped head (None) keeps the shipped transform, whatever its side
        cfg = classifier.model.pretrained_cfg
        fill = tuple(round(255 * value) for value in cfg["mean"])
        classifier.transform = Compose([lambda frame: _input_image(frame, head["input"], fill), ToTensor(),
                                        Normalize(cfg["mean"], cfg["std"])])
    return router


@app.function(image=image, cpu=(THREADS, THREADS), memory=4096, timeout=3600, retries=0, volumes={"/recvol": volume})
def route_with_head(head: dict[str, Any] | None, items: list[tuple[str, str, tuple[int, int]]],
                    threshold: float | None = None) -> dict[str, str | None]:
    """The desktop router's answers with the candidate's head and input swapped in (the shipped head when ``head`` is
    None): (id, path, size) -> page. ``threshold`` as _app_router()."""
    import torch
    from PIL import Image

    torch.set_num_threads(THREADS)  # as embed_screens(), so the app path computes the same class tokens
    router = _app_router(head, threshold)
    classifier = router.classifier
    pages: dict[str, str | None] = {}
    for screen_id, file, size in items:
        with Image.open(file) as source:
            if source.size != tuple(size):
                raise ValueError(f"Unexpected screenshot size: {file} {source.size}")
            result = router.route(source.convert("RGB"))
        pages[screen_id] = result.page_type.split()[-1] if result.page_type else None
    if classifier._disabled:
        raise RuntimeError("The desktop router disabled its classifier while routing")
    return pages


def _route(head: dict[str, Any] | None, items: list[tuple[str, str, tuple[int, int]]],
           threshold: float | None = None) -> dict[str, str | None]:
    jobs = [(head, items[i:i + SCREENS_PER_JOB], threshold) for i in range(0, len(items), SCREENS_PER_JOB)]
    pages: dict[str, str | None] = {}
    for result in route_with_head.starmap(jobs) if jobs else ():  # starmap over no inputs waits forever
        pages.update(result)
    return pages


@app.function(image=image, cpu=1.0, memory=4096, timeout=2 * 3600, volumes={"/recvol": volume})
def hd_controllo() -> dict[str, Any]:
    """The emulator-hd-v1 control panel (calibration split) through the desktop router: shipped head, frozen head."""
    volume.reload()
    head = json.loads((STORE / "frozen" / "squash-448-head.json").read_text(encoding="utf-8"))
    hd_archive = Path(HD_ROOT) / "archive"
    rows = [row for row in routing_examples(read_hd_corpus(hd_archive)) if row.split == "calibration"]
    items = [(row.file, str(hd_archive / row.file), row.size) for row in rows]
    report = {name: route_metrics([row.label for row in rows], [pages[row.file] for row in rows])
              for name, pages in (("shipped", _route(None, items)), ("squash-448", _route(head, items)))}
    _write(STORE / "probes" / "hd-controllo.json", report)
    volume.commit()
    return report


def _disagreements(selection: dict[str, Any], through_app: dict[str, Any]) -> list[str]:
    """The control cells where the desktop router's answers differ from those the selection scored."""
    keys = ("correct_page", "false_rejects", "false_accepts", "homes")
    return [f"{cell}: {[selection['cells'][cell][k] for k in keys]} != {[row[k] for k in keys]}"
            for cell, row in through_app["cells"].items() if any(selection["cells"][cell][k] != row[k] for k in keys)]


@app.function(image=image, cpu=1.0, memory=4096, timeout=4 * 3600, volumes={"/recvol": volume})
def measure_frozen(name: str, rule: str, train_root: str, test_root: str, controllo_only: bool) -> dict[str, Any]:
    """The candidate through the desktop router: first on control, which must agree cell by cell with the selection;
    then, for the published sets only and once (ADR 0027), on the test panel and the emulator-hd-v1 test."""
    volume.reload()
    folder = STORE / _run_folder(train_root, test_root)
    head = json.loads((folder / "candidates" / f"{name}-head.json").read_text(encoding="utf-8"))
    selection = json.loads((folder / "candidates" / "controllo.json").read_text(encoding="utf-8"))
    head = {**head, "rule": rule, "threshold": head["thresholds"][rule]}
    frozen = folder / "frozen"
    if not controllo_only and (_run_folder(train_root, test_root) or (frozen.is_dir() and any(frozen.iterdir()))):
        raise FileExistsError(f"The test panel is measured once, on the published sets: {frozen}")
    panels = _test_set_panels(read_shape_corpus(Path(test_root)))
    pages = _route(head, [(s.id, f"{test_root}/{s.file}", s.size) for s in panels["controllo"]])
    through_app = _panel_report(panels["controllo"], pages)
    report: dict[str, Any] = {"candidate": name, "rule": rule, "threshold": head["threshold"],
                              "controllo_through_the_app": through_app,
                              "disagreements": _disagreements(selection["candidates"][name][rule], through_app)}
    if controllo_only or report["disagreements"]:
        _write(folder / "app-check" / f"{name}-{rule}.json", report)
        volume.commit()
        return report
    hd_archive = Path(HD_ROOT) / "archive"
    hd_test = [row for row in routing_examples(read_hd_corpus(hd_archive)) if row.split == "test"]
    items = [(s.id, f"{test_root}/{s.file}", s.size) for s in panels["test"]]
    items += [(f"hd:{row.file}", str(hd_archive / row.file), row.size) for row in hd_test]
    pages = _route(head, items)
    hd = route_metrics([row.label for row in hd_test], [pages[f"hd:{row.file}"] for row in hd_test])
    report.update({"test": _panel_report(panels["test"], pages),
                   "emulator_hd_v1_test": {**hd, "at_least_131": hd["correct_page"] >= 131}})
    _write(frozen / f"{name}-head.json", head)
    _write(frozen / f"{name}-test.json", report)
    volume.commit()
    return report


# ============================================================
# The frozen head against one retrained on the relabelled training set (control only, tools/shape_candidate_rule.json)
# ============================================================

CANDIDATE_STORE = Path("/recvol/shape-router-v2")
CANDIDATE_OUT = ROOT / "outputs" / "shape-router-v2"
SOURCES = ("text_views.py", "dinov3_router.py", "page_classifier.py", "llm_router.py", "frame_normalize.py",
           "window_finder.py", "page_registry.py")
DESKTOP_SEED = "shape-router-v2-desktop"
DESKTOP_JOB = 24  # composed monitor frames per desktop-path job


def _sha256(data: bytes) -> str:
    import hashlib

    return hashlib.sha256(data).hexdigest()


def _sources() -> dict[str, str]:
    """sha256 of the app files and templates a run used: the working tree changes under these measurements."""
    sys.path.insert(0, EDGE)
    import app_paths

    templates = app_paths.templates_dir()
    found = {name: _sha256((Path(EDGE) / name).read_bytes()) for name in SOURCES}
    found.update({f"templates/{name}": _sha256((templates / name).read_bytes())
                  for name in ("dinov3-router.json", "prompts.json")})
    return found


@app.function(image=image, cpu=1.0, memory=1024, timeout=300, volumes={"/recvol": volume})
def write_rule(content: bytes) -> str:
    """The choice rule on the volume before anything is scored: written once, the same bytes accepted again."""
    volume.reload()
    path = CANDIDATE_STORE / "rule.json"
    if path.is_file():
        if path.read_bytes() != content:
            raise FileExistsError(f"Another rule is pinned at {path}")
        return _sha256(content)
    json.loads(content)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    volume.commit()
    return _sha256(content)


def _head_answers(head: dict[str, Any], tokens: Any) -> tuple[list[str], list[float]]:
    """A head's leading page and its margin over the reject class, as dinov3_router._classify_single computes them."""
    import torch
    from torch.nn import functional as F

    with torch.no_grad():
        logits = F.linear(F.normalize(F.normalize(tokens, dim=1) - torch.tensor(head["centre"]), dim=1),
                          torch.tensor(head["weight"]), torch.tensor(head["bias"]))
    scores, leading = logits[:, :len(PAGES)].max(1)
    return [PAGES[i] for i in leading.tolist()], (scores - logits[:, -1]).tolist()


@app.function(image=image, cpu=(THREADS, THREADS), memory=32768, timeout=4 * 3600, volumes={"/recvol": volume})
def candidate_on_controllo(lines: dict[str, dict[str, list[dict[str, Any]]]]) -> dict[str, Any]:
    """The pinned rule's comparison: the frozen head and one retrained on the relabelled training set, F2 per cell on
    the relabelled v2 control panel and the control lot. ``lines``: the shipped OCR's lines of the Gestione Fidi
    screenshots by panel ("v2", "lot") and id. Returns the report, both heads, their router pages (before the text
    rule) and the (id, path, size) of every scored screen."""
    import dataclasses

    import numpy as np
    import torch

    sys.path.insert(0, EDGE)
    from tools.content_labels import LABELS_MARKER, LABELS_ROOT
    from tools.shape_candidate import FIDI, LOT_PREFIX, candidate_cells, choice_panel, choose, f2_answer
    from tools.window_shape_corpus import CONTROL_LOT

    torch.set_num_threads(THREADS)
    volume.reload()
    rule, frozen_dir = CANDIDATE_STORE / "rule.json", CANDIDATE_STORE / "frozen"
    if not rule.is_file():
        raise FileNotFoundError(f"Pin the choice rule first (::pin_rule): {rule}")
    if frozen_dir.is_dir() and any(frozen_dir.iterdir()):
        raise FileExistsError(f"A head is already frozen in {frozen_dir}")
    labels = {root: Path(LABELS_ROOT) / f"{Path(root).name}.json" for root in (SHAPES_TRAIN_ROOT, SHAPES_ROOT)}
    training = read_shape_corpus(Path(SHAPES_TRAIN_ROOT), labels[SHAPES_TRAIN_ROOT])
    v2 = read_shape_corpus(Path(SHAPES_ROOT), labels[SHAPES_ROOT])
    lot = [s for s in read_shape_corpus(Path(CONTROL_LOT.root)) if s.label is not None]
    homes = {s.sha256 for s in [*v2, *lot] if s.kind == HOME_KIND}
    train = [s for s in training if s.label is not None and not (s.kind == HOME_KIND and s.sha256 in homes)]
    v2_control = _test_set_panels(v2)["controllo"]
    if {s.practice for s in train if s.practice} & {s.practice for s in [*v2_control, *lot] if s.practice}:
        raise ValueError("A control practice is in the training set")
    if {s.role for s in lot if s.role} != {"controllo"}:
        raise ValueError(f"The control lot holds roles {sorted({s.role for s in lot if s.role})}")
    choice = choice_panel(v2_control, lot)
    lot_control = [dataclasses.replace(s, id=f"{LOT_PREFIX}{s.id}") for s in lot if s.family == NAMED]
    scored = [*choice, *lot_control]

    train_features = _features(SHAPES_TRAIN_ROOT, train, cached_only=True)
    v2_features = _features(SHAPES_ROOT, v2_control, cached_only=True)
    lot_features = _features(CONTROL_LOT.root, lot, store=CANDIDATE_STORE)
    found = {s.id: (lot_features if s.id.startswith(LOT_PREFIX) else v2_features)[s.file] for s in scored}
    root_of = {s.id: CONTROL_LOT.root if s.id.startswith(LOT_PREFIX) else SHAPES_ROOT for s in scored}
    no_tables = _pages_without_table_sections()
    name, iterations, l2 = CURVE
    column = INPUTS.index(name)

    train_tokens = torch.tensor(np.stack([train_features[s.file][0][column] for s in train]))
    targets = torch.tensor([LABELS.index(s.label) for s in train])
    centre, linear = _fit_head(train_tokens, targets, torch.tensor(_frame_weights(train)), iterations, l2)
    retrained: dict[str, Any] = {
        "input": name, "centre": centre.tolist(), "weight": linear.weight.detach().tolist(),
        "bias": linear.bias.detach().tolist(), "labels": list(LABELS), "iterations": iterations, "l2": l2,
        "train_corpus": SHAPES_TRAIN_MARKER, "train_labels": {**LABELS_MARKER, "file": str(labels[SHAPES_TRAIN_ROOT])},
        "selection_corpus": SHAPES_MARKER, "seed": SEED, "torch": torch.__version__}
    v2_tokens = torch.tensor(np.stack([v2_features[s.file][0][column] for s in v2_control]))
    leading, margins = _head_answers(retrained, v2_tokens)
    thresholds, _ = _select(v2_control, leading, margins, {s.file: v2_features[s.file][1] for s in v2_control},
                            no_tables)
    retrained.update(thresholds=thresholds, rule="split", threshold=thresholds["split"])
    frozen = json.loads((STORE / "frozen" / "squash-448-head.json").read_text(encoding="utf-8"))
    if frozen["input"] != name:
        raise ValueError(f"The frozen head reads {frozen['input']}, not {name}")
    heads = {"frozen": frozen, "retrained": retrained}

    view_lines = {**lines["v2"], **{f"{LOT_PREFIX}{key}": value for key, value in lines["lot"].items()}}
    missing = [s.id for s in scored if s.label in FIDI and s.id not in view_lines]
    if missing:
        raise ValueError(f"{len(missing)} Gestione Fidi screenshots have no OCR lines, e.g. {missing[:3]}")
    tokens = torch.tensor(np.stack([found[s.id][0][column] for s in scored]))
    flags = {s.id: found[s.id][1] for s in scored}
    lot_random = [s for s in choice if s.id.startswith(LOT_PREFIX)]
    panels: dict[str, Any] = {}
    pages_of: dict[str, dict[str, str | None]] = {}
    for head_name, head in heads.items():
        threshold = max(float(head["threshold"]), APP_MARGIN_MIN)
        leading, margins = _head_answers(head, tokens)
        pages = _answers(scored, leading, margins, flags, no_tables, threshold, key=lambda s: s.id)
        f2 = {s.id: f2_answer(pages[s.id], s.label, view_lines.get(s.id)) for s in scored}
        pages_of[head_name] = pages
        panels[head_name] = {
            "threshold": head["threshold"], "app_threshold": threshold,
            "choice": _panel_report(choice, f2, candidate_cells),
            "v2": _panel_report(v2_control, f2, candidate_cells),
            "lot": _panel_report(lot_random, f2, candidate_cells),
            "lot_control_column": _cell_report(lot_control, f2),
            "router_alone_on_choice": _panel_report(choice, pages, candidate_cells)["overall"]}
    report = {
        "rule": {"path": str(rule), "sha256": _sha256(rule.read_bytes())}, "sources": _sources(),
        "train": {"corpus": SHAPES_TRAIN_MARKER, "labels": str(labels[SHAPES_TRAIN_ROOT]), "frames": len(train),
                  "by_label": dict(sorted(Counter(s.label for s in train).items())),
                  "homes_left_out": sum(s.kind == HOME_KIND and s.sha256 in homes for s in training)},
        "panels": {"v2_control": len(v2_control), "lot_random": len(lot_random), "lot_control_column": len(lot_control),
                   "v2_labels": str(labels[SHAPES_ROOT]), "lot": CONTROL_LOT.marker,
                   "gestione_fidi_with_lines": sum(s.label in FIDI for s in scored)},
        "heads": panels, "choice": choose({head_name: panels[head_name]["choice"] for head_name in heads})}
    _write(CANDIDATE_STORE / "candidates" / "retrained-head.json", retrained)
    _write(CANDIDATE_STORE / "candidates" / "controllo.json", report)
    volume.commit()
    return {"report": report, "heads": heads, "pages": pages_of,
            "items": [(s.id, f"{root_of[s.id]}/{s.file}", s.size) for s in scored]}


@app.function(image=image, cpu=1.0, memory=2048, timeout=600, volumes={"/recvol": volume})
def freeze_candidate(name: str, head: dict[str, Any], check: dict[str, Any]) -> str:
    """The head the pinned rule names, frozen once, when the desktop router agreed with every scored answer."""
    volume.reload()
    frozen = CANDIDATE_STORE / "frozen"
    if frozen.is_dir() and any(frozen.iterdir()):
        raise FileExistsError(f"A head is already frozen in {frozen}")
    report = json.loads((CANDIDATE_STORE / "candidates" / "controllo.json").read_text(encoding="utf-8"))
    if report["choice"]["chosen"] != name:
        raise ValueError(f"The pinned rule names {report['choice']['chosen']}, not {name}")
    if check["disagreements"]:
        raise ValueError(f"The desktop router disagrees on {check['disagreements']} frames")
    _write(frozen / f"{name}-{head['input']}-head.json", head)
    _write(frozen / "app-check.json", {**check, "report_sha256": _sha256(json.dumps(report, sort_keys=True).encode())})
    volume.commit()
    return str(frozen)


@app.function(image=image, cpu=1.0, memory=8192, timeout=1800, volumes={"/recvol": volume})
def desktop_plan(per_group: int) -> dict[str, Any]:
    """The composed monitor frames of a sample of the choice panel, and both heads."""
    sys.path.insert(0, EDGE)
    from tools.content_labels import LABELS_ROOT
    from tools.shape_candidate import LOT_PREFIX, choice_panel, desktop_recipes, desktop_sample
    from tools.window_shape_corpus import CONTROL_LOT

    volume.reload()
    v2 = read_shape_corpus(Path(SHAPES_ROOT), Path(LABELS_ROOT) / f"{Path(SHAPES_ROOT).name}.json")
    lot = [s for s in read_shape_corpus(Path(CONTROL_LOT.root)) if s.label is not None]
    items = []
    for s in desktop_sample(choice_panel(_test_set_panels(v2)["controllo"], lot), per_group, DESKTOP_SEED):
        root = CONTROL_LOT.root if s.id.startswith(LOT_PREFIX) else SHAPES_ROOT
        items += [{"recipe": recipe, "path": f"{root}/{s.file}", "label": s.label, "kind": s.kind, "shape": s.shape}
                  for recipe in desktop_recipes(s.id, s.size, DESKTOP_SEED)]
    heads = {"frozen": json.loads((STORE / "frozen" / "squash-448-head.json").read_text(encoding="utf-8")),
             "retrained": json.loads((CANDIDATE_STORE / "candidates" / "retrained-head.json").read_text(encoding="utf-8"))}
    return {"items": items, "heads": heads, "sources": _sources()}


def _desktop_path(head: dict[str, Any] | None, items: list[dict[str, Any]], threads: int) -> list[dict[str, Any]]:
    """Each composed frame through the app's normalize_frame with the router's locate_window, then route_aligned
    when the located window is clipped, else route (BPERCaptureWorker._detect_page), timed from the monitor frame to
    the page. ``head`` None: the shipped artifact as the capture worker builds it. The first frame is run once
    untimed, and the classifier's OS-window memo is emptied after it."""
    import time

    import torch
    from PIL import Image

    torch.set_num_threads(threads)
    router = (_app_router(None, APP_MARGIN_MIN) if head is None  # puts the app on the path
              else _app_router(head, max(float(head["threshold"]), APP_MARGIN_MIN)))
    from frame_normalize import CONTENT_RECT, detect_app_rect, normalize_frame
    from tools.shape_candidate import final_rect, intersection_over_union
    from tools.window_corpus import compose

    def run(item: dict[str, Any]) -> dict[str, Any]:
        recipe = item["recipe"]
        with Image.open(item["path"]) as source:
            frame = compose(recipe, source.convert("RGB"))
        os_rect = tuple(recipe["os_rect"]) if recipe["os_rect"] else None
        calls: list[tuple[bool, Any]] = []

        def locator(image: Any, within: bool) -> Any:
            location = router.locate_window(image, within_os_window=within)
            calls.append((within, location))
            return None if location is None else location.rect

        began = time.perf_counter()
        crop, strategy = normalize_frame(frame, {"left": 0, "top": 0, "width": frame.width, "height": frame.height},
                                         lambda: os_rect, content_locator=locator)
        within, location = calls[-1] if calls else (False, None)
        clipped = tuple(location.clipped_sides) if location is not None and location.rect is not None else ()
        result = router.route_aligned(crop, clipped) if clipped else router.route(crop)
        seconds = time.perf_counter() - began
        located = (within, location.rect) if location is not None and location.rect is not None else None
        app_rect = detect_app_rect(frame) if strategy == CONTENT_RECT and located is None else None
        found = final_rect(strategy, frame.size, os_rect, located, app_rect)
        return {"key": recipe["key"], "case": recipe["case"], "monitor": recipe["monitor"],
                "viewport": recipe["viewport"], "label": item["label"], "kind": item["kind"], "shape": item["shape"],
                "strategy": strategy, "within_os": within if calls else None,
                "reason": location.reason if location is not None else ("no-locator" if not calls else "none"),
                "located_page": None if location is None else location.page,
                "located_score": None if location is None else round(float(location.score), 4),
                "without_sweep": location is not None and location.reason == "direct-os-window"
                and float(location.sweep_score) == 0.0,  # the memo's answer (or an empty sweep)
                "clipped": list(clipped), "page": result.page_type.split()[-1] if result.page_type else None,
                "iou": round(intersection_over_union(found, recipe["rect"]), 4), "seconds": round(seconds, 3)}

    run(items[0])  # warm-up
    if hasattr(router.classifier, "_os_viewport"):
        router.classifier._os_viewport = None  # a fresh classifier's memo
    return [run(item) for item in items]


@app.function(image=image, cpu=(2, 2), memory=8192, timeout=3600, retries=0, volumes={"/recvol": volume})
def desktop_path_2(head: dict[str, Any] | None, items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return _desktop_path(head, items, 2)


@app.function(image=image, cpu=(4, 4), memory=8192, timeout=3600, retries=0, volumes={"/recvol": volume})
def desktop_path_4(head: dict[str, Any] | None, items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return _desktop_path(head, items, 4)


# ============================================================
# Entrypoints
# ============================================================


# ============================================================
# The frozen candidate on a random lot: the control lot, then the sealed test lot once (ADR 0027)
# ============================================================

LOTS = {"control": CONTROL_LOT, "test": TEST_LOT}
FROZEN_HEAD = CANDIDATE_STORE / "frozen" / "frozen-squash-448-head.json"
LOT_TABLES = ("pratiche.csv", "schermate.csv", "valori.csv", "escluse.csv")
# The app files the scores depend on: the text rule, the Notes rule's table check, the backbone and the paths. The
# others (app_files) are recorded, not compared: the measurement never runs them.
SCORING_SOURCES = ("text_views.py", "page_classifier.py", "dinov3_router.py", "app_paths.py")
RECORDED_ONLY = ("app_files",)
SAME_PROTOCOL_EXCEPT = ("lot", "tables", *RECORDED_ONLY)  # what may differ between the control rehearsal and the test


def _lot_folder(lot: Any) -> Path:
    return Path(LOT_MEASURE) / Path(lot.root).name


def _lot_state(lot: Any) -> dict[str, Any]:
    """What a lot measurement runs with, hashed in the container: the frozen head, the pinned rule, the app files the
    scores depend on and the measurement code, the Notes rule's pages and the lot's four tables (their bytes, not their
    rows); the other app files are recorded."""
    sys.path.insert(0, EDGE)  # tools.shape_candidate imports the app's text rule
    import tools.dino_router_benchmark
    import tools.shape_candidate
    import tools.window_shape_corpus

    volume.reload()
    head = FROZEN_HEAD.read_bytes()
    code = {f"tools/{Path(module.__file__).name}": _sha256(Path(module.__file__).read_bytes())
            for module in (tools.shape_candidate, tools.window_shape_corpus, tools.dino_router_benchmark)}
    code["tools/modal_train_shape_router.py"] = _sha256(Path(__file__).read_bytes())
    scoring = {name: _sha256((Path(EDGE) / name).read_bytes()) for name in SCORING_SOURCES}
    return {"lot": lot.marker, "head": _sha256(head),
            "app_threshold": max(float(json.loads(head)["threshold"]), APP_MARGIN_MIN),
            "rule": _sha256((CANDIDATE_STORE / "rule.json").read_bytes()), "sources": {**scoring, **code},
            "app_files": _sources(),
            "no_tables": sorted(_pages_without_table_sections()),
            "tables": {name: _sha256((Path(lot.root) / name).read_bytes()) for name in LOT_TABLES}}


def _reproduces(fresh: dict[str, Any], recorded: dict[str, Any]) -> dict[str, Any]:
    """Whether the rehearsal's F2 equals the control result candidate() recorded, cell by cell."""
    fresh = json.loads(json.dumps(fresh))
    cells = {"random": sorted(cell for cell in {*fresh["random"]["cells"], *recorded["lot"]["cells"]}
                              if fresh["random"]["cells"].get(cell) != recorded["lot"]["cells"].get(cell)),
             "random_overall": fresh["random"]["overall"] == recorded["lot"]["overall"],
             "control_column": fresh["control_column"] == recorded["lot_control_column"]}
    return {**cells, "all": not cells["random"] and cells["random_overall"] and cells["control_column"]}


@app.function(image=image, cpu=1.0, memory=4096, timeout=900, volumes={"/recvol": volume})
def preregister_lot(name: str, tables: dict[str, str] | None, rule_sha256: str) -> dict[str, Any]:
    """The lot's state, written once before anything reads its screens; the same state is accepted again. The sealed
    lot needs a control rehearsal that reproduced the control result with the same state but the lot's own."""
    sys.path.insert(0, EDGE)
    from tools.shape_candidate import changed_keys

    lot = LOTS[name]
    state = _lot_state(lot)
    if state["rule"] != rule_sha256:
        raise ValueError(f"The pinned rule is {state['rule']}, not {rule_sha256}")
    if tables is not None and state["tables"] != tables:
        raise ValueError(f"The lot's tables changed since its capture: {changed_keys(tables, state['tables'])}")
    if lot.marker in SEALED:
        measured = sorted(CANDIDATE_STORE.glob(f"lot-measure*/{Path(lot.root).name}/measurement.json"))
        if measured:
            raise FileExistsError(f"The sealed lot is measured once: {measured}")
        control = _lot_folder(CONTROL_LOT)
        rehearsal = control / "measurement.json"
        if not rehearsal.is_file() or not json.loads(rehearsal.read_text(encoding="utf-8"))["reproduces"]["all"]:
            raise ValueError(f"No control rehearsal reproduced the control result: {rehearsal}")
        rehearsed = json.loads((control / "preregistration.json").read_text(encoding="utf-8"))
        changed = [key for key in changed_keys(rehearsed, state) if key not in SAME_PROTOCOL_EXCEPT]
        changed += [f"sources/{key}" for key in changed_keys(rehearsed["sources"], state["sources"])]
        if changed:
            raise ValueError(f"Changed since the control rehearsal: {changed}")
    path = _lot_folder(lot) / "preregistration.json"
    if path.is_file():
        recorded = json.loads(path.read_text(encoding="utf-8"))
        changed = [key for key in changed_keys(recorded, state) if key not in RECORDED_ONLY]
        if changed:
            raise FileExistsError(f"{path} records another state: {changed}")
        return state
    _write(path, state)
    volume.commit()
    return state


@app.function(image=image, cpu=1.0, memory=8192, timeout=6 * 3600, volumes={"/recvol": volume})
def measure_lot(name: str) -> dict[str, Any]:
    """The frozen head at max(its threshold, APP_MARGIN_MIN) with the pinned rule's F2 on a random lot, as
    candidate_on_controllo() scored the control lot, from fresh embeddings and the lot's own OCR lines; written once.
    Also the router's page alone (Elenco 1/2 and Gestione Fidi 5-8 merged) and its exact view, and the errors."""
    import dataclasses

    import numpy as np
    import torch

    sys.path.insert(0, EDGE)
    from tools.shape_candidate import FIDI, candidate_cells, changed_keys, f2_answer, f2_errors

    torch.set_num_threads(THREADS)
    lot = LOTS[name]
    sealed = lot.marker in SEALED
    folder = _lot_folder(lot)
    out = folder / "measurement.json"
    volume.reload()
    measured = sorted(CANDIDATE_STORE.glob(f"lot-measure*/{Path(lot.root).name}/measurement.json")) if sealed else []
    if out.exists() or measured:
        raise FileExistsError(f"{out if out.exists() else measured}: a lot is measured once")
    recorded = json.loads((folder / "preregistration.json").read_text(encoding="utf-8"))
    state = _lot_state(lot)
    changed = [key for key in changed_keys(recorded, state) if key not in RECORDED_ONLY]
    if changed:
        raise ValueError(f"Changed since the preregistration: {changed}")
    found_lines = json.loads((folder / "ocr-lines.json").read_text(encoding="utf-8"))
    if found_lines["root"] != lot.root:
        raise ValueError(f"The lines are of {found_lines['root']}")
    if sealed:
        rehearsal = json.loads((_lot_folder(CONTROL_LOT) / "ocr-lines.json").read_text(encoding="utf-8"))
        if rehearsal["sources"] != found_lines["sources"]:
            raise ValueError(f"Another reader than the rehearsal's: {changed_keys(rehearsal['sources'], found_lines['sources'])}")
    lines = {row["id"]: row["lines"] for row in found_lines["screens"]}
    screens = [s for s in read_shape_corpus(Path(lot.root), unseal=sealed) if s.label is not None]
    if {s.role for s in screens if s.role} != {lot.role}:
        raise ValueError(f"The lot holds roles {sorted({s.role for s in screens if s.role})}")
    if set(read_shape_roles(Path(SHAPES_TRAIN_ROOT))) & {s.practice for s in screens if s.practice}:
        raise ValueError("A practice of the lot is in the training set")
    missing = [s.id for s in screens if s.label in FIDI and s.id not in lines]
    if missing:
        raise ValueError(f"{len(missing)} Gestione Fidi screenshots have no OCR lines, e.g. {missing[:3]}")

    features = _features(lot.root, screens, store=folder)
    head = json.loads(FROZEN_HEAD.read_text(encoding="utf-8"))
    tokens = torch.tensor(np.stack([features[s.file][0][INPUTS.index(head["input"])] for s in screens]))
    leading, margins = _head_answers(head, tokens)
    pages = _answers(screens, leading, margins, {s.file: features[s.file][1] for s in screens},
                     set(recorded["no_tables"]), recorded["app_threshold"])
    f2 = {s.id: f2_answer(pages[s.id], s.label, lines.get(s.id)) for s in screens}
    merged = {key: FAMILY.get(page, page) for key, page in pages.items()}
    parts = {"random": [s for s in screens if s.family == RANDOM], "control_column": [s for s in screens
                                                                                      if s.family == NAMED]}

    def scored(answers: dict[str, str | None], merge: bool = False) -> dict[str, Any]:
        def relabel(members: list[ShapeScreen]) -> list[ShapeScreen]:
            return [dataclasses.replace(s, label=FAMILY.get(s.label, s.label)) for s in members] if merge else members

        return {"random": _panel_report(relabel(parts["random"]), answers, candidate_cells),
                "control_column": _cell_report(relabel(parts["control_column"]), answers)}

    report: dict[str, Any] = {
        "lot": lot.marker, "preregistration": recorded, "app_files_at_measurement": state["app_files"],
        "threshold": head["threshold"],
        "app_threshold": recorded["app_threshold"],
        "frames": {part: dict(sorted(Counter(s.label for s in members).items())) for part, members in parts.items()},
        "f2": scored(f2), "page_only": scored(merged, merge=True), "router_alone": scored(pages),
        "errors": {part: f2_errors(members, f2) for part, members in parts.items()}}
    if not sealed:
        control = json.loads((CANDIDATE_STORE / "candidates" / "controllo.json").read_text(encoding="utf-8"))
        report["reproduces"] = _reproduces(report["f2"], control["heads"]["frozen"])
    _write(out, report)
    volume.commit()
    return {"path": str(out), "reproduces": report.get("reproduces")}


@app.function(image=image, cpu=1.0, memory=2048, timeout=600, volumes={"/recvol": volume})
def read_lot_measurement(name: str) -> dict[str, Any]:
    volume.reload()
    return json.loads((_lot_folder(LOTS[name]) / "measurement.json").read_text(encoding="utf-8"))


def _print_panel(title: str, panel: dict[str, Any]) -> None:
    print(f"{title}: accepted {panel['accepted']}, min cell {panel['min_cell_rate']:.1%}")
    for cell, row in panel["cells"].items():
        print(f"  {cell:26} {row['correct_page']:5}/{row['target_frames']:<5} {row['correct_rate']:7.1%} "
              f"f.rej {row['false_rejects']:4} f.acc {row['false_accepts']:3} home {row['homes']}")


def _candidate(candidate: str, rule: str) -> None:
    if candidate not in INPUTS or rule not in RULES:
        raise SystemExit(f"Unknown candidate or rule {candidate} {rule}: one of {INPUTS}, one of {RULES}")


@app.local_entrypoint()
def main(train_root: str = SHAPES_TRAIN_ROOT, test_root: str = SHAPES_ROOT) -> None:
    result = train_candidates.remote(train_root, test_root)
    out = OUT / _run_folder(train_root, test_root)
    out.mkdir(parents=True, exist_ok=True)
    for name, head in result["heads"].items():
        (out / f"{name}-head.json").write_text(json.dumps(head), encoding="utf-8")
    (out / "controllo.json").write_text(json.dumps(result["report"], indent=1), encoding="utf-8")
    report = result["report"]
    print(json.dumps({key: report[key] for key in ("train", "selection", "ranking")}, indent=1))
    for name in report["ranking"]:
        candidate = report["candidates"][name]
        print(f"\n{name}: iterations {candidate['iterations']}, L2 {candidate['l2']}, thresholds "
              f"{candidate['thresholds']}, split check {candidate['split_check']}")
        for fit in candidate["fits"]:
            print(f"  fit {fit}")
        print(f"  largest control negative margin {candidate['max_negative_margin']}")
        print(f"  chosen fit on its training screens {candidate['train_cells']}")
        for rule in RULES:
            _print_panel(f"{name} on controllo, rule {rule}", candidate[rule])


@app.local_entrypoint()
def probe(train_root: str = SHAPES_TRAIN_ROOT, test_root: str = SHAPES_ROOT) -> None:
    """Control only: frozen_probe(), pooled_heads() and, for the published sets, hd_controllo(), side by side."""
    calls = {"frozen-probe": frozen_probe.spawn(train_root, test_root),
             "pooled-heads": pooled_heads.spawn(train_root, test_root)}
    if not _run_folder(train_root, test_root):
        calls["hd-controllo"] = hd_controllo.spawn()
    out = OUT / _run_folder(train_root, test_root) / "probes"
    out.mkdir(parents=True, exist_ok=True)
    for name, call in calls.items():
        try:
            report = call.get()
        except Exception as error:  # noqa: BLE001 - one probe failing must not lose the others' results
            print(f"{name} failed: {type(error).__name__}: {error}")
            continue
        (out / f"{name}.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
        print(f"{name} written")


@app.local_entrypoint()
def curve(train_root: str = SHAPES_TRAIN_ROOT, test_root: str = SHAPES_ROOT) -> None:
    report = random_size_curve.remote(train_root, test_root)
    out = OUT / _run_folder(train_root, test_root)
    out.mkdir(parents=True, exist_ok=True)
    (out / "random-size-curve.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    for point in report["points"]:
        print(json.dumps(point))


@app.local_entrypoint()
def timing(count: int = 60) -> None:
    print("ms per frame, resize and backbone:", time_inputs.remote(SHAPES_ROOT, count))


@app.local_entrypoint()
def check(candidate: str, rule: str, train_root: str = SHAPES_TRAIN_ROOT, test_root: str = SHAPES_ROOT) -> None:
    """The candidate on control through the desktop router, against the selection; never touches the test panel."""
    _candidate(candidate, rule)
    report = measure_frozen.remote(candidate, rule, train_root, test_root, True)
    out = OUT / _run_folder(train_root, test_root) / "app-check"
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{candidate}-{rule}.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    _print_panel(f"{candidate} ({rule}) on controllo through the desktop router", report["controllo_through_the_app"])
    print("disagreements with the selection:", report["disagreements"] or "none")


@app.local_entrypoint()
def freeze(candidate: str, rule: str) -> None:
    """Measure the chosen candidate once on the test panel and the emulator-hd-v1 test (published sets only)."""
    _candidate(candidate, rule)
    report = measure_frozen.remote(candidate, rule, SHAPES_TRAIN_ROOT, SHAPES_ROOT, False)
    out = OUT / "frozen"
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{candidate}-{rule}-test.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    _print_panel(f"{candidate} ({rule}) on controllo through the desktop router", report["controllo_through_the_app"])
    if report["disagreements"]:
        raise SystemExit(f"Not measured on test: the desktop router disagrees on control {report['disagreements']}")
    _print_panel(f"{candidate} ({rule}) on test", report["test"])
    print(f"emulator-hd-v1 test: {report['emulator_hd_v1_test']['correct_page']}/"
          f"{report['emulator_hd_v1_test']['target_frames']}, false accepts "
          f"{report['emulator_hd_v1_test']['false_accepts']}")


@app.local_entrypoint()
def pin_rule() -> None:
    """tools/shape_candidate_rule.json to /recvol/shape-router-v2/rule.json, before anything is scored."""
    from tools.shape_candidate import RULE

    print(f"Pinned {RULE.name} at {CANDIDATE_STORE / 'rule.json'}: sha256 {write_rule.remote(RULE.read_bytes())}")


def _print_cells(title: str, panel: dict[str, Any]) -> None:
    print(f"{title}: accepted {panel['accepted']}, lowest cell {panel['min_cell_rate']:.2%}, failing "
          f"{panel['failing_cells'] or 'none'}")
    for cell, row in panel["cells"].items():
        print(f"  {cell:26} {row['correct_page']:5}/{row['target_frames']:<5} {row['correct_rate']:7.2%} "
              f"f.rej {row['false_rejects']:3} f.acc {row['false_accepts']:3} home {row['homes']}")


@app.local_entrypoint()
def candidate() -> None:
    """Control only: the pinned rule's comparison, both heads through the desktop router, then the named head frozen
    in /recvol/shape-router-v2/frozen when the desktop router agrees with every scored answer."""
    from tools.shape_candidate import RULE
    from tools.window_shape_corpus import CONTROL_LOT, output_path

    lines: dict[str, dict[str, list[dict[str, Any]]]] = {}
    for panel, root in (("v2", SHAPES_ROOT), ("lot", CONTROL_LOT.root)):
        found = json.loads(output_path("ocr-lines-controllo", root).read_text(encoding="utf-8"))
        if found["root"] != root or found["role"] != "controllo":
            raise SystemExit(f"Unexpected OCR lines for {root}: {found['root']} {found['role']}")
        lines[panel] = {row["id"]: row["lines"] for row in found["screens"] if row["kind"].startswith("fidi-")}
    result = candidate_on_controllo.remote(lines)
    report = result["report"]
    CANDIDATE_OUT.mkdir(parents=True, exist_ok=True)
    (CANDIDATE_OUT / "controllo.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    (CANDIDATE_OUT / "retrained-head.json").write_text(json.dumps(result["heads"]["retrained"]), encoding="utf-8")
    if report["rule"]["sha256"] != _sha256(RULE.read_bytes()):
        print(f"WARNING: the pinned rule {report['rule']['sha256']} is not {RULE}")
    print(json.dumps({key: report[key] for key in ("rule", "train", "panels")}, indent=1))
    for name, panels in report["heads"].items():
        print(f"\n{name}: threshold {panels['threshold']}, app threshold {panels['app_threshold']}")
        _print_cells(f"{name} F2 on the choice panel", panels["choice"])
        for part in ("v2", "lot"):
            print(f"  {part} alone: accepted {panels[part]['accepted']}, lowest cell {panels[part]['min_cell_rate']:.2%}")
        column = panels["lot_control_column"]
        print(f"  lot control column: {column['correct_page']}/{column['target_frames']}, f.acc "
              f"{column['false_accepts']}, home {column['homes']}")
        alone = panels["router_alone_on_choice"]
        print(f"  router alone (exact view): {alone['correct_page']}/{alone['target_frames']}")
    print(f"\nChoice by the pinned rule: {json.dumps(report['choice'])}")

    checks: dict[str, Any] = {}
    for name, head in result["heads"].items():
        pages = _route(head, [tuple(item) for item in result["items"]], report["heads"][name]["app_threshold"])
        differ = [key for key, page in result["pages"][name].items() if pages.get(key, "not routed") != page]
        checks[name] = {"frames": len(result["items"]), "disagreements": len(differ), "examples": differ[:20]}
        print(f"{name} through the desktop router: {len(differ)} of {len(result['items'])} answers differ")
    (CANDIDATE_OUT / "app-check.json").write_text(json.dumps(checks, indent=1), encoding="utf-8")
    chosen = report["choice"]["chosen"]
    if checks[chosen]["disagreements"]:
        raise SystemExit(f"Not frozen: the desktop router disagrees with the scored answers of {chosen}")
    where = freeze_candidate.remote(chosen, result["heads"][chosen], checks[chosen])
    frozen = CANDIDATE_OUT / "frozen"
    frozen.mkdir(parents=True, exist_ok=True)
    head = result["heads"][chosen]
    (frozen / f"{chosen}-{head['input']}-head.json").write_text(json.dumps(head), encoding="utf-8")
    print(f"Froze {chosen} in {where}")


@app.local_entrypoint()
def desktop(per_group: int = 2) -> None:
    """Control only: both heads through the app's normalize_frame on composed monitor frames, at 2 and 4 cores."""
    from tools.shape_candidate import desktop_summary

    plan = desktop_plan.remote(per_group)
    items = plan["items"]
    chunks = [items[i:i + DESKTOP_JOB] for i in range(0, len(items), DESKTOP_JOB)]
    print(f"{len(items)} composed frames in {len(chunks)} jobs per head and core count", flush=True)
    calls = {(name, cores): [(desktop_path_2 if cores == 2 else desktop_path_4).spawn(head, chunk) for chunk in chunks]
             for name, head in plan["heads"].items() for cores in (2, 4)}
    rows = {f"{name} {cores} cores": [row for call in spawned for row in call.get()]
            for (name, cores), spawned in calls.items()}
    summary = {run: desktop_summary(found) for run, found in rows.items()}
    CANDIDATE_OUT.mkdir(parents=True, exist_ok=True)
    (CANDIDATE_OUT / "desktop-path.json").write_text(json.dumps(
        {"note": "composed monitor frames (tools/window_corpus.compose), not real sessions", "seed": DESKTOP_SEED,
         "per_group": per_group, "sources": plan["sources"], "summary": summary, "rows": rows}, indent=1),
        encoding="utf-8")
    for run, cases in summary.items():
        print(f"\n{run}")
        for case, row in cases.items():
            print(f"  {case:10} {json.dumps(row)}")


@app.local_entrypoint()
def lot_preregister(lot: str) -> None:
    """Before a lot's screens are read: the state its measurement must run with. The test lot's tables are checked
    against the sha256 its capture recorded."""
    from tools.shape_candidate import RULE

    tables = None
    if LOTS[lot].marker in SEALED:
        summary = json.loads(output_path("capture-summary", LOTS[lot].root).read_text(encoding="utf-8"))
        tables = summary["tables_sha256"]
    print(json.dumps(preregister_lot.remote(lot, tables, _sha256(RULE.read_bytes())), indent=1))


@app.local_entrypoint()
def lot_measure(lot: str) -> None:
    call = measure_lot.spawn(lot)
    print(f"Measuring the {lot} lot: Modal call {call.object_id}. If this client stops, the run goes on (--detach); "
          f"fetch it with ::lot_fetch --lot {lot}", flush=True)
    print(json.dumps(call.get()))
    _lot_fetch(lot)


def _cell_line(cell: str, row: dict[str, Any]) -> str:
    return (f"  {cell:26} {row['correct_page']:5}/{row['target_frames']:<5} {row['correct_rate']:7.2%} "
            f"{'pass' if row['accepted'] else 'FAIL'}  f.acc {row['false_accepts']:3} home {row['homes']}")


@app.local_entrypoint()
def lot_fetch(lot: str) -> None:
    _lot_fetch(lot)


def _lot_fetch(lot: str) -> None:
    report = read_lot_measurement.remote(lot)
    out = CANDIDATE_OUT / f"lot-measure-{Path(LOTS[lot].root).name}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{report['lot']}: head threshold {report['threshold']}, app threshold {report['app_threshold']}; frames "
          f"{report['frames']}; reproduces the control result: {report.get('reproduces', 'not a control lot')}")
    for metric in ("f2", "page_only", "router_alone"):
        panel = report[metric]["random"]
        print(f"\n{metric}: random sizes {panel['overall']['correct_page']}/{panel['overall']['target_frames']}, "
              f"lowest cell {panel['min_cell_rate']:.2%}, failing {panel['failing_cells'] or 'none'}")
        for cell, row in panel["cells"].items():
            print(_cell_line(cell, row))
        print(_cell_line("control column 1912x1012", report[metric]["control_column"]))
    for part, errors in report["errors"].items():
        print(f"\nF2 errors, {part}: {errors['counts'] or 'none'}")
    print(f"Wrote {out}")


@app.function(image=image, cpu=1.0, memory=1024, timeout=300, volumes={"/recvol": volume})
def read_frozen_head() -> bytes:
    """The frozen head's bytes, as the lot measurements hashed them."""
    volume.reload()
    return FROZEN_HEAD.read_bytes()


@app.local_entrypoint()
def promote() -> None:
    """The frozen head into the desktop router artifact, only once it passed the test lot, and only the head that
    measurement preregistered (ADR 0050)."""
    from tools.shape_candidate import promoted_artifact

    lot = json.loads((CANDIDATE_OUT / f"lot-measure-{Path(LOTS['test'].root).name}.json").read_text(encoding="utf-8"))
    if not all(lot["f2"][panel]["accepted"] for panel in ("random", "control_column")):
        raise SystemExit("The frozen head did not pass the test lot: nothing promoted")
    artifact = ROOT / "src" / "edge-agent" / "assets" / "templates" / "bper" / "dinov3-router.json"
    shipped = json.loads(artifact.read_text(encoding="utf-8"))
    promoted = promoted_artifact(shipped, read_frozen_head.remote(), lot["preregistration"]["head"])
    from dinov3_router import read_router_artifact

    staged = artifact.with_name(f"{artifact.stem}.staged.json")
    staged.write_text(json.dumps(promoted, separators=(",", ":")) + "\n", encoding="utf-8")
    try:
        read_router_artifact(staged)  # the desktop's own check, before the shipped file changes
    except Exception:
        staged.unlink()
        raise
    staged.replace(artifact)
    print(f"Desktop router artifact: {artifact} (head {promoted['head_sha256'][:12]}, side {promoted['side']})")


# ============================================================
# Probes of the promoted head through the app (control only): blank frames and nested windows
# ============================================================

PROBE_OUT = CANDIDATE_OUT / "app-probes"
NESTED_SEED = "router-probes-nested-v1"
BLANK_JOB = 250  # screenshots per blank-statistic job
NESTED_JOB = 12  # frames per nested-window job


def _control_screens(screens: list[ShapeScreen]) -> list[ShapeScreen]:
    """Every screen of a set's control panel, labelled or not: the control practices' and their Homes."""
    roles_at: dict[str, set[str]] = defaultdict(set)
    for screen in screens:
        if screen.practice:
            roles_at[screen.shape].add(screen.role)
    return [s for s in screens if (s.role or _home_role(s, roles_at)) == "controllo"]


def _group(label: str | None, kind: str) -> str:
    if label in PAGES:
        return "target"
    return "home" if kind == HOME_KIND else ("off-catalogue" if label is not None else "unlabelled")


@app.function(image=image, cpu=1.0, memory=8192, timeout=1800, volumes={"/recvol": volume})
def blank_plan() -> list[dict[str, Any]]:
    """Every control screenshot reachable: the v2 control panel (content labels), the control lot, the small control
    lot, and the emulator-hd-v1 calibration split. Test-role screens are never opened."""
    from tools.content_labels import LABELS_ROOT
    from tools.dino_router_benchmark import SPLIT_OF_ROLE
    from tools.window_shape_corpus import CONTROL_SMALL_LOT

    volume.reload()
    sets = (("emulator-shapes-v2 controllo", SHAPES_ROOT, Path(LABELS_ROOT) / f"{Path(SHAPES_ROOT).name}.json"),
            (Path(CONTROL_LOT.root).name, CONTROL_LOT.root, None),
            (Path(CONTROL_SMALL_LOT.root).name, CONTROL_SMALL_LOT.root, None))
    items = []
    for source, root, labels in sets:
        items += [{"source": source, "path": f"{root}/{s.file}", "file": s.file, "label": s.label or s.kind,
                   "group": _group(s.label, s.kind)} for s in _control_screens(read_shape_corpus(Path(root), labels))]
    archive = Path(HD_ROOT) / "archive"
    shots = read_hd_corpus(archive)
    labelled = {row.file: row.label for row in routing_examples(shots, Path(LABELS_ROOT) / f"{Path(HD_ROOT).name}.json")}
    items += [{"source": "emulator-hd-v1 calibration", "path": str(archive / shot.file), "file": shot.file,
               "label": labelled.get(shot.file) or shot.kind, "group": _group(labelled.get(shot.file), shot.kind)}
              for shot in shots if SPLIT_OF_ROLE[shot.role] == "calibration"]
    return items


@app.function(image=image, cpu=1.0, memory=4096, timeout=3600, retries=1, volumes={"/recvol": volume})
def blank_stats(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    from PIL import Image

    from tools.router_probes import blank_stddev

    rows = []
    for item in items:
        with Image.open(item["path"]) as source:
            rows.append({**{k: item[k] for k in ("source", "file", "label", "group")}, "size": list(source.size),
                         "stddev": blank_stddev(source)})
    return rows


@app.local_entrypoint()
def blank() -> None:
    """Control only: the grey spread of every control screenshot, per source and per group (router_probes)."""
    from tools.router_probes import stddev_summary

    items = blank_plan.remote()
    chunks = [items[i:i + BLANK_JOB] for i in range(0, len(items), BLANK_JOB)]
    print(f"{len(items)} control screenshots in {len(chunks)} jobs", flush=True)
    rows = [row for found in blank_stats.map(chunks) for row in found]
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        for name in ("all", row["source"], f"{row['source']} / {row['group']}", f"all / {row['group']}"):
            groups[name].append(row)
    summary = {name: stddev_summary(found) for name, found in sorted(groups.items())}
    PROBE_OUT.mkdir(parents=True, exist_ok=True)
    out = PROBE_OUT / "blank-stddev.json"
    out.write_text(json.dumps({"statistic": "PIL convert('L'), resize to 256 px wide (default bicubic), "
                                            "ImageStat stddev[0]; 0.1 % quantile by nearest rank",
                               "summary": summary, "rows": rows}, indent=1), encoding="utf-8")
    for name, found in summary.items():
        print(f"{name:60} n={found['frames']:5} min={found['min']:8.3f} q0.001={found['q0.001']:8.3f}")
    print(f"Wrote {out}")


@app.function(image=image, cpu=1.0, memory=8192, timeout=1800, volumes={"/recvol": volume})
def nested_plan() -> list[dict[str, Any]]:
    """Remote-desktop frames: a control window (the v2 control panel and the control lot's random sizes) covering
    30-80 % of the desktop (router_probes.nested_recipes)."""
    sys.path.insert(0, EDGE)  # tools.shape_candidate reads the app's frame_normalize
    from tools.content_labels import LABELS_ROOT
    from tools.router_probes import Window, nested_recipes
    from tools.shape_candidate import LOT_PREFIX, choice_panel

    volume.reload()
    v2 = read_shape_corpus(Path(SHAPES_ROOT), Path(LABELS_ROOT) / f"{Path(SHAPES_ROOT).name}.json")
    lot = [s for s in read_shape_corpus(Path(CONTROL_LOT.root)) if s.label is not None]
    screens = {s.id: s for s in choice_panel(_test_set_panels(v2)["controllo"], lot)}
    pool = [Window(s.id, s.label if s.label in PAGES else ("home" if s.kind == HOME_KIND else "negative"), s.size)
            for s in screens.values()]
    items = []
    for recipe in nested_recipes(pool, NESTED_SEED):
        s = screens[recipe["key"]]
        root = CONTROL_LOT.root if s.id.startswith(LOT_PREFIX) else SHAPES_ROOT
        items.append({"recipe": recipe, "path": f"{root}/{s.file}", "label": s.label, "kind": s.kind,
                      "shape": s.shape})
    return items


def _page_of(label: str | None) -> str | None:
    """The router's "screen N" as the corpora's "N"."""
    return None if label is None else label.split()[-1]


def _verdict(found: Any) -> dict[str, Any]:
    return {"page": _page_of(found.label), "reject_margin": None if found.reject_margin is None else round(found.reject_margin, 4),
            "score": round(float(found.score), 4), "rejected_by": found.rejected_by}


def _probe_image(item: dict[str, Any]) -> tuple[Any, list[int], dict[str, Any]]:
    """The image a probe item puts before the router, the true page rect in it, and the item's description. An
    os-window item is its monitor frame cropped to the OS rectangle (frame_normalize.crop_to_rect); a nested item is
    the whole remote-desktop frame. Needs the app on the path (_app_router)."""
    from PIL import Image

    from frame_normalize import crop_to_rect
    from tools.router_probes import compose_nested
    from tools.window_corpus import compose

    recipe = item["recipe"]
    with Image.open(item["path"]) as source:
        window = source.convert("RGB")
    view = item["label"] if item["label"] in PAGES else ("home" if item["kind"] == HOME_KIND else "negative")
    described = {"key": recipe["key"], "monitor": recipe["monitor"], "view": view, "label": item["label"],
                 "kind": item["kind"], "shape": item["shape"]}
    if "case" in recipe:  # an os-window frame of the desktop sample
        frame = compose(recipe, window)
        left, top, right, bottom = recipe["os_rect"]
        image = crop_to_rect(frame, {"left": 0, "top": 0, "width": frame.width, "height": frame.height},
                             (left, top, right, bottom))
        truth = [recipe["rect"][0] - left, recipe["rect"][1] - top, recipe["rect"][2] - left, recipe["rect"][3] - top]
        return image, truth, {"case": "os-window", **described}
    return compose_nested(recipe, window), recipe["rect"], {
        "case": "nested", **described, "background": recipe["background"], "chrome": recipe["chrome"],
        "share": recipe["share"]}


def _timed(call: Callable[[], Any]) -> tuple[Any, float]:
    import time

    began = time.perf_counter()
    found = call()
    return found, round(time.perf_counter() - began, 3)


@app.function(image=image, cpu=(2, 2), memory=8192, timeout=3600, retries=0, volumes={"/recvol": volume})
def nested_probe(items: list[dict[str, Any]]) -> dict[str, Any]:
    """Each frame through the shipped router as the capture worker builds it (MLPageRouter, min_reject_margin 0.10),
    on 2 threads, step by step as locate_window(within_os_window=True) takes them, then locate_window itself
    (_probe_image). The first item is run once untimed."""
    import torch

    torch.set_num_threads(2)
    router = _app_router(None, APP_MARGIN_MIN)  # the shipped artifact, nothing swapped; puts the app on the path
    classifier = router.classifier
    from window_finder import assess_visibility, frame_window

    from tools.router_probes import blank_stddev
    from tools.shape_candidate import intersection_over_union

    timed = _timed

    def run(item: dict[str, Any]) -> dict[str, Any]:
        image, truth, row = _probe_image(item)
        whole = (0, 0, image.width, image.height)
        direct, direct_s = timed(lambda: classifier.classify_detailed(image))
        sweep, sweep_s = timed(lambda: classifier._sweep_content_box(image))
        rect, frame_s, localized, localized_s, sides = None, 0.0, None, 0.0, ()
        if sweep is not None:
            rect, frame_s = timed(lambda: frame_window(image, sweep[1]))

            def aligned() -> Any:
                vis = assess_visibility(image, rect)
                found_sides = tuple(dict.fromkeys((*vis.clipped_sides, *vis.covered_sides)))
                return found_sides, classifier.classify_detailed_aligned(image.crop(rect), found_sides)

            (sides, localized), localized_s = timed(aligned)
        location, locate_s = timed(lambda: router.locate_window(image, within_os_window=True))
        located = location.rect if location.rect is not None else whole  # the app keeps the whole crop then
        return {**row, "image_size": list(image.size), "true_rect": truth, "stddev": round(blank_stddev(image), 3),
                "direct": _verdict(direct),
                "sweep": None if sweep is None else {"score": round(float(sweep[0]), 4), "box": [int(v) for v in sweep[1]]},
                "rect": None if rect is None else [int(v) for v in rect], "whole_crop": rect is not None and tuple(rect) == whole,
                "area_share": None if rect is None else round(
                    (rect[2] - rect[0]) * (rect[3] - rect[1]) / (image.width * image.height), 4),
                "iou": 0.0 if rect is None else round(intersection_over_union(rect, truth), 4),
                "localized": {"page": None} if localized is None else {**_verdict(localized), "sides": list(sides)},
                "locate": {"reason": location.reason, "page": _page_of(location.page), "score": round(float(location.score), 4),
                           "rect": None if location.rect is None else [int(v) for v in location.rect]},
                "locate_iou": round(intersection_over_union(located, truth), 4),
                "seconds": {"direct": direct_s, "sweep": sweep_s, "frame_window": frame_s, "localized": localized_s,
                            "locate_window": locate_s}}

    run(items[0])  # warm-up
    rows = [run(item) for item in items]
    return {"rows": rows, "side": classifier._side, "threshold": classifier._threshold, "sources": _sources()}


@app.local_entrypoint()
def nested() -> None:
    """Control only: the shipped router on the desktop sample's os-window crops and on composed remote-desktop
    frames (router_probes), 2 cores."""
    from tools.router_probes import nested_summary

    os_window = [item for item in desktop_plan.remote(2)["items"] if item["recipe"]["case"] == "os-window"]
    composed = nested_plan.remote()
    items = os_window + composed
    chunks = [items[i:i + NESTED_JOB] for i in range(0, len(items), NESTED_JOB)]
    print(f"{len(os_window)} os-window crops and {len(composed)} nested frames in {len(chunks)} jobs", flush=True)
    results = list(nested_probe.map(chunks))
    rows = [row for found in results for row in found["rows"]]
    runs = {json.dumps({k: found[k] for k in ("side", "threshold", "sources")}, sort_keys=True) for found in results}
    if len(runs) != 1:
        raise RuntimeError(f"The jobs ran different app states: {runs}")
    summary = {case: nested_summary([row for row in rows if row["case"] == case]) for case in ("os-window", "nested")}
    PROBE_OUT.mkdir(parents=True, exist_ok=True)
    out = PROBE_OUT / "nested-window.json"
    out.write_text(json.dumps({"note": "composed frames (window_corpus.compose, router_probes.compose_nested), "
                                       "not real sessions; MLPageRouter(templates_dir(), min_reject_margin=0.10), "
                                       "torch 2 threads, cpu=(2, 2)",
                               "seed": {"os-window": DESKTOP_SEED, "nested": NESTED_SEED},
                               "app": json.loads(runs.pop()), "summary": summary, "rows": rows}, indent=1),
                   encoding="utf-8")
    for case, groups in summary.items():
        print(f"\n{case}")
        for name, found in groups.items():
            print(f"  {name:22} {json.dumps(found)}")
    print(f"Wrote {out}")


# ============================================================
# The fixed app (blank guard, OS-window memo) on the same control frames
# ============================================================


@app.function(image=image, cpu=(2, 2), memory=16384, timeout=3 * 3600, retries=0, volumes={"/recvol": volume})
def locate_probe(items: list[dict[str, Any]], passes: int) -> dict[str, Any]:
    """locate_window(within_os_window=True) alone, as frame_normalize calls it on an OS-window crop, on one shipped
    router built as the capture worker builds it, 2 threads: the items in order, ``passes`` times, so a later pass
    meets what the earlier ones left in the classifier's memo. With more than one pass, each call of the last pass is
    followed by the same image again ("repeat"), which leaves the memo as that call left it. The warm-up classifies
    and sweeps the first item without locating, so the memo starts empty."""
    import torch

    torch.set_num_threads(2)
    router = _app_router(None, APP_MARGIN_MIN)  # the shipped artifact, nothing swapped; puts the app on the path
    classifier = router.classifier
    from tools.shape_candidate import intersection_over_union

    images = [_probe_image(item) for item in items]
    classifier.classify_detailed(images[0][0])  # warm-up, the memo untouched
    classifier._sweep_content_box(images[0][0])

    def locate(order: int, image: Any, truth: list[int], row: dict[str, Any], run: str) -> dict[str, Any]:
        memo = classifier._os_viewport
        location, seconds = _timed(lambda: router.locate_window(image, within_os_window=True))
        located = location.rect if location.rect is not None else (0, 0, image.width, image.height)
        return {**row, "pass": run, "order": order, "image_size": list(image.size), "true_rect": truth,
                "reason": location.reason, "page": _page_of(location.page), "score": round(float(location.score), 4),
                "rect": None if location.rect is None else [int(v) for v in location.rect],
                "iou": round(intersection_over_union(located, truth), 4),
                "memo_hit": location.reason == "direct-os-window" and float(location.sweep_score) == 0.0
                and memo is not None and tuple(memo[0]) == image.size,
                "seconds": seconds}

    calls = []
    for number in range(1, passes + 1):
        for order, (image, truth, row) in enumerate(images):
            calls.append(locate(order, image, truth, row, f"pass {number}"))
            if passes > 1 and number == passes:
                calls.append(locate(order, image, truth, row, "repeat"))
    return {"calls": calls, "side": classifier._side, "threshold": classifier._threshold, "sources": _sources()}


def _one_app_state(results: list[dict[str, Any]]) -> dict[str, Any]:
    states = {json.dumps({k: found[k] for k in ("side", "threshold", "sources")}, sort_keys=True) for found in results}
    if len(states) != 1:
        raise RuntimeError(f"The jobs ran different app states: {states}")
    return json.loads(states.pop())


@app.local_entrypoint()
def locate_rerun() -> None:
    """Control only: locate_window of the fixed app on the 90 os-window crops (one classifier, two passes in the
    same order, each call of the second repeated) and on the 132 composed remote-desktop frames (one pass, a fresh
    classifier per job of NESTED_JOB). Compared with the os-window pages of nested-window.json."""
    from tools.router_probes import locate_summary

    os_window = [item for item in desktop_plan.remote(2)["items"] if item["recipe"]["case"] == "os-window"]
    composed = nested_plan.remote()
    chunks = [composed[i:i + NESTED_JOB] for i in range(0, len(composed), NESTED_JOB)]
    print(f"{len(os_window)} os-window crops in one job, {len(composed)} nested frames in {len(chunks)} jobs", flush=True)
    os_call = locate_probe.spawn(os_window, 2)
    results = [os_call.get(), *locate_probe.starmap([(chunk, 1) for chunk in chunks])]
    app_state = _one_app_state(results)
    calls = [call for found in results for call in found["calls"]]
    before = {row["key"]: row["locate"]["page"] for row in json.loads(
        (PROBE_OUT / "nested-window.json").read_text(encoding="utf-8"))["rows"] if row["case"] == "os-window"}
    same = {run: sum(call["page"] == before[call["key"]] for call in calls
                     if call["case"] == "os-window" and call["pass"] == run and call["view"] in PAGES)
            for run in ("pass 1", "pass 2", "repeat")}
    summary = {"os-window": locate_summary([c for c in calls if c["case"] == "os-window"]),
               "nested": locate_summary([c for c in calls if c["case"] == "nested"]),
               "os-window targets on the page they had before the fix": same}
    out = PROBE_OUT / "locate-fixed.json"
    out.write_text(json.dumps({"note": "locate_window(within_os_window=True) of the fixed app; composed frames, not "
                                       "real sessions; MLPageRouter(templates_dir(), min_reject_margin=0.10), torch 2 "
                                       "threads, cpu=(2, 2)", "app": app_state, "summary": summary, "calls": calls},
                              indent=1), encoding="utf-8")
    print(json.dumps(summary, indent=1))
    print(f"Wrote {out}")


@app.local_entrypoint()
def desktop_shipped() -> None:
    """Control only: the 481 composed monitor frames of ::desktop through normalize_frame with the shipped artifact
    and the current app, 2 cores, beside the frozen and retrained rows of desktop-path.json."""
    from tools.shape_candidate import desktop_summary

    plan = desktop_plan.remote(2)
    items = plan["items"]
    chunks = [items[i:i + DESKTOP_JOB] for i in range(0, len(items), DESKTOP_JOB)]
    print(f"{len(items)} composed frames in {len(chunks)} jobs", flush=True)
    rows = [row for found in desktop_path_2.starmap([(None, chunk) for chunk in chunks]) for row in found]
    earlier = json.loads((CANDIDATE_OUT / "desktop-path.json").read_text(encoding="utf-8"))
    summary = {"shipped 2 cores": desktop_summary(rows),
               **{run: earlier["summary"][run] for run in ("frozen 2 cores", "retrained 2 cores")}}
    out = PROBE_OUT / "desktop-path-shipped.json"
    out.write_text(json.dumps({"note": "composed monitor frames (tools/window_corpus.compose), not real sessions; the "
                                       "frozen and retrained rows are copied from desktop-path.json (earlier app)",
                               "seed": DESKTOP_SEED, "sources": plan["sources"], "earlier_sources": earlier["sources"],
                               "summary": summary, "rows": rows}, indent=1), encoding="utf-8")
    for run, cases in summary.items():
        print(f"\n{run}")
        for case, row in cases.items():
            print(f"  {case:10} {json.dumps(row)}")
    print(f"Wrote {out}")


@app.function(image=image, cpu=1.0, memory=4096, timeout=3600, retries=1, volumes={"/recvol": volume})
def blank_guard(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The app's own blank test (page_classifier.shows_nothing, the SCARTO-vuoto guard) on each screenshot."""
    sys.path.insert(0, EDGE)
    from PIL import Image

    from page_classifier import shows_nothing

    rows = []
    for item in items:
        with Image.open(item["path"]) as source:
            rows.append({**{k: item[k] for k in ("source", "file", "label", "group")},
                         "empty": bool(shows_nothing(source.convert("RGB")))})
    return rows


@app.local_entrypoint()
def blank_guard_run() -> None:
    """Control only: how many of the screenshots ::blank scored the app's blank guard rejects."""
    items = blank_plan.remote()
    chunks = [items[i:i + BLANK_JOB] for i in range(0, len(items), BLANK_JOB)]
    rows = [row for found in blank_guard.map(chunks) for row in found]
    counts: dict[str, dict[str, int]] = defaultdict(lambda: {"frames": 0, "empty": 0})
    for row in rows:
        for name in ("all", row["source"]):
            counts[name]["frames"] += 1
            counts[name]["empty"] += int(row["empty"])
    out = PROBE_OUT / "blank-guard.json"
    out.write_text(json.dumps({"counts": counts, "empty": [row for row in rows if row["empty"]]}, indent=1),
                   encoding="utf-8")
    print(json.dumps(counts, indent=1))
    print(f"Wrote {out}")


@app.function(image=image, cpu=1.0, memory=8192, timeout=1800, volumes={"/recvol": volume})
def small_plan() -> list[dict[str, Any]]:
    """The labelled screenshots of the small control lot's random family (windows under 1400 px wide)."""
    from tools.window_shape_corpus import CONTROL_SMALL_LOT

    volume.reload()
    root = CONTROL_SMALL_LOT.root
    return [{"id": s.id, "path": f"{root}/{s.file}", "size": list(s.size), "file": s.file, "label": s.label,
             "kind": s.kind, "shape": s.shape}
            for s in read_shape_corpus(Path(root)) if s.family == RANDOM and s.label is not None]


@app.local_entrypoint()
def small_route() -> None:
    """Control only: router.route of the shipped artifact (min_reject_margin 0.10) on the small lot's random family."""
    screens = small_plan.remote()
    pages = _route(None, [(s["id"], s["path"], tuple(s["size"])) for s in screens], APP_MARGIN_MIN)
    rows = [{**s, "page": pages[s["id"]]} for s in screens]
    targets = [row for row in rows if row["label"] in PAGES]
    negatives = [row for row in rows if row["label"] not in PAGES]
    merged = {"6": "5", "7": "5", "8": "5"}

    def same(row: dict[str, Any], groups: dict[str, str]) -> bool:
        return row["page"] is not None and groups.get(row["page"], row["page"]) == groups.get(row["label"], row["label"])

    summary = {"targets": len(targets), "right_exact": sum(same(row, {}) for row in targets),
               "right_5_8_merged": sum(same(row, merged) for row in targets),
               "right_1_2_and_5_8_merged": sum(same(row, FAMILY) for row in targets),
               "targets_refused": sum(row["page"] is None for row in targets),
               "negatives": dict(Counter(row["kind"] for row in negatives)),
               "false_accepts": sum(row["page"] is not None for row in negatives),
               "home_answers": dict(Counter(str(row["page"]) for row in negatives if row["kind"] == HOME_KIND)),
               "wrong": [{k: row[k] for k in ("file", "label", "page")} for row in targets if not same(row, merged)]}
    out = PROBE_OUT / "small-lot-route.json"
    out.write_text(json.dumps({"note": "router.route, shipped artifact, min_reject_margin 0.10, 4 threads",
                               "summary": summary, "rows": rows}, indent=1), encoding="utf-8")
    print(json.dumps(summary, indent=1))
    print(f"Wrote {out}")
