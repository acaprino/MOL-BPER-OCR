"""The process map follows observed screens while extraction is still pending."""

from dataclasses import replace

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


def _pef_catalog():
    pages = PageRegistry.load(app_paths.templates_dir() / "prompts.json").acquirable("ml")
    return load_installed_workflow(), tuple(pages)


def _diagram(view: ProcessMap) -> set[str]:
    graph = view.findChild(QtWidgets.QGraphicsView)
    return {item.toolTip() for item in graph.scene().items()}


def test_operator_path_collapses_only_intra_stage_transitions(qapp: QtWidgets.QApplication) -> None:
    view = ProcessMap()
    view.set_running(True)
    workflow, pages = _pef_catalog()
    view.show_progress("session", {"map_catalog": (workflow, pages)})
    links = {s for s in _diagram(view) if "↔" in s or "→" in s}
    assert links == {
        "Risultato ricerca ↔ Elenco Soggetti",
        "Elenco Soggetti ↔ Gestione Fidi e Garanzie",
        "Gestione Fidi e Garanzie ↔ Note da Richiesta",
    }
    assert len(workflow.transitions) == 16


def test_one_way_walk_remains_one_way_after_grouping(qapp: QtWidgets.QApplication) -> None:
    view = ProcessMap()
    view.set_running(True)
    workflow, pages = _pef_catalog()
    workflow = replace(workflow, transitions=(
        ("screen 1", "screen 2"), ("screen 2", "screen 4"), ("screen 3", "screen 4"),
    ))
    view.show_progress("session", {"map_catalog": (workflow, pages)})
    graph = view.findChild(QtWidgets.QGraphicsView)
    assert graph.accessibleDescription() == "Risultato ricerca → Elenco Soggetti"


def test_pending_step_has_no_premature_acquisition_label(qapp: QtWidgets.QApplication) -> None:
    view = ProcessMap()
    view.set_running(True)
    catalog = _pef_catalog()
    view.show_progress("session", {"map_catalog": catalog, "current_page": catalog[1][3].name,
                                   "status": "pending", "captured": []})
    assert "Ora · In coda" in _diagram(view)


def test_list_needs_both_required_views_even_when_a_tooltip_is_captured(qapp: QtWidgets.QApplication) -> None:
    view = ProcessMap()
    view.set_running(True)
    catalog = _pef_catalog()
    first, extended, evidence = [p.name for p in catalog[1]][:3]
    view.show_progress("session", {"map_catalog": catalog, "current_page": evidence, "status": "captured",
                                   "captured": [first, evidence], "missing": [extended], "next_page": extended})
    assert "Ora · 1 di 2 viste di base" in _diagram(view)
    assert view.findChild(QtWidgets.QLabel, "processCurrent").text() == evidence
    assert extended in view.findChild(QtWidgets.QLabel, "processAction").text()


def test_optional_views_do_not_hold_back_base_coverage(qapp: QtWidgets.QApplication) -> None:
    view = ProcessMap()
    view.set_running(True)
    catalog = _pef_catalog()
    first, extended, evidence = [p.name for p in catalog[1]][:3]
    view.show_progress("session", {"map_catalog": catalog, "current_page": extended, "status": "captured",
                                   "captured": [first, extended], "optional": [evidence]})
    assert "Ora · Viste di base acquisite" in _diagram(view)
    view.show_progress("session", {"captured": [first], "unavailable": [evidence], "missing": [extended]})
    assert "1 di 2 viste di base" in _diagram(view)


def test_detailed_view_preserves_the_visit_when_switching_back(qapp: QtWidgets.QApplication) -> None:
    view = ProcessMap()
    view.set_running(True)
    catalog = _pef_catalog()
    fidi, mortgage = [catalog[1][i].name for i in (4, 7)]
    view.show_progress("session", {"map_catalog": catalog, "current_page": fidi, "status": "pending", "visit_id": 1})
    toggle = view.findChild(QtWidgets.QCheckBox, "processDetails")
    assert toggle is not None
    toggle.setChecked(True)
    assert f"{fidi} ↔ {mortgage}" in _diagram(view)
    view.show_progress("session", {"current_page": mortgage, "status": "captured", "visit_id": 1,
                                   "captured": [mortgage]})
    toggle.setChecked(False)
    assert "Ora · Da acquisire" in _diagram(view)
    assert f"{fidi} ↔ {mortgage}" not in _diagram(view)
    visits = view.findChild(QtWidgets.QTreeWidget, "processVisits")
    assert visits.topLevelItemCount() == 1
    assert visits.topLevelItem(0).text(1) == mortgage


def test_map_drops_stale_next_step_during_pause(qapp: QtWidgets.QApplication) -> None:
    view = ProcessMap()
    view.set_running(True)
    view.show_progress("session", {"map_catalog": _pef_catalog(), "status": "captured", "next_page": "Note"})
    prompt = view.findChild(QtWidgets.QLabel, "processAction")
    assert prompt is not None and "Note" in prompt.text()
    view.show_progress("session", {"status": "paused", "action": "Verifica la pratica."})
    assert prompt.text() == "Verifica la pratica."
    view.set_running(False)
    assert not prompt.text()
