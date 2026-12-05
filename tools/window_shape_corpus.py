"""Contract of the window-shape test set: native emulator screenshots at the window shapes an operator can have.

The router was trained on one viewport (tools/emulator_hd_corpus.py). This set captures the same emulator states
(bper-emulator/capture_training_archive.cjs --window-shape) with the browser laying the page out natively at each
shape, so the error of the router and of the offline extraction per shape is measurable. The test set holds the
control and test practices; a model trains on the training set (SHAPES_TRAIN_MARKER), which the same reader serves.

Two families of shapes. ``named`` shapes are the windows operators have (maximized Chrome on common monitors, restored
windows, browser zoom, Windows scaling, and the trained 1912 x 1012 control); every practice is captured at each.
``random`` shapes are drawn per practice from a seed derived from the practice key: three sizes each, device scale 1,
so the set also samples window sizes nobody listed. Version 2 adds the random family, two named shapes and the DOM
truth (valori.csv) of every practice screenshot; version 1 (emulator-shapes-v1) stays on the volume as captured.

The random lots (CONTROL_LOT, TEST_LOT) are captured after the emulator's 7/8 fix, one role each: every practice at
six sizes planned across five width strata and three proportions (lot_viewports), and at the control shape, the
column every size's states are checked against. The test lot is sealed: the reader refuses it unless unsealed.
CONTROL_SMALL_LOT holds the control practices at windows under 1400 px wide only (SMALL_LOT_WIDTHS), three sizes each,
with the same control column.
"""

from __future__ import annotations

import dataclasses
import hashlib
import itertools
import json
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from tools.content_labels import DROPPED, apply_labels, read_labels
from tools.dino_router_benchmark import REJECTS, SPLIT_OF_ROLE, Example, emulator_label
from tools.emulator_hd_corpus import HD_SIZES, ROLES, _read_csv

SHAPES_ROOT = "/recvol/emulator-shapes-v2"
SHAPES_MARKER = {"source": "bper-emulator-window-shapes", "version": 2}
# The training set: the training practices at every named shape and their own random sizes, each state also scrolled
# to the bottom where the window scrolls it. Same tables and reader; its own marker keeps its practices out of the
# test set and the test set's practices out of it.
SHAPES_TRAIN_ROOT = "/recvol/emulator-shapes-train-v1"
SHAPES_TRAIN_MARKER = {"source": "bper-emulator-window-shapes-train", "version": 1}


# The random lots: each practice gets one size in every width stratum and one more, so each stratum holds a fifth of
# the sizes. Widths from 3500 px are a stratum of their own; under the 2100 px height cap no window there is
# narrower than 1.667, so that stratum has no size below 1.6.
LOT_SIZES_PER_PRACTICE = 6
LOT_WIDTHS = {"<1400": (1024, 1399), "1400-1999": (1400, 1999), "2000-2799": (2000, 2799),
              "2800-3499": (2800, 3499), ">=3500": (3500, 3840)}
# The small lot: windows under 1400 px wide only, from the random family's 1024 px floor, in two strata.
SMALL_LOT_WIDTHS = {"1024-1199": (1024, 1199), "1200-1399": (1200, 1399)}


@dataclass(frozen=True)
class RandomLot:
    root: str
    marker: dict[str, object]
    role: str  # the one role its practices have
    salt: str  # seeds its sizes: a new lot draws new ones
    widths: dict[str, tuple[int, int]] = dataclasses.field(default_factory=lambda: LOT_WIDTHS)  # its width strata


CONTROL_LOT = RandomLot("/recvol/emulator-shapes-control-random-v1",
                        {"source": "bper-emulator-window-shapes-control-random", "version": 1}, "controllo",
                        "window-shape-control-random-v1")
TEST_LOT = RandomLot("/recvol/emulator-shapes-test-random-v1",
                     {"source": "bper-emulator-window-shapes-test-random", "version": 1}, "test",
                     "window-shape-test-random-v1")
CONTROL_SMALL_LOT = RandomLot("/recvol/emulator-shapes-control-small-v1",
                              {"source": "bper-emulator-window-shapes-control-small", "version": 1}, "controllo",
                              "window-shape-control-small-v1", SMALL_LOT_WIDTHS)
RANDOM_LOTS = (CONTROL_LOT, TEST_LOT, CONTROL_SMALL_LOT)
SEALED = (TEST_LOT.marker,)  # read only for the single measurement of a frozen candidate (ADR 0027)
# Per lot, written once: the preregistration, the OCR lines, the embeddings and the measurement of the frozen candidate.
LOT_MEASURE = "/recvol/shape-router-v2/lot-measure-v2"  # v1 holds a control rehearsal only
MARKERS = (SHAPES_MARKER, SHAPES_TRAIN_MARKER, *(lot.marker for lot in RANDOM_LOTS))
TOP, BOTTOM = "top", "bottom"  # the #stage position a screen was captured at
HOME_KIND = "home"
HOME_DIR = "home"  # the Home page belongs to no practice: its files sit beside the practices of a shape
NAMED, RANDOM = "named", "random"
OUTCOMES = ("TRASCRITTO", "VUOTO", "PARZIALE")  # what the DOM judge writes (capture_training_archive.cjs)
# The states shot over their page's base view: Elenco scrolled right (view 2) and the tooltips.
BASE_VIEW = {"elenco-esteso": "elenco-base", "elenco-tip-tipo": "elenco-base", "elenco-tip-b": "elenco-base",
             "fidi-tip-6": "fidi-base", "fidi-tip-7": "fidi-base", "fidi-tip-8": "fidi-base"}
WHOLE_TABLE = "elenco-esteso"  # equal to its base view, the whole Elenco table fits: view 1, not a lost state


@dataclass(frozen=True)
class WindowShape:
    viewport: tuple[int, int]  # CSS pixels given to the browser
    scale: float  # device scale factor: browser zoom or Windows display scaling
    pixels: tuple[int, int]  # the PNG Chrome writes, measured on Modal


# Maximized Chrome: the monitor minus the 48 px taskbar and Chrome's 87 px tab and address strip (measured on a
# 1920 x 1200 monitor: 1920 x 1065). Browser zoom Z on a maximized 1920 x 1080 window: CSS viewport = pixels / Z with
# device scale Z. Windows scaling S: CSS viewport = 1920 x 1080 / S minus the taskbar and strip in CSS px.
SHAPES: dict[str, WindowShape] = {
    "control": WindowShape(HD_SIZES["wide"], 1.0, HD_SIZES["wide"]),  # the trained shape
    "max-1280x1024": WindowShape((1280, 889), 1.0, (1280, 889)),
    "max-1366x768": WindowShape((1366, 633), 1.0, (1366, 633)),
    "max-1600x900": WindowShape((1600, 765), 1.0, (1600, 765)),
    "max-1920x1080": WindowShape((1920, 945), 1.0, (1920, 945)),
    "max-1920x1200": WindowShape((1920, 1065), 1.0, (1920, 1065)),
    "max-2560x1440": WindowShape((2560, 1305), 1.0, (2560, 1305)),
    "max-3840x2160": WindowShape((3840, 2025), 1.0, (3840, 2025)),  # a 4K monitor at 100 % scaling
    "win-1700x1050": WindowShape((1684, 955), 1.0, (1684, 955)),  # the restored window rejected on Elenco Soggetti
    "win-1280x720": WindowShape((1280, 720), 1.0, (1280, 720)),  # a restored window's viewport
    "zoom-90": WindowShape((2133, 1050), 0.9, (1920, 945)),
    "zoom-110": WindowShape((1745, 859), 1.1, (1920, 945)),
    "dpi-125": WindowShape((1536, 729), 1.25, (1920, 911)),
}

# The random family: uniform width and height, redrawn until the proportion is one a browser window can have.
RANDOM_PER_PRACTICE = 3
RANDOM_WIDTHS = (1024, 3840)
RANDOM_HEIGHTS = (600, 2100)
RANDOM_ASPECTS = (1.2, 2.6)
_RANDOM_SHAPE = re.compile(r"random-(\d+)x(\d+)")
LOT_ASPECTS = {"<1.6": (1.2, 1.6), "1.6-1.9": (1.6, 1.9), ">1.9": (1.9, 2.6)}  # the aspect_bucket ranges
_MAX_DRAWS = 10_000


@dataclass(frozen=True)
class ShapeScreen:
    id: str
    shape: str
    family: str
    practice: str  # empty for the Home page
    role: str  # empty for the Home page
    kind: str
    scroll: str  # TOP, or BOTTOM for a training state captured again at the bottom of a scrolling page
    label: str | None  # None for a state the router benchmark does not label (it still has extraction truth)
    file: str
    size: tuple[int, int]
    sha256: str


def _uniform(digest: bytes, low: int, high: int) -> int:
    return low + int.from_bytes(digest, "big") % (high - low + 1)


def random_viewports(practice: str) -> list[tuple[int, int]]:
    """The practice's random window sizes. sha256 of the key, so every machine and Python version draws the same."""
    sizes: list[tuple[int, int]] = []
    draw = 0
    while len(sizes) < RANDOM_PER_PRACTICE:
        digest = hashlib.sha256(f"window-shape:{practice}:{draw}".encode()).digest()
        draw += 1
        size = _uniform(digest[:8], *RANDOM_WIDTHS), _uniform(digest[8:16], *RANDOM_HEIGHTS)
        if RANDOM_ASPECTS[0] <= size[0] / size[1] <= RANDOM_ASPECTS[1] and size not in sizes:
            sizes.append(size)
    return sizes


def _salted(salt: str, *parts: object) -> bytes:
    return hashlib.sha256(":".join(map(str, (salt, *parts))).encode()).digest()


def _lot_aspects(bounds: tuple[int, int]) -> list[str]:
    """The proportions a window of the width stratum can have within the random height range."""
    low, high = bounds
    widest, narrowest = high / RANDOM_HEIGHTS[0], low / RANDOM_HEIGHTS[1]
    return [name for name, (a, b) in LOT_ASPECTS.items() if a < widest and narrowest < b]


def _lot_slots(practices: list[str], salt: str,
               widths: dict[str, tuple[int, int]]) -> list[tuple[str, int, str, str]]:
    """(practice, slot, width stratum, proportion) of every size of a lot.

    Each practice has a slot in every stratum and one more, spread over the strata in salted order. Proportions are
    dealt one slot at a time to the least used one the stratum allows, the most constrained stratum first and the
    others in turn, so the lot's proportions come out even and so do each stratum's.
    """
    strata = list(widths)
    order = sorted(practices, key=lambda practice: _salted(salt, "order", practice))
    slots: dict[str, list[tuple[str, int]]] = {stratum: [] for stratum in strata}
    for index, practice in enumerate(order):
        for slot, stratum in enumerate([*strata, strata[index % len(strata)]]):
            slots[stratum].append((practice, slot))
    for found in slots.values():
        found.sort(key=lambda entry: _salted(salt, "slot", *entry))
    constrained = [stratum for stratum in strata if len(_lot_aspects(widths[stratum])) < len(LOT_ASPECTS)]
    free = [stratum for stratum in strata if stratum not in constrained]
    sequence = [(stratum, entry) for stratum in constrained for entry in slots[stratum]]
    sequence += [(stratum, entry) for row in itertools.zip_longest(*(slots[stratum] for stratum in free))
                 for stratum, entry in zip(free, row) if entry is not None]
    used: Counter[str] = Counter()
    used_in: Counter[tuple[str, str]] = Counter()
    planned = []
    for stratum, (practice, slot) in sequence:
        aspect = min(_lot_aspects(widths[stratum]), key=lambda name: (
            used[name], used_in[stratum, name], _salted(salt, "aspect", practice, slot, name)))
        used[aspect] += 1
        used_in[stratum, aspect] += 1
        planned.append((practice, slot, stratum, aspect))
    return planned


def _lot_size(salt: str, practice: str, slot: int, bounds: tuple[int, int], aspect: str,
              taken: set[tuple[int, int]]) -> tuple[int, int]:
    """A window of the stratum and proportion, drawn from the salt, that no other slot of the lot has."""
    (low, high), (a, b) = bounds, LOT_ASPECTS[aspect]
    for draw in range(_MAX_DRAWS):
        digest = _salted(salt, "size", practice, slot, draw)
        width = _uniform(digest[:8], low, high)
        size = width, round(width / (a + (b - a) * int.from_bytes(digest[8:16], "big") / 2**64))
        if (RANDOM_HEIGHTS[0] <= size[1] <= RANDOM_HEIGHTS[1] and aspect_bucket(size) == aspect
                and RANDOM_ASPECTS[0] <= size[0] / size[1] <= RANDOM_ASPECTS[1] and size not in taken):
            return size
    raise ValueError(f"No {bounds} x {aspect} window drawn for {practice} slot {slot}")


def lot_viewports(practices: list[str], salt: str,
                  widths: dict[str, tuple[int, int]] = LOT_WIDTHS) -> dict[str, list[tuple[int, int]]]:
    """Each practice's sizes in a random lot, one per width stratum and one more (six over LOT_WIDTHS): sha256 of
    the salt, so every machine draws the same."""
    sizes: dict[str, list[tuple[int, int]]] = {practice: [] for practice in sorted(practices)}
    taken: set[tuple[int, int]] = set()
    for practice, slot, stratum, aspect in sorted(_lot_slots(practices, salt, widths)):
        size = _lot_size(salt, practice, slot, widths[stratum], aspect, taken)
        taken.add(size)
        sizes[practice].append(size)
    return sizes


def random_shape(size: tuple[int, int]) -> str:
    return f"random-{size[0]}x{size[1]}"


def random_shapes(practices: list[str]) -> dict[str, list[str]]:
    """Each random shape of the practices with the practices drawn at it (two practices may draw one size)."""
    found: dict[str, list[str]] = {}
    for practice in sorted(practices):
        for size in random_viewports(practice):
            found.setdefault(random_shape(size), []).append(practice)
    return found


def shape_family(shape: str) -> str:
    if shape in SHAPES:
        return NAMED
    if _RANDOM_SHAPE.fullmatch(shape):
        return RANDOM
    raise ValueError(f"Unknown window shape: {shape}")


def shape_spec(shape: str) -> WindowShape:
    """A named shape, or a random one read from its id: device scale 1, so the PNG is the viewport."""
    if shape_family(shape) == NAMED:
        return SHAPES[shape]
    width, height = (int(part) for part in _RANDOM_SHAPE.fullmatch(shape).groups())
    return WindowShape((width, height), 1.0, (width, height))


def expected_shapes(practices: list[str]) -> dict[str, set[str]]:
    """Every shape of the set with the practices captured at it: all of them at a named shape, theirs at a random."""
    return {**{shape: set(practices) for shape in SHAPES},
            **{shape: set(found) for shape, found in random_shapes(practices).items()}}


def _lot_of(marker: dict[str, object]) -> RandomLot | None:
    return next((lot for lot in RANDOM_LOTS if lot.marker == marker), None)


def contract_shapes(marker: dict[str, object], practices: list[str]) -> dict[str, set[str]]:
    """The shapes a set with this marker holds and the practices at each: expected_shapes for the shape sets, the
    control column and each practice's planned sizes for a random lot."""
    lot = _lot_of(marker)
    if lot is None:
        return expected_shapes(practices)
    planned = lot_viewports(practices, lot.salt, lot.widths)
    return {"control": set(practices),
            **{random_shape(size): {practice} for practice, found in planned.items() for size in found}}


def width_bucket(width: int) -> str:
    return "<1400" if width < 1400 else "1400-1999" if width < 2000 else "2000-2799" if width < 2800 else ">=2800"


def lot_width_bucket(width: int) -> str:
    """width_bucket with widths from 3500 px cut apart, as the random lots are planned and scored."""
    return next(name for name, (low, high) in LOT_WIDTHS.items() if width <= high or name == ">=3500")


def aspect_bucket(size: tuple[int, int]) -> str:
    ratio = size[0] / size[1]
    return "<1.6" if ratio < 1.6 else "1.6-1.9" if ratio <= 1.9 else ">1.9"


def output_path(name: str, root: str) -> Path:
    """outputs/<set>/<name>.json for a published set, outputs/<test set>/<name>-<root name>.json for a smoke root."""
    outputs = Path(__file__).resolve().parents[1] / "outputs"
    if root in (SHAPES_ROOT, SHAPES_TRAIN_ROOT, *(lot.root for lot in RANDOM_LOTS)):
        return outputs / PurePosixPath(root).name / f"{name}.json"
    return outputs / PurePosixPath(SHAPES_ROOT).name / f"{name}-{PurePosixPath(root).name}.json"


def shape_label(kind: str) -> str | None:
    """The router's expected answer: the corpus label of the state, a reject for the Home page."""
    return REJECTS[0] if kind == HOME_KIND else emulator_label(kind)


def screen_file(shape: str, practice: str, stem: str) -> str:
    return f"{shape}/{practice or HOME_DIR}/{stem}.png"


def _read_marker(root: Path) -> dict[str, object]:
    marker = root / "corpus.json"
    found = json.loads(marker.read_text(encoding="utf-8")) if marker.is_file() else None
    if found not in MARKERS:
        raise ValueError(f"Missing window-shape emulator provenance: {marker}")
    return found


def set_roles(marker: dict[str, object]) -> set[str]:
    """The training set holds training practices only; the test set control and test practices; a random lot its
    own role."""
    if (lot := _lot_of(marker)) is not None:
        return {lot.role}
    return {"addestramento"} if marker == SHAPES_TRAIN_MARKER else set(ROLES) - {"addestramento"}


def read_shape_roles(root: Path) -> dict[str, str]:
    allowed = set_roles(_read_marker(root))
    roles: dict[str, str] = {}
    for row in _read_csv(root / "pratiche.csv"):
        practice, role = row["Pratica"], row["Ruolo"]
        if practice in roles or role not in allowed or practice == HOME_DIR:
            raise ValueError(f"Invalid or duplicate practice role for this set: {practice} ({role})")
        roles[practice] = role
    return roles


def home_shapes(marker: dict[str, object], shapes: list[str]) -> set[str]:
    """Where the set has a Home page. The training set has it at its random sizes only: Home shows no practice, so at
    a named shape it would be the very image the test set holds."""
    return {shape for shape in shapes if marker != SHAPES_TRAIN_MARKER or shape_family(shape) == RANDOM}


def _base_view_duplicates(screens: list[ShapeScreen]) -> list[ShapeScreen]:
    """States whose image is their page's base view at the same shape, practice and scroll, byte for byte.

    The one image shows the base view, so it is scored once, as that view (the team's rule for ADR 0049). When the
    whole Elenco table fits the window, scrolling it right changes nothing: view 1. A tooltip shot equal to its base
    shows no tooltip: a state the window could not show, reported with the dropped states. The duplicate keeps its row
    in schermate.csv; readers leave it out.
    """
    base = {(s.shape, s.practice, s.scroll, s.kind, s.sha256) for s in screens if s.kind in BASE_VIEW.values()}
    return [s for s in screens
            if s.kind in BASE_VIEW and (s.shape, s.practice, s.scroll, BASE_VIEW[s.kind], s.sha256) in base]


def _read_screens(root: Path, unseal: bool = False) -> list[ShapeScreen]:
    """Every screen of the published set, refusing a foreign marker, role, shape, family or size, and a sealed set
    unless ``unseal``."""
    marker = _read_marker(root)
    if marker in SEALED and not unseal:
        raise ValueError(f"The set is sealed until the single measurement of a frozen candidate: {root}")
    roles = read_shape_roles(root)
    scrolls = {TOP, BOTTOM} if marker == SHAPES_TRAIN_MARKER else {TOP}
    screens: list[ShapeScreen] = []
    seen: set[str] = set()
    practices_by_shape: dict[str, set[str]] = {}
    homes: set[str] = set()
    for row in _read_csv(root / "schermate.csv"):
        screen, shape, family, practice, kind = row["Schermata"], row["Forma"], row["Famiglia"], row["Pratica"], row["Vista"]
        size = int(row["Larghezza"]), int(row["Altezza"])
        stem = screen.rsplit("/", 1)[-1]
        if screen in seen or row["File"] != screen_file(shape, practice, stem) or f"{screen}.png" != row["File"]:
            raise ValueError(f"Invalid or duplicate screen: {screen}")
        if family != shape_family(shape) or shape_spec(shape).pixels != size:
            raise ValueError(f"Unexpected window shape for {screen}: {shape} {family} {size}")
        if not (practice in roles if practice else kind == HOME_KIND):
            raise ValueError(f"Screen outside the set's practices: {screen}")
        if row["Scorrimento"] not in scrolls:
            raise ValueError(f"Unexpected scroll position for {screen}: {row['Scorrimento']}")
        seen.add(screen)
        if practice:
            practices_by_shape.setdefault(shape, set()).add(practice)
        else:
            homes.add(shape)
        screens.append(ShapeScreen(screen, shape, family, practice, roles.get(practice, ""), kind, row["Scorrimento"],
                                   shape_label(kind), row["File"], size, row["SHA256"]))
    expected = contract_shapes(marker, list(roles))
    if practices_by_shape != expected or homes != home_shapes(marker, list(expected)):
        raise ValueError("The set's shapes, practices or Home pages differ from the contract")
    return screens


def read_shape_corpus(root: Path, labels: Path | None = None, unseal: bool = False) -> list[ShapeScreen]:
    """The screens the measurements score: every screen of the set but the states that are their base view's image.

    With ``labels``, the set's tools/content_labels.py manifest (sets captured before the emulator's 7/8 fix), each
    row-labelled Fidi tooltip takes its content label and a tooltip that fills no field is left out."""
    screens = _read_screens(root, unseal)
    duplicates = {s.id for s in _base_view_duplicates(screens)}
    content = {} if labels is None else apply_labels(
        ((s.file, s.sha256, s.kind, s.label) for s in screens), read_labels(labels, _read_marker(root)))
    return [dataclasses.replace(s, label=content.get(s.file, s.label)) for s in screens
            if s.id not in duplicates and content.get(s.file) != DROPPED]


def read_shape_values(root: Path, unseal: bool = False) -> dict[str, list[dict[str, str]]]:
    """The DOM truth of each scored practice screenshot: canonical field, value and outcome, as valori.csv holds
    them."""
    every = _read_screens(root, unseal)
    duplicates = {s.id for s in _base_view_duplicates(every)}
    screens = {s.id for s in every if s.practice}
    values: dict[str, list[dict[str, str]]] = {}
    seen: set[tuple[str, str]] = set()
    for row in _read_csv(root / "valori.csv"):
        screen, field, outcome = row["Schermata"], row["Chiave"], row["Esito"]
        if screen not in screens or outcome not in OUTCOMES or (screen, field) in seen or not field:
            raise ValueError(f"Invalid truth row: {screen} {field} {outcome}")
        if (outcome == "VUOTO") == bool(row["Valore"]):
            raise ValueError(f"Outcome disagrees with its value: {screen} {field} {outcome}")
        seen.add((screen, field))
        if screen not in duplicates:
            values.setdefault(screen, []).append({"field": field, "value": row["Valore"], "outcome": outcome})
    return values


def read_shape_dropped(root: Path, unseal: bool = False) -> list[dict[str, str]]:
    """The states a window could not show (escluse.csv, and tooltip shots that show no tooltip): reported beside the
    scores, never scored."""
    roles = read_shape_roles(root)
    dropped = [{"shape": s.shape, "practice": s.practice, "kind": s.kind, "scroll": s.scroll}
               for s in _base_view_duplicates(_read_screens(root, unseal)) if s.kind != WHOLE_TABLE]
    for row in _read_csv(root / "escluse.csv"):
        shape, practice = row["Forma"], row["Pratica"]
        shape_family(shape)  # refuses a shape outside the contract
        if practice not in roles:
            raise ValueError(f"Dropped state of a practice outside the set: {shape} {practice}")
        dropped.append({"shape": shape, "practice": practice, "kind": row["Vista"], "scroll": row["Scorrimento"]})
    return dropped


def shape_examples(screens: list[ShapeScreen], shape: str) -> list[Example]:
    """One shape's practice screens as router benchmark rows; the Home page belongs to no split and stays out."""
    return [Example(s.file, s.label, SPLIT_OF_ROLE[s.role], s.practice, s.size)
            for s in screens if s.shape == shape and s.practice and s.label is not None]
