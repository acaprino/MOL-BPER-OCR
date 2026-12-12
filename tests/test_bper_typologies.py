"""Every practice typology seen in the real application has a practice of its own in the simulator's default catalogue.

A typology is what the list row and the detail header show together: the Tipo code and its long name, the practice
type of the header, the evidence codes, the state and the phase. The table lists the 13 seen in the 18 training and
control practices of the archive (docs/guida-pef.md 2.2-2.5); a typology's sources are archive practice numbers.
Practices of the test role drive nothing here (ADR 0027).
"""

from pathlib import Path
import re

import pytest

from bper_profiles import load_profiles
from bper_synthetic_db import synthetic_practices

PROFILES = Path(__file__).resolve().parents[1] / "bper-emulator" / "profiles"

BROKER = "BPI Mutui / Med. Creditizi"
BSTORE = ("BMB", "BPI Mutui Origination Bstore")
STANDARD = ("BMS", "BPI Mutui Standard")
MEDIATED = ("BMM", "BPI Mutui Mediatori Creditizi")
# key: (code, long name), header type, evidence, state, phase, archive practices showing it
OBSERVED = {
    "tip-01": (BSTORE, "BPI Mutui", "B", "LAV", "VEP", ("51350695",)),
    "tip-02": (BSTORE, "BPI Mutui", "B", "LAV", "DEL", ("52062600",)),
    "tip-03": (BSTORE, "BPI Mutui", "B", "APP", "", ("51659595", "51849993")),
    "tip-04": (BSTORE, "BPI Mutui", "B", "ABB", "IST", ("52080223", "52137073")),
    "tip-05": (BSTORE, "BPI Mutui", "B V", "APP", "", ("51788077",)),
    "tip-06": (BSTORE, "BPI Mutui", "B V", "ABB", "IST", ("51798191", "52130861")),
    "tip-07": (BSTORE, "BPI Mutui", "BC", "APP", "", ("51859514", "52080736")),
    "tip-08": (BSTORE, "BPI Mutui", "BC", "ABB", "IST", ("52102599",)),
    "tip-09": (BSTORE, BROKER, "BM", "ABB", "IST", ("52126316",)),
    "tip-10": (MEDIATED, BROKER, "", "APP", "", ("51185037",)),
    "tip-11": (MEDIATED, BROKER, "", "ABB", "IST", ("52067184", "52125946")),
    "tip-12": (STANDARD, "BPI Mutui", "", "LAV", "PRO", ("52068422",)),
    "tip-13": (STANDARD, "BPI Mutui", "", "APP", "", ("52135039",)),
    # In Attesa is in 7 recordings and no archive row; its phase is the seed's assumption.
    "tip-14": (BSTORE, "BPI Mutui", "B", "ATT", "IST", ("recordings",)),
}
# The (code, header type, long name) pairs of the real application; nothing else exists in the simulator.
REAL_TYPES = {(code, kind, name) for (code, name), kind, *_ in OBSERVED.values()}


@pytest.fixture(scope="module")
def catalogue() -> dict[str, dict]:
    return {p["key"]: p for p in synthetic_practices()}


@pytest.mark.parametrize("key", OBSERVED)
def test_each_observed_typology_has_its_practice(catalogue: dict[str, dict], key: str) -> None:
    (code, name), kind, evidence, state, phase, _ = OBSERVED[key]
    p = catalogue[key]
    assert (p["typeCode"], p["typeName"], p["type"], p["evidence"], p["state"], p["phase"]) == (
        code, name, kind, evidence, state, phase)


def test_the_catalogue_shows_only_real_practice_types(catalogue: dict[str, dict]) -> None:
    assert sorted({(p["typeCode"], p["type"], p["typeName"]) for p in catalogue.values()} - REAL_TYPES) == []


def test_the_broker_channel_has_working_practices(catalogue: dict[str, dict]) -> None:
    # The data entry opens practices in lavorazione: the broker types are among those it works, not only among the
    # closed typologies.
    working = {p["typeCode"] for p in catalogue.values() if p["type"] == BROKER and p["state"] == "LAV"}
    assert working == {"BMB", "BMM"}


def test_the_b_tooltip_follows_a_b_standing_alone(catalogue: dict[str, dict]) -> None:
    assert [k for k, p in catalogue.items()
            if p["evidenceTooltip"] != ("Origination BSTORE" if "B" in p["evidence"].split() else "")] == []


# ============================================================
# The request note follows the channel
# ============================================================
# The template the BStore writes at the top of the request note (docs/guida-pef.md 4.5): ten labels, always in this
# order, in every training and control practice with a B evidence (B, B V, BC, BM) and in none without. Groups: the
# DESK number, the presumed property value, the requested amount.
NOTE_MODEL = re.compile(
    r"- Numero Finanziamento FICS: \d{3}/\d{7}\n"
    r"- Numero proposta DESK: (\d{7})\n"
    r"- Importo perizia: (?:N\.D\.|[\d.]+,\d\d €)\n"
    r"- Valore immobile presunto: ([\d.]+,\d\d)\n"
    r"- Immobile da ipotecare è ad uso abitativo: Si\n"
    r"- Dettaglio importi mutuo:\n"
    r" {7}IMPORTO INSERIMENTO PRE-VENDITA: [\d.]+,\d\d €\n"
    r" {7}IMPORTO PER (?:PRIMA|SECONDA) CASA : [\d.]+,\d\d €\n"
    r" {7}IMPORTO RICHIESTO : ([\d.]+,\d\d) €\n"
    r"- Codice immobile: \d{7};\n")
TEMPLATE_LABELS = ("Numero Finanziamento FICS", "Numero proposta DESK", "Importo perizia", "Valore immobile presunto",
                   "Codice immobile", "IMPORTO RICHIESTO")
SETS = {"seed": None, **{name: PROFILES / f"{name}.json" for name in ("generated-set-01", "generated-set-02")}}


def _practices(source: str) -> list[dict]:
    return synthetic_practices() if SETS[source] is None else load_profiles(SETS[source], archive=None)


def _bstore(p: dict) -> bool:
    return any(code.startswith("B") for code in p["evidence"].split())


@pytest.mark.parametrize("source", SETS)
def test_a_bstore_note_opens_with_the_whole_template(source: str) -> None:
    assert [p["key"] for p in _practices(source) if _bstore(p) and p["notes"] and not NOTE_MODEL.match(p["notes"])] == []


@pytest.mark.parametrize("source", SETS)
def test_a_note_outside_the_bstore_has_no_template_line(source: str) -> None:
    assert [p["key"] for p in _practices(source)
            if not _bstore(p) and any(label in p["notes"] for label in TEMPLATE_LABELS)] == []


@pytest.mark.parametrize("source", SETS)
def test_the_template_quotes_the_requested_amount(source: str) -> None:
    def total(p: dict) -> str:
        whole, _, cents = p["creditTotal"].partition(",")
        return f"{whole},{(cents or '00'):0<2}"

    assert [p["key"] for p in _practices(source)
            if (m := NOTE_MODEL.match(p["notes"])) and m[3] != total(p)] == []
