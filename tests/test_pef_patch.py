"""Model selection uses validation only. A gain cannot erase a loss on another frame."""

import pytest

from tools.train_pef_patch import ranking, verify_split


def test_a_paired_loss_is_worse_than_more_misses_on_unresolved_pages() -> None:
    lost = dict(regressions=["lost"], required_misses=[], unsafe=[], counts={"total": {"candidate": {}}})
    unresolved = dict(regressions=[], required_misses=[], unsafe=[],
                      counts={"total": {"candidate": {"result_miss": 3}}})
    assert ranking(unresolved) < ranking(lost)


def test_control_row_cannot_replace_a_validation_row_with_same_label() -> None:
    rows = [dict(id="validation", split="validazione"), dict(id="test", split="controllo")]
    with pytest.raises(ValueError, match="validazione"):
        verify_split(rows, [rows[1]], "validazione")


def test_a_stale_feature_cache_cannot_omit_new_training_examples() -> None:
    rows = [dict(id=k, split="addestramento") for k in ("old", "new")]
    with pytest.raises(ValueError, match="addestramento"):
        verify_split(rows, rows[:1], "addestramento")


def test_held_out_examples_are_never_valid_for_model_selection() -> None:
    test = [dict(id="test", split="controllo")]
    with pytest.raises(ValueError, match="controllo"):
        verify_split(test, test, "controllo")
