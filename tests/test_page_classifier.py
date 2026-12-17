"""Offline page routing, framing and rejection at the classifier boundary."""

from pathlib import Path
from types import SimpleNamespace

import pytest
from PIL import Image, ImageDraw

from dinov3_router import ARTIFACT_NAME, DINOv3PageClassifier, EMPTY_FRAME, OUTSIDE_PROCESS
from screen_head import ARTIFACT_NAME as SCREEN_HEAD_NAME
from screen_recognizer import ARTIFACT_NAME as SCREEN_REFERENCES_NAME

TEMPLATES = Path(__file__).resolve().parents[1] / "src" / "edge-agent" / "assets" / "templates" / "bper"


def test_the_app_ships_only_the_catalog_and_current_router_assets():
    assert {path.name for path in TEMPLATES.rglob("*.json")} == {
        "prompts.json", ARTIFACT_NAME, SCREEN_HEAD_NAME, SCREEN_REFERENCES_NAME,
    }


def test_the_app_ships_no_reference_screenshots():
    images = [p.name for p in TEMPLATES.rglob("*") if p.suffix.lower() in {".png", ".jpg", ".jpeg", ".bmp"}]

    assert images == []


# ------------------------------------------------- window inside an OS window (ADR 0050, point 9)

def test_an_unsure_whole_window_answer_does_not_read_a_remote_desktop_whole(monkeypatch: pytest.MonkeyPatch) -> None:
    # The model's answers are given: an unsure page for the whole remote desktop, the same page, no surer, for the
    # window found in it. The window does not fill the desktop, so the router reads the window and not the desktop.
    from page_classifier import Classification

    nested = (300, 200, 1500, 900)
    clf = object.__new__(DINOv3PageClassifier)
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


def _browser_classifier(monkeypatch: pytest.MonkeyPatch, whole: str | None, page: str | None) -> DINOv3PageClassifier:
    """A classifier whose model answers are given: `whole` for the window with its toolbar, `page` for the page alone."""
    from page_classifier import Classification

    def answer(image: Image.Image) -> Classification:
        label = whole if image.size == BROWSER else page
        return Classification(label, 0.9 if label else 0.1, 0.5, "screen 5", None if label else "SCARTO-fuori-processo")

    clf = object.__new__(DINOv3PageClassifier)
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

def _head(*, reject: float, threshold: float = 0.10) -> DINOv3PageClassifier:
    """Supply fixed backbone features to a small linear head with two close page logits."""
    torch = pytest.importorskip("torch")
    clf = object.__new__(DINOv3PageClassifier)
    clf._disabled = False
    clf._torch = torch
    clf._threshold = threshold
    clf._centre = torch.zeros(2)
    clf._head_weight = torch.zeros((10, 2))
    clf._head_weight[8, 0] = 1.0
    clf._head_weight[4, 0] = 0.99
    clf._head_bias = torch.zeros(10)
    clf._head_bias[-1] = reject
    clf._pages_without_table_sections = {"screen 9"}
    clf._compute_embedding = lambda _image: torch.tensor([1.0, 0.0])
    return clf


def _window(bars: int = 2) -> Image.Image:
    image = Image.new("RGB", (865, 400), "white")
    draw = ImageDraw.Draw(image)
    for row in range(bars):
        top = 100 + 50 * row
        draw.rectangle((30, top, 825, top + 8), fill=(10, 33, 75))
    return image


def test_reject_margin_rejects_borderline_non_bper_frame_close_to_scarto():
    assert _head(reject=0.97, threshold=0.0).classify_detailed(_window()).label == "screen 9"

    result = _head(reject=0.97).classify_detailed(_window())

    assert result.label is None
    assert result.rejected_by is None
    assert result.reject_margin == pytest.approx(0.03)


def test_reject_margin_keeps_close_pef_pages_when_far_from_scarto():
    result = _head(reject=0.3).classify_detailed(_window())

    assert (result.label, result.runner_up, result.rejected_by) == ("screen 9", "screen 5", None)
    assert result.margin == pytest.approx(0.01)
    assert result.reject_margin == pytest.approx(0.7)


def test_a_rejected_frame_is_reported_as_rejected_not_as_unknown():
    result = _head(reject=1.1).classify_detailed(_window())

    assert (result.label, result.rejected_by) == (None, OUTSIDE_PROCESS)
    assert result.reject_margin == pytest.approx(-0.1)


def test_a_blank_desktop_is_rejected_by_a_named_class():
    result = _head(reject=0.0).classify_detailed(Image.new("RGB", (1920, 1080), "white"))

    assert (result.label, result.rejected_by) == (None, EMPTY_FRAME)


def test_an_extra_table_header_prevents_a_false_notes_verdict_on_wide_windows():
    clf = _head(reject=0.0)

    assert clf.classify(_window(bars=2))[0] == "screen 9"
    assert clf.classify(_window(bars=3))[0] is None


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


def test_frame_labelling_excludes_fragments_before_ranking_window_candidates():
    torch = pytest.importorskip("torch")
    transforms = pytest.importorskip("torchvision.transforms")
    clf = object.__new__(DINOv3PageClassifier)
    clf._disabled = False
    clf._torch = torch
    clf._T = transforms
    clf.device = torch.device("cpu")
    clf._patch_detector = torch.tensor([1.0, 0.0])
    # A perfect 6 x 6 match in the corner of a 32 x 32 grid is only a fragment.
    tokens = torch.zeros(32, 32, 2)
    tokens[:, :, 1] = 1.0
    tokens[:6, :6] = clf._patch_detector
    clf.model = SimpleNamespace(num_prefix_tokens=0, forward_features=lambda _tensor: tokens.view(1, -1, 2))
    frame = Image.new("RGB", (512, 512), "white")
    _, small = clf._sweep_content_box(frame)
    _, large = clf._sweep_content_box(frame, min_area_fraction=0.20)

    def area(rect):
        left, top, right, bottom = rect
        return (right - left) * (bottom - top)

    assert area(small) < 0.20 * 512 * 512 <= area(large)
