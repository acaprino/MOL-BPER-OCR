"""Examples for the screen head (tools/train_screen_head.py): what a whole monitor shows.

An example is a monitor's picture and what it shows: a page of the PEF in a program's window, or a program outside
the process. The PEF pages are screenshots the simulator drew at the size of the window they sit in (ADR 0049), of
the practices given, never of the archive of real practices. The programs outside the process are any screenshots,
one folder per group that must stay whole in one split:

    <extraneous>/<group>/*.png

Nothing is written but the list: an example is drawn again from its row whenever it is needed.

Usage:
    python tools/screen_head_corpus.py --url http://127.0.0.1:8765 --practices keys.txt --extraneous DIR \
        --content-only websight --out DIR
    node bper-emulator/capture_scene_pages.cjs --url http://127.0.0.1:8765 --plan DIR/captures.json --out DIR/captures
"""

from __future__ import annotations

import argparse
import json
import random
import urllib.request
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

from PIL import Image

from tools.desktop_scenes import Box, Scene, compose, empty_desktop, fit, reference_scene, sample_scene, terminal

# ============================================================
# Vocabulary
# ============================================================

APPLICATION = "bper-pef"
PAGES = ("elenco_pratiche", "elenco_soggetti", "gestione_fidi", "note_da_richiesta")
OTHER_PEF = "pef_altra"  # a screen of the PEF that is none of its catalogue pages
EXTRANEOUS = "estraneo"
CLASSES = (EXTRANEOUS, *PAGES, OTHER_PEF)  # the class of a patch is its index here
STEP_PAGE: dict[int | str, str] = {
    1: PAGES[0], 2: PAGES[0], 3: PAGES[0], 4: PAGES[1], 5: PAGES[2], 6: PAGES[2], 7: PAGES[2], 8: PAGES[2],
    9: PAGES[3], "home": OTHER_PEF, "ricerca": OTHER_PEF,
}
SPLITS = ("addestramento", "validazione", "controllo")
SUFFIXES = (".png", ".jpg", ".jpeg")
SCREEN_ASPECT = (1.2, 3.8)  # outside it a screenshot is no monitor (a phone, a strip)
SCREEN_MIN_WIDTH = 900
WINDOWED_SHARE = 0.35  # of the extraneous screens, how many are also shown inside a drawn window
BEHIND_SHARE = 0.35  # of the windows that leave room around them, how many have another program behind
TERMINAL_SHARE = 0.06
EMPTY_SHARE = 0.03

Row = dict[str, Any]


# ============================================================
# Plan
# ============================================================

def split_groups(names: Iterable[str]) -> dict[str, str]:
    """Every fourth name to the control, every sixth of the others to validation; a name is never divided."""
    splits: dict[str, str] = {}
    kept = 0
    for index, name in enumerate(sorted(set(names))):
        if index % 4 == 3:
            splits[name] = SPLITS[2]
            continue
        splits[name] = SPLITS[1] if kept % 6 == 5 else SPLITS[0]
        kept += 1
    return splits


def practice_pages(steps: Sequence[int], per_page: int) -> list[int | str]:
    """The pages one practice is shown on: each catalogue page per_page times, Home and Ricerca fewer."""
    tooltips = [step for step in (6, 7, 8) if step in steps]
    pages: list[int | str] = []
    for index in range(per_page):
        elenco = (1, 1, 1, 2, 3)[index % 5]
        pages.append(elenco if elenco in steps else 1)
        pages.append(4)
        pages.append(tooltips[index // 2 % len(tooltips)] if tooltips and index % 2 else 5)
        pages.append(9)
    for index in range(per_page * 4 // 5):
        pages.append(("home", "ricerca")[index % 2])
    missing = sorted({page for page in pages if isinstance(page, int) and page not in steps})
    if missing:
        raise ValueError(f"The practice has no step {missing}")
    return pages


def is_screen(size: tuple[int, int]) -> bool:
    return size[0] >= SCREEN_MIN_WIDTH and SCREEN_ASPECT[0] <= size[0] / size[1] <= SCREEN_ASPECT[1]


def plan(
    practices: Mapping[str, Sequence[int]],
    extraneous: Mapping[str, Sequence[tuple[str, tuple[int, int]]]],
    *,
    per_page: int = 10,
    content_only: Sequence[str] = (),
    seed: int = 0,
) -> list[Row]:
    """The examples: per practice its pages in sampled windows, per extraneous picture a monitor or a window.

    `extraneous` gives, per group, its pictures as (path, size). A group whose name starts with one of
    `content_only` holds pictures of a program's content, never a whole monitor: they only fill drawn windows.
    A practice and a group are whole in one split.
    """
    rng = random.Random(seed)
    rows: list[Row] = []
    scenes = iter(range(seed * 1_000_000, (seed + 1) * 1_000_000))
    group_split = split_groups(extraneous)
    screens: dict[str, list[str]] = {split: [] for split in SPLITS}
    for group in sorted(extraneous):
        split = group_split[group]
        windowed_only = group.startswith(tuple(content_only)) if content_only else False
        for path, size in sorted(extraneous[group]):
            whole = is_screen(size) and not windowed_only
            if whole:
                screens[split].append(path)
                rows.append(_row(split, EXTRANEOUS, "raw", group=group, content=path))
            if windowed_only or (whole and rng.random() < WINDOWED_SHARE):
                rows.append(_row(split, EXTRANEOUS, "window", group=group, content=path, scene=next(scenes)))
    for split in SPLITS:
        count = sum(row["split"] == split for row in rows)
        for _ in range(round(count * TERMINAL_SHARE)):
            rows.append(_row(split, EXTRANEOUS, "window", group="terminale", terminal=next(scenes), scene=next(scenes)))
        for _ in range(round(count * EMPTY_SHARE)):
            rows.append(_row(split, EXTRANEOUS, "empty", group="desktop-vuoto", scene=next(scenes)))
    for practice, split in split_groups(practices).items():
        for page in practice_pages(practices[practice], per_page):
            rows.append(_row(split, STEP_PAGE[page], "window", practice=practice, page=page, scene=next(scenes)))
        for page in (1, 4, 5, 9):
            rows.append(_row(split, STEP_PAGE[page], "window", practice=practice, page=page, scene=next(scenes),
                             reference=True))
    for row in rows:
        if row["layout"] == "window" and screens[row["split"]]:
            if scene_of(row).state != "maximized" and rng.random() < BEHIND_SHARE:
                row["behind"] = rng.choice(screens[row["split"]])
    for index, row in enumerate(rows):
        row["id"] = f"e{index:05d}"
    return rows


def _row(split: str, label: str, layout: str, **fields: Any) -> Row:
    row: Row = {"id": "", "split": split, "label": label, "layout": layout, "scene": None, "reference": False,
                "practice": None, "page": None, "content": None, "terminal": None, "behind": None, "group": None}
    row.update(fields)
    return row


def scene_of(row: Mapping[str, Any]) -> Scene:
    return reference_scene(row["scene"]) if row["reference"] else sample_scene(row["scene"])


def captures_of(rows: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """The simulator's pages the examples need, each at the size of its window, once."""
    wanted = {(row["practice"], row["page"], *scene_of(row).content_size) for row in rows if row["practice"]}
    return [{"practice": practice, "page": page, "width": width, "height": height}
            for practice, page, width, height in sorted(wanted, key=str)]


def capture_name(practice: str, page: int | str, size: tuple[int, int]) -> str:
    return f"{practice}__{page}__{size[0]}x{size[1]}.png"


# ============================================================
# Drawing an example
# ============================================================

def render(row: Mapping[str, Any], captures: Path, extraneous: Path) -> tuple[Image.Image, Box | None]:
    """The monitor of an example and, when it shows a page of the PEF, the rectangle the page fills."""
    if row["layout"] == "raw":
        with Image.open(extraneous / row["content"]) as picture:
            return picture.convert("RGB"), None
    scene = scene_of(row)
    behind = None
    if row["behind"]:
        with Image.open(extraneous / row["behind"]) as picture:
            behind = picture.convert("RGB")
    if row["layout"] == "empty":
        return empty_desktop(scene, behind), None
    if row["practice"]:
        with Image.open(captures / capture_name(row["practice"], row["page"], scene.content_size)) as picture:
            return compose(scene, picture, behind), scene.content
    if row["terminal"] is not None:
        return compose(scene, terminal(scene.content_size, row["terminal"]), behind), None
    with Image.open(extraneous / row["content"]) as picture:
        return compose(scene, fit(picture, scene.content_size, row["scene"]), behind), None


# ============================================================
# Files
# ============================================================

def read_extraneous(root: Path) -> dict[str, list[tuple[str, tuple[int, int]]]]:
    """Per group folder of root, its pictures as (path relative to root, size)."""
    groups: dict[str, list[tuple[str, tuple[int, int]]]] = {}
    for folder in sorted(path for path in root.iterdir() if path.is_dir()):
        for path in sorted(p for p in folder.iterdir() if p.suffix.lower() in SUFFIXES):
            with Image.open(path) as picture:
                groups.setdefault(folder.name, []).append((f"{folder.name}/{path.name}", picture.size))
    return groups


def read_rows(path: Path) -> list[Row]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def _simulator_steps(url: str, keys: Sequence[str]) -> dict[str, list[int]]:
    with urllib.request.urlopen(urllib.request.Request(f"{url.rstrip('/')}/api/practices.json")) as response:
        practices = {practice["key"]: practice for practice in json.load(response)["practices"]}
    steps: dict[str, list[int]] = {}
    for key in keys:
        if key not in practices or practices[key]["role"] != "sintetica":
            raise ValueError(f"Not a synthetic practice of this simulator: {key}")
        steps[key] = list(practices[key]["availableSteps"])
    return steps


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--url", required=True, help="the running simulator")
    parser.add_argument("--practices", type=Path, required=True, help="one practice key per line")
    parser.add_argument("--extraneous", type=Path, required=True)
    parser.add_argument("--content-only", action="append", default=[], help="prefix of groups that only fill windows")
    parser.add_argument("--per-page", type=int, default=10)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    keys = [line.strip() for line in args.practices.read_text(encoding="utf-8").splitlines() if line.strip()]
    rows = plan(_simulator_steps(args.url, keys), read_extraneous(args.extraneous), per_page=args.per_page,
                content_only=args.content_only, seed=args.seed)
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "examples.jsonl").write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
    (args.out / "captures.json").write_text(json.dumps(captures_of(rows)), encoding="utf-8")
    counts = Counter((row["split"], row["label"]) for row in rows)
    for split in SPLITS:
        print(split, {label: counts[split, label] for label in CLASSES})


if __name__ == "__main__":
    main()
