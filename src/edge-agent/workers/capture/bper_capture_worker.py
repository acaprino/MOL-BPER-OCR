"""Worker di cattura specifico per il flusso BPER."""

from __future__ import annotations

import json
import hashlib
import logging
import os
import queue
import re
import time
import uuid
from functools import partial
from time import monotonic
from typing import Any, Callable, NamedTuple, Optional, Tuple

import imagehash
from PIL import Image
from PyQt6 import QtCore
from llm_router import PageRouter, MLPageRouter, RouterResult, classification_to_router_result  # type: ignore

from .base_capture_worker import BaseCaptureWorker
from capture_navigation import CaptureNavigation
from frame_normalize import (
    CONTENT_RECT,
    CaptureWindow,
    UNCHANGED,
    capture_window,
    find_window_rect,
    normalize_frame,
    valid_crop_rect,
)
from header_signature import HeaderSignature, header_signature, same_practice, signature_to_string, visible_detail_page
from image_ops import preprocess_for_ocr
import app_paths
from page_registry import PageDef, PageRegistry
from screen_decision import HEAD_BOX_MIN_IOU, ScreenDecision, box_to_pixels, decide_screen, iou
from practice_consolidation import capture_owner_conflicts
from stability import StabilityTracker
from page_classifier import Classification, shows_nothing
from text_views import TEXT_VIEW_PAGES, text_view_page
from window_finder import edges_hold, frame_window_in_work_area

logger = logging.getLogger(__name__)


class _LocatedCandidate(NamedTuple):
    kind: str
    source_frame: Image.Image
    within_os: bool = False
    rect: Optional[Tuple[int, int, int, int]] = None
    crop_identity: Optional[Tuple[Tuple[int, int], str, bytes]] = None
    verdict: Optional[Classification] = None
    verdict_clipped_sides: Tuple[str, ...] = ()


class BPERCaptureWorker(BaseCaptureWorker):
    """
    Worker di cattura per l'applicativo BPER.

    Funzionalità:
        - cattura screenshot del monitor intero
        - riporta l'inquadratura sulla finestra applicativa (frame_normalize)
        - dedup frame via pHash
        - page recognition with the local DINOv3 ViT-S/16 router
        - logica di stabilità (conteggio + permanenza, tollera 1 frame anomalo)
        - accodamento per estrazione solo quando la pagina è stabile
    """

    # soglia di “uguale” per dedup frame (distanza Hamming su pHash)
    DEDUP_HASH_THRESHOLD = 3
    CONTEXT_GAP_SECONDS = 60.0
    BACKOFF_INITIAL_SECONDS = 1.0
    BACKOFF_MAX_SECONDS = 15.0
    _BACKOFF_MAX_EXPONENT = 10
    SCREEN_UNAVAILABLE_ALERT_SECONDS = 30.0
    EXTRACTION_FAILURE_ALERT_THRESHOLD = 3
    _PAUSE_REJECT_REASONS = frozenset({"SCARTO-altro-applicativo", "SCARTO-vuoto"})
    _OUTSIDE_WORKFLOW = "SCARTO-fuori-processo"
    navigation_changed = QtCore.pyqtSignal(str, dict)
    manual_capture_feedback = QtCore.pyqtSignal(str)
    alert = QtCore.pyqtSignal(str, str, str, str)
    health_changed = QtCore.pyqtSignal(str, str)

    def __init__(
            self,
            config: Any,
            job_id_getter: Callable[[], Optional[str]],
            api_client: Optional[Any] = None,
            parent: Optional[QtCore.QObject] = None,
    ) -> None:
        super().__init__(config, job_id_getter, parent)
        self.api_client = api_client

        # Only the capture thread mutates visit, camera and acknowledgement state.
        # QThread.run() owns a polling loop, not a Qt event loop: slots only enqueue.
        self._commands: queue.Queue[Tuple[str, Any]] = queue.Queue()
        self._frame_identity: Optional[Tuple[Tuple[int, int], str, bytes]] = None
        self._visit_sequence: int = 0
        self._alerted_workflow_visit: int | None = None
        self._capture_lock_id = 0
        self._capture_lock: dict[str, int | str] | None = None
        self._rechecking_after_lock = False
        self._last_verified_practice: str | None = None
        self._visit_pending: Optional[int] = None
        self._visit_status = "unrecognized"
        self._completed_sequence: Optional[int] = None
        self._ignored_visit_sequence: Optional[int] = None
        self._active_job: Optional[str] = None
        self._last_submitted_sequence = -1
        self._requires_selection = True
        # Unrecognized frames (a page still loading) seen since the last acquisition.
        # Alone they ask for a selection too, unless the next detail shows the same
        # header as an unbroken chain of headers of this context (ADR 0048). Every
        # other reason sets _requires_selection and prevails.
        self._unrecognized_since_acquisition = False
        # Header of the last acquisition, and whether every acquisition of the current
        # context showed a header proven the same as the one before it. Only such a
        # chain keeps the context across unrecognized frames: a frame without a
        # header (scrolled, tooltip) could belong to another practice's tab.
        self._context_header: HeaderSignature | None = None
        self._context_header_chain = False
        # Header of the raw frame handed to _acquire(), taken before OCR preprocessing.
        self._frame_header: HeaderSignature | None = None
        self._selection_sequence = -1
        self._source_context: tuple | None = None
        # Window (hwnd, pid) where the flow was last seen. It outlives context interruptions
        # and locks: those are exactly when the operator has switched away.
        self._flow_source: tuple | None = None
        self._last_grab_at: float | None = None
        self._context_interrupted = False
        self._tracks_selection = getattr(api_client, "tracks_practice_selection", False) is True
        self._navigation = CaptureNavigation([])
        self._last_navigation: Optional[dict] = None
        self._camera_unavailable = False
        self._process_state = "active"
        self._source_paused = False
        self._last_route_reason: Optional[str] = None
        self._last_route_result: Optional[RouterResult] = None
        self._manual_route = False
        # Per capture: its visit, its page and whether the reader names its view from the text (ADR 0050).
        self._pending_captures: dict[Tuple[str, int], Tuple[int, PageDef, bool]] = {}
        self._recovers_navigation = callable(getattr(api_client, "navigation_decisions", None))
        self._result_connected = api_client is not None and hasattr(api_client, "result_ready")
        if self._result_connected:
            api_client.result_ready.connect(
                self._queue_extraction_result, QtCore.Qt.ConnectionType.DirectConnection
            )

        # Stato dedup
        self._last_frame_hash: Optional[imagehash.ImageHash] = None

        # Stabilità pagina (macchina a stati pura, vedi stability.py)
        self._tracker = StabilityTracker()

        # Registro pagine: caricato in run() nel thread worker
        self.registry: PageRegistry = PageRegistry.empty()

        # Routing (ML o LLM): l'inizializzazione vera avviene in run(), nel
        # Load the page model in the worker thread so the UI stays responsive.
        self.classifier: Optional[Any] = None
        self.router: Optional[PageRouter] = None
        self._router_ready: bool = False

        # Throttling routing su frame duplicati: ultimo tentativo eseguito
        self._last_route_attempt_ts: Optional[float] = None

        # Stato resilienza cattura e segnalazione avvisi
        self._consecutive_capture_errors: int = 0
        self._screen_unavailable_since: Optional[float] = None
        self._screen_unavailable_alerted: bool = False
        # Configured monitor index absent from the last enumeration; capture pauses until it returns.
        self._missing_monitor: Optional[int] = None
        self._consecutive_extraction_errors: int = 0
        self._conflict_alerted: bool = False
        self._last_auth_alert: Optional[str] = None

        # mss context singleton (creato una volta nel QThread, non in __init__)
        self._mss_ctx: Optional[Any] = None

        # Ultimo errore router già loggato (per non ripeterlo a ogni frame)
        self._last_router_error: Optional[str] = None

        # Ultima strategia di inquadratura annunciata (una riga per strategia)
        self._last_framing_strategy: Optional[str] = None

        # Cache del rettangolo localizzato dal contenuto (evita ricerche complete a ogni frame)
        self._cached_window_rect: Optional[Tuple[int, int, int, int]] = None
        self._cached_window_frame_size: Optional[Tuple[int, int]] = None
        self._cached_window_crop_hash: Optional[bytes] = None
        self._cached_window_within_os: Optional[bool] = None
        self._cached_window_partial: bool = False
        self._cached_window_clipped_sides: Tuple[str, ...] = ()
        self._cached_window_rejected: bool = False  # found but no page: changed pixels need a fresh search
        self._window_partial: bool = False
        self._window_clipped_sides: Tuple[str, ...] = ()
        # The last grab found no BPER window: framing left the whole monitor (UNCHANGED, ADR 0050).
        self._unframed: bool = False
        self._framing_paused: bool = False  # paused for no window or a blank one: the next frame resumes the visit
        self._last_localization_sig: Optional[Tuple[Any, ...]] = None
        self._last_screen_sig: Optional[Tuple[Any, ...]] = None
        self._last_head_sig: Optional[Tuple[Any, ...]] = None
        # What the screen head decided about the last grab, consumed by _detect_page (ADR 0071); the decision of a
        # cached window holds while its pixels do.
        self._screen_decision: Optional[ScreenDecision] = None
        self._cached_screen_decision: Optional[ScreenDecision] = None
        self._last_decision_sig: Optional[Tuple[Any, ...]] = None
        self._screen_head_alerted = False
        # A manual shot is framed whatever the head reads: it is the operator's way past the head (ADR 0071).
        self._manual_grab = False
        self._located_candidate: Optional[_LocatedCandidate] = None
        self._prepared_frame_identity: Optional[Tuple[Image.Image, Tuple[Tuple[int, int], str, bytes]]] = None
        self._prepared_route: Optional[Tuple[Image.Image, Tuple[str, ...], RouterResult]] = None

        # Ultimo esito di routing, per acquisire su conferma senza re-interrogare
        self._last_routed_page: Optional[PageDef] = None
        self._last_route_score: float = 0.0
        self._last_route_fields: dict = {}

    # ------------------------------------------------------------------ init classifier

    def _init_router(self) -> None:
        """Initialize the local offline page router."""
        try:
            templates_dir = app_paths.templates_dir()
            ignored = getattr(self.config, "ignored_remote_router", None)
            requested = (getattr(self.config, "router_mode", "ml") or "ml").strip().lower()
            if ignored or requested != "ml":
                rejected = ignored or requested
                self.tick.emit(
                    f"[BPER-ML] Modalità router remota «{rejected}» disabilitata: "
                    "uso il classificatore locale offline (ml)."
                )
            # MLPageRouter è l'unico proprietario del classificatore locale.
            raw_margin = getattr(self.config, "local_margin_min", None)
            min_reject_margin = None if raw_margin is None else max(0.0, float(raw_margin))
            self.router = MLPageRouter(templates_dir, min_reject_margin=min_reject_margin)
            self.classifier = self.router.classifier
            info = self.classifier.info()
            if info.get("disabled") is True:
                raise RuntimeError(info.get("import_error") or "Classificatore locale disabilitato.")
            self.tick.emit(
                "[BPER-ML] classifier init: "
                f"disabled={info.get('disabled')} "
                f"model={info.get('model', 'ML')} "
                f"num_prototypes={info.get('num_prototypes')} "
                f"templates_dir={templates_dir}"
            )
        except Exception as exc:  # noqa: BLE001
            self.classifier = None
            self.router = None
            logger.exception("Inizializzazione del riconoscimento BPER non riuscita")
            self.on_error(exc)
            self.alert.emit(
                "router_unavailable", "critical", "Riconoscimento pagine non disponibile",
                "Cattura interrotta. Ripristina il pacchetto completo di Edge Agent e riavvia l’app.",
            )
            self.stop()

    # ------------------------------------------------------------------ lifecycle

    def run(self) -> None:
        """Initialize, capture and release the camera in the same thread."""
        try:
            if self._stop_requested:
                return
            if not self._router_ready:
                self.tick.emit("[Worker] Inizializzazione riconoscimento in corso...")
                self._init_router()
                if self._stop_requested:
                    return
                self._load_registry()
                self._router_ready = True
            super().run()
        except Exception as exc:  # noqa: BLE001
            self.unexpected_exit = True
            self.on_error(exc)
        finally:
            if not self._stop_requested:
                self.unexpected_exit = True
            self._reset_mss_context()
            if self._result_connected:
                try:
                    self.api_client.result_ready.disconnect(self._queue_extraction_result)
                except (TypeError, RuntimeError):
                    # Qt may already have disconnected or destroyed the sender.
                    pass
                self._result_connected = False

    # ------------------------------------------------------------------ page registry

    def _load_registry(self) -> None:
        """Load the installed page catalogue and announce the supported views."""
        try:
            self.registry = PageRegistry.load(app_paths.templates_dir() / "prompts.json")
        except Exception as exc:  # noqa: BLE001
            self.on_error(exc)
            self.registry = PageRegistry.empty()
            self.tick.emit("[BPER] prompts.json non valido: acquisizione libera senza sequenza.")

        pages = self.registry.acquirable("ml")
        workflow = getattr(self.api_client, "workflow", None) if pages else None
        self._navigation = CaptureNavigation(pages, workflow)
        if pages and not self._navigation.workflow.applications:
            self.tick.emit("[ERRORE] workflow.json non valido. Ripristina gli asset per identificare la pratica.")

        if pages:
            self.tick.emit(f"─── Viste riconoscibili nel catalogo: {len(pages)} ───")
            for i, page in enumerate(pages, 1):
                self.tick.emit(f"  {i:2}. {page.name}")
            self.tick.emit("──────────────────────────────────────")
        else:
            self.tick.emit("[BPER] Attenzione: nessuna pagina definita; funzionamento libero.")

    @property
    def captured_page_types(self) -> set[str]:
        """Successfully extracted variants of the last identified practice."""
        return self._navigation.captured

    def _selection_pending(self) -> bool:
        """The next detail is expected to open a selection, for any reason."""
        return self._requires_selection or self._unrecognized_since_acquisition

    def _awaiting_selection(self, page: PageDef | None) -> bool:
        return (
            self._context_interrupted or self._selection_sequence >= self._navigation.published
            or bool(self._tracks_selection and self._selection_pending() and page
                    and self._navigation.practice_view(page) == "detail")
        )

    def _has_live_practice(self) -> bool:
        return (self._tracks_selection and self._last_verified_practice is not None
                and not self._context_interrupted and self._navigation.has_practice_context)

    def _lock_capture(self, title: str, message: str) -> None:
        if self._capture_lock is not None or self._stop_requested:
            return
        self._capture_lock_id += 1
        self._capture_lock = {"id": self._capture_lock_id, "title": title, "message": message}
        self._interrupt_context()
        self.tick.emit(f"[ATTENZIONE] {title}. {message}")
        self._emit_navigation()

    def _emit_navigation(self) -> None:
        if not self._active_job:
            return
        locked = self._capture_lock is not None
        paused = locked or (self._process_state == "paused" and not self._camera_unavailable)
        page = None if (self._camera_unavailable or paused) else self._last_routed_page
        status = "paused" if paused else ("error" if self._camera_unavailable else self._visit_status)
        awaiting_selection = self._awaiting_selection(page)
        observation = self._navigation.observe_screen(
            page if status in {"observed", "partial", "pending", "captured"} else None,
            paused=paused, awaiting_selection=awaiting_selection,
            confirmed=status == "captured" and self._completed_sequence == self._navigation.published - 1,
        )
        state = self._navigation.snapshot(
            page.name if page else None,
            status,
            self._completed_sequence,
            awaiting_selection=awaiting_selection,
            process_state="paused" if paused else "active",
            observation=observation,
        )
        if self._context_interrupted and not paused:
            state.update(context_changed=True, action="Contesto cambiato. Mostra la testata della pratica aperta per riprendere.")
        if locked:
            state["action"] = "La cattura è sospesa in attesa di conferma sul monitor."
        screen_practice = (
            state.get("practice_number")
            if (state["status"] == "captured" or state.get("incomplete_read"))
            and not state.get("browsing") and not awaiting_selection
            else None
        )
        if self._tracks_selection and screen_practice:
            if self._last_verified_practice not in (None, screen_practice):
                self._lock_capture("Pratica diversa", "La schermata appartiene a un’altra pratica. Verifica la testata per riprendere.")
                return
            self._last_verified_practice = screen_practice
            self._rechecking_after_lock = False
        state["screen_practice_number"] = screen_practice
        if screen_practice and callable(get_practices := getattr(self.api_client, "get_practices", None)):
            record = next((row for row in get_practices(self._active_job)
                           if row.practice_number == screen_practice), None)
            if record is not None:
                status_field, phase_field = record.fields["stato"], record.fields["fase"]
                state.update(practice_status=status_field.get("original_value", status_field["value"]),
                             practice_phase=phase_field.get("original_value", phase_field["value"]))
        if screen_practice:
            # Across sessions (ADR 0056): where else the practice was read, and what its complete export lacks.
            if callable(sessions := getattr(self.api_client, "practice_sessions", None)):
                state["other_sessions"] = [session.ref.label for session in sessions(screen_practice)
                                           if session.ref.job != self._active_job]
            if callable(missing := getattr(self.api_client, "practice_missing_views", None)):
                state["practice_missing"] = list(missing(screen_practice))
        state["capture_lock"] = self._capture_lock
        if self._navigation.identity_conflict:
            title = "Conflitto pratica/NDG"
            message = "Il numero pratica ha un NDG diverso da quello salvato. Verifica entrambi nella testata."
            current_result = (self._completed_sequence is not None
                              and self._completed_sequence == self._navigation.published - 1
                              and not awaiting_selection)
            if self._tracks_selection and not locked and current_result:
                self._lock_capture(title, message)
                return
            if not self._tracks_selection and not self._conflict_alerted:
                self._conflict_alerted = True
                self.alert.emit("practice_conflict", "warning", title, message)
        else:
            self._conflict_alerted = False
        routing = None if self._camera_unavailable or self._source_paused else self._last_route_result
        state.update(route_result=routing, manual_route=page is not None and self._manual_route,
                     visit_id=self._visit_sequence if page is not None else None)
        if state != self._last_navigation:
            self._last_navigation = state
            self.navigation_changed.emit(self._active_job, {
                **state,
                "map_catalog": (self._navigation.workflow, tuple(self.registry.acquirable("ml"))),
                "observed_at": time.time(),
            })

    @QtCore.pyqtSlot(str, int)
    def resume_capture(self, job_id: str, lock_id: int) -> None:
        if not self._stop_requested:
            self._commands.put(("resume", (job_id, lock_id)))

    @QtCore.pyqtSlot(str, str, bool)
    def set_page_available(self, ndg: str, page_name: str, available: bool) -> None:
        """Queue an operator decision for a specific practice and optional view."""
        if not self._stop_requested:
            action = "restore" if available else "skip"
            self._commands.put(("decision", (self.job_id_getter(), ndg, page_name, action)))

    def reopen_page(self, ndg: str, page_name: str) -> None:
        if not self._stop_requested:
            self._commands.put(("decision", (self.job_id_getter(), ndg, page_name, "reopen")))

    # ------------------------------------------------------------------ core loop

    @QtCore.pyqtSlot(str, dict)
    def _queue_extraction_result(self, job_id: str, result: dict) -> None:
        """Cross-thread entry point: enqueue only, including very fast completions."""
        self._commands.put(("result", (
            job_id, result.get("_capture_sequence"), result.get("_status"), capture_owner_conflicts(result),
            bool(result.get("_practice_context_conflict")), result.get("_capture_context"), result.get("_page_type"),
        )))

    def _drain_commands(self) -> bool:
        """Apply acknowledgements and manual requests inside the capture loop."""
        skip_grab = False
        while not self._stop_requested:
            try:
                command, payload = self._commands.get_nowait()
            except queue.Empty:
                break
            if command == "manual":
                job_id, page_name = payload
                if job_id == self._active_job and self._capture_lock is None and not skip_grab:
                    message = self._execute_manual_capture(page_name)
                    skip_grab = True
                else:
                    message = "Scatto annullato. Verifica la schermata PEF e riprova."
                self.manual_capture_feedback.emit(message)
            elif command == "resume":
                job_id, lock_id = payload
                if (job_id == self._active_job and self._capture_lock is not None
                        and lock_id == self._capture_lock["id"]):
                    self._capture_lock = None
                    self._rechecking_after_lock = True
                    self._last_verified_practice = None
                    self._source_context = self._last_grab_at = None
                    self._selection_sequence = -1
                    self._source_paused = False
                    self._camera_unavailable = False
                    self._process_state = "active"
                    self._interrupt_context()
                    self._emit_navigation()
                    skip_grab = True
            elif command == "decision":
                job_id, ndg, page_name, action = payload
                if job_id != self._active_job or not job_id:
                    continue
                sequence = self._last_submitted_sequence
                save = None
                if self._recovers_navigation:
                    save = partial(self.api_client.record_navigation_decision, job_id, ndg, page_name, action, sequence)
                try:
                    self._navigation.apply_decision(ndg, page_name, action, sequence, before_change=save)
                except Exception as exc:
                    self.on_error(exc)
                else:
                    self._emit_navigation()
            else:
                self._complete_capture(*payload)
        return skip_grab

    def _complete_capture(
        self, job_id: str, sequence: Optional[int], status: Optional[str], owner_changed: bool,
        source_conflict: bool = False, capture_context: int | None = None, page_type: str | None = None,
    ) -> None:
        """An old completion cannot change the pending state of a newer visit."""
        if sequence is None or job_id != self._active_job:
            return
        pending = self._pending_captures.pop((job_id, sequence), None)
        if pending is None and not self._recovers_navigation:
            return
        self._navigation.extend(self.api_client.results_since(job_id, self._navigation.published))
        current = pending is not None and pending[0] == self._visit_sequence and sequence == self._visit_pending
        current_context_closed = (
            self._navigation.context_closed and self._last_submitted_sequence == self._navigation.published - 1
            and self._last_submitted_sequence in (self._visit_pending, self._completed_sequence)
        )
        # A newer screen can invalidate the visit without opening a new practice context.
        active_context_changed = (
            self._tracks_selection and self._selection_sequence >= 0
            and not self._context_interrupted and not self._selection_pending()
            and ((owner_changed and capture_context == self._selection_sequence)
                 or self._navigation.context_closed_for(self._selection_sequence))
        )
        if current_context_closed or active_context_changed or (current and owner_changed):
            title = "Pratica da verificare"
            message = "La testata è incompatibile con il contesto di cattura. Mostra il numero pratica per riprendere."
            if self._tracks_selection:
                self._lock_capture(title, message)
                return
            if current and source_conflict:
                # The same pixels will still have the wrong header for this view.
                self._context_interrupted = self._requires_selection = True
                self._last_routed_page = None
                self._ignore_current_visit()
            else:
                self._interrupt_context()
            self.alert.emit("workflow_context_conflict", "warning", title, message)
            self._emit_navigation()
            return
        if pending is None:
            # A pre-crash frame can advance the prefix but cannot confirm this monitor visit.
            self._emit_navigation()
            return
        _, page, _ = pending
        if status == "NOT_BPER":
            if current and self._has_live_practice():
                self._lock_capture("Vista fuori dal flusso", "La schermata letta non appartiene all’applicativo previsto.")
                return
            if self._tracks_selection and sequence == self._selection_sequence:
                self._requires_selection = True
                self._context_interrupted = True
            if current:
                self._ignore_current_visit()
            self.tick.emit(f"⏭️ Schermata ignorata (non BPER): «{page.name}»")
            self._emit_navigation()
            return
        if status == "ERROR":
            if current:
                self._visit_pending = None
                self._visit_status = "error"
                self._restart_stability(page)
            self._consecutive_extraction_errors += 1
            if self._consecutive_extraction_errors >= self.EXTRACTION_FAILURE_ALERT_THRESHOLD:
                self.alert.emit(
                    "extraction_failures",
                    "warning",
                    "Estrazioni fallite ripetutamente",
                    "Più estrazioni consecutive non sono riuscite. Verifica i modelli locali o apri la scheda Coda.",
                )
            self.tick.emit(f"⚠️ Estrazione fallita per «{page.name}»; la pagina può essere acquisita nuovamente.")
            self._emit_navigation()
            return
        self._consecutive_extraction_errors = 0
        # The reader names a Gestione Fidi view from its text (ADR 0050).
        read = self.registry.resolve(page_type) if page_type and page_type != page.name else None
        # ANCHOR_UNCERTAIN can contain useful fields from pages without an NDG.
        if current:
            self._visit_pending = None
            self._visit_status = "captured"
            self._completed_sequence = sequence
            if read is not None:
                self._last_routed_page = read
        self._emit_navigation()

    def _ignore_current_visit(self) -> None:
        self._visit_pending = None
        self._visit_status = "unrecognized"
        self._ignored_visit_sequence = self._visit_sequence

    def _restart_stability(self, page: PageDef) -> None:
        """An error requires another stable interval, not a retry every frame."""
        self._tracker.reset()
        self._tracker.observe(page.name, time.time())
        self._last_routed_page = page

    def _observe_frame(self, raw: Image.Image) -> bool:
        """A visit is one unchanged normalized image, including small ID edits.

        pHash is useful for routing cost but can miss a one-digit NDG change.
        Pixel identity therefore controls rearming and the stability interval.
        Animated content must settle, or the operator can request a manual shot.
        """
        prepared = self._prepared_frame_identity
        self._prepared_frame_identity = None
        if prepared is not None and prepared[0] is raw:
            identity = prepared[1]
        else:
            identity = (raw.size, raw.mode, hashlib.blake2b(raw.tobytes(), digest_size=16).digest())
        if identity != self._frame_identity:
            self._frame_identity = identity
            self._visit_sequence += 1
            self._visit_pending = None
            self._visit_status = "recognizing"
            self._completed_sequence = None
            self._ignored_visit_sequence = None
            self._tracker.reset()
            self._last_routed_page = None
            self._last_route_attempt_ts = None
            self._last_route_result = None
            self._manual_route = False
            return True
        return False

    def _attach_job(self, job_id: Optional[str]) -> None:
        navigation = CaptureNavigation(self._navigation.pages, self._navigation.workflow)
        sequence = -1
        if job_id and self._recovers_navigation:
            sequence = self.api_client.last_accepted_sequence(job_id)
            if sequence >= 0:
                navigation.update(self.api_client.get_results(job_id), self.api_client.navigation_decisions(job_id))
        self._active_job = job_id
        self._last_verified_practice = None
        self._source_context = None
        self._flow_source = None
        self._last_grab_at = None
        self._context_interrupted = False
        self._requires_selection = True
        self._unrecognized_since_acquisition = False
        self._context_header = self._frame_header = None
        self._context_header_chain = False
        self._selection_sequence = (
            sequence if self._tracks_selection and not self._rechecking_after_lock and sequence >= navigation.published else -1
        )
        self._last_submitted_sequence = sequence
        self._navigation = navigation
        self._last_navigation = None
        self._frame_identity = None
        self._pending_captures.clear()
        self._visit_pending = None
        self._completed_sequence = None
        self._ignored_visit_sequence = None
        self._visit_status = "unrecognized"
        self._last_routed_page = None
        self._camera_unavailable = False
        self._process_state = "active"
        self._source_paused = False
        self._last_route_reason = None
        self._last_route_result = None
        self._manual_route = False
        self._clear_window_cache()

    def _clear_prepared_frame(self) -> None:
        self._located_candidate = None
        self._prepared_frame_identity = None
        self._prepared_route = None

    def _clear_window_cache(self) -> None:
        self._cached_window_rect = None
        self._cached_window_frame_size = None
        self._cached_window_crop_hash = None
        self._cached_window_within_os = None
        self._cached_window_partial = False
        self._cached_window_clipped_sides = ()
        self._cached_window_rejected = False
        self._cached_screen_decision = None
        self._window_partial = False
        self._window_clipped_sides = ()
        self._clear_prepared_frame()

    def _interrupt_context(self) -> None:
        """Rearm even on identical pixels. Old OCR may only finish its original slot."""
        if not self._tracks_selection:
            return
        self._context_interrupted = self._requires_selection = True
        self._frame_identity = self._last_frame_hash = None
        self._visit_pending = self._completed_sequence = self._ignored_visit_sequence = None
        self._last_routed_page = self._last_route_attempt_ts = None
        self._last_route_result = None
        self._manual_route = False
        self._visit_status = "recognizing"
        self._tracker.reset()
        self._clear_window_cache()

    def _capture_once(self) -> None:
        """
        Loop di cattura per BPER:

            - legge job_id
            - cattura screenshot
            - dedup via pHash (con throttling del routing sui duplicati)
            - riconosce pagina via router e la risolve nel registro
            - applica la macchina a stati di stabilità
            - accoda il frame stabile per l'estrazione in background
        """
        try:
            self._capture_step()
        finally:
            self._clear_prepared_frame()
            self._screen_decision = None

    def _capture_step(self) -> None:
        if self._stop_requested:
            return
        job_id = self.job_id_getter()
        if job_id != self._active_job:
            self._attach_job(job_id)
            if self._capture_lock is not None:
                self._emit_navigation()
        if self._drain_commands() or self._stop_requested or self._capture_lock is not None:
            return
        if not job_id:
            return

        recovering_camera = self._camera_unavailable or self._process_state == "paused"
        raw = self._grab_raw()
        if self._capture_lock is not None:
            return
        if raw is None:
            if self._source_paused:
                self._camera_unavailable = False
                self._process_state = "paused"
                self._visit_status = "paused"
                self._last_routed_page = None
                self._last_route_result = None
                self._manual_route = False
                self._emit_navigation()
                return
            self._camera_unavailable = True
            self._interrupt_context()
            self._emit_navigation()
            return
        self._camera_unavailable = False
        if self._stop_requested:
            return
        if self._unframed or shows_nothing(raw):
            # Before dedup: a maximized window that lost its rectangle shows the same pixels as the routed frame, and
            # a blank one (a page still loading) would open a visit that the same page, back, opens again.
            self._wait_for_bper_window()
            return
        if self._framing_paused:  # the window is back: the visit it showed goes on
            self._framing_paused = False
            self._process_state = "active"

        if self._observe_frame(raw) or recovering_camera:
            self._emit_navigation()
        if (
            self._visit_pending is not None
            or self._visit_status == "captured"
            or self._ignored_visit_sequence == self._visit_sequence
        ):
            return

        is_dup = self._is_duplicate_frame(raw)
        if is_dup:
            if self._window_partial and self._visit_status == "partial":
                return
            # Frame identico al precedente: e' la prova diretta che la pagina non
            # e' cambiata, cioe' esattamente cio' per cui serviva una seconda
            # risposta del router. Confermare qui costa nulla; interrogare di
            # nuovo il router costa una chiamata VLM (4-5s), e con quella cadenza
            # "due osservazioni concordi" significa tenere ferma una schermata
            # per 10-24 secondi invece dei 2 per cui le soglie erano scritte.
            candidate = self._stability_label()
            if not self._window_partial and candidate is not None and self._tracker.candidate == candidate:
                if self._tracker.confirm(time.time()) is not None:
                    self._frame_header = self._header_of(raw)
                    self._handle_stable_view(job_id, raw)
                return

            now_ts = time.time()
            min_interval = float(getattr(self.config, "route_retry_seconds", 1.0) or 1.0)
            if self._last_route_attempt_ts is not None and (now_ts - self._last_route_attempt_ts) < min_interval:
                return

        self._last_route_attempt_ts = time.time()
        label, score, fields = self._detect_page(raw)
        if self._stop_requested:
            return
        page = self.registry.resolve(label)
        if self._tracks_selection:
            if page is None:
                self._unrecognized_since_acquisition = True
            elif self._navigation.practice_view(page) in {"list", "unknown"}:
                self._requires_selection = True
        self._last_routed_page = page
        self._last_route_score = score
        self._last_route_fields = fields
        if page is not None:
            self._remember_flow_source()
        if self._window_partial and page is not None:
            self._process_state = "active"
            self._visit_status = "partial"
            self._tracker.reset()
            self._emit_navigation()
            return
        # The local router has no class for other applications: it answers no
        # page, at most "outside the process". The window tells the two apart.
        other_application = self._shows_another_window() or self._last_route_reason == "SCARTO-altro-applicativo"
        if page is None and (other_application or self._last_route_reason in self._PAUSE_REJECT_REASONS):
            if other_application and self._has_live_practice():
                self._lock_capture("Applicativo diverso", "Il monitor mostra un altro applicativo durante la cattura.")
                return
            self._process_state = "paused"
            self._visit_status = "paused"
            self._tracker.reset()
            self._emit_navigation()
            return
        self._process_state = "active"
        self._visit_status = "observed" if page else "unrecognized"
        self._emit_navigation()

        prev_candidate = self._tracker.candidate
        ready = self._tracker.observe(self._stability_label(), time.time())

        if page is not None and self._tracker.candidate == page.name and prev_candidate != page.name:
            self.tick.emit(
                f"⏳ Rilevata «{page.name}» — mantieni aperta la schermata "
                f"({self._tracker.config.min_seconds:.0f}s richiesti per la stabilità)"
            )

        if ready is not None:
            self._frame_header = self._header_of(raw)
            self._handle_stable_view(job_id, raw)

    def _wait_for_bper_window(self) -> None:
        """A monitor frame without the BPER window, or a blank one, is never routed (ADR 0050): capture pauses.

        Unseen, the operator may open another practice, so the gap counts as an unrecognized frame (ADR 0048).
        """
        if self._tracks_selection:
            self._unrecognized_since_acquisition = True
        # The visit keeps its status: the same pixels back are the same visit, pending or captured.
        self._process_state = "paused"
        self._framing_paused = True
        self._tracker.reset()
        self._emit_navigation()

    def _source_window(self) -> tuple | None:
        """(hwnd, pid) of the window in front; its title follows the page shown and is left out."""
        identity = self._source_context[2] if self._source_context else None
        return identity[:2] if identity is not None else None

    def _remember_flow_source(self) -> None:
        window = self._source_window()
        if window is not None:
            self._flow_source = window

    def _shows_another_window(self) -> bool:
        """The frame comes from a known window that is not the one showing the flow."""
        window = self._source_window()
        return window is not None and self._flow_source is not None and window != self._flow_source

    def _stability_label(self) -> str | None:
        # A paused frame never becomes a stable view, whatever reason came with it.
        if self._window_partial or self._visit_status == "paused":
            return None
        if self._last_routed_page is not None:
            return self._last_routed_page.name
        return self._OUTSIDE_WORKFLOW if self._last_route_reason == self._OUTSIDE_WORKFLOW else None

    def _handle_stable_view(self, job_id: str, raw: Image.Image) -> None:
        if self._stop_requested or self._capture_lock is not None:
            return
        page = self._last_routed_page
        if self._check_workflow_transition(page):
            return
        if page is None:
            self._ignored_visit_sequence = self._visit_sequence
            return
        self._acquire(job_id, raw, page, self._last_route_score, self._last_route_fields)

    def _check_workflow_transition(self, page: PageDef | None) -> bool:
        if self._alerted_workflow_visit == self._visit_sequence:
            return False
        event = self._navigation.transition_alert(page, awaiting_selection=self._awaiting_selection(page))
        if event is None:
            return False
        code, title, message = event
        self._alerted_workflow_visit = self._visit_sequence
        if self._has_live_practice():
            self._lock_capture(title, message)
            return True
        self.alert.emit(code, "warning", title, message)
        return False

    def _acquire(self, job_id: str, raw: Image.Image, page: PageDef, score: float, fields: dict) -> int | None:
        """Record acceptance; only the matching completion confirms extraction."""
        # The header belongs to this frame only: a later call must not reuse it.
        header, self._frame_header = self._frame_header, None
        if self._stop_requested or self._capture_lock is not None:
            return None
        view = self._navigation.practice_view(page) if self._tracks_selection else ""
        if self._rechecking_after_lock:
            if view != "detail" or self._selection_sequence >= self._navigation.published:
                return None
            view = "selection"
        # A stable retry must retain this capture's selection and metadata,
        # including a manual page override of the previous router answer.
        self._last_routed_page = page
        self._last_route_score = score
        self._last_route_fields = fields
        # Manual selection can replace a still-pending capture on identical
        # pixels. Even if this submission fails, its predecessor cannot confirm it.
        self._visit_pending = None
        self._completed_sequence = None
        self._ignored_visit_sequence = None
        same_header = same_practice(header, self._context_header)
        if view == "list":
            self._requires_selection = True
        elif view == "detail" and self._requires_selection:
            view = "selection"
        elif view == "detail" and self._unrecognized_since_acquisition and not (
            same_header is True and self._context_header_chain and not self._context_interrupted
        ):
            # Only a header proven to be the one already acquired keeps the context
            # across unrecognized frames; "different" or "not comparable" opens a selection.
            view = "selection"
        img = self._preprocess(raw, keep_note_source=page.template == "screen 9")
        sequence = self._upload_page(job_id, img, page, score, fields, view, header)
        if sequence is None:
            self._visit_status = "error"
            self._restart_stability(page)
            self._emit_navigation()
            return None
        self._unrecognized_since_acquisition = False
        # An accepted shot names the flow window even where the router saw no page.
        self._remember_flow_source()
        if view == "selection":
            self._selection_sequence = sequence
            self._requires_selection = False
            self._context_interrupted = False
            self._context_header_chain = header is not None
        else:
            # A list, a frame without a header or one not proven the same ends the chain.
            self._context_header_chain = self._context_header_chain and same_header is True
        self._context_header = header
        self._pending_captures[(job_id, sequence)] = (self._visit_sequence, page, self._reads_view_from_text(page))
        self._last_submitted_sequence = sequence
        self._visit_pending = sequence
        self._visit_status = "pending"
        self._tracker.reset()
        self._emit_navigation()
        return sequence

    # ------------------------------------------------------------------ screenshot & dedup

    def _capture_window(self, monitor: dict[str, int]) -> CaptureWindow | None:
        return capture_window(monitor) if self._tracks_selection else None

    def _window_rect(self, window: CaptureWindow | None) -> tuple[int, int, int, int] | None:
        title = (getattr(self.config, "window_title_contains", "") or "").strip()
        if window is None:
            return find_window_rect(title) if title else None
        if window.is_shell or window.pid == os.getpid():
            return None
        if not title:
            return window.rect
        return window.rect if title.casefold() in window.title.casefold() else None

    def _check_capture_source(
        self, index: int, monitor: dict[str, int], before: CaptureWindow | None, after: CaptureWindow | None,
    ) -> bool:
        bounds = (monitor["left"], monitor["top"], monitor["width"], monitor["height"])
        context = (index, bounds, after.identity if after else None)
        now = monotonic()
        previous, last_grab = self._source_context, self._last_grab_at
        self._source_context, self._last_grab_at = context, now
        if after and (after.pid == os.getpid() or after.is_shell):
            self._source_paused = True
            self._interrupt_context()
            return False
        if before != after:
            self._source_paused = False
            if (before.identity if before else None) != context[2]:
                self._change_capture_source()
            else:
                self._interrupt_context()
            return False
        self._source_paused = False
        if previous is not None and context != previous:
            self._change_capture_source()
        elif last_grab is not None and now - last_grab >= self.CONTEXT_GAP_SECONDS:
            if self._visit_status == "observed":
                # A slow router may itself cause this gap. Fresh identical pixels
                # can confirm that candidate, with a new identity check at merge.
                self._context_interrupted = self._requires_selection = True
            else:
                self._interrupt_context()
        return self._capture_lock is None

    def _change_capture_source(self) -> None:
        if self._has_live_practice():
            self._lock_capture("Contesto cambiato", "La finestra o il monitor è cambiato durante la cattura della pratica.")
        else:
            self._interrupt_context()

    def _create_mss_context(self) -> Any:
        import mss as _mss  # type: ignore

        return _mss.mss()

    def _reset_mss_context(self) -> None:
        if self._mss_ctx is not None:
            try:
                self._mss_ctx.close()
            except Exception:
                pass
            self._mss_ctx = None

    def _handle_capture_failure(self, exc: Exception) -> None:
        """Back off and wait for monitor recovery instead of killing the background daemon."""
        self._consecutive_capture_errors += 1
        now = monotonic()
        if self._screen_unavailable_since is None:
            self._screen_unavailable_since = now
            self.health_changed.emit("waiting_screen", str(exc))
            self.tick.emit(f"[Cattura] Schermo temporaneamente non disponibile, riprovo automaticamente: {exc}")
        elif self._consecutive_capture_errors >= 2:
            self._reset_mss_context()
            self.tick.emit(f"[Cattura] Schermo ancora non disponibile (tentativo {self._consecutive_capture_errors}): {exc}")

        elapsed = now - self._screen_unavailable_since
        if elapsed >= self.SCREEN_UNAVAILABLE_ALERT_SECONDS and not self._screen_unavailable_alerted:
            self._screen_unavailable_alerted = True
            self.alert.emit(
                "screen_unavailable",
                "warning",
                "Schermo non acquisibile",
                "Il monitor selezionato è bloccato o temporaneamente non disponibile. "
                "La cattura riprenderà automaticamente appena torna visibile.",
            )

        exponent = min(max(0, self._consecutive_capture_errors - 1), self._BACKOFF_MAX_EXPONENT)
        backoff = min(
            self.BACKOFF_MAX_SECONDS,
            self.BACKOFF_INITIAL_SECONDS * (1 << exponent),
        )
        self._stop_event.wait(backoff)

    def _mark_capture_recovered(self) -> None:
        if self._consecutive_capture_errors == 0 and self._screen_unavailable_since is None:
            return
        self._consecutive_capture_errors = 0
        self._screen_unavailable_since = None
        self._screen_unavailable_alerted = False
        self.health_changed.emit("ok", "")
        self.tick.emit("[Cattura] Schermo nuovamente disponibile: cattura ripresa.")

    def _pause_for_missing_monitor(self, index: int, available: int) -> None:
        """Another monitor is never a stand-in for the configured one: capture pauses until it returns."""
        self._source_paused = True
        # mss enumerates monitors once per context: a fresh one sees a monitor plugged back in.
        self._reset_mss_context()
        if self._missing_monitor == index:
            return
        self._missing_monitor = index
        self._change_capture_source()
        message = (
            f"Il monitor {index} configurato per la cattura non è collegato "
            f"(monitor disponibili: {available}). La cattura è sospesa e riprende "
            "da sola quando il monitor torna disponibile."
        )
        self.health_changed.emit("waiting_screen", message)
        self.tick.emit(f"⚠️ [Cattura] {message}")
        self.alert.emit("monitor_missing", "warning", "Monitor non disponibile", message)

    def _mark_monitor_present(self, index: int) -> None:
        if self._missing_monitor is None:
            return
        self._missing_monitor = None
        self.health_changed.emit("ok", "")
        self.tick.emit(f"[Cattura] Monitor {index} di nuovo disponibile: cattura ripresa.")

    def _grab_raw(self) -> Optional[Image.Image]:
        """
        Cattura il frame raw del monitor configurato (mss – veloce e cross‑platform).

        Usa config.monitor_index (1..N). Se l'indice non esiste la cattura resta in pausa
        con un avviso, senza ripiegare su un altro monitor, finché il monitor non torna.
        Nessun preprocess: serve solo per dedup; il preprocess è in _preprocess().
        """
        # Inizializza il contesto mss una volta sola (non ad ogni frame)
        if self._mss_ctx is None:
            try:
                self._mss_ctx = self._create_mss_context()
            except ImportError as exc:
                self.alert.emit(
                    "mss_missing",
                    "critical",
                    "Cattura schermo non disponibile",
                    f"Componente di cattura mancante ({exc}). Reinstalla o ripristina il pacchetto Edge Agent.",
                )
                self.on_error(RuntimeError(f"mss non disponibile: {exc}"))
                self.stop()
                return None
            except Exception as exc:  # noqa: BLE001
                self._handle_capture_failure(exc)
                return None

        self._source_paused = False
        try:
            sct = self._mss_ctx
            monitors = sct.monitors  # [0]=all, [1..]=per-monitor
            idx = int(self.config.monitor_index or 1)
            if idx < 1 or idx >= len(monitors):
                self._pause_for_missing_monitor(idx, len(monitors) - 1)
                return None
            self._mark_monitor_present(idx)
            mon = monitors[idx]
            before = self._capture_window(mon)
            shot = sct.grab(mon)
            after = self._capture_window(mon)
            if self._tracks_selection and not self._check_capture_source(idx, mon, before, after):
                return None
            img = Image.frombytes('RGB', shot.size, shot.rgb)
            # Riporta l'inquadratura sulla finestra applicativa: i prototipi del
            # router, la ROI del classificatore e le bande RETRY_AREAS della
            # pipeline sono tarati su screenshot di finestra, e su un frame a
            # schermo intero le stesse coordinate relative cadono su contenuto
            # diverso. (CONTENT_CROP invece non si applica piu' al percorso
            # live: ADR 0010.)
            full_size = img.size
            self._window_partial = False
            self._window_clipped_sides = ()
            self._clear_prepared_frame()
            self._screen_decision = None
            locator = (
                self._locate_window_in_frame
                if self.router is not None and callable(getattr(self.router, "locate_window", None))
                else None
            )
            img, strategy = normalize_frame(
                img, mon, lambda: self._window_rect(after), content_locator=locator,
                # The head reads what the locator reads, a plain desktop too (ADR 0071).
                skip_background=locator is not None and self._screen_head_state() is True and not self._manual_grab,
            )
            self._bind_located_candidate(img, strategy)
            self._unframed = strategy == UNCHANGED
            self._announce_framing(strategy, full_size, img.size)
            self._mark_capture_recovered()
            return img
        except Exception as exc:  # noqa: BLE001
            self._handle_capture_failure(exc)
            return None

    def _bind_located_candidate(self, img: Image.Image, strategy: str) -> None:
        """Bind a locator verdict or crop digest only when it matches the final frame and clipped sides."""
        candidate, self._located_candidate = self._located_candidate, None
        if candidate is None or strategy == UNCHANGED:
            return
        if candidate.kind == "full":
            if img is candidate.source_frame and candidate.verdict is not None:
                self._prepared_route = (
                    img, candidate.verdict_clipped_sides, classification_to_router_result(candidate.verdict)
                )
            elif candidate.verdict is not None:
                logger.debug(
                    "screen_monitor.reuse_skipped kind=full strategy=%s final_size=%s source_size=%s",
                    strategy, img.size, candidate.source_frame.size,
                )
            return
        rect = candidate.rect
        crop_identity = candidate.crop_identity
        if rect is None or crop_identity is None:
            return
        full_box = (0, 0, candidate.source_frame.width, candidate.source_frame.height)
        same_crop = (
            valid_crop_rect(rect, candidate.source_frame.size) == rect
            and img.size == crop_identity[0]
            and img.mode == crop_identity[1]
            and (
                (candidate.within_os and rect != full_box and strategy == CONTENT_RECT)
                or (candidate.within_os and rect == full_box and img is candidate.source_frame)
                or (not candidate.within_os and strategy == CONTENT_RECT)
            )
        )
        if not same_crop:
            if candidate.verdict is not None:
                logger.debug(
                    "screen_monitor.reuse_skipped kind=crop strategy=%s rect=%s final_size=%s",
                    strategy, rect, img.size,
                )
            return
        self._prepared_frame_identity = (img, crop_identity)
        if candidate.verdict is not None:
            self._prepared_route = (
                img, candidate.verdict_clipped_sides, classification_to_router_result(candidate.verdict)
            )

    def _screen_head_state(self) -> Optional[bool]:
        """Whether the router's screen head decides the captures (ADR 0071): None for a router without one, False
        when its head is missing or damaged, and then nothing is acquired automatically."""
        reads = getattr(self.router, "reads_screen_head", None)
        return reads() if callable(reads) else None

    def _cached_crop(
        self, frame: Image.Image, within_os_window: bool
    ) -> Optional[Tuple[Image.Image, bytes]]:
        """The cached window's pixels in `frame` and their digest, when the cache was made on a frame like it."""
        if (
            self._cached_window_rect is None
            or self._cached_window_frame_size != frame.size
            or self._cached_window_within_os != within_os_window
        ):
            return None
        crop = frame.crop(self._cached_window_rect)
        return crop, hashlib.blake2b(crop.tobytes(), digest_size=16).digest()

    def _locate_window_in_frame(
        self, frame: Image.Image, within_os_window: bool
    ) -> Optional[Tuple[int, int, int, int]]:
        """Locate BPER inside `frame`, reusing the cached rectangle while its borders and page hold.

        With a screen head (ADR 0071) the head reads `frame` and frames the page itself: its box is snapped to the
        window's edges, and a frame with no catalogue page is not framed at all."""
        self._located_candidate = None
        if self.router is None:
            return None
        head = self._screen_head_state()
        cached = self._cached_crop(frame, within_os_window)
        if head is None:
            return self._locate_window(frame, within_os_window, cached)
        if (cached is not None and cached[1] == self._cached_window_crop_hash
                and self._cached_screen_decision is not None):
            # The same pixels: the same page, framed the same.
            self._screen_decision = self._cached_screen_decision
            self._window_partial = self._cached_window_partial
            self._window_clipped_sides = self._cached_window_clipped_sides
            return self._frame_candidate(frame, within_os_window, self._cached_window_rect, cached)
        self._alert_screen_head_unavailable(head)
        observed = self._observe_screen(frame) if head else None
        match, reading = observed if observed is not None else (None, None)
        if reading is None or reading.identity.page is None or reading.box is None:
            if self._manual_grab:  # the operator names the page: frame it as before the head (ADR 0050, 0071)
                self._cached_screen_decision = None  # the locator's cache must not pair new pixels with the old page
                return self._locate_window(frame, within_os_window, cached)
            self._clear_window_cache()
            self._record_decision(frame, match, reading, None)
            return None
        box = box_to_pixels(reading.box, frame.size)
        held = self._cached_window_rect
        if (cached is not None and held is not None and edges_hold(frame, held)
                and iou(held, box) >= HEAD_BOX_MIN_IOU):
            rect = held  # the same window, another page in it: its borders hold where the head sees the page
            partial, sides = self._cached_window_partial, self._cached_window_clipped_sides
        else:
            # A panel or taskbar is the edge of the screen a docked or maximized window meets, not a cut.
            rect, visibility = frame_window_in_work_area(frame, box)
            partial = visibility.partial
            sides = tuple(dict.fromkeys((*visibility.clipped_sides, *visibility.covered_sides)))
        self._window_partial, self._window_clipped_sides = partial, sides
        decision = self._record_decision(frame, match, reading, rect)
        crop = frame.crop(rect)
        crop_hash = hashlib.blake2b(crop.tobytes(), digest_size=16).digest()
        if decision.page is None:
            self._clear_window_cache()
            self._window_partial, self._window_clipped_sides = partial, sides
        else:
            self._cached_window_rect = rect
            self._cached_window_frame_size = frame.size
            self._cached_window_crop_hash = crop_hash
            self._cached_window_within_os = within_os_window
            self._cached_window_partial = partial
            self._cached_window_clipped_sides = sides
            self._cached_window_rejected = False
            self._cached_screen_decision = decision
        self._log_localization(rect, decision.page, decision.score, 0.0, f"head|partial={partial}", held == rect)
        return self._frame_candidate(frame, within_os_window, rect, (crop, crop_hash))

    def _frame_candidate(
        self,
        frame: Image.Image,
        within_os_window: bool,
        rect: Tuple[int, int, int, int],
        crop: Tuple[Image.Image, bytes],
    ) -> Tuple[int, int, int, int]:
        """Hand `rect` to the framing, with its digest so the duplicate check does not hash it again."""
        self._located_candidate = _LocatedCandidate(
            "crop", frame, within_os_window, rect, (crop[0].size, crop[0].mode, crop[1]),
        )
        return rect

    def _alert_screen_head_unavailable(self, head: bool | None) -> None:
        """Tell the operator once that automatic capture is suspended because the shipped head is missing."""
        if head is not False or self._screen_head_alerted:
            return
        self._screen_head_alerted = True
        self.alert.emit(
            "screen_head_unavailable", "critical", "Riconoscimento dello schermo non disponibile",
            "La cattura automatica è sospesa: il file della testa dello schermo manca o è danneggiato. "
            "Lo scatto manuale resta disponibile. Ripristina il pacchetto completo di Edge Agent e riavvia l’app.",
        )

    def _record_decision(
        self,
        frame: Image.Image,
        match: Any,
        reading: Any,
        rect: Optional[Tuple[int, int, int, int]],
    ) -> ScreenDecision:
        """Decide on `frame` from the head's reading and where its page was framed, and log it."""
        decision = decide_screen(reading, frame.size, valid_crop_rect(rect, frame.size))
        # Only disambiguate an accepted PEF detail. A visible tab cannot admit
        # an unknown application, a missing head or a disagreement on framing.
        if (rect is not None and decision.page in ("screen 4", "screen 5", "screen 9")
                and reading.identity.application == "bper-pef"):
            visible = visible_detail_page(frame.crop(rect))
            if visible is not None and visible != decision.page:
                decision = ScreenDecision(visible, decision.score, None)
        self._screen_decision = decision
        self._log_examples(match, decision.page)
        identity = getattr(reading, "identity", None)
        sig = (getattr(identity, "application", None), getattr(identity, "page", None), decision.reason, rect, decision.page)
        if sig != self._last_decision_sig:
            self._last_decision_sig = sig
            box = getattr(reading, "box", None)
            logger.info(
                "screen_monitor.decide application=%s page=%s share=%.2f box=%s reason=%s framed=%s",
                sig[0], sig[1], decision.score, "-" if box is None else ",".join(f"{value:.2f}" for value in box),
                decision.reason or "-", rect,
            )
            if decision.page is not None and decision.page != sig[1]:
                logger.info("screen_monitor.detail head=%s visible=%s", sig[1], decision.page)
        return decision

    def _locate_window(
        self,
        frame: Image.Image,
        within_os_window: bool,
        cached_crop: Optional[Tuple[Image.Image, bytes]],
    ) -> Optional[Tuple[int, int, int, int]]:
        """The window rectangle the router locates in `frame`, from the cache while its borders and page hold."""
        if cached_crop is not None:
            cached = self._cached_window_rect
            crop, crop_hash = cached_crop
            if crop_hash == self._cached_window_crop_hash:
                self._window_partial = self._cached_window_partial
                self._window_clipped_sides = self._cached_window_clipped_sides
                self._located_candidate = _LocatedCandidate(
                    "crop", frame, within_os_window, cached, (crop.size, crop.mode, crop_hash),
                )
                return cached
            verify = getattr(self.router, "verify_window", None)
            if not self._cached_window_rejected and edges_hold(frame, cached) and callable(verify):
                verdict = verify(crop)
                if verdict is not None and getattr(verdict, "label", None) is not None:
                    self._cached_window_crop_hash = crop_hash
                    self._window_partial = self._cached_window_partial
                    self._window_clipped_sides = self._cached_window_clipped_sides
                    self._log_localization(
                        cached, verdict.label, float(verdict.score), 0.0, "cache-revalidated", True
                    )
                    reusable = verdict if isinstance(verdict, Classification) else None
                    self._located_candidate = _LocatedCandidate(
                        "crop", frame, within_os_window, cached, (crop.size, crop.mode, crop_hash), reusable, (),
                    )
                    return cached
            self._clear_window_cache()

        location = self.router.locate_window(frame, within_os_window=within_os_window)
        self._log_screen(frame, getattr(location, "page", None))
        if location is None:
            return None
        partial = bool(getattr(location, "partial", False))
        clipped_sides = tuple(getattr(location, "clipped_sides", ()))
        self._log_localization(
            location.rect,
            location.page,
            float(location.score),
            float(location.sweep_score),
            f"{location.reason}|partial={partial}",
            bool(getattr(location, "from_cache", False)),
        )
        raw_verdict = getattr(location, "verdict", None)
        reusable = raw_verdict if isinstance(raw_verdict, Classification) else None
        verdict_sides = tuple(getattr(location, "verdict_clipped_sides", ()))
        if location.rect is not None:
            crop = frame.crop(location.rect)
            crop_hash = hashlib.blake2b(crop.tobytes(), digest_size=16).digest()
            self._cached_window_rect = location.rect
            self._cached_window_frame_size = frame.size
            self._cached_window_crop_hash = crop_hash
            self._cached_window_within_os = within_os_window
            self._cached_window_partial = partial
            self._cached_window_clipped_sides = clipped_sides
            self._cached_window_rejected = location.page is None
            self._window_partial = partial
            self._window_clipped_sides = clipped_sides
            self._located_candidate = _LocatedCandidate(
                "crop", frame, within_os_window, location.rect,
                (crop.size, crop.mode, crop_hash), reusable, verdict_sides,
            )
        elif reusable is not None:
            self._located_candidate = _LocatedCandidate(
                "full", frame, verdict=reusable, verdict_clipped_sides=verdict_sides,
            )
        return location.rect

    def _observe_screen(self, frame: Image.Image) -> Optional[Tuple[Any, Any]]:
        """What the whole frame shows by its nearest examples and by the trained head; None when reading failed."""
        observe = getattr(self.router, "observe_screen", None)
        try:
            if callable(observe):
                return observe(frame)
            recognize = getattr(self.router, "recognize_screen", None)
            return (recognize(frame) if callable(recognize) else None), None
        except Exception as exc:  # a failed reading acquires nothing, and the next frame is read again
            logger.warning("screen_monitor.observe failed: %s", exc)
            return None

    def _log_screen(self, frame: Image.Image, located_page: Optional[str]) -> None:
        """Record what the whole frame shows, by its nearest examples (ADR 0067) and by the trained head (ADR 0070),
        beside the located page, for a router whose head does not decide: the answers change no capture."""
        observed = self._observe_screen(frame)
        if observed is None:
            return
        match, reading = observed
        self._log_examples(match, located_page)
        if reading is not None:
            sig = (reading.identity.application, reading.identity.page, located_page)
            if sig != self._last_head_sig:
                self._last_head_sig = sig
                box = "-" if reading.box is None else ",".join(f"{value:.2f}" for value in reading.box)
                logger.info(
                    "screen_monitor.head application=%s page=%s share=%.2f box=%s located=%s",
                    reading.identity.application, reading.identity.page, reading.share, box, located_page,
                )

    def _log_examples(self, match: Any, located_page: Optional[str]) -> None:
        if match is not None:
            sig = (match.identity.application, match.identity.page, match.votes, located_page)
            if sig != self._last_screen_sig:
                self._last_screen_sig = sig
                logger.info(
                    "screen_monitor.shows application=%s page=%s similarity=%.2f votes=%d located=%s",
                    match.identity.application, match.identity.page, match.similarity, match.votes, located_page,
                )

    def _log_localization(
        self,
        rect: Optional[Tuple[int, int, int, int]],
        page: Optional[str],
        score: float,
        sweep_score: float,
        reason: str,
        from_cache: bool,
    ) -> None:
        """Record rectangle, scores, and reason in logs only (never in the operator navigation UI)."""
        sig = (rect, page, reason, from_cache)
        if sig == self._last_localization_sig:
            return
        self._last_localization_sig = sig
        logger.info(
            "screen_monitor.locate rect=%s page=%s score=%.3f sweep=%.3f reason=%s cache=%s",
            rect,
            page,
            score,
            sweep_score,
            reason,
            from_cache,
        )

    def _announce_framing(
        self,
        strategy: str,
        full_size: Tuple[int, int],
        framed_size: Tuple[int, int],
    ) -> None:
        """Dichiara nel feed quale strategia ha inquadrato il frame.

        Una volta sola per strategia: a 3 FPS una riga per frame seppellirebbe il
        log. UNCHANGED e' l'unica che vale un avviso: un monitor intero senza la
        finestra BPER non va al riconoscimento (ADR 0050), quindi la cattura
        automatica resta sospesa finche' la finestra non torna inquadrata.
        """
        if strategy == self._last_framing_strategy:
            return
        self._last_framing_strategy = strategy

        w, h = full_size
        fw, fh = framed_size
        if strategy == UNCHANGED:
            title_filter = (getattr(self.config, "window_title_contains", "") or "").strip()
            if title_filter:
                detail = f"Nessuna finestra col titolo «{title_filter}»"
                alert_msg = (
                    f"Nessuna finestra «{title_filter}» trovata sul monitor: "
                    "la cattura automatica è sospesa finché la finestra non torna visibile."
                )
            else:
                detail = "Nessuna finestra applicativa rilevata sul monitor"
                alert_msg = (
                    "Nessuna finestra applicativa rilevata sul monitor: "
                    "la cattura automatica è sospesa finché la finestra non torna visibile."
                )
            self.tick.emit(
                f"⚠️ Inquadratura non normalizzata (unchanged): il frame resta {w}x{h}. "
                f"{detail} e nessuno sfondo uniforme attorno: la cattura automatica è sospesa "
                "finché la finestra non torna inquadrata."
            )
            self.alert.emit(
                "framing_unchanged",
                "warning",
                "Finestra applicativa non inquadrata",
                alert_msg,
            )
        else:
            self.tick.emit(
                f"[Inquadratura] {strategy}: {w}x{h} → {fw}x{fh}"
            )

    def _header_of(self, raw: Image.Image) -> HeaderSignature | None:
        """Header signature of the normalized raw frame; best-effort, never of the OCR image."""
        try:
            return header_signature(raw)
        except Exception:  # noqa: BLE001
            return None

    def _preprocess(self, img: Image.Image, *, keep_note_source: bool = False) -> Image.Image:
        """Only routed notes require both images. The simple emulator probe has no page yet."""
        try:
            return preprocess_for_ocr(
                img,
                scale=self.config.image_scale,
                unsharp_amount=self.config.unsharp_amount,
                unsharp_radius=self.config.unsharp_radius,
                unsharp_threshold=self.config.unsharp_threshold,
                contrast_stretch=True,
                keep_note_source=keep_note_source,
            )
        except Exception:
            if keep_note_source:
                raise
            return img

    def _is_duplicate_frame(self, img: Image.Image) -> bool:
        """
        Ritorna True se il frame è "uguale" al precedente (entro una soglia pHash),
        in modo da evitare lavoro inutile / upload duplicati.
        """
        try:
            resized = img.resize((256, 256))
            cur_hash = imagehash.phash(resized)
        except Exception:
            # Se per qualche ragione fallisce il pHash, non facciamo dedup
            return False

        if self._last_frame_hash is None:
            self._last_frame_hash = cur_hash
            return False

        dist = self._last_frame_hash - cur_hash
        threshold = getattr(self.config, "dedup_threshold", None) or self.DEDUP_HASH_THRESHOLD
        if dist <= threshold:
            # Frame troppo simile al precedente
            return True

        self._last_frame_hash = cur_hash
        return False

    # ------------------------------------------------------------------ detection

    def _detect_page(self, img: Image.Image) -> Tuple[Optional[str], float, dict]:
        """Usa il classificatore locale offline per riconoscere la pagina."""
        self._last_route_reason = None
        self._last_route_result = None
        self._manual_route = False
        if self.router is None and self.classifier is None:
            return None, 0.0, {}

        prepared = self._prepared_route
        self._prepared_route = None
        decision, self._screen_decision = self._screen_decision, None
        head = self._screen_head_state() if self.router is not None else None
        if decision is None and head is not None:
            # A frame the head did not read, a plain desktop framed without it too, is not acquired.
            self._alert_screen_head_unavailable(head)
            decision, self._screen_decision = self._record_decision(img, None, None, None), None
        if self.router is not None:
            clipped = tuple(self._window_clipped_sides)
            if decision is not None:  # the screen head decides (ADR 0071): the router is not asked
                res = RouterResult(decision.page, decision.score, {}, reason=decision.reason)
            elif prepared is not None and prepared[0] is img and prepared[1] == clipped:
                res: RouterResult = prepared[2]
            else:
                if prepared is not None and prepared[0] is img and prepared[1] != clipped:
                    logger.debug(
                        "screen_monitor.reuse_skipped verdict_sides=%s clipped_sides=%s",
                        prepared[1], clipped,
                    )
                route_aligned = getattr(self.router, "route_aligned", None)
                if clipped and callable(route_aligned):
                    res = route_aligned(img, clipped)
                else:
                    res = self.router.route(img)
            self._last_route_result = res
            if res.page_type:
                label = self._page_for_reader(res.page_type)
                resolved = self.registry.resolve(label)
                if resolved is None:
                    return None, float(res.confidence), {}
                self._last_router_error = None
                self.tick.emit(
                    f"[Router] Riconosciuta: «{resolved.name}» (score={res.confidence:.3f})"
                )
                return label, float(res.confidence), dict(res.fields or {})
            reason = getattr(res, "reason", None)
            self._last_route_reason = reason
            if reason and reason not in self._PAUSE_REJECT_REASONS and reason != self._last_router_error:
                self.tick.emit(f"[Router] Errore riconoscimento: {reason}")
                self._last_router_error = reason
            return None, 0.0, {}

        # Solo classificatore locale
        label, score = self.classifier.classify(img) if self.classifier else (None, 0.0)
        self._last_route_result = RouterResult(label, float(score or 0.0), {})
        if label is not None:
            label = self._page_for_reader(label)
            resolved = self.registry.resolve(label)
            shown = resolved.name if resolved else label
            self.tick.emit(f"[ML] Riconosciuta: «{shown}» (score={score:.3f})")
        return label, float(score or 0.0), {}

    def _reads_view_from_text(self, page: PageDef) -> bool:
        """An automatic capture of Elenco Pratiche or Gestione Fidi: the reader names its view; a manual shot keeps
        the operator's."""
        return page.template in TEXT_VIEW_PAGES and not self._manual_route

    def _page_for_reader(self, label: str) -> str:
        """The views of Elenco Pratiche, and those of Gestione Fidi, are one page for the router; the reader names
        the view from its text (ADR 0050, 0065)."""
        page = self.registry.resolve(label)
        return (text_view_page(page.template) if page is not None else None) or label

    # ------------------------------------------------------------------ upload

    def _upload_page(
        self,
        job_id: str,
        img: Image.Image,
        page: PageDef,
        confidence: float = 0.0,
        fields: Optional[dict] = None,
        view: str = "",
        header: HeaderSignature | None = None,
    ) -> Optional[int]:
        """Return the accepted capture sequence, or None when enqueue failed."""
        if page.order > 0:
            filename = f"{page.order:02d}-{page.slug}.png"
        else:
            filename = f"{page.slug}-{uuid.uuid4().hex}.png"

        if self.api_client and hasattr(self.api_client, "ingest_frame"):
            try:
                sequence = self.api_client.ingest_frame(
                    job_id=job_id,
                    img=img,
                    page_no=page.order,
                    page_type=page.name,
                    confidence=confidence,
                    fields_json=json.dumps(fields or {}),
                    **({"practice_view": view} if view else {}),
                    **({"header_signature": signature_to_string(header)} if header is not None else {}),
                    # The text names the page and the view of an automatic capture (ADR 0066); a page or a view
                    # chosen by hand keeps its name (ADR 0050).
                    **({} if self._manual_route else {"view_from_text": True}),
                )
                self.tick.emit(f"📤 In coda per estrazione: {filename}")
                return sequence
            except Exception as exc:  # noqa: BLE001
                self.on_error(exc)
                return None

        self.tick.emit(f"[ERRORE] Client locale non configurato correttamente per {filename}")
        return None

    # ------------------------------------------------------------------ forza scatto manuale
    @QtCore.pyqtSlot(str)
    def force_capture(self, page_name: str) -> None:
        """Request a manual shot without touching camera or capture state."""
        if not self._stop_requested:
            self._commands.put(("manual", (self.job_id_getter(), page_name)))

    def _execute_manual_capture(self, page_name: str) -> str:
        """Process the UI request in the same thread as automatic capture."""
        if self._capture_lock is not None:
            return "Scatto annullato. Riprendi la cattura e riprova."
        try:
            if not self._router_ready:
                return "Preparazione della cattura in corso. Riprova tra qualche secondo."

            job_id = self.job_id_getter()
            if not job_id:
                return "Scatto annullato. Avvia la cattura e riprova."

            page = self.registry.resolve(page_name)
            if page is None:
                return "Scatto annullato. Seleziona una vista PEF e riprova."

            self._manual_grab = True
            try:
                raw = self._grab_raw()
            finally:
                self._manual_grab = False
            if self._capture_lock is not None:
                return "Scatto annullato. Riprendi la cattura e riprova."
            self._camera_unavailable = raw is None and not self._source_paused
            if raw is None or self._stop_requested:
                if raw is None:
                    self._interrupt_context()
                self._emit_navigation()
                return "Scatto non disponibile. Mostra la schermata PEF e riprova."
            if self._window_partial:
                return "Scatto non acquisito. Scopri tutta la finestra PEF e riprova."
            self._observe_frame(raw)
            if self._has_live_practice() and self._check_workflow_transition(page):
                return "Scatto annullato. Verifica la pratica e riprova."
            pending = (
                self._pending_captures.get((job_id, self._visit_pending))
                if self._visit_pending is not None else None
            )
            # A capture whose view the text will name does not hold the operator's choice of that view.
            if pending is not None and pending[1].name == page.name and not pending[2]:
                return f"Vista già in coda · {page.name}"
            # Seed the same frame reference used by automatic confirmation.
            # The first manual shot may precede any automatic routing attempt.
            self._is_duplicate_frame(raw)
            self._last_route_result = None
            self._manual_route = True
            self._frame_header = self._header_of(raw)
            sequence = self._acquire(job_id, raw, page, 0.0, {})
            if sequence is None:
                return "Scatto non salvato. Controlla lo stato della cattura e riprova."
            return f"Scatto accodato · {page.name}"
        except Exception as exc:  # noqa: BLE001
            self.on_error(exc)
            return "Scatto non riuscito. Mostra la schermata PEF e riprova."
        finally:
            self._clear_prepared_frame()
