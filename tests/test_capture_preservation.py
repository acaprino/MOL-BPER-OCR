"""Preservation is a comparison over time, separate from a promotion decision."""

import pytest


def _frame(uid: str, result: str, area: float = .65, crop: int = 0) -> dict:
    observation = dict(result=result, page="screen 1" if result == "correct" else None,
                       crop=[0, crop, 1560, 960], head="screen 1" if result == "correct" else None)
    return dict(id=uid, expected="screen 1", state="free", share=area, reference=False, size="1560x960",
                theme="chiaro", installed=observation, candidate=observation.copy())


def _report(*rows: dict) -> dict:
    return dict(installed="same", candidate="experiment", manifest="A", runs={"monitor_heads": {"rows": rows}})


def test_an_extra_small_window_cannot_compensate_for_a_lost_medium_window() -> None:
    from tools.capture_preservation import compare

    before = _report(_frame("medium", "correct"), _frame("tiny", "miss", .3))
    after = _report(_frame("tiny", "correct", .3), _frame("medium", "miss"))
    report = compare(before, after)
    assert not report["preserved"]
    assert report["runs"]["monitor_heads"]["candidate"]["regressions"] == ["medium"]


def test_a_changed_valid_crop_blocks_preservation_even_if_the_page_is_correct() -> None:
    from tools.capture_preservation import compare

    report = compare(_report(_frame("large", "correct", .8)), _report(_frame("large", "correct", .8, 1)))
    assert not report["preserved"]
    assert report["runs"]["monitor_heads"]["installed"]["changed_valid_crops"] == ["large"]


def test_a_new_false_capture_in_the_candidate_alone_is_reported() -> None:
    from tools.capture_preservation import compare

    previous, current = _frame("covered", "reject"), _frame("covered", "reject")
    previous["expected"] = current["expected"] = None
    current["candidate"].update(result="false_capture", page="screen 5")
    report = compare(_report(previous), _report(current))
    assert not report["preserved"]
    assert report["runs"]["monitor_heads"]["installed"]["regressions"] == []
    assert report["runs"]["monitor_heads"]["candidate"]["regressions"] == ["covered"]


def test_a_recovered_sidebar_does_not_change_the_other_valid_crops() -> None:
    from tools.capture_preservation import compare

    before = _report(_frame("panel", "miss", .88), _frame("wide", "correct", .9))
    after = _report(_frame("panel", "correct", .88), _frame("wide", "correct", .9))
    report = compare(before, after)
    assert report["preserved"]
    assert report["runs"]["monitor_heads"]["installed"]["recovered"] == ["panel"]


@pytest.mark.parametrize("difference", ["manifest", "installed", "route", "duplicate", "missing", "label"])
def test_cannot_compare_unmatched_evidence(difference: str) -> None:
    from tools.capture_preservation import compare

    before, after = (_report(_frame("screen", "correct")) for _ in range(2))
    if difference in ("manifest", "installed"):
        after[difference] = "changed"
    elif difference == "route":
        after["runs"]["window_heads"] = after["runs"].pop("monitor_heads")
    elif difference == "label":
        after["runs"]["monitor_heads"]["rows"][0]["expected"] = None
    else:
        after["runs"]["monitor_heads"]["rows"] *= 2 if difference == "duplicate" else 0
    with pytest.raises(ValueError):
        compare(before, after)


def test_preservation_pngs_are_separate_from_all_older_lots() -> None:
    from tools.capture_gate import ROOT, digest, ensure_independent, records

    parent = ROOT / "data/pef-beta"
    folder, rows = records("fresh", parent / "preserve-probe")
    for old in ("capture-probe", "session-probe", "compact-probe"):
        ensure_independent(rows, records("fresh", parent / old)[1])
    assert len({r["group"] for r in rows}) == 9
    for row in rows:
        assert digest(folder / row["file"]) == row["sha256"]


def test_confirmation_is_independent_of_the_cases_used_to_debug_the_menu() -> None:
    from tools.capture_gate import ROOT, digest, ensure_independent, records

    parent = ROOT / "data/pef-beta"
    folder, rows = records("fresh", parent / "confirm-probe")
    for old in ("capture-probe", "session-probe", "compact-probe", "preserve-probe"):
        ensure_independent(rows, records("fresh", parent / old)[1])
    assert len({r["group"] for r in rows}) == 7
    assert {r["theme"] for r in rows if r["window_state"] == "panel"} == {"chiaro", "scuro"}
    for row in rows:
        assert digest(folder / row["file"]) == row["sha256"]


def test_final_panel_controls_cover_both_name_lengths_independently() -> None:
    from tools.capture_gate import ROOT, digest, ensure_independent, records
    from tools.desktop_multiapp import CASES, identity_keys
    from capture_probe import confirmation_profiles, panel_profiles, profiles

    parent = ROOT / "data/pef-beta"
    folder, rows = records("fresh", parent / "panel-probe")
    for old in ("capture-probe", "session-probe", "compact-probe", "preserve-probe", "confirm-probe"):
        ensure_independent(rows, records("fresh", parent / old)[1])
    previous = list(CASES.values()) + [p for p, *_ in confirmation_profiles()]
    for options in ({}, {"session_check": True}, {"compact_check": True}, {"preserve_check": True}):
        previous.extend(p for p, *_ in profiles(**options))
    known = {key for practice in previous for key in identity_keys(practice)}
    for practice, *_ in panel_profiles():
        assert not known.intersection(identity_keys(practice))
        known.update(identity_keys(practice))
        assert {r["page"] for r in rows if r["group"] == practice["key"]} == {1, 2, 3, 4, "empty", "menu"}
    assert {r["label"] for r in rows if r["page"] == 1} == {"pef_altra", "elenco_pratiche"}
    for row in rows:
        assert digest(folder / row["file"]) == row["sha256"]


def test_frozen_list_checks_pair_two_valid_views_and_two_vetoes_at_each_size() -> None:
    from capture_probe import confirmation_profiles, list_profiles, panel_profiles, profiles
    from tools.capture_gate import ROOT, digest, ensure_independent, records
    from tools.desktop_multiapp import CASES, identity_keys

    parent = ROOT / "data/pef-beta"
    folder, rows = records("fresh", parent / "list-probe")
    for old in ("capture-probe", "session-probe", "compact-probe", "preserve-probe", "confirm-probe", "panel-probe"):
        ensure_independent(rows, records("fresh", parent / old)[1])
    previous = list(CASES.values()) + [p for f in (confirmation_profiles, panel_profiles) for p, *_ in f()]
    for options in ({}, {"session_check": True}, {"compact_check": True}, {"preserve_check": True}):
        previous.extend(p for p, *_ in profiles(**options))
    known = {key for practice in previous for key in identity_keys(practice)}
    assert len(rows) == 16
    for practice, mode, size, seed, _ in list_profiles():
        assert not known.intersection(identity_keys(practice))
        known.update(identity_keys(practice))
        subset = [r for r in rows if r["group"] == practice["key"]]
        assert {r["page"]: r["label"] for r in subset} == {
            1: "elenco_pratiche", 2: "elenco_pratiche", "empty": "pef_altra", "menu": "pef_altra"}
        for row in subset:
            # The reference viewport is rendered in a maximized host.
            state = "maximized" if mode == "reference" else mode
            assert (row["window_state"], row["monitor"], row["seed"]) == (state, list(size), seed)
            assert digest(folder / row["file"]) == row["sha256"]
