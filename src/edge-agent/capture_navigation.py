"""Connect the installed workflow to practice identity, OCR results and live views."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any, Callable, Literal, Sequence

from page_registry import PageDef
from practice_consolidation import SelectedPracticeFlow, frame_ndg
from screen_workflow import WorkflowDefinition, WorkflowState, WorkflowStateMachine, WorkflowStep, load_installed_workflow
from work_queue import NOTE_CONFLICT_ACTION


@dataclass(frozen=True, slots=True)
class PracticeCoverage:
    practice_number: str
    total: int
    missing: tuple[str, ...]


def counts_as_view_capture(row: dict) -> bool:
    """Whether an accepted reading captures its view: a page, a resolved view and every required field,
    unless the operator accepted the reading without them."""
    return (bool(row.get("_page_type")) and not row.get("_unresolved_view")
            and not row.get("_note_digit_conflict")
            and (not row.get("_missing_required_fields") or bool(row.get("_operator_accepted"))))


# ============================================================
# Mandatory views across sessions (ADR 0056)
# ============================================================

ViewAction = Literal["capture", "reopen", "skip", "restore"]


@dataclass(frozen=True, slots=True)
class ViewEvent:
    """A capture or a decision on one view of a practice, in any session.

    `order` is (UTC stamp, session ordinal, capture sequence, 0 for a capture or 1 for a
    decision): the stamp is the capture time or the decision time, the session start for
    records saved without one. A decision applies after the captures up to its sequence.
    """

    order: tuple[str, int, int, int]
    page: str
    action: ViewAction
    reason: str | None = None


def _fold_views(events: Iterable[ViewEvent]) -> dict[str, tuple[bool, bool]]:
    """{page: (captured, declared unavailable)} after the time-ordered events.

    A capture or a reopen supersedes everything before it. A skip declares the view
    unavailable only with a reason; a restore withdraws that declaration and leaves an
    earlier capture in place, as the per-session workflow does.
    """
    views: dict[str, tuple[bool, bool]] = {}
    for event in sorted(events, key=lambda item: item.order):
        captured, declared = views.get(event.page, (False, False))
        if event.action == "capture":
            views[event.page] = True, False
        elif event.action == "reopen":
            views[event.page] = False, False
        elif event.action == "skip" and event.reason and event.reason.strip():
            views[event.page] = captured, True
        elif event.action == "restore":
            views[event.page] = captured, False
    return views


def missing_mandatory_views(required: Sequence[str], events: Iterable[ViewEvent]) -> tuple[str, ...]:
    """Mandatory views neither captured nor declared unavailable with a reason, in `required` order."""
    views = _fold_views(events)
    return tuple(page for page in required if not any(views.get(page, (False, False))))


def declared_mandatory_views(required: Sequence[str], events: Iterable[ViewEvent]) -> tuple[str, ...]:
    """Mandatory views covered only by an operator's declaration, not by a capture."""
    views = _fold_views(events)
    return tuple(page for page in required if views.get(page, (False, False)) == (False, True))


class CaptureNavigation:
    """Keep live observations and accepted results scoped to the right practice."""

    def __init__(self, pages: Sequence[PageDef], workflow: WorkflowDefinition | None = None) -> None:
        self.workflow = workflow if workflow is not None else (
            load_installed_workflow() if pages else WorkflowDefinition("", ())
        )
        by_template = {page.template.casefold(): page for page in pages if page.template}
        self._pages_by_key: dict[str, PageDef] = {}
        self._steps_by_name: dict[str, WorkflowStep] = {}
        self._optional_steps: set[str] = set()
        for application in self.workflow.applications:
            for step in application.steps:
                page = by_template.get(step.prototype_key.casefold())
                if page is not None:
                    self._pages_by_key[step.prototype_key] = page
                    self._steps_by_name[page.name] = step
                    if step.optional:
                        self._optional_steps.add(step.prototype_key)
        self.pages = tuple(self._pages_by_key.values()) + tuple(
            page for page in pages if page.name not in self._steps_by_name
        )
        self._machine = WorkflowStateMachine(self.workflow, prototype_keys=self._pages_by_key)
        self._initial_state = self._machine.initial_state()
        self._states: dict[str | None, WorkflowState] = {}
        self.published = 0
        self._latest_missing: tuple[str, ...] = ()
        self._latest_unresolved_view = False
        self._latest_note_conflict = False
        self.ndg: str | None = None
        self.identity_source = "unidentified"
        self._flow = SelectedPracticeFlow(log_refusals=False)
        self._scoped = False
        self._key: str | None = None
        self._case_ndgs: dict[str, str] = {}
        self._unmapped_captures: dict[str | None, set[str]] = {}
        self._reopened_after: dict[tuple[str, str], int] = {}

    @property
    def captured(self) -> set[str]:
        return self._captured(self._key)

    def _state(self, key: str | None) -> WorkflowState:
        return self._states.get(key, self._initial_state)

    def _captured(self, key: str | None) -> set[str]:
        registered = {self._pages_by_key[step].name for step in self._state(key).completed_steps}
        return registered | self._unmapped_captures.get(key, set())

    def _required_pages(self) -> tuple[tuple[str, str], ...]:
        return tuple((key, page.name) for key, page in self._pages_by_key.items() if key not in self._optional_steps)

    def mandatory_view_names(self) -> tuple[str, ...]:
        """Page names of the installed workflow's mandatory steps, in workflow order."""
        return tuple(name for _, name in self._required_pages())

    def mandatory_coverage(self, numbers: Iterable[str]) -> tuple[PracticeCoverage, ...]:
        """Report required views using the same evidence as the capture map."""
        required = self._required_pages()
        if not required:
            return ()
        coverage = []
        for number in numbers:
            completed = self._state(f"pef:{number}").completed_steps
            missing = tuple(name for key, name in required if key not in completed)
            coverage.append(PracticeCoverage(number, len(required), missing))
        return tuple(coverage)

    def practice_view(self, page: PageDef) -> str:
        step = self._steps_by_name.get(page.name)
        return step.practice_view if step else "unknown"

    def observe_screen(
        self, page: PageDef | None, *, paused: bool, awaiting_selection: bool, confirmed: bool,
    ) -> WorkflowState | None:
        key = self._key
        if paused:
            if key is not None:
                self._states[key] = self._machine.pause(self._state(key))
            return None
        if page is None or awaiting_selection:
            return None
        # A legacy visit may have usable results before an NDG is read.
        if key is None and (self._scoped or page.name not in self.captured):
            return None
        if self._scoped and (self._flow.awaiting_identity or self._flow.browsing
                             or self.practice_view(page) != "detail"):
            return None
        step = self._steps_by_name.get(page.name)
        if step is None:
            return None
        observed = self._machine.observe(self._state(key), step.prototype_key)
        # A new practice can open inside the same VDI before OCR sees its number.
        if confirmed:
            self._states[key] = observed
        return observed

    def transition_alert(
        self, page: PageDef | None, *, awaiting_selection: bool,
    ) -> tuple[str, str, str] | None:
        """Report a departure from the confirmed flow before extraction starts."""
        state = self._state(self._key)
        if awaiting_selection or state.current_step is None or state.paused:
            return None
        if self._scoped and self._flow.browsing:
            return None
        step = self._steps_by_name.get(page.name) if page else None
        if step is None:
            display = f"Rilevata «{page.name}»." if page else "Rilevata una schermata fuori dal flusso."
            return ("workflow_unexpected", "Vista imprevista",
                    f"{display} La pratica va verificata prima di riprendere.")
        if self._scoped and step.practice_view != "detail":
            return None
        # A missing number in a reading does not erase the last verified position.
        observed = self._machine.observe(state, step.prototype_key)
        earlier = set(self._machine.snapshot(state).skipped_steps)
        skipped = [self._pages_by_key[key].name for key in self._machine.snapshot(observed).skipped_steps
                   if key not in earlier and key not in self._optional_steps]
        if not skipped:
            return None
        remainder = f" e altre {len(skipped) - 1} viste" if len(skipped) > 1 else ""
        return "workflow_jump", "Salto nel flusso", f"Viste saltate ancora da acquisire. {skipped[0]}{remainder}."

    @property
    def context_closed(self) -> bool:
        return self._flow.context_closed

    def context_closed_for(self, sequence: int) -> bool:
        return self._flow.context == sequence and self._flow.context_closed

    @property
    def has_practice_context(self) -> bool:
        return self._scoped and self._flow.number is not None and not self._flow.browsing

    @property
    def identity_conflict(self) -> bool:
        return bool(self._scoped and self._flow.identity_conflict)

    def update(self, results: Sequence[dict], decisions: Sequence[dict] = ()) -> None:
        # On resume a correction may predate a subsequent successful recapture.
        # Its watermark includes frames that were accepted but still in flight.
        for event in decisions:
            sequence = event["sequence"]
            self._advance(results, min(len(results), sequence + 1))
            self.apply_decision(event["ndg"], event["page"], event["action"], sequence)
        self._advance(results, len(results))

    def extend(self, new_results: Sequence[dict]) -> None:
        """Advance over the published results from `published` on, as results_since() returns them."""
        self._advance(new_results, self.published + len(new_results), offset=self.published)

    def _advance(self, results: Sequence[dict], stop: int, offset: int = 0) -> None:
        # get_results() releases a contiguous prefix in capture order. Even errors
        # occupy a slot. A signal payload alone does not have this property.
        # `results[0]` holds capture sequence `offset`.
        for sequence in range(self.published, stop):
            result = results[sequence - offset]
            self._latest_missing = tuple(result.get("_missing_required_fields", ()))
            self._latest_unresolved_view = bool(result.get("_unresolved_view"))
            self._latest_note_conflict = bool(result.get("_note_digit_conflict"))
            if result.get("_status") == "NOT_BPER":
                continue
            if result.get("_practice_view"):
                self._scoped = True
                for number, seq, row in self._flow.accept(result, sequence):
                    key = f"pef:{number}"
                    identifier = frame_ndg(row)
                    if identifier:
                        self._case_ndgs[key] = identifier
                    if counts_as_view_capture(row):
                        self._mark_seen(key, row["_page_type"], seq)
                    elif row.get("_missing_required_fields") or row.get("_unresolved_view") or row.get("_note_digit_conflict"):
                        self._states.setdefault(key, self._initial_state)
                self._key = f"pef:{self._flow.number}" if self._flow.number else None
                self.ndg = self._case_ndgs.get(self._key) if self._key else None
                self.identity_source = "extracted" if frame_ndg(result) else "preceding"
                continue
            if result.get("_status") == "ERROR":
                continue
            ndg = frame_ndg(result)
            if ndg is not None:
                self.ndg = ndg
                self.identity_source = "extracted"
            else:
                self.identity_source = "preceding" if self.ndg else "unidentified"
            self._key = self.ndg
            if ndg:
                anonymous = self._states.pop(None, self._initial_state)
                state = self._state(ndg)
                for step in anonymous.completed_steps:
                    state = self._machine.record_capture(state, step)
                self._states[ndg] = state
                unmapped = self._unmapped_captures.pop(None, None)
                if unmapped:
                    self._unmapped_captures.setdefault(ndg, set()).update(unmapped)
            self._mark_seen(self._key, result.get("_page_type"), sequence)
        self.published = stop

    def _mark_seen(self, key: str | None, page: str | None, sequence: int) -> None:
        if not page:
            return
        if key is not None:
            if sequence <= self._reopened_after.get((key, page), -1):
                return
            self._reopened_after.pop((key, page), None)
        step = self._steps_by_name.get(page)
        if step is None:
            self._unmapped_captures.setdefault(key, set()).add(page)
        else:
            self._states[key] = self._machine.record_capture(self._state(key), step.prototype_key)

    def apply_decision(
        self, ndg: str, name: str, action: str, sequence: int,
        before_change: Callable[[], None] | None = None,
    ) -> None:
        if action == "reopen":
            self.reopen(ndg, name, sequence, before_change)
        elif action in ("skip", "restore"):
            self.set_available(ndg, name, action == "restore", before_change)

    def set_available(
        self, ndg: str, name: str, available: bool, before_change: Callable[[], None] | None = None,
    ) -> None:
        if ndg not in self._states and ndg not in self._unmapped_captures:
            return
        step = self._steps_by_name.get(name)
        if step is None:
            return
        state = self._state(ndg)
        updated = self._machine.set_available(state, step.prototype_key, available)
        if updated == state:
            return
        if before_change is not None:
            before_change()
        self._states[ndg] = updated

    def reopen(
        self, ndg: str, name: str, last_submitted: int, before_change: Callable[[], None] | None = None,
    ) -> None:
        if name not in self._captured(ndg):
            return
        if before_change is not None:
            before_change()
        step = self._steps_by_name.get(name)
        if step is None:
            self._unmapped_captures[ndg].remove(name)
        else:
            self._states[ndg] = self._machine.reopen(self._state(ndg), step.prototype_key)
        self._reopened_after[ndg, name] = last_submitted

    def snapshot(self, page_name: str | None, status: str, completed_sequence: int | None,
                 *, awaiting_selection: bool = False, process_state: str = "active",
                 observation: WorkflowState | None = None) -> dict[str, Any]:
        # The worker owns a single capture job. Its current visit, once accepted,
        # is the last capture. Older acknowledgements may only advance the prefix.
        if status == "captured" and completed_sequence != self.published - 1:
            status = "pending"
        effective_process_state = "paused" if status == "paused" else process_state
        state: dict[str, Any] = {
            "current_page": page_name, "status": status, "process_state": effective_process_state,
            "workflow_status": None, "active_application_id": None, "current_step": None, "skipped": [],
            "practice_ndg": None,
            "coverage_ndg": self.ndg,
            "identity_source": "unidentified", "next_page": None,
            "missing": [], "optional": [], "unavailable": [], "captured": [],
        }
        if status == "paused":
            if self._scoped:
                state.update(practice_number=self._flow.number, decision_key=self._key, browsing=self._flow.browsing)
            if self._key is None:
                state["action"] = "In attesa che torni visibile un applicativo del flusso."
                return state
        elif awaiting_selection or (self._scoped and self._flow.awaiting_identity):
            for page in self.pages:
                step = self._steps_by_name.get(page.name)
                state["optional" if step and step.optional else "missing"].append(page.name)
            state.update(coverage_ndg=None, new_selection=True,
                         verifying_previous=bool(not awaiting_selection and self._flow.number),
                         action="Mostra la testata con il numero pratica. Le letture attendono l’identificazione.")
            if self._flow.identity_conflict and not awaiting_selection:
                state["action"] = "Il numero pratica ha un NDG diverso da quello salvato. Verifica entrambi nella testata."
            return state
        elif self._scoped:
            state.update(practice_number=self._flow.number, decision_key=self._key, browsing=self._flow.browsing)
            if status == "captured" and not self._flow.browsing:
                state.update(resumed_practice=self._flow.resumed, previous_practice=self._flow.switched_from)
        progress = self._machine.snapshot(observation or self._state(self._key))
        if self._key is not None:
            state.update(workflow_status=progress.status, active_application_id=progress.active_application_id,
                         current_step=progress.current_step,
                         skipped=[self._pages_by_key[step].name for step in progress.skipped_steps])
        if status != "captured":
            state["action"] = {
                "recognizing": "Riconoscimento della schermata in corso.",
                "unrecognized": "Nessuna vista del flusso riconosciuta.",
                "observed": "Mantieni aperta la schermata fino all’acquisizione.",
                "partial": "Finestra visibile solo in parte. Scoprila tutta per acquisire questa vista.",
                "paused": "In attesa che torni visibile un applicativo del flusso.",
                "pending": "Estrazione in corso. Puoi proseguire nella pratica.",
                "error": ("Mantieni aperta la schermata per riprovare l’acquisizione." if page_name
                          else "Verifica il monitor selezionato e la finestra da acquisire."),
            }[status]
            if self._key is None:
                return state
        else:
            state.update(practice_ndg=self.ndg, identity_source=self.identity_source)
        seen = self.captured
        unavailable = {self._pages_by_key[step].name for step in progress.unavailable_steps}
        for page in self.pages:
            step = self._steps_by_name.get(page.name)
            if page.name in seen:
                state["captured"].append(page.name)
            elif page.name in unavailable:
                state["unavailable"].append(page.name)
            else:
                state["optional" if step and step.optional else "missing"].append(page.name)
        if self._scoped and self._flow.browsing and status != "paused":
            state.update(practice_ndg=None, next_page=None,
                         action="Seleziona un risultato e apri il dettaglio della pratica.")
            return state
        if status != "captured":
            return state
        if self._latest_note_conflict:
            state.update(status="review", incomplete_read=True, next_page=page_name, action=NOTE_CONFLICT_ACTION)
            return state
        if self._latest_unresolved_view:
            state.update(status="review", incomplete_read=True, next_page=page_name,
                         action="Vista da verificare. Mostrala di nuovo, con il suo riquadro se ne ha uno, e acquisiscila.")
            return state
        if self._latest_missing:
            action = "Lettura incompleta. Mostra tutti i campi della vista e acquisiscila di nuovo."
            if "note_della_richiesta" in self._latest_missing:
                action = "Espandi «Nota della richiesta», mostra il testo fino all’ultima riga e acquisisci di nuovo."
            state.update(status="review", incomplete_read=True, next_page=page_name,
                         action=action)
            return state
        if page_name and page_name not in seen:
            state["status"] = "review"
            if page_name not in unavailable:
                state.update(next_page=page_name,
                             action="Controlla il nome della vista. Mostra la pagina corretta e acquisiscila di nuovo.")
                return state
        if progress.next_step is not None:
            state["next_page"] = self._pages_by_key[progress.next_step].name
        elif state["missing"]:
            state["next_page"] = state["missing"][0]
        elif self.pages:
            state["action"] = "Tutte le viste disponibili sono state acquisite."
        else:
            state["action"] = "Puoi acquisire un’altra schermata della pratica."
        return state
