"""Per-practice workflow coverage as the operator moves between views."""

import json
from pathlib import Path
from typing import Any

import pytest

import app_paths
from extraction.fields import FIELD_KEYS
from page_registry import PageRegistry
from screen_workflow import WorkflowDefinition, WorkflowStateMachine


def step(key: str, tab: str, *, optional: bool = False) -> dict[str, Any]:
    return {
        "prototype_key": key,
        "practice_view": "detail",
        "optional": optional,
        "expected_fields": ["ndg"],
        "location": {"app_tab": tab, "navigator_step": None, "content_tab": None},
    }


def load_workflow(path: Path, applications: list[dict[str, Any]]) -> WorkflowDefinition:
    path.write_text(json.dumps({"schema_version": 1, "id": "practice", "applications": applications}),
                    encoding="utf-8")
    return WorkflowDefinition.load(path)


@pytest.fixture
def first_application() -> dict[str, Any]:
    return {"id": "first", "name": "Primo applicativo", "steps": [
        step("overview", "Scheda pratica"),
        step("tooltip", "Scheda pratica", optional=True),
        step("documents", "Scheda pratica"),
        step("notes", "Scheda note"),
    ]}


@pytest.fixture
def machine(tmp_path: Path, first_application: dict[str, Any]) -> WorkflowStateMachine:
    return WorkflowStateMachine(load_workflow(tmp_path / "workflow.json", [first_application]))


def test_completes_after_capturing_the_nominal_sequence(machine: WorkflowStateMachine) -> None:
    state = machine.initial_state()
    for key in ("overview", "tooltip", "documents", "notes"):
        state = machine.observe(state, key)
        observed = machine.snapshot(state)
        assert observed.current_step == key
        assert key not in observed.completed_steps
        assert observed.skipped_steps == ()
        state = machine.record_capture(state, key)

    progress = machine.snapshot(state)
    assert progress.status == "completed"
    assert progress.completed_steps == ("overview", "tooltip", "documents", "notes")
    assert progress.remaining_steps == ()
    assert progress.next_step is None


def test_marks_outstanding_intermediate_steps_when_jumping_forward(machine: WorkflowStateMachine) -> None:
    state = machine.observe(machine.initial_state(), "overview")
    state = machine.record_capture(state, "overview")
    state = machine.observe(state, "notes")

    progress = machine.snapshot(state)
    assert progress.current_step == "notes"
    assert progress.completed_steps == ("overview",)
    assert progress.skipped_steps == ("tooltip", "documents")
    assert progress.remaining_steps == ("tooltip", "documents", "notes")


def test_revisiting_an_earlier_step_preserves_coverage_and_skips(machine: WorkflowStateMachine) -> None:
    state = machine.record_capture(machine.initial_state(), "overview")
    state = machine.observe(state, "notes")
    state = machine.record_capture(state, "notes")
    state = machine.observe(state, "overview")

    progress = machine.snapshot(state)
    assert progress.current_step == "overview"
    assert progress.completed_steps == ("overview", "notes")
    assert progress.skipped_steps == ("tooltip", "documents")


def test_skipped_step_leaves_skip_list_after_capture(machine: WorkflowStateMachine) -> None:
    state = machine.record_capture(machine.initial_state(), "overview")
    state = machine.observe(state, "notes")
    state = machine.observe(state, "documents")
    state = machine.record_capture(state, "documents")

    progress = machine.snapshot(state)
    assert progress.completed_steps == ("overview", "documents")
    assert progress.skipped_steps == ("tooltip",)


@pytest.mark.parametrize("paused_at", ["overview", "documents", "notes"])
def test_pause_preserves_the_last_step_and_coverage(machine: WorkflowStateMachine, paused_at: str) -> None:
    state = machine.observe(machine.initial_state(), paused_at)
    state = machine.record_capture(state, paused_at)

    progress = machine.snapshot(machine.pause(state))
    assert progress.status == "paused"
    assert progress.active_application_id is None
    assert progress.current_step == paused_at
    assert progress.completed_steps == (paused_at,)
    assert progress.next_step is None


@pytest.mark.parametrize("resumed_at", ["overview", "documents", "notes"])
def test_can_resume_from_any_step(machine: WorkflowStateMachine, resumed_at: str) -> None:
    state = machine.observe(machine.initial_state(), "documents")
    state = machine.record_capture(state, "documents")
    state = machine.pause(state)

    progress = machine.snapshot(machine.observe(state, resumed_at))
    assert progress.status == "active"
    assert progress.active_application_id == "first"
    assert progress.current_step == resumed_at
    assert progress.completed_steps == ("documents",)


def test_late_capture_updates_coverage_without_moving_or_resuming(machine: WorkflowStateMachine) -> None:
    state = machine.observe(machine.initial_state(), "notes")
    state = machine.pause(state)

    progress = machine.snapshot(machine.record_capture(state, "overview"))
    assert progress.status == "paused"
    assert progress.current_step == "notes"
    assert progress.completed_steps == ("overview",)


def test_two_practices_keep_independent_progress(machine: WorkflowStateMachine) -> None:
    first = machine.observe(machine.initial_state(), "notes")
    second = machine.observe(machine.initial_state(), "overview")
    second = machine.record_capture(second, "overview")

    assert machine.snapshot(first).current_step == "notes"
    assert machine.snapshot(first).completed_steps == ()
    assert machine.snapshot(second).current_step == "overview"
    assert machine.snapshot(second).completed_steps == ("overview",)


def test_open_optional_view_keeps_workflow_active(machine: WorkflowStateMachine) -> None:
    state = machine.initial_state()
    for key in ("overview", "documents", "notes"):
        state = machine.record_capture(state, key)

    progress = machine.snapshot(state)
    assert progress.status == "active"
    assert progress.remaining_steps == ("tooltip",)


def test_marking_optional_view_unavailable_allows_completion(machine: WorkflowStateMachine) -> None:
    state = machine.initial_state()
    for key in ("overview", "documents", "notes"):
        state = machine.record_capture(state, key)
    state = machine.set_available(state, "tooltip", False)

    progress = machine.snapshot(state)
    assert progress.status == "completed"
    assert progress.unavailable_steps == ("tooltip",)
    assert progress.skipped_steps == ()


def test_reopening_a_completed_step_restores_work_to_do(machine: WorkflowStateMachine) -> None:
    state = machine.initial_state()
    for key in ("overview", "tooltip", "documents", "notes"):
        state = machine.record_capture(state, key)

    progress = machine.snapshot(machine.reopen(state, "documents"))
    assert progress.status == "active"
    assert progress.completed_steps == ("overview", "tooltip", "notes")
    assert progress.remaining_steps == ("documents",)


def test_suggests_a_mandatory_view_before_an_optional_view_at_equal_distance(
    machine: WorkflowStateMachine,
) -> None:
    state = machine.observe(machine.initial_state(), "overview")
    state = machine.record_capture(state, "overview")

    assert machine.snapshot(state).next_step == "documents"


def test_suggests_a_nearby_optional_view_before_a_distant_mandatory_view(machine: WorkflowStateMachine) -> None:
    state = machine.record_capture(machine.initial_state(), "overview")
    state = machine.observe(state, "documents")
    state = machine.record_capture(state, "documents")

    assert machine.snapshot(state).next_step == "tooltip"


def test_adds_a_second_application_through_configuration(
    tmp_path: Path, first_application: dict[str, Any],
) -> None:
    second_application = {"id": "second", "name": "Secondo applicativo", "steps": [
        step("review", "Scheda verifica"),
    ]}
    workflow = load_workflow(tmp_path / "workflow.json", [first_application, second_application])
    machine = WorkflowStateMachine(workflow)
    state = machine.initial_state()
    for key in ("overview", "tooltip", "documents", "notes"):
        state = machine.observe(state, key)
        state = machine.record_capture(state, key)

    first = machine.snapshot(state)
    assert first.active_application_id == "first"
    assert first.next_step == "review"
    state = machine.observe(state, "review")
    second = machine.snapshot(state)
    assert second.active_application_id == "second"
    assert second.current_step == "review"
    assert second.completed_steps == ("overview", "tooltip", "documents", "notes")
    assert machine.snapshot(machine.record_capture(state, "review")).status == "completed"


def test_rejects_a_prototype_key_shared_by_multiple_steps(
    tmp_path: Path, first_application: dict[str, Any],
) -> None:
    second_application = {"id": "second", "name": "Secondo applicativo", "steps": [
        step("overview", "Scheda verifica"),
    ]}

    with pytest.raises(ValueError):
        load_workflow(tmp_path / "workflow.json", [first_application, second_application])


def test_reads_how_an_application_is_told_from_its_text(tmp_path: Path, first_application: dict[str, Any]) -> None:
    first_application["recognition"] = {
        "shows": {"all": ["Scheda pratica"]},
        "pages": [{"step": "notes", "shows": {"all": ["Note"]}}],
    }

    [application] = load_workflow(tmp_path / "workflow.json", [first_application]).applications

    assert application.recognition is not None
    assert (application.recognition.id, [page.step for page in application.recognition.pages]) == ("first", ["notes"])


def test_an_application_without_recognition_rules_has_none(tmp_path: Path, first_application: dict[str, Any]) -> None:
    [application] = load_workflow(tmp_path / "workflow.json", [first_application]).applications

    assert application.recognition is None


def test_rejects_a_recognition_rule_for_a_page_that_is_not_a_step(
    tmp_path: Path, first_application: dict[str, Any],
) -> None:
    first_application["recognition"] = {
        "shows": {"all": ["Scheda pratica"]},
        "pages": [{"step": "missing", "shows": {"all": ["Note"]}}],
    }

    with pytest.raises(ValueError):
        load_workflow(tmp_path / "workflow.json", [first_application])


def test_the_installed_workflow_tells_its_application_from_the_text() -> None:
    [application] = WorkflowDefinition.load(app_paths.app_dir() / "assets" / "workflow.json").applications

    assert application.recognition is not None
    # One rule for each page the router names: the views of a page are told by text_views.py.
    assert [page.step for page in application.recognition.pages] == ["screen 1", "screen 4", "screen 5", "screen 9"]


def test_installed_workflow_matches_the_page_registry() -> None:
    workflow = WorkflowDefinition.load(app_paths.app_dir() / "assets" / "workflow.json")
    registry = PageRegistry.load(app_paths.templates_dir() / "prompts.json")

    assert [app.id for app in workflow.applications] == ["bper-pef"]
    steps = workflow.applications[0].steps
    assert [step.prototype_key for step in steps] == [page.template for page in registry.acquirable("ml")]
    assert {field for step in steps for field in step.expected_fields} <= set(FIELD_KEYS)
