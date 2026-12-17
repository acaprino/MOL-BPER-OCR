"""Contract of the single desktop corpus (ADR 0077)."""

import pytest

from tools.desktop_multiapp import LOT, audit_release, load, examples
from tools.screen_head_corpus import CLASSES, SPLITS, render


def test_catalogue_and_negatives_cover_every_split():
    rows = load(LOT / "manifest.jsonl")
    audit_release(rows, LOT)
    for split in SPLITS:
        subset = [r for r in rows if r["ammesso_trainer"] and r["split"] == split]
        assert {r["classe_head"] for r in subset} == set(CLASSES)
        for step in range(1, 10):
            clean = [r for r in subset if r["step"] == step and r["difficolta"] == "pulita"]
            assert {r["window_state"] for r in clean} >= {"maximized", "free"}
            assert all(r["scatto_atteso"] and r["campi_leggibili"] for r in clean)
            assert any(r["step"] == step and not r["scatto_atteso"] for r in subset)


def test_native_trainer_reads_monitor_and_rejects_tampering(tmp_path):
    rows = load(LOT / "manifest.jsonl")
    assert list(examples(rows)) == load(LOT / "examples.jsonl")
    for label in CLASSES:
        r = next(x for x in examples(rows) if x["label"] == label)
        image, box = render(r, LOT / "captures", tmp_path)
        assert image.size == tuple(r["monitor"])
        assert box == (None if label == "estraneo" else tuple(r["viewport_box"]))
        with pytest.raises(ValueError, match="hash"):
            render(dict(r, sha256="bad"), LOT / "captures", tmp_path)


@pytest.mark.parametrize("change", [
    {"sha256": "bad"}, {"split": "invalid"}, {"viewport_box": [-1, 2, 4, 5]},
    {"classe_head": "estraneo", "scatto_atteso": False}, {"campi_leggibili": []},
    {"pratica_emulatore": "mutui-001"}, {"provenienza": "video"},
])
def test_bad_positive_is_refused(change):
    rows = load(LOT / "manifest.jsonl")
    r = next(row for row in rows if row["ammesso_trainer"] and row["scatto_atteso"])
    r.update(change)
    with pytest.raises(ValueError):
        audit_release(rows, LOT)


def test_even_the_background_cannot_leak_across_splits():
    rows = load(LOT / "manifest.jsonl")
    r = next(row for row in rows if len(row["pratiche_visibili"]) > 1)
    r["pratiche_visibili"].append(next(row["caso_generatore"] for row in rows if row["ammesso_trainer"] and row["split"] != r["split"]))
    with pytest.raises(ValueError):
        audit_release(rows, LOT)


def test_beta_fit_covers_all_pef_fields_with_native_visibility():
    from tools.desktop_multiapp import CASES, STEPS
    from tools.copertura_pratiche import annotations

    fit = {r["id"] for r in load(LOT / "examples.jsonl") if r["split"] == "addestramento"}
    rows = [r for r in load(LOT / "manifest.jsonl") if r["id"] in fit and r["scatto_atteso"]]
    keys = {k for step in STEPS for k in step["expected_fields"]}
    assert len(keys) == 32
    assert keys <= set().union(*(annotations(r) for r in rows))
    for key, step in [("tooltip_descrizione_bmb", 1), ("ruolo_3", 4), ("ruolo_4", 4)]:
        shots = [r for r in rows if key in annotations(r)]
        assert len({r["caso_generatore"] for r in shots}) >= 4
        assert {r["window_state"] for r in shots} >= {"maximized", "free"}
        for r in shots:
            p = CASES[r["caso_generatore"]]
            assert r["step"] == step
            if step == 1:
                assert p["typeCode"] == "BMB"
                assert [f["valore"] for f in r["campi_leggibili"] if f["campo"] == key] == [p["typeName"]]
            else:
                assert {f"{name}_{key[-1]}" for name in ("ndg","denominazione","ruolo")} <= annotations(r)


def test_one_namespace_with_immutable_holdouts():
    rows = load(LOT / "manifest.jsonl")
    assert len(rows) == len({r["sha256"] for r in rows}) == 4485
    assert {r["id"] for r in rows} == {f"desktop-{i:06}" for i in range(1,4486)}
    additions = [r for r in rows if r["id"] > "desktop-004165"]
    assert len(additions) == 320
    assert all(r["uso"] == r["split"] == "addestramento" and r["ammesso_trainer"] for r in additions)
    assert len({r["caso_generatore"] for r in additions}) == 26
    blocked = [r for r in additions if r["caso_generatore"] in {"schermo-168","schermo-169"}]
    assert {r["step"] for r in blocked} == {1, 2, 3, 4}
    assert all(r["file"] == f"immagini/{r['id']}.png" and "lotto" not in r for r in rows)
    assert {p.name for p in LOT.iterdir() if p.is_dir()} == {"immagini"}
    assert len(list(examples(rows))) == 3485
    assert all(r["corpus"] == "desktop-multiapp" for r in examples(rows))
    assert sum(r["uso"] == "controllo_congelato" for r in rows) == 200
    robust = [r for r in rows if r["split"] == "robustezza"]
    assert len(robust) == 200
    assert {r["step_grafo"] for r in robust if r.get("sottopagina")} == {"home", "search"}
    robust[0]["ammesso_trainer"] = True
    with pytest.raises(ValueError):
        audit_release(rows, LOT)
    with pytest.raises(ValueError):
        list(examples(rows))


def test_occluding_application_is_excluded_from_patch_targets():
    from tools.train_screen_head import example_labels
    import numpy as np

    row = dict(label="pef_altra", occlusions=[[800, 0, 1600, 900]])
    mask = example_labels(row, (1600, 900), (0, 0, 1600, 900), 640)
    assert np.all(mask[:, :20] == CLASSES.index("pef_altra"))
    assert not mask[:, 20:].any()


def test_balancing_limits_the_majority_without_duplicating_patches():
    from tools.train_screen_head import balanced_indices
    import numpy as np

    labels = np.repeat(np.arange(len(CLASSES)), [81, 4, 12, 8, 24, 31])
    idx = balanced_indices(labels, np.random.default_rng(42))
    assert len(set(idx)) == len(idx)
    assert np.bincount(labels[idx]).tolist() == [8, 4, 8, 8, 8, 8]


def test_trainer_requires_the_published_projection_and_separate_robustness(tmp_path):
    from tools.train_screen_head import corpus_rows, robustness_entries

    rows = corpus_rows(LOT)
    controls = list(robustness_entries(LOT))
    assert len(controls) == 200
    assert {r["uso"] for r in controls} == {"test_robustezza"}
    assert not {r["sha256"] for r in rows}.intersection(r["sha256"] for r in controls)
    for name in ("examples.jsonl","rapporto.json","manifest.jsonl"):
        (tmp_path/name).write_bytes((LOT/name).read_bytes())
    with (tmp_path/"examples.jsonl").open("a") as out:
        out.write((LOT/"examples.jsonl").read_text().splitlines()[0]+"\n")
    with pytest.raises(ValueError,match="impronta"):
        corpus_rows(tmp_path)


def test_clean_supplement_adds_every_capture_step_only_to_fit():
    from tools.desktop_multiapp import CASES, plan
    from collections import Counter

    jobs = [j for j in plan(list(CASES.values())) if j.get("supplement") == "simple"]
    assert len(jobs) == 216
    assert all(CASES[j["case"]]["flow"]["split"] == "addestramento" for j in jobs)
    assert all(CASES[j["peer"]]["flow"]["split"] == "addestramento" for j in jobs)
    clean = Counter(j["key"] for j in jobs if j["mode"] in ("maximized","free"))
    assert all(clean["p"+str(i)] >= 18 for i in range(1,10))
    assert clean["note_open"] >= 18
    assert {"word","otherhost","f11","qcase"} <= {j["key"] for j in jobs}


def test_fit_extension_rejects_missing_rows_and_split_changes(tmp_path):
    import json
    from tools.desktop_multiapp import extend_fit
    rows = load(LOT / "manifest.jsonl")
    last = next(r for r in rows if r["id"] == "desktop-004165")
    earlier = [r for r in rows if r["id"] != last["id"]]
    (tmp_path/"rows").mkdir()
    with pytest.raises(ValueError,match="incompleta"):
        extend_fit(tmp_path, earlier)
    last["split"] = "validazione"
    (tmp_path/"rows"/(last["id"]+".json")).write_text(json.dumps(last))
    with pytest.raises(ValueError,match="addestramento"):
        extend_fit(tmp_path, earlier)
