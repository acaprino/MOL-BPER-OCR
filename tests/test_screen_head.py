"""What a whole screen shows, read from its patch tokens by a trained head (screen_head.py, ADR 0071)."""

import base64
import json
from pathlib import Path

import numpy as np
import pytest

from screen_head import Classifier, ScreenHead, read_head, write_head
from screen_identity import ScreenIdentity

GEOMETRY = {"backbone": "test", "width": 512}
GRID = (10, 20)
IDENTITIES = ((None, None), ("bper-pef", "screen 1"), ("bper-pef", "screen 5"), ("bper-pef", None), ("as400", None))


def _head(min_share: float = 0.1) -> ScreenHead:
    """A head over five-dimensional tokens that reads the class a token names."""
    size = len(IDENTITIES)
    layer = (10 * np.eye(size, dtype=np.float32), np.zeros(size, np.float32))
    return ScreenHead(Classifier(np.zeros(size, np.float32), 1.0, (layer,)), IDENTITIES, min_share)


def _screen(label: int, rows: slice = slice(2, 8), columns: slice = slice(4, 16)) -> np.ndarray:
    """Tokens of an extraneous screen with a window of patches of class `label` in it."""
    classes = np.zeros(GRID, dtype=int)
    classes[rows, columns] = label
    return np.eye(len(IDENTITIES), dtype=np.float32)[classes.reshape(-1)]


def test_window_of_a_page_names_its_application_and_page():
    assert _head().read(_screen(2), GRID).identity == ScreenIdentity("bper-pef", "screen 5")


def test_page_box_is_the_window_as_fractions_of_the_screen():
    reading = _head().read(_screen(1), GRID)
    assert reading.box == pytest.approx((0.2, 0.2, 0.8, 0.8))
    assert reading.share == pytest.approx(0.36)


def test_screen_without_a_window_of_the_process_is_extraneous():
    reading = _head().read(_screen(0), GRID)
    assert reading.identity == ScreenIdentity() and reading.box is None


def test_few_scattered_patches_do_not_make_a_screen_of_the_process():
    tokens = _screen(2, rows=slice(0, 1), columns=slice(0, 5))  # 5 of 200 patches
    assert _head(min_share=0.1).read(tokens, GRID).identity == ScreenIdentity()


def test_screen_of_an_application_outside_its_catalogue_names_no_page():
    assert _head().read(_screen(3), GRID).identity == ScreenIdentity("bper-pef")


def test_another_application_is_named_by_its_own_class():
    assert _head().read(_screen(4), GRID).identity == ScreenIdentity("as400")


def test_page_is_the_one_most_patches_of_the_process_name():
    tokens = _screen(2)
    tokens[:3] = np.eye(len(IDENTITIES), dtype=np.float32)[1]
    assert _head().read(tokens, GRID).identity == ScreenIdentity("bper-pef", "screen 5")


def test_hidden_layer_is_applied_with_a_relu_between_layers():
    first = (np.array([[1.0, 0.0], [-1.0, 0.0]], np.float32), np.zeros(2, np.float32))
    second = (np.array([[5.0, 0.0], [0.0, 5.0]], np.float32), np.zeros(2, np.float32))
    classifier = Classifier(np.zeros(2, np.float32), 1.0, (first, second))
    probabilities = classifier.probabilities(np.array([[2.0, 0.0], [-2.0, 0.0]], np.float32))
    assert probabilities.argmax(axis=1).tolist() == [0, 1]


def test_written_head_reads_as_before(tmp_path):
    write_head(tmp_path / "head.json", _head(0.25), GEOMETRY, {"note": "test"})
    head = read_head(tmp_path / "head.json", GEOMETRY)
    assert head.min_share == 0.25 and head.identities == IDENTITIES
    assert head.read(_screen(1), GRID).identity == ScreenIdentity("bper-pef", "screen 1")


def test_head_of_another_geometry_is_refused(tmp_path):
    write_head(tmp_path / "head.json", _head(), GEOMETRY, {})
    with pytest.raises(ValueError):
        read_head(tmp_path / "head.json", {**GEOMETRY, "width": 448})


def _packed(values: np.ndarray) -> dict:
    """An array as the artifact stores it, its bytes matching its shape."""
    raw = np.ascontiguousarray(values, dtype=np.float32)
    return {"shape": list(raw.shape), "float32": base64.b64encode(raw.tobytes()).decode("ascii")}


def _damage(tmp_path, change) -> None:
    write_head(tmp_path / "head.json", _head(), GEOMETRY, {})
    data = json.loads((tmp_path / "head.json").read_text(encoding="utf-8"))
    change(data)
    (tmp_path / "head.json").write_text(json.dumps(data), encoding="utf-8")


@pytest.mark.parametrize("change", [
    lambda data: data["layers"][0]["weight"].update(shape=[5, 4]),
    lambda data: data["layers"][0].update(weight=_packed(np.zeros((5, 4)))),  # reads tokens of another width
    lambda data: data.update(identities=data["identities"][:-1]),
    lambda data: data.update(identities=[["bper-pef", None], *data["identities"][1:]]),  # no extraneous class
    lambda data: data["identities"].__setitem__(1, [None, "screen 1"]),  # a page without its application
    lambda data: data.update(min_share=0.0),
    lambda data: data.pop("layers"),
], ids=["layer-shape", "layer-width", "fewer-identities", "first-not-extraneous", "page-without-application",
        "no-threshold", "no-layers"])
def test_damaged_head_is_refused(tmp_path, change):
    _damage(tmp_path, change)
    with pytest.raises(ValueError):
        read_head(tmp_path / "head.json", GEOMETRY)


def test_missing_head_is_refused(tmp_path):
    with pytest.raises(ValueError):
        read_head(tmp_path / "absent.json", GEOMETRY)


def _compact_head() -> ScreenHead:
    from dataclasses import replace
    from screen_head import CompactReadout

    weights = np.zeros((2, len(IDENTITIES)), dtype=np.float32)
    weights[0, 3] = 1.0
    return replace(_head(), compact=CompactReadout((1, 2), weights, np.zeros(2, np.float32), 0.55))


def _ambiguous(label: int = 1, columns: slice = slice(4, 16)) -> np.ndarray:
    tokens = _screen(3, columns=columns)
    tokens.reshape(*GRID, -1)[2, columns] = np.eye(len(IDENTITIES), dtype=np.float32)[label]
    return tokens


def test_compact_readout_restores_an_ambiguous_list_without_moving_its_box(tmp_path: Path) -> None:
    tokens = _ambiguous()
    original = _head().read(tokens, GRID)
    assert original.identity == ScreenIdentity("bper-pef")
    path = tmp_path / "head.json"
    write_head(path, _compact_head(), GEOMETRY, {})
    result = read_head(path, GEOMETRY).read(tokens, GRID)
    assert result.identity == ScreenIdentity("bper-pef", "screen 1")
    assert result.box == original.box and result.share == original.share


@pytest.mark.parametrize("columns", [slice(1, 16), slice(1, 19), slice(0, 20)])
def test_at_or_above_45_percent_the_ambiguous_page_stays_unchanged(columns: slice) -> None:
    tokens = _ambiguous(columns=columns)
    assert _compact_head().read(tokens, GRID) == _head().read(tokens, GRID)


def test_scattered_votes_cannot_reclassify_a_large_box_with_a_low_share() -> None:
    tokens = _ambiguous(columns=slice(0, 20)).reshape(*GRID, -1)
    tokens[3:8:2] = np.eye(len(IDENTITIES), dtype=np.float32)[0]
    tokens = tokens.reshape(-1, len(IDENTITIES))
    base = _head().read(tokens, GRID)
    assert base.share < .45 and base.box == (0., .2, 1., .7)
    assert _compact_head().read(tokens, GRID) == base


def test_compact_readout_cannot_replace_a_named_page() -> None:
    tokens = _screen(2)
    assert _compact_head().read(tokens, GRID) == _head().read(tokens, GRID)


def test_compact_readout_requires_agreement_with_the_next_patch_class() -> None:
    assert _compact_head().read(_ambiguous(label=2), GRID).identity == ScreenIdentity("bper-pef")


def test_compact_readout_cannot_admit_another_application() -> None:
    tokens = _screen(4)
    assert _compact_head().read(tokens, GRID) == _head().read(tokens, GRID)


def test_compact_readout_does_not_override_low_support() -> None:
    tokens = _ambiguous(columns=slice(5, 7))
    assert _compact_head().read(tokens, GRID).identity == ScreenIdentity()


@pytest.mark.parametrize("damage", [
    {"indices": [0, 2]}, {"indices": [1, 1]}, {"indices": [1, 3]},
    {"indices": [-1, 2]}, {"indices": [1, 9]}, {"min_score": -1},
    {"bias": _packed(np.zeros(1))}, {"weights": _packed(np.zeros((2, 6)))},
])
def test_bad_compact_weights_disable_the_whole_artifact(tmp_path: Path, damage: dict) -> None:
    path = tmp_path / "head.json"
    write_head(path, _compact_head(), GEOMETRY, {})
    data = json.loads(path.read_text(encoding="utf-8"))
    data["compact"].update(damage)
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError):
        read_head(path, GEOMETRY)
