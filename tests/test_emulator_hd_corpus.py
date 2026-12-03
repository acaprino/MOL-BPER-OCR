import json
from pathlib import Path

import pytest

from tools.emulator_hd_corpus import read_hd_corpus


def _write_corpus(root: Path, geometry: str, width: int, height: int) -> None:
    (root / "corpus.json").write_text('{"source":"bper-emulator-native-hd","version":1}', encoding="utf-8")
    (root / "pratiche.csv").write_text("Pratica;Ruolo\nsim-001;test\n", encoding="utf-8")
    (root / "schermate.csv").write_text(
        "Schermata;Pratica;File;Larghezza;Altezza\n"
        f"sim-001/elenco-01;sim-001;pratiche/sim-001/elenco-01.png;{width};{height}\n",
        encoding="utf-8",
    )
    (root / "screen_meta.json").write_text(json.dumps({
        "sim-001__elenco-01": {"geometry": geometry, "kind": "elenco-base"},
    }), encoding="utf-8")


def test_native_emulator_screen_keeps_its_practice_role(tmp_path: Path) -> None:
    _write_corpus(tmp_path, "wide", 1912, 1012)

    [shot] = read_hd_corpus(tmp_path)

    assert (shot.practice, shot.role, shot.kind) == ("sim-001", "test", "elenco-base")


@pytest.mark.parametrize(
    ("geometry", "width", "height"),
    [("reference", 842, 617), ("reference", 1912, 1012), ("wide", 842, 617)],
)
def test_corpus_rejects_reference_geometry_even_when_upscaled(
    tmp_path: Path, geometry: str, width: int, height: int,
) -> None:
    _write_corpus(tmp_path, geometry, width, height)

    with pytest.raises(ValueError, match="native HD"):
        read_hd_corpus(tmp_path)


def test_corpus_requires_emulator_provenance(tmp_path: Path) -> None:
    _write_corpus(tmp_path, "wide", 1912, 1012)
    (tmp_path / "corpus.json").write_text('{"source":"archive","version":1}', encoding="utf-8")

    with pytest.raises(ValueError, match="provenance"):
        read_hd_corpus(tmp_path)
