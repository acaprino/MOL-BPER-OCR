"""Offline DINOv3 routing with a calibrated linear head and spatial references."""

from __future__ import annotations

import hashlib
import json
import logging
import math
from pathlib import Path
from typing import Any, Optional, Tuple

from PIL import Image

import app_paths
from page_classifier import (
    DIRECT_WINDOW_CONFIDENCE,
    LOCALIZE_ASPECTS,
    OS_VIEWPORT_MIN_PX,
    PARTIAL_ALIGN_FRACTIONS,
    PARTIAL_MIN_ALIGN,
    PATCH_GRID_SIDE,
    Classification,
    WindowLocation,
    _decode_patch_grids,
    _fills_os_window,
    _shows_pef_table_sections,
    _toolbar_digest,
    shows_nothing,
)
from page_registry import PageRegistry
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
SCREEN_WIDTH = 512  # a whole screen is embedded this wide at its own aspect (ADR 0071)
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
    """Load the patch head required for automatic capture (ADR 0071)."""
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


class DINOv3PageClassifier:
    """Use one local ViT-S/16 for page routing, locating and identifying clipped windows."""

    patch_size = PATCH_SIZE
    localize_sweep_width = 1120

    def __init__(self, templates_dir: Path, *, min_reject_margin: float = 0.0) -> None:
        self.templates_dir = Path(templates_dir)
        try:
            pages = PageRegistry.load(self.templates_dir / "prompts.json").pages
        except (OSError, ValueError, TypeError, AttributeError):
            # A missing or damaged page catalog must not disable the local classifier.
            pages = []
        self._pages_without_table_sections = {
            page.template for page in pages if page.template and page.ml_excludes_table_sections
        }
        self.artifact_path = self.templates_dir / ARTIFACT_NAME
        self.similarity_threshold = 0.35  # minimum score for spatial alignment of clipped pages
        self.min_reject_margin = max(0.0, float(min_reject_margin))
        self._disabled = False
        self._import_error: str | None = None
        self.device = None
        self.model = None
        self._patch_grid_labels: list[str] = []
        # The OS window size, the viewport last found filling it and its toolbar's digest: while the toolbar is the
        # same, a browser window is framed once rather than on every capture.
        self._os_viewport: Optional[Tuple[Tuple[int, int], Tuple[int, int, int, int], bytes]] = None
        self._screen_references: ScreenReferences | None = None
        self._screen_head: ScreenHead | None = None

        # A missing runtime or Windows DLL disables recognition without crashing the desktop.
        try:
            import torch
            from torchvision import transforms
        except Exception as e:  # noqa: BLE001
            self._disabled = True
            self._import_error = (
                f"Impossibile importare torch/torchvision: {e}. "
                "Il classificatore ML è DISABILITATO. "
                "Verifica l'installazione di PyTorch e delle DLL di sistema."
            )
            return

        self._torch = torch
        self._T = transforms
        self.device = torch.device("cpu")
        if not self.templates_dir.exists():
            raise FileNotFoundError(f"templates_dir non trovato: {self.templates_dir}")
        data = read_router_artifact(self.artifact_path)
        self._side = data["side"]
        self._init_feature_extractor_and_transform()
        self._load_router_parameters(data)
        self._screen_references = _read_screen_references(self.templates_dir / SCREEN_ARTIFACT_NAME)
        self._screen_head = _read_screen_head(self.templates_dir / SCREEN_HEAD_NAME)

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

    def _load_router_parameters(self, data: dict[str, Any]) -> None:
        torch = self._torch
        tensor = torch.as_tensor
        self._centre = tensor(data["centre"], dtype=torch.float32)
        self._head_weight = tensor(data["weight"], dtype=torch.float32)
        self._head_bias = tensor(data["bias"], dtype=torch.float32)
        self._patch_detector = tensor(data["patch_detector"], dtype=torch.float32)
        self._threshold = max(float(data["thresholds"]["linear"]), self.min_reject_margin)
        if not math.isfinite(self._threshold):
            raise ValueError(f"Soglia DINOv3 non valida in {self.artifact_path}.")
        for value, shape in (
            (self._centre, (DIMENSION,)),
            (self._head_weight, (len(PAGE_LABELS) + 1, DIMENSION)),
            (self._head_bias, (len(PAGE_LABELS) + 1,)),
            (self._patch_detector, (DIMENSION,)),
        ):
            if value.shape != shape or not torch.isfinite(value).all():
                raise ValueError(f"Parametri DINOv3 non validi in {self.artifact_path}.")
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
        """Read the diagnostic example vote and the capture head in one forward (ADR 0071).
        Missing assets yield None for their own result. Blank screens yield neither result."""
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

    def classify(self, image: Image.Image) -> tuple[str | None, float]:
        result = self.classify_detailed(image)
        return result.label, result.score

    def info(self) -> dict[str, Any]:
        return {
            "model": BACKBONE,
            "templates_dir": str(self.templates_dir),
            "artifact_path": str(self.artifact_path),
            "similarity_threshold": self.similarity_threshold,
            "min_reject_margin": self.min_reject_margin,
            "device": str(self.device) if self.device is not None else None,
            "disabled": self._disabled,
            "import_error": self._import_error,
            "reference_grids": len(self._patch_grid_labels),
        }

    def _compute_embedding(self, image: Image.Image) -> Any | None:
        """Return the unit-length embedding of the entire viewport on CPU."""
        if self._disabled:
            return None

        torch = self._torch
        assert torch is not None and self.transform is not None and self.device is not None

        try:
            img = image.convert("RGB")
            tensor = self.transform(img).unsqueeze(0).to(self.device)  # [1,3,H,W]
        except Exception:
            return None

        with torch.no_grad():
            feat = self._class_token(tensor)  # [1, 384]
            feat = feat.view(-1)
            emb = torch.nn.functional.normalize(feat, p=2, dim=0)

        return emb.cpu()

    def _sweep_content_box(
        self, image: Image.Image, *, min_area_fraction: float = 0.0
    ) -> Optional[Tuple[float, Tuple[int, int, int, int]]]:
        """Find the patch-grid box most aligned with BPER pages vs rejects using the same backbone."""
        if self._disabled or self.model is None or self._patch_detector is None:
            return None
        torch = self._torch
        T = self._T
        assert torch is not None and T is not None and self.device is not None

        width, height = image.size
        patch = self.patch_size
        if width < patch * 6 or height < patch * 6:
            return None
        sweep_w = max(224, (min(width, self.localize_sweep_width) // patch) * patch)
        sweep_h = max(patch * 6, round(sweep_w * height / width / patch) * patch)
        resized = image.convert("RGB").resize((sweep_w, sweep_h), Image.Resampling.BICUBIC)
        tensor = T.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])(
            T.ToTensor()(resized)
        ).unsqueeze(0).to(self.device)

        with torch.no_grad():
            tokens = self._patch_tokens(tensor)
        grid = torch.nn.functional.normalize(tokens, dim=-1).reshape(
            sweep_h // patch, sweep_w // patch, -1
        )
        rows, cols, dim = grid.shape
        integral = torch.zeros(rows + 1, cols + 1, dim, dtype=grid.dtype)
        integral[1:, 1:] = grid.cumsum(0).cumsum(1)

        detector = self._patch_detector
        min_w = max(6, cols // 6)
        best_score = -2.0
        best_box: Optional[Tuple[int, int, int, int]] = None
        for wide in range(min_w, cols + 1, 2):
            for tall in sorted({round(wide / aspect) for aspect in LOCALIZE_ASPECTS}):
                if not 6 <= tall <= rows or wide * tall < min_area_fraction * rows * cols:
                    continue
                sums = (
                    integral[tall:, wide:]
                    - integral[tall:, :-wide]
                    - integral[:-tall, wide:]
                    + integral[:-tall, :-wide]
                )
                scores = torch.nn.functional.normalize(sums, dim=-1) @ detector
                peak = float(scores.max().item())
                if peak > best_score:
                    top, left = divmod(int(scores.argmax().item()), scores.shape[1])
                    best_score = peak
                    best_box = (left, top, left + wide, top + tall)

        if best_box is None:
            return None
        left, top, right, bottom = best_box
        to_x, to_y = width / cols, height / rows
        return (
            best_score,
            (round(left * to_x), round(top * to_y), round(right * to_x), round(bottom * to_y)),
        )

    def locate_window(
        self, image: Image.Image, *, within_os_window: bool = False
    ) -> WindowLocation:
        """Locate the BPER window rectangle from frame pixels using patch tokens + edge framing."""
        if self._disabled or self.model is None or self._patch_detector is None:
            return WindowLocation(None, None, 0.0, 0.0, "disabled")
        if shows_nothing(image):  # nothing to find: the capture pauses on it without a search
            return WindowLocation(None, None, 0.0, 0.0, "empty-frame")

        from window_finder import assess_visibility, frame_window

        direct: Optional[Classification] = None
        confident = False
        if within_os_window:
            memo = self._os_viewport
            if memo is not None and memo[0] == image.size and memo[2] == _toolbar_digest(image, memo[1]):
                # The same host window as last framed (a browser or any other application), the strip above its
                # page unchanged: the page still fills the viewport.
                page = self.classify_detailed(image.crop(memo[1]))
                if page.label is not None and page.score >= DIRECT_WINDOW_CONFIDENCE:
                    return WindowLocation(
                        memo[1], page.label, page.score, 0.0, "direct-os-window",
                        verdict=page, verdict_clipped_sides=(),
                    )
            direct = self.classify_detailed(image)
            confident = direct.label is not None and direct.score >= DIRECT_WINDOW_CONFIDENCE

        sweep = self._sweep_content_box(image)
        if sweep is None:
            if confident and direct is not None:
                return WindowLocation(
                    None, direct.label, direct.score, 0.0, "direct-os-window",
                    verdict=direct, verdict_clipped_sides=(),
                )
            return WindowLocation(
                None, None, 0.0, 0.0, "sweep-empty",
                verdict=direct, verdict_clipped_sides=(),
            )
        sweep_score, content_box = sweep

        rect = frame_window(image, content_box)
        if confident and direct is not None and _fills_os_window(rect, image.size):
            # The page is the OS window's own viewport. A window nested in a remote desktop leaves a margin, and
            # there the whole-window answer, however confident, does not say where the page is. Without a toolbar
            # (full screen) nothing tells the same window again: it is framed on every capture.
            if rect[1] < OS_VIEWPORT_MIN_PX:
                self._os_viewport = None
                return WindowLocation(
                    None, direct.label, direct.score, sweep_score, "direct-os-window",
                    verdict=direct, verdict_clipped_sides=(),
                )
            # The head was trained on pages alone: whatever the host window draws above one (a browser's toolbar,
            # another application's title and menu bars) moves its answer among the views of a page, at times to
            # another page. So it reads the viewport, and the strip above only tells the window (ADR 0050).
            self._os_viewport = (image.size, rect, _toolbar_digest(image, rect))
            page = self.classify_detailed(image.crop(rect))
            reason = "direct-os-window" if page.label is not None else f"rejected:{page.rejected_by or 'unrecognized'}"
            return WindowLocation(
                rect, page.label, page.score, sweep_score, reason, verdict=page, verdict_clipped_sides=(),
            )
        if within_os_window and rect == (0, 0, image.width, image.height):
            return WindowLocation(
                None, None, 0.0, sweep_score, "no-nested-window",
                verdict=direct, verdict_clipped_sides=(),
            )

        vis = assess_visibility(image, rect)
        align_sides = tuple(dict.fromkeys((*vis.clipped_sides, *vis.covered_sides)))
        candidate = image.crop(rect)
        verdict = self.classify_detailed_aligned(candidate, align_sides)
        if verdict.label is None:
            reason = f"rejected:{verdict.rejected_by}" if verdict.rejected_by else "unrecognized"
            # Inside an OS window the window found is handed back even when it is no page: the router reads it, not
            # the remote desktop around it, which the head can take for a page.
            return WindowLocation(
                rect if within_os_window else None, None, verdict.score, sweep_score, reason,
                verdict=verdict if within_os_window else None,
                verdict_clipped_sides=align_sides if within_os_window else (),
            )
        if (direct is not None and direct.label is not None and not confident and verdict.score <= direct.score
                and _fills_os_window(rect, image.size)):  # never a remote desktop read whole
            return WindowLocation(
                None, direct.label, direct.score, sweep_score, "os-window-better",
                verdict=direct, verdict_clipped_sides=(),
            )
        return WindowLocation(
            rect, verdict.label, verdict.score, sweep_score, "localized",
            partial=vis.partial, clipped_sides=align_sides,
            verdict=verdict, verdict_clipped_sides=align_sides,
        )

    def _compute_patch_grid(self, image: Image.Image, side: int = PATCH_GRID_SIDE) -> Optional[Any]:
        """Compute L2-normalized [G, G, D] patch tokens on the full viewport at resolution `side x side`."""
        if self._disabled or self.model is None or self._T is None or self.device is None:
            return None
        torch = self._torch
        T = self._T
        assert torch is not None
        try:
            resized = image.convert("RGB").resize((side, side), Image.Resampling.BICUBIC)
            tensor = T.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])(
                T.ToTensor()(resized)
            ).unsqueeze(0).to(self.device)
        except Exception:
            return None
        with torch.no_grad():
            tokens = self._patch_tokens(tensor)
        grid_size = side // self.patch_size
        return torch.nn.functional.normalize(tokens, p=2, dim=-1).reshape(grid_size, grid_size, -1)

    def classify_detailed_aligned(
        self, image: Image.Image, clipped_sides: Tuple[str, ...] = ()
    ) -> "Classification":
        """Classify a clipped/covered window by matching visible spatial patch tokens against
        the matching slice of each reference grid."""
        base = self.classify_detailed(image)
        if not clipped_sides or self._disabled or base.rejected_by is not None:
            return base
        patch_grids = getattr(self, "_patch_grids", None)
        patch_basis = getattr(self, "_patch_basis", None)
        grid_labels = getattr(self, "_patch_grid_labels", None)
        if patch_grids is None or patch_basis is None or not grid_labels or len(grid_labels) < 2:
            return base
        q = self._compute_patch_grid(image, PATCH_GRID_SIDE)
        if q is None:
            return base
        torch = self._torch
        assert torch is not None
        F = torch.nn.functional
        q_proj = q @ patch_basis  # [G, G, k]
        gs = int(q_proj.shape[0])
        num_pages = len(grid_labels)

        best_align = -1e9
        best_p_vis = None
        for frac in PARTIAL_ALIGN_FRACTIONS:
            x0 = frac if "left" in clipped_sides else 0.0
            x1 = 1.0 - frac if "right" in clipped_sides else 1.0
            y0 = frac if "top" in clipped_sides else 0.0
            y1 = 1.0 - frac if "bottom" in clipped_sides else 1.0
            if x1 <= x0 or y1 <= y0:
                continue
            xs = torch.linspace(x0 + (x1 - x0) / (2 * gs), x1 - (x1 - x0) / (2 * gs), gs) * 2.0 - 1.0
            ys = torch.linspace(y0 + (y1 - y0) / (2 * gs), y1 - (y1 - y0) / (2 * gs), gs) * 2.0 - 1.0
            gy, gx = torch.meshgrid(ys, xs, indexing="ij")
            grid = torch.stack([gx, gy], dim=-1).unsqueeze(0).expand(num_pages, -1, -1, -1)
            sampled = F.grid_sample(patch_grids, grid, mode="bilinear", align_corners=False)
            p_vis = sampled.permute(0, 2, 3, 1)  # [N, G, G, k]
            align = float((p_vis * q_proj.unsqueeze(0)).sum(dim=-1).mean(dim=(1, 2)).max().item())
            if align > best_align:
                best_align = align
                best_p_vis = p_vis

        if best_p_vis is None or best_align < PARTIAL_MIN_ALIGN:
            return base

        m_vis = best_p_vis.mean(dim=0, keepdim=True)
        p_c = (best_p_vis - m_vis).reshape(num_pages, -1)
        q_c = (q_proj - m_vis[0]).reshape(-1)
        sims = F.normalize(p_c, p=2, dim=-1) @ F.normalize(q_c, p=2, dim=0)
        order = torch.argsort(sims, descending=True)
        best_idx = int(order[0].item())
        best_label = grid_labels[best_idx]
        best_score = float(sims[best_idx].item())
        runner_up = grid_labels[int(order[1].item())] if len(order) > 1 else None
        margin = best_score - float(sims[order[1]].item()) if len(order) > 1 else best_score

        if best_score < self.similarity_threshold:
            return base
        if best_label in self._pages_without_table_sections and _shows_pef_table_sections(image):
            return Classification(None, best_score, margin, runner_up, None, base.reject_margin)
        return Classification(best_label, best_score, margin, runner_up, None, base.reject_margin)
