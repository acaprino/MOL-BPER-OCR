"""Train and measure heads that say what a whole monitor shows. The patch head the owner chose ships in the desktop's
format (screen_head.py, ADR 0071); the rest is an experiment.

One forward of the frozen DINOv3 on the whole screen, as wide as the desktop already embeds it (ADR 0071), gives a
class token and one token per patch. Three ways to read them are compared with the shipped examples:

    esempi   the nearest examples by class token: diagnostic vote (screen_recognizer) with the new examples
    lineare  a linear head on the class token
    patch    a two-layer head on every patch: the screen shows the PEF when enough of its patches do, the page
             has the greatest summed probability on process patches, which also locate it

For desktop-multiapp the validation split determines both thresholds and candidate.
Only check reads the sealed test tokens. Measure isolates robustness examples for final evaluation.

Usage:
    python -m tools.train_screen_head embed --corpus DIR --extraneous DIR --out DIR
    python -m tools.train_screen_head fit --corpus DIR --embeddings DIR --out DIR [--control]
    python -m tools.train_screen_head measure --head FILE --lot data/desktop-multiapp --out FILE
    python -m tools.train_screen_head check --head FILE [--head FILE] --corpus DIR --embeddings DIR --split NAME \
        --out FILE
"""

from __future__ import annotations

import argparse
import binascii
import hashlib
import json
import multiprocessing
import sys
import time
from collections.abc import Mapping, Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src" / "edge-agent"), str(ROOT / "src")]
from screen_head import Classifier, ScreenHead, _pack, _unpack, read_head, write_head  # noqa: E402
from screen_recognizer import ARTIFACT_NAME, Identity, ScreenReferences, read_references  # noqa: E402

from tools.desktop_scenes import patch_labels  # noqa: E402
from tools.screen_head_corpus import (  # noqa: E402
    APPLICATION, CLASSES, EXTRANEOUS, OTHER_PEF, PAGE_KEY, SPLITS, STEP_PAGE, Row, read_rows, render, scale_of,
    scene_of,
)

# ============================================================
# Constants
# ============================================================

HEAD_NAME = "screen-head-{}.json"  # one per trained candidate
CANDIDATES = ("esempi", "lineare", "patch")  # from the simplest: an even choice goes to the first
PATCHES_PER_PAGE_SCREEN = 128  # of a training screen that shows a page, half of them on the page
PATCHES_PER_EXTRANEOUS_SCREEN = 256
PATCH_HIDDEN = 512  # a line over the patch tokens took whole programs for the PEF on the validation split
FALSE_ACCEPT_COST = 10.0  # an extraneous screen accepted weighs as many refused PEF screens
WIDTH_BUCKETS = (1100, 1600, 2200)
LOT_PEF = "pef"  # how a lot's manifest names the application (data/desktop-multiapp)


# ============================================================
# Reading the tokens
# ============================================================

@dataclass(frozen=True)
class ScreenAnswer:
    identity: Identity  # application and page; neither for a program outside the process
    score: float  # what the threshold was compared with
    box: tuple[float, float, float, float] | None  # where the page is, as fractions of the screen


def identity_of(label: str) -> Identity:
    """What a class of CLASSES names, with the page key the desktop ships (screen_head.py reads the same)."""
    if label == EXTRANEOUS:
        return None, None
    return APPLICATION, None if label == OTHER_PEF else PAGE_KEY[label]


IDENTITIES = tuple(identity_of(label) for label in CLASSES)


def patch_head(classifier: Classifier, min_share: float) -> ScreenHead:
    """The patch head over CLASSES, as the desktop reads it."""
    return ScreenHead(classifier, IDENTITIES, min_share)


def answer_of(head: ScreenHead, patches: np.ndarray, grid: tuple[int, int]) -> ScreenAnswer:
    reading = head.read(patches, grid)
    return ScreenAnswer((reading.identity.application, reading.identity.page), reading.share, reading.box)


@dataclass(frozen=True)
class ClassHead:
    """The head on the class token: a class of CLASSES for the whole screen, and how sure a PEF screen must be."""

    classifier: Classifier
    threshold: float

    def decide(self, token: np.ndarray) -> ScreenAnswer:
        probabilities = self.classifier.probabilities(token)
        sure = float(1.0 - probabilities[0])
        if sure < self.threshold:
            return ScreenAnswer((None, None), sure, None)
        return ScreenAnswer(identity_of(CLASSES[1 + int(probabilities[1:].argmax())]), sure, None)


def save_head(
    path: Path, head: ScreenHead | ClassHead, geometry: Mapping[str, Any], provenance: Mapping[str, Any],
) -> None:
    """A patch head in the desktop's format (screen_head.py); a class head, which never ships, in this tool's."""
    if isinstance(head, ScreenHead):
        write_head(path, head, geometry, provenance)
        return
    classifier = head.classifier
    path.write_text(json.dumps({
        "geometry": dict(geometry), "classes": list(CLASSES), "reads": "class", "threshold": head.threshold,
        "scale": classifier.scale, "centre": _pack(classifier.centre),
        "layers": [{"weight": _pack(weight), "bias": _pack(bias)} for weight, bias in classifier.layers],
        "provenance": dict(provenance),
    }), encoding="utf-8")


def load_head(path: Path, geometry: Mapping[str, Any]) -> ScreenHead | ClassHead:
    """Read either head, refusing one of another geometry or of other classes, and a damaged one."""
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("reads") != "class":
        head = read_head(path, geometry)
        if head.identities != IDENTITIES:
            raise ValueError(f"{path}: a head of other classes")
        return head
    if data["geometry"] != dict(geometry) or tuple(data["classes"]) != CLASSES:
        raise ValueError(f"{path}: trained for another geometry or other classes")
    try:
        centre = _unpack(data["centre"])
        layers = tuple((_unpack(layer["weight"]), _unpack(layer["bias"])) for layer in data["layers"])
        width = centre.shape[0]
        for weight, bias in layers:
            if weight.ndim != 2 or weight.shape[1] != width or bias.shape != (weight.shape[0],):
                raise ValueError("layers that do not follow one another")
            width = weight.shape[0]
        if not layers or width != len(CLASSES):
            raise ValueError("no output per class")
        return ClassHead(Classifier(centre, float(data["scale"]), layers), float(data["threshold"]))
    except (KeyError, TypeError, ValueError, binascii.Error) as error:
        raise ValueError(f"{path}: damaged head ({error})") from error


# ============================================================
# Thresholds, scores and the choice
# ============================================================

def tune_threshold(pef: Sequence[float], extraneous: Sequence[float]) -> float:
    """The threshold with the least cost on these scores, in the middle of the widest gap among the best.

    The cost is the share of PEF screens refused plus FALSE_ACCEPT_COST times the share of extraneous accepted.
    """
    values = np.unique(np.concatenate([np.asarray(pef, dtype=np.float64), np.asarray(extraneous, dtype=np.float64)]))
    if len(values) < 2:
        raise ValueError("A threshold needs at least two different scores")
    best: tuple[float, float, float] | None = None
    for low, high in zip(values[:-1], values[1:], strict=True):
        threshold = float((low + high) / 2)
        cost = float(np.mean(np.asarray(pef) < threshold)
                     + FALSE_ACCEPT_COST * np.mean(np.asarray(extraneous) >= threshold))
        candidate = (cost, -float(high - low), threshold)
        if best is None or candidate < best:
            best = candidate
    assert best is not None
    return best[2]


def score(answers: Sequence[Identity], truths: Sequence[Identity]) -> dict[str, int]:
    """Counts of one candidate on one split: extraneous screens accepted and PEF screens named."""
    counts = {"estranei": 0, "estranei_accettati": 0, "pef": 0, "pef_riconosciute": 0, "identita_giusta": 0,
              "pagina_sbagliata": 0}
    for answer, truth in zip(answers, truths, strict=True):
        if truth[0] is None:
            counts["estranei"] += 1
            counts["estranei_accettati"] += answer[0] is not None
            continue
        counts["pef"] += 1
        counts["pef_riconosciute"] += answer[0] == truth[0]
        counts["identita_giusta"] += answer == truth
        counts["pagina_sbagliata"] += answer[0] == truth[0] and answer != truth
    return counts


def choose(results: Mapping[str, Mapping[str, int]]) -> str:
    """The candidate to keep: fewest extraneous screens accepted, then most PEF named right, then the simplest."""
    return min((name for name in CANDIDATES if name in results),
               key=lambda name: (results[name]["estranei_accettati"], -results[name]["identita_giusta"],
                                 CANDIDATES.index(name)))


def bucket_of(row: Mapping[str, Any]) -> list[str]:
    """The columns of a report a PEF example counts in: display scale, the control size, window state and width."""
    scale = f"scala {round(scale_of(row) * 100)}%"
    if row["reference"]:
        return [scale, "riferimento 1912x1012" if scale_of(row) == 1.0 else f"riferimento 1920x1080 {scale}"]
    return [scale, *_window_columns(row)]


def _window_columns(row: Mapping[str, Any]) -> list[str]:
    scene = scene_of(row)
    width = scene.content_size[0]
    edges = [edge for edge in WIDTH_BUCKETS if width >= edge]
    low = edges[-1] if edges else 0
    high = WIDTH_BUCKETS[len(edges)] if len(edges) < len(WIDTH_BUCKETS) else None
    return [f"finestra {scene.state}", f"larghezza {low}-{high}" if high else f"larghezza {low}+"]


def breakdown(rows: Sequence[Mapping[str, Any]], answers: Sequence[Identity]) -> dict[str, str]:
    """Per column, PEF screens named right over PEF screens."""
    totals: dict[str, list[int]] = {}
    for row, answer in zip(rows, answers, strict=True):
        if row["label"] == EXTRANEOUS:
            continue
        for column in [*bucket_of(row), f"pagina {row['label']}"]:
            cell = totals.setdefault(column, [0, 0])
            cell[0] += answer == identity_of(row["label"])
            cell[1] += 1
    return {column: f"{right}/{total}" for column, (right, total) in sorted(totals.items())}


def overlap(found: tuple[float, float, float, float], truth: tuple[float, float, float, float]) -> float:
    """Intersection over union of two rectangles."""
    width = max(0.0, min(found[2], truth[2]) - max(found[0], truth[0]))
    height = max(0.0, min(found[3], truth[3]) - max(found[1], truth[1]))
    union = ((found[2] - found[0]) * (found[3] - found[1]) + (truth[2] - truth[0]) * (truth[3] - truth[1])
             - width * height)
    return width * height / union if union > 0 else 0.0


# ============================================================
# Embedding
# ============================================================

def screen_picture(image: Image.Image) -> Image.Image:
    """The screen resized as DINOv3PageClassifier.embed_screen does, which `tokens` checks."""
    from dinov3_router import PATCH_SIZE, SCREEN_MAX_HEIGHT, SCREEN_WIDTH

    height = round(image.height * SCREEN_WIDTH / image.width / PATCH_SIZE) * PATCH_SIZE
    height = min(max(height, PATCH_SIZE), SCREEN_MAX_HEIGHT)
    return image.convert("RGB").resize((SCREEN_WIDTH, height), Image.Resampling.BICUBIC)


class Embedder:
    """The desktop's own frozen backbone, read for every token of a whole screen."""

    def __init__(self) -> None:
        import app_paths
        from dinov3_router import DINOv3PageClassifier, screen_geometry

        self.classifier = DINOv3PageClassifier(app_paths.templates_dir())
        if self.classifier.model is None:
            raise RuntimeError("The DINOv3 backbone did not load: prepare models/dinov3 (tools/bundle_dinov3.py)")
        self.geometry = screen_geometry()
        self._checked = False

    def tokens(self, picture: Image.Image) -> tuple[np.ndarray, np.ndarray, tuple[int, int]]:
        """Class token, patch tokens and their (rows, columns) for a picture `screen_picture` made."""
        classifier = self.classifier
        torch = classifier._torch  # the classifier's own transform: the same pixels reach the backbone
        with torch.inference_mode():
            output = classifier.model.forward_features(classifier._screen_transform(picture).unsqueeze(0))[0]
        prefix = classifier.model.num_prefix_tokens
        class_token, patches = output[0].numpy(), output[prefix:].numpy()
        if not self._checked:  # once: this reading and the desktop's embed_screen are the same embedding
            if not np.allclose(class_token, classifier.embed_screen(picture), atol=1e-4):
                raise RuntimeError("The class token differs from DINOv3PageClassifier.embed_screen")
            self._checked = True
        return class_token, patches, (picture.height // classifier.patch_size, picture.width // classifier.patch_size)


def example_labels(row: Row, size: tuple[int, int], box: tuple[int, int, int, int] | None,
                   width: int) -> np.ndarray:
    """An opaque foreground application is never part of the underlying PEF region."""
    labels = patch_labels(size, box, CLASSES.index(row["label"]), width)
    for cover in row.get("occlusions", ()):
        labels[patch_labels(size, tuple(cover), 1, width) != 0] = 0
    return labels


def _prepare(job: tuple[Row, str, str]) -> tuple[np.ndarray, np.ndarray]:
    """In a worker: an example's picture as the backbone takes it, and the class of each of its patches."""
    row, captures, extraneous = job
    image, box = render(row, Path(captures), Path(extraneous))
    picture = screen_picture(image)
    return np.asarray(picture), example_labels(row, image.size, box, picture.width)


def embed(rows: Sequence[Row], captures: Path, extraneous: Path, out: Path, workers: int) -> None:
    """Write, per split, the tokens and patch classes of its examples to <out>/<split>.npz."""
    out.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(workers, mp_context=multiprocessing.get_context("spawn")) as pool:
        embedder = Embedder()
        for split in dict.fromkeys(row["split"] for row in rows):
            target = out / f"{split}.npz"
            chosen = [row for row in rows if row["split"] == split]
            if target.exists() or not chosen:
                continue
            class_tokens, patches, labels, grids = [], [], [], []
            started = time.monotonic()
            jobs = [(row, str(captures), str(extraneous)) for row in chosen]
            for index, (pixels, classes) in enumerate(pool.map(_prepare, jobs, chunksize=4)):
                class_token, tokens, grid = embedder.tokens(Image.fromarray(pixels))
                if classes.shape != grid:
                    raise RuntimeError(f"{chosen[index]['id']}: {classes.shape} patch classes for a {grid} grid")
                class_tokens.append(class_token)
                patches.append(tokens.astype(np.float16))
                labels.append(classes.reshape(-1).astype(np.int8))
                grids.append(grid)
                if index % 200 == 199:
                    print(f"{split}: {index + 1}/{len(chosen)} in {time.monotonic() - started:.0f} s", flush=True)
            np.savez(target, ids=np.array([row["id"] for row in chosen]), cls=np.stack(class_tokens),
                     patches=np.concatenate(patches), labels=np.concatenate(labels),
                     offsets=np.cumsum([0, *(len(item) for item in labels)]), grids=np.array(grids))


@dataclass(frozen=True)
class Tokens:
    """The embedded examples of one split, in the order of their rows."""

    rows: list[Row]
    cls: np.ndarray
    patches: np.ndarray
    labels: np.ndarray
    offsets: np.ndarray
    grids: np.ndarray

    def of(self, index: int) -> tuple[np.ndarray, tuple[int, int]]:
        grid = (int(self.grids[index][0]), int(self.grids[index][1]))
        return self.patches[self.offsets[index]:self.offsets[index + 1]].astype(np.float32), grid

    @property
    def truths(self) -> list[Identity]:
        return [identity_of(row["label"]) for row in self.rows]


def read_tokens(path: Path, rows: Sequence[Row]) -> Tokens:
    by_id = {row["id"]: row for row in rows}
    with np.load(path) as data:
        return Tokens([by_id[str(name)] for name in data["ids"]], data["cls"], data["patches"], data["labels"],
                      data["offsets"], data["grids"])


# ============================================================
# Training
# ============================================================

def fit_classifier(
    features: np.ndarray, labels: np.ndarray, *, epochs: int, hidden: int = 0, seed: int = 0,
) -> Classifier:
    """A class-weighted classifier over CLASSES trained on the CPU: linear, or with one hidden layer."""
    import torch

    torch.manual_seed(seed)
    centre = features.mean(axis=0, dtype=np.float64).astype(np.float32)
    scale = float(np.sqrt(np.mean((features[:: max(1, len(features) // 50_000)] - centre) ** 2, dtype=np.float64)))
    inputs = torch.from_numpy(((features - centre) / scale).astype(np.float32))
    targets = torch.from_numpy(labels.astype(np.int64))
    counts = torch.bincount(targets, minlength=len(CLASSES)).clamp(min=1).float()
    weights = (len(targets) / (len(CLASSES) * counts)).clamp(max=2.0)
    sizes = [features.shape[1], *([hidden] if hidden else []), len(CLASSES)]
    linears = [torch.nn.Linear(inputs_, outputs) for inputs_, outputs in zip(sizes[:-1], sizes[1:], strict=True)]
    modules: list[Any] = []
    for linear in linears:
        modules += [linear, torch.nn.ReLU()]
    network = torch.nn.Sequential(*modules[:-1])
    optimizer = torch.optim.AdamW(network.parameters(), lr=1e-3, weight_decay=1e-4)
    steps = epochs * (len(inputs) // 2048 + 1)
    schedule = torch.optim.lr_scheduler.OneCycleLR(optimizer, max_lr=3e-3, total_steps=steps)
    generator = torch.Generator().manual_seed(seed)
    for _ in range(epochs):
        for batch in torch.randperm(len(inputs), generator=generator).split(2048):
            optimizer.zero_grad()
            torch.nn.functional.cross_entropy(network(inputs[batch]), targets[batch], weight=weights).backward()
            optimizer.step()
            schedule.step()
    return Classifier(centre, scale, tuple(
        (linear.weight.detach().numpy().copy(), linear.bias.detach().numpy().copy()) for linear in linears))


def balanced_indices(labels: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """The desktop corpus samples at most twice the rarest class, without replacement, before class weighting."""
    groups = [np.flatnonzero(labels == label) for label in range(len(CLASSES))]
    cap = 2 * min(map(len, groups))
    if not cap:
        raise ValueError("Il training desktop richiede tutte le classi")
    return np.sort(np.concatenate([g if len(g) <= cap else rng.choice(g, cap, replace=False) for g in groups]))


def training_patches(tokens: Tokens, seed: int = 0) -> tuple[np.ndarray, np.ndarray]:
    """Patches of every screen: of one that shows a page half on the page, of an extraneous one more of them."""
    rng = np.random.default_rng(seed)
    chosen: list[np.ndarray] = []
    for index in range(len(tokens.rows)):
        labels = tokens.labels[tokens.offsets[index]:tokens.offsets[index + 1]]
        on_page, off_page = np.flatnonzero(labels > 0), np.flatnonzero(labels == 0)
        half = PATCHES_PER_PAGE_SCREEN // 2 if len(on_page) else 0
        picked = [rng.choice(on_page, min(half, len(on_page)), replace=False)] if half else []
        rest = half or PATCHES_PER_EXTRANEOUS_SCREEN
        picked.append(rng.choice(off_page, min(rest, len(off_page)), replace=False))
        chosen.append(np.concatenate(picked) + tokens.offsets[index])
    indices = np.sort(np.concatenate(chosen))
    if all(row.get("corpus") == "desktop-multiapp" for row in tokens.rows):
        indices = indices[balanced_indices(tokens.labels[indices], rng)]
    return tokens.patches[indices].astype(np.float32), tokens.labels[indices].astype(np.int64)


def shipped_answers(tokens: Tokens) -> list[ScreenAnswer]:
    """What the shipped examples (ADR 0071) answer, with their pages named as CLASSES names them."""
    import app_paths
    from dinov3_router import screen_geometry

    references = read_references(app_paths.templates_dir() / ARTIFACT_NAME, screen_geometry())
    answers: list[ScreenAnswer] = []
    for token in tokens.cls:
        shown = references.match(token).identity
        if shown.page is None:
            answers.append(ScreenAnswer((shown.application, None), 0.0, None))
        else:  # a step of a family is named by the family's first step, as the heads name it
            answers.append(ScreenAnswer(identity_of(STEP_PAGE[int(shown.page.split()[-1])]), 0.0, None))
    return answers


def candidates_answers(
    train: Tokens, validation: Tokens, target: Tokens, geometry: Mapping[str, Any],
) -> tuple[dict[str, list[ScreenAnswer]], dict[str, ScreenHead | ClassHead]]:
    """Fit the three candidates on train, set their thresholds on validation and answer the target split."""
    train_labels = np.array([CLASSES.index(row["label"]) for row in train.rows])
    extraneous = np.array([row["label"] == EXTRANEOUS for row in validation.rows])
    references = ScreenReferences(train.cls, [identity_of(row["label"]) for row in train.rows], geometry)
    nearest = [references.match(token).identity for token in target.cls]
    answers = {"esempi": [ScreenAnswer((shown.application, shown.page), 0.0, None) for shown in nearest]}

    on_class = fit_classifier(train.cls, train_labels, epochs=300)
    scores = np.array([ClassHead(on_class, 0.0).decide(token).score for token in validation.cls])
    class_head = ClassHead(on_class, tune_threshold(scores[~extraneous], scores[extraneous]))
    answers["lineare"] = [class_head.decide(token) for token in target.cls]

    on_patches = fit_classifier(*training_patches(train), epochs=12, hidden=PATCH_HIDDEN)
    open_head = patch_head(on_patches, 0.0)
    shares = np.array([answer_of(open_head, *validation.of(index)).score for index in range(len(validation.rows))])
    head = patch_head(on_patches, tune_threshold(shares[~extraneous], shares[extraneous]))
    answers["patch"] = [answer_of(head, *target.of(index)) for index in range(len(target.rows))]
    return answers, {"lineare": class_head, "patch": head}


def report(tokens: Tokens, answers: Mapping[str, Sequence[ScreenAnswer]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for name, given in answers.items():
        identities = [answer.identity for answer in given]
        result[name] = {**score(identities, tokens.truths), "per_colonna": breakdown(tokens.rows, identities)}
        overlaps = [overlap(answer.box, _truth_box(row)) for row, answer in zip(tokens.rows, given, strict=True)
                    if answer.box is not None and row["practice"]]
        if overlaps:
            result[name]["riquadro_iou_mediano"] = round(float(np.median(overlaps)), 3)
            result[name]["riquadro_iou_sotto_0.8"] = int(np.sum(np.array(overlaps) < 0.8))
    return result


def _truth_box(row: Mapping[str, Any]) -> tuple[float, float, float, float]:
    scene = scene_of(row)
    width, height = scene.monitor
    left, top, right, bottom = scene.content
    return left / width, top / height, right / width, bottom / height


def corpus_rows(corpus: Path) -> list[Row]:
    """Fail closed on stale projections or mixed sources in the desktop corpus."""
    path = corpus / "examples.jsonl"
    rows = read_rows(path)
    if corpus.name == "desktop-multiapp" or any(r.get("corpus") == "desktop-multiapp" for r in rows):
        hashes = json.loads((corpus / "rapporto.json").read_text(encoding="utf-8"))["hash_archivi"]
        for file in (path, corpus / "manifest.jsonl"):
            if hashlib.sha256(file.read_bytes()).hexdigest() != hashes["data/desktop-multiapp/" + file.name]:
                raise ValueError(f"{file}: impronta diversa dal rapporto")
        if not rows or any(r.get("corpus") != "desktop-multiapp" or r["split"] not in SPLITS for r in rows):
            raise ValueError("Origine o split non ammesso")
    return rows


def robustness_entries(lot: Path):
    with (lot / "manifest.jsonl").open(encoding="utf-8") as file:
        for line in file:
            entry = json.loads(line)
            if lot.name == "desktop-multiapp" or "ammesso_trainer" in entry:
                if entry.get("uso") != "test_robustezza" or entry.get("split") != "robustezza" or entry.get("ammesso_trainer") is not False:
                    continue
            yield entry


def fit(corpus: Path, embeddings: Path, out: Path, control: bool) -> None:
    """Fit on train, tune on validation, report validation or (with `control`) the control split and the choice."""
    from dinov3_router import screen_geometry

    rows = corpus_rows(corpus)
    desktop = any(r.get("corpus") == "desktop-multiapp" for r in rows)
    if desktop and control:
        raise ValueError("Il controllo desktop è sigillato. Usare check solo sul candidato fissato.")
    train, validation = (read_tokens(embeddings / f"{split}.npz", rows) for split in SPLITS[:2])
    if desktop:
        for split, tokens in zip(SPLITS[:2], (train, validation)):
            if [r["id"] for r in tokens.rows] != [r["id"] for r in rows if r["split"] == split]:
                raise ValueError(f"{split}: token non allineati allo split desktop")
    target = read_tokens(embeddings / f"{SPLITS[2]}.npz", rows) if control else validation
    answers, heads = candidates_answers(train, validation, target, screen_geometry())
    result: dict[str, Any] = {
        "split": SPLITS[2] if control else SPLITS[1],
        "soglie": {"lineare": heads["lineare"].threshold, "patch": heads["patch"].min_share},
        "candidati": report(target, answers),
        "distribuito": report(target, {"esempi": shipped_answers(target)})["esempi"],
    }
    out.mkdir(parents=True, exist_ok=True)
    if control or desktop:
        result["scelto"] = choose(result["candidati"])
        digest = hashlib.sha256((corpus / "examples.jsonl").read_bytes()).hexdigest()
        for name, head in heads.items():
            save_head(out / HEAD_NAME.format(name), head, screen_geometry(), {
                "examples_sha256": digest, "train": len(train.rows), "validation": len(validation.rows)})
    name = "controllo.json" if control else "validazione.json"
    (out / name).write_text(json.dumps(result, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(result, indent=1, ensure_ascii=False))


def check(head_paths: Sequence[Path], corpus: Path, embeddings: Path, split: str, out: Path) -> None:
    """Answer one embedded set with saved heads and with the shipped examples; nothing is fitted or tuned."""
    from dinov3_router import screen_geometry

    rows = corpus_rows(corpus)
    tokens = read_tokens(embeddings / f"{split}.npz", rows)
    if rows and rows[0].get("corpus") == "desktop-multiapp":
        if tokens.rows != [r for r in rows if r["split"] == split] or not tokens.rows:
            raise ValueError(f"{split}: token non allineati allo split richiesto")
    answers: dict[str, list[ScreenAnswer]] = {}
    for path in head_paths:
        head = load_head(path, screen_geometry())
        if isinstance(head, ScreenHead):
            answers[path.stem] = [answer_of(head, *tokens.of(index)) for index in range(len(tokens.rows))]
        else:
            answers[path.stem] = [head.decide(token) for token in tokens.cls]
    result = {"split": split, "teste": report(tokens, answers),
              "distribuito": report(tokens, {"esempi": shipped_answers(tokens)})["esempi"]}
    out.write_text(json.dumps(result, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(result, indent=1, ensure_ascii=False))


# ============================================================
# A lot read as the desktop would
# ============================================================

def measure(head_path: Path, lot: Path, out: Path) -> None:
    """Answer every picture of a lot from its pixels alone, then set the answers beside the lot's labels."""
    embedder = Embedder()
    head = load_head(head_path, embedder.geometry)
    answers: list[Identity] = []
    truths: list[Identity] = []
    states: list[str] = []
    with out.open("w", encoding="utf-8") as stream:
        for entry in robustness_entries(lot):
            with Image.open(lot / entry["file"]) as picture:
                started = time.perf_counter()
                token, patches, grid = embedder.tokens(screen_picture(picture))
                answer = answer_of(head, patches, grid) if isinstance(head, ScreenHead) else head.decide(token)
                seconds = time.perf_counter() - started
            answers.append(answer.identity)
            truths.append(identity_of(entry["pagina"]) if entry["applicativo"] == LOT_PEF else (None, None))
            states.append(entry["window_state"])
            stream.write(json.dumps({
                "file": entry["file"], "application": answer.identity[0], "page": answer.identity[1],
                "score": round(answer.score, 4), "box": answer.box, "seconds": round(seconds, 3),
                "label": {key: entry.get(key) for key in ("id", "modalita", "applicativo", "pagina", "container",
                                                          "window_state", "viewport_box", "dimensione")},
            }) + "\n")
    summary: dict[str, Any] = {"tutti": score(answers, truths)}
    for state in sorted(set(states)):
        chosen = [index for index, value in enumerate(states) if value == state]
        summary[state] = score([answers[index] for index in chosen], [truths[index] for index in chosen])
    print(json.dumps(summary, indent=1))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    embedding = commands.add_parser("embed")
    embedding.add_argument("--corpus", type=Path, required=True, help="examples.jsonl and captures/")
    embedding.add_argument("--extraneous", type=Path, required=True)
    embedding.add_argument("--include-test", action="store_true", help="also embed the sealed desktop control for final check")
    embedding.add_argument("--out", type=Path, required=True)
    embedding.add_argument("--workers", type=int, default=3)
    fitting = commands.add_parser("fit")
    fitting.add_argument("--corpus", type=Path, required=True)
    fitting.add_argument("--embeddings", type=Path, required=True)
    fitting.add_argument("--out", type=Path, required=True)
    fitting.add_argument("--control", action="store_true", help="read the control split and choose; once")
    measuring = commands.add_parser("measure")
    measuring.add_argument("--head", type=Path, required=True)
    measuring.add_argument("--lot", type=Path, required=True)
    measuring.add_argument("--out", type=Path, required=True)
    checking = commands.add_parser("check")
    checking.add_argument("--head", type=Path, action="append", required=True)
    checking.add_argument("--corpus", type=Path, required=True)
    checking.add_argument("--embeddings", type=Path, required=True)
    checking.add_argument("--split", required=True)
    checking.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "check":
        check(args.head, args.corpus, args.embeddings, args.split, args.out)
    elif args.command == "embed":
        rows = corpus_rows(args.corpus)
        if not args.include_test:
            rows = [r for r in rows if r.get("corpus") != "desktop-multiapp" or r["split"] != SPLITS[2]]
        embed(rows, args.corpus / "captures", args.extraneous, args.out, args.workers)
    elif args.command == "fit":
        fit(args.corpus, args.embeddings, args.out, args.control)
    else:
        measure(args.head, args.lot, args.out)


if __name__ == "__main__":
    main()
