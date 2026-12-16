"""Whole desktops drawn around a page, for the screen head (tools/train_screen_head.py).

A scene is a monitor, one program window on it and the rectangle that window gives to its content. The
content is pasted unscaled: for a PEF page it is a screenshot the simulator drew at exactly that size
(ADR 0049), so the scene is sampled first and the page captured afterwards. The window's bars, panels
and what lies behind it are drawn here; they stand for "some program", not for one browser.

The same scenes host content that is not a page of the process, so a head cannot learn the drawn bars
instead of the page.
"""

from __future__ import annotations

import random
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
from PIL import Image, ImageDraw, ImageFont

Box = tuple[int, int, int, int]  # left, top, right, bottom; right and bottom excluded

ASPECTS = ((16 / 9, 45), (16 / 10, 15), (3 / 2, 12), (4 / 3, 12), (5 / 4, 6), (21 / 9, 10))
MONITOR_WIDTH = (1152, 2560)
ULTRAWIDE_WIDTH = (2560, 3440)
STATES = (("maximized", 40), ("free", 45), ("half", 15))
MIN_CONTENT = (860, 420)  # narrower or lower, the simulator's pages are not laid out as an operator sees them
THEMES = {
    "light": ((243, 243, 243), (255, 255, 255), (32, 32, 32), (200, 200, 200)),
    "dark": ((32, 33, 36), (53, 54, 58), (230, 230, 230), (80, 80, 84)),
    "blue": ((0, 99, 177), (240, 240, 240), (20, 20, 20), (150, 180, 210)),
    "grey": ((204, 204, 204), (236, 236, 236), (20, 20, 20), (160, 160, 160)),
}
WALLPAPERS = ((0, 78, 100), (24, 40, 72), (0, 120, 215), (58, 58, 58), (20, 20, 20), (86, 110, 60), (120, 40, 60),
              (200, 205, 210))
TAB_TITLES = ("Nuova scheda", "Posta in arrivo", "Portale", "Documento1", "Home", "Ricerca", "Report", "Intranet",
              "Gestione", "Archivio", "Calendario", "Sessione", "Cartella", "Anteprima")
PATCH = 16


@dataclass(frozen=True)
class Scene:
    monitor: tuple[int, int]
    state: str  # maximized, free or half
    window: Box  # the program window, its bars included
    content: Box  # what the window gives to its content
    bars: tuple[int, ...]  # heights of the bars above the content, from the top
    side: tuple[str, int] | None  # ("left" | "right", width) of a panel beside the content
    status: int  # height of a bar below the content
    taskbar: tuple[str, int] | None  # ("top" | "bottom", height)
    remote: int  # height of the bar of a remote-desktop client above everything, 0 without one
    theme: str
    wallpaper: int  # index in WALLPAPERS
    seed: int

    @property
    def content_size(self) -> tuple[int, int]:
        return self.content[2] - self.content[0], self.content[3] - self.content[1]


def _weighted(rng: random.Random, options: Sequence[tuple[object, int]]) -> object:
    return rng.choices([option for option, _ in options], weights=[weight for _, weight in options])[0]


def sample_scene(seed: int, room: tuple[int, int] = MIN_CONTENT) -> Scene:
    """A scene whose content rectangle has at least `room` for a page; the same seed gives the same scene."""
    rng = random.Random(seed)
    for _ in range(400):
        scene = _draft(rng, seed)
        width, height = scene.content_size
        if width >= room[0] and height >= room[1]:
            return scene
    raise RuntimeError(f"No scene with {room} for a page from seed {seed}")


def reference_scene(seed: int) -> Scene:
    """A maximized window on a 1920 x 1080 monitor whose content is 1912 x 1012, the control size of ADR 0049."""
    return Scene((1920, 1080), "maximized", (0, 0, 1920, 1040), (4, 28, 1916, 1040), (28,), None, 0, ("bottom", 40),
                 0, random.Random(seed).choice(sorted(THEMES)), seed % len(WALLPAPERS), seed)


def _draft(rng: random.Random, seed: int) -> Scene:
    aspect = float(_weighted(rng, ASPECTS))  # type: ignore[arg-type]
    low, high = ULTRAWIDE_WIDTH if aspect > 2 else MONITOR_WIDTH
    width = rng.randrange(low, high + 1, 8)
    height = round(width / aspect / 2) * 2
    remote = rng.randint(22, 36) if rng.random() < 0.12 else 0
    taskbar = None
    if rng.random() < 0.95:
        taskbar = ("top" if rng.random() < 0.1 else "bottom", rng.randint(36, 50))
    top = remote + (taskbar[1] if taskbar and taskbar[0] == "top" else 0)
    bottom = height - (taskbar[1] if taskbar and taskbar[0] == "bottom" else 0)
    state = str(_weighted(rng, STATES))
    if state == "maximized":
        window = (0, top, width, bottom)
    elif state == "half":
        left = rng.choice((0, width // 2))
        window = (left, top, left + width // 2, bottom)
    else:
        window_w = round(width * rng.uniform(0.5, 0.92))
        window_h = round((bottom - top) * rng.uniform(0.55, 0.92))
        left = rng.randint(0, width - window_w)
        upper = rng.randint(top, bottom - window_h)
        window = (left, upper, left + window_w, upper + window_h)
    bars = [rng.randint(28, 44)]
    if rng.random() < 0.85:
        bars.append(rng.randint(34, 52))
    if rng.random() < 0.25:
        bars.append(rng.randint(26, 34))
    if rng.random() < 0.08:
        bars.append(rng.randint(30, 40))
    side = None
    roll = rng.random()
    if roll < 0.10:
        side = ("left", rng.randint(48, 280))
    elif roll < 0.18:
        side = ("right", rng.randint(300, 380))
    status = rng.randint(22, 28) if rng.random() < 0.15 else 0
    border = 0 if state == "maximized" else rng.randint(0, 8)
    content = (
        window[0] + border + (side[1] if side and side[0] == "left" else 0),
        window[1] + sum(bars),
        window[2] - border - (side[1] if side and side[0] == "right" else 0),
        window[3] - border - status,
    )
    return Scene((width, height), state, window, content, tuple(bars), side, status, taskbar, remote,
                 rng.choice(sorted(THEMES)), rng.randrange(len(WALLPAPERS)), seed)


def _font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    try:
        return ImageFont.truetype("DejaVuSans.ttf", size)
    except OSError:  # no TrueType font on this machine: the bars keep their shapes, with the built-in font
        return ImageFont.load_default()


def _wallpaper(scene: Scene, behind: Image.Image | None) -> Image.Image:
    if behind is not None:
        return behind.convert("RGB").resize(scene.monitor, Image.Resampling.BILINEAR)
    return Image.new("RGB", scene.monitor, WALLPAPERS[scene.wallpaper])


def _draw_taskbar(draw: ImageDraw.ImageDraw, scene: Scene, rng: random.Random) -> None:
    if scene.taskbar is None:
        return
    edge, size = scene.taskbar
    width, height = scene.monitor
    top = scene.remote if edge == "top" else height - size
    draw.rectangle((0, top, width, top + size), fill=rng.choice(((28, 28, 30), (238, 240, 244), (16, 40, 80))))
    for index in range(rng.randint(3, 9)):
        left = 8 + index * (size + 4)
        draw.rounded_rectangle((left, top + 6, left + size - 12, top + size - 6), 4,
                               fill=tuple(rng.randint(60, 230) for _ in range(3)))
    draw.text((width - 70, top + size // 2 - 7), f"{rng.randint(8, 18)}:{rng.randint(10, 59)}", font=_font(12),
              fill=(128, 128, 128))


def _draw_window(draw: ImageDraw.ImageDraw, scene: Scene, rng: random.Random) -> None:
    frame, bar, ink, line = THEMES[scene.theme]
    left, top, right, bottom = scene.window
    draw.rectangle((left, top, right - 1, bottom - 1), fill=bar, outline=line)
    y = top
    for index, size in enumerate(scene.bars):
        draw.rectangle((left, y, right - 1, y + size - 1), fill=frame if index == 0 else bar)
        draw.line((left, y + size - 1, right - 1, y + size - 1), fill=line)
        if index == 0:
            x = left + 10
            for tab in range(rng.randint(1, 8)):
                tab_w = rng.randint(110, 220)
                if x + tab_w > right - 150:
                    break
                draw.rounded_rectangle((x, y + 5, x + tab_w, y + size), 6, fill=bar if tab == 0 else frame)
                draw.text((x + 10, y + size // 2 - 5), rng.choice(TAB_TITLES), font=_font(12), fill=ink)
                x += tab_w + 4
            for button in range(3):
                draw.text((right - 40 - 46 * button, y + size // 2 - 7), "x-o"[button], font=_font(13), fill=ink)
        elif index == 1:
            draw.rounded_rectangle((left + 110, y + 6, right - 140, y + size - 7), 12, fill=frame, outline=line)
            draw.text((left + 126, y + size // 2 - 7), "intranet.local/app", font=_font(12), fill=ink)
        else:
            for item in range(rng.randint(3, 9)):
                draw.text((left + 14 + item * 120, y + size // 2 - 6), rng.choice(TAB_TITLES), font=_font(11), fill=ink)
        y += size
    if scene.side is not None:
        edge, size = scene.side
        x0 = scene.content[0] - size if edge == "left" else scene.content[2]
        draw.rectangle((x0, y, x0 + size - 1, scene.content[3] - 1), fill=frame, outline=line)
        for item in range(rng.randint(4, 12)):
            top = y + 12 + item * 38
            draw.rounded_rectangle((x0 + 8, top, x0 + min(size - 8, 180), top + 26), 4, fill=bar)
    if scene.status:
        draw.rectangle((left, scene.content[3], right - 1, scene.content[3] + scene.status - 1), fill=frame)
        draw.text((left + 10, scene.content[3] + 5), "Pronto", font=_font(11), fill=ink)


def compose(scene: Scene, content: Image.Image, behind: Image.Image | None = None) -> Image.Image:
    """The desktop of the scene with `content` in its window, pasted unscaled; it must have the scene's size."""
    if content.size != scene.content_size:
        raise ValueError(f"The content is {content.size}, the scene's window gives it {scene.content_size}")
    rng = random.Random(scene.seed ^ 0x5CE7E)
    image = _wallpaper(scene, behind)
    draw = ImageDraw.Draw(image)
    if scene.remote:
        draw.rectangle((0, 0, scene.monitor[0], scene.remote), fill=(45, 45, 48))
        draw.text((scene.monitor[0] // 2 - 60, scene.remote // 2 - 7), "Sessione remota", font=_font(12),
                  fill=(220, 220, 220))
    _draw_taskbar(draw, scene, rng)
    _draw_window(draw, scene, rng)
    image.paste(content.convert("RGB"), scene.content[:2])
    return image


def empty_desktop(scene: Scene, behind: Image.Image | None = None) -> Image.Image:
    """The scene's monitor with no window: wallpaper, taskbar and a few icons."""
    rng = random.Random(scene.seed ^ 0xDE5C)
    image = _wallpaper(scene, behind)
    draw = ImageDraw.Draw(image)
    _draw_taskbar(draw, scene, rng)
    for index in range(rng.randint(0, 14)):
        x, y = 24 + (index // 6) * 96, 24 + scene.remote + (index % 6) * 96
        draw.rounded_rectangle((x, y, x + 48, y + 48), 6, fill=tuple(rng.randint(60, 230) for _ in range(3)))
        draw.text((x - 6, y + 54), rng.choice(TAB_TITLES)[:10], font=_font(11), fill=(240, 240, 240))
    return image


def terminal(size: tuple[int, int], seed: int) -> Image.Image:
    """A character terminal's screen of made-up text: a program outside the process."""
    rng = random.Random(seed)
    paper, ink = rng.choice((((0, 0, 0), (0, 220, 0)), ((0, 0, 0), (220, 220, 220)), ((0, 0, 128), (255, 255, 255)),
                             ((12, 12, 12), (255, 176, 0)), ((255, 255, 255), (0, 0, 0))))
    image = Image.new("RGB", size, paper)
    draw = ImageDraw.Draw(image)
    rows, columns = rng.choice(((24, 80), (27, 132), (43, 132)))
    cell_h = max(10, size[1] // (rows + 1))
    try:
        font: ImageFont.FreeTypeFont | ImageFont.ImageFont = ImageFont.truetype(
            "DejaVuSansMono.ttf", max(8, cell_h - 5))
    except OSError:
        font = ImageFont.load_default()
    letters = "ABCDEFGHILMNOPRSTUVZ0123456789 ._-:/"
    for row in range(rows):
        if rng.random() < 0.2:
            continue
        indent = rng.choice((0, 0, 2, 4, 20))
        length = rng.randint(4, columns - indent)
        text = "".join(rng.choice(letters) if rng.random() < 0.7 else " " for _ in range(length))
        draw.text((8 + indent * size[0] // columns, 4 + row * cell_h), text, font=font,
                  fill=ink if rng.random() < 0.85 else (255, 80, 80))
    return image


def fit(image: Image.Image, size: tuple[int, int], seed: int) -> Image.Image:
    """Any picture as a window's content of that size: a crop when it is large enough, else stretched to cover."""
    rng = random.Random(seed)
    source = image.convert("RGB")
    if source.width < size[0] or source.height < size[1]:
        scale = max(size[0] / source.width, size[1] / source.height)
        source = source.resize((max(size[0], round(source.width * scale)), max(size[1], round(source.height * scale))),
                               Image.Resampling.BILINEAR)
    left = rng.randint(0, source.width - size[0])
    top = rng.randint(0, source.height - size[1])
    return source.crop((left, top, left + size[0], top + size[1]))


def patch_grid(size: tuple[int, int], width: int) -> tuple[int, int]:
    """Columns and rows of patches of an image embedded `width` wide at its own aspect, as embed_screen does."""
    height = max(PATCH, round(size[1] * width / size[0] / PATCH) * PATCH)
    return width // PATCH, height // PATCH


def patch_labels(size: tuple[int, int], box: Box | None, label: int, width: int) -> np.ndarray:
    """Per patch, `label` where at least half the patch lies inside `box` of the image, else 0; rows by columns."""
    columns, rows = patch_grid(size, width)
    labels = np.zeros((rows, columns), dtype=np.int64)
    if box is None or label == 0:
        return labels
    step_x, step_y = size[0] / columns, size[1] / rows
    for row in range(rows):
        inside_y = max(0.0, min(box[3], (row + 1) * step_y) - max(box[1], row * step_y)) / step_y
        if inside_y <= 0:
            continue
        for column in range(columns):
            inside_x = max(0.0, min(box[2], (column + 1) * step_x) - max(box[0], column * step_x)) / step_x
            if inside_x * inside_y >= 0.5:
                labels[row, column] = label
    return labels
