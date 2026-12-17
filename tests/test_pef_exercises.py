"""Synthetic exercise contracts, distinct from the versioned native screenshot lot."""
from collections import Counter
import json
from pathlib import Path
import sys
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "bper-emulator"))
from pef_exercises import SOURCE, export_catalogue
from mutui import workflow
from bper_simulator_truth import available_steps


@pytest.fixture(scope="module")
def exercises() -> dict[str, dict[str, Any]]:
    return {p["key"]: p for p in workflow()["exercises"]}


def test_exercises_cover_each_recording_and_leave_capture_groups_unchanged(exercises: dict) -> None:
    g = workflow()
    assert len(exercises) == 288
    assert sum(not p["flow"].get("generated") for p in exercises.values()) == 48
    assert Counter(p["flow"]["source"] for p in exercises.values()) == {
        **{v:1 for v in g["videos"]}, "V05":8, "V06":6, None:264}
    frozen = workflow(capture_only=True)
    assert "exercises" not in frozen
    assert len(frozen["cases"]) == 48
    assert len(g["cases"]) == 366
    for k in ("key","number","ndg"):
        assert {p[k] for p in g["cases"]}.isdisjoint(p[k] for p in exercises.values())
        assert len({p[k] for p in exercises.values()}) == 288
    for p in exercises.values():
        assert p["role"] == "sintetica" and p["flow"]["split"] is None
        assert p["availableSteps"] == available_steps(p)
        assert p["flow"]["check"]
        assert bool(p["flow"]["source"]) == bool(p["flow"]["start"])


def test_disjoint_states_and_read_only_case(exercises: dict) -> None:
    assert exercises["pef-014"]["state"] == "ABB"
    assert exercises["pef-014"]["flow"]["status"] == "wait"
    assert exercises["pef-018"]["flow"]["status"] == "archive"
    p = exercises["pef-024"]
    assert p["flow"]["status"] is None and p["flow"]["task"] is None
    assert len(p["subjects"]) == 4 and len(p["flow"]["assets"]) == 4
    assert all(5 not in exercises[key]["availableSteps"] for key in ["pef-016","pef-017"])


def test_structural_variants_and_consistent_credit_links(exercises: dict) -> None:
    for p in exercises.values():
        ids = {x["id"] for x in p["fidi"]}
        assert all(r["creditId"] in ids for r in p["guarantees"])
        for records, column in [("guarantees","guaranteeTotal"),("fidi","creditTotal")]:
            assert sum(int(x["amount"].replace(".","")) for x in p[records]) == int(p[column].replace(".",""))
        assert p["flow"]["pre"] < p["flow"]["term"]
        assert len({s["ndg"] for s in p["subjects"]}) == len(p["subjects"])
    assert {50,80,85,90} <= {p["flow"]["fundShare"] for p in exercises.values()}
    assert len(exercises["pef-022"]["existingCredits"]) == 1
    assert any("Terzo datore" in x["role"] for x in exercises["pef-022"]["subjects"])
    assert any("II GR." in r["description"] for r in exercises["pef-017"]["guarantees"])
    assert any(len(p["fidi"]) == 2 for p in exercises.values())
    assert any(p["flow"]["voucher"] and not p["flow"]["assets"] and not p["guarantees"]
               for p in exercises.values())
    assert exercises["pef-006"]["flow"]["fundCode"] == "456"
    assert exercises["pef-006"]["flow"]["expectedFund"] == "457"



def test_catalogue_distinguishes_recorded_intervals_from_simulated_products(exercises: dict) -> None:
    for p in exercises.values():
        f = p["flow"]
        if f["source"]:
            assert f["start"] < f["end"] and f["outcome"]
        else:
            assert f["start"] is f["end"] is f["outcome"] is None
        assert all(r["profession"] in p["notes"] for r in p["subjects"] if "income" in r)
        assert not f["assets"] or sum(a["value"] for a in f["assets"]) == f["value"]
        assert bool(f["assets"]) != f["voucher"]
    assert {p["typeCode"] for p in exercises.values()} == {"BMB", "BMS", "BMM"}
    assert len({p["flow"]["purpose"] for p in exercises.values()}) == 12
    assert len({p["flow"]["creditCode"] for p in exercises.values()}) == 7
    assert exercises["pef-019"]["fidi"][0]["tooltip"].startswith("477 - ")
    assert exercises["pef-022"]["guarantees"][0]["tooltip"].startswith("204-")
    assert exercises["pef-003"]["flow"]["network"] == "MutuiOnline"
    assert exercises["pef-023"]["flow"]["start"] == "00:00:13"


def test_v06_uses_the_visible_bstore_badge_including_derived_cases(exercises: dict) -> None:
    ids = {"pef-016", "pef-017", "pef-018"}
    selected = [p for p in exercises.values() if p["key"] in ids or p["flow"].get("template") in ids]
    assert len(selected) == 11
    for p in selected:
        assert (p["typeCode"], p["evidence"]) == ("BMB", "B")
        assert p["typeName"].lower() == "bpi mutui origination bstore"
        assert "0848" not in p["scenario"]
    assert exercises["pef-004"]["evidence"] == "BM"


def test_catalogue_is_reproducible_and_separated_from_observations(exercises: dict) -> None:
    raw = SOURCE.with_name("collaudo-pef.jsonl").read_text(encoding="utf-8")
    assert raw == export_catalogue()
    cases = [json.loads(line) for line in raw.splitlines()]
    assert len(cases) == 240
    assert {r["id"] for r in cases} == {f"pef-{i:03}" for i in range(49, 289)}
    assert len({r["prodotto"] for r in cases}) == 60
    assert len({r["soggetti"][0]["name"] for r in cases}) == 240
    assert {r["controllo"] for r in cases} == {
        "REGOLARE", "FIRMA", "DOCUMENTO", "IPOTECA", "CAPITALE", "LEGAME", "CONSAP",
        "PRO", "PAR", "DEL", "APP", "RESP", "ABB", "RESTITUITA"}
    for i in range(0, len(cases), 4):
        good, doc, line, late = cases[i:i+4]
        assert good["controllo"] == "REGOLARE"
        assert doc["controllo"] in {"FIRMA", "DOCUMENTO"} and doc["stato"] == "ATT"
        assert line["controllo"] in {"IPOTECA", "CAPITALE", "CONSAP", "LEGAME"}
        assert len({c["prodotto"] for c in (good, doc, line, late)}) == 1
    for case in cases:
        p = exercises[case["id"]]
        assert not p["flow"]["source"] and p["flow"]["generated"]
        assert p["number"] == case["numero"]
        assert not exercises[case["modello"]]["flow"].get("generated")


def test_households_assets_rates_and_identifiers(exercises: dict) -> None:
    from datetime import datetime
    generated = [p for p in exercises.values() if p["flow"].get("generated")]
    assert len({p["flow"]["rateType"] for p in generated}) == 9
    assert {p["flow"]["residency"] for p in generated} == {"Italia", "Extra UE", "AIRE"}
    assert {29999, 30000, 30001} <= {p["flow"]["works"] for p in generated}
    assert len({p["created"] for p in generated}) > 90
    assert len({p["operatorId"] for p in generated}) == 6
    assert len({p["flow"]["fics"] for p in generated}) == len(generated)
    for p in generated:
        f = p["flow"]
        assert f["fics"].split("/")[-1] == p["fidi"][0]["account"][-7:]
        assert all(a["value"] > 0 for a in f["assets"])
        assert all(not f[k] for k in ("source", "start", "end", "outcome", "split"))
        dates = [datetime.strptime(p[k], "%d/%m/%Y") for k in ("created", "assigned", "decision") if p[k]]
        assert dates == sorted(dates) and all(d.weekday() < 5 for d in dates)
        applicants = [s for s in p["subjects"] if s["role"] == "Richiedente"]
        assert sum(r["income"] for r in applicants) == f["income"]
        assert sum(r["instalments"] for r in applicants) == f["debt"]
        principal = int(f["amount"].replace(".", ""))
        assert sum(int(x.replace(".", "")) for x in f["proposalLines"].values()) == principal
        rate = f["tan"]/120000
        payment = principal * rate / (1 - (1+rate)**(f["pre"]-f["term"]))
        assert f["payment"] == round(payment, 2)
        assert f["burden"] == round((f["payment"]+f["debt"])*100/f["income"], 2)
        if f["works"]:
            assert f["sal"] == (f["works"] > 30000)
        if f["sal"]:
            assert f["works"] > 30000 and f["pre"] > 0
        if f["surroga"]:
            assert p["existingTotal"] == f["amount"]
            assert int(f["originalPrincipal"].replace(".", "")) > principal
        if "dual" in f["flags"]:
            assert int(f["proposalLines"]["F2"].replace(".", "")) == f["works"]
        assert (f["amount"] != p["creditTotal"]) == (f["testCode"] == "CAPITALE")

