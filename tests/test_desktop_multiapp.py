"""Contract of the single desktop corpus (ADR 0077)."""

from pathlib import Path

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
    assert len(rows) == len({r["sha256"] for r in rows}) == 4905
    assert {r["id"] for r in rows} == {f"desktop-{i:06}" for i in range(1,4906)}
    additions = [r for r in rows if "desktop-004165" < r["id"] <= "desktop-004485"]
    assert len(additions) == 320
    assert all(r["uso"] == r["split"] == "addestramento" and r["ammesso_trainer"] for r in additions)
    assert len({r["caso_generatore"] for r in additions}) == 26
    blocked = [r for r in additions if r["caso_generatore"] in {"schermo-168","schermo-169"}]
    assert {r["step"] for r in blocked} == {1, 2, 3, 4}
    assert all(r["file"] == f"immagini/{r['id']}.png" and "lotto" not in r for r in rows)
    assert {p.name for p in LOT.iterdir() if p.is_dir()} == {"immagini"}
    assert len(list(examples(rows))) == 3905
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


def test_compact_windows_include_all_families_and_negatives_in_disjoint_splits() -> None:
    from tools.desktop_multiapp import CASES, plan
    from tools.screen_head_corpus import STEP_PAGE

    jobs = [j for j in plan(list(CASES.values())) if j.get("supplement") == "compact"]
    groups = []
    for split, expected in (("addestramento", 360), ("validazione", 60)):
        subset = [j for j in jobs if CASES[j["case"]]["flow"]["split"] == split]
        assert len(subset) == expected
        groups.append({j[field] for j in subset for field in ("case", "peer")})
        small = set()
        for job in subset:
            if "window" in job:
                x, y, right, bottom = job["window"]
                w, h = job["size"]
                assert 0 < x < right < w and 0 < y < bottom < h-44
                assert (right-x)*(bottom-y) < 0.45*w*h
                small.add(job["key"])
        assert {f"p{i}" for i in STEP_PAGE if isinstance(i, int)} <= small
        assert {"word_case", "qcase", "otherhost", "home", "search", "instruction", "note_open"} <= small
    assert groups[0].isdisjoint(groups[1])
    assert len(jobs) == 420


def test_new_validation_scenes_cannot_be_published_as_fit(tmp_path: Path) -> None:
    import json
    from tools.desktop_multiapp import extend_fit
    rows = load(LOT / "manifest.jsonl")
    held = next(r for r in rows if r["id"] == "desktop-004846")
    (tmp_path/"rows").mkdir()
    (tmp_path/"rows"/(held["id"]+".json")).write_text(json.dumps(held))
    with pytest.raises(ValueError, match="addestramento"):
        extend_fit(tmp_path, [r for r in rows if r["id"] != held["id"]])


def test_synthetic_spreadsheets_have_a_portfolio_in_the_same_split() -> None:
    from tools.desktop_multiapp import CASES, plan
    splits = {p["ndg"]: p["flow"]["split"] for p in CASES.values()}
    for job in plan(list(CASES.values())):
        if job["key"] == "sheet":
            flow = CASES[job["case"]]["flow"]
            assert flow.get("portfolio"), job["id"]
            assert all(splits[entry["ndg"]] == flow["split"] for entry in flow["portfolio"])


def test_compact_evaluation_uses_new_identities_and_includes_both_note_states() -> None:
    from capture_probe import profiles, jobs
    from tools.desktop_multiapp import CASES, identity_keys
    previous = list(CASES.values()) + [p for session in (True, False) for p, *_ in profiles(session)]
    known = {key for practice in previous for key in identity_keys(practice)}
    small = 0
    for profile in profiles(compact_check=True):
        p, mode, size, _, box = profile
        assert p["flow"]["split"] == "test"
        assert not known.intersection(identity_keys(p))
        known.update(identity_keys(p))
        if box:
            x, y, right, bottom = box
            assert mode == "free" and (right-x)*(bottom-y) < 0.45*size[0]*size[1]
            small += 1
        assert {"p1", "p4", "p9", "note_open", "qcase"} <= {j["key"] for j in jobs(profile, compact_check=True)}
    assert small >= 3


def test_compact_extension_keeps_the_old_projection_and_adds_real_small_pages() -> None:
    from hashlib import sha256
    from tools.screen_head_corpus import PAGES

    lines = (LOT / "examples.jsonl").read_bytes().splitlines(keepends=True)
    assert sha256(b"".join(lines[:3485])).hexdigest() == "b767e7533475b9a2ffcb96350902a14a54bbb3ef8fe5515058788b110766a741"
    additions = load(LOT / "examples.jsonl")[3485:]
    assert len(additions) == 420
    owners = []
    for split, count in (("addestramento", 360), ("validazione", 60)):
        subset = [r for r in additions if r["split"] == split]
        assert len(subset) == count
        labels = set()
        for row in subset:
            if row["window_state"] == "free":
                x, y, right, bottom = row["viewport_box"]
                width, height = row["monitor"]
                assert (right-x)*(bottom-y) < 0.45*width*height
                labels.add(row["label"])
        assert set(PAGES) <= labels
        owners.append({r["group"] for r in subset})
    assert owners[0].isdisjoint(owners[1])


def test_wide_benchmark_does_not_count_an_already_visible_date_twice() -> None:
    from capture_probe import profiles, jobs

    wide = next(p for p in profiles(compact_check=True) if p[1] == "maximized")
    keys = [j["key"] for j in jobs(wide, compact_check=True)]
    assert "p1" in keys and "p2" not in keys


def test_preservation_probe_has_separate_practices_and_exercises_all_window_sizes() -> None:
    from capture_probe import profiles, jobs
    from tools.desktop_multiapp import CASES, identity_keys

    previous = list(CASES.values()) + [
        p for options in ({}, {"session_check": True}, {"compact_check": True}) for p, *_ in profiles(**options)]
    known = {key for practice in previous for key in identity_keys(practice)}
    shapes = set()
    for profile in profiles(preserve_check=True):
        practice, mode, (width, height), _, box = profile
        assert practice["flow"]["split"] == "test"
        assert not known.intersection(identity_keys(practice))
        known.update(identity_keys(practice))
        if box:
            x, y, right, bottom = box
            area = (right - x) * (bottom - y) / (width * height)
            shapes.add("small" if area < .45 else "medium" if area < .75 else "large")
        else:
            shapes.add(mode)
        scenes = list(jobs(profile, preserve_check=True))
        assert {"p1", "p4", "p9", "empty", "menu", "word_case", "qcase"} <= {j["key"] for j in scenes}
        assert {"outside", "overlap"} <= {j["mode"] for j in scenes}
    assert {"reference", "panel", "maximized", "large", "medium", "small"} <= shapes


def test_followup_profiles_use_new_identities_for_panel_and_list_controls() -> None:
    from capture_probe import confirmation_profiles, profiles
    from tools.desktop_multiapp import CASES, identity_keys

    seen = {key for practice in CASES.values() for key in identity_keys(practice)}
    for options in ({}, {"session_check": True}, {"compact_check": True}, {"preserve_check": True}):
        for practice, *_ in profiles(**options):
            seen.update(identity_keys(practice))
    modes = []
    for practice, mode, *_ in confirmation_profiles():
        assert practice["flow"]["split"] == "test"
        assert not seen.intersection(identity_keys(practice))
        seen.update(identity_keys(practice))
        modes.append(mode)
    assert modes.count("panel") >= 2
    assert {"reference", "maximized", "free"} <= set(modes)
