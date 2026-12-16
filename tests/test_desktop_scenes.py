"""Desktops drawn around a page for the screen head (tools/desktop_scenes.py)."""

import numpy as np
import pytest
from PIL import Image

from tools.desktop_scenes import MIN_CONTENT, compose, fit, patch_labels, reference_scene, sample_scene


def test_same_seed_gives_same_scene():
    assert sample_scene(41) == sample_scene(41)


@pytest.mark.parametrize("seed", range(0, 300, 7))
def test_content_has_room_for_a_page_inside_its_window(seed):
    scene = sample_scene(seed)
    width, height = scene.content_size
    assert width >= MIN_CONTENT[0] and height >= MIN_CONTENT[1]
    assert scene.window[0] <= scene.content[0] and scene.content[2] <= scene.window[2]
    assert scene.window[1] <= scene.content[1] and scene.content[3] <= scene.window[3]
    assert 0 <= scene.window[0] and scene.window[2] <= scene.monitor[0] and scene.window[3] <= scene.monitor[1]


def test_reference_scene_gives_the_control_size():
    assert reference_scene(3).content_size == (1912, 1012)


def test_content_is_pasted_unscaled():
    scene = sample_scene(5)
    content = Image.effect_noise(scene.content_size, 64).convert("RGB")
    desktop = compose(scene, content)
    assert desktop.size == scene.monitor
    assert np.array_equal(np.asarray(desktop.crop(scene.content)), np.asarray(content))


def test_content_of_another_size_is_refused():
    scene = sample_scene(5)
    width, height = scene.content_size
    with pytest.raises(ValueError):
        compose(scene, Image.new("RGB", (width - 1, height)))


@pytest.mark.parametrize("source", [(300, 200), (4000, 3000), (1000, 90)])
def test_any_picture_fits_a_window(source):
    assert fit(Image.new("RGB", source), (900, 500), seed=1).size == (900, 500)


def test_patches_inside_the_box_carry_its_class():
    labels = patch_labels((1024, 512), (512, 0, 1024, 512), 3, width=512)
    assert labels.shape == (16, 32)
    assert (labels[:, 16:] == 3).all() and (labels[:, :16] == 0).all()


def test_patch_counts_when_at_least_half_of_it_is_inside():
    # at 512 wide a patch covers 32 px of this image: the box takes 16 px of column 1 and 8 px of column 3
    half = patch_labels((1024, 512), (48, 0, 64, 512), 2, width=512)
    less = patch_labels((1024, 512), (96, 0, 104, 512), 2, width=512)
    assert (half[:, 1] == 2).all() and not less.any()


def test_screen_without_a_page_has_no_labelled_patch():
    assert not patch_labels((1920, 1080), None, 4, width=512).any()
