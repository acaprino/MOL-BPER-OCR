"""Which application a screen shows, which of its pages and which phase, read from its OCR text (ADR 0050).

A screen is named by what it shows, wherever it is drawn: inside a browser, a terminal emulator or a program of its
own, at any size. An application is a set of marks, the labels its screens always carry; a page is a set of marks of
its own; a phase is the heading above the page's step in a column of headings and steps. The rules are data
(assets/workflow.json): another application, a terminal screen or a document, is more data and no code.

A mark shows when a line of the reading begins with it and the mark ends at a word. A long mark tolerates a misread
letter; a short one is read exactly, because four letters leave no room to tell "FIDI" from "FIDO". A screen that
two applications claim, or two pages of one application, is not named: the caller sends it to review.

Standard library only: the reader process imports it.
"""

from __future__ import annotations

import unicodedata
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from difflib import SequenceMatcher
from statistics import median
from typing import Any

from text_views import Line, line_bottom, line_top

FUZZY_MARK_LENGTH = 8  # a shorter mark is read exactly
MARK_RATIO = 0.85  # "Nota della richicsta" is the mark "Nota della richiesta"
# The nearest known label names a line of the column of phases, and a line near none is unknown. The heading of the
# open phase is read in pieces under its marker ("lsttor»", "lstor" for Istruttoria), so a phase name asks less than
# a step, which reads no worse than "Elenco Scge5" while a link below reads as near as ">Gestione Documentale".
PHASE_NAME_RATIO = 0.6
STEP_LABEL_RATIO = 0.7
COLUMN_TOLERANCE = 1.5  # how far a line may start from the column's left edge, in line heights
ICON_GLYPHS = 2  # an icon before a label is read as one or two characters at the start of its line
_MISREADS = str.maketrans({"l": "i", "1": "i", "|": "i", "0": "o"})  # glyphs the OCR swaps


# ============================================================
# Rules
# ============================================================


@dataclass(frozen=True)
class TextRule:
    """Marks a screen shows: every one of `all`, at least `min_any` of `any`, none of `none`."""

    all: tuple[str, ...] = ()
    any: tuple[str, ...] = ()
    min_any: int = 1
    none: tuple[str, ...] = ()


@dataclass(frozen=True)
class PageRule:
    step: str
    rule: TextRule
    navigator_step: str | None = None  # the label of the page's step in the column of phases


@dataclass(frozen=True)
class PhaseRule:
    """A column under `heading` lists phases by `names`, and under the open ones their `steps`."""

    heading: str
    names: tuple[str, ...]
    steps: tuple[str, ...] = ()


@dataclass(frozen=True)
class ApplicationRule:
    id: str
    shows: TextRule
    pages: tuple[PageRule, ...] = ()
    phase: PhaseRule | None = None


@dataclass(frozen=True)
class ScreenIdentity:
    application: str | None = None
    page: str | None = None
    phase: str | None = None


# ============================================================
# Reading the rules
# ============================================================


def read_application(application_id: str, data: Any) -> ApplicationRule:
    """The rules of one application from its catalogue entry. Refuses a rule that cannot tell a screen."""
    _keys(data, {"shows"}, {"pages", "phase"})
    phase = _read_phase(data["phase"]) if "phase" in data else None
    pages = tuple(_read_page(page, phase) for page in _list(data.get("pages", [])))
    if len({page.step.casefold() for page in pages}) != len(pages):
        raise ValueError("Two recognition rules name the same page")
    return ApplicationRule(application_id, _read_rule(data["shows"]), pages, phase)


def _read_rule(data: Any) -> TextRule:
    _keys(data, set(), {"all", "any", "min_any", "none"})
    rule = TextRule(_marks(data.get("all", [])), _marks(data.get("any", [])), data.get("min_any", 1),
                    _marks(data.get("none", [])))
    if not rule.all and not rule.any:
        raise ValueError("A recognition rule needs a mark the screen shows")
    if type(rule.min_any) is not int or not 1 <= rule.min_any <= max(len(rule.any), 1) or (
            "min_any" in data and not rule.any):
        raise ValueError("min_any counts the marks of 'any'")
    return rule


def _read_page(data: Any, phase: PhaseRule | None) -> PageRule:
    _keys(data, {"step", "shows"}, {"navigator_step"})
    step = data.get("navigator_step")
    if step is not None and (phase is None or fold(_mark(step)) not in {fold(known) for known in phase.steps}):
        raise ValueError("navigator_step is not a step of the phase rule")
    return PageRule(_mark(data["step"]), _read_rule(data["shows"]), step)


def _read_phase(data: Any) -> PhaseRule:
    _keys(data, {"heading", "names"}, {"steps"})
    names = _marks(data["names"])
    if not names:
        raise ValueError("A phase rule needs the names of the phases")
    return PhaseRule(_mark(data["heading"]), names, _marks(data.get("steps", [])))


def _keys(data: Any, required: set[str], optional: set[str]) -> None:
    if not isinstance(data, dict) or not required <= set(data) or not set(data) <= required | optional:
        raise ValueError(f"Expected an object with {sorted(required)} and at most {sorted(optional)}")


def _list(value: Any) -> list[Any]:
    if not isinstance(value, list):
        raise ValueError("Expected an array")
    return value


def _mark(value: Any) -> str:
    if not isinstance(value, str) or not fold(value):
        raise ValueError("Expected non-empty text")
    return value.strip()


def _marks(value: Any) -> tuple[str, ...]:
    return tuple(_mark(mark) for mark in _list(value))


# ============================================================
# Reading a screen
# ============================================================


def identify(lines: Sequence[Line], applications: Sequence[ApplicationRule]) -> ScreenIdentity:
    """The application the OCR lines of a screen show, with its page and phase where the text names them."""
    texts = [fold(str(line.get("text") or "")) for line in lines]
    shown = [application for application in applications if _satisfied(application.shows, texts)]
    if len(shown) != 1:
        return ScreenIdentity()
    application = shown[0]
    pages = [page for page in application.pages if _satisfied(page.rule, texts)]
    page = pages[0] if len(pages) == 1 else None
    phase = None
    if (page is None and not pages) or (page is not None and page.navigator_step):
        phase = _phase(lines, texts, application.phase, page.navigator_step if page else None)
    return ScreenIdentity(application.id, page.step if page else None, phase)


def fold(text: str) -> str:
    """Text as the rules compare it: no case, no accents, single spaces, and the glyphs the OCR swaps as one."""
    plain = unicodedata.normalize("NFKD", text.casefold())
    plain = "".join(char for char in plain if not unicodedata.combining(char))
    return " ".join(plain.translate(_MISREADS).split())


def _satisfied(rule: TextRule, texts: Sequence[str]) -> bool:
    return (all(_shows(mark, texts) for mark in rule.all)
            and (not rule.any or sum(_shows(mark, texts) for mark in rule.any) >= rule.min_any)
            and not any(_shows(mark, texts) for mark in rule.none))


def _shows(mark: str, texts: Sequence[str]) -> bool:
    folded = fold(mark)
    return any(_begins_with(text, folded) for text in texts)


def _begins_with(text: str, mark: str) -> bool:
    """Whether a folded line begins with a folded mark, also after the glyph of an icon ("82 Elenco Pratiche")."""
    first, _, rest = text.partition(" ")
    return _begins(text, mark) or (len(first) <= ICON_GLYPHS and _begins(rest, mark))


def _begins(text: str, mark: str) -> bool:
    if text.startswith(mark) and _word_ends(text, len(mark)):
        return True
    if len(mark) < FUZZY_MARK_LENGTH:
        return False
    return any(_word_ends(text, end) and _ratio(mark, text[:end]) >= MARK_RATIO
               for end in range(len(mark) - 2, min(len(mark) + 2, len(text)) + 1))


def _word_ends(text: str, end: int) -> bool:
    return end == len(text) or not text[end].isalnum()


def _ratio(first: str, second: str) -> float:
    return SequenceMatcher(None, first, second, autojunk=False).ratio()


# ============================================================
# Phase
# ============================================================


def _phase(lines: Sequence[Line], texts: Sequence[str], rule: PhaseRule | None, step: str | None) -> str | None:
    """The phase whose open block lists `step`; without a step, the only phase that lists any.

    The column is read top down: a phase heading opens a block, the steps under it belong to it, and a line that is
    neither opens a block of no phase, so a heading the catalogue does not know never hands its steps to the phase
    above. A step two blocks list has no phase: the text does not say which one is on screen.
    """
    if rule is None:
        return None
    names = {fold(name): name for name in rule.names}
    steps = {fold(known) for known in rule.steps}
    blocks: list[tuple[str | None, set[str]]] = []
    for text in _column(lines, texts, fold(rule.heading), names):
        phase_ratio, phase = _nearest(text, names)
        step_ratio, known = _nearest(text, steps)
        if phase_ratio >= max(step_ratio, PHASE_NAME_RATIO):
            blocks.append((names[phase], set()))
        elif step_ratio < STEP_LABEL_RATIO:
            blocks.append((None, set()))
        elif blocks:
            blocks[-1][1].add(known)
    wanted = fold(step) if step else None
    holding = [name for name, listed in blocks if (wanted in listed if wanted else listed)]
    return holding[0] if len(holding) == 1 else None


def _column(lines: Sequence[Line], texts: Sequence[str], heading: str, names: dict[str, str]) -> list[str]:
    """The lines of the column of phases, top down, letters only: those below its heading that start where it does.

    When the heading is not read, two phase names read well give the column's left edge and its top.
    """
    anchors = [line for line, text in zip(lines, texts) if _begins_with(text, heading)]
    if not anchors:
        anchors = [line for line, text in zip(lines, texts) if _nearest(text, names)[0] >= MARK_RATIO]
        if len(anchors) < 2:
            return []
    left = median(_left(line) for line in anchors)
    reach = COLUMN_TOLERANCE * median(line_bottom(line) - line_top(line) for line in anchors)
    top = min(line_top(line) for line in anchors)
    column = [(line_top(line), text) for line, text in zip(lines, texts)
              if abs(_left(line) - left) <= reach and line_top(line) >= top and not _begins_with(text, heading)]
    return [" ".join("".join(char if char.isalnum() else " " for char in text).split())
            for _top, text in sorted(column)]


def _nearest(text: str, labels: Iterable[str]) -> tuple[float, str]:
    return max(((_ratio(text, label), label) for label in labels), default=(0.0, ""))


def _left(line: Line) -> float:
    box = line["box"]
    if isinstance(box[0], Sequence):
        return min(float(point[0]) for point in box)
    return float(box[0])
