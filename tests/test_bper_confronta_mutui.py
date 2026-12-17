"""Local comparison uses the register, never a post-hoc best matching screenshot."""
import importlib.util
from pathlib import Path

import numpy as np
import pytest


spec = importlib.util.spec_from_file_location("confronta", Path(__file__).parents[1] / "bper-emulator/confronta_mutui.py")
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


def test_comparison_does_not_pick_a_different_page_to_minimise_error() -> None:
    event = dict(video="V01", inizio="00:00:00.000", fine_esclusa="00:00:01.000",
                 bucket_verificato="Q-Task", schermata_verificata="Tab Dati aggiuntivi",
                 stato_verifica="concordante", candidati="data | loan", primo_frame="0", ultimo_frame="15")
    frame = np.ones((90, 160, 3), dtype=np.uint8) * 255
    pages = {"data": np.zeros((60, 96, 3), dtype=np.int16), "loan": np.ones((60, 96, 3), dtype=np.int16)*255}
    result = audit.compare(event, frame, [8, 0, 0, 0], {}, pages)
    assert result["vista_proposta"] == "data"
    assert result["mae_prima"] == ""
    assert result["mae_dopo"] == 255
    assert audit.route("Nuova PEF 3.0", "Modale PDF viewer") == "viewer"
    assert audit.route("PEF 2.0", "Chiusura pratica") == ""


def test_reconcile_event_times_and_reject_unmatched_transitions() -> None:
    timeline = [dict(video="V01", inizio="00:00:01.000")]
    edge = dict(video="V01", tempo="00:00:01.000", da="A", a="B")
    audit.annotate(timeline, [edge])
    assert timeline[0]["passaggio"] == "A → B"
    with pytest.raises(ValueError):
        audit.annotate(timeline, [dict(edge, tempo="00:00:01.500")])

def test_pdf_and_popup_match_the_foreground_without_guessing_a_specific_document() -> None:
    assert audit.document("PEF - CaReN (pag. 2/3)") == "caren"
    assert audit.document("Modale Visura catastale") == "visura"
    assert audit.document("Preventivo MutuiOnline") == "preventivo"
    assert audit.document("Certificazione Unica") == "generico"
    assert audit.route("Q-Task", "PaginaIncarico (tab Dati aggiuntivi) -> Loading PopupDatiAggiuntivi") == "editall"
    assert audit.route("Q-Task", "Loading") == ""
    assert audit.route("PEF 2.0", "Pagina logout PEF -> Ricerca Pratica") == ""

def test_distinguish_dialogs_and_errors_from_normal_dossier_access() -> None:
    assert audit.route("PEF 2.0", "Popup modale PDCGPC0002A") == "busy"
    assert audit.route("PEF 2.0", "Avvertenza PDCGPC0012A") == "exit_dialog"
    assert audit.route("PEF 2.0", "Pagina logout PEF") == "logout"
    assert audit.route("PEF Gestione Documentale / PDF", "Avviso errore PEF 2.0") == "access_error"
    assert audit.route("PEF 2.0", "Checklist Finanziaria") == "documents"


def test_v10_exit_warning_takes_precedence_over_the_historical_suspension_label() -> None:
    event = dict(video="V10", inizio="00:44:29.312", fine_esclusa="00:44:31.000",
                 bucket_verificato="PEF 2.0", schermata_verificata="Modale Avviso Sospendi",
                 stato_verifica="corretto", candidati="p4", applicativo="PEF 2.0")
    frame = np.ones((90, 160, 3), dtype=np.uint8)*255
    pages = {"exit_dialog": np.zeros((60, 96, 3), dtype=np.int16), "p4": np.ones((60,96,3))*255}
    result = audit.compare(event, frame, [0,0,0,0], {}, pages)
    assert result["vista_proposta"] == "exit_dialog"
    assert result["titolo"] == "Modale Avviso Sospendi"


@pytest.mark.parametrize(("title","expected"), [
    ("PDF → Documento identità","identita"), ("PDF CIE","identita"), ("PDF 730/2025","redditi"),
    ("Busta paga (PDF)","stipendio"), ("Cedolino pensione INPS","pensione"),
    ("PDF APE","energia"), ("Planimetria catastale","planimetria"), ("Conteggio estintivo","estinzione"),
    ("Domanda di mutuo","domanda"), ("Documento identità e busta paga","generico"),
    ("Modale PDF 26 pagine","generico"), ("Capelli","generico"),
])
def test_previews_only_classify_explicit_unambiguous_document_titles(title: str, expected: str) -> None:
    assert audit.document(title) == expected
    assert expected in audit.PREVIEWS


def test_each_preview_has_an_accessible_synthetic_document() -> None:
    from mutui import workflow
    cases = {p["key"]:p["flow"] for p in workflow()["cases"]}
    for kind, name in audit.PREVIEWS.items():
        flow = cases["mutui-"+audit.PREVIEW_CASES.get(kind, "001")]
        assert any(d["ndg"] == flow["people"][0]["ndg"] and d["type"] == name and d["state"] == "presente"
                   for d in flow["documents"])
