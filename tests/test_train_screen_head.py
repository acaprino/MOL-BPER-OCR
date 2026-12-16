"""Reading a whole screen from its DINOv3 tokens (tools/train_screen_head.py), with made-up tokens."""

import numpy as np
import pytest

from tools.screen_head_corpus import APPLICATION, CLASSES
from tools.train_screen_head import (
    Classifier, ClassHead, ScreenHead, choose, identity_of, overlap, read_head, score, tune_threshold, write_head,
)

GEOMETRY = {"backbone": "test", "width": 512}
GRID = (10, 20)


def _head(min_share: float = 0.1) -> ScreenHead:
    """A head over six-dimensional tokens that reads the class a token names."""
    size = len(CLASSES)
    layer = (10 * np.eye(size, dtype=np.float32), np.zeros(size, np.float32))
    return ScreenHead(Classifier(np.zeros(size, np.float32), 1.0, (layer,)), min_share)


def _screen(label: str | None, rows: slice = slice(2, 8), columns: slice = slice(4, 16)) -> np.ndarray:
    """Tokens of an extraneous screen with a window of `label` patches in it."""
    classes = np.zeros(GRID, dtype=int)
    if label is not None:
        classes[rows, columns] = CLASSES.index(label)
    return np.eye(len(CLASSES), dtype=np.float32)[classes.reshape(-1)]


def test_window_of_a_page_names_the_application_and_the_page():
    answer = _head().decide(_screen("gestione_fidi"), GRID)
    assert answer.identity == (APPLICATION, "gestione_fidi")


def test_page_box_is_the_window_as_fractions_of_the_screen():
    answer = _head().decide(_screen("elenco_soggetti"), GRID)
    assert answer.box == pytest.approx((0.2, 0.2, 0.8, 0.8))


def test_screen_without_the_pef_is_extraneous():
    answer = _head().decide(_screen(None), GRID)
    assert answer.identity == (None, None) and answer.box is None


def test_few_scattered_pef_patches_are_not_a_pef_screen():
    tokens = _screen("gestione_fidi", rows=slice(0, 1), columns=slice(0, 5))  # 5 of 200 patches
    assert _head(min_share=0.1).decide(tokens, GRID).identity == (None, None)


def test_pef_screen_outside_the_catalogue_names_no_page():
    assert _head().decide(_screen("pef_altra"), GRID).identity == (APPLICATION, None)


def test_page_is_the_one_most_pef_patches_name():
    tokens = _screen("note_da_richiesta")
    tokens[:3] = np.eye(len(CLASSES), dtype=np.float32)[CLASSES.index("elenco_pratiche")]
    assert _head().decide(tokens, GRID).identity == (APPLICATION, "note_da_richiesta")


def test_threshold_sits_between_separable_scores():
    assert 0.05 < tune_threshold([0.3, 0.4, 0.9], [0.0, 0.01, 0.05]) < 0.3


def test_threshold_refuses_a_pef_screen_rather_than_accept_an_extraneous_one():
    threshold = tune_threshold([0.2, 0.5, 0.6, 0.7, 0.8], [0.0, 0.1, 0.3])
    assert 0.3 < threshold < 0.5


def test_threshold_needs_two_scores():
    with pytest.raises(ValueError):
        tune_threshold([0.5], [0.5])


def test_score_counts_accepted_extraneous_and_named_pef_screens():
    truths = [(None, None), (None, None), (APPLICATION, "gestione_fidi"), (APPLICATION, "gestione_fidi"),
              (APPLICATION, None)]
    answers = [(None, None), (APPLICATION, None), (APPLICATION, "gestione_fidi"), (APPLICATION, "elenco_pratiche"),
               (None, None)]
    assert score(answers, truths) == {"estranei": 2, "estranei_accettati": 1, "pef": 3, "pef_riconosciute": 2,
                                      "identita_giusta": 1, "pagina_sbagliata": 1}


def test_fewer_accepted_extraneous_screens_win_over_more_named_pages():
    results = {"esempi": {"estranei_accettati": 2, "identita_giusta": 100},
               "patch": {"estranei_accettati": 0, "identita_giusta": 90}}
    assert choose(results) == "patch"


def test_even_candidates_leave_the_simplest():
    same = {"estranei_accettati": 0, "identita_giusta": 90}
    assert choose({"patch": same, "lineare": same, "esempi": same}) == "esempi"
    assert choose({"patch": {**same, "identita_giusta": 91}, "esempi": same}) == "patch"


def test_scaled_screens_have_their_own_column():
    from tools.screen_head_corpus import plan
    from tools.train_screen_head import breakdown

    rows = [row for row in plan({"sim-001": (1, 2, 3, 4, 5, 6, 7, 8, 9)}, {}, per_page=5, scales=(1.0, 1.25))
            if row["practice"]]
    columns = breakdown(rows, [identity_of(row["label"]) for row in rows])
    scaled = sum(row["scale"] == 1.25 for row in rows)
    assert columns["scala 125%"] == f"{scaled}/{scaled}"
    assert columns["scala 100%"] == f"{len(rows) - scaled}/{len(rows) - scaled}"


def test_extraneous_label_names_nothing():
    assert identity_of(CLASSES[0]) == (None, None)


def test_overlap_of_a_rectangle_with_its_half():
    assert overlap((0.0, 0.0, 1.0, 1.0), (0.0, 0.0, 0.5, 1.0)) == pytest.approx(0.5)
    assert overlap((0.0, 0.0, 0.4, 0.4), (0.5, 0.5, 1.0, 1.0)) == 0.0


def test_written_head_answers_as_before(tmp_path):
    write_head(tmp_path / "head.json", _head(0.25), GEOMETRY, {})
    head = read_head(tmp_path / "head.json", GEOMETRY)
    assert head.min_share == 0.25
    assert head.decide(_screen("elenco_pratiche"), GRID).identity == (APPLICATION, "elenco_pratiche")


def test_class_token_names_the_page_only_when_sure_enough(tmp_path):
    token = np.zeros(len(CLASSES), np.float32)
    token[CLASSES.index("note_da_richiesta")] = 1.0
    sure = ClassHead(_head().classifier, 0.9)
    assert sure.decide(token).identity == (APPLICATION, "note_da_richiesta")
    assert sure.decide(token * 0.05).identity == (None, None)
    write_head(tmp_path / "head.json", sure, GEOMETRY, {})
    assert read_head(tmp_path / "head.json", GEOMETRY).decide(token).identity == (APPLICATION, "note_da_richiesta")


def test_head_of_another_geometry_is_refused(tmp_path):
    write_head(tmp_path / "head.json", _head(), GEOMETRY, {})
    with pytest.raises(ValueError):
        read_head(tmp_path / "head.json", {**GEOMETRY, "width": 448})


def test_damaged_head_is_refused(tmp_path):
    write_head(tmp_path / "head.json", _head(), GEOMETRY, {})
    text = (tmp_path / "head.json").read_text(encoding="utf-8")
    (tmp_path / "head.json").write_text(text.replace('"shape": [6, 6]', '"shape": [6, 5]'), encoding="utf-8")
    with pytest.raises(ValueError):
        read_head(tmp_path / "head.json", GEOMETRY)


def test_linear_head_learns_classes_a_line_separates():
    pytest.importorskip("torch")
    from tools.train_screen_head import fit_classifier

    rng = np.random.default_rng(0)
    labels = rng.integers(0, len(CLASSES), 600)
    features = (np.eye(len(CLASSES), 16)[labels] * 4 + rng.normal(0, 0.3, (600, 16))).astype(np.float32)
    linear = fit_classifier(features, labels, epochs=300)  # one step per epoch at this size
    assert (linear.probabilities(features).argmax(axis=1) == labels).mean() > 0.98


def test_hidden_layer_learns_classes_no_line_separates():
    pytest.importorskip("torch")
    from tools.train_screen_head import fit_classifier

    rng = np.random.default_rng(0)
    corners = rng.integers(0, 2, (800, 2))
    labels = corners[:, 0] ^ corners[:, 1]
    features = (corners * 2 - 1 + rng.normal(0, 0.1, (800, 2))).astype(np.float32)
    assert (fit_classifier(features, labels, epochs=300).probabilities(features).argmax(axis=1) == labels).mean() < 0.8
    deep = fit_classifier(features, labels, epochs=300, hidden=16)
    assert (deep.probabilities(features).argmax(axis=1) == labels).mean() > 0.98
