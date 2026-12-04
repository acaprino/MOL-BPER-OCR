"""Header signature: OCR-free comparison of the practice identity strip of PEF detail views."""

import csv
import itertools
import json
from pathlib import Path
from typing import Dict, Iterator, List, Optional, Tuple

import numpy as np
import pytest
from PIL import Image

from header_signature import (
    HeaderSignature,
    header_signature,
    same_practice,
    signature_from_string,
    signature_to_string,
)

DATASET = Path(__file__).resolve().parents[1] / "data" / "dataset"

# Practices whose screenshots are pixel-stable: every page was captured without
# being resampled in between, as a live capture session is. The other practices
# of the archive were captured through a viewer scaled differently for each
# screenshot; their pages may compare as different, which costs a verification,
# and they are only held to "never the same as another practice".
PIXEL_STABLE_PRACTICES = frozenset({
    "51185037", "51350695", "51531667", "51659595", "51800301", "52060489", "52062600", "52067184",
    "52068422", "52080223", "52102599", "52126316", "52130861", "52135039", "52136040",
})

# Screens of those practices that cannot be confirmed as the same practice:
# one captured at another zoom level, one slightly lossy. Both must abstain.
NOT_CONFIRMABLE_SCREENS = frozenset({"51800301/soggetti-01", "52060489/note-01"})

# Two practices drawn at the same scale (90% zoom), used to build a practice of
# the same customer with another number. The box is given from the right edge
# of the NDG bar: 46 columns hold the eight digits, 7 columns the last digit.
CUSTOMER_SCREEN = "52068422/soggetti-01"
CUSTOMER_BAR_RIGHT, CUSTOMER_LINE_TOP = 1060, 337
DONOR_SCREEN = "52102599/soggetti-01"
DONOR_BAR_RIGHT, DONOR_LINE_TOP = 1059, 336
LINE_HEIGHT = 19
NUMBER_OVERHANG = 4
WHOLE_NUMBER_COLUMNS = 46
LAST_DIGIT_COLUMNS = 7

Screen = Dict[str, str]


def _screens() -> List[Screen]:
    with open(DATASET / "schermate.csv", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle, delimiter=";"))


def _open(screen: str) -> Image.Image:
    return Image.open(DATASET / "pratiche" / f"{screen}.png").convert("RGB")


def _practice(screen: str) -> str:
    return screen.split("/")[0]


def _with_number_of_donor(columns: int) -> Image.Image:
    """The customer's page with the last `columns` of the practice number taken from the donor."""
    image = _open(CUSTOMER_SCREEN)
    donor_right = DONOR_BAR_RIGHT + NUMBER_OVERHANG
    box = _open(DONOR_SCREEN).crop(
        (donor_right - columns, DONOR_LINE_TOP, donor_right, DONOR_LINE_TOP + LINE_HEIGHT))
    image.paste(box, (CUSTOMER_BAR_RIGHT + NUMBER_OVERHANG - columns, CUSTOMER_LINE_TOP))
    return image


@pytest.fixture(scope="module")
def screens() -> List[Screen]:
    return _screens()


@pytest.fixture(scope="module")
def signatures(screens: List[Screen]) -> Dict[str, Optional[HeaderSignature]]:
    """One signature per archive screenshot, computed once."""
    return {row["Schermata"]: header_signature(_open(row["Schermata"])) for row in screens}


def _pairs(
    signatures: Dict[str, Optional[HeaderSignature]], *, same: bool,
) -> Iterator[Tuple[str, str]]:
    shown = [screen for screen, signature in signatures.items() if signature is not None]
    for first, second in itertools.combinations(shown, 2):
        if (_practice(first) == _practice(second)) == same:
            yield first, second


# ------------------------------------------------- where a signature exists

def test_every_elenco_soggetti_page_has_a_signature(
    screens: List[Screen], signatures: Dict[str, Optional[HeaderSignature]],
) -> None:
    missing = [row["Schermata"] for row in screens
               if row["Pagina"] == "soggetti" and signatures[row["Schermata"]] is None]
    assert missing == []


def test_practice_list_pages_have_no_signature(
    screens: List[Screen], signatures: Dict[str, Optional[HeaderSignature]],
) -> None:
    found = [row["Schermata"] for row in screens
             if row["Pagina"] == "elenco" and signatures[row["Schermata"]] is not None]
    assert found == []


def test_detail_views_scrolled_past_the_strip_have_no_signature(
    screens: List[Screen], signatures: Dict[str, Optional[HeaderSignature]],
) -> None:
    scrolled = [row["Schermata"] for row in screens if row["Variante"] == "basso"]
    assert scrolled, "the archive holds scrolled detail views"
    assert [screen for screen in scrolled if signatures[screen] is not None] == []


def test_scheda_privati_pages_have_no_signature(
    screens: List[Screen], signatures: Dict[str, Optional[HeaderSignature]],
) -> None:
    found = [row["Schermata"] for row in screens
             if row["Pagina"] == "scheda-privati" and signatures[row["Schermata"]] is not None]
    assert found == []


def test_blank_image_has_no_signature() -> None:
    assert header_signature(Image.new("RGB", (1920, 1080), "white")) is None


def test_noise_image_has_no_signature() -> None:
    rng = np.random.default_rng(7)
    coarse = Image.fromarray(rng.integers(0, 256, (27, 48, 3), dtype=np.uint8))
    assert header_signature(coarse.resize((1920, 1080), Image.Resampling.BICUBIC)) is None


def test_document_with_navy_bars_has_no_signature() -> None:
    rng = np.random.default_rng(7)
    page = np.full((1080, 1920, 3), 255, dtype=np.uint8)
    for y in range(60, 1000, 22):
        page[y:y + 9, 200:200 + int(rng.integers(600, 1500))] = 30
    for y in (120, 164, 300, 344):  # stacked table headers in the PEF navy
        page[y:y + 23, 300:1200] = (0, 38, 99)
    assert header_signature(Image.fromarray(page)) is None


def test_strip_without_text_has_no_signature() -> None:
    image = _open(CUSTOMER_SCREEN)
    image.paste((255, 255, 255), (330, CUSTOMER_LINE_TOP, CUSTOMER_BAR_RIGHT + 10, CUSTOMER_LINE_TOP + LINE_HEIGHT))
    assert header_signature(image) is None


# ------------------------------------------------- same practice

def test_pages_of_one_practice_compare_as_same_on_pixel_stable_captures(
    signatures: Dict[str, Optional[HeaderSignature]],
) -> None:
    not_same = [
        (first, second)
        for first, second in _pairs(signatures, same=True)
        if _practice(first) in PIXEL_STABLE_PRACTICES
        and not {first, second} & NOT_CONFIRMABLE_SCREENS
        and same_practice(signatures[first], signatures[second]) is not True
    ]
    assert not_same == []


def test_pages_of_one_practice_never_compare_as_different_on_pixel_stable_captures(
    signatures: Dict[str, Optional[HeaderSignature]],
) -> None:
    different = [
        (first, second)
        for first, second in _pairs(signatures, same=True)
        if _practice(first) in PIXEL_STABLE_PRACTICES
        and same_practice(signatures[first], signatures[second]) is False
    ]
    assert different == []


def test_same_practice_at_another_zoom_is_not_comparable(
    signatures: Dict[str, Optional[HeaderSignature]],
) -> None:
    verdict = same_practice(signatures["51800301/soggetti-01"], signatures["51800301/gestione-fidi-01"])
    assert verdict is None


def test_window_moved_by_a_few_pixels_compares_as_same() -> None:
    image = _open(CUSTOMER_SCREEN)
    moved = Image.new("RGB", (image.width + 10, image.height + 10), "white")
    moved.paste(image, (3, 2))
    assert same_practice(header_signature(image), header_signature(moved)) is True


def test_window_narrowed_by_a_scrollbar_compares_as_same() -> None:
    image = _open(CUSTOMER_SCREEN)
    narrowed = image.crop((0, 0, image.width - 17, image.height))
    assert same_practice(header_signature(image), header_signature(narrowed)) is True


# ------------------------------------------------- different practices

def test_no_pair_of_different_practices_compares_as_same(
    signatures: Dict[str, Optional[HeaderSignature]],
) -> None:
    same = [(first, second) for first, second in _pairs(signatures, same=False)
            if same_practice(signatures[first], signatures[second]) is True]
    assert same == []


def test_different_practices_at_the_same_scale_compare_as_different(
    signatures: Dict[str, Optional[HeaderSignature]],
) -> None:
    def scale(screen: str) -> Tuple[int, int]:
        signature = signatures[screen]
        assert signature is not None
        return signature.bar_width, signature.bars_height

    same_scale = [(first, second) for first, second in _pairs(signatures, same=False)
                  if scale(first) == scale(second)]
    assert len(same_scale) > 1000, "the archive holds many practices at the same scale"
    not_different = [(first, second) for first, second in same_scale
                     if same_practice(signatures[first], signatures[second]) is not False]
    assert not_different == []


def test_same_customer_with_another_practice_number_compares_as_different(
    signatures: Dict[str, Optional[HeaderSignature]],
) -> None:
    other_number = header_signature(_with_number_of_donor(WHOLE_NUMBER_COLUMNS))
    assert other_number is not None
    pages = [screen for screen, signature in signatures.items()
             if _practice(screen) == _practice(CUSTOMER_SCREEN) and signature is not None]
    assert len(pages) >= 5
    assert [page for page in pages if same_practice(signatures[page], other_number) is not False] == []


def test_one_replaced_digit_of_the_practice_number_compares_as_different(
    signatures: Dict[str, Optional[HeaderSignature]],
) -> None:
    other_digit = header_signature(_with_number_of_donor(LAST_DIGIT_COLUMNS))
    assert other_digit is not None
    pages = [screen for screen, signature in signatures.items()
             if _practice(screen) == _practice(CUSTOMER_SCREEN) and signature is not None]
    assert [page for page in pages if same_practice(signatures[page], other_digit) is not False] == []


def test_missing_signature_is_not_comparable(
    signatures: Dict[str, Optional[HeaderSignature]],
) -> None:
    assert same_practice(None, signatures[CUSTOMER_SCREEN]) is None


# ------------------------------------------------- serialization

def test_signature_survives_a_json_round_trip(
    signatures: Dict[str, Optional[HeaderSignature]],
) -> None:
    signature = signatures[CUSTOMER_SCREEN]
    assert signature is not None
    stored = json.loads(json.dumps({"header": signature_to_string(signature)}))["header"]
    assert signature_from_string(stored) == signature


@pytest.mark.parametrize("text", ["", "hs1.1.2", "hs1.730.40.15.254.16.708.AAAA", "not.a.signature.at.all.x.y.z"])
def test_corrupt_serialized_signature_is_refused(text: str) -> None:
    with pytest.raises(ValueError):
        signature_from_string(text)
