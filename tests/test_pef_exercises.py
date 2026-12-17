"""Synthetic exercise contracts, distinct from the versioned native screenshot lot."""
from collections import Counter
import json
from pathlib import Path
import sys
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "bper-emulator"))
from mutui import workflow
from bper_simulator_truth import available_steps


@pytest.fixture(scope="module")
def exercises() -> dict[str, dict[str, Any]]:
    return {p["key"]: p for p in workflow()["exercises"]}


def test_exercises_cover_each_recording_and_leave_capture_groups_unchanged(exercises: dict) -> None:
    g = workflow()
    assert len(exercises) == 48
    assert Counter(p["flow"]["source"] for p in exercises.values()) == {
        **{v:1 for v in g["videos"]}, "V05":8, "V06":6, None:24}
    assert {r["key"] for r in g["cases"]} == {json.loads(line)["group"] for line in
        (ROOT/"data/mutui-desktop/examples.jsonl").read_text().splitlines()}
    for k in ("key","number","ndg"):
        assert len({p[k] for p in [*g["cases"],*exercises.values()]}) == 96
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
    assert {p["typeCode"] for p in exercises.values()} == {"0848", "BMB", "BMS", "BMM"}
    assert len({p["flow"]["purpose"] for p in exercises.values()}) == 12
    assert len({p["flow"]["creditCode"] for p in exercises.values()}) == 7
    assert exercises["pef-019"]["fidi"][0]["tooltip"].startswith("477 - ")
    assert exercises["pef-022"]["guarantees"][0]["tooltip"].startswith("204-")
    assert exercises["pef-003"]["flow"]["network"] == "MutuiOnline"
    assert exercises["pef-023"]["flow"]["start"] == "00:00:13"
