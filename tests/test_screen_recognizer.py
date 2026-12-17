"""A whole screen is named by the examples it most resembles (ADR 0071)."""

from pathlib import Path
from typing import Any

import numpy as np
import pytest

from screen_identity import ScreenIdentity
from screen_recognizer import NEIGHBOURS, ScreenReferences, read_references, write_references

GEOMETRY = {"backbone": "timm/test", "backbone_revision": "r1", "width": 512}
FIDI = ("bper-pef", "screen 5")
NOTE = ("bper-pef", "screen 9")
OTHER = (None, None)
DIMENSION = 8


def _near(axis: int, offset: float = 0.0, lean: int | None = None) -> np.ndarray:
    """A vector along one axis, leaning a little towards another."""
    vector = np.zeros(DIMENSION, dtype=np.float32)
    vector[axis] = 1.0
    vector[lean if lean is not None else (axis + 3) % DIMENSION] = offset
    return vector


def _references() -> ScreenReferences:
    """Five examples each of two PEF pages and of other programs, one cluster per axis."""
    embeddings = np.stack([_near(axis, 0.02 * step) for axis in (0, 1, 2) for step in range(NEIGHBOURS)])
    identities = [identity for identity in (FIDI, NOTE, OTHER) for _ in range(NEIGHBOURS)]
    return ScreenReferences(embeddings, identities, GEOMETRY)


def test_a_screen_is_named_by_the_examples_it_resembles() -> None:
    match = _references().match(_near(1, 0.05))

    assert match.identity == ScreenIdentity("bper-pef", "screen 9")
    assert match.votes == NEIGHBOURS


def test_a_screen_that_resembles_other_programs_names_no_application() -> None:
    assert _references().match(_near(2, 0.05)).identity == ScreenIdentity()


def test_an_even_vote_goes_to_the_closer_examples() -> None:
    embeddings = np.stack([_near(0), _near(0, 0.01), _near(1), _near(1, 0.01), _near(2)])
    references = ScreenReferences(embeddings, [NOTE, NOTE, FIDI, FIDI, OTHER], GEOMETRY)

    match = references.match(_near(1, 0.4, lean=0))  # between the two pages, nearer the second

    assert match.identity == ScreenIdentity("bper-pef", "screen 5")
    assert match.votes == 2


def test_fewer_examples_than_neighbours_still_answer() -> None:
    references = ScreenReferences(np.stack([_near(0), _near(1), _near(2)]), [FIDI, NOTE, OTHER], GEOMETRY)

    assert references.match(_near(0, 0.1)).identity == ScreenIdentity("bper-pef", "screen 5")


def test_the_match_reports_how_close_the_nearest_example_is() -> None:
    references = _references()

    assert references.match(_near(0)).similarity > references.match(_near(0, 0.8, lean=1)).similarity


def test_an_embedding_of_another_dimension_is_refused() -> None:
    with pytest.raises(ValueError, match="dimension"):
        _references().match(np.ones(DIMENSION + 1, dtype=np.float32))


def test_references_written_to_a_file_answer_as_before(tmp_path: Path) -> None:
    references = _references()
    path = tmp_path / "screen-references.json"

    write_references(path, references)

    read, written = read_references(path, GEOMETRY).match(_near(1, 0.05)), references.match(_near(1, 0.05))
    assert (read.identity, read.votes) == (written.identity, written.votes)
    assert read.similarity == pytest.approx(written.similarity, abs=1e-3)  # stored as half floats


def test_references_of_another_backbone_or_width_are_refused(tmp_path: Path) -> None:
    path = tmp_path / "screen-references.json"
    write_references(path, _references())

    with pytest.raises(ValueError, match="geometr"):
        read_references(path, {**GEOMETRY, "width": 448})


@pytest.mark.parametrize("change", [
    {"examples": [0, 1]},
    {"examples": [0] * 14 + [7]},
    {"labels": []},
    {"labels": [["bper-pef"], ["bper-pef", "screen 9"], [None, None]]},
    {"labels": [[None, "screen 5"], ["bper-pef", "screen 9"], [None, None]]},
    {"embeddings": "not base64"},
    {"dimension": 0},
], ids=["count", "unknown-label", "no-labels", "short-label", "page-without-application", "payload", "dimension"])
def test_a_damaged_references_file_is_refused(tmp_path: Path, change: dict[str, Any]) -> None:
    import json

    path = tmp_path / "screen-references.json"
    write_references(path, _references())
    path.write_text(json.dumps({**json.loads(path.read_text(encoding="utf-8")), **change}), encoding="utf-8")

    with pytest.raises(ValueError):
        read_references(path, GEOMETRY)


def test_references_without_examples_are_refused() -> None:
    with pytest.raises(ValueError):
        ScreenReferences(np.zeros((0, DIMENSION), dtype=np.float32), [], GEOMETRY)


def test_examples_that_are_not_finite_are_refused() -> None:
    embeddings = np.stack([_near(0), _near(1)])
    embeddings[0, 0] = np.nan

    with pytest.raises(ValueError):
        ScreenReferences(embeddings, [FIDI, NOTE], GEOMETRY)
