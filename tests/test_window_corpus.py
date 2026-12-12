"""The window corpus: rectangles known by construction, and no closed practice in it."""

from __future__ import annotations

from typing import Any

import pytest
from PIL import Image

from tools.window_corpus import SCENES, compose, recipes, refuse_closed

CAPTURES: list[dict[str, Any]] = [
    {"file": f"p{index}.png", "practice": f"p{index}", "role": "sintetica", "step": 1 + index,
     "viewport": [1024, 700], "zoom": "native"}
    for index in range(len(SCENES))
]
BACKGROUNDS = ["foreign-a.jpg", "foreign-b.jpg"]


def _window() -> Image.Image:
    """A window whose every pixel differs from any drawn background: a red ramp."""
    window = Image.new("RGB", (1024, 700))
    window.putdata([(255, x % 256, y % 256) for y in range(700) for x in range(1024)])
    return window


def _recipe(scene: str) -> dict[str, Any]:
    return next(recipe for recipe in recipes(CAPTURES, BACKGROUNDS, per_capture=len(SCENES)) if recipe["scene"] == scene)


def _background(recipe: dict[str, Any]) -> Image.Image | None:
    return Image.new("RGB", tuple(recipe["monitor"]), (10, 120, 10)) if recipe["background"] else None


def test_a_test_practice_is_refused() -> None:
    closed = [{**CAPTURES[0], "practice": "arch-1", "role": "test"}]
    with pytest.raises(ValueError, match="arch-1"):
        refuse_closed(CAPTURES + closed)


def test_a_practice_without_a_known_role_is_refused() -> None:
    with pytest.raises(ValueError, match="p0"):
        refuse_closed([{**CAPTURES[0], "role": ""}])


def test_open_practices_are_accepted() -> None:
    refuse_closed(CAPTURES + [{**CAPTURES[0], "role": "addestramento"}, {**CAPTURES[0], "role": "controllo"}])


def test_recipes_refuse_a_closed_practice() -> None:
    with pytest.raises(ValueError, match="test"):
        recipes([{**CAPTURES[0], "role": "test"}], BACKGROUNDS)


def test_the_same_inputs_give_the_same_recipes() -> None:
    assert recipes(CAPTURES, BACKGROUNDS, seed=3) == recipes(CAPTURES, BACKGROUNDS, seed=3)


def test_every_scene_is_composed() -> None:
    assert {recipe["scene"] for recipe in recipes(CAPTURES, BACKGROUNDS)} == set(SCENES)


@pytest.mark.parametrize("scene", SCENES)
def test_the_stated_rectangle_holds_the_window_and_only_it(scene: str) -> None:
    recipe = _recipe(scene)
    window = _window()
    frame = compose(recipe, window, _background(recipe))
    left, top, right, bottom = recipe["rect"]
    origin_x, origin_y = recipe["origin"]

    assert frame.size == tuple(recipe["monitor"])
    assert 0 <= left < right <= frame.width and 0 <= top < bottom <= frame.height
    # Inside the rectangle: the window's own pixels, at the window's own scale.
    assert frame.crop((left, top, right, bottom)).tobytes() == window.crop(
        (left - origin_x, top - origin_y, right - origin_x, bottom - origin_y)).tobytes()
    # Outside it: nothing of the window (its red ramp has a full red channel, no background has).
    outside = frame.copy()
    outside.paste((0, 0, 0), (left, top, right, bottom))
    assert outside.getchannel("R").getextrema()[1] < 255


@pytest.mark.parametrize("scene", ["covered", "off-edge"])
def test_a_partly_hidden_window_states_only_its_visible_part(scene: str) -> None:
    recipe = _recipe(scene)
    left, top, right, bottom = recipe["rect"]
    visible = (right - left) * (bottom - top)
    assert 0.5 * 1024 * 700 <= visible < 1024 * 700
