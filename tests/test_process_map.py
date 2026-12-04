"""The process map follows observed screens while extraction is still pending."""

from PyQt6 import QtWidgets

from llm_router import RouterResult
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
