"""Every practice typology seen in the real application has a practice of its own in the simulator's default catalogue.

A typology is what the list row and the detail header show together: the Tipo code and its long name, the practice
type of the header, the evidence codes, the state and the phase. The table lists the 13 seen in the 18 training and
control practices of the archive (docs/guida-pef.md 2.2-2.5); a typology's sources are archive practice numbers.
Practices of the test role drive nothing here (ADR 0027).
"""

import pytest

from bper_synthetic_db import synthetic_practices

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
