"""The whole-screen examples shipped with the desktop are the ones its router can read (ADR 0067)."""

from collections import Counter

import pytest

import app_paths
from dinov3_router import DIMENSION, screen_geometry
from screen_recognizer import ARTIFACT_NAME, NEIGHBOURS, ScreenReferences, read_references
from screen_workflow import load_installed_workflow


@pytest.fixture(scope="module")
def shipped() -> ScreenReferences:
    return read_references(app_paths.templates_dir() / ARTIFACT_NAME, screen_geometry())


def test_the_shipped_examples_are_read_at_the_geometry_of_the_router(shipped: ScreenReferences) -> None:
    assert shipped.embeddings.shape[1] == DIMENSION


def test_the_shipped_examples_show_only_pages_of_the_process_or_other_programs(shipped: ScreenReferences) -> None:
    pages = {
        (application.id, step.prototype_key)
        for application in load_installed_workflow().applications for step in application.steps
    }

    assert set(shipped.identities) - {(None, None)} <= pages
    assert (None, None) in shipped.identities


def test_every_shipped_identity_has_enough_examples_to_win_a_vote(shipped: ScreenReferences) -> None:
    assert min(Counter(shipped.identities).values()) > NEIGHBOURS // 2
