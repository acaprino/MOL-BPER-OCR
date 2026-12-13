"""Exercise the capture tab at the worker signal boundary without grabbing a monitor."""

from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

pytest.importorskip("PyQt6.QtWidgets")
os.environ.setdefault("LLM_API_KEY", "test-key")

from PyQt6 import QtCore, QtWidgets
import theme
from config import AgentConfig
from local_extraction_client import ExportStatus
from ui import capture_tab
from workers.capture import BaseCaptureWorker


def test_workflow_notification_opens_the_map_without_a_cooldown(tab: capture_tab.CaptureTab) -> None:
    events = []
    tab.alert_raised.connect(events.append)

    tab._on_worker_alert("workflow_jump", "warning", "Salto nel flusso", "Vista saltata.")

    [event] = events
    assert (event.target_tab, event.cooldown_seconds) == ("process_map", 0.0)


class CaptureSource(BaseCaptureWorker):
    navigation_changed = QtCore.pyqtSignal(str, dict)

    def __init__(self, api_client: Any, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.choices: list[tuple[str, str, bool]] = []
        self.resumes: list[tuple[str, int, bool]] = []

    def start_capture(self) -> None:
        pass

    def force_capture(self, page: str) -> None:
        self.manual_page = page

    def set_page_available(self, ndg: str, page: str, available: bool) -> None:
        self.choices.append((ndg, page, available))

    def reopen_page(self, ndg: str, page: str) -> None:
        self.reopened = (ndg, page)

    def resume_capture(self, job_id: str, lock_id: int) -> None:
        self.resumes.append((job_id, lock_id, bool(visible_capture_warnings())))


class Session(QtCore.QObject):
    result_ready = QtCore.pyqtSignal(str, dict)
    frame_queued = QtCore.pyqtSignal(str, str)
    frame_finished = QtCore.pyqtSignal(str, str, str)
    practices_updated = QtCore.pyqtSignal(str)

    def start_job(self) -> str:
        return "current"

    def export_status(self, _job_id: str) -> ExportStatus:
        return ExportStatus(0, 0, False)


@pytest.fixture()
def tab(qapp: QtWidgets.QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[capture_tab.CaptureTab]:
    monkeypatch.setattr(capture_tab, "BPERCaptureWorker", CaptureSource)
    config = AgentConfig(config_path=tmp_path / "config.ini")
    config.show_capture_border = False
    widget = capture_tab.CaptureTab(config, Session())
    widget.start_capture()
    yield widget
    if widget.worker is not None:
        widget.stop_capture()
        widget.worker.finished.emit()
    widget.close()
    widget.deleteLater()
    qapp.sendPostedEvents(None, QtCore.QEvent.Type.DeferredDelete)


def snapshot(ndg: str) -> dict[str, Any]:
    return dict(practice_ndg=ndg, current_page="Fidi", next_page="Note", action="Apri la scheda delle note.",
                missing=["Note"], optional=["Tooltip garanzia"], unavailable=[], captured=["Fidi"],
                status="captured", identity_source="extracted")


def visible_capture_warnings() -> list[QtWidgets.QDialog]:
    return [
        window for window in QtWidgets.QApplication.topLevelWidgets()
        if isinstance(window, QtWidgets.QDialog)
        and window.objectName() == "captureLockOverlay"
        and window.isVisible()
    ]


def capture_lock(id_: int = 1) -> dict[str, Any]:
    return {"capture_lock": {"id": id_, "title": "Salto nel flusso", "message": "Fidi saltata."}}


def test_capture_lock_covers_the_configured_screen_and_ignores_close(tab: capture_tab.CaptureTab) -> None:
    tab.worker.navigation_changed.emit("current", capture_lock())
    [warning] = visible_capture_warnings()
    assert warning.isFullScreen()
    assert warning.screen() is QtWidgets.QApplication.screens()[tab.config.monitor_index - 1]
    assert warning.windowFlags() & QtCore.Qt.WindowType.WindowStaysOnTopHint
    assert warning.windowOpacity() == 1
    assert "Fidi saltata." in {label.text() for label in warning.findChildren(QtWidgets.QLabel)}
    warning.reject()
    warning.close()
    tab.worker.navigation_changed.emit("current", {"capture_lock": None})
    assert warning.isVisible()
    assert tab.worker.resumes == []


def test_acknowledgment_hides_lock_before_resuming_and_ignores_duplicate_snapshot(
    tab: capture_tab.CaptureTab,
) -> None:
    tab.worker.navigation_changed.emit("current", capture_lock(5))
    [warning] = visible_capture_warnings()
    warning.findChild(QtWidgets.QPushButton, "resumeCapture").click()
    assert tab.worker.resumes == [("current", 5, False)]
    tab.worker.navigation_changed.emit("current", capture_lock(5))
    assert not visible_capture_warnings()
    tab.worker.navigation_changed.emit("current", capture_lock(6))
    assert len(visible_capture_warnings()) == 1


def test_lock_ignores_other_sessions_but_survives_the_active_session_changing(
    tab: capture_tab.CaptureTab,
) -> None:
    tab.worker.navigation_changed.emit("previous", capture_lock())
    assert not visible_capture_warnings()
    tab.worker.navigation_changed.emit("current", capture_lock())
    [warning] = visible_capture_warnings()
    tab.job_id = "next"
    resume = warning.findChild(QtWidgets.QPushButton, "resumeCapture")
    resume.click()
    assert tab.worker.resumes == []
    assert warning.isVisible()
    tab.worker.navigation_changed.emit("next", capture_lock())
    resume.click()
    assert tab.worker.resumes == [("next", 1, False)]


def test_operator_can_stop_capture_from_the_fullscreen_warning(tab: capture_tab.CaptureTab) -> None:
    tab.worker.navigation_changed.emit("current", capture_lock())
    [warning] = visible_capture_warnings()
    warning.findChild(QtWidgets.QPushButton, "stopCapture").click()
    assert not visible_capture_warnings()
    assert tab.worker._stop_requested
    assert tab.worker.resumes == []


def test_watchdog_cannot_restart_a_locked_capture(tab: capture_tab.CaptureTab) -> None:
    tab.worker.navigation_changed.emit("current", capture_lock())
    tab.worker.unexpected_exit = True
    tab.worker.finished.emit()
    assert not visible_capture_warnings()
    assert not tab.is_running()


def test_navigation_shows_the_current_practice_and_every_outstanding_view(tab: capture_tab.CaptureTab) -> None:
    tab.worker.navigation_changed.emit("current", snapshot("100"))
    guide = tab.navigation_card
    assert "100" in guide.current.text() and "Fidi" in guide.current.text()
    assert "Note" in guide.next_step.text() and "Apri la scheda" in guide.next_step.text()
    assert [guide.views.itemText(i) for i in range(guide.views.count())] == [
        "Da acquisire · Note", "Se presente · Tooltip garanzia", "Acquisita · Fidi",
    ]


def test_skipped_views_stay_actionable_only_if_optional(tab: capture_tab.CaptureTab) -> None:
    progress = dict(snapshot("100"), action="")
    tab.worker.navigation_changed.emit("current", progress)
    tab.worker.navigation_changed.emit("current", dict(progress, skipped=["Note", "Tooltip garanzia"]))
    guide = tab.navigation_card
    assert guide.next_step.text() == "Prossima vista · Note"
    assert [guide.views.itemText(i) for i in range(guide.views.count())] == [
        "Saltata · Note", "Saltata · Tooltip garanzia", "Acquisita · Fidi",
    ]
    guide.views.setCurrentIndex(0)
    assert not guide.availability_button.isEnabled()
    guide.views.setCurrentIndex(1)
    assert guide.availability_button.text() == "Non applicabile"
    guide.availability_button.click()
    assert tab.worker.choices == [("100", "Tooltip garanzia", False)]


def test_long_directions_are_readable_in_a_short_window(
    tab: capture_tab.CaptureTab, qapp: QtWidgets.QApplication,
) -> None:
    theme.apply_theme(qapp)
    progress = snapshot("100")
    progress.update(
        current_page="Gestione Fidi e Garanzie - Tooltip Descrizione Garanzie (riga 1)",
        next_page="Gestione Fidi e Garanzie - Tooltip Descrizione Garanzie (riga 2)",
        action="Apri il tooltip sulla Descrizione della garanzia ipotecaria, se presente.",
    )
    tab.show()
    tab.worker.navigation_changed.emit("current", progress)
    tab.resize(900, 480)
    qapp.processEvents()
    step = tab.navigation_card.next_step
    assert tab.height() <= 480
    assert step.height() >= step.heightForWidth(step.width())


def test_optional_view_choice_is_bound_to_the_practice_on_screen(tab: capture_tab.CaptureTab) -> None:
    tab.worker.navigation_changed.emit("current", snapshot("100"))
    guide = tab.navigation_card
    guide.views.setCurrentIndex(1)
    guide.availability_button.click()
    assert tab.worker.choices == [("100", "Tooltip garanzia", False)]
    changed = snapshot("100")
    changed.update(optional=[], unavailable=["Tooltip garanzia"])
    tab.worker.navigation_changed.emit("current", changed)
    guide.views.setCurrentIndex(guide.views.findText("Non applicabile · Tooltip garanzia"))
    guide.availability_button.click()
    assert tab.worker.choices[-1] == ("100", "Tooltip garanzia", True)


def test_list_of_optional_views_can_show_which_guarantee_the_operator_is_excluding(
    tab: capture_tab.CaptureTab, qapp: QtWidgets.QApplication,
) -> None:
    progress = snapshot("100")
    progress["optional"] = [
        f"Gestione Fidi e Garanzie - Tooltip Descrizione Garanzie (riga {row})" for row in (1, 2)
    ]
    tab.resize(900, 600)
    tab.show()
    tab.worker.navigation_changed.emit("current", progress)
    views = tab.navigation_card.views
    views.setCurrentIndex(1)
    qapp.processEvents()
    views.showPopup()
    try:
        assert views.view().viewport().width() >= views.fontMetrics().horizontalAdvance(views.currentText())
    finally:
        views.hidePopup()


def test_exclusion_action_names_the_selected_view(tab: capture_tab.CaptureTab) -> None:
    progress = snapshot("100")
    tab.worker.navigation_changed.emit("current", progress)
    tab.navigation_card.views.setCurrentIndex(1)
    assert progress["optional"][0] in tab.navigation_card.availability_button.toolTip()


def test_an_old_job_cannot_replace_the_visible_checklist(tab: capture_tab.CaptureTab) -> None:
    tab.worker.navigation_changed.emit("current", snapshot("200"))
    tab.worker.navigation_changed.emit("previous", snapshot("100"))
    assert "200" in tab.navigation_card.current.text()


def test_operator_can_return_a_captured_view_to_the_checklist(tab: capture_tab.CaptureTab) -> None:
    tab.worker.navigation_changed.emit("current", snapshot("100"))
    guide = tab.navigation_card
    guide.views.setCurrentIndex(guide.views.findText("Acquisita · Fidi"))
    assert guide.availability_button.text() == "Da riacquisire"
    guide.availability_button.click()
    assert tab.worker.reopened == ("100", "Fidi")


def test_checklist_stays_open_on_the_highlighted_view_while_recognition_runs(tab: capture_tab.CaptureTab) -> None:
    tab.worker.navigation_changed.emit("current", snapshot("100"))
    combo = tab.navigation_card.views
    combo.showPopup()
    combo.view().setCurrentIndex(combo.model().index(1, 0))
    pending = snapshot("100")
    pending.update(practice_ndg=None, coverage_ndg="100", status="recognizing", current_page=None)
    tab.worker.navigation_changed.emit("current", pending)
    assert combo.view().currentIndex().data() == "Se presente · Tooltip garanzia"
    combo.hidePopup()


def test_leaving_the_banking_window_keeps_the_last_identified_checklist_actionable(tab: capture_tab.CaptureTab) -> None:
    tab.worker.navigation_changed.emit("current", snapshot("100"))
    tab.worker.navigation_changed.emit("current", {
        "status": "unrecognized", "current_page": None, "practice_ndg": None,
        "action": "Mostra la finestra PEF.", "missing": [], "optional": [], "unavailable": [], "captured": [],
    })
    guide = tab.navigation_card
    assert "100" not in guide.current.text()
    assert "100" in guide.view_count.text()
    guide.views.setCurrentIndex(guide.views.findText("Se presente · Tooltip garanzia"))
    guide.availability_button.click()
    assert tab.worker.choices == [("100", "Tooltip garanzia", False)]


def test_stopping_disables_availability_choices_before_the_worker_exits(tab: capture_tab.CaptureTab) -> None:
    tab.worker.navigation_changed.emit("current", snapshot("100"))
    guide = tab.navigation_card
    guide.views.setCurrentIndex(1)
    assert guide.availability_button.isEnabled()
    tab.stop_capture()
    assert not guide.availability_button.isEnabled()


def test_stopped_guide_labels_the_last_checklist_when_extraction_is_still_pending(tab: capture_tab.CaptureTab) -> None:
    progress = snapshot("100")
    progress.update(status="pending", next_page=None, practice_ndg=None, coverage_ndg="100")
    tab.worker.navigation_changed.emit("current", progress)
    tab.stop_capture()
    tab.worker.finished.emit()
    guide = tab.navigation_card
    assert "Cattura terminata" in guide.current.text() and "100" in guide.current.text()
    assert "Dati estratti" in guide.next_step.text()
    assert "Coda" in guide.next_step.text()
    assert guide.views.findText("Da acquisire · Note") >= 0


def test_new_selection_retires_the_previous_checklist_even_for_the_same_customer(tab: capture_tab.CaptureTab) -> None:
    first = dict(snapshot("100"), practice_number="31", decision_key="pef:31")
    tab.worker.navigation_changed.emit("current", first)
    guide = tab.navigation_card
    guide.views.setCurrentIndex(1)
    guide.availability_button.click()
    assert tab.worker.choices[-1] == ("pef:31", "Tooltip garanzia", False)
    tab.worker.navigation_changed.emit("current", dict(new_selection=True, status="pending",
                                                      missing=["Fidi"], captured=[], optional=[]))
    assert guide.views.count() == 1 and "Da acquisire" in guide.views.itemText(0)
    assert not guide.availability_button.isEnabled()
    assert "31" not in guide.current.text()
    tab.worker.navigation_changed.emit("current", dict(snapshot("100"), practice_number="42", decision_key="pef:42"))
    assert "42" in guide.current.text()


def test_capture_border_leaves_the_banking_window_visible_to_native_hit_testing(qapp: QtWidgets.QApplication) -> None:
    from ui.overlay import CaptureBorderOverlay

    overlay = CaptureBorderOverlay(QtCore.QRect(0, 0, 400, 300))
    try:
        overlay.set_screen_geometry(QtCore.QRect(100, 0, 600, 400))
        assert overlay.windowFlags() & QtCore.Qt.WindowType.WindowDoesNotAcceptFocus
        assert not overlay.mask().isEmpty()
        assert not overlay.mask().contains(overlay.rect().center())
        assert overlay.mask().contains(QtCore.QPoint(3, 3))
    finally:
        overlay.close()


def test_capture_border_is_not_drawn_when_the_configured_monitor_is_missing(
    qapp: QtWidgets.QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    from ui.overlay import CaptureBorderOverlay

    monkeypatch.setattr(capture_tab, "BPERCaptureWorker", CaptureSource)
    config = AgentConfig(config_path=tmp_path / "config.ini")
    config.show_capture_border = True
    config.monitor_index = len(QtWidgets.QApplication.screens()) + 1
    widget = capture_tab.CaptureTab(config, Session())
    try:
        widget.start_capture()
        borders = [
            window for window in QtWidgets.QApplication.topLevelWidgets()
            if isinstance(window, CaptureBorderOverlay) and window.isVisible()
        ]
        assert borders == []
    finally:
        widget.stop_capture()
        widget.worker.finished.emit()
        widget.close()
        widget.deleteLater()
        qapp.sendPostedEvents(None, QtCore.QEvent.Type.DeferredDelete)


def test_partial_window_shows_partial_label_and_uncover_instruction(tab: capture_tab.CaptureTab) -> None:
    progress = snapshot("100")
    progress.update(
        status="partial",
        next_page=None,
        action="Finestra visibile solo in parte. Scoprila tutta per acquisire questa vista.",
    )
    tab.worker.navigation_changed.emit("current", progress)
    guide = tab.navigation_card
    assert "visibile in parte" in guide.current.text()
    assert "Scoprila" in guide.next_step.text()


def test_paused_process_displays_dedicated_pause_text_in_navigation_card(tab: capture_tab.CaptureTab) -> None:
    progress = snapshot("100")
    progress.update(
        status="paused",
        process_state="paused",
        current_page=None,
        next_page=None,
        action="Cattura in pausa: torna su PEF per riprendere.",
    )
    tab.worker.navigation_changed.emit("current", progress)
    guide = tab.navigation_card
    assert "in pausa" in guide.current.text().lower()
    assert "da riprovare" not in guide.current.text().lower()
    assert "torna su PEF" in guide.next_step.text()
