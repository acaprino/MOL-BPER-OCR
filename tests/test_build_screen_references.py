"""The whole-screen examples are built from folders of screenshots (ADR 0067)."""

from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from screen_identity import ScreenIdentity
from screen_workflow import load_installed_workflow
from tools.build_screen_references import OTHER_FOLDER, build

GEOMETRY = {"backbone": "timm/test", "backbone_revision": "r1", "width": 512}
COLOURS = {"screen 5": (200, 30, 30), "screen 9": (30, 200, 30), OTHER_FOLDER: (30, 30, 200)}


def _embed(image: Image.Image) -> np.ndarray:
    """A stand-in for the backbone: the mean colour of the screenshot."""
    return np.asarray(image.convert("RGB"), dtype=np.float32).reshape(-1, 3).mean(axis=0)


def _shot(path: Path, colour: tuple[int, int, int]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (64, 36), colour).save(path)


def _tree(root: Path) -> Path:
    for index in range(3):
        _shot(root / "bper-pef" / "screen 5" / f"fidi-{index}.png", COLOURS["screen 5"])
        _shot(root / "bper-pef" / "screen 9" / f"note-{index}.png", COLOURS["screen 9"])
        _shot(root / OTHER_FOLDER / f"word-{index}.png", COLOURS[OTHER_FOLDER])
    return root


def test_every_screenshot_becomes_an_example_of_the_page_its_folder_names(tmp_path: Path) -> None:
    references = build(_tree(tmp_path), _embed, GEOMETRY, load_installed_workflow())

    assert len(references.identities) == 9
    assert references.match(_embed(Image.new("RGB", (64, 36), (190, 40, 40)))).identity == ScreenIdentity("bper-pef", "screen 5")


def test_screenshots_of_other_programs_name_no_application(tmp_path: Path) -> None:
    references = build(_tree(tmp_path), _embed, GEOMETRY, load_installed_workflow())

    assert references.match(_embed(Image.new("RGB", (64, 36), (40, 40, 190)))).identity == ScreenIdentity()


def test_a_screenshot_directly_under_its_application_names_no_page(tmp_path: Path) -> None:
    for index in range(3):
        _shot(_tree(tmp_path) / "bper-pef" / f"home-{index}.png", (240, 240, 20))

    references = build(tmp_path, _embed, GEOMETRY, load_installed_workflow())

    assert references.match(_embed(Image.new("RGB", (64, 36), (240, 240, 20)))).identity == ScreenIdentity("bper-pef")


@pytest.mark.parametrize("folder", ["bper-pfe/screen 5", "bper-pef/screen5", "bper-pef/screen 5/deeper"],
                         ids=["application", "page", "nesting"])
def test_a_folder_that_names_no_application_or_page_of_the_process_is_refused(tmp_path: Path, folder: str) -> None:
    _shot(_tree(tmp_path) / folder / "shot.png", (1, 2, 3))

    with pytest.raises(ValueError, match="shot.png"):
        build(tmp_path, _embed, GEOMETRY, load_installed_workflow())


def test_a_folder_without_screenshots_is_refused(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        build(tmp_path, _embed, GEOMETRY, load_installed_workflow())


def test_a_page_with_too_few_examples_to_ever_win_the_vote_is_refused(tmp_path: Path) -> None:
    (_tree(tmp_path) / "bper-pef" / "screen 9" / "note-2.png").unlink()

    with pytest.raises(ValueError, match="bper-pef/screen 9"):
        build(tmp_path, _embed, GEOMETRY, load_installed_workflow())


def test_a_screenshot_that_cannot_be_embedded_is_refused(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="could not be embedded"):
        build(_tree(tmp_path), lambda image: None, GEOMETRY, load_installed_workflow())
