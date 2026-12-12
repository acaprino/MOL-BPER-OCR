"""Behavioral checks for the Modal launcher of the stage A OCR runs (src/training/modal_ocr.py).

Modal itself is the boundary: a stub stands in for the ``modal`` package, so ``spawn`` runs the
real remote function at once and ``FunctionCall.from_id(...).get()`` returns what it gave. The OCR
engine is the fake of the runner tests, injected through ``run_ocr``'s own ``engine_factory``.
"""

from __future__ import annotations

import csv
import functools
import hashlib
import importlib
import json
import sys
import tempfile
import types
from pathlib import Path
from typing import Any, Callable

import pytest
from PIL import Image

from training import ocr_runner

ROOT = Path(__file__).resolve().parents[1]
PROVENANCE = {"models": {"Det": {"file": "det.onnx", "sha256": "d1"}}, "versions": {"rapidocr": "test"}}


# ============================================================
# Modal boundary
# ============================================================


class _Remote:
    """A Modal function: called directly, or spawned and later read back by its call id."""

    def __init__(self, fn: Callable[..., Any], results: dict[str, Any]) -> None:
        self.fn = fn
        self.results = results
        self.spawned = 0
        self.fail_at: int | None = None

    def __call__(self, *args: Any) -> Any:
        return self.fn(*args)

    def spawn(self, *args: Any) -> Any:
        if self.fail_at == self.spawned:
            raise RuntimeError("spawn refused by Modal")
        self.spawned += 1
        call_id = f"fc-{self.fn.__name__}-{len(self.results)}"
        try:
            self.results[call_id] = ("ok", self.fn(*args))
        except Exception as error:  # the remote failure is raised again by get()
            self.results[call_id] = ("error", error)
        return types.SimpleNamespace(object_id=call_id)


def _modal_stub(results: dict[str, Any]) -> types.ModuleType:
    stub = types.ModuleType("modal")

    class _Image:
        @classmethod
        def debian_slim(cls, **_kwargs: Any) -> "_Image":
            return cls()

        def __getattr__(self, _name: str) -> Callable[..., "_Image"]:
            return lambda *_args, **_kwargs: self

    class _App:
        def __init__(self, _name: str) -> None:
            pass

        def function(self, **_kwargs: Any) -> Callable[[Callable[..., Any]], _Remote]:
            return lambda fn: _Remote(fn, results)

        def local_entrypoint(self) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
            return lambda fn: fn

    class _Call:
        def __init__(self, call_id: str) -> None:
            self.call_id = call_id

        @classmethod
        def from_id(cls, call_id: str) -> "_Call":
            return cls(call_id)

        def get(self) -> Any:
            kind, value = results[self.call_id]
            if kind == "error":
                raise value
            return value

    stub.Image = _Image
    stub.App = _App
    stub.FunctionCall = _Call
    return stub


class _Engine:
    """Stands in for RapidOCR, the external engine absent from the test environment."""

    def __init__(self) -> None:
        self.fail_on: set[str] = set()

    def factory(self, _params: dict[str, Any], _threads: dict[str, int]) -> tuple[Callable[[Path], list[list[Any]]], dict[str, Any]]:
        if "load" in self.fail_on:
            raise RuntimeError("engine did not load")
        return self.read, PROVENANCE

    def read(self, image_path: Path) -> list[list[Any]]:
        if image_path.stem in self.fail_on:
            raise RuntimeError(f"engine failed on {image_path.stem}")
        return [[image_path.stem, 0.9, [[0, 0], [9, 0], [9, 9], [0, 9]]]]


@pytest.fixture
def engine() -> _Engine:
    return _Engine()


@pytest.fixture
def modal_ocr(monkeypatch: pytest.MonkeyPatch, engine: _Engine) -> types.ModuleType:
    monkeypatch.setitem(sys.modules, "modal", _modal_stub({}))
    monkeypatch.setitem(sys.modules, "training.modal_ocr", None)  # restored to its state before the test
    monkeypatch.delitem(sys.modules, "training.modal_ocr")
    module = importlib.import_module("training.modal_ocr")
    monkeypatch.setattr(module, "run_ocr", functools.partial(ocr_runner.run_ocr, engine_factory=engine.factory))
    monkeypatch.setattr(module, "_host", lambda: {"cpu_model": "test-cpu"})
    return module


# ============================================================
# A native HD archive: practice 111 (training) with two screens, 222 (control) with one
# ============================================================


SCREENS = (("111", "elenco-01"), ("111", "elenco-02"), ("222", "elenco-01"))


def _archive(tmp_path: Path) -> Path:
    root = tmp_path / "archive"
    rows, values, meta = [], [], {}
    for shade, (practice, page) in enumerate(SCREENS, 1):
        path = root / "pratiche" / practice / f"{page}.png"
        path.parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (1912, 1012), (shade, shade, shade)).save(path)
        screen = f"{practice}/{page}"
        rows.append([screen, practice, "elenco", page[-2:], "", f"pratiche/{screen}.png",
                     hashlib.sha256(path.read_bytes()).hexdigest(), "1912", "1012"])
        values.append([screen, "NDG", "ndg", practice, "TRASCRITTO"])
        meta[f"{practice}__{page}"] = {"geometry": "wide", "kind": "elenco"}
    roles = {"111": "addestramento", "222": "controllo"}
    for name, head, table in (
            ("pratiche", ["Pratica", "Ruolo", "Schermate", "Valori"],
             [[p, r, str(count), str(count)] for p, r in roles.items()
              for count in [sum(screen[0] == p for screen in SCREENS)]]),
            ("schermate", ["Schermata", "Pratica", "Pagina", "Numero", "Variante", "File", "SHA256", "Larghezza", "Altezza"], rows),
            ("valori", ["Schermata", "Campo", "Chiave", "Valore", "Esito"], values)):
        with (root / f"{name}.csv").open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.writer(stream, delimiter=";")
            writer.writerow(head)
            writer.writerows(table)
    (root / "corpus.json").write_text(json.dumps({"source": "bper-emulator-native-hd", "version": 1}), encoding="utf-8")
    (root / "screen_meta.json").write_text(json.dumps(meta), encoding="utf-8")
    return root


def _main(module: types.ModuleType, tmp_path: Path, **options: Any) -> Path:
    out = tmp_path / "out"
    archive = tmp_path / "archive"
    if not archive.exists():
        _archive(tmp_path)
    arguments: dict[str, Any] = {"configs": "A0", "whole": "", "shard_size": 2, **options}
    module.main(out_dir=str(out), archive_dir=str(archive), **arguments)
    return out


def _failures(out: Path) -> dict[str, str]:
    return json.loads((out / "failures.json").read_text(encoding="utf-8"))


def _calls(out: Path) -> dict[str, Any]:
    return json.loads((out / "calls.json").read_text(encoding="utf-8"))


def _interrupt_writes_under(monkeypatch: pytest.MonkeyPatch, directory: Path, after: int) -> None:
    """The local process stops once while storing: the write after ``after`` writes below ``directory`` fails."""
    original = Path.write_bytes
    seen = {"writes": 0}

    def write_bytes(path: Path, data: bytes) -> int:
        if directory in path.parents:
            seen["writes"] += 1
            if seen["writes"] == after + 1:
                raise OSError("interrupted")
        return original(path, data)

    monkeypatch.setattr(Path, "write_bytes", write_bytes)


# ============================================================
# Launch: nothing is lost once a shard is spawned
# ============================================================


def test_an_unknown_panel_screen_is_refused_before_anything_is_spawned_or_written(
        modal_ocr: types.ModuleType, tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="333__elenco-01"):
        _main(modal_ocr, tmp_path, panel="333__elenco-01")
    assert modal_ocr.read_shard.spawned == 0
    assert not (tmp_path / "out").exists()


def test_spawned_calls_are_recorded_when_a_later_spawn_fails(modal_ocr: types.ModuleType, tmp_path: Path) -> None:
    modal_ocr.read_shard.fail_at = 1
    with pytest.raises(RuntimeError, match="spawn refused"):
        _main(modal_ocr, tmp_path)
    jobs = _calls(tmp_path / "out")["jobs"]
    assert [job["call"] is not None for job in jobs] == [True, False]


def test_collect_reports_a_shard_that_was_never_spawned(modal_ocr: types.ModuleType, tmp_path: Path) -> None:
    modal_ocr.read_shard.fail_at = 1
    with pytest.raises(RuntimeError):
        _main(modal_ocr, tmp_path)
    out = _main(modal_ocr, tmp_path, collect=True)
    assert (out / "A0" / "shards" / "0").is_dir()
    assert "not spawned" in _failures(out)["A0/1"]


def test_respawn_failed_reads_a_shard_that_was_never_spawned(modal_ocr: types.ModuleType, tmp_path: Path) -> None:
    modal_ocr.read_shard.fail_at = 1
    with pytest.raises(RuntimeError):
        _main(modal_ocr, tmp_path)
    modal_ocr.read_shard.fail_at = None
    out = _main(modal_ocr, tmp_path, collect=True, respawn_failed=True)
    assert ocr_runner._read_json(out / "A0" / "run" / "manifest.json")["status"] == "complete"


# ============================================================
# Collect: a shard is stored whole and complete, or not at all
# ============================================================


def test_interrupted_store_leaves_no_shard_directory(modal_ocr: types.ModuleType, tmp_path: Path,
                                                     monkeypatch: pytest.MonkeyPatch) -> None:
    _interrupt_writes_under(monkeypatch, tmp_path, after=1)
    with pytest.raises(OSError):
        modal_ocr._store(tmp_path / "s", {"manifest.json": b"{}", "cache.json": b"{}"}, {})
    assert not (tmp_path / "s").exists()


def test_collect_stores_a_shard_whose_store_was_interrupted(modal_ocr: types.ModuleType, tmp_path: Path,
                                                            monkeypatch: pytest.MonkeyPatch) -> None:
    _interrupt_writes_under(monkeypatch, tmp_path / "out", after=1)
    with pytest.raises(OSError):
        _main(modal_ocr, tmp_path)
    out = _main(modal_ocr, tmp_path, collect=True)
    assert _failures(out) == {}
    assert ocr_runner._read_json(out / "A0" / "run" / "manifest.json")["status"] == "complete"


def test_a_partial_shard_is_not_stored(modal_ocr: types.ModuleType, engine: _Engine, tmp_path: Path) -> None:
    engine.fail_on = {"111__elenco-02"}
    out = _main(modal_ocr, tmp_path)
    assert not (out / "A0" / "shards" / "0").exists()
    assert "111__elenco-02" in _failures(out)["A0/0"]


def test_respawn_failed_reads_a_partial_shard_again(modal_ocr: types.ModuleType, engine: _Engine, tmp_path: Path) -> None:
    engine.fail_on = {"111__elenco-02"}
    _main(modal_ocr, tmp_path)
    engine.fail_on = set()
    out = _main(modal_ocr, tmp_path, collect=True, respawn_failed=True)
    assert _failures(out) == {}
    assert ocr_runner._read_json(out / "A0" / "run" / "manifest.json")["status"] == "complete"


def test_collect_stores_a_cost_panel_whose_store_was_interrupted(modal_ocr: types.ModuleType, tmp_path: Path,
                                                                 monkeypatch: pytest.MonkeyPatch) -> None:
    _interrupt_writes_under(monkeypatch, tmp_path / "out", after=6)  # 2 shards x 2 files, then the panel's second config
    _main(modal_ocr, tmp_path, panel="111__elenco-01")
    out = _main(modal_ocr, tmp_path, collect=True)
    assert sorted(p.name for p in (out / "cost-panel").iterdir()) == sorted(modal_ocr.PANEL_ORDER)


# ============================================================
# Remote: the container keeps no screenshot or run after a call
# ============================================================


def _shard_payload() -> list[tuple[str, str, str, bytes]]:
    data = b"png bytes"
    return [("111__elenco-01", hashlib.sha256(data).hexdigest(), "111__elenco-01.png", data)]


@pytest.fixture
def container_tmp(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    directory = tmp_path / "container-tmp"
    directory.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(directory))
    return directory


def test_read_shard_leaves_no_temporary_files(modal_ocr: types.ModuleType, container_tmp: Path) -> None:
    result = modal_ocr.read_shard("A0", "pc4", _shard_payload())
    assert set(result["files"]) == {"manifest.json", "cache.json"}
    assert list(container_tmp.iterdir()) == []


def test_read_shard_leaves_no_temporary_files_when_the_run_fails(modal_ocr: types.ModuleType, engine: _Engine,
                                                                 container_tmp: Path) -> None:
    engine.fail_on = {"load"}
    with pytest.raises(RuntimeError, match="did not load"):
        modal_ocr.read_shard("A0", "pc4", _shard_payload())
    assert list(container_tmp.iterdir()) == []


def test_cost_panel_leaves_no_temporary_files(modal_ocr: types.ModuleType, container_tmp: Path) -> None:
    result = modal_ocr.cost_panel(["A0", "A1"], "pc4", _shard_payload())
    assert set(result["runs"]) == {"A0", "A1"}
    assert list(container_tmp.iterdir()) == []
