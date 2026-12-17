"""Public contracts of the mortgage exercise catalogue, independent of the frozen OCR lot."""

from copy import deepcopy
from decimal import Decimal
import json
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "bper-emulator"))
from mutui import workflow


@pytest.fixture(scope="module")
def cases() -> list[dict]:
    return workflow()["cases"]


def test_searchable_population(cases: list[dict]) -> None:
    assert [p["key"] for p in cases] == [f"mutui-{n:03}" for n in range(1, 367)]
    for key in ["number", "ndg", "flow.task", "flow.proposal", "flow.fics"]:
        assert len({(p if "." not in key else p["flow"])[key.split(".")[-1]] for p in cases}) == 366


def test_release_is_reproducible(cases: list[dict]) -> None:
    from mutui import generate

    assert list(generate()) == cases
    assert list(generate(seed="altro")) != cases
    assert list(generate(seed="altro")) == list(generate(seed="altro"))
    rows = (ROOT / "data/processo-mutui/casi.jsonl").read_text(encoding="utf-8").splitlines()
    assert [json.loads(row) for row in rows] == cases


def test_audit_has_concrete_evidence(cases: list[dict]) -> None:
    audits = {a["code"]: a for p in cases for a in p["exercise"]["anomalies"]}
    assert {f"AUD-{i:02}" for i in range(1, 13)} <= audits.keys()
    for a in audits.values():
        assert a["observed"] != a["expected"]
        assert a["action"] and a["source"]


def test_contracts_use_graph_fields(cases: list[dict]) -> None:
    graph = workflow()
    for p in cases:
        exercise = p["exercise"]
        assert exercise["route"][0] == "qsearch"
        assert exercise["fields"]["da_04"]["value"] == p["creditTotal"]
        assert exercise["expected"]["matrix"]["ma_16"] == p["creditTotal"]
        assert exercise["fields"].keys() <= graph["reconciliation"].keys()
        assert {k for k in exercise["route"] if k in {"fund", "sal", "transfer"}} == {
            k for k, flag in [("fund", "consap"), ("sal", "sal"), ("transfer", "surroga")] if p["flow"][flag]
        }


def test_installments_service_principal(cases: list[dict]) -> None:
    for p in cases:
        f = p["flow"]
        r = Decimal(f["rate"]) / 120000
        outstanding = Decimal(f["principal"])
        months = f["term"] - f["pre"]
        assert abs(outstanding * r / (1 - (1 + r) ** -months) - f["payment"]) <= Decimal("0.5")
        if f["surroga"]:
            assert f["prior"]["residual"] == f["principal"] < f["prior"]["original"]
            assert f["fees"] == f["collection"] == 0


@pytest.mark.parametrize(
    "path",
    [
        "creditTotal",
        "guarantees.0.creditId",
        "flow.payment",
        "flow.values.da_04",
        "flow.contacts.0.pr_05",
        "flow.properties.0.im_14",
        "exercise.expected.matrix.ma_16",
        "exercise.route.0",
        "flow.documents.0.state",
        "flow.pre",
    ],
)
def test_corrupt_case_is_rejected(cases: list[dict], path: str) -> None:
    from mutui_check import validate

    rows = list(cases)
    rows[0] = deepcopy(rows[0])
    obj = rows[0]
    *parents, field = path.split(".")
    for item in parents:
        obj = obj[int(item) if isinstance(obj, list) else item]
    key = int(field) if isinstance(obj, list) else field
    obj[key] = obj[key] + 1 if isinstance(obj[key], int) else "corrotto"
    with pytest.raises(ValueError, match="mutui-001"):
        validate(rows)


def test_anomaly_cannot_excuse_other_errors(cases: list[dict]) -> None:
    from mutui_check import validate

    rows = deepcopy(cases)
    p = next(p for p in rows if p["exercise"]["anomalies"])
    p["flow"]["values"]["da_05"] = -1
    with pytest.raises(ValueError, match=p["key"]):
        validate(rows)


def test_release_covers_rare_branches_with_different_seeds() -> None:
    from mutui_check import artifacts

    for seed in ("altro", "2026"):
        manifest = json.loads(artifacts(seed)["copertura.json"])
        assert min(manifest["coverage"]["prodotto"].values()) >= 2
        assert manifest["coverage"]["canale"]["Deroga tecnica"] >= 2


def test_audit_controls_compare_real_values(cases: list[dict]) -> None:
    from mutui_check import validate

    rows = deepcopy(cases)
    rows[56]["exercise"]["anomalies"][0]["observed"] = 361
    with pytest.raises(ValueError, match="mutui-057"):
        validate(rows)


def test_missing_evidence_blocks_normal_handover(cases: list[dict]) -> None:
    for p in cases:
        if p["flow"]["status"] == "check" and p["key"] != "mutui-003":
            complete = all(d["state"] == "presente" for d in p["flow"]["documents"])
            assert p["exercise"]["expected"]["canAdvance"] is complete


def test_bundled_artifacts_are_current() -> None:
    from mutui import SEED, DIRECTORY
    from mutui_check import artifacts

    for name, data in artifacts(SEED).items():
        assert (DIRECTORY / name).read_bytes() == data.encode()


def test_rate_components_are_reconciled(cases: list[dict]) -> None:
    for p in cases:
        f = p["flow"]
        assert f["rate"] == f["indexBP"] + f["spreadBP"]
        if f["rateType"].startswith("Variabile"):
            assert f["indexName"] in ("BCE", "Euribor 3M")
            assert f["spreadBP"] > 0
        if f["cap"]:
            assert f["rate"] <= f["cap"]


def test_routes_only_invoke_available_actions(cases: list[dict]) -> None:
    g = workflow()
    for p in cases:
        ex = p["exercise"]
        assert ex["actions"]
        assert len(ex["actions"]) == len(ex["route"]) - 1
        for a, b, action in zip(ex["route"], ex["route"][1:], ex["actions"]):
            if action.startswith("F3"):
                assert action == "F3 · " + b
            else:
                edge = next(e for e in g["edges"] if e["src"] == a and e["dst"] == b)
                assert edge["action"] == action
                if edge["effect"] == "compile":
                    assert ex["expected"]["canAdvance"]


def test_missing_fund_line_is_declared_in_the_archived_case(cases: list[dict]) -> None:
    p = cases[7]
    assert p["exercise"]["anomalies"][0]["code"] == "FONDO-ASSENTE"
    assert "CONSAP" in p["flow"]["reason"]


@pytest.mark.parametrize("section", ["person", "estate", "coverage", "prior", "outcome"])
def test_undocumented_disagreement_blocks_publication(cases: list[dict], section: str) -> None:
    from mutui_check import validate

    rows = list(cases)
    p = rows[60] = deepcopy(rows[60])
    ex = p["exercise"]
    if section == "person":
        ex["fields"]["pr_03"]["value"][0] = "DIFFORME"
    if section == "estate":
        ex["fields"]["im_05"]["value"][0] = "DIFFORME"
    if section == "coverage":
        del ex["fields"]["da_04"]
    if section == "prior":
        p["flow"]["debts"][0]["balance"] += 33
    if section == "outcome":
        ex["expected"]["pef"] = "ABB"
    with pytest.raises(ValueError, match=p["key"]):
        validate(rows)


def test_existing_installments_trace_back_to_the_account(cases: list[dict]) -> None:
    lenders = set()
    for p in cases:
        for debt in p["flow"]["debts"]:
            assert debt["account"] and debt["ndg"] == p["ndg"]
            if debt["closed"]:
                continue
            lenders.add(debt["bank"])
            rate = Decimal(debt["rate"]) / 120000
            present = debt["monthly"] * (1 - (1 + rate) ** -debt["remaining"]) / rate
            assert abs(debt["balance"] - present) <= Decimal("0.5")
    assert "BPER" in lenders and len(lenders) > 1


def test_ownership_matches_all_mortgage_providers(cases: list[dict]) -> None:
    for p in cases:
        f = p["flow"]
        if not f["property"]:
            assert not f["owners"]
            continue
        assert sum(r["share"] for r in f["owners"]) == 100
        assert {r["ndg"] for r in f["owners"]} == {
            person["ndg"]
            for person in f["people"]
            if person["role"] in {"Mutuatario", "Cointestatario", "Terzo datore"}
        }


def test_publication_reports_the_fields_used_per_case(cases: list[dict]) -> None:
    from mutui_check import validate

    counts = validate(cases)
    assert counts["campi"]["da_04"] == len(cases)
    assert counts["campi"]["su_03"] == sum(p["flow"]["surroga"] for p in cases)
    assert len(counts["campi"]) >= 100


@pytest.mark.parametrize("key", ["result", "action"])
def test_mismatched_solution_is_rejected(cases: list[dict], key: str) -> None:
    from mutui_check import validate

    rows = list(cases)
    p = rows[54] = deepcopy(rows[54])
    p["exercise"]["expected"][key] = "compilazione"
    with pytest.raises(ValueError, match=p["key"]):
        validate(rows)
