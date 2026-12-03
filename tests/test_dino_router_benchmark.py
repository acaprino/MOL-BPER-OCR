from tools.dino_router_benchmark import EMULATOR_LABELS, calibrate, emulator_label, route_metrics, routing_examples
from tools.emulator_hd_corpus import HDScreen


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
