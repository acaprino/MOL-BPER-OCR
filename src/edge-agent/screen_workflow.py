"""Screen workflow catalogue and pure per-practice transitions."""

from __future__ import annotations

import json
import logging
from collections.abc import Collection
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any, Literal

import app_paths
from extraction.normalization import is_nullish, safe_field
from screen_identity import ApplicationRule, read_application


logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class WorkflowLocation:
    app_tab: str | None
    navigator_step: str | None
    content_tab: str | None


@dataclass(frozen=True)
class WorkflowStep:
    prototype_key: str
    practice_view: Literal["list", "detail"]
    optional: bool
    expected_fields: tuple[str, ...]
    location: WorkflowLocation
    required_fields: tuple[str, ...] = ()


def missing_required_fields(result: dict[str, Any], required: tuple[str, ...]) -> list[str]:
    fields = result.get("fields") or {}
    return [key for key in required if is_nullish(safe_field(fields, key)["value"])]


@dataclass(frozen=True)
class WorkflowApplication:
    id: str
    name: str
    steps: tuple[WorkflowStep, ...]
    recognition: ApplicationRule | None = None  # how its screens are told from their text (ADR 0050)


@dataclass(frozen=True)
class WorkflowDefinition:
    id: str
    applications: tuple[WorkflowApplication, ...]
    revision: int = 1
    transitions: tuple[tuple[str, str], ...] = ()

    def step_for(self, prototype_key: str) -> WorkflowStep | None:
        return next((step for app in self.applications for step in app.steps
                     if step.prototype_key.casefold() == prototype_key.casefold()), None)

    @classmethod
    def load(cls, path: Path) -> WorkflowDefinition:
        data = json.loads(path.read_text(encoding="utf-8"))
        if type(data["schema_version"]) is not int or data["schema_version"] != 1:
            raise ValueError("Unsupported workflow schema version")
        applications = tuple(_read_application(application) for application in _entries(data["applications"]))
        application_ids = {application.id.casefold() for application in applications}
        keys = [step.prototype_key.casefold() for application in applications for step in application.steps]
        if len(application_ids) != len(applications) or len(set(keys)) != len(keys):
            raise ValueError("Duplicate application ID or prototype key")
        revision = data.get("revision", 1)
        if not isinstance(revision, int) or isinstance(revision, bool) or revision < 1:
            raise ValueError("Invalid workflow revision")
        raw_transitions = data.get("transitions", [])
        if not isinstance(raw_transitions, list) or any(
            not isinstance(edge, list) or len(edge) != 2 for edge in raw_transitions
        ):
            raise ValueError("Invalid workflow transitions")
        transitions = tuple((_text(source).casefold(), _text(target).casefold())
                            for source, target in raw_transitions)
        if len(set(transitions)) != len(transitions) or any(
            source == target or source not in keys or target not in keys
            for source, target in transitions
        ):
            raise ValueError("Invalid workflow transition")
        return cls(_text(data["id"]), applications, revision, transitions)


def load_installed_workflow() -> WorkflowDefinition:
    asset_dirs = (app_paths.app_dir() / "assets", app_paths.bundled_assets_dir())
    for directory in dict.fromkeys(asset_dirs):
        path = directory / "workflow.json"
        try:
            return WorkflowDefinition.load(path)
        except (OSError, ValueError, KeyError, TypeError) as exc:
            logger.warning("Cannot load workflow from %s: %s", path, exc)
    return WorkflowDefinition("", ())


def _entries(value: Any) -> list:
    if not isinstance(value, list) or not value:
        raise ValueError("Expected a non-empty array")
    return value


def _text(value: Any) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Expected non-empty text")
    return value.strip()


def _read_application(data: dict[str, Any]) -> WorkflowApplication:
    application_id = _text(data["id"])
    steps = tuple(_read_step(step) for step in _entries(data["steps"]))
    recognition = read_application(application_id, data["recognition"]) if "recognition" in data else None
    keys = {step.prototype_key.casefold() for step in steps}
    if recognition is not None and any(page.step.casefold() not in keys for page in recognition.pages):
        raise ValueError("A recognition rule names a page that is not a step of its application")
    return WorkflowApplication(application_id, _text(data["name"]), steps, recognition)


def _read_step(data: dict[str, Any]) -> WorkflowStep:
    role, optional = data["practice_view"], data["optional"]
    fields = data["expected_fields"]
    if role not in ("list", "detail") or type(optional) is not bool or not isinstance(fields, list):
        raise ValueError("Invalid workflow step")
    location = WorkflowLocation(**data["location"])
    for label in (location.app_tab, location.navigator_step, location.content_tab):
        if label is not None:
            _text(label)
    key = _text(data["prototype_key"])
    if key.upper().startswith("SCARTO"):
        raise ValueError("Reject prototypes cannot be workflow steps")
    required = data.get("required_fields", [])
    if not isinstance(required, list) or not set(required) <= set(fields):
        raise ValueError("Required fields must be among the expected fields")
    return WorkflowStep(key, role, optional, tuple(_text(field) for field in fields), location, tuple(required))


@dataclass(frozen=True)
class WorkflowState:
    current_step: str | None = None
    furthest_index: int = -1
    completed_steps: frozenset[str] = frozenset()
    unavailable_steps: frozenset[str] = frozenset()
    paused: bool = False


@dataclass(frozen=True)
class WorkflowSnapshot:
    status: Literal["active", "paused", "completed"]
    active_application_id: str | None
    current_step: str | None
    completed_steps: tuple[str, ...]
    skipped_steps: tuple[str, ...]
    remaining_steps: tuple[str, ...]
    unavailable_steps: tuple[str, ...]
    next_step: str | None


class WorkflowStateMachine:
    """Track only observations and accepted work for one practice at a time."""

    def __init__(
        self, workflow: WorkflowDefinition, *, prototype_keys: Collection[str] | None = None,
    ) -> None:
        self._steps: dict[str, WorkflowStep] = {}
        self._application_ids: dict[str, str] = {}
        for application in workflow.applications:
            for step in application.steps:
                key = step.prototype_key
                if prototype_keys is None or key in prototype_keys:
                    self._steps[key] = step
                    self._application_ids[key] = application.id
        self._indices = {key: index for index, key in enumerate(self._steps)}

    def initial_state(self) -> WorkflowState:
        return WorkflowState()

    def observe(self, state: WorkflowState, prototype_key: str) -> WorkflowState:
        return replace(state, current_step=prototype_key, paused=False,
                       furthest_index=max(state.furthest_index, self._indices[prototype_key]))

    def pause(self, state: WorkflowState) -> WorkflowState:
        return replace(state, paused=True)

    def record_capture(self, state: WorkflowState, prototype_key: str) -> WorkflowState:
        return replace(state, completed_steps=state.completed_steps | {prototype_key},
                       unavailable_steps=state.unavailable_steps - {prototype_key},
                       furthest_index=max(state.furthest_index, self._indices[prototype_key]))

    def set_available(self, state: WorkflowState, prototype_key: str, available: bool) -> WorkflowState:
        if not self._steps[prototype_key].optional or prototype_key in state.completed_steps:
            return state
        unavailable = state.unavailable_steps
        return replace(state, unavailable_steps=(
            unavailable - {prototype_key} if available else unavailable | {prototype_key}
        ))

    def reopen(self, state: WorkflowState, prototype_key: str) -> WorkflowState:
        return replace(state, completed_steps=state.completed_steps - {prototype_key})

    def snapshot(self, state: WorkflowState) -> WorkflowSnapshot:
        current = state.current_step
        remaining = tuple(key for key in self._steps
                          if key not in state.completed_steps and key not in state.unavailable_steps)
        status: Literal["active", "paused", "completed"] = "active"
        if state.paused:
            status = "paused"
        elif self._steps and not remaining:
            status = "completed"
        next_step = None
        if remaining and not state.paused:
            next_step = min(remaining, key=lambda key: self._priority(current, key))
        return WorkflowSnapshot(
            status=status,
            active_application_id=self._application_ids[current] if current and not state.paused else None,
            current_step=current,
            completed_steps=tuple(key for key in self._steps if key in state.completed_steps),
            skipped_steps=tuple(key for key in remaining if self._indices[key] < state.furthest_index),
            remaining_steps=remaining,
            unavailable_steps=tuple(key for key in self._steps if key in state.unavailable_steps),
            next_step=next_step,
        )

    def _priority(self, current: str | None, key: str) -> tuple[int, bool, int]:
        target = self._steps[key]
        return self._distance(current, key), target.optional, self._indices[key]

    def _distance(self, current: str | None, key: str) -> int:
        if current is None or self._application_ids[current] != self._application_ids[key]:
            return 4
        before, after = self._steps[current].location, self._steps[key].location
        if before == after:
            return 0
        if before.app_tab != after.app_tab:
            return 3
        return 1 if before.navigator_step == after.navigator_step else 2
