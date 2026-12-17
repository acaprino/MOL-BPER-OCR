"""The extraction catalogs must describe one complete field vocabulary."""

from collections import Counter

import extraction.config as config
from extraction.field_definitions import CANONICAL_FIELD_DEFINITIONS
from extraction.fields import CSV_TO_SCHEMA, FIELD_KEYS
from extraction.prompts import FIELD_RETRY_PROMPTS


def test_canonical_definitions_cover_the_field_vocabulary() -> None:
    assert set(CANONICAL_FIELD_DEFINITIONS) == set(FIELD_KEYS)


def test_pef_capture_sources_agree_with_the_graph_and_preserve_excel_groups() -> None:
    import json
    from pathlib import Path
    from extraction.field_definitions import resolve_field_export_group_key

    root = Path(__file__).resolve().parents[1]
    graph = json.loads((root / "data/processo-mutui/grafo.json").read_text(encoding="utf-8"))
    steps = json.loads((root / "src/edge-agent/assets/workflow.json").read_text(encoding="utf-8"))["applications"][0]["steps"]
    for key, index, page, export in [
        ("tooltip_descrizione_bmb", 1, "risultato_ricerca", "gestione_fidi_e_garanzie"),
        ("filiale_relazione", 4, "elenco_soggetti", "risultato_ricerca"),
    ]:
        assert CANONICAL_FIELD_DEFINITIONS[key]["page_key"] == page
        assert resolve_field_export_group_key(key) == export
        assert key in steps[index - 1]["expected_fields"]
        assert key not in steps[index - 1]["required_fields"]
        assert graph["reconciliation"][key]["source"] == [f"p{index}"]


def test_csv_mappings_cover_the_field_vocabulary() -> None:
    assert set(CSV_TO_SCHEMA.values()) == set(FIELD_KEYS)


def test_every_field_has_exactly_one_retry_policy() -> None:
    assigned = Counter(
        field for fields in config.AREA_TO_FIELDS.values() for field in fields
    )
    assigned.update(getattr(config, "UNRETRIED_FIELDS", ()))

    assert assigned == Counter({field: 1 for field in FIELD_KEYS})


def test_only_the_five_tooltips_are_explicitly_unretried() -> None:
    assert getattr(config, "UNRETRIED_FIELDS", frozenset()) == frozenset({
        "tooltip_descrizione_bmb",
        "tooltip_evidenze_b",
        "tooltip_descrizione_m_consap",
        "tooltip_descrizione_consap_dr_bis",
        "tooltip_descrizione_ipoteca",
    })


def test_every_retry_area_has_an_image_crop() -> None:
    assert config.AREA_TO_FIELDS.keys() <= config.RETRY_AREAS.keys()


def test_every_retry_area_has_a_dedicated_prompt() -> None:
    assert config.AREA_TO_FIELDS.keys() <= FIELD_RETRY_PROMPTS.keys()
    for area in config.AREA_TO_FIELDS:
        assert FIELD_RETRY_PROMPTS[area].strip(), area
