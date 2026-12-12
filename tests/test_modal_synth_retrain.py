"""Regression tests for tools/modal_synth_retrain.py and src/training/modal_train.py boundaries."""

from __future__ import annotations

import hashlib
import importlib
import importlib.util
import json
import sys
import types
import zipfile
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _install_modal_stub(monkeypatch: pytest.MonkeyPatch) -> None:
    """Minimal modal boundary stub that mirrors real Image.add_local_* path existence checks."""
    stub = types.ModuleType("modal")

    class _Image:
        @classmethod
        def debian_slim(cls, **_kwargs: Any) -> "_Image":
            return cls()

        def apt_install(self, *_args: Any, **_kwargs: Any) -> "_Image":
            return self

        def pip_install(self, *_args: Any, **_kwargs: Any) -> "_Image":
            return self

        def pip_install_from_requirements(self, path: str) -> "_Image":
            if not Path(path).is_file():
                raise FileNotFoundError(path)
            return self

        def run_commands(self, *_args: Any, **_kwargs: Any) -> "_Image":
            return self

        def env(self, *_args: Any, **_kwargs: Any) -> "_Image":
            return self

        def add_local_python_source(self, *_args: Any, **_kwargs: Any) -> "_Image":
            return self

        def add_local_dir(self, local_path: str, _remote_path: str, **_kwargs: Any) -> "_Image":
            if not Path(local_path).is_dir():
                raise FileNotFoundError(local_path)
            return self

        def add_local_file(self, local_path: str, _remote_path: str, **_kwargs: Any) -> "_Image":
            if not Path(local_path).is_file():
                raise FileNotFoundError(local_path)
            return self

    class _App:
        def __init__(self, _name: str) -> None:
            pass

        def function(self, **_kwargs: Any) -> Any:
            return lambda fn: fn

        def local_entrypoint(self) -> Any:
            return lambda fn: fn

    class _Volume:
        @classmethod
        def from_name(cls, _name: str, **_kwargs: Any) -> "_Volume":
            return cls()

    stub.Image = _Image
    stub.App = _App
    stub.Volume = _Volume
    stub.concurrent = lambda **_kwargs: (lambda fn: fn)
    monkeypatch.setitem(sys.modules, "modal", stub)


def _load_retrain_module(monkeypatch: pytest.MonkeyPatch) -> Any:
    _install_modal_stub(monkeypatch)
    spec = importlib.util.spec_from_file_location("modal_synth_retrain_under_test", ROOT / "tools" / "modal_synth_retrain.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_modal_synth_retrain_imports_cleanly_without_gitignored_dirs(monkeypatch: pytest.MonkeyPatch) -> None:
    module = _load_retrain_module(monkeypatch)
    assert hasattr(module, "main")


def test_modal_train_experiment_id_matches_explicit_default_synth_variants(monkeypatch: pytest.MonkeyPatch) -> None:
    _install_modal_stub(monkeypatch)
    monkeypatch.delitem(sys.modules, "training.modal_train", raising=False)
    mod = importlib.import_module("training.modal_train")
    default_settings = mod._build_settings(
        epochs=8, variants=2, synth_variants=-1, real_weight=1,
        batch_size=2, accumulation_steps=4, seed=7, patience=2, final_test=False,
    )
    explicit_settings = mod._build_settings(
        epochs=8, variants=2, synth_variants=2, real_weight=1,
        batch_size=2, accumulation_steps=4, seed=7, patience=2, final_test=False,
    )
    assert default_settings == explicit_settings
    assert mod._experiment_id([], ["O"], default_settings) == mod._experiment_id([], ["O"], explicit_settings)


@pytest.mark.parametrize("bad", ["../escape", "sub/file", r"..\escape", "a\\b", ".", "..", ""])
def test_validate_safe_name_rejects_path_traversal(monkeypatch: pytest.MonkeyPatch, bad: str) -> None:
    mod = _load_retrain_module(monkeypatch)
    with pytest.raises(ValueError):
        mod._validate_safe_name(bad, "test_name")


def test_download_verified_artifacts_checks_sha256_and_preserves_existing_on_failure(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
) -> None:
    mod = _load_retrain_module(monkeypatch)
    good_onnx = b"fake-onnx-weights"
    good_meta = json.dumps({"sha256": hashlib.sha256(good_onnx).hexdigest()}).encode("utf-8")
    bad_meta = json.dumps({"sha256": "0" * 64}).encode("utf-8")

    class _Entry:
        def __init__(self, path: str, is_dir: bool = False) -> None:
            self.path = path
            self.type = types.SimpleNamespace(name="DIRECTORY" if is_dir else "FILE")

    class _FakeVol:
        def __init__(self, files: dict[str, bytes]) -> None:
            self.files = files

        def read_file(self, path: str) -> list[bytes]:
            return [self.files[path]]

        def listdir(self, prefix: str) -> list[_Entry]:
            return [_Entry(k) for k in self.files if k.startswith(prefix + "/")]

    rec = _FakeVol({"run0/rec_latin.onnx": good_onnx, "run0/meta.json": good_meta})
    lilt = _FakeVol({"m1/config.json": b"{}"})
    mod._download_artifacts(rec, lilt, "run0", "m1", tmp_path / "ok")
    assert (tmp_path / "ok" / "ocria-nano-rec" / "rec_latin.onnx").read_bytes() == good_onnx
    assert (tmp_path / "ok" / "lilt" / "config.json").read_bytes() == b"{}"

    # Corrupt transfer must raise and must NOT clobber an existing verified file.
    bad_rec = _FakeVol({"run0/rec_latin.onnx": b"truncated", "run0/meta.json": bad_meta})
    with pytest.raises(ValueError, match="SHA-256"):
        mod._download_artifacts(bad_rec, lilt, "run0", "m1", tmp_path / "ok")
    assert (tmp_path / "ok" / "ocria-nano-rec" / "rec_latin.onnx").read_bytes() == good_onnx


def test_lilt_run_id_includes_patience_and_complete_check_requires_all_artifacts(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
) -> None:
    mod = _load_retrain_module(monkeypatch)
    id_p3 = mod._lilt_run_id("tag", "abc123", seed=7, epochs=10, variants=2, synth_variants=0,
                             real_weight=4, batch_size=4, accumulation_steps=2, patience=3)
    id_p4 = mod._lilt_run_id("tag", "abc123", seed=7, epochs=10, variants=2, synth_variants=0,
                             real_weight=4, batch_size=4, accumulation_steps=2, patience=4)
    assert id_p3 != id_p4

    # Partial checkpoint (preempted after metrics.json, before validation_predictions.json) is NOT complete.
    dest = tmp_path / "run"
    dest.mkdir()
    (dest / "model.safetensors").write_bytes(b"w")
    (dest / "metrics.json").write_text("{}", encoding="utf-8")
    assert mod._is_lilt_run_complete(dest, has_val_synth=True) is False
    for name in ("training_log.json", "training_manifest.json", "validation_predictions.json"):
        (dest / name).write_text("{}", encoding="utf-8")
    assert mod._is_lilt_run_complete(dest, has_val_synth=True) is False
    assert mod._is_lilt_run_complete(dest, has_val_synth=False) is True
    (dest / "val_synth_predictions.json").write_text("{}", encoding="utf-8")
    assert mod._is_lilt_run_complete(dest, has_val_synth=True) is True


def test_crop_shard_roundtrips_as_zip_without_pickle(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    mod = _load_retrain_module(monkeypatch)
    rows = [("s1/001", b"\x89PNG\r\n\x1a\n1", "BPI Mutui"), ("s1/002", b"\x89PNG\r\n\x1a\n2", "168.000")]
    shard_path = tmp_path / "shard-000.zip"
    mod._write_crop_shard(shard_path, rows)
    assert zipfile.is_zipfile(shard_path)
    assert mod._read_crop_shard(shard_path) == rows


def test_eval_real_test_refuses_implicit_lilt_dir_for_non_default_rec_run(monkeypatch: pytest.MonkeyPatch) -> None:
    mod = _load_retrain_module(monkeypatch)
    with pytest.raises(ValueError, match="--lilt-dir"):
        mod._resolve_eval_real_test_models(rec_run="i-x1.5-w1-s0", lilt_dir="", realonly_lilt_dir="")


LOT_BUCKETS = ("<1400", "1400-1999", "2000-2799", "2800-3499", ">=3500")


@pytest.mark.parametrize("lot_name, practices", [("CONTROL_LOT", "VAL_SYNTH_PRACTICES"),
                                                 ("TEST_LOT", "TEST_SYNTH_PRACTICES")])
def test_each_random_lot_draws_its_quota_of_sizes_per_width_and_proportion(
    monkeypatch: pytest.MonkeyPatch, lot_name: str, practices: str,
) -> None:
    from tools import window_shape_corpus as shapes

    mod = _load_retrain_module(monkeypatch)
    sizes = shapes.lot_viewports(list(getattr(mod, practices)), getattr(shapes, lot_name).salt)

    every = [(practice, size) for practice, found in sizes.items() for size in found]
    assert len({size for _, size in every}) == len(every) == 90
    for bucket in LOT_BUCKETS:
        inside = [(practice, size) for practice, size in every if shapes.lot_width_bucket(size[0]) == bucket]
        assert len(inside) >= 18 and len({practice for practice, _ in inside}) >= 10, bucket
    for aspect in ("<1.6", "1.6-1.9", ">1.9"):
        assert sum(shapes.aspect_bucket(size) == aspect for _, size in every) >= 25, aspect


def test_the_small_control_lot_draws_its_quota_of_sizes_under_1400_px_per_width_stratum_and_proportion(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from tools import window_shape_corpus as shapes

    mod = _load_retrain_module(monkeypatch)
    lot = shapes.CONTROL_SMALL_LOT
    sizes = shapes.lot_viewports(list(mod.VAL_SYNTH_PRACTICES), lot.salt, lot.widths)

    every = [(practice, size) for practice, found in sizes.items() for size in found]
    assert len({size for _, size in every}) == len(every) == 45
    assert all(size[0] < 1400 for _, size in every)
    for name, (low, high) in lot.widths.items():
        inside = [practice for practice, (width, _) in every if low <= width <= high]
        assert len(inside) >= 20 and len(set(inside)) == 15, name
    for aspect in ("<1.6", "1.6-1.9", ">1.9"):
        assert sum(shapes.aspect_bucket(size) == aspect for _, size in every) >= 10, aspect


@pytest.mark.parametrize("stage, lot_name, smoke", [
    ("lot-control-smoke", "CONTROL_LOT", True), ("lot-control-capture", "CONTROL_LOT", False),
    ("lot-test-capture", "TEST_LOT", False), ("lot-control-small-smoke", "CONTROL_SMALL_LOT", True),
    ("lot-control-small-capture", "CONTROL_SMALL_LOT", False)])
def test_each_lot_stage_names_its_lot_and_whether_it_is_a_smoke(
    monkeypatch: pytest.MonkeyPatch, stage: str, lot_name: str, smoke: bool,
) -> None:
    from tools import window_shape_corpus as shapes

    mod = _load_retrain_module(monkeypatch)

    assert mod._lot_stage(stage) == (getattr(shapes, lot_name), smoke)


def test_the_small_control_lot_captures_control_practices_only(monkeypatch: pytest.MonkeyPatch) -> None:
    from tools.window_shape_corpus import CONTROL_SMALL_LOT

    mod = _load_retrain_module(monkeypatch)

    assert set(mod.LOT_PRACTICES[CONTROL_SMALL_LOT.role]) == set(mod.VAL_SYNTH_PRACTICES)


def _tooltip_screen(kind: str, fields: list[str]) -> dict[str, Any]:
    """One Gestione Fidi tooltip shot of the control column, with the fields its DOM truth fills."""
    return {"shape": "control", "practice": "sim-014", "kind": kind, "scroll": "top", "sha256": kind,
            "width": 1912, "height": 1012, "screen": f"control/sim-014/{kind}",
            "rows": [{"field": field, "outcome": "TRASCRITTO"} for field in fields]}


def _content_issues(monkeypatch: pytest.MonkeyPatch, screens: list[dict[str, Any]]) -> list[str]:
    from tools.window_shape_corpus import CONTROL_LOT

    mod = _load_retrain_module(monkeypatch)
    return mod._shape_issues(screens, [], {"sim-014": "controllo"}, CONTROL_LOT.marker)["content_labels"]


def test_a_view_seven_whose_tooltip_names_the_mortgage_is_a_content_issue(monkeypatch: pytest.MonkeyPatch) -> None:
    shot = _tooltip_screen("fidi-tip-7", ["importo_euro", "tooltip_descrizione_ipoteca"])

    issues = _content_issues(monkeypatch, [shot])

    assert len(issues) == 1 and "control/sim-014/fidi-tip-7" in issues[0]


def test_a_guarantee_view_whose_tooltip_fills_no_field_is_a_content_issue(monkeypatch: pytest.MonkeyPatch) -> None:
    issues = _content_issues(monkeypatch, [_tooltip_screen("fidi-tip-8", ["importo_euro"])])

    assert len(issues) == 1 and "control/sim-014/fidi-tip-8" in issues[0]


def test_guarantee_views_that_match_their_tooltip_text_raise_no_content_issue(monkeypatch: pytest.MonkeyPatch) -> None:
    issues = _content_issues(monkeypatch, [_tooltip_screen("fidi-tip-7", ["tooltip_descrizione_consap_dr_bis"]),
                                           _tooltip_screen("fidi-tip-8", ["tooltip_descrizione_ipoteca"])])

    assert issues == []


def test_a_content_issue_keeps_the_capture_unpublished(monkeypatch: pytest.MonkeyPatch) -> None:
    mod = _load_retrain_module(monkeypatch)

    assert not mod._publishable({"sizes": [], "states": [], "label_conflicts": [], "content_labels": ["view 7"]})
    assert mod._publishable({"sizes": [], "states": [], "label_conflicts": [], "content_labels": []})


def test_captures_a_lot_at_the_control_column_and_each_planned_size_with_its_home_page(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from tools.window_shape_corpus import CONTROL_LOT, lot_viewports

    mod = _load_retrain_module(monkeypatch)
    roles = dict.fromkeys(["sim-013", "sim-014", "tip-05"], "controllo")

    jobs = mod._shape_jobs("/recvol/lot", roles, 2, CONTROL_LOT.marker)

    planned = [(f"random-{w}x{h}", 0, (practice,), True)
               for practice, found in lot_viewports(sorted(roles), CONTROL_LOT.salt).items() for w, h in found]
    assert sorted((shape, index, tuple(practices), home) for _, shape, index, practices, home, _ in jobs) == sorted(
        [("control", 0, ("sim-013", "sim-014"), True), ("control", 1, ("tip-05",), False), *planned])


def test_a_sealed_lot_shows_its_structure_and_no_value_outcome_or_field(monkeypatch: pytest.MonkeyPatch) -> None:
    from tools.window_shape_corpus import CONTROL_LOT, TEST_LOT

    mod = _load_retrain_module(monkeypatch)
    summary = {"root": "/recvol/lot", "published": True, "screens": 3, "by_shape": {"control": 3},
               "views_by_practice": {"sim-004": {"fidi-base": 1}}, "issues": {"states": []}, "values": 40,
               "by_outcome": {"TRASCRITTO": 30}, "clipped_fields": {"control": {"ndg": 1}},
               "dropped": [{"selector": "#tip", "box": [1, 2, 3, 4]}]}

    shown = mod._lot_summary(summary, TEST_LOT)

    assert {"values", "by_outcome", "clipped_fields", "dropped"}.isdisjoint(shown)
    assert (shown["published"], shown["views_by_practice"]) == (True, {"sim-004": {"fidi-base": 1}})
    assert mod._lot_summary(summary, CONTROL_LOT) == summary


def test_captures_the_shape_set_at_every_named_shape_and_each_practice_random_size(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from tools.window_shape_corpus import SHAPES, SHAPES_MARKER, random_shapes

    mod = _load_retrain_module(monkeypatch)
    roles = {"sim-013": "controllo", "sim-004": "test"}

    jobs = mod._shape_jobs("/recvol/set", roles, 10, SHAPES_MARKER)

    assert sorted((shape, tuple(practices)) for _, shape, _, practices, _, _ in jobs) == sorted(
        [*((shape, ("sim-004", "sim-013")) for shape in SHAPES),
         *((shape, tuple(practices)) for shape, practices in random_shapes(sorted(roles)).items())])
    assert all(home for *_, home, _ in jobs)
