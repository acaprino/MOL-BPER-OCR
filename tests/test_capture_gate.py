"""A gain on a different frame must never hide a lost page."""
from tools.capture_gate import crop_complete, paired_failures, patch_boxes, summary


def test_a_full_monitor_is_not_a_valid_crop_of_a_free_window():
    page = (90, 150, 1210, 900)
    window = (90, 65, 1210, 900)
    assert crop_complete(window, page, window)
    assert crop_complete(page, page, window)
    assert not crop_complete((0, 0, 1920, 1080), page, window)
    assert not crop_complete((90, 230, 1210, 900), page, window)


def test_one_patch_moves_each_edge_separately_and_never_leaves_the_monitor():
    boxes = patch_boxes((1600, 1000), (100, 100, 1400, 900))
    assert boxes[0] == (100, 100, 1400, 900)
    assert len(set(boxes)) == 9
    for b in boxes[1:]:
        assert sum(abs(a-c) for a,c in zip(b, boxes[0])) == 50
    assert all(0 <= l < r <= 1600 and 0 <= t < b <= 1000
               for l,t,r,b in patch_boxes((1600,1000), (0,0,1600,1000)))


def test_paired_gate_rejects_an_exchange_of_two_correct_frames():
    rows = [{"id": uid, "installed": {"result": a}, "candidate": {"result": b}}
            for uid, a, b in [("A", "correct", "miss"), ("B", "miss", "correct")]]
    assert paired_failures(rows) == ["A"]


def test_paired_gate_rejects_new_unsafe_or_incomplete_captures():
    rows = [{"id": result, "installed": {"result": "miss"}, "candidate": {"result": result}}
            for result in ("wrong", "invalid_crop", "false_capture", "correct")]
    assert paired_failures(rows) == ["wrong", "invalid_crop", "false_capture"]


def test_missing_small_windows_prevents_promotion_even_with_no_regressions():
    obs = dict(raw="correct", after="correct", result="correct")
    row = dict(id="ref", expected="screen 5", share=0.9, reference=True, state="maximized",
               size="1912x1012", theme="scuro", installed=obs, candidate=obs)
    report = summary([row])
    assert not report["passed"]
    assert "small" in report["missing_coverage"]


def test_a_new_lot_cannot_reuse_a_practice_or_an_image_even_with_renamed_files():
    from tools.capture_gate import ensure_independent
    import pytest
    old = dict(id="old", group="case-1", sha256="abc")
    fresh = dict(id="new", group="case-2", sha256="xyz")
    ensure_independent([fresh], [old])
    for key in old:
        with pytest.raises(ValueError):
            ensure_independent([{**fresh, key: old[key]}], [old])


def test_summary_separates_dark_bars_and_preserves_a_shared_unsafe_capture():
    obs = dict(raw="false_capture", after="false_capture", result="false_capture", page="screen 5")
    row = dict(id="negative", expected=None, share=.8, reference=False, state="maximized",
               size="1600x900", theme="scuro", bar="dock", installed=obs, candidate=obs)
    report = summary([row])
    assert report["unsafe"] == ["negative"]
    assert report["counts"]["bar:dock/scuro"]["candidate"]["result_false_capture"] == 1


def test_even_one_new_missed_validation_page_blocks_an_otherwise_clean_independent_run():
    from tools.capture_gate import gate_passes
    runs = {route+"_"+stage: {"passed": True} for route in ("monitor", "window")
            for stage in ("locator", "heads", "worker")}
    assert not gate_passes(runs)
    runs.update(validation_locator={"passed": True}, validation_heads={"regressions": ["lost"]},
                holdout_monitor={"regressions": []}, holdout_window={"regressions": []})
    assert not gate_passes(runs)
    runs["validation_heads"]["regressions"] = []
    assert gate_passes(runs)


def test_a_known_holdout_regression_also_blocks_promotion():
    from tools.capture_gate import gate_passes
    runs = {route+"_"+stage: {"passed": True} for route in ("monitor", "window")
            for stage in ("locator", "heads", "worker")}
    runs.update(validation_locator={"passed": True}, validation_heads={"regressions": []},
                holdout_monitor={"regressions": []}, holdout_window={"regressions": ["lost"]})
    assert not gate_passes(runs)
