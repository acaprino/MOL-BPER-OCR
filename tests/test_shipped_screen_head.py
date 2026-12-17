"""The screen head shipped with the desktop is one its router can read, and names only the process (ADR 0071)."""

import pytest

import app_paths
from dinov3_router import DIMENSION, screen_geometry
from screen_head import ARTIFACT_NAME, ScreenHead, read_head
from screen_workflow import load_installed_workflow


@pytest.fixture(scope="module")
def shipped() -> ScreenHead:
    return read_head(app_paths.templates_dir() / ARTIFACT_NAME, screen_geometry())


def test_the_shipped_head_reads_tokens_of_the_router(shipped: ScreenHead) -> None:
    assert shipped.classifier.centre.shape == (DIMENSION,)


def test_the_shipped_head_names_only_the_process_or_other_programs(shipped: ScreenHead) -> None:
    workflow = load_installed_workflow()
    pages = {(application.id, step.prototype_key) for application in workflow.applications
             for step in application.steps}
    applications = {(application.id, None) for application in workflow.applications}

    assert shipped.identities[0] == (None, None)
    assert set(shipped.identities[1:]) <= pages | applications


def test_the_shipped_head_asks_for_a_visible_share_of_the_screen(shipped: ScreenHead) -> None:
    assert 0.05 < shipped.min_share < 0.5
