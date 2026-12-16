"""Reading a whole screen from its DINOv3 tokens (tools/train_screen_head.py), with made-up tokens."""

import numpy as np
import pytest

from screen_head import Classifier, ScreenHead
from tools.screen_head_corpus import APPLICATION, CLASSES, PAGE_KEY
from tools.train_screen_head import (
    ClassHead, answer_of, choose, identity_of, load_head, overlap, patch_head, save_head, score, tune_threshold,
)

GEOMETRY = {"backbone": "test", "width": 512}
GRID = (10, 20)


def _head(min_share: float = 0.1) -> ScreenHead:
    """A head over six-dimensional tokens that reads the class a token names."""
    size = len(CLASSES)
    layer = (10 * np.eye(size, dtype=np.float32), np.zeros(size, np.float32))
    return patch_head(Classifier(np.zeros(size, np.float32), 1.0, (layer,)), min_share)


def _screen(label: str | None, rows: slice = slice(2, 8), columns: slice = slice(4, 16)) -> np.ndarray:
    """Tokens of an extraneous screen with a window of `label` patches in it."""
    classes = np.zeros(GRID, dtype=int)
    if label is not None:
        classes[rows, columns] = CLASSES.index(label)
    return np.eye(len(CLASSES), dtype=np.float32)[classes.reshape(-1)]


def test_a_family_of_pages_is_named_by_the_page_the_desktop_ships():
    answer = answer_of(_head(), _screen("gestione_fidi"), GRID)
    assert answer.identity == (APPLICATION, "screen 5")


def test_every_family_is_named_by_a_page_of_the_desktop_catalogue():
    assert sorted(PAGE_KEY.values()) == ["screen 1", "screen 4", "screen 5", "screen 9"]


def test_the_patch_answer_carries_the_share_and_the_box():
    answer = answer_of(_head(), _screen("elenco_soggetti"), GRID)
    assert answer.score == pytest.approx(0.36) and answer.box == pytest.approx((0.2, 0.2, 0.8, 0.8))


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


def test_a_pef_screen_outside_the_catalogue_names_no_page():
    assert identity_of("pef_altra") == (APPLICATION, None)


def test_overlap_of_a_rectangle_with_its_half():
    assert overlap((0.0, 0.0, 1.0, 1.0), (0.0, 0.0, 0.5, 1.0)) == pytest.approx(0.5)
    assert overlap((0.0, 0.0, 0.4, 0.4), (0.5, 0.5, 1.0, 1.0)) == 0.0


def test_saved_patch_head_answers_as_before(tmp_path):
    save_head(tmp_path / "head.json", _head(0.25), GEOMETRY, {})
    head = load_head(tmp_path / "head.json", GEOMETRY)
    assert isinstance(head, ScreenHead) and head.min_share == 0.25
    assert answer_of(head, _screen("elenco_pratiche"), GRID).identity == (APPLICATION, "screen 1")


def test_class_token_names_the_page_only_when_sure_enough(tmp_path):
    token = np.zeros(len(CLASSES), np.float32)
    token[CLASSES.index("note_da_richiesta")] = 1.0
    sure = ClassHead(_head().classifier, 0.9)
    assert sure.decide(token).identity == (APPLICATION, "screen 9")
    assert sure.decide(token * 0.05).identity == (None, None)
    save_head(tmp_path / "head.json", sure, GEOMETRY, {})
    assert load_head(tmp_path / "head.json", GEOMETRY).decide(token).identity == (APPLICATION, "screen 9")


@pytest.mark.parametrize("head", [_head(), ClassHead(_head().classifier, 0.9)], ids=["patch", "class"])
def test_head_of_another_geometry_is_refused(tmp_path, head):
    save_head(tmp_path / "head.json", head, GEOMETRY, {})
    with pytest.raises(ValueError):
        load_head(tmp_path / "head.json", {**GEOMETRY, "width": 448})


@pytest.mark.parametrize("head", [_head(), ClassHead(_head().classifier, 0.9)], ids=["patch", "class"])
def test_damaged_head_is_refused(tmp_path, head):
    save_head(tmp_path / "head.json", head, GEOMETRY, {})
    text = (tmp_path / "head.json").read_text(encoding="utf-8")
    (tmp_path / "head.json").write_text(text.replace('"shape": [6, 6]', '"shape": [6, 5]'), encoding="utf-8")
    with pytest.raises(ValueError):
        load_head(tmp_path / "head.json", GEOMETRY)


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
