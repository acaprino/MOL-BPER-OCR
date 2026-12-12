from pathlib import Path

import pytest

from tools.content_labels import DROPPED, Relabel, write_labels
from tools.dino_router_benchmark import EMULATOR_LABELS, calibrate, emulator_label, route_metrics, routing_examples
from tools.emulator_hd_corpus import HD_MARKER, HDScreen


def test_screens_follow_their_emulator_practice_split() -> None:
    screens = [
        HDScreen(f"{practice}/{kind}", practice, role, f"{kind}.png", kind, (1912, 1012))
        for practice, role in (("sim-01", "addestramento"), ("sim-02", "controllo"), ("sim-03", "test"))
        for kind in EMULATOR_LABELS
    ]

    assert {(row.group, row.split) for row in routing_examples(screens)} == {
        ("sim-01", "train"), ("sim-02", "calibration"), ("sim-03", "test"),
    }


def test_only_evidenze_tooltip_has_the_screen_three_label() -> None:
    assert emulator_label("elenco-tip-b") == "3"
    assert emulator_label("elenco-tip-tipo") is None
    assert emulator_label("elenco-distractor-bm") is None


def test_presence_errors_are_distinguished_from_wrong_page() -> None:
    report = route_metrics(["6", "7", "8", "altro-bper", "altro-bper"], ["5", "7", None, "4", None])
    assert report["correct_page"] == 1
    assert report["false_rejects"] == 1
    assert report["false_accepts"] == 1
    assert report["by_label"]["6"]["predictions"] == {"5": 1}


def test_calibration_prefers_rejecting_an_ambiguous_window_when_errors_tie() -> None:
    threshold = calibrate(["5", "6", "altro-bper", "altro-bper"], [0.8, 0.3, 0.3, 0.1])
    assert 0.3 < threshold <= 0.8


def _hd_screens() -> list[HDScreen]:
    """Every labelled state for three practices per split, captured before the 7/8 fix: 7/8 named by their row."""
    return [HDScreen(f"{practice}/{kind}", practice, role, f"pratiche/{practice}/{kind}.png", kind, (1912, 1012),
                     f"sha-{practice}-{kind}")
            for role in ("addestramento", "controllo", "test") for index in range(3)
            for practice in [f"{role[:3]}-{index}"] for kind in EMULATOR_LABELS]


def _hd_labels(tmp_path: Path, screens: list[HDScreen], new: dict[str, str]) -> Path:
    """Content labels for every 7/8 frame: the row label unless ``new`` names another for its file."""
    rows = {"fidi-tip-7": "7", "fidi-tip-8": "8"}
    frames = [Relabel(s.file, s.sha256, rows[s.kind], new.get(s.file, rows[s.kind])) for s in screens if s.kind in rows]
    write_labels(tmp_path / "labels.json", HD_MARKER, frames)
    return tmp_path / "labels.json"


def test_routes_a_row_seven_frame_that_shows_the_mortgage_as_view_eight(tmp_path: Path) -> None:
    screens = _hd_screens()
    moved = "pratiche/con-0/fidi-tip-7.png"

    examples = routing_examples(screens, _hd_labels(tmp_path, screens, {moved: "8"}))

    assert [row.label for row in examples if row.file == moved] == ["8"]


def test_leaves_out_a_guarantee_tooltip_that_fills_no_field_from_the_routing_examples(tmp_path: Path) -> None:
    screens = _hd_screens()
    dropped = "pratiche/tes-1/fidi-tip-8.png"

    examples = routing_examples(screens, _hd_labels(tmp_path, screens, {dropped: DROPPED}))

    assert dropped not in {row.file for row in examples}
    assert len(examples) == len(screens) - 1


def test_refuses_routing_labels_that_miss_a_row_labelled_frame(tmp_path: Path) -> None:
    screens = _hd_screens()
    labels = _hd_labels(tmp_path, [s for s in screens if s.file != "pratiche/add-2/fidi-tip-7.png"], {})

    with pytest.raises(ValueError, match="content label"):
        routing_examples(screens, labels)
