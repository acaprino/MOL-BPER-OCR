"""Which application a screen shows, which of its pages and which phase, read from its OCR text
(src/edge-agent/screen_identity.py, ADR 0050)."""

from __future__ import annotations

from typing import Any

import pytest

from screen_identity import ApplicationRule, PageRule, PhaseRule, ScreenIdentity, TextRule, identify, read_application
from screen_workflow import load_installed_workflow


def _line(text: str, x0: float = 600, y0: float = 0, height: float = 24) -> dict[str, Any]:
    """A line as the desktop reader returns it: the detector's four corners, clockwise from the top left."""
    x1 = x0 + 9 * len(text)
    return {"text": text, "score": 0.97, "box": [[x0, y0], [x1, y0], [x1, y0 + height], [x0, y0 + height]]}


def _column(texts: list[str], x0: float, y0: float, step: float = 34) -> list[dict[str, Any]]:
    return [_line(text, x0, y0 + step * index) for index, text in enumerate(texts)]


RULES = tuple(app.recognition for app in load_installed_workflow().applications if app.recognition is not None)

# What every PEF page shows above its content, as the reader returns it on the emulator at 1912 x 1012.
PEF_TOP = [_line("Nora Bellariva", 2128, 14), _line("BPER:", 20, 14), _line("Gestione Pratiche", 110, 16),
           _line("Ricerca Pratica", 60, 70), _line("Elenco Pratiche", 260, 70)]
DETAIL_TOP = [*PEF_TOP, _line("PEF 2.0 - Pratica:", 460, 70), _line("99000001", 640, 70),
              _line("Abi: 5387 - Tipo Pratica: BPI Mutui - N° Pratica: 99000001", 800, 284)]
CONTENT_TABS = [_line("Gestione Fidi e Garanzie", 520, 440), _line("Note a Istruttoria", 760, 440),
                _line("Note da Richiesta", 930, 440), _line("Dettaglio BPI", 1100, 440)]
ISTRUTTORIA_STEPS = ["Elenco Soggetti", "Note Delibere Precedenti", "Gestione Fidi e Garanzie", "Analisi Soggetti",
                     "Situazione Banche", "Controlli di Fine Fase", "Iter e Chiusura"]
NAVIGATOR = _column(["Navigatore", "Verifica Preliminare", "Istruttoria", *ISTRUTTORIA_STEPS, "Proposta", "Parere",
                     "Delibera", "Funzioni", "> Gestione Documentale"], 240, 334)

ELENCO = [*PEF_TOP, _line("Filtri Attivi", 30, 130), _line("1 risultati", 30, 170), _line("Legenda Icone", 2200, 170),
          _line("ABI", 40, 210), _line("NDG", 120, 210), _line("Denom.", 220, 210), _line("Tipo", 520, 210),
          _line("ESPORTA IN EXCEL", 30, 420), _line("Pratiche in attesa lavorazione in BStore", 30, 480)]
SOGGETTI = [*DETAIL_TOP, *NAVIGATOR, _line("Situazione al", 520, 470), _line("NDG Denominazione", 520, 520),
            _line("Ruolo", 900, 520), _line("Fase di recupero/Inserimento", 1100, 520), _line("Privacy", 1400, 520),
            _line("Q.A.V.", 1700, 520)]
FIDI = [*DETAIL_TOP, *NAVIGATOR, *CONTENT_TABS, _line("Refresh Rapporti", 1700, 490),
        _line("Totale accordato proposto: 120.000", 520, 530), _line("FIDI", 520, 600), _line("N° Fido", 520, 640),
        _line("GARANZIE", 520, 800)]
NOTE = [*DETAIL_TOP, *NAVIGATOR, *CONTENT_TABS, _line("Nota della richiesta", 520, 500),
        _line("Nora Bellariva del 12/11/2026", 520, 540), _line("- Numero proposta DESK: 9900001", 520, 580)]


# ============================================================
# Application and page
# ============================================================


@pytest.mark.parametrize(("lines", "page"), [
    (ELENCO, "screen 1"), (SOGGETTI, "screen 4"), (FIDI, "screen 5"), (NOTE, "screen 9"),
])
def test_names_the_pef_page_its_text_shows(lines: list[dict[str, Any]], page: str) -> None:
    identity = identify(lines, RULES)

    assert (identity.application, identity.page) == ("bper-pef", page)


def test_what_surrounds_the_page_does_not_change_its_name() -> None:
    """The same page inside another program: its menu above, a panel beside it, every line moved."""
    host = [_line("File", 12, 40), _line("Modifica", 100, 40), _line("Scheda 1", 20, 150), _line("Pronto", 12, 1130)]
    moved = [{**line, "box": [[x + 280, y + 88] for x, y in line["box"]]} for line in NOTE]

    assert identify([*host, *moved], RULES) == identify(NOTE, RULES)


def test_reads_a_page_through_a_misread_letter() -> None:
    """The reader's OCR at times misses a letter of a title ("Nota della richicsta")."""
    misread = [_line("Nota della richicsta", 520, 500) if line["text"] == "Nota della richiesta" else line
               for line in NOTE]

    assert identify(misread, RULES).page == "screen 9"


def test_a_pef_page_outside_the_catalogue_is_the_application_without_a_page() -> None:
    """Another step of the practice (Analisi Soggetti) shows the application and none of the catalogued pages."""
    other = [*DETAIL_TOP, *NAVIGATOR, _line("Analisi Soggetti", 520, 470), _line("Bilancio familiare", 520, 520)]

    assert identify(other, RULES) == ScreenIdentity("bper-pef", None, "Istruttoria")


def test_a_note_tab_label_is_not_the_note_page() -> None:
    """Gestione Fidi shows the tab "Note da Richiesta": only the open panel "Nota della richiesta" is the page."""
    assert identify(FIDI, RULES).page == "screen 5"


def test_another_program_is_no_application_of_the_catalogue() -> None:
    word = [_line("Lettera di delibera.docx - Word", 560, 7), _line("File", 16, 42), _line("Home", 106, 42),
            _line("Pratica n. 99000001", 340, 240), _line("Elenco Pratiche allegate", 340, 280)]

    assert identify(word, RULES) == ScreenIdentity()


def test_an_empty_reading_is_no_application() -> None:
    assert identify([], RULES) == ScreenIdentity()


# ============================================================
# Phase
# ============================================================


def test_names_the_phase_that_holds_the_step_of_the_page() -> None:
    assert identify(FIDI, RULES).phase == "Istruttoria"


def test_the_phase_of_a_step_listed_under_another_phase() -> None:
    """Elenco Soggetti opened from Verifica Preliminare: the Navigatore lists it there, Istruttoria is closed."""
    navigator = _column(["Navigatore", "Verifica Preliminare", "Elenco Soggetti", "Recupero Segnalazioni",
                         "Istruttoria", "Proposta", "Parere", "Delibera", "Funzioni"], 240, 334)
    lines = [line for line in SOGGETTI if line not in NAVIGATOR] + navigator

    assert identify(lines, RULES).phase == "Verifica Preliminare"


def test_reads_the_phase_through_a_marked_heading() -> None:
    """The real page draws a marker over the open phase, and the reader returns "lsttor»" for Istruttoria."""
    navigator = _column(["Navigatore", "Verifica Preliminare", "Richiesta", "lsttor»", "Elenco Soggeti",
                         "Note Delibere Precedenti", "Gestione Fidi e Garanze", "Funzioni"], 240, 334)
    lines = [line for line in FIDI if line not in NAVIGATOR] + navigator

    assert identify(lines, RULES).phase == "Istruttoria"


def test_a_step_listed_under_two_phases_has_no_phase() -> None:
    """Two phases open at once both list Elenco Soggetti: the text does not say which one is on screen."""
    navigator = _column(["Navigatore", "Verifica Preliminare", "Elenco Soggetti", "Istruttoria", "Elenco Soggetti",
                         "Note Delibere Precedenti", "Funzioni"], 240, 334)
    lines = [line for line in SOGGETTI if line not in NAVIGATOR] + navigator

    assert identify(lines, RULES).phase is None


def test_an_unknown_line_above_the_step_is_no_phase() -> None:
    """A heading the catalogue does not know must not hand the step to the phase above it."""
    navigator = _column(["Navigatore", "Verifica Preliminare", "Revisione straordinaria", "Gestione Fidi e Garanzie",
                         "Funzioni"], 240, 334)
    lines = [line for line in FIDI if line not in NAVIGATOR] + navigator

    assert identify(lines, RULES).phase is None


def test_the_list_of_practices_has_no_phase() -> None:
    assert identify(ELENCO, RULES).phase is None


def test_a_label_outside_the_navigator_column_is_not_a_step() -> None:
    """The content tab "Gestione Fidi e Garanzie" sits beside the Navigatore, not in it."""
    navigator = _column(["Navigatore", "Verifica Preliminare", "Istruttoria", "Elenco Soggetti", "Funzioni"], 240, 334)
    lines = [line for line in FIDI if line not in NAVIGATOR] + navigator

    assert identify(lines, RULES).phase is None


# ============================================================
# Rules as data
# ============================================================


def test_another_application_is_only_more_data() -> None:
    """A terminal screen: an application and a page told by rules alone, beside the PEF ones."""
    terminal = ApplicationRule(
        "as400-anagrafe",
        TextRule(any=("F3=Fine", "F12=Annulla", "Selezione o comando"), min_any=2),
        (PageRule("interrogazione", TextRule(all=("INTERROGAZIONE ANAGRAFICA",))),),
    )
    screen = [_line("Sessione A - [24 x 80]", 10, 8), _line("INTERROGAZIONE ANAGRAFICA", 300, 44),
              _line("NDG . . . . . . :  90000001", 20, 96), _line("Selezione  comando", 20, 300),
              _line("F3=Fine", 20, 360), _line("F12=Annula", 400, 360)]

    assert identify(screen, (*RULES, terminal)) == ScreenIdentity("as400-anagrafe", "interrogazione")
    assert identify(NOTE, (*RULES, terminal)).application == "bper-pef"


def test_a_screen_two_applications_claim_is_none() -> None:
    first = ApplicationRule("a", TextRule(all=("Gestione Pratiche",)))
    second = ApplicationRule("b", TextRule(all=("Ricerca Pratica",)))

    assert identify(ELENCO, (first, second)) == ScreenIdentity()


def test_a_short_mark_is_read_exactly() -> None:
    """Four letters leave no room for a misread: "FIDO" is not "FIDI"."""
    rule = ApplicationRule("a", TextRule(all=("FIDI",)))

    assert identify([_line("FIDO")], (rule,)).application is None
    assert identify([_line("FIDI")], (rule,)).application == "a"


def test_a_mark_ends_at_a_word() -> None:
    rule = ApplicationRule("a", TextRule(all=("Nota",)))

    assert identify([_line("Notazione tecnica")], (rule,)).application is None
    assert identify([_line("Nota: urgente")], (rule,)).application == "a"


def test_reads_a_label_after_the_glyph_of_its_icon() -> None:
    """The reader returns the icon of a tab as a character or two before its label, and its close button after."""
    tabs = [_line("Gestione Pratiche", 110, 16), _line("Ricerca PraticaX", 60, 70),
            _line("82 Elenco Pratiche X", 260, 70)]
    rule = ApplicationRule("a", TextRule(all=("Ricerca Pratica", "Elenco Pratiche")))

    assert identify(tabs, (rule,)).application == "a"


def test_a_page_is_not_one_whose_rule_forbids_a_mark_it_shows() -> None:
    """A menu lists the titles of its screens: the screen is told from the menu by a mark it must not show."""
    menu = [_line("MENU PRINCIPALE", 300, 44), _line("1. Interrogazione anagrafica", 80, 120),
            _line("F3=Fine", 20, 360)]
    rule = ApplicationRule("terminal", TextRule(all=("F3=Fine",)), (
        PageRule("menu", TextRule(all=("MENU PRINCIPALE",))),
        PageRule("interrogazione", TextRule(all=("Interrogazione anagrafica",), none=("MENU PRINCIPALE",))),
    ))

    assert identify(menu, (rule,)).page == "menu"


@pytest.mark.parametrize("data", [
    {"shows": {}},
    {"shows": {"all": ["Navigatore"], "min_any": 2}},
    {"shows": {"all": [""]}},
    {"shows": {"all": ["A"]}, "pages": [{"step": "screen 1", "shows": {}}]},
    {"shows": {"all": ["A"]}, "phase": {"heading": "Navigatore", "names": []}},
    {"shows": {"all": ["A"]}, "pages": [{"step": "screen 1", "shows": {"all": ["B"]}, "extra": 1}]},
])
def test_refuses_a_rule_that_cannot_tell_a_screen(data: dict[str, Any]) -> None:
    with pytest.raises(ValueError):
        read_application("a", data)


def test_reads_a_phase_rule() -> None:
    rule = read_application("a", {
        "shows": {"all": ["A"]},
        "pages": [{"step": "screen 5", "shows": {"all": ["FIDI"]}, "navigator_step": "Gestione Fidi e Garanzie"}],
        "phase": {"heading": "Navigatore", "names": ["Istruttoria"], "steps": ["Gestione Fidi e Garanzie"]},
    })

    assert rule.phase == PhaseRule("Navigatore", ("Istruttoria",), ("Gestione Fidi e Garanzie",))
    assert rule.pages[0].navigator_step == "Gestione Fidi e Garanzie"
