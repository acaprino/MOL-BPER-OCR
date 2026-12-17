"""Contracts of the opt-in workflow and its synthetic training targets."""
import csv
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "bper-emulator"))
from mutui import workflow
from tools.index_mutui import INDEX, LOT, records
from tools.screen_head_corpus import captures_of, read_rows, render, scene_of


def table(name: str) -> list[dict[str, str]]:
    with (ROOT / "data" / "recordings-index" / f"{name}.csv").open(encoding="utf-8-sig") as stream:
        return list(csv.DictReader(stream))


def test_graph_reaches_every_process_node_and_no_external_control() -> None:
    g = workflow()
    reached = {g["entry"]}
    for _ in g["nodes"]:
        reached.update(e["dst"] for e in g["edges"] if e["src"] in reached)
    assert reached == {k for k, n in g["nodes"].items() if n["role"] != "esterno"}
    assert len({e["id"] for e in g["edges"]}) == len(g["edges"])
    for edge in g["edges"]:
        assert edge["src"] in g["nodes"] and edge["dst"] in g["nodes"]
        assert edge["condition"] in {"", "checklist", "compiled", "editable", "sal", "surroga", "consap", "bstore", "bubble"}
        assert all(r in g["observations"] for r in edge["sources"])
    refs = {ref for n in g["nodes"].values() for ref in n["sources"]}
    assert all(r in g["observations"] or (ROOT/r).is_file() for r in refs)
    assert {r["id"] for r in table("riscontri")} <= refs
    assert {s for n in g["nodes"].values() for s in n["sections"]} == set(g["fields"])
    assert sorted(row[0] for values in g["fields"].values() for row in values) == sorted(r["chiave"] for r in table("campi"))


def test_state_changes_are_not_new_dossiers() -> None:
    g = workflow()
    rows = [r for r in g["pef"] if r["pratica"] == "C20" and r["fase"]]
    assert [(r["stato"],r["fase"]) for r in rows] == [("ATT","IST"),("LAV","IST")]
    assert len({r["pratica"] for r in g["qtask"]}) == 23
    assert all(r["id"] in g["observations"] for r in g["pef"])
    assert all(not n["screen"] for n in g["nodes"].values() if n["app"] in ["FICS","Q-Task"])


def test_process_index_and_trainer_share_a_single_manifest() -> None:
    g = workflow(capture_only=True)
    assert len(g["cases"]) == 48
    for key in ["key","ndg","number"]:
        assert len({p[key] for p in g["cases"]}) == len(g["cases"])
    rows = records(LOT)
    assert not (INDEX/"manifest.jsonl").exists()
    with (INDEX/"schermate.csv").open(encoding="utf-8-sig") as file:
        assert {r["id"] for r in csv.DictReader(file)} == {r["id"] for r in rows}
    assert set(g["nodes"]) <= {r["step_grafo"] for r in rows if r["ammesso_trainer"]}
    assert all(r["role"] == "sintetica" for r in g["cases"])
    examples = read_rows(LOT/"examples.jsonl")
    assert {r["id"] for r in examples} == {r["id"] for r in rows if r["ammesso_trainer"]}
    assert all(r["split"] != "robustezza" for r in examples)
    assert not captures_of(examples)
    groups = {r["group"] for r in examples}
    assert groups == {f"schermo-{i:03}" for i in range(49, 171)}
    assert {r["split"] for r in examples if r["group"] >= "schermo-145"} == {"addestramento"}
    assert groups.isdisjoint(p["key"] for p in workflow()["cases"])
    assert all(len({r["split"] for r in examples if r["group"] == key}) == 1 for key in groups)


def test_native_desktop_boxes_are_targets_only(tmp_path: Path) -> None:
    examples = read_rows(LOT/"examples.jsonl")
    for label in {r["label"] for r in examples}:
        row = next(r for r in examples if r["label"] == label)
        image, box = render(row, LOT/"captures", tmp_path)
        assert image.size == scene_of(row).monitor
        assert box == (None if label == "estraneo" else tuple(row["viewport_box"]))
        with pytest.raises(ValueError):
            render(dict(row, sha256="wrong"), LOT/"captures", tmp_path)

def test_all_intervals_preserve_uncertainty_and_all_reference_sections_are_traceable() -> None:
    from tools.index_mutui import catalog, timeline
    graph = workflow()
    events = timeline(graph)
    source = table("intervalli")
    assert len(source) == len(events)
    assert {e["video"] for e in events} == set(graph["videos"])
    for row, event in zip(source, events, strict=True):
        assert (row["video"], row["inizio"], row["fine_esclusa"]) == (
            event["video"], event["inizio"], event["fine_esclusa"])
        if row["classe"] in ("unknown", "load", "os", "call"):
            assert not event["candidati"]
        assert all(graph["nodes"][k]["role"] != "esterno" for k in event["candidati"])
    assert all(r in graph["observations"] for group in catalog(graph).values() for r in group["sources"])
    assert graph["nodes"]["word"]["role"] == "esterno"
    assert not graph["nodes"]["word"]["sources"]


def test_every_field_has_an_explicit_reconciliation_path() -> None:
    g = workflow()
    paths = g["reconciliation"]
    assert set(paths) == {row["chiave"] for row in table("campi")}
    for rule in paths.values():
        assert rule["source"] and rule["target"] and rule["control"]
        assert all(g["nodes"][k]["role"] != "esterno" for k in rule["source"] + rule["target"])
    assert paths["su_03"]["target"] == ["transfer"]
    assert paths["ma_16"]["source"] == ["loan"]
