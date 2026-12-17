"""Contract of the graph actually served to the mortgage workbench."""
import csv
from pathlib import Path

from mutui import workflow

ROOT = Path(__file__).parents[1]


def test_workbench_can_reach_its_windows_without_a_manual_jump() -> None:
    model = workflow(operational=True)
    reached = {model["entry"]}
    links = set()
    for e in model["edges"]:
        assert (e["src"], e["dst"]) not in links
        links.add((e["src"], e["dst"]))
        assert e["src"] in model["nodes"] and e["dst"] in model["nodes"]
        assert e["action"] and e["evidence"]
    for _ in model["nodes"]:
        reached.update(dst for src, dst in links if src in reached)
    assert reached == {key for key, n in model["nodes"].items() if n["role"] != "esterno"}
    assert {"producer", "qnotes", "noteform", "qdocs", "upload", "editall", "access_error",
            "outlook", "explorer", "sticky", "tasks", "comms", "private_search", "checklist",
            "review", "pending", "complete", "return_case", "recycle"} <= reached
    assert {("matrix","qdocs"), ("qdocs","upload"), ("upload","qdocs"), ("qdocs","check")} <= links


def test_each_field_has_a_qualified_requirement_and_a_route() -> None:
    g = workflow(operational=True)
    with (ROOT / "data/recordings-index/campi.csv").open(encoding="utf-8-sig") as src:
        assert set(g["reconciliation"]) == {r["chiave"] for r in csv.DictReader(src)}
    for rule in g["reconciliation"].values():
        assert rule["requirement"] in {"obbligatorio", "condizionale", "facoltativo", "da verificare", "lettura"}
        assert rule["when"] and rule["control"] and rule["source"] and rule["target"]
    assert g["reconciliation"]["su_03"]["requirement"] == "condizionale"
    assert g["reconciliation"]["pr_10"]["requirement"] == "obbligatorio"


def test_v07_handoff_is_anchored_in_workflow_not_inferred_from_the_last_ocr_row() -> None:
    g = workflow(operational=True)
    e = next(e for e in g["edges"] if e["id"] == "check>compile")
    refs = [ref for ref in e["sources"] if ref.startswith("V07@")]
    assert [g["observations"][ref]["frame"] for ref in refs] == [2929*16, 2946*16]
    assert len({ref[:3] for ref in e["sources"]}) == 9


def test_every_operational_step_explains_entry_and_recovery_with_traceable_intervals() -> None:
    g = workflow(operational=True)
    for node in g["nodes"].values():
        if node["role"] == "esterno":
            continue
        assert node["entry"] and node["recovery"] and node["check"]
        for ref in node["sources"]:
            if ref.startswith("V"):
                start, end = g["execution"]["intervals"][ref].split("–")
                assert start <= ref.split("@")[1] < end


def test_audit_keeps_all_observations_including_unmapped_and_conflicting_evidence() -> None:
    from tools.registro_data_entry import register
    result = register()
    assert len(result["Intervalli"]) == 4478
    assert len(result["Trasferimenti"]) == 295
    assert len(result["Eccezioni"]) == 273
    assert len(result["Gesti"]) == 520
    assert len(result["Campi"]) == 269
    assert len(result["Video"]) == 12
    assert any("Sospendi" in r["Titolo precedente"] and "PDCGPC0012A" in r["Vista del registro"]
               and r["Analogo"] == "exit_dialog" for r in result["Intervalli"])
    assert any(r["Analogo"] == "" for r in result["Intervalli"])
    assert all(r["Origine"] and r["Destinazione"] and r["Requisito"] for r in result["Campi"])


def test_register_includes_form_sections_and_distinguishes_individual_controls() -> None:
    from tools.registro_data_entry import register
    result = register()
    by_step = {r["Passo"]: r for r in result["Passi"]}
    assert "da_04" in by_step["editall"]["Campi e controlli"]
    assert "no_01" in by_step["noteform"]["Campi e controlli"]
    assert "qt-file" in by_step["upload"]["Campi e controlli"]
    assert "de-resolution" in by_step["review"]["Campi e controlli"]
    assert all(r["Passo"] and r["Perimetro"] for r in by_step.values())


def test_switches_have_same_case_interval_pairs_and_no_side_effects() -> None:
    from tools.registro_data_entry import register
    model = workflow(operational=True)
    audit = register()
    switch = [e for e in model["edges"] if e["evidence"]=="successione_indicizzata"]
    assert switch and not any(e["effect"] for e in switch)
    pairs = {(e["Da"], e["A"]) for e in audit["Cambi"] if e["Caso"].startswith("C")}
    assert all((e["src"],e["dst"]) in pairs for e in switch)
    assert sum(e["Da"]=="viewer" and e["A"]=="editall" for e in audit["Cambi"])==74
    assert all(e["Video"] and e["Intervallo"] for e in audit["Cambi"])
    assert "V10@00:44:29.500" in model["nodes"]["exit_dialog"]["sources"]
    assert "V07@00:49:06.000" in model["nodes"]["compile"]["sources"]


def test_reviewed_frames_belong_to_the_same_assignment_and_interval() -> None:
    from tools.index_mutui import source_table
    frames = source_table("riletture")
    intervals = {(r["video"], r["inizio"]):r for r in source_table("intervalli")}
    assert len({r["id"] for r in frames}) == len(frames) == 22
    for frame in frames:
        row = intervals[frame["video"], frame["da"]]
        assert row["pratica"] == frame["pratica"]
        assert row["inizio"] <= frame["inizio"] < row["fine_esclusa"] == frame["fine_esclusa"]
        assert int(row["primo_frame"]) <= int(frame["frame"]) <= int(row["ultimo_frame"])
    for case in ("C19", "C22"):
        steps = [r for r in frames if r["pratica"] == case and r["applicativo"] == "Q-Task"]
        assert [r["tipo"] for r in steps] == ["stato letto", "destinazione", "stato letto"]
        assert "Checklist" in steps[0]["evidenza"] and "Istruttoria" in steps[-1]["evidenza"]
        assert any(p["pratica"] == case and steps[-1]["inizio"] in p["tempi"]
                   for p in source_table("pratiche"))


def test_variants_reference_existing_cases_without_replacing_catalogue_entries() -> None:
    from tools.registro_data_entry import register
    result = register()
    base = {r["Caso"] for r in result["Esercizi"]}
    assert len(base) == 366
    assert len(result["Varianti"]) == 4
    for variant in result["Varianti"]:
        assert variant["Base"] in base and variant["Variante"] not in base
    with (ROOT / "data/processo-mutui/riscontro-campi.csv").open(encoding="utf-8-sig") as src:
        rules = {r["chiave"]:(r["requisito"], r["applicabilita"]) for r in csv.DictReader(src)}
    assert rules == {r["Chiave"]:(r["Requisito"], r["Applicabilità"]) for r in result["Campi"]}


def test_visual_gaps_are_audited_without_inventing_bank_commands() -> None:
    from tools.registro_data_entry import register
    result = register()
    gaps = result["Senza analogo"]
    assert gaps and all(r["Classificazione"] and r["Da"] and r["Video"] for r in gaps)
    assert all(r["Classificazione"] == "Fuori processo" for r in gaps if r["Applicativo"] == "Teams / Desktop / OS")
    missing = [c for c in result["Cambi"] if c["Arco nel simulatore"] == "Senza arco diretto"]
    pairs = result["Coppie da verificare"]
    assert {(c["Da"], c["A"]) for c in missing} == {(p["Da"], p["A"]) for p in pairs}
    assert sum(p["Occorrenze"] for p in pairs) == len(missing)
    graph = workflow(operational=True)
    safe_links = {(e["src"],e["dst"]) for e in graph["edges"] if not e["effect"] and not e["condition"]}
    for p in pairs:
        assert p["Riferimenti"] and p["Verifica richiesta"]
        path = p["Percorso ipotetico"]
        if path:
            chain = path.split(" → ")
            assert chain[0] == p["Da"] and chain[-1] == p["A"] and len(chain)>2
            assert set(zip(chain, chain[1:])) <= safe_links
    counts = [e["Facsimile PDF"] for e in result["Intervalli"] if e["Analogo"] == "viewer"]
    assert "identita" in counts and "redditi" in counts and 0 < counts.count("generico") < 1149
