"""The process map follows observed screens while extraction is still pending."""

from PyQt6 import QtWidgets

import app_paths
from llm_router import RouterResult
from page_registry import PageRegistry
from screen_workflow import load_installed_workflow
from ui.process_map import ProcessMap


def test_process_map_keeps_returns_in_visit_order(qapp: QtWidgets.QApplication) -> None:
    view = ProcessMap()
    view.set_running(True)
    for page, status in (
        ("Elenco Soggetti", "observed"),
        ("Elenco Soggetti", "pending"),
        ("Note da Richiesta", "observed"),
        ("Elenco Soggetti", "observed"),
    ):
        view.show_progress("session", {"current_page": page, "status": status})

    visits = view.findChild(QtWidgets.QTreeWidget, "processVisits")
    assert [visits.topLevelItem(i).text(1) for i in range(visits.topLevelItemCount())] == [
        "Elenco Soggetti", "Note da Richiesta", "Elenco Soggetti",
    ]


def test_process_map_marks_the_last_recognized_view_as_historical(qapp: QtWidgets.QApplication) -> None:
    view = ProcessMap()
    view.set_running(True)
    view.show_progress("session", {"current_page": "Elenco Soggetti", "status": "observed"})
    view.show_progress("session", {"status": "unrecognized"})

    assert view.findChild(QtWidgets.QLabel, "processCurrent").text() == "Vista non riconosciuta"
    assert "Elenco Soggetti" in view.findChild(QtWidgets.QLabel, "processContext").text()


def test_process_map_shows_practice_only_after_the_current_screen_is_verified(
    qapp: QtWidgets.QApplication,
) -> None:
    view = ProcessMap()
    view.set_running(True)
    context = view.findChild(QtWidgets.QLabel, "processContext")
    pending = {"current_page": "Note da Richiesta", "status": "pending", "practice_number": "31"}
    view.show_progress("session", pending)
    assert "Pratica 31" not in context.text()
    assert "In coda" in context.text()

    view.show_progress("session", {**pending, "status": "captured", "screen_practice_number": "42"})
    assert "Pratica 42" in context.text()


def test_process_map_can_inspect_a_previous_router_decision(qapp: QtWidgets.QApplication) -> None:
    view = ProcessMap(debug=True)
    view.set_running(True)
    view.show_progress("session", {"current_page": "Elenco Soggetti", "status": "observed",
                                   "route_result": RouterResult("screen 4", 0.94, {}, margin=0.16)})
    view.show_progress("session", {"current_page": "Note da Richiesta", "status": "observed",
                                   "route_result": RouterResult("screen 9", 0.89, {})})

    visits = view.findChild(QtWidgets.QTreeWidget, "processVisits")
    visits.setCurrentItem(visits.topLevelItem(0))

    assert any("Esito router · screen 4" in label.text() for label in view.findChildren(QtWidgets.QLabel))
    assert view.findChild(QtWidgets.QLabel, "processCurrent").text() == "Note da Richiesta"


def test_process_map_shows_configured_transitions(qapp: QtWidgets.QApplication) -> None:
    view = ProcessMap()
    view.set_running(True)
    pages = PageRegistry.load(app_paths.templates_dir() / "prompts.json").acquirable("ml")
    view.show_progress("session", {"map_catalog": (load_installed_workflow(), tuple(pages))})

    graph = view.findChild(QtWidgets.QGraphicsView)
    assert "Gestione Fidi e Garanzie ↔ Note da Richiesta" in {item.toolTip() for item in graph.scene().items()}


def test_process_map_relabels_the_same_fidi_visit_after_a_pause(qapp: QtWidgets.QApplication) -> None:
    view = ProcessMap()
    view.set_running(True)
    view.show_progress("session", {"current_page": "Gestione Fidi e Garanzie", "status": "pending", "visit_id": 1})
    view.show_progress("session", {"status": "paused"})
    view.show_progress("session", {"current_page": "Tooltip IPOTECA", "status": "captured", "visit_id": 1})

    visits = view.findChild(QtWidgets.QTreeWidget, "processVisits")
    assert [visits.topLevelItem(i).text(1) for i in range(visits.topLevelItemCount())] == [
        "Tooltip IPOTECA", "Cattura in pausa",
    ]


def test_process_map_shows_pef_status_and_phase_for_the_verified_practice(qapp: QtWidgets.QApplication) -> None:
    view = ProcessMap()
    view.set_running(True)
    view.show_progress("session", {
        "current_page": "Note da Richiesta", "status": "captured", "screen_practice_number": "31",
        "practice_status": "LAV", "practice_phase": "PRO",
    })

    context = view.findChild(QtWidgets.QLabel, "processContext").text()
    assert "Pratica 31" in context and "Stato PEF LAV" in context and "Fase PRO" in context
