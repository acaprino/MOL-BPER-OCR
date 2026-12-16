"""The examples of the screen head (tools/screen_head_corpus.py)."""

import numpy as np
import pytest
from PIL import Image

from tools.screen_head_corpus import (
    EXTRANEOUS, SPLITS, capture_name, captures_of, plan, practice_pages, render, scene_of, split_groups,
)

ALL_STEPS = (1, 2, 3, 4, 5, 6, 7, 8, 9)
PRACTICES = {f"sim-{index:03d}": ALL_STEPS for index in range(12)}
SCREENS = {f"programma-{index}": [(f"programma-{index}/{shot}.png", (1920, 1080)) for shot in range(6)]
           for index in range(12)}


def test_forty_six_practices_leave_eleven_to_the_control_and_five_to_validation():
    splits = list(split_groups(f"sim-{index:03d}" for index in range(46)).values())
    assert [splits.count(split) for split in SPLITS] == [30, 5, 11]


def test_practice_stays_in_one_split():
    rows = plan(PRACTICES, SCREENS, per_page=5)
    for practice in PRACTICES:
        assert len({row["split"] for row in rows if row["practice"] == practice}) == 1
    assert {row["split"] for row in rows if row["practice"]} == set(SPLITS)


def test_extraneous_group_stays_in_one_split():
    rows = plan(PRACTICES, SCREENS, per_page=5)
    for group in SCREENS:
        assert len({row["split"] for row in rows if row["group"] == group}) == 1


def test_program_behind_a_window_comes_from_the_same_split():
    rows = plan(PRACTICES, SCREENS, per_page=5)
    split_of_group = {row["group"]: row["split"] for row in rows if row["group"] in SCREENS}
    behind = [row for row in rows if row["behind"]]
    assert behind
    assert all(split_of_group[row["behind"].split("/")[0]] == row["split"] for row in behind)


def test_content_only_group_never_stands_for_a_whole_monitor():
    pages = {"pagine-web": [(f"pagine-web/{index}.png", (1280, 720)) for index in range(5)]}
    rows = plan({}, {**SCREENS, **pages}, content_only=["pagine"])
    layouts = [row["layout"] for row in rows if row["group"] == "pagine-web"]
    assert layouts == ["window"] * 5


def test_picture_that_is_no_monitor_is_left_out():
    rows = plan({}, {"telefono": [("telefono/a.png", (1170, 2532))], **SCREENS})
    assert not [row for row in rows if row["group"] == "telefono"]


def test_every_example_has_its_own_id_and_extraneous_ones_no_page():
    rows = plan(PRACTICES, SCREENS, per_page=5)
    assert len({row["id"] for row in rows}) == len(rows)
    assert all((row["label"] == EXTRANEOUS) == (row["practice"] is None) for row in rows)


def test_practice_is_shown_only_on_steps_it_has():
    pages = practice_pages((1, 4, 5, 6, 8, 9), per_page=10)
    assert {page for page in pages if isinstance(page, int)} <= {1, 4, 5, 6, 8, 9}
    assert {"home", "ricerca"} <= set(pages)


def test_practice_without_a_catalogue_page_is_refused():
    with pytest.raises(ValueError):
        practice_pages((1, 5, 9), per_page=5)


def test_page_is_captured_at_the_size_of_its_window():
    rows = [row for row in plan(PRACTICES, {}, per_page=5) if row["practice"]]
    wanted = {(item["practice"], item["page"], item["width"], item["height"]) for item in captures_of(rows)}
    assert wanted == {(row["practice"], row["page"], *scene_of(row).content_size) for row in rows}


def test_pef_example_shows_its_capture_unscaled_where_it_says(tmp_path):
    row = next(row for row in plan(PRACTICES, {}, per_page=5) if row["practice"])
    scene = scene_of(row)
    capture = Image.effect_noise(scene.content_size, 64).convert("RGB")
    capture.save(tmp_path / capture_name(row["practice"], row["page"], scene.content_size))
    desktop, box = render(row, tmp_path, tmp_path)
    assert box == scene.content
    assert np.array_equal(np.asarray(desktop.crop(box)), np.asarray(capture))


def test_extraneous_window_has_no_page_box(tmp_path):
    (tmp_path / "programma-0").mkdir()
    Image.new("RGB", (1920, 1080), (10, 20, 30)).save(tmp_path / "programma-0" / "0.png")
    rows = plan({}, {"programma-0": [("programma-0/0.png", (1920, 1080))]})
    for row in rows:
        _, box = render(row, tmp_path, tmp_path)
        assert box is None
