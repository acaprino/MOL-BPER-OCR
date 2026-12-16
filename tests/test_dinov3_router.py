"""The desktop router must use the promoted offline model."""

import json
import shutil
from collections.abc import Iterator
from pathlib import Path
from typing import Any
from unittest.mock import Mock

import numpy as np
import pytest
from PIL import Image, ImageDraw

import app_paths
import bootstrap
import offline_extraction
from config import AgentConfig
from dinov3_router import (
    ARTIFACT_NAME, DIMENSION, WEIGHTS_NAME, DINOv3PageClassifier, read_router_artifact, screen_geometry,
)
from frame_normalize import normalize_frame
from llm_router import MLPageRouter, RouterResult
from screen_identity import ScreenIdentity
from screen_head import ARTIFACT_NAME as SCREEN_HEAD_NAME
from screen_head import Classifier, ScreenHead, write_head
from screen_recognizer import ARTIFACT_NAME as SCREEN_ARTIFACT_NAME
from screen_recognizer import ScreenReferences, write_references
from text_views import FIDI_SCREENS
from tools.dino_router_benchmark import Example, route_metrics, routing_examples
from tools.emulator_hd_corpus import HD_ROOT, read_hd_corpus
from tools.router_probes import compose_nested
from tools.window_shape_corpus import (
    CONTROL_LOT, CONTROL_SMALL_LOT, HOME_KIND, RANDOM, SHAPES, SHAPES_ROOT, ShapeScreen, aspect_bucket, read_shape_corpus,
    width_bucket,
)

ARCHIVE = Path(HD_ROOT) / "archive"
SHAPE_SET = Path(SHAPES_ROOT)
SMALL_SET = Path(CONTROL_SMALL_LOT.root)
RANDOM_BUCKETS = (*(("width", bucket) for bucket in ("<1400", "1400-1999", "2000-2799", ">=2800")),
                  *(("aspect", bucket) for bucket in ("<1.6", "1.6-1.9", ">1.9")))


def test_preflight_names_the_missing_dinov3_weights(
    qapp: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    from PyQt6.QtWidgets import QMessageBox

    monkeypatch.delenv("EDGE_AGENT_SMOKE", raising=False)
    config = tmp_path / "config.ini"
    config.write_text("[agent]\nrouter = ml\n", encoding="utf-8")
    monkeypatch.setattr(app_paths, "config_ini", lambda: config)
    monkeypatch.setattr(app_paths, "env_file", lambda: tmp_path / ".env")
    monkeypatch.setattr(app_paths, "models_dir", lambda: tmp_path / "models")
    monkeypatch.setattr(offline_extraction, "validate_offline_models", Mock())
    critical = Mock()
    monkeypatch.setattr(QMessageBox, "critical", critical)

    assert bootstrap.run_preflight() is None
    assert "DINOv3" in critical.call_args.args[2]


def _artifact_with(directory: Path, **changes: Any) -> Path:
    """A copy of the shipped router artifact with some entries changed."""
    data = json.loads((app_paths.templates_dir() / ARTIFACT_NAME).read_text(encoding="utf-8"))
    data.update(changes)
    path = directory / ARTIFACT_NAME
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def test_router_artifact_may_ask_for_a_448_pixel_input(tmp_path: Path) -> None:
    assert read_router_artifact(_artifact_with(tmp_path, side=448))["side"] == 448


def test_router_artifact_accepts_a_head_trained_on_the_window_shape_corpus(tmp_path: Path) -> None:
    dataset = {"source": "bper-emulator-window-shapes-train", "version": 1}

    assert read_router_artifact(_artifact_with(tmp_path, dataset=dataset))["dataset"] == dataset


@pytest.mark.parametrize("dataset", [
    {"source": "bper-video-frames", "version": 1},
    {"source": "bper-emulator-window-shapes-train", "version": 2},
    {"source": "bper-emulator-window-shapes", "version": 2},
], ids=["video", "unknown-version", "selection-corpus"])
def test_router_artifact_refuses_a_head_trained_outside_the_emulator_training_corpora(
    tmp_path: Path, dataset: dict[str, Any],
) -> None:
    with pytest.raises(ValueError, match="incompatibili"):
        read_router_artifact(_artifact_with(tmp_path, dataset=dataset))


def test_the_shipped_configuration_routes_at_the_margin_the_router_was_measured_at() -> None:
    # ADR 0050: the head was measured at max(its threshold, 0.10), the capture worker's local_margin_min.
    assert AgentConfig(app_paths.config_ini()).local_margin_min == 0.10


@pytest.mark.parametrize("side", [300, 336, 224.0, "224", True])
def test_router_artifact_refuses_an_input_side_without_a_trained_head(tmp_path: Path, side: object) -> None:
    with pytest.raises(ValueError):
        read_router_artifact(_artifact_with(tmp_path, side=side))


@pytest.mark.slow
def test_router_embeds_frames_at_the_side_its_artifact_names(tmp_path: Path) -> None:
    pytest.importorskip("torch")
    if not (app_paths.models_dir() / "dinov3" / WEIGHTS_NAME).is_file():
        pytest.skip("Prepare the local DINOv3 weights with tools/bundle_dinov3.py before running Modal tests")
    shutil.copy(app_paths.templates_dir() / "prompts.json", tmp_path / "prompts.json")
    _artifact_with(tmp_path, side=448)

    classifier = DINOv3PageClassifier(tmp_path)

    assert tuple(classifier.transform(Image.new("RGB", (1912, 1012))).shape) == (3, 448, 448)


def _classifier_in(directory: Path) -> DINOv3PageClassifier:
    """The shipped router in a directory of its own, where a test may add or damage the screen examples."""
    pytest.importorskip("torch")
    if not (app_paths.models_dir() / "dinov3" / WEIGHTS_NAME).is_file():
        pytest.skip("Prepare the local DINOv3 weights with tools/bundle_dinov3.py before running Modal tests")
    for name in ("prompts.json", ARTIFACT_NAME):
        shutil.copy(app_paths.templates_dir() / name, directory / name)
    return DINOv3PageClassifier(directory)


def _terminal(size: tuple[int, int]) -> Image.Image:
    image = Image.new("RGB", size, "black")
    draw = ImageDraw.Draw(image)
    for row in range(12):
        draw.text((20, 20 + 22 * row), f"{row + 1}. Interrogazione anagrafica   F3=Fine", fill=(0, 220, 0))
    return image


def _document(size: tuple[int, int]) -> Image.Image:
    image = Image.new("RGB", size, (243, 243, 243))
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, size[0], 30), fill=(43, 87, 154))
    draw.rectangle((size[0] // 5, 110, size[0] * 4 // 5, size[1]), fill="white")
    for row in range(10):
        draw.text((size[0] // 5 + 40, 150 + 26 * row), "Si comunica l'esito della delibera.", fill="black")
    return image


@pytest.mark.slow
@pytest.mark.parametrize(("size", "expected"), [((1920, 1080), (288, 512)), ((1280, 1024), (416, 512))])
def test_a_whole_screen_is_embedded_once_at_its_own_aspect(
    tmp_path: Path, size: tuple[int, int], expected: tuple[int, int],
) -> None:
    classifier = _classifier_in(tmp_path)
    seen: list[tuple[int, ...]] = []
    forward = classifier._class_token
    classifier._class_token = lambda tensor: seen.append(tuple(tensor.shape)) or forward(tensor)  # type: ignore[method-assign]

    embedding = classifier.embed_screen(Image.new("RGB", size, "white"))

    assert seen == [(1, 3, *expected)]
    assert embedding.shape == (DIMENSION,)


@pytest.mark.slow
def test_a_router_without_screen_examples_recognizes_no_screen(tmp_path: Path) -> None:
    assert _classifier_in(tmp_path).recognize_screen(_terminal((1366, 768))) is None


@pytest.mark.slow
def test_a_router_with_screen_examples_names_the_screen_by_them(tmp_path: Path) -> None:
    plain = _classifier_in(tmp_path)
    sizes = ((1366, 768), (1536, 864), (1920, 1080))
    examples = [(_terminal(size), ("as400", None)) for size in sizes] + [(_document(size), (None, None)) for size in sizes]
    write_references(tmp_path / SCREEN_ARTIFACT_NAME, ScreenReferences(
        np.stack([plain.embed_screen(image) for image, _ in examples]), [identity for _, identity in examples],
        screen_geometry(),
    ))

    classifier = DINOv3PageClassifier(tmp_path)

    assert classifier.recognize_screen(_terminal((1600, 900))).identity == ScreenIdentity("as400")
    assert classifier.recognize_screen(_document((1600, 900))).identity == ScreenIdentity()
    assert classifier.recognize_screen(Image.new("RGB", (1600, 900), "white")) is None  # nothing shown


@pytest.mark.slow
def test_damaged_screen_examples_leave_the_router_working(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    (tmp_path / SCREEN_ARTIFACT_NAME).write_text("{}", encoding="utf-8")

    with caplog.at_level("WARNING", logger="dinov3_router"):
        classifier = _classifier_in(tmp_path)

    assert classifier.recognize_screen(_terminal((1366, 768))) is None
    assert classifier.classify_detailed(_terminal((1366, 768))).label is None
    assert any("Whole-screen recognition disabled" in rec.message for rec in caplog.records)


@pytest.fixture(scope="module")
def router() -> Iterator[MLPageRouter]:
    torch = pytest.importorskip("torch")
    if not (app_paths.models_dir() / "dinov3" / WEIGHTS_NAME).is_file():
        pytest.skip("Prepare the local DINOv3 weights with tools/bundle_dinov3.py before running Modal tests")
    previous_threads = torch.get_num_threads()
    torch.set_num_threads(2)
    try:
        # As the capture worker builds it: the configured margin is the router's floor.
        result = MLPageRouter(app_paths.templates_dir(), min_reject_margin=AgentConfig(app_paths.config_ini()).local_margin_min)
        assert isinstance(result.classifier, DINOv3PageClassifier)
        yield result
    finally:
        torch.set_num_threads(previous_threads)


@pytest.fixture(scope="module")
def evaluation() -> list[Example]:
    if not (ARCHIVE / "corpus.json").is_file():
        pytest.skip("The versioned HD corpus is mounted by tools/modal_tests.py")
    return [row for row in routing_examples(read_hd_corpus(ARCHIVE)) if row.split == "test"]


def _read(row: Example) -> Image.Image:
    with Image.open(ARCHIVE / row.file) as source:
        assert source.size == row.size
        return source.convert("RGB")


@pytest.mark.slow
def test_desktop_router_preserves_the_promoted_head_on_held_out_emulator_pages(
    router: MLPageRouter, evaluation: list[Example],
) -> None:
    predictions: list[str | None] = []
    for row in evaluation:
        result = router.route(_read(row))
        predictions.append(result.page_type.split()[-1] if result.page_type else None)
    metrics = route_metrics([row.label for row in evaluation], predictions)
    assert metrics["correct_page"] >= 131, metrics
    assert metrics["false_accepts"] == 0, metrics


@pytest.fixture(scope="module")
def shape_set() -> list[ShapeScreen]:
    if not (SHAPE_SET / "corpus.json").is_file():
        pytest.skip("The window-shape set is mounted by tools/modal_tests.py")
    return read_shape_corpus(SHAPE_SET)


@pytest.fixture(scope="module")
def small_set() -> list[ShapeScreen]:
    """The control practices at their windows under 1400 px wide: 17 held-out frames cannot carry a 97 % bar.

    Selection saw these practices, at other sizes. The test lot, read once, held 158 frames of this bucket."""
    if not (SMALL_SET / "corpus.json").is_file():
        pytest.skip("The small-window control lot is mounted by tools/modal_tests.py")
    return [screen for screen in read_shape_corpus(SMALL_SET) if screen.family == RANDOM]


@pytest.fixture(scope="module")
def shape_pages() -> dict[str, str | None]:
    """The router's answer per window-shape screenshot file, shared by the shape and size-bucket cases."""
    return {}


def _page(view: str | None) -> str | None:
    """ADR 0050: the router names the page. Its answers 5 to 8 are all Gestione Fidi, whose view the text decides."""
    return "5" if view in FIDI_SCREENS else view


ShapeGroup = tuple[Path, list[ShapeScreen], str]  # a set's root, its screens and the role of the practices scored


def _route_shape_screens(
    router: MLPageRouter, pages: dict[str, str | None], *groups: ShapeGroup,
) -> tuple[dict[str, Any], list[str | None]]:
    """Page metrics of the groups' panels together, and the answers given to their Home pages."""
    truth: list[str | None] = []
    predicted: list[str | None] = []
    homes: list[str | None] = []
    for root, screens, role in groups:
        for screen in screens:
            key = str(root / screen.file)
            if key not in pages and (screen.role == role or screen.kind == HOME_KIND):
                with Image.open(root / screen.file) as source:
                    assert source.size == screen.size
                    result = router.route(source.convert("RGB"))
                pages[key] = result.page_type.split()[-1] if result.page_type else None
        panel = [screen for screen in screens if screen.role == role and screen.label is not None]
        truth += [_page(screen.label) for screen in panel]
        predicted += [_page(pages[str(root / screen.file)]) for screen in panel]
        homes += [pages[str(root / screen.file)] for screen in screens if screen.kind == HOME_KIND]
    return route_metrics(truth, predicted), homes


def _assert_shape_acceptance(metrics: dict[str, Any], homes: list[str | None]) -> None:
    """ADR 0049: at least 97 % of the target pages right, no out-of-catalog page accepted, Home rejected."""
    assert metrics["correct_page"] >= 0.97 * metrics["target_frames"], metrics
    assert metrics["false_accepts"] == 0, metrics
    assert homes and all(page is None for page in homes), homes


@pytest.mark.slow
@pytest.mark.parametrize("shape", list(SHAPES))
def test_router_recognizes_the_held_out_pages_at_each_named_window_shape(
    router: MLPageRouter, shape_set: list[ShapeScreen], shape_pages: dict[str, str | None], shape: str,
) -> None:
    screens = [s for s in shape_set if s.shape == shape]
    metrics, homes = _route_shape_screens(router, shape_pages, (SHAPE_SET, screens, "test"))

    _assert_shape_acceptance(metrics, homes)


@pytest.mark.slow
@pytest.mark.parametrize(("axis", "bucket"), RANDOM_BUCKETS, ids=[f"{a}:{b}" for a, b in RANDOM_BUCKETS])
def test_router_recognizes_the_held_out_pages_in_each_random_window_size_bucket(
    router: MLPageRouter, shape_set: list[ShapeScreen], shape_pages: dict[str, str | None], axis: str, bucket: str,
    request: pytest.FixtureRequest,
) -> None:
    def bucket_of(screen: ShapeScreen) -> str:
        return width_bucket(screen.size[0]) if axis == "width" else aspect_bucket(screen.size)

    screens = [s for s in shape_set if s.family == RANDOM and bucket_of(s) == bucket]
    groups: list[ShapeGroup] = [(SHAPE_SET, screens, "test")]
    if (axis, bucket) == ("width", "<1400"):
        small: list[ShapeScreen] = request.getfixturevalue("small_set")
        groups.append((SMALL_SET, [s for s in small if bucket_of(s) == bucket], CONTROL_SMALL_LOT.role))
    metrics, homes = _route_shape_screens(router, shape_pages, *groups)

    _assert_shape_acceptance(metrics, homes)


@pytest.mark.slow
def test_desktop_router_rejects_an_empty_monitor(router: MLPageRouter) -> None:
    assert router.route(Image.new("RGB", (1920, 1080), (32, 34, 38))).page_type is None


@pytest.mark.slow
def test_desktop_router_names_an_empty_monitor_as_empty_so_the_capture_pauses(router: MLPageRouter) -> None:
    assert router.route(Image.new("RGB", (1920, 1080), (32, 34, 38))).reason == "SCARTO-vuoto"


@pytest.mark.slow
def test_router_spends_no_window_search_on_a_blank_monitor(
    locator: MLPageRouter, monkeypatch: pytest.MonkeyPatch,
) -> None:
    sweeps: list[Image.Image] = []
    sweep = locator.classifier._sweep_content_box
    monkeypatch.setattr(locator.classifier, "_sweep_content_box", lambda image: sweeps.append(image) or sweep(image))

    location = locator.locate_window(Image.new("RGB", (1920, 1080), (32, 34, 38)))

    assert (location.rect, location.page, sweeps) == (None, None, [])


@pytest.mark.slow
def test_router_finds_no_page_in_an_empty_application_window(router: MLPageRouter) -> None:
    location = router.locate_window(Image.new("RGB", (1912, 1012), (255, 255, 255)), within_os_window=True)

    assert (location.rect, location.page) == (None, None)


@pytest.mark.slow
def test_router_locates_a_nested_emulator_window(router: MLPageRouter, evaluation: list[Example]) -> None:
    window = _read(next(row for row in evaluation if row.label == "4"))
    desktop = Image.new("RGB", (2560, 1440), (25, 68, 127))
    ImageDraw.Draw(desktop).rectangle((15, 20, 522, 800), fill=(240, 240, 248))
    rect = (550, 170, 550 + window.width, 170 + window.height)
    desktop.paste(window, rect[:2])

    result = router.locate_window(desktop, within_os_window=True)

    assert result.page == "screen 4", result
    assert result.rect is not None, result
    assert all(abs(got - want) <= 35 for got, want in zip(result.rect, rect, strict=True)), result


def _browser_window(page: Image.Image) -> Image.Image:
    """An OS window crop of a browser showing the page: its toolbar above the viewport, nothing else around it."""
    window = Image.new("RGB", (page.width, page.height + 88), (223, 226, 231))
    draw = ImageDraw.Draw(window)
    draw.rectangle((0, 0, page.width, 40), fill=(203, 207, 214))
    draw.rounded_rectangle((90, 50, page.width - 160, 78), radius=14, fill=(255, 255, 255))
    window.paste(page, (0, 88))
    return window


@pytest.fixture
def locator(router: MLPageRouter) -> MLPageRouter:
    """The shared router with no browser window framed yet, as after the app starts."""
    router.classifier._os_viewport = None
    return router


def _framed_and_routed(router: MLPageRouter, window: Image.Image) -> RouterResult:
    """An OS window as the capture worker frames and routes it: its rectangle on the monitor, then the locator."""
    monitor = {"left": 0, "top": 0, "width": window.width + 80, "height": window.height + 60}
    screen = Image.new("RGB", (monitor["width"], monitor["height"]), (32, 34, 38))
    rect = (40, 30, 40 + window.width, 30 + window.height)
    screen.paste(window, rect[:2])
    framed, _strategy = normalize_frame(
        screen, monitor, lambda: rect,
        content_locator=lambda frame, within: router.locate_window(frame, within_os_window=within).rect,
    )
    return router.route(framed)


@pytest.mark.slow
def test_a_note_page_in_a_remote_desktop_routes_to_no_page(locator: MLPageRouter) -> None:
    # A control-lot recipe of outputs/shape-router-v2/app-probes/nested-window.json: the head takes the whole desktop
    # for the Fidi tooltip of CONSAP DR BIS, and the located window for no page.
    root = Path(CONTROL_LOT.root)
    if not (root / "corpus.json").is_file():
        pytest.skip("The control lot is mounted by tools/modal_tests.py")
    note = next(s for s in read_shape_corpus(root) if s.id == "random-1202x647/tip-14/note-02")
    key = f"lot:{note.id}"
    recipe = {"file": f"{key}__1920x1080__busy__bare", "key": key, "viewport": [1202, 647], "monitor": [1920, 1080],
              "background": "busy", "colour": None, "chrome": "bare", "rect": [92, 175, 1294, 822]}
    with Image.open(root / note.file) as source:
        desktop = compose_nested(recipe, source.convert("RGB"))

    assert _framed_and_routed(locator, desktop).page_type is None


@pytest.mark.slow
def test_router_locates_a_window_in_a_remote_desktop_the_size_of_the_browser_window_it_read_before(
    locator: MLPageRouter, shape_set: list[ShapeScreen], evaluation: list[Example],
) -> None:
    browser = _browser_window(_read(next(row for row in evaluation if row.label == "4")))
    small = next(s for s in shape_set if s.label == "4" and s.size[0] <= 1400 and s.size[1] <= 700)
    desktop = Image.new("RGB", browser.size, (25, 68, 127))
    draw = ImageDraw.Draw(desktop)
    for y in range(0, 400, 2):  # a lined wallpaper: an edge on every row, where the browser's page began among them
        draw.line((0, y, desktop.width, y), fill=(70, 120, 190))
    with Image.open(SHAPE_SET / small.file) as source:
        desktop.paste(source.convert("RGB"), (200, 420))
    window = (200, 420, 200 + small.size[0], 420 + small.size[1])
    locator.locate_window(browser, within_os_window=True)

    location = locator.locate_window(desktop, within_os_window=True)

    assert location.rect is not None, location
    assert all(abs(got - want) <= 35 for got, want in zip(location.rect, window, strict=True)), location


@pytest.mark.slow
def test_router_reads_a_plain_browser_window_below_the_top_of_its_toolbar(
    locator: MLPageRouter, evaluation: list[Example],
) -> None:
    # ADR 0065: the head reads the viewport the locator frames, which starts at an edge of the toolbar or under it.
    page = _read(next(r for r in evaluation if r.label == "4"))

    location = locator.locate_window(_browser_window(page), within_os_window=True)

    assert location.page == "screen 4", location
    assert location.rect is not None, location
    left, top, right, bottom = location.rect
    assert (left, right, bottom) == (0, page.width, page.height + 88) and 0 < top <= 88, location


@pytest.mark.slow
def test_router_frames_a_plain_browser_window_once_while_its_viewport_holds(
    locator: MLPageRouter, evaluation: list[Example], monkeypatch: pytest.MonkeyPatch,
) -> None:
    first, then = (_read(next(row for row in evaluation if row.label == label)) for label in ("4", "2"))
    framed = locator.locate_window(_browser_window(first), within_os_window=True)
    sweeps: list[Image.Image] = []
    sweep = locator.classifier._sweep_content_box
    monkeypatch.setattr(locator.classifier, "_sweep_content_box", lambda image: sweeps.append(image) or sweep(image))

    location = locator.locate_window(_browser_window(then), within_os_window=True)

    assert framed.rect is not None and (location.rect, sweeps) == (framed.rect, []), location


@pytest.mark.slow
def test_worker_keeps_a_clipped_emulator_window_out_of_extraction(
    router: MLPageRouter, evaluation: list[Example],
) -> None:
    from test_screen_monitor import _sight, dragged_past_the_left_edge

    row = next(item for item in evaluation if item.label == "4")
    sighting = _sight(router, "screen 4", dragged_past_the_left_edge(_read(row)))

    assert sighting.recognized == sighting.expected, sighting
    assert sighting.acquired == []


def _head_in(directory: Path, identities: tuple[tuple[str | None, str | None], ...], min_share: float) -> None:
    """A head that takes every patch for the class of its second identity: enough to follow one reading."""
    weight = np.zeros((len(identities), DIMENSION), np.float32)
    bias = np.zeros(len(identities), np.float32)
    bias[1] = 10.0
    write_head(directory / SCREEN_HEAD_NAME, ScreenHead(
        Classifier(np.zeros(DIMENSION, np.float32), 1.0, ((weight, bias),)), identities, min_share,
    ), screen_geometry(), {})


@pytest.mark.slow
def test_a_router_without_a_screen_head_reads_no_screen(tmp_path: Path) -> None:
    assert _classifier_in(tmp_path).observe_screen(_terminal((1366, 768))) == (None, None)


def _references_in(directory: Path, classifier: DINOv3PageClassifier) -> None:
    """Examples that tell a terminal from a document, so a wrong token would name the wrong one."""
    screens = [_terminal(size) for size in ((1366, 768), (1536, 864), (1920, 1080))]
    screens += [_document(size) for size in ((1366, 768), (1536, 864), (1920, 1080))]
    write_references(directory / SCREEN_ARTIFACT_NAME, ScreenReferences(
        np.stack([classifier.embed_screen(screen) for screen in screens]),
        [("as400", None)] * 3 + [(None, None)] * 3, screen_geometry(),
    ))


@pytest.mark.slow
def test_a_router_with_a_screen_head_reads_the_screen_in_the_same_forward_as_the_examples(tmp_path: Path) -> None:
    _references_in(tmp_path, _classifier_in(tmp_path))
    _head_in(tmp_path, ((None, None), ("bper-pef", "screen 5")), 0.2)
    classifier = DINOv3PageClassifier(tmp_path)
    forwards: list[tuple[int, ...]] = []
    forward = classifier.model.forward_features
    classifier.model.forward_features = lambda tensor: forwards.append(tuple(tensor.shape)) or forward(tensor)

    match, reading = classifier.observe_screen(_document((1600, 900)))

    assert forwards == [(1, 3, 288, 512)]
    assert match.identity == ScreenIdentity()
    assert reading.identity == ScreenIdentity("bper-pef", "screen 5")
    assert reading.share == 1.0 and reading.box == (0.0, 0.0, 1.0, 1.0)
    assert classifier.observe_screen(Image.new("RGB", (1600, 900), "white")) == (None, None)  # nothing shown


@pytest.mark.slow
@pytest.mark.parametrize("screen", [_terminal((1600, 900)), _document((1280, 1024))], ids=["terminal", "document"])
def test_the_examples_answer_the_same_with_or_without_the_head(tmp_path: Path, screen: Image.Image) -> None:
    plain = _classifier_in(tmp_path)
    _references_in(tmp_path, plain)
    _head_in(tmp_path, ((None, None), ("bper-pef", "screen 5")), 0.2)

    match, _reading = DINOv3PageClassifier(tmp_path).observe_screen(screen)

    assert match == DINOv3PageClassifier(tmp_path).recognize_screen(screen)


@pytest.mark.slow
def test_the_head_reads_one_token_per_patch_in_rows_by_columns(tmp_path: Path) -> None:
    _head_in(tmp_path, ((None, None), ("bper-pef", "screen 5")), 0.2)
    classifier = _classifier_in(tmp_path)
    shapes: list[tuple[tuple[int, ...], tuple[int, int]]] = []

    class _Recording:
        def read(self, patches: np.ndarray, grid: tuple[int, int]) -> None:
            shapes.append((patches.shape, grid))

    classifier._screen_head = _Recording()
    classifier.observe_screen(_terminal((1280, 1024)))  # 416 by 512 pixels: 26 rows of 32 patches

    assert shapes == [((26 * 32, DIMENSION), (26, 32))]


@pytest.mark.slow
@pytest.mark.parametrize("damage", ["{}", "width"], ids=["empty", "other-token-width"])
def test_a_damaged_screen_head_leaves_the_router_and_the_examples_working(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, damage: str,
) -> None:
    _references_in(tmp_path, _classifier_in(tmp_path))
    if damage == "width":  # well formed, but over tokens of another backbone
        write_head(tmp_path / SCREEN_HEAD_NAME, ScreenHead(Classifier(
            np.zeros(10, np.float32), 1.0, ((np.zeros((2, 10), np.float32), np.zeros(2, np.float32)),),
        ), ((None, None), ("bper-pef", "screen 5")), 0.2), screen_geometry(), {})
    else:
        (tmp_path / SCREEN_HEAD_NAME).write_text(damage, encoding="utf-8")

    with caplog.at_level("WARNING", logger="dinov3_router"):
        classifier = DINOv3PageClassifier(tmp_path)

    match, reading = classifier.observe_screen(_terminal((1366, 768)))
    assert match.identity == ScreenIdentity("as400") and reading is None
    assert classifier.classify_detailed(_terminal((1366, 768))).label is None
    assert any("Screen head disabled" in rec.message for rec in caplog.records)


@pytest.mark.slow
@pytest.mark.parametrize(("head", "reads"), [("shipped", True), ("missing", False), ("damaged", False)])
def test_the_router_says_whether_its_screen_head_reads_the_screens(tmp_path: Path, head: str, reads: bool) -> None:
    # Missing or damaged, the head that decides the captures is absent: the capture fails closed (ADR 0071).
    if head == "shipped":
        _head_in(tmp_path, ((None, None), ("bper-pef", "screen 5")), 0.2)
    elif head == "damaged":
        (tmp_path / SCREEN_HEAD_NAME).write_text("{}", encoding="utf-8")

    assert _classifier_in(tmp_path).reads_screen_head() is reads
