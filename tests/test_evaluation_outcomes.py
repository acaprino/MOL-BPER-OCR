"""The CLI evaluator scores only the archive values whose outcome is measurable (ADR 0054)."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict

from extraction.evaluation import build_debug_report, eval_outputs, resolve_ground_truth

HEADER = "Schermata;Campo;Chiave;Valore;Esito\r\n"


def _practice(tmp_path: Path, *rows: str, practice: str = "123") -> str:
    """data/dataset in miniature: one practice folder and the valori.csv of the archive root."""
    folder = tmp_path / "dataset" / "pratiche" / practice
    folder.mkdir(parents=True)
    lines = "".join(f"{practice}/gestione-fidi-01;{row}\r\n" for row in rows)
    (tmp_path / "dataset" / "valori.csv").write_text(HEADER + lines, encoding="utf-8-sig")
    return str(folder)


def _outputs(**fields: Any) -> Dict[str, Dict[str, Any]]:
    return {"gestione-fidi-01": {"fields": {key: {"value": value} for key, value in fields.items()}}}


def test_unreadable_value_is_not_scored(tmp_path: Path) -> None:
    truth = resolve_ground_truth(_practice(
        tmp_path, "NDG;ndg;123;TRASCRITTO", "Filiale relazione;filiale_relazione;;NON LEGGIBILE"))

    result = eval_outputs(_outputs(ndg="123", filiale_relazione="328 - MONZA"), truth)

    assert result["acc_raw"] == 1.0


def test_derived_value_is_not_scored(tmp_path: Path) -> None:
    truth = resolve_ground_truth(_practice(
        tmp_path, "NDG;ndg;123;TRASCRITTO", "Tipo;tipo;BPI Mutui;DERIVATO"))

    result = eval_outputs(_outputs(ndg="123", tipo=None), truth)

    assert result["acc_raw"] == 1.0


def test_partial_value_is_not_scored(tmp_path: Path) -> None:
    truth = resolve_ground_truth(_practice(tmp_path, "NDG;ndg;123;TRASCRITTO", "Tipo;tipo;B;PARZIALE"))

    result = eval_outputs(_outputs(ndg="123", tipo="BPI Mutui"), truth)

    assert result["acc_raw"] == 1.0


def test_not_visible_value_is_still_scored(tmp_path: Path) -> None:
    truth = resolve_ground_truth(_practice(
        tmp_path, "NDG;ndg;123;TRASCRITTO", "Filiale relazione;filiale_relazione;;NON VISIBILE"))

    result = eval_outputs(_outputs(ndg="123", filiale_relazione="328 - MONZA"), truth)

    assert result["acc_raw"] == 0.5


def test_unscored_values_are_reported_as_not_measurable(tmp_path: Path) -> None:
    truth = resolve_ground_truth(_practice(
        tmp_path, "NDG;ndg;123;TRASCRITTO", "Tipo;tipo;B;PARZIALE",
        "Filiale relazione;filiale_relazione;;NON LEGGIBILE"))

    result = eval_outputs(_outputs(ndg="123"), truth)

    assert result["not_measurable"] == 2


def test_derived_header_does_not_exclude_the_screen_from_the_filtered_split(tmp_path: Path) -> None:
    truth = resolve_ground_truth(_practice(
        tmp_path, "NDG;ndg;999;DERIVATO", "Tipo;tipo;BPI Mutui;TRASCRITTO"))

    result = eval_outputs(_outputs(ndg="123", tipo="BPI Mutui"), truth)

    assert result["acc_filt"] == 1.0


def test_debug_report_leaves_out_unscored_values(tmp_path: Path) -> None:
    truth = resolve_ground_truth(_practice(
        tmp_path, "NDG;ndg;123;TRASCRITTO", "Filiale relazione;filiale_relazione;;NON LEGGIBILE"))
    report = tmp_path / "debug.csv"

    build_debug_report(_outputs(ndg="123", filiale_relazione="328 - MONZA"), truth, str(report))

    assert "filiale_relazione" not in report.read_text(encoding="utf-8-sig")


def test_dati_csv_truth_is_scored_whole(tmp_path: Path) -> None:
    (tmp_path / "dati.csv").write_text(
        "Fotogramma,Denominazione da attribuire,Valore rilevato\n"
        "gestione-fidi-01,Tipo,BPI Mutui\ngestione-fidi-01,Filiale relazione,\n", encoding="utf-8")
    truth = resolve_ground_truth(str(tmp_path))

    result = eval_outputs(_outputs(tipo="BPI Mutui", filiale_relazione="328 - MONZA"), truth)

    assert (result["acc_raw"], result["not_measurable"]) == (0.5, 0)
