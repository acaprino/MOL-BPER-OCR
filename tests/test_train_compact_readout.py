"""The compact calibration must not consume any test or validation tokens."""
import numpy as np
import pytest

from tools.train_screen_head import Tokens, patch_head, Classifier, IDENTITIES


def _training(split: str) -> tuple:
    count = len(IDENTITIES)
    head = patch_head(Classifier(np.zeros(count), 1., ((10*np.eye(count), np.zeros(count)),)), .1)
    labels = ["elenco_pratiche", "gestione_fidi", "pef_altra"]
    rows = [dict(split=split, label=label) for label in labels]
    classes = np.zeros((3, 10, 10), dtype=int)
    classes[:, 1:6, 2:8] = np.array([1, 3, 5])[:, None, None]
    tokens = Tokens(rows, np.zeros((3, count)), np.eye(count)[classes.ravel()],
                    classes.ravel(), np.arange(4)*100, np.full((3, 2), 10))
    return head, tokens


@pytest.mark.parametrize("split", ["validazione", "controllo", "test"])
def test_compact_training_refuses_another_split(split: str) -> None:
    from tools.train_compact_readout import fit_readout

    with pytest.raises(ValueError, match="addestramento"):
        fit_readout(*_training(split))


def test_train_compact_readout_cannot_fit_without_small_examples() -> None:
    from tools.train_compact_readout import fit_readout

    head, tokens = _training("addestramento")
    tokens.patches[:, :] = np.eye(len(IDENTITIES))[1]
    with pytest.raises(ValueError, match="compact"):
        fit_readout(head, tokens)


def test_saved_experiment_preserves_the_original_patch_weights_and_threshold() -> None:
    from tools.train_compact_readout import BASE, read_head, screen_geometry

    original = read_head(BASE, screen_geometry())
    candidate = read_head(BASE.with_name("screen-head-preserve.json"), screen_geometry())
    assert original.compact is None and candidate.compact is not None
    assert candidate.identities == original.identities
    assert candidate.min_share == original.min_share
    assert candidate.classifier.scale == original.classifier.scale
    np.testing.assert_array_equal(candidate.classifier.centre, original.classifier.centre)
    for first, second in zip(candidate.classifier.layers, original.classifier.layers, strict=True):
        np.testing.assert_array_equal(first[0], second[0])
        np.testing.assert_array_equal(first[1], second[1])
