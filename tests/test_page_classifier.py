"""Page classifier: recognition from a live-shaped frame, and the prototypes the app ships."""

import json
import shutil
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

from frame_normalize import normalize_frame
from image_ops import preprocess_for_ocr
from page_classifier import BPERPagePrototypeClassifier

TEMPLATES = Path(__file__).resolve().parent.parent / "src" / "edge-agent" / "assets" / "templates" / "bper"
SCREENS = [f"screen {n}" for n in range(1, 10)]


def _reference(screen: str) -> Path:
    """A screenshot the page prototypes were built from, kept only in the practice archive.

    Read lazily: the Modal fast lane uploads neither tools/ nor data/, and only the slow cases need it.
    """
    from tools.reference_screens import reference_screens

    return reference_screens()[screen]

MONITOR = {"left": 0, "top": 0, "width": 1920, "height": 1080}
DESKTOP = (32, 34, 38)


def _live_frame(template: Path, scale: float = 1.0) -> Image.Image:
    """What the capture loop really sees: the app window inside a full monitor.

    The reference templates are window screenshots; `mss` grabs the whole
    screen. This rebuilds that framing so the test exercises the live path
    instead of feeding the classifier its own prototype back.
    """
    win = Image.open(template).convert("RGB")
    if scale != 1.0:
        win = win.resize(
            (int(win.width * scale), int(win.height * scale)), Image.Resampling.LANCZOS
        )
    frame = Image.new("RGB", (MONITOR["width"], MONITOR["height"]), DESKTOP)
    frame.paste(win, ((MONITOR["width"] - win.width) // 2, (MONITOR["height"] - win.height) // 2))
    return frame


def _as_worker_sees_it(frame: Image.Image) -> Image.Image:
    """The worker's own order: normalize the framing, then preprocess for OCR."""
    normalized, _strategy = normalize_frame(frame, MONITOR, window_rect_provider=lambda: None)
    return preprocess_for_ocr(
        normalized,
        scale=None,
        unsharp_amount=0.8,
        unsharp_radius=1.2,
        unsharp_threshold=2,
        contrast_stretch=True,
    )


@pytest.fixture(scope="module")
def classifier():
    pytest.importorskip("torch", reason="DINOv2 page classifier needs torch")
    from page_classifier import (
        BPERPagePrototypeClassifier,
        DEFAULT_CROP_ROI,
        DEFAULT_SIMILARITY_THRESHOLD,
    )

    return BPERPagePrototypeClassifier(
        templates_dir=TEMPLATES,
        crop_roi=DEFAULT_CROP_ROI,
        similarity_threshold=DEFAULT_SIMILARITY_THRESHOLD,
        device="cpu",
    )


@pytest.mark.slow
@pytest.mark.parametrize("screen", SCREENS)
def test_recognizes_each_page_from_a_full_monitor_frame(classifier, screen):
    label, score = classifier.classify(_as_worker_sees_it(_live_frame(_reference(screen))))

    assert label == screen, f"got {label!r} at score {score:.3f}"


@pytest.mark.slow
def test_wide_financial_page_cannot_be_acquired_as_notes(classifier: BPERPagePrototypeClassifier) -> None:
    financial = (Path(__file__).resolve().parents[1] / "data/dataset/pratiche"
                 / "51185037/gestione-fidi-01.png")
    with Image.open(financial) as image:
        label, _ = classifier.classify(preprocess_for_ocr(image.convert("RGB")))

    assert label in {None, "screen 5"}


@pytest.mark.slow
def test_wide_notes_can_still_be_acquired(classifier: BPERPagePrototypeClassifier) -> None:
    notes = Path(__file__).parent / "fixtures/frames/no-tooltip/base-9a-chiuso.png"
    with Image.open(notes) as image:
        label, _ = classifier.classify(preprocess_for_ocr(image.convert("RGB")))

    assert label == "screen 9"


@pytest.mark.slow
@pytest.mark.parametrize("scale", [0.8, 1.4])
def test_recognition_survives_a_differently_sized_window(classifier, scale):
    # The operator's browser will not be 848x679. Recognition must not depend on
    # the window matching the template's pixel size.
    misread = [
        screen
        for screen in SCREENS
        if classifier.classify(
            _as_worker_sees_it(_live_frame(_reference(screen), scale=scale))
        )[0]
        != screen
    ]

    assert misread == []


@pytest.mark.slow
def test_rejects_a_frame_that_is_not_a_bper_page(classifier):
    # A blank desktop must not be labelled as a page: a false positive burns the
    # page slot for the whole job and the operator cannot capture it again.
    label, _ = classifier.classify(Image.new("RGB", (1920, 1080), DESKTOP))

    assert label is None


def test_the_app_ships_prototypes_not_screenshots():
    """The app knows its pages a priori: it carries their prototypes, not the images to compute them from."""
    images = [p.name for p in TEMPLATES.rglob("*") if p.suffix.lower() in {".png", ".jpg", ".jpeg", ".bmp"}]

    assert images == []


def test_shipped_prototypes_are_ready_without_any_image(tmp_path):
    from page_classifier import cache_is_valid

    shutil.copyfile(TEMPLATES / "bper_page_prototypes.json", tmp_path / "bper_page_prototypes.json")

    assert cache_is_valid(tmp_path) is True


def _stale_prototypes(tmp_path):
    from page_classifier import embedding_geometry

    (tmp_path / "bper_page_prototypes.json").write_text(
        json.dumps({"geometry": embedding_geometry() + " stale", "prototypes": {"screen 1": {"embedding": [1.0], "count": 1}}}),
        encoding="utf-8",
    )
    return tmp_path


def test_prototypes_of_another_embedding_geometry_are_not_ready(tmp_path):
    """Prototypes and queries have to be embedded the same way, or every score is meaningless."""
    from page_classifier import cache_is_valid

    assert cache_is_valid(_stale_prototypes(tmp_path)) is False


def test_classifier_refuses_prototypes_of_another_embedding_geometry(tmp_path):
    pytest.importorskip("torch", reason="DINOv2 page classifier needs torch")
    from page_classifier import BPERPagePrototypeClassifier

    with pytest.raises(RuntimeError, match="build_prototypes"):
        BPERPagePrototypeClassifier(templates_dir=_stale_prototypes(tmp_path), device="cpu")


# ------------------------------------------------- reject classes and margin

REJECT_PREFIX = "SCARTO"


def _prototype_dir(tmp_path, pages, rejects):
    """A templates dir in the subdirectory layout: one folder per class."""
    root = tmp_path / "bper"
    for name, images in {**pages, **rejects}.items():
        folder = root / name
        folder.mkdir(parents=True)
        for i, img in enumerate(images):
            img.save(folder / f"{i}.png")
    return root


def _page_like(seed: int) -> Image.Image:
    """A synthetic page: white sheet, coloured header band, text-like rows."""
    img = Image.new("RGB", (848, 679), "white")
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, 848, 60], fill=(10, 60 + seed * 30, 120))
    for row in range(12):
        d.rectangle([40, 100 + row * 40, 700 + seed * 20, 120 + row * 40],
                    fill=(200 - seed * 20, 200, 210))
    return img


def _not_a_page() -> Image.Image:
    img = Image.new("RGB", (848, 679), (30, 30, 34))
    ImageDraw.Draw(img).ellipse([300, 200, 550, 450], fill=(200, 80, 40))
    return img


@pytest.fixture(scope="module")
def rejecting_classifier(tmp_path_factory):
    """A classifier trained on two pages plus one reject class.

    Reject classes are ordinary prototype folders whose name starts with the
    reject prefix. That keeps the prototype-building code unchanged: what makes
    them special is only how classify() reports a win by one of them.
    """
    pytest.importorskip("torch", reason="DINOv2 page classifier needs torch")
    from page_classifier import BPERPagePrototypeClassifier

    root = _prototype_dir(
        tmp_path_factory.mktemp("protos"),
        pages={"pagina a": [_page_like(0), _page_like(0)],
               "pagina b": [_page_like(2), _page_like(2)]},
        rejects={f"{REJECT_PREFIX}-fuori-processo": [_not_a_page(), _not_a_page()]},
    )
    from page_classifier import _scan_dataset_images

    return BPERPagePrototypeClassifier(templates_dir=root, crop_roi=None, similarity_threshold=0.0,
                                       device="cpu", build_from=_scan_dataset_images(root))


@pytest.mark.slow
def test_a_reject_prototype_wins_instead_of_a_page(rejecting_classifier):
    """Without a reject class the classifier must pick a page, whatever it sees.

    Measured on real frames: 100% of negatives were assigned to a page, by
    construction rather than by error. A false positive consumes that page's slot
    for the whole job, so having somewhere to put a non-page is not a refinement.
    """
    label, _score = rejecting_classifier.classify(_not_a_page())

    assert label is None, f"un negativo e' stato etichettato {label!r}"


@pytest.mark.slow
def test_a_page_still_wins_when_reject_prototypes_exist(rejecting_classifier):
    label, _score = rejecting_classifier.classify(_page_like(0))

    assert label == "pagina a"


@pytest.mark.slow
def test_classify_reports_the_margin_over_the_runner_up(rejecting_classifier):
    """The margin is what the LLM fallback is gated on, so it must be reported.

    Accuracy alone cannot drive a hybrid decision: what matters is whether a given
    answer is separable from the next best one. classify_detailed() exposes that
    without changing the (label, score) contract five call sites already use.
    """
    result = rejecting_classifier.classify_detailed(_page_like(0))

    assert result.label == "pagina a"
    assert result.margin > 0.0
    assert result.runner_up != result.label


@pytest.mark.slow
def test_a_rejected_frame_is_reported_as_rejected_not_as_unknown(rejecting_classifier):
    """A frame that lost to a reject prototype is not the same as one below
    threshold: the first was actively recognised as a non-page, the second was
    simply not recognised. The caller needs to tell them apart to decide whether
    asking the LLM is worth a call."""
    result = rejecting_classifier.classify_detailed(_not_a_page())

    assert result.label is None
    assert result.rejected_by is not None
    assert result.rejected_by.startswith(REJECT_PREFIX)


def test_cache_is_stale_when_reject_classes_appear(tmp_path):
    """Adding a reject class changes what the classifier is, not just its data.

    The dataset hash covers the images, and adding a folder does change it, but the
    scoring behaviour changes too: the same query that previously had to pick a page
    can now be rejected. A cache built before reject classes existed must not be
    served against a configuration that has them, and the geometry string is where
    that is declared.
    """
    from page_classifier import embedding_geometry

    without = embedding_geometry(reject_classes=0)
    with_three = embedding_geometry(reject_classes=3)

    assert without != with_three


@pytest.mark.slow
def test_reject_classes_do_not_cost_page_recognition(classifier):
    """Adding reject prototypes must not disturb the pages.

    Measured while wiring this: reject classes alone leave reference recognition at
    9/9, while adding real crops to the *page* classes dropped it to 1/9. That is
    why the shipped prototypes carry reject classes and keep the nine references as
    the page prototypes. This test is the guard on the half that works.
    """
    misread = [
        screen
        for screen in SCREENS
        if classifier.classify(Image.open(_reference(screen)))[0] != screen
    ]

    assert misread == []


@pytest.mark.slow
def test_a_blank_desktop_is_rejected_by_a_named_class(classifier):
    """Before reject classes existed the only possible answer was a page or a
    below-threshold None. Naming which reject class won tells the caller the frame
    was recognised as a non-page rather than simply not recognised."""
    result = classifier.classify_detailed(Image.new("RGB", (1920, 1080), DESKTOP))

    assert result.label is None
    assert result.rejected_by is not None


# ------------------------------------------------- window inside an OS window (ADR 0050, point 9)

def test_an_unsure_whole_window_answer_does_not_read_a_remote_desktop_whole(monkeypatch: pytest.MonkeyPatch) -> None:
    # The model's answers are given: an unsure page for the whole remote desktop, the same page, no surer, for the
    # window found in it. The window does not fill the desktop, so the router reads the window and not the desktop.
    from page_classifier import Classification

    nested = (300, 200, 1500, 900)
    clf = object.__new__(BPERPagePrototypeClassifier)
    clf._disabled = False
    clf.model = object()
    clf._patch_detector = object()
    clf._os_viewport = None
    monkeypatch.setattr(clf, "classify_detailed", lambda _image: Classification("screen 4", 0.6, 0.5, "screen 5", None))
    monkeypatch.setattr(clf, "_sweep_content_box", lambda _image: (0.9, nested))
    monkeypatch.setattr(clf, "classify_detailed_aligned",
                        lambda _image, _sides=(): Classification("screen 4", 0.5, 0.5, "screen 5", None))
    monkeypatch.setattr("window_finder.frame_window", lambda _image, box: box)
    desktop = Image.new("RGB", (1920, 1080), (25, 68, 127))
    desktop.paste((240, 240, 248), nested)

    location = clf.locate_window(desktop, within_os_window=True)

    assert (location.rect, location.page) == (nested, "screen 4")


# ------------------------------------------------- browser window read without its toolbar (ADR 0050)

BROWSER = (1920, 1160)
VIEWPORT = (0, 88, 1920, 1160)  # the page under the browser's tabs and address bar


def _browser_classifier(monkeypatch: pytest.MonkeyPatch, whole: str | None, page: str | None) -> BPERPagePrototypeClassifier:
    """A classifier whose model answers are given: `whole` for the window with its toolbar, `page` for the page alone."""
    from page_classifier import Classification

    def answer(image: Image.Image) -> Classification:
        label = whole if image.size == BROWSER else page
        return Classification(label, 0.9 if label else 0.1, 0.5, "screen 5", None if label else "SCARTO-fuori-processo")

    clf = object.__new__(BPERPagePrototypeClassifier)
    clf._disabled = False
    clf.model = object()
    clf._patch_detector = object()
    clf._os_viewport = None
    monkeypatch.setattr(clf, "classify_detailed", answer)
    monkeypatch.setattr(clf, "_sweep_content_box", lambda _image: (0.9, VIEWPORT))
    monkeypatch.setattr("window_finder.frame_window", lambda _image, box: box)
    return clf


def _browser(page_colour: tuple[int, int, int] = (240, 240, 248)) -> Image.Image:
    window = Image.new("RGB", BROWSER, (32, 33, 36))
    window.paste(page_colour, VIEWPORT)
    return window


def test_a_browser_window_is_read_without_its_toolbar(monkeypatch: pytest.MonkeyPatch) -> None:
    # The head was trained on pages. With the toolbar above the page it names another view of the Elenco.
    clf = _browser_classifier(monkeypatch, whole="screen 2", page="screen 1")

    location = clf.locate_window(_browser(), within_os_window=True)

    assert (location.rect, location.page) == (VIEWPORT, "screen 1")


def test_a_browser_window_whose_page_is_no_view_is_not_named_from_its_toolbar(monkeypatch: pytest.MonkeyPatch) -> None:
    clf = _browser_classifier(monkeypatch, whole="screen 5", page=None)

    location = clf.locate_window(_browser(), within_os_window=True)

    assert (location.rect, location.page) == (VIEWPORT, None)


def test_the_same_browser_window_is_read_without_its_toolbar_and_without_a_new_search(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    clf = _browser_classifier(monkeypatch, whole="screen 2", page="screen 1")
    clf.locate_window(_browser(), within_os_window=True)
    sweeps: list[Image.Image] = []
    monkeypatch.setattr(clf, "_sweep_content_box", lambda image: sweeps.append(image) or (0.9, VIEWPORT))

    location = clf.locate_window(_browser((250, 250, 250)), within_os_window=True)  # another page, the same toolbar

    assert (location.rect, location.page, sweeps) == (VIEWPORT, "screen 1", [])


def test_a_full_screen_page_is_read_whole(monkeypatch: pytest.MonkeyPatch) -> None:
    clf = _browser_classifier(monkeypatch, whole="screen 1", page="screen 2")
    monkeypatch.setattr(clf, "_sweep_content_box", lambda image: (0.9, (0, 0, *image.size)))

    page = Image.new("RGB", BROWSER, (240, 240, 248))
    page.paste((0, 70, 90), (0, 0, 1920, 80))  # the page's own header: no toolbar above it

    location = clf.locate_window(page, within_os_window=True)

    assert (location.rect, location.page) == (None, "screen 1")


# ------------------------------------------------- reject-margin guard

def _stub_classifier(vectors: dict[str, list[float]], *, min_reject_margin: float) -> BPERPagePrototypeClassifier:
    torch = pytest.importorskip("torch")
    from page_classifier import Prototype

    clf = object.__new__(BPERPagePrototypeClassifier)
    clf._disabled = False
    clf._torch = torch
    clf._pages_without_table_sections = set()
    clf.similarity_threshold = 0.35
    clf.min_reject_margin = min_reject_margin
    clf.prototypes = {
        label: Prototype(label, torch.nn.functional.normalize(torch.tensor(vec, dtype=torch.float32), p=2, dim=0), 1)
        for label, vec in vectors.items()
    }
    clf._refresh_proto_matrix()
    return clf


def test_reject_margin_rejects_borderline_non_bper_frame_close_to_scarto():
    torch = pytest.importorskip("torch")
    vectors = {
        "screen 5": [1.0, 0.0, 0.0, 0.0],
        "screen 6": [0.99, 0.14, 0.0, 0.0],
        "SCARTO-altro-applicativo": [0.0, 0.0, 1.0, 0.0],
        "SCARTO-vuoto": [0.0, 0.0, 0.0, 1.0],
    }
    borderline = torch.nn.functional.normalize(torch.tensor([0.57, 0.0, 0.43, 0.0], dtype=torch.float32), p=2, dim=0)

    # Without reject-margin guard, this borderline frame scores ~0.391 (> 0.35) vs SCARTO ~0.362.
    unprotected = _stub_classifier(vectors, min_reject_margin=0.0)
    unprotected._compute_embedding = lambda _img: borderline
    assert unprotected.classify_detailed(Image.new("RGB", (64, 64), "white")).label == "screen 5"

    # With min_reject_margin=0.10, reject_margin (~0.029) < 0.10 -> rejected cleanly.
    protected = _stub_classifier(vectors, min_reject_margin=0.10)
    protected._compute_embedding = lambda _img: borderline
    result = protected.classify_detailed(Image.new("RGB", (64, 64), "white"))

    assert result.label is None
    assert result.rejected_by == "SCARTO-altro-applicativo"
    assert result.reject_margin is not None and 0.0 < result.reject_margin < 0.10


def test_reject_margin_keeps_close_pef_pages_when_far_from_scarto():
    torch = pytest.importorskip("torch")
    clf = _stub_classifier(
        {
            "screen 7": [1.0, 0.0, 0.0],
            "screen 8": [0.995, 0.10, 0.0],
            "SCARTO-altro-applicativo": [0.0, 0.0, 1.0],
        },
        min_reject_margin=0.10,
    )
    # Query matches screen 7 closely; screen 8 is right behind it (tiny inter-page margin),
    # yet both are well separated from SCARTO -> must still be accepted.
    clf._compute_embedding = lambda _img: clf.prototypes["screen 7"].embedding

    result = clf.classify_detailed(Image.new("RGB", (64, 64), "white"))

    assert result.label == "screen 7"
    assert result.rejected_by is None
    assert result.reject_margin is not None and result.reject_margin >= 0.10


def test_ml_page_router_passes_the_configured_reject_margin(monkeypatch: pytest.MonkeyPatch) -> None:
    import dinov3_router
    from llm_router import MLPageRouter

    captured: dict = {}

    def fake_clf(templates_dir: Path, **kwargs: object) -> object:
        captured.update(kwargs)
        return object()

    monkeypatch.setattr(dinov3_router, "DINOv3PageClassifier", fake_clf)
    MLPageRouter(TEMPLATES, min_reject_margin=4.0)

    assert captured["min_reject_margin"] == 4.0


@pytest.mark.slow
def test_all_reference_and_live_bper_screens_pass_default_reject_margin():
    pytest.importorskip("torch", reason="DINOv2 page classifier needs torch")
    from page_classifier import DEFAULT_CROP_ROI, DEFAULT_REJECT_MARGIN, DEFAULT_SIMILARITY_THRESHOLD

    clf = BPERPagePrototypeClassifier(
        templates_dir=TEMPLATES,
        crop_roi=DEFAULT_CROP_ROI,
        similarity_threshold=DEFAULT_SIMILARITY_THRESHOLD,
        min_reject_margin=DEFAULT_REJECT_MARGIN,
        device="cpu",
    )
    misread = [
        screen
        for screen in SCREENS
        if clf.classify(_as_worker_sees_it(_live_frame(_reference(screen))))[0] != screen
    ]
    assert misread == []
    notes = Path(__file__).parent / "fixtures/frames/no-tooltip/base-9a-chiuso.png"
    with Image.open(notes) as image:
        assert clf.classify(preprocess_for_ocr(image.convert("RGB")))[0] == "screen 9"
