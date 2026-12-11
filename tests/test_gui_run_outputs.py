"""Tkinter GUI run outputs: every run gets its own directory, and a file is published whole or not at all.

The save step needs no Tk root, so it is tested directly on a temporary output root.
"""

import json
from pathlib import Path
from typing import Any, Dict, List

import pytest

import gui_run
from gui_run import save_run_outputs


def _outputs(ndg: str) -> Dict[str, Dict[str, Any]]:
    return {
        "screen 1": {
            "fields": {"ndg": {"value": ndg, "confidence": 0.99, "section": "Header"}},
            "soggetti": [], "fidi": [], "garanzie": [],
            "_meta_agg": {"calls": 2}, "_status": "OK",
        }
    }


_TRUTH = {"screen 1": {"NDG": "26871394"}}


def _published_files(root: Path) -> List[str]:
    return sorted(path.relative_to(root).as_posix() for path in root.rglob("*") if path.is_file())


def test_second_run_keeps_the_first_run_outputs(tmp_path: Path) -> None:
    first = save_run_outputs(_outputs("26871394"), None, tmp_path)
    save_run_outputs(_outputs("11111111"), None, tmp_path)

    saved = json.loads((first / gui_run.OUTPUTS_JSON).read_text(encoding="utf-8"))
    assert saved["screen 1"]["fields"]["ndg"]["value"] == "26871394"


def test_each_run_gets_its_own_directory_under_the_output_root(tmp_path: Path) -> None:
    first = save_run_outputs(_outputs("26871394"), None, tmp_path)
    second = save_run_outputs(_outputs("26871394"), None, tmp_path)

    assert first != second and first.parent == second.parent == tmp_path


def test_run_without_truth_has_no_debug_report(tmp_path: Path) -> None:
    save_run_outputs(_outputs("26871394"), _TRUTH, tmp_path)
    second = save_run_outputs(_outputs("26871394"), None, tmp_path)

    assert not (second / gui_run.DEBUG_REPORT_CSV).exists()


def test_run_with_truth_writes_the_debug_report(tmp_path: Path) -> None:
    run_dir = save_run_outputs(_outputs("26871394"), _TRUTH, tmp_path)

    assert (run_dir / gui_run.DEBUG_REPORT_CSV).is_file()


def test_failed_csv_export_publishes_no_json(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def locked_csv(outputs: Dict[str, Any], out_csv_path: str) -> None:
        raise PermissionError(f"file in uso: {out_csv_path}")

    # The filesystem is the subject here: Excel holding the CSV open on Windows.
    monkeypatch.setattr(gui_run, "export_to_csv", locked_csv)

    with pytest.raises(PermissionError):
        save_run_outputs(_outputs("26871394"), None, tmp_path)

    assert not [name for name in _published_files(tmp_path) if name.endswith(".json")]


def test_unserializable_outputs_leave_no_partial_json(tmp_path: Path) -> None:
    outputs = _outputs("26871394")
    outputs["screen 1"]["_unexpected"] = {1, 2}

    with pytest.raises(TypeError):
        save_run_outputs(outputs, None, tmp_path)

    assert not [name for name in _published_files(tmp_path) if name.endswith(".json")]
