"""The rule that picks the router head for the single test measurement, and the desktop compositions it reports."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src" / "edge-agent")]

from frame_normalize import CONTENT_RECT, UNCHANGED, WINDOW_RECT, detect_app_rect  # noqa: E402
from tools.shape_candidate import (  # noqa: E402
    DESKTOP_MARGIN, FIDI, NO_LINES, candidate_cells, changed_keys, choice_panel, choose, desktop_recipes,
    desktop_sample, desktop_summary, f2_answer, f2_errors, final_rect,
)
from tools.window_corpus import compose  # noqa: E402
from tools.window_shape_corpus import HOME_KIND, NAMED, RANDOM, ShapeScreen  # noqa: E402

IPOTECA = [{"text": "NDG: 123 - ROSSI MARIO", "box": [10, 10, 400, 30]},
           {"text": "55-IPOTECA DI PRIMO GRADO", "box": [10, 300, 300, 320]}]


def _screen(screen_id: str, label: str | None, shape: str = "control", size: tuple[int, int] = (1912, 1012),
            kind: str = "fidi-base", practice: str = "sim-013") -> ShapeScreen:
    family = NAMED if shape == "control" else RANDOM
    return ShapeScreen(screen_id, shape, family, practice, "controllo" if practice else "", kind, "top", label,
                       f"{screen_id}.png", size, screen_id)


def _panel(accepted: bool, lowest: float, wrong: int = 0, false_accepts: int = 0,
           homes: dict[str, int] | None = None) -> dict[str, Any]:
    return {"accepted": accepted, "min_cell_rate": lowest,
            "overall": {"target_frames": 100, "correct_page": 100 - wrong, "false_accepts": false_accepts,
                        "homes": homes or {"reject": 5}}}


# ============================================================
# The F2 answer
# ============================================================


def test_a_fidi_frame_routed_to_fidi_takes_the_view_its_text_shows() -> None:
    assert f2_answer("6", "8", IPOTECA) == "8"


def test_a_fidi_frame_routed_to_fidi_without_ocr_lines_counts_as_wrong() -> None:
    assert f2_answer("5", "7", None) == NO_LINES
    assert NO_LINES not in FIDI


def test_an_elenco_frame_keeps_the_heads_own_view() -> None:
    assert f2_answer("2", "1", None) == "2"


@pytest.mark.parametrize("page", [None, "9"])
def test_a_fidi_frame_routed_elsewhere_keeps_the_heads_answer(page: str | None) -> None:
    assert f2_answer(page, "6", IPOTECA) == page


def test_a_negative_routed_to_fidi_stays_a_false_accept() -> None:
    assert f2_answer("7", "altro-bper", None) == "7"


# ============================================================
# The error list and the preregistration
# ============================================================


def test_the_error_list_names_a_wrong_view_by_label_and_answer() -> None:
    screens = [_screen("a", "8"), _screen("b", "8")]

    errors = f2_errors(screens, {"a": "8", "b": "7"})

    assert errors["counts"] == {"8->7": 1}
    assert [row["id"] for row in errors["frames"]] == ["b"]


def test_the_error_list_counts_a_refused_target_as_reject() -> None:
    assert f2_errors([_screen("a", "6")], {"a": None})["counts"] == {"6->reject": 1}


def test_the_error_list_counts_an_accepted_home_apart_from_the_negatives() -> None:
    home = _screen("h", "altro-bper", kind=HOME_KIND, practice="")
    note = _screen("n", "altro-bper", kind="note")

    assert f2_errors([home, note], {"h": "3", "n": "9"})["counts"] == {"home->3": 1, "altro-bper->9": 1}


def test_a_refused_negative_is_no_error() -> None:
    home = _screen("h", "altro-bper", kind=HOME_KIND, practice="")

    assert f2_errors([home], {"h": None}) == {"counts": {}, "frames": []}


def test_the_preregistration_names_every_value_that_changed() -> None:
    recorded = {"head": "aa", "rule": "bb", "no_tables": ["9"]}

    assert changed_keys(recorded, {"head": "aa", "rule": "cc", "extra": 1}) == ["extra", "no_tables", "rule"]
    assert changed_keys(recorded, dict(recorded)) == []


# ============================================================
# Panels and cells
# ============================================================


def test_the_choice_panel_leaves_out_the_lots_control_column() -> None:
    v2 = [_screen("a", "5")]
    lot = [_screen("b", "5"), _screen("c", "5", shape="random-1500x900", size=(1500, 900))]
    assert [s.shape for s in choice_panel(v2, lot)] == ["control", "random-1500x900"]


def test_a_lot_screen_never_shares_an_id_with_a_v2_screen() -> None:
    same = "sim-013/random-1500x900/fidi-base"
    v2 = [_screen(same, "5", shape="random-1500x900", size=(1500, 900))]
    lot = [_screen(same, "5", shape="random-1500x900", size=(1500, 900))]
    assert len({s.id for s in choice_panel(v2, lot)}) == 2


@pytest.mark.parametrize(("width", "cell"), [(3600, "random width >=3500"), (3000, "random width 2800-3499")])
def test_random_widths_are_cut_at_3500(width: int, cell: str) -> None:
    screen = _screen("x", "5", shape=f"random-{width}x1800", size=(width, 1800))
    assert cell in candidate_cells([screen])


def test_a_named_shape_is_its_own_cell() -> None:
    assert list(candidate_cells([_screen("x", "5")])) == ["control"]


# ============================================================
# The choice
# ============================================================


def test_a_head_passing_every_cell_beats_one_with_a_failing_cell() -> None:
    assert choose({"frozen": _panel(False, 0.99), "retrained": _panel(True, 0.97)})["chosen"] == "retrained"


def test_the_higher_lowest_cell_wins_between_passing_heads() -> None:
    assert choose({"frozen": _panel(True, 0.98), "retrained": _panel(True, 0.99)})["chosen"] == "retrained"


def test_fewer_errors_break_an_equal_lowest_cell() -> None:
    reports = {"frozen": _panel(True, 0.98, wrong=3), "retrained": _panel(True, 0.98, wrong=1, homes={"reject": 4, "1": 1})}
    assert choose(reports)["chosen"] == "retrained"
    reports["retrained"] = _panel(True, 0.98, wrong=1, false_accepts=3)
    assert choose(reports)["chosen"] == "frozen"


def test_a_tie_keeps_the_frozen_head() -> None:
    assert choose({"frozen": _panel(True, 0.98), "retrained": _panel(True, 0.98)})["chosen"] == "frozen"


def test_the_rule_names_a_head_when_neither_passes() -> None:
    verdict = choose({"frozen": _panel(False, 0.90), "retrained": _panel(False, 0.95)})
    assert verdict["chosen"] == "retrained" and verdict["accepted"] is False


# ============================================================
# Desktop compositions
# ============================================================


def _recipe(case: str, size: tuple[int, int]) -> dict[str, Any] | None:
    return next((r for r in desktop_recipes("k", size, "seed") if r["case"] == case), None)


def test_a_uniform_desktop_shows_the_window_where_the_app_finds_it() -> None:
    recipe = _recipe("uniform", (1500, 900))
    frame = compose(recipe, Image.new("RGB", (1500, 900), (250, 250, 250)))
    assert detect_app_rect(frame) == tuple(recipe["rect"])


def test_a_desktop_with_a_taskbar_leaves_the_window_to_the_locator() -> None:
    recipe = _recipe("taskbar", (1500, 900))
    assert detect_app_rect(compose(recipe, Image.new("RGB", (1500, 900), (250, 250, 250)))) is None


def test_an_os_window_holds_the_page_inside_the_monitor() -> None:
    recipe = _recipe("os-window", (1500, 900))
    left, top, right, bottom = recipe["os_rect"]
    x0, y0, x1, y1 = recipe["rect"]
    assert left < x0 and top < y0 and x1 < right and y1 < bottom
    assert left >= DESKTOP_MARGIN and right <= recipe["monitor"][0] - DESKTOP_MARGIN


def test_a_window_past_the_edge_states_its_visible_part() -> None:
    recipe = _recipe("off-edge", (1500, 900))
    x0, y0, x1, y1 = recipe["rect"]
    width, height = recipe["monitor"]
    assert (x1 - x0, y1 - y0) != (1500, 900)
    assert 0 <= x0 < x1 <= width and 0 <= y0 < y1 <= height


def test_a_window_no_monitor_holds_with_a_margin_is_composed_only_past_the_edge() -> None:
    assert [r["case"] for r in desktop_recipes("k", (3826, 2096), "seed")] == ["off-edge"]


def test_the_same_seed_gives_the_same_compositions() -> None:
    assert desktop_recipes("k", (2000, 1100), "seed") == desktop_recipes("k", (2000, 1100), "seed")


@pytest.mark.parametrize(("strategy", "located", "expected"), [
    (WINDOW_RECT, None, (100, 50, 1700, 1000)),
    (CONTENT_RECT, (True, (4, 30, 1596, 930)), (104, 80, 1696, 980)),
    (CONTENT_RECT, (False, (200, 100, 1800, 1000)), (200, 100, 1800, 1000)),
    (CONTENT_RECT, None, (300, 200, 1500, 900)),
    (UNCHANGED, None, (0, 0, 1920, 1080)),
])
def test_the_final_crop_follows_the_strategy_that_acted(strategy: str, located: Any, expected: tuple) -> None:
    assert final_rect(strategy, (1920, 1080), (100, 50, 1700, 1000), located, (300, 200, 1500, 900)) == expected


def test_the_desktop_sample_takes_a_few_frames_of_each_width_and_view() -> None:
    screens = [_screen(f"p{i}", "5", shape=f"random-{w}x900", size=(w, 900)) for i, w in enumerate((1100, 1200, 1300))]
    screens += [_screen("h", "altro-bper", kind=HOME_KIND, practice=""), _screen("n", "altro-bper", kind="note-x")]
    picked = desktop_sample(screens, per_group=2, seed="s")
    assert sum(s.label == "5" for s in picked) == 2 and {"h", "n"} <= {s.id for s in picked}
    assert desktop_sample(screens, per_group=2, seed="s") == picked


def test_the_desktop_summary_counts_gestione_fidi_as_one_page_and_times_each_path() -> None:
    def row(case: str, label: str, page: str | None, reason: str, clipped: list[str], seconds: float) -> dict[str, Any]:
        return {"case": case, "label": label, "page": page, "reason": reason, "clipped": clipped,
                "strategy": CONTENT_RECT, "iou": 0.95, "seconds": seconds}

    summary = desktop_summary([row("busy", "6", "5", "localized", [], 2.0),
                               row("busy", "altro-bper", "5", "localized", ["right"], 4.0),
                               row("uniform", "1", "2", "no-locator", [], 0.5)])
    assert (summary["busy"]["right"], summary["busy"]["false_accepts"]) == ("1/1", 1)
    assert summary["uniform"]["right"] == "0/1"
    assert set(summary["all"]["seconds"]) == {"detect_app_rect", "localized", "localized, aligned"}
