"""Safety boundaries for the offline PEF classifier experiment."""
from __future__ import annotations

from pathlib import Path
import sys
from typing import Any

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))


def _sample() -> dict[str, Any]:
    return dict(id="a", split="train", sha256="abc", practice="p", view="p7", image_size=[100, 200],
                words=[{"text": "a"}], labels=["O"], values={}, in_scope=True)


@pytest.mark.parametrize("field,value", [
    ("split", "val"), ("practice", "other"), ("sha256", "new"), ("view", "p5"), ("labels", []),
])
def test_fit_archive_must_agree_with_manifest(field: str, value: Any) -> None:
    from train_pef_lilt_head import check_training
    sample = _sample()
    row = dict(sample, fit=True, duplicate_of=None)
    check_training([row], [sample], {"held-out"})
    with pytest.raises(ValueError):
        check_training([row], [dict(sample, **{field: value})], {"held-out"})


def test_fit_refuses_overlaps_duplicates_and_robustness_rows() -> None:
    from train_pef_lilt_head import check_training
    s = _sample()
    r = dict(s, fit=True, duplicate_of=None)
    for rows, samples, held in [
        ([r], [s], {"p"}), ([r], [s, s], set()), ([dict(r, fit=False)], [s], set()),
        ([dict(r, duplicate_of="other")], [s], set()), ([r, dict(r, id="b")], [s], set()),
    ]:
        with pytest.raises(ValueError):
            check_training(rows, samples, held)


def test_cache_key_covers_words_and_geometry_only() -> None:
    from train_pef_lilt_head import signature
    s = _sample()
    assert signature(s) == signature(dict(s, labels=["ndg"], values={"ndg": "a"}, view="other"))
    assert signature(s) != signature(dict(s, image_size=[101, 200]))
    assert signature(s) != signature(dict(s, words=[{"text": "b"}]))


def test_gains_never_offset_a_lost_field_unsafe_fill_or_new_phase() -> None:
    from train_pef_lilt_head import compare
    old = dict(id="a", shape="large", pair="pair", values={"a": 1, "b": 2, "c": 3},
               status={"a": "correct", "b": "missing", "c": "missing"}, blank_phase_reported=False,
               extra_fields=[], predictions={"a": 1})
    better = dict(old, status=dict.fromkeys(old["values"], "correct"))
    assert compare([old], [better])["safe"]
    for change in [dict(status=dict(better["status"], a="wrong")), dict(blank_phase_reported=True),
                   dict(status=dict(better["status"], b="wrong")), dict(extra_fields=["unverified"])]:
        assert not compare([old], [dict(better, **change)])["safe"]


def test_targeted_fit_keeps_other_logits_and_excludes_ignore_tokens() -> None:
    torch = pytest.importorskip("torch")
    from train_pef_lilt_head import fit_rows
    x = torch.tensor([[-2., 0.], [2., 0.], [0., 500.]])
    labels = torch.tensor([0, 1, -100])
    weight = torch.zeros(3, 2)
    bias = torch.tensor([0., -5., -1.])
    w, b = fit_rows(x, labels, weight, bias, [1])
    assert torch.equal(w[[0, 2]], weight[[0, 2]])
    assert torch.equal(b[[0, 2]], bias[[0, 2]])
    assert w[1, 1] == 0
    assert (x[:2] @ w.T + b).argmax(1).tolist() == [0, 1]
    assert not weight.any() and bias.tolist() == [0., -5., -1.]


def test_forbid_stale_model_or_unbound_features(tmp_path: Path) -> None:
    from train_pef_lilt_head import bind_cache
    bind_cache(tmp_path, {"base": "same"})
    bind_cache(tmp_path, {"base": "same"})
    with pytest.raises(ValueError):
        bind_cache(tmp_path, {"base": "new"})
    other = tmp_path / "unknown"
    other.mkdir()
    (other / "a.npz").touch()
    with pytest.raises(ValueError):
        bind_cache(other, {"base": "same"})


def test_wrong_role_order_or_weights_never_load(tmp_path: Path) -> None:
    torch = pytest.importorskip("torch")
    st = pytest.importorskip("safetensors.torch")
    from train_pef_lilt_head import load_head
    path = tmp_path / "test.safetensors"
    st.save_file({"classifier.weight": torch.ones(2, 1), "classifier.bias": torch.zeros(2)}, path,
                 metadata={"base_sha256": "abc", "roles": '["O", "credit"]'})
    assert load_head(path, "abc", ["O", "credit"])[0].shape == (2, 1)
    with pytest.raises(ValueError):
        load_head(path, "new", ["O", "credit"])
    with pytest.raises(ValueError):
        load_head(path, "abc", ["credit", "O"])


def test_no_candidate_without_a_strict_safe_gain() -> None:
    from train_pef_lilt_head import choose
    unsafe = {"safe": False, "all": {"gained": 12}}
    neutral = {"safe": True, "all": {"gained": 0}}
    safe = {"safe": True, "all": {"gained": 2}}
    assert choose([unsafe, neutral]) is None
    assert choose([unsafe, neutral, safe, safe]) == 2


def test_expected_text_cannot_validate_an_unlinked_client_guarantee() -> None:
    from train_pef_lilt_head import compare
    key = "tooltip_descrizione_consap_dr_bis"
    old = dict(id="a", shape="large", pair="pair", values={key: "457 - CONSAP DR BIS"},
               status={key: "missing"}, blank_phase_reported=False, extra_fields=[], predictions={},
               practice_ok=True, review=[])
    filled = dict(old, status={key: "correct"}, predictions=old["values"])
    assert not compare([old], [filled])["safe"]


def test_client_geometry_uses_the_preprocessed_dimensions_only_for_client(tmp_path: Path) -> None:
    from PIL import Image
    from train_pef_lilt_head import input_size
    row = dict(image_size=[1280, 1025], file="client.png")
    Image.new("RGB", tuple(row["image_size"])).save(tmp_path / row["file"])
    assert input_size("prep", row, tmp_path) == [1600, 1281]
    assert input_size("val", row, tmp_path) == [1280, 1025]


def test_unlabelled_name_fragments_are_not_hard_negatives() -> None:
    torch = pytest.importorskip("torch")
    from train_pef_lilt_head import protect_names
    labels = torch.tensor([0, 0, 1, 2, -100])
    scores = torch.tensor([[0., 10., 0.], [1., 0., 1.], [0., 10., 0.], [0., 10., 0.], [0., 10., 0.]])
    assert protect_names(labels, scores, 1).tolist() == [-100, 0, 1, 2, -100]
    assert labels.tolist() == [0, 0, 1, 2, -100]


def test_rehearsal_uses_only_distinct_eligible_p7_training_practices() -> None:
    from train_pef_lilt_head import rehearsal_rows
    s = _sample()
    row = dict(s, vista="p7", fit=True)
    other = dict(s, view="p6", id="b")
    assert rehearsal_rows([row], [s, other], set()) == [s]
    for items, samples, held in [
        ([row], [dict(s, split="test")], set()), ([row], [s], {"p"}), ([row], [s, s], set()),
        ([dict(row, fit=False)], [s], set()), ([dict(row, sha256="other")], [s], set()),
    ]:
        with pytest.raises(ValueError):
            rehearsal_rows(items, samples, held)


def test_native_winner_is_vetoed_by_any_failed_panel() -> None:
    from train_pef_lilt_head import choose
    unsafe = {"safe": True, "all": {"gained": 12}, "vetoes": ["legacy"]}
    safe = {"safe": True, "all": {"gained": 4}, "vetoes": []}
    assert choose([unsafe, safe]) == 1
