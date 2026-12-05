"""The window-shape set reader: what it refuses, and what it hands the router and extraction measurements."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tools import window_shape_corpus as corpus
from tools.content_labels import DROPPED, Relabel, write_labels
from tools.window_shape_corpus import (
    CONTROL_LOT, CONTROL_SMALL_LOT, HOME_KIND, RANDOM, RANDOM_ASPECTS, RANDOM_HEIGHTS, SHAPES_MARKER,
    SHAPES_TRAIN_MARKER, TEST_LOT,
    aspect_bucket, contract_shapes, expected_shapes, lot_viewports, lot_width_bucket, read_shape_corpus,
    read_shape_values, screen_file, shape_examples, shape_family, shape_spec,
)

SCREEN_HEADER = "Schermata;Forma;Famiglia;Pratica;Vista;Scorrimento;File;SHA256;Larghezza;Altezza"
STATES = (("elenco-01", "elenco-base"), ("elenco-02", "elenco-esteso"), ("gestione-fidi-01", "fidi-base"))


def _row(shape: str, practice: str, stem: str, kind: str, sha: str = "", size: tuple[int, int] | None = None,
         scroll: str = "top") -> str:
    width, height = size or shape_spec(shape).pixels
    file = screen_file(shape, practice, stem)
    return (f"{file.removesuffix('.png')};{shape};{shape_family(shape)};{practice};{kind};{scroll};{file};"
            f"{sha or file};{width};{height}")


def _rows(roles: dict[str, str], home_at_named_shapes: bool = True,
          marker: dict[str, object] = SHAPES_MARKER) -> list[str]:
    """Every shape the contract expects: its Home page and each of its practices' states, each image distinct."""
    rows = []
    for shape, practices in contract_shapes(marker, list(roles)).items():
        if home_at_named_shapes or shape_family(shape) == RANDOM:
            rows.append(_row(shape, "", "home", HOME_KIND))
        rows += [_row(shape, practice, stem, kind) for practice in sorted(practices) for stem, kind in STATES]
    return rows


def _write(root: Path, rows: list[str], roles: dict[str, str], marker: dict[str, object] = SHAPES_MARKER) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    (root / "corpus.json").write_text(json.dumps(marker), encoding="utf-8")
    (root / "pratiche.csv").write_text(
        "Pratica;Ruolo\n" + "".join(f"{p};{r}\n" for p, r in sorted(roles.items())), encoding="utf-8")
    (root / "schermate.csv").write_text("\n".join([SCREEN_HEADER, *rows]) + "\n", encoding="utf-8")
    return root


def _corpus(tmp_path: Path, roles: dict[str, str] | None = None) -> Path:
    roles = roles or {"sim-013": "controllo"}
    return _write(tmp_path / "set", _rows(roles), roles)


def test_reads_every_screen_of_a_set_that_follows_the_contract(tmp_path: Path) -> None:
    screens = read_shape_corpus(_corpus(tmp_path))

    shapes = expected_shapes(["sim-013"])
    assert len(screens) == len(shapes) * (1 + len(STATES))
    assert {s.shape for s in screens} == set(shapes)


def test_refuses_a_set_without_its_window_shape_marker(tmp_path: Path) -> None:
    roles = {"sim-013": "controllo"}
    root = _write(tmp_path / "set", _rows(roles), roles, marker={**SHAPES_MARKER, "version": 1})

    with pytest.raises(ValueError, match="provenance"):
        read_shape_corpus(root)


def test_refuses_a_shape_outside_the_contract(tmp_path: Path) -> None:
    roles = {"sim-013": "controllo"}
    rows = _rows(roles)
    rows[0] = rows[0].replace("control", "max-9999x9999")

    with pytest.raises(ValueError, match="Unknown window shape"):
        read_shape_corpus(_write(tmp_path / "set", rows, roles))


def test_refuses_a_screenshot_whose_size_is_not_its_shape(tmp_path: Path) -> None:
    roles = {"sim-013": "controllo"}
    rows = [row for row in _rows(roles) if not row.startswith("zoom-90/sim-013/elenco-01;")]
    rows.append(_row("zoom-90", "sim-013", "elenco-01", "elenco-base", size=(2133, 1050)))

    with pytest.raises(ValueError, match="Unexpected window shape"):
        read_shape_corpus(_write(tmp_path / "set", rows, roles))


def test_refuses_a_practice_missing_at_one_shape(tmp_path: Path) -> None:
    roles = {"sim-013": "controllo", "sim-004": "test"}
    rows = [row for row in _rows(roles) if not row.startswith("dpi-125/sim-004/")]

    with pytest.raises(ValueError, match="differ from the contract"):
        read_shape_corpus(_write(tmp_path / "set", rows, roles))


def test_refuses_a_random_size_the_practice_seed_did_not_draw(tmp_path: Path) -> None:
    roles = {"sim-013": "controllo"}
    drawn = next(shape for shape in expected_shapes(["sim-013"]) if shape.startswith("random-"))
    rows = [row.replace(drawn, "random-1500x900").replace(";".join(map(str, shape_spec(drawn).pixels)), "1500;900")
            for row in _rows(roles)]

    with pytest.raises(ValueError, match="differ from the contract"):
        read_shape_corpus(_write(tmp_path / "set", rows, roles))


def test_refuses_a_duplicate_screen(tmp_path: Path) -> None:
    roles = {"sim-013": "controllo"}
    rows = _rows(roles)
    rows.append(rows[1])

    with pytest.raises(ValueError, match="duplicate screen"):
        read_shape_corpus(_write(tmp_path / "set", rows, roles))


def test_keeps_the_home_page_out_of_the_router_examples(tmp_path: Path) -> None:
    screens = read_shape_corpus(_corpus(tmp_path))

    assert [s.label for s in screens if s.shape == "control" and s.kind == HOME_KIND] == ["altro-bper"]
    assert all(row.group for row in shape_examples(screens, "control"))
    assert len(shape_examples(screens, "control")) == len(STATES)


def test_maps_control_practices_to_calibration_and_test_practices_to_test(tmp_path: Path) -> None:
    screens = read_shape_corpus(_corpus(tmp_path, {"sim-013": "controllo", "sim-004": "test"}))

    assert {(row.group, row.split) for row in shape_examples(screens, "control")} == {
        ("sim-013", "calibration"), ("sim-004", "test")}


def test_scores_an_elenco_pair_captured_as_one_image_once_as_view_one(tmp_path: Path) -> None:
    roles = {"sim-013": "controllo"}
    rows = [row for row in _rows(roles) if not row.startswith("max-3840x2160/sim-013/elenco-0")]
    rows += [_row("max-3840x2160", "sim-013", "elenco-01", "elenco-base", sha="whole-table"),
             _row("max-3840x2160", "sim-013", "elenco-02", "elenco-esteso", sha="whole-table")]

    screens = read_shape_corpus(_write(tmp_path / "set", rows, roles))

    elenco = [(s.kind, s.label) for s in screens if s.shape == "max-3840x2160" and s.kind.startswith("elenco")]
    assert elenco == [("elenco-base", "1")]
    assert sorted(s.label for s in screens if s.shape == "control" and s.kind.startswith("elenco")) == ["1", "2"]


def _write_values(root: Path, rows: list[str]) -> None:
    (root / "valori.csv").write_text(
        "\n".join(["Schermata;Campo;Chiave;Valore;Esito", *rows]) + "\n", encoding="utf-8")


def test_reads_the_dom_truth_of_each_practice_screenshot(tmp_path: Path) -> None:
    root = _corpus(tmp_path)
    _write_values(root, ["control/sim-013/elenco-01;NDG;ndg;12345;TRASCRITTO",
                         "control/sim-013/elenco-01;Evidenze;evidenze;;VUOTO"])

    assert read_shape_values(root) == {"control/sim-013/elenco-01": [
        {"field": "ndg", "value": "12345", "outcome": "TRASCRITTO"},
        {"field": "evidenze", "value": "", "outcome": "VUOTO"}]}


def test_refuses_a_truth_row_whose_outcome_disagrees_with_its_value(tmp_path: Path) -> None:
    root = _corpus(tmp_path)
    _write_values(root, ["control/sim-013/elenco-01;NDG;ndg;;TRASCRITTO"])

    with pytest.raises(ValueError, match="disagrees"):
        read_shape_values(root)


def test_reads_no_truth_for_the_duplicate_of_an_elenco_pair(tmp_path: Path) -> None:
    roles = {"sim-013": "controllo"}
    rows = [row for row in _rows(roles) if not row.startswith("max-3840x2160/sim-013/elenco-0")]
    rows += [_row("max-3840x2160", "sim-013", "elenco-01", "elenco-base", sha="whole-table"),
             _row("max-3840x2160", "sim-013", "elenco-02", "elenco-esteso", sha="whole-table")]
    root = _write(tmp_path / "set", rows, roles)
    _write_values(root, ["max-3840x2160/sim-013/elenco-01;NDG;ndg;12345;TRASCRITTO",
                         "max-3840x2160/sim-013/elenco-02;NDG;ndg;12345;TRASCRITTO"])

    assert list(read_shape_values(root)) == ["max-3840x2160/sim-013/elenco-01"]


def test_reads_the_states_a_window_could_not_show(tmp_path: Path) -> None:
    root = _corpus(tmp_path)
    (root / "escluse.csv").write_text(
        "Forma;Pratica;Vista;Scorrimento;Selettore;Riquadro\n"
        'random-1954x926;sim-013;fidi-tip-7;top;#pd-tip;{"top":900}\n', encoding="utf-8")

    assert corpus.read_shape_dropped(root) == [
        {"shape": "random-1954x926", "practice": "sim-013", "kind": "fidi-tip-7", "scroll": "top"}]


def _training_set(tmp_path: Path, roles: dict[str, str]) -> Path:
    """A training set: Home only at its random sizes, and one state also captured scrolled to the bottom."""
    rows = _rows(roles, home_at_named_shapes=False)
    rows.append(_row("max-1366x768", "gen-001", "gestione-fidi-02", "fidi-base", scroll="bottom"))
    return _write(tmp_path / "train", rows, roles, marker=SHAPES_TRAIN_MARKER)


def test_reads_a_training_set_under_its_own_marker_as_training_examples(tmp_path: Path) -> None:
    screens = read_shape_corpus(_training_set(tmp_path, {"gen-001": "addestramento"}))

    assert {row.split for row in shape_examples(screens, "max-1366x768")} == {"train"}
    assert [(s.kind, s.scroll) for s in screens if s.shape == "max-1366x768" and s.scroll == "bottom"] == [
        ("fidi-base", "bottom")]
    assert all(shape_family(s.shape) == RANDOM for s in screens if s.kind == HOME_KIND)


def _no_tooltip_set(tmp_path: Path) -> Path:
    """A training set whose bottom Fidi tooltip shot is, byte for byte, the bottom Fidi base shot: no tooltip shows."""
    roles = {"gen-001": "addestramento"}
    rows = [*_rows(roles, home_at_named_shapes=False),
            _row("max-1366x768", "gen-001", "gestione-fidi-02", "fidi-base", sha="no-tooltip", scroll="bottom"),
            _row("max-1366x768", "gen-001", "gestione-fidi-08", "fidi-tip-8", sha="no-tooltip", scroll="bottom")]
    return _write(tmp_path / "train", rows, roles, marker=SHAPES_TRAIN_MARKER)


def test_scores_a_tooltip_shot_that_shows_no_tooltip_once_as_its_base_page(tmp_path: Path) -> None:
    screens = read_shape_corpus(_no_tooltip_set(tmp_path))

    assert [(s.kind, s.label) for s in screens if s.shape == "max-1366x768" and s.scroll == "bottom"] == [
        ("fidi-base", "5")]


def test_reads_no_truth_for_a_tooltip_shot_that_shows_no_tooltip(tmp_path: Path) -> None:
    root = _no_tooltip_set(tmp_path)
    _write_values(root, ["max-1366x768/gen-001/gestione-fidi-02;Importo;importo_euro;100,00;TRASCRITTO",
                         "max-1366x768/gen-001/gestione-fidi-08;Ipoteca;tooltip_descrizione_ipoteca;Ipoteca;TRASCRITTO"])

    assert list(read_shape_values(root)) == ["max-1366x768/gen-001/gestione-fidi-02"]


def test_reports_a_tooltip_shot_that_shows_no_tooltip_as_a_state_the_window_could_not_show(tmp_path: Path) -> None:
    root = _no_tooltip_set(tmp_path)
    (root / "escluse.csv").write_text("Forma;Pratica;Vista;Scorrimento;Selettore;Riquadro\n", encoding="utf-8")

    assert corpus.read_shape_dropped(root) == [
        {"shape": "max-1366x768", "practice": "gen-001", "kind": "fidi-tip-8", "scroll": "bottom"}]


def test_refuses_a_training_set_that_holds_a_control_practice(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="practice role"):
        read_shape_corpus(_training_set(tmp_path, {"gen-001": "addestramento", "sim-013": "controllo"}))


def test_refuses_a_test_set_that_holds_a_training_practice(tmp_path: Path) -> None:
    roles = {"sim-013": "controllo", "gen-001": "addestramento"}

    with pytest.raises(ValueError, match="practice role"):
        read_shape_corpus(_write(tmp_path / "set", _rows(roles), roles))


def test_refuses_a_bottom_scrolled_screen_in_the_test_set(tmp_path: Path) -> None:
    roles = {"sim-013": "controllo"}
    rows = [*_rows(roles), _row("max-1366x768", "sim-013", "gestione-fidi-02", "fidi-base", scroll="bottom")]

    with pytest.raises(ValueError, match="scroll"):
        read_shape_corpus(_write(tmp_path / "set", rows, roles))


def _row_labelled_set(tmp_path: Path) -> Path:
    """A test set captured before the 7/8 fix: one Fidi tooltip under each guarantee row, labelled by its row."""
    roles = {"sim-013": "controllo"}
    rows = [*_rows(roles), _row("control", "sim-013", "gestione-fidi-07", "fidi-tip-7"),
            _row("control", "sim-013", "gestione-fidi-08", "fidi-tip-8")]
    return _write(tmp_path / "set", rows, roles)


ROW_SEVEN = "control/sim-013/gestione-fidi-07.png"
ROW_EIGHT = "control/sim-013/gestione-fidi-08.png"


def _labels(tmp_path: Path, frames: list[Relabel], marker: dict[str, object] = SHAPES_MARKER) -> Path:
    path = tmp_path / "labels.json"
    write_labels(path, marker, frames)
    return path


def test_reads_a_row_seven_frame_that_shows_the_mortgage_as_view_eight(tmp_path: Path) -> None:
    root = _row_labelled_set(tmp_path)
    labels = _labels(tmp_path, [Relabel(ROW_SEVEN, ROW_SEVEN, "7", "8"), Relabel(ROW_EIGHT, ROW_EIGHT, "8", "8")])

    screens = read_shape_corpus(root, labels)

    assert [(s.kind, s.label) for s in screens if s.file in (ROW_SEVEN, ROW_EIGHT)] == [
        ("fidi-tip-7", "8"), ("fidi-tip-8", "8")]


def test_leaves_out_a_guarantee_tooltip_that_fills_no_field(tmp_path: Path) -> None:
    root = _row_labelled_set(tmp_path)
    labels = _labels(tmp_path, [Relabel(ROW_SEVEN, ROW_SEVEN, "7", "7"), Relabel(ROW_EIGHT, ROW_EIGHT, "8", DROPPED)])

    screens = read_shape_corpus(root, labels)

    assert [s.file for s in screens if s.kind.startswith("fidi-tip")] == [ROW_SEVEN]


def test_refuses_content_labels_that_miss_a_row_labelled_frame(tmp_path: Path) -> None:
    root = _row_labelled_set(tmp_path)

    with pytest.raises(ValueError, match="content label"):
        read_shape_corpus(root, _labels(tmp_path, [Relabel(ROW_SEVEN, ROW_SEVEN, "7", "8")]))


def test_refuses_a_content_label_written_for_another_image(tmp_path: Path) -> None:
    root = _row_labelled_set(tmp_path)
    labels = _labels(tmp_path, [Relabel(ROW_SEVEN, "another-image", "7", "8"), Relabel(ROW_EIGHT, ROW_EIGHT, "8", "8")])

    with pytest.raises(ValueError, match="image"):
        read_shape_corpus(root, labels)


def test_refuses_the_content_labels_of_another_set(tmp_path: Path) -> None:
    root = _row_labelled_set(tmp_path)
    labels = _labels(tmp_path, [Relabel(ROW_SEVEN, ROW_SEVEN, "7", "8"), Relabel(ROW_EIGHT, ROW_EIGHT, "8", "8")],
                     marker=SHAPES_TRAIN_MARKER)

    with pytest.raises(ValueError, match="corpus"):
        read_shape_corpus(root, labels)


LOT_KEYS = [f"lot-{index:02d}" for index in range(1, 16)]  # the plan reads keys only as seeds


@pytest.mark.parametrize("count", [2, 3, 15])
def test_plans_six_distinct_window_sizes_for_each_practice_of_a_lot(count: int) -> None:
    sizes = lot_viewports(LOT_KEYS[:count], CONTROL_LOT.salt)

    assert sorted(sizes) == sorted(LOT_KEYS[:count])
    every = [size for found in sizes.values() for size in found]
    assert all(len(found) == 6 for found in sizes.values())
    assert len(set(every)) == len(every)
    assert all(RANDOM_HEIGHTS[0] <= h <= RANDOM_HEIGHTS[1] and RANDOM_ASPECTS[0] <= w / h <= RANDOM_ASPECTS[1]
               for w, h in every)


@pytest.mark.parametrize("count", [2, 3, 15])
def test_plans_a_size_in_every_width_stratum_for_each_practice(count: int) -> None:
    sizes = lot_viewports(LOT_KEYS[:count], CONTROL_LOT.salt)

    strata = {"<1400", "1400-1999", "2000-2799", "2800-3499", ">=3500"}
    assert all({lot_width_bucket(w) for w, _ in found} == strata for found in sizes.values())


def test_plans_every_proportion_a_window_of_the_stratum_can_have() -> None:
    sizes = [size for found in lot_viewports(LOT_KEYS, CONTROL_LOT.salt).values() for size in found]

    assert {aspect_bucket(size) for size in sizes if lot_width_bucket(size[0]) == "2800-3499"} == {
        "<1.6", "1.6-1.9", ">1.9"}
    assert {aspect_bucket(size) for size in sizes if lot_width_bucket(size[0]) == ">=3500"} == {"1.6-1.9", ">1.9"}


def test_a_lot_with_another_salt_draws_other_sizes() -> None:
    control = {size for found in lot_viewports(LOT_KEYS, CONTROL_LOT.salt).values() for size in found}
    other = {size for found in lot_viewports(LOT_KEYS, TEST_LOT.salt).values() for size in found}

    assert not control & other


def test_cuts_widths_from_3500_into_their_own_bucket() -> None:
    assert [lot_width_bucket(width) for width in (1399, 1400, 2799, 2800, 3499, 3500, 3840)] == [
        "<1400", "1400-1999", "2000-2799", "2800-3499", "2800-3499", ">=3500", ">=3500"]


def _lot(tmp_path: Path, roles: dict[str, str], marker: dict[str, object]) -> Path:
    return _write(tmp_path / "lot", _rows(roles, marker=marker), roles, marker=marker)


def test_reads_a_lot_at_its_planned_sizes_and_the_control_column(tmp_path: Path) -> None:
    roles = {"sim-013": "controllo", "sim-014": "controllo"}

    screens = read_shape_corpus(_lot(tmp_path, roles, CONTROL_LOT.marker))

    planned = {f"random-{w}x{h}" for found in lot_viewports(list(roles), CONTROL_LOT.salt).values() for w, h in found}
    assert {s.shape for s in screens} == {"control", *planned}
    assert {s.shape for s in screens if s.kind == HOME_KIND} == {"control", *planned}


def test_refuses_a_lot_size_its_plan_did_not_draw(tmp_path: Path) -> None:
    roles = {"sim-013": "controllo"}
    drawn = next(shape for shape in contract_shapes(CONTROL_LOT.marker, list(roles)) if shape.startswith("random-"))
    rows = [row.replace(drawn, "random-1500x900").replace(";".join(map(str, shape_spec(drawn).pixels)), "1500;900")
            for row in _rows(roles, marker=CONTROL_LOT.marker)]

    with pytest.raises(ValueError, match="differ from the contract"):
        read_shape_corpus(_write(tmp_path / "lot", rows, roles, marker=CONTROL_LOT.marker))


def test_refuses_a_test_practice_in_the_control_lot(tmp_path: Path) -> None:
    roles = {"sim-013": "controllo", "sim-004": "test"}

    with pytest.raises(ValueError, match="practice role"):
        read_shape_corpus(_lot(tmp_path, roles, CONTROL_LOT.marker))


def test_keeps_the_test_lot_sealed(tmp_path: Path) -> None:
    root = _lot(tmp_path, {"sim-004": "test"}, TEST_LOT.marker)

    with pytest.raises(ValueError, match="sealed"):
        read_shape_corpus(root)


def test_reads_the_test_lot_once_it_is_unsealed(tmp_path: Path) -> None:
    root = _lot(tmp_path, {"sim-004": "test"}, TEST_LOT.marker)

    assert {s.role for s in read_shape_corpus(root, unseal=True) if s.practice} == {"test"}


def _small_lot_sizes(keys: list[str]) -> dict[str, list[tuple[int, int]]]:
    return lot_viewports(keys, CONTROL_SMALL_LOT.salt, CONTROL_SMALL_LOT.widths)


@pytest.fixture(scope="module")
def captured_control_lot() -> dict[str, set[str]]:
    """The random sizes of the captured control lot, by practice. The lot names its own practices: a test does not
    name a pensioner practice (test_bper_synthetic_db)."""
    root = Path(CONTROL_LOT.root)
    if not (root / "corpus.json").is_file():
        pytest.skip("The control lot is mounted by tools/modal_tests.py")
    captured: dict[str, set[str]] = {}
    for screen in read_shape_corpus(root):
        if screen.family == RANDOM and screen.practice:
            captured.setdefault(screen.practice, set()).add(screen.shape)
    return captured


def test_the_control_lot_keeps_the_sizes_it_was_captured_at(captured_control_lot: dict[str, set[str]]) -> None:
    # A change to the plan must not move them, or the captured lot no longer reads.
    planned = lot_viewports(sorted(captured_control_lot), CONTROL_LOT.salt)

    assert {practice: {f"random-{w}x{h}" for w, h in found} for practice, found in planned.items()} == (
        captured_control_lot)


@pytest.mark.parametrize("count", [2, 3, 15])
def test_plans_three_distinct_sizes_under_1400_px_wide_for_each_practice_of_the_small_lot(count: int) -> None:
    sizes = _small_lot_sizes(LOT_KEYS[:count])

    every = [size for found in sizes.values() for size in found]
    assert sorted(sizes) == sorted(LOT_KEYS[:count])
    assert all(len(found) == 3 for found in sizes.values())
    assert len(set(every)) == len(every)
    assert all(1024 <= w < 1400 and RANDOM_HEIGHTS[0] <= h <= RANDOM_HEIGHTS[1]
               and RANDOM_ASPECTS[0] <= w / h <= RANDOM_ASPECTS[1] for w, h in every)


def test_the_small_lot_gives_each_practice_a_size_in_each_of_its_width_strata_and_draws_every_proportion() -> None:
    sizes = _small_lot_sizes(LOT_KEYS)

    def stratum(width: int) -> str:
        return next(name for name, (low, high) in CONTROL_SMALL_LOT.widths.items() if low <= width <= high)

    assert all({stratum(w) for w, _ in found} == set(CONTROL_SMALL_LOT.widths) for found in sizes.values())
    assert {aspect_bucket(size) for found in sizes.values() for size in found} == {"<1.6", "1.6-1.9", ">1.9"}


def test_the_small_lot_draws_none_of_the_control_lot_sizes(captured_control_lot: dict[str, set[str]]) -> None:
    small = {f"random-{w}x{h}" for found in _small_lot_sizes(sorted(captured_control_lot)).values() for w, h in found}
    control = set().union(*captured_control_lot.values())

    assert not small & control


def test_reads_the_small_lot_at_its_planned_sizes_and_the_control_column(tmp_path: Path) -> None:
    roles = {"sim-013": "controllo", "sim-014": "controllo"}

    screens = read_shape_corpus(_lot(tmp_path, roles, CONTROL_SMALL_LOT.marker))

    planned = {f"random-{w}x{h}" for found in _small_lot_sizes(list(roles)).values() for w, h in found}
    assert {s.shape for s in screens} == {"control", *planned}
    assert {s.shape for s in screens if s.kind == HOME_KIND} == {"control", *planned}


def test_refuses_a_test_practice_in_the_small_lot(tmp_path: Path) -> None:
    roles = {"sim-013": "controllo", "sim-004": "test"}

    with pytest.raises(ValueError, match="practice role"):
        read_shape_corpus(_lot(tmp_path, roles, CONTROL_SMALL_LOT.marker))
