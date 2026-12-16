"""Offline DINOv3 routing with a calibrated linear head and spatial references."""

from __future__ import annotations

import hashlib
import json
import logging
import math
from pathlib import Path
from typing import Any

from PIL import Image

import app_paths
from page_classifier import (
    PATCH_GRID_SIDE,
    BPERPagePrototypeClassifier,
    Classification,
    _decode_patch_grids,
    _shows_pef_table_sections,
    shows_nothing,
)
from screen_head import ARTIFACT_NAME as SCREEN_HEAD_NAME
from screen_head import ScreenHead, ScreenReading, read_head
from screen_recognizer import ARTIFACT_NAME as SCREEN_ARTIFACT_NAME
from screen_recognizer import ScreenMatch, ScreenReferences, read_references

logger = logging.getLogger(__name__)

BACKBONE = "vit_small_patch16_dinov3.lvd1689m"
BACKBONE_REVISION = "3bf4720a82ec2066db88137180ff1f83a675cef0"
WEIGHTS_NAME = "model.safetensors"
WEIGHTS_SHA256 = "2a1ec16ae28ffa07bc0ead0241ee7df9fc26451fe6f9f839b7b3afa0a906b040"
LICENSE_NAME = "LICENSE.md"
ARTIFACT_NAME = "dinov3-router.json"
PAGE_LABELS = tuple(f"screen {step}" for step in range(1, 10))
OUTSIDE_PROCESS = "SCARTO-fuori-processo"
EMPTY_FRAME = "SCARTO-vuoto"  # the capture pauses on it, as on another application
SIDES = (224, 448)  # input sides of the trained heads; the artifact names its own
# The emulator-native training corpora (ADR 0044, 0049): no head is trained on video frames or historical screenshots.
DATASETS = (
    {"source": "bper-emulator-native-hd", "version": 1},
    {"source": "bper-emulator-window-shapes-train", "version": 1},
)
PATCH_SIZE = 16
DIMENSION = 384
SCREEN_WIDTH = 512  # a whole screen is embedded this wide at its own aspect (ADR 0067)
SCREEN_MAX_HEIGHT = 2048  # a very tall strip is no screen; bounds the cost of one embedding


def screen_geometry() -> dict[str, Any]:
    """What an example and a live screen must share to be compared."""
    return {"backbone": f"timm/{BACKBONE}", "backbone_revision": BACKBONE_REVISION, "width": SCREEN_WIDTH}


def verify_weights(directory: Path) -> Path:
    """Resolve the pinned checkpoint locally and reject partial or mismatched copies."""
    path = directory / WEIGHTS_NAME
    try:
        with path.open("rb") as stream:
            actual = hashlib.file_digest(stream, "sha256").hexdigest()
    except OSError as exc:
        raise ValueError(f"Pesi DINOv3 non disponibili in {path}.") from exc
    if actual != WEIGHTS_SHA256:
        raise ValueError(f"Pesi DINOv3 non validi in {path}: checksum SHA-256 diverso.")
    return path


def read_router_artifact(path: Path) -> dict[str, Any]:
    """Check that the head, labels and patch grids match the promoted backbone."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        grids = data["patch_grids"]
        labels = [str(step) for step in range(1, 10)] + ["altro-bper"]
        if (
            data["backbone"] != f"timm/{BACKBONE}"
            or data["backbone_revision"] != BACKBONE_REVISION
            or type(data["side"]) is not int
            or data["side"] not in SIDES
            or data["dataset"] not in DATASETS
            or data["labels"] != labels
            or grids["side"] != PATCH_GRID_SIDE
            or grids["grid"] != PATCH_GRID_SIDE // PATCH_SIZE
            or grids["emb_dim"] != DIMENSION
            or set(grids["pages"]) != set(PAGE_LABELS)
        ):
            raise ValueError("backbone, classi o geometria incompatibili")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise ValueError(f"Head o riferimenti DINOv3 non validi in {path}: {exc}") from exc
    return data


def _read_screen_references(path: Path) -> ScreenReferences | None:
    """The shipped examples of whole screens. They are optional: without them, or with a damaged file, the router
    works as before and only the whole-screen answer is missing, which the log says."""
    if not path.is_file():
        return None
    try:
        return read_references(path, screen_geometry())
    except ValueError as exc:
        logger.warning("Whole-screen recognition disabled: %s", exc)
        return None


def _read_screen_head(path: Path) -> ScreenHead | None:
    """The shipped head over the whole screen's patches (ADR 0070): optional and observed only, like the examples."""
    if not path.is_file():
        return None
    try:
        head = read_head(path, screen_geometry())
        if head.classifier.centre.shape != (DIMENSION,):
            raise ValueError(f"it reads tokens {head.classifier.centre.shape[0]} wide, the backbone gives {DIMENSION}")
        return head
    except ValueError as exc:
        logger.warning("Screen head disabled: %s", exc)
        return None


class DINOv3PageClassifier(BPERPagePrototypeClassifier):
    """Use one local ViT-S/16 for page routing, locating and identifying clipped windows."""

    patch_size = PATCH_SIZE
    localize_sweep_width = 1120

    def __init__(self, templates_dir: Path, *, min_reject_margin: float = 0.0) -> None:
        self._side: int = SIDES[0]  # the artifact's own, read while the base class loads it
        self._screen_references: ScreenReferences | None = None
        self._screen_head: ScreenHead | None = None
        super().__init__(
            templates_dir,
            cache_path=templates_dir / ARTIFACT_NAME,
            similarity_threshold=0.35,
            min_reject_margin=min_reject_margin,
        )
        if not self._disabled:
            self._screen_references = _read_screen_references(templates_dir / SCREEN_ARTIFACT_NAME)
            self._screen_head = _read_screen_head(templates_dir / SCREEN_HEAD_NAME)

    def _read_shipped_prototypes(self) -> dict[str, Any]:
        data = read_router_artifact(self.cache_path)
        self._side = data["side"]
        return data

    def _init_feature_extractor_and_transform(self) -> None:
        import timm

        weights = verify_weights(app_paths.models_dir() / "dinov3")
        self.model = timm.create_model(
            BACKBONE, pretrained=False, checkpoint_path=str(weights), dynamic_img_size=True,
        ).to(self.device).eval()
        self.embedding_dim = self.model.num_features
        cfg = self.model.pretrained_cfg
        transforms = self._T
        self.transform = transforms.Compose([
            transforms.Resize((self._side, self._side), interpolation=transforms.InterpolationMode.BICUBIC),
            transforms.ToTensor(),
            transforms.Normalize(cfg["mean"], cfg["std"]),
        ])
        self._screen_transform = transforms.Compose([
            transforms.ToTensor(), transforms.Normalize(cfg["mean"], cfg["std"]),
        ])

    def _load_prototypes_from_cache(self, data: dict[str, Any]) -> None:
        torch = self._torch
        tensor = torch.as_tensor
        self._centre = tensor(data["centre"], dtype=torch.float32)
        self._head_weight = tensor(data["weight"], dtype=torch.float32)
        self._head_bias = tensor(data["bias"], dtype=torch.float32)
        self._patch_detector = tensor(data["patch_detector"], dtype=torch.float32)
        self._threshold = max(float(data["thresholds"]["linear"]), self.min_reject_margin)
        if not math.isfinite(self._threshold):
            raise ValueError(f"Soglia DINOv3 non valida in {self.cache_path}.")
        for value, shape in (
            (self._centre, (DIMENSION,)),
            (self._head_weight, (len(PAGE_LABELS) + 1, DIMENSION)),
            (self._head_bias, (len(PAGE_LABELS) + 1,)),
            (self._patch_detector, (DIMENSION,)),
        ):
            if value.shape != shape or not torch.isfinite(value).all():
                raise ValueError(f"Parametri DINOv3 non validi in {self.cache_path}.")
        self._patch_grid_labels, self._patch_basis, self._patch_grids = _decode_patch_grids(data["patch_grids"], torch)

    def _class_token(self, tensor: Any) -> Any:
        return self.model.forward_features(tensor)[:, 0]

    def _patch_tokens(self, tensor: Any) -> Any:
        return self.model.forward_features(tensor)[0, self.model.num_prefix_tokens:].cpu()

    def _screen_tensor(self, image: Image.Image) -> Any:
        """The whole image SCREEN_WIDTH wide, at its own aspect and in whole patches, as the backbone takes it."""
        height = round(image.height * SCREEN_WIDTH / image.width / PATCH_SIZE) * PATCH_SIZE
        height = min(max(height, PATCH_SIZE), SCREEN_MAX_HEIGHT)
        resized = image.convert("RGB").resize((SCREEN_WIDTH, height), Image.Resampling.BICUBIC)
        return self._screen_transform(resized).unsqueeze(0).to(self.device)

    def embed_screen(self, image: Image.Image) -> Any | None:
        """Class token of the whole image in one forward."""
        if self._disabled or self.model is None:
            return None
        with self._torch.inference_mode():
            return self._class_token(self._screen_tensor(image))[0].cpu().numpy()

    def recognize_screen(self, image: Image.Image) -> ScreenMatch | None:
        """The application and page the whole screen shows, by its nearest examples; None without examples."""
        if self._screen_references is None or shows_nothing(image):
            return None
        embedding = self.embed_screen(image)
        return None if embedding is None else self._screen_references.match(embedding)

    def reads_screen_head(self) -> bool | None:
        """Whether the trained head reads the screens (ADR 0071): False when the shipped head is missing or damaged,
        None when the router itself is disabled."""
        return None if self._disabled else self._screen_head is not None

    def observe_screen(self, image: Image.Image) -> tuple[ScreenMatch | None, ScreenReading | None]:
        """What the whole screen shows by its nearest examples (ADR 0067) and by the trained head (ADR 0070), both
        from one forward; each None when it is not shipped, both None for a screen that shows nothing."""
        references, head = self._screen_references, self._screen_head
        if (self._disabled or self.model is None or (references is None and head is None)
                or shows_nothing(image)):
            return None, None
        tensor = self._screen_tensor(image)
        with self._torch.inference_mode():
            tokens = self.model.forward_features(tensor)[0].cpu().numpy()
        match = None if references is None else references.match(tokens[0])
        grid = (tensor.shape[2] // PATCH_SIZE, tensor.shape[3] // PATCH_SIZE)
        reading = None if head is None else head.read(tokens[self.model.num_prefix_tokens:], grid)
        return match, reading

    def classify_detailed(self, image: Image.Image) -> Classification:
        # The trained head expects the full viewport, including on wide windows.
        return self._classify_single(image)

    def _classify_single(self, image: Image.Image) -> Classification:
        if shows_nothing(image):  # the head answers a page even for a blank or loading window
            return Classification(None, 0.0, 0.0, None, EMPTY_FRAME)
        embedding = self._compute_embedding(image)
        if embedding is None:
            return Classification(None, 0.0, 0.0, None, None)

        torch = self._torch
        centered = torch.nn.functional.normalize(embedding - self._centre, dim=0)
        logits = torch.nn.functional.linear(centered, self._head_weight, self._head_bias)
        values, indexes = logits[:-1].topk(2)
        best, second = values.tolist()
        page_index, runner_index = indexes.tolist()
        page = PAGE_LABELS[page_index]
        runner_up = PAGE_LABELS[runner_index]
        reject_margin = best - float(logits[-1])
        score = float(torch.sigmoid(logits.new_tensor(reject_margin - self._threshold)))
        if reject_margin <= 0.0:
            return Classification(None, score, best - second, page, OUTSIDE_PROCESS, reject_margin)
        if reject_margin < self._threshold or (
            page in self._pages_without_table_sections and _shows_pef_table_sections(image)
        ):
            return Classification(None, score, best - second, runner_up, None, reject_margin)
        return Classification(page, score, best - second, runner_up, None, reject_margin)

    def info(self) -> dict[str, Any]:
        return {**super().info(), "model": BACKBONE, "num_prototypes": len(self._patch_grid_labels)}
