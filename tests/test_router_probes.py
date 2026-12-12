"""Control-only router probes: the blank-frame statistic and the nested-window frames the shipped router is run on."""

from __future__ import annotations

import itertools

from PIL import Image, ImageDraw

from tools.router_probes import (
    BACKGROUNDS, CHROMES, NESTED_MONITORS, NESTED_SHARE, Window, blank_stddev, compose_nested, locate_summary,
    nested_recipes, nested_summary, stddev_summary,
)


def _two_tone(size: tuple[int, int]) -> Image.Image:
    frame = Image.new("RGB", size, (0, 0, 0))
    ImageDraw.Draw(frame).rectangle([size[0] // 2, 0, size[0] - 1, size[1] - 1], fill=(255, 255, 255))
    return frame


def test_a_uniform_frame_has_no_grey_spread() -> None:
    assert blank_stddev(Image.new("RGB", (1920, 1080), (20, 22, 26))) == 0.0


def test_a_frame_half_black_and_half_white_spreads_half_the_grey_range() -> None:
    assert abs(blank_stddev(_two_tone((1920, 1080))) - 127.5) < 3


def test_the_grey_spread_does_not_depend_on_the_frame_resolution() -> None:
    assert abs(blank_stddev(_two_tone((1920, 1080))) - blank_stddev(_two_tone((3840, 2160)))) < 1


def test_summarizes_a_source_by_its_minimum_its_0_1_percent_quantile_and_its_five_lowest_frames() -> None:
    rows = [{"file": f"f{value}", "label": "1", "stddev": float(value)} for value in range(2000, 0, -1)]

    summary = stddev_summary(rows)

    assert (summary["frames"], summary["min"], summary["q0.001"]) == (2000, 1.0, 2.0)
    assert [(row["file"], row["label"]) for row in summary["lowest"]] == [(f"f{value}", "1") for value in range(1, 6)]


SIZES = ((1280, 720), (1912, 1012), (2560, 1305))  # one fits each monitor between 30 and 80 % of its area
POOL = [Window(f"{view}-{w}x{h}", view, (w, h)) for view in ("1", "home") for w, h in SIZES]


def test_every_nested_window_covers_30_to_80_percent_of_its_monitor_and_lies_inside_it() -> None:
    for recipe in nested_recipes(POOL, "seed"):
        (width, height), outer, rect = recipe["monitor"], recipe["outer"], recipe["rect"]
        share = (outer[2] - outer[0]) * (outer[3] - outer[1]) / (width * height)
        assert NESTED_SHARE[0] <= share <= NESTED_SHARE[1]
        assert 0 < outer[0] <= rect[0] and 0 < outer[1] <= rect[1]
        assert rect[2] <= outer[2] < width and rect[3] <= outer[3] < height


def test_plans_one_frame_per_monitor_background_chrome_and_view_where_a_window_fits() -> None:
    recipes = nested_recipes(POOL, "seed")

    found = [(tuple(r["monitor"]), r["background"], r["chrome"], r["view"]) for r in recipes]
    assert sorted(found) == sorted(itertools.product(NESTED_MONITORS, BACKGROUNDS, CHROMES, ("1", "home")))


def test_leaves_out_a_monitor_no_window_of_the_view_can_fill() -> None:
    recipes = nested_recipes([Window("small", "1", (1280, 720))], "seed")

    assert {tuple(r["monitor"]) for r in recipes} == {(1920, 1080)}


def test_the_same_seed_plans_the_same_frames() -> None:
    assert nested_recipes(POOL, "seed") == nested_recipes(POOL, "seed")


def _window(size: tuple[int, int]) -> Image.Image:
    window = Image.new("RGB", size, (250, 250, 250))
    draw = ImageDraw.Draw(window)
    for x in range(0, size[0], 40):
        draw.line([x, 0, x, size[1]], fill=(x % 255, 90, 160))
    return window


def test_the_composed_frame_holds_the_window_unscaled_at_its_rect() -> None:
    for recipe in nested_recipes(POOL, "seed")[:8]:
        window = _window(tuple(recipe["viewport"]))

        frame = compose_nested(recipe, window)

        assert frame.size == tuple(recipe["monitor"])
        assert frame.crop(tuple(recipe["rect"])).tobytes() == window.tobytes()


def test_a_framed_window_sits_under_a_title_bar_and_a_bare_window_has_none() -> None:
    recipes = nested_recipes(POOL, "seed")

    assert all(r["outer"][1] < r["rect"][1] for r in recipes if r["chrome"] == "framed")
    assert all(r["outer"] == r["rect"] for r in recipes if r["chrome"] == "bare")


def test_a_uniform_desktop_is_one_colour_around_the_window() -> None:
    for recipe in [r for r in nested_recipes(POOL, "seed") if r["background"] == "uniform"][:6]:
        frame = compose_nested(recipe, _window(tuple(recipe["viewport"])))
        ImageDraw.Draw(frame).rectangle([*recipe["outer"][:2], recipe["outer"][2] - 1, recipe["outer"][3] - 1],
                                        fill=tuple(recipe["colour"]))

        assert frame.getcolors(maxcolors=2) == [(frame.width * frame.height, tuple(recipe["colour"]))]


def _row(view: str, direct: str | None, localized: str | None, whole: bool, iou: float,
         locate_iou: float) -> dict[str, object]:
    return {"monitor": [1920, 1080], "background": "busy", "chrome": "bare", "view": view, "whole_crop": whole,
            "iou": iou, "direct": {"page": direct}, "localized": {"page": localized},
            "locate": {"reason": "direct-os-window", "page": direct}, "locate_iou": locate_iou,
            "seconds": {"direct": 0.5, "sweep": 1.0, "frame_window": 0.2, "localized": 0.5}}


ROWS = [_row("6", "5", "6", False, 0.95, 0.95), _row("1", None, "1", True, 0.4, 0.97),
        _row("home", "9", None, False, 0.9, 0.2)]


def test_counts_gestione_fidi_views_as_one_page_and_an_accepted_home_as_a_false_accept() -> None:
    summary = nested_summary(ROWS)["all"]

    assert (summary["frames"], summary["whole_crop"], summary["iou_at_least_0.9"]) == (3, 1, 2)
    assert (summary["direct_right"], summary["direct_false_accepts"]) == ("1/2", 1)
    assert (summary["localized_right"], summary["localized_false_accepts"]) == ("2/2", 0)


def test_counts_the_frames_whose_rect_from_locate_window_overlaps_the_true_window_by_at_least_0_9() -> None:
    assert nested_summary(ROWS)["all"]["locate_iou_at_least_0.9"] == 2


def _call(run: str, view: str, page: str | None, rect: list[int] | None, iou: float, hit: bool,
          seconds: float) -> dict[str, object]:
    return {"pass": run, "case": "os-window", "monitor": [1920, 1080], "view": view, "page": page, "rect": rect,
            "reason": "direct-os-window" if hit or rect is None else "localized", "iou": iou, "memo_hit": hit,
            "seconds": seconds}


CALLS = [_call("pass 1", "6", "5", None, 0.95, False, 2.5), _call("pass 1", "home", None, None, 0.9, False, 3.0),
         _call("pass 1", "4", "4", [0, 0, 9, 9], 0.97, False, 2.0), _call("pass 2", "6", "7", None, 0.95, True, 0.4)]


def test_summarizes_each_pass_of_locate_window_on_its_own() -> None:
    summary = locate_summary(CALLS)

    assert (summary["pass 1"]["frames"], summary["pass 2"]["frames"]) == (3, 1)


def test_counts_targets_on_their_page_family_and_every_answer_without_a_rect() -> None:
    found = locate_summary(CALLS)["pass 1"]

    assert (found["targets"], found["right"], found["rect_none"]) == (2, "2/2", 2)


def test_counts_a_negative_given_a_page_as_accepted_and_a_memo_answer_as_a_hit() -> None:
    summary = locate_summary(CALLS)

    assert (summary["pass 1"]["negatives_accepted"], summary["pass 1"]["memo_hits"]) == (0, 0)
    assert (summary["pass 2"]["memo_hits"], summary["pass 2"]["right"]) == (1, "1/1")


def test_reports_the_spread_of_seconds_per_call() -> None:
    assert locate_summary(CALLS)["pass 1"]["seconds"] == {"min": 2.0, "median": 2.5, "p95": 3.0, "max": 3.0}
