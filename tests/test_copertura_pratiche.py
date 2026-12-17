"""Coverage counts use synthetic case keys, not banking identifiers or OCR tokens."""

import json

from tools import copertura_pratiche
from tools.copertura_pratiche import annotations, correspondence, value_status


def test_recorded_pef_cases_have_training_shapes_and_comparable_states():
    cases = copertura_pratiche.inventory()["pratiche"]
    recorded = [p for p in cases if p["fonte"] == "PEF" and p["video"] and not p["modello"]]
    assert len(recorded) == 24
    assert [p["id"] for p in recorded if not p["analoghi"]["configurazione"]] == []
    assert [p["id"] for p in recorded if p["analoghi"]["stato"] == 0] == []
    assert [p["id"] for p in recorded if p["analoghi"]["stato"] is None] == ["pef-024"]


def test_a_partial_list_keeps_the_empty_position():
    assert value_status([0, "", 2]) == "parziale"
    assert value_status(["  ", None]) == "vuoto"
    assert value_status([]) == "vuoto"
    assert value_status(False) == "pieno"


def test_repeated_words_count_once_per_image():
    image = {"dimensione": [300, 180], "campi_leggibili": [
        {"campo": name, "valore": value, "box": box}
        for name, value, box in [
            ("ndg", "1", [0, 0, 20, 20]), ("ndg", "2", [30, 0, 50, 20]),
            ("fields.dal", "ieri", [5, 6, 8, 10]), ("fase", "", [1, 1, 2, 2]),
            ("stato", "ATT", [10, 10, 10, 15]), ("tipo", "BMB", [5, 5, 310, 35]),
        ]
    ]}
    assert annotations(image) == {"ndg", "fields.dal"}


def test_a_shared_number_and_ndg_are_only_a_collision_warning():
    case = {"number": "1", "ndg": "2"}
    partners = correspondence([dict(case, key="mutui-001"), dict(case, key="schermo-001"),
                               dict(case, ndg="3", key="pef-001")])
    assert partners["mutui-001"] == ["schermo-001"]
    assert partners["pef-001"] == []


def test_only_allowlisted_training_frames_enter_the_comparison(tmp_path, monkeypatch):
    monkeypatch.setattr(copertura_pratiche, "DESKTOP", tmp_path)
    profiles, examples, manifest = [], [], []
    for split in ("addestramento", "validazione", "controllo"):
        key = "schermo-" + split
        profiles.append(dict(key=key, split=split))
        examples.append(dict(id=split, split=split, group=key, label="elenco_soggetti", sha256=split))
        manifest.append(dict(id=split, split=split, caso_generatore=key, pratica_emulatore=key,
                             classe_head="elenco_soggetti", ammesso_trainer=True,
                             scatto_atteso=True, sha256=split))
    manifest.append(dict(id="extra", split="addestramento", uso="consultazione", ammesso_trainer=False))
    for name, items in (("examples", examples), ("manifest", manifest[::-1])):
        (tmp_path / f"{name}.jsonl").write_text("\n".join(map(json.dumps, items)), encoding="utf-8")
    frames, totals = copertura_pratiche.desktop(profiles)
    assert [r["id"] for r in frames] == ["addestramento"]
    assert sum(r["esclusi"] for r in totals) == 1
    assert sum(r["positivi"] for r in totals) == 3

