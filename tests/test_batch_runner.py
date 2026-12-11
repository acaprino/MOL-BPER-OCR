"""The shared batch runner: one output per screenshot stem, and one failed screen never sinks the batch."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List

import pytest
from PIL import Image

import extraction.cli as cli
from conftest import install_fake_vlm


@pytest.fixture
def vlm_calls(monkeypatch: pytest.MonkeyPatch) -> List[Dict[str, Any]]:
    """No provider: the chat models are never built and every VLM call is recorded, not sent."""
    calls: List[Dict[str, Any]] = []
    monkeypatch.setattr(cli, "create_chat_model", lambda *args, **kwargs: None)
    install_fake_vlm(monkeypatch, calls.append)
    return calls


def _screenshot(path: Path) -> str:
    Image.new("RGB", (120, 90), "white").save(path)
    return str(path)


def _broken(path: Path) -> str:
    path.write_bytes(b"not an image")
    return str(path)


@pytest.mark.parametrize("parallel", [True, False])
def test_batch_refuses_two_files_with_the_same_stem(
    tmp_path: Path, vlm_calls: List[Dict[str, Any]], parallel: bool,
) -> None:
    paths = [_screenshot(tmp_path / "a.png"), _screenshot(tmp_path / "a.jpg")]
    runner = cli.BatchRunner(parallel=parallel, max_workers=2)

    with pytest.raises(ValueError, match="a.png.*a.jpg"):
        runner.run(paths)


def test_batch_with_colliding_stems_makes_no_vlm_call(tmp_path: Path, vlm_calls: List[Dict[str, Any]]) -> None:
    paths = [_screenshot(tmp_path / "a.png"), _screenshot(tmp_path / "a.jpg")]

    with pytest.raises(ValueError):
        cli.BatchRunner(parallel=True, max_workers=2).run(paths)

    assert vlm_calls == []


@pytest.mark.parametrize("parallel", [True, False])
def test_batch_keeps_other_screens_when_one_fails(
    tmp_path: Path, vlm_calls: List[Dict[str, Any]], parallel: bool,
) -> None:
    paths = [_broken(tmp_path / "a.png"), _screenshot(tmp_path / "b.png")]

    outputs = cli.BatchRunner(parallel=parallel, max_workers=2).run(paths)

    assert list(outputs) == ["b"]


def _folder_with_a_broken_screen(tmp_path: Path) -> Path:
    folder = tmp_path / "practice"
    folder.mkdir()
    _broken(folder / "a.png")
    _screenshot(folder / "b.png")
    (folder / "dati.csv").write_text("Fotogramma,Denominazione da attribuire,Valore rilevato\nb,Tipo,X\n",
                                     encoding="utf-8")
    return folder


def test_cli_exits_non_zero_when_a_screen_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, vlm_calls: List[Dict[str, Any]],
) -> None:
    monkeypatch.setattr(cli, "INPUT_DIR", str(_folder_with_a_broken_screen(tmp_path)))
    monkeypatch.setattr(cli, "OUTPUT_DIR", str(tmp_path / "out"))
    monkeypatch.setattr(cli, "PARALLEL_ENABLED", False)

    with pytest.raises(SystemExit) as exit_info:
        cli.main()

    assert exit_info.value.code not in (0, None)


def test_cli_saves_the_other_screens_when_a_screen_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, vlm_calls: List[Dict[str, Any]],
) -> None:
    monkeypatch.setattr(cli, "INPUT_DIR", str(_folder_with_a_broken_screen(tmp_path)))
    monkeypatch.setattr(cli, "OUTPUT_DIR", str(tmp_path / "out"))
    monkeypatch.setattr(cli, "PARALLEL_ENABLED", False)

    with pytest.raises(SystemExit):
        cli.main()

    assert '"b"' in (tmp_path / "out" / "poc_outputs_improved.json").read_text(encoding="utf-8")


def test_cli_does_not_count_a_truth_screen_without_an_image_as_failed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, vlm_calls: List[Dict[str, Any]], capsys: Any,
) -> None:
    folder = tmp_path / "practice"
    folder.mkdir()
    _screenshot(folder / "b.png")
    (folder / "dati.csv").write_text(
        "Fotogramma,Denominazione da attribuire,Valore rilevato\nb,Tipo,X\nc,Tipo,Y\n", encoding="utf-8")
    monkeypatch.setattr(cli, "INPUT_DIR", str(folder))
    monkeypatch.setattr(cli, "OUTPUT_DIR", str(tmp_path / "out"))
    monkeypatch.setattr(cli, "PARALLEL_ENABLED", False)

    cli.main()

    assert "Screens without output: 0" in capsys.readouterr().out


def _gui_run_of_one_screen_of_two(tmp_path: Path) -> Any:
    """A GUI run that uploads screen b against a CSV that also lists screen c."""
    import gui_run

    truth = tmp_path / "dati.csv"
    truth.write_text("Fotogramma,Denominazione da attribuire,Valore rilevato\nb,Tipo,X\nc,Tipo,Y\n",
                     encoding="utf-8")
    request = gui_run.RunRequest(image_paths=(_screenshot(tmp_path / "b.png"),), csv_path=str(truth),
                                 provider="openai", model="gpt-4o", api_key="")
    return gui_run.run_request(request, tmp_path / "runs", lambda line: None)


def test_gui_run_scores_only_the_uploaded_screens(
    tmp_path: Path, vlm_calls: List[Dict[str, Any]],
) -> None:
    result = _gui_run_of_one_screen_of_two(tmp_path)

    assert result.metrics is not None and result.metrics["screens_failed"] == 0


def test_gui_debug_report_leaves_out_the_screens_not_uploaded(
    tmp_path: Path, vlm_calls: List[Dict[str, Any]],
) -> None:
    import gui_run

    result = _gui_run_of_one_screen_of_two(tmp_path)

    rows = (result.run_dir / gui_run.DEBUG_REPORT_CSV).read_text(encoding="utf-8-sig").splitlines()[1:]
    assert {row.split(";")[0] for row in rows} == {"b"}
