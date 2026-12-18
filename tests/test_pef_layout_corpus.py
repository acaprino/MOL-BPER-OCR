"""Contracts for fresh field-reader practices and paired native renders."""
from collections import defaultdict
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "bper-emulator" / "desktop"))
from pef_layout import profiles, views, shapes, expected


def test_observed_states_are_preserved_without_extra_practices() -> None:
    rows = [p for p in profiles() if p["split"] == "train"]
    assert len(rows) == 25
    assert len({p["number"] for p in rows}) == 24
    assert sum(p["state"] == "APP" and p["phase"] == "" for p in rows) == 5
    change = [p for p in rows if p["context"] == "C20"]
    assert [(p["state"], p["phase"]) for p in change] == [("ATT", "IST"), ("LAV", "IST")]
    assert len({p["ndg"] for p in change}) == 1
    assert len({p["practice"] for p in change}) == 1


def test_no_customer_or_credit_can_leak_between_splits() -> None:
    ownership = defaultdict(set)
    for p in profiles():
        assert int(p["number"]) > 89000288
        for member in p["subjects"]:
            if member["ndg"] != "99800000":
                ownership[member["name"]].add(p["split"])
                ownership[member["ndg"]].add(p["split"])
        for item in [*p["fidi"], *p["existingCredits"]]:
            ownership[item["account"][-8:]].add(p["split"])
        ownership[p["number"]].add(p["split"])
    assert all(len(splits) == 1 for splits in ownership.values())


def test_each_split_pairs_the_control_and_two_wide_sizes_and_varies_zoom() -> None:
    for split in ("train", "val", "test"):
        rows = [p for p in profiles() if p["split"] == split]
        assert {k for p in rows for k in views(p)} >= {"p1","p2","p3","p4","p5","p6","p7","p8","note_open"}
        for p in rows:
            assert list(shapes(p))[:5] == [(1912,1012,100), (2560,1440,100), (2880,1620,100),
                                           (1912,1012,90), (1912,1012,110)]
            if p["context"] in ("C16","C17"):
                assert not set(views(p)).intersection({"p5","p6","p7","p8","note_open"})


def test_partial_note_is_not_a_complete_reading() -> None:
    fields = [{"campo":"note_della_richiesta","valore":"Rata 100"}]
    assert not expected("note_open", fields, "Rata 100\nDurata 120")
    assert not expected("p9", fields, "Rata 100")
    assert expected("note_open", fields, "Rata 100") == {"note_della_richiesta":"Rata 100"}


def test_only_first_credit_is_labelled() -> None:
    fields = [{"campo":"importo_euro","valore":value,"riga":row}
              for row,value in [(1,"90.000"),(2,"20.000")]]
    assert expected("p5", fields, "") == {"importo_euro":"90.000"}


def test_generic_credit_tooltip_can_qualify_without_inventing_a_consap_target() -> None:
    from pef_layout import missing_fields
    fields = [{"campo":"tooltip_descrizione_fido","valore":"340170 - M.FOND.PRIVATI"}]
    assert missing_fields(6, fields, False) == []
    assert missing_fields(6, [], False) == ["tooltip_descrizione_fido"]
    assert missing_fields(6, fields, True) == ["tooltip_descrizione_m_consap"]
    assert not expected("p6", fields, "")


def test_mixed_ocr_inside_the_cell_is_ignored_and_ground_truth_survives() -> None:
    from layout_fields import align
    row = dict(id="case", view="p1", sha256="abc", split="val", practice="case", image_size=[120,80],
               fields=[dict(campo="stato", valore="ATT", box=[10,20,50,35]),
                       dict(campo="fase", valore="IST", box=[70,20,100,35])],
               values=dict(stato="ATT", fase="IST"))
    words = [dict(x0=11, y0=20, x1=45, y1=35, text="ATTD"),
             dict(x0=72, y0=20, x1=97, y1=35, text="IST")]
    sample = align(row, dict(id="case", sha256="abc", words=words, in_scope=True))
    assert sample["labels"] == ["IGNORE","fase"]
    assert sample["values"] == {"stato":"ATT","fase":"IST"}
    assert sample["unmatched"] == ["stato"]


def test_second_line_never_labels_a_token_as_the_first_credit() -> None:
    from layout_fields import align
    row = dict(id="case", view="p5", sha256="abc", split="train", practice="case", image_size=[120,80],
               fields=[dict(campo="n_fido", valore="F1", box=[10,20,50,35], riga=1),
                       dict(campo="n_fido", valore="F2", box=[10,50,50,65], riga=2)],
               values=dict(n_fido="F1"))
    words = [dict(x0=11, y0=20, x1=45, y1=35, text="F1"),
             dict(x0=11, y0=50, x1=45, y1=65, text="F2")]
    sample = align(row, dict(id="case", sha256="abc", words=words, in_scope=True))
    assert sample["labels"] == ["n_fido","O"]


def test_paired_score_compares_only_common_values_and_tracks_gains_and_losses() -> None:
    from layout_fields import paired
    cases = [dict(pair="a", shape=shape, values=values, status=status) for shape, values, status in (
        ("1912x1012@100", dict(ndg="123", stato="ATT", fase="IST"), dict(ndg="correct", stato="missing", fase="correct")),
        ("2560x1440@100", dict(ndg="123", stato="ATT"), dict(ndg="wrong", stato="correct")))]
    result = paired(cases, "2560x1440@100")
    assert result == dict(pairs=1, fields=2, control=1, current=1, lost=1, gained=1)


def test_manifest_rejects_a_credit_not_matching_the_practice() -> None:
    import pytest
    from pef_layout import check_values
    with pytest.raises(ValueError, match="n_fido"):
        check_values(next(profiles()), {"n_fido":"F2"})


def test_repeated_list_png_has_one_vote_and_explicit_alias() -> None:
    from layout_manifest import index_images
    rows = [dict(id=view, split="train", eligible=ok, sha256="x", practice="a",
                 values={"ndg":"123"}) for view,ok in (("p1", False), ("p2", True))]
    index_images(rows)
    assert rows[0]["duplicate_of"] == "p2"
    assert not rows[0]["fit"] and rows[1]["fit"]


def test_cross_split_png_is_a_hard_failure() -> None:
    import pytest
    from layout_manifest import index_images
    rows = [dict(id=name, split=name, eligible=True, sha256="x", practice=name,
                 values={"ndg":"123"}) for name in ("train", "val")]
    with pytest.raises(ValueError, match="split"):
        index_images(rows)


def test_native_fractional_scale_rounds_outward() -> None:
    from pef_layout import physical_box
    assert physical_box([1,1,7,9], 1.25) == [1,1,9,12]


def test_random_dimensions_stay_together_across_state_changes() -> None:
    from pef_layout import supplementary
    for split in ("train","val","test"):
        profiles_ = [p for p in profiles() if p["split"] == split]
        sizes = [list(supplementary(p)) for p in profiles_ if p["context"] == "C20"]
        assert sizes[0] == sizes[1]
        assert len({next(supplementary(p)) for p in profiles_}) == len({p["practice"] for p in profiles_})
        assert any(scale == 1.25 for p in profiles_ for _,_,scale in supplementary(p))


def test_visible_state_and_phase_are_paired_in_all_seven_new_combinations() -> None:
    rows = [p for p in profiles() if p["split"]=="train"]
    actual = {(p["typeCode"],p["state"],p["phase"]) for p in rows}
    assert len(actual) == 13
    assert {("BMB","APP",""), ("BMS","APP",""), ("BMM","APP",""), ("BMM","LAV","IST"),
            ("BMS","SOS","IST"), ("BMS","LAV","PRO"), ("BMS","LAV","DEL")} <= actual


def test_sealed_practices_never_enter_a_probe_or_training() -> None:
    from layout_fields import select_rows
    import pytest
    row = dict(id="test", split="test", context="C01", view="p1", fit=True, duplicate_of=None)
    for training in (True,False):
        with pytest.raises(ValueError,match="partition"):
            select_rows([row],training)


def test_wrong_ocr_image_digest_is_rejected() -> None:
    from layout_fields import align
    import pytest
    with pytest.raises(ValueError,match="disagree"):
        align(dict(id="p1",sha256="b"),dict(id="p1",sha256="a"))


def test_pairing_fails_if_a_wider_window_is_given_a_different_amount() -> None:
    from layout_fields import paired
    import pytest
    cases = [dict(pair="a", shape=shape, values=dict(importo_euro=value),status={}) for shape,value in (
        ("1912x1012@100","100"),("2560x1440@100","101"))]
    with pytest.raises(ValueError,match="Different targets"):
        paired(cases,"2560x1440@100")


def test_coverage_counts_combinations_once_per_state_and_reference() -> None:
    from layout_manifest import coverage
    history = {("BMM","ATT","IST")}
    rows = [dict(practice="p", split="train", context="C20", type="BMM", state=state, phase="IST",
                 badge="", observation=obs, scenario="CONSAP", table_reference=table, duplicate_of=None,
                 fit=True, values=dict(stato=state), view="p1")
            for state,obs,table in (("ATT","V08@00:00:46.625","bassa"),("LAV","V08@00:16:58.312","alta"))]
    table = coverage(rows,history)
    assert [(r["Stato"],r["Terna nel train precedente"]) for r in table] == [("ATT","sì"),("LAV","no")]


def test_invented_phase_and_non_target_fields_have_their_own_counts() -> None:
    from layout_fields import report_predictions
    row = dict(id="one", shape="1912x1012@100", view="p1", pair="first", bucket="1400-1999",
               aspect="1.6-1.9", state="APP", values=dict(stato="APP"))
    sample = dict(id="one", unmatched=[], in_scope=True, values=dict(stato="APP"))
    report = report_predictions([sample], [row], [dict(stato="APP",fase="IST")])
    assert report["groups"]["all"]["correct"] == 1
    assert report["blank_phase"] == dict(checked=1, invented=1)
    assert report["extra_fields"] == {"fase":1}


def test_reassigning_roles_cannot_create_a_lost_digit() -> None:
    from layout_fields import explain_errors
    words = [dict(x0=10, y0=12, x1=60, y1=27, text="1235",row=0)]
    sample = dict(words=words, values=dict(ndg="1236"), labels=["IGNORE"], unmatched=["ndg"])
    assert explain_errors(sample,dict(ndg="wrong")) == {"ndg":"unaligned"}
    sample.update(values=dict(ndg="1235"),labels=["ndg"],unmatched=[])
    assert explain_errors(sample,dict(ndg="missing")) == {"ndg":"recovered_from_roles"}


def test_common_comparison_uses_the_same_visible_values_even_when_columns_merge() -> None:
    from layout_fields import common_scores
    rows = [dict(shape=shape, pair="a", status=outcomes, diagnostics={})
            for shape,outcomes in (("x",dict(ndg="correct",tipo="correct")),
                                   ("y",dict(ndg="correct",fase="wrong")),
                                   ("z",dict(ndg="missing",tipo="correct")))]
    result = common_scores(rows,["x","y","z"])
    assert result["fields"] == 1
    assert result["scores"]["x"]["correct"] == 1
    assert result["scores"]["y"].get("wrong",0) == 0
    assert result["scores"]["z"]["missing"] == 1


def test_reader_comparison_reports_a_loss_even_when_the_total_score_improves() -> None:
    from layout_fields import compare_readings
    values = {"n_fido": "F2", "rapporto": "123", "tipo_op": "Nuova"}
    base = dict(id="one", shape="2880x1620@100", values=values, pair="a", blank_phase_reported=False)
    before = dict(base, status=dict(n_fido="missing", rapporto="correct", tipo_op="wrong"))
    after = dict(base, status=dict(n_fido="correct", rapporto="wrong", tipo_op="correct"))
    delta = compare_readings([before], [after])
    assert delta["by_shape"]["2880x1620@100"] == {"retained": 0, "gained": 2, "lost": 1, "unresolved": 0}
    assert delta["losses"] == [{"id": "one", "field": "rapporto"}]


def test_reader_comparison_refuses_a_moved_target() -> None:
    import pytest
    from layout_fields import compare_readings
    row = dict(id="one", shape="2880x1620@100", values={"n_fido": "F1"}, pair="a",
               status={"n_fido": "correct"}, blank_phase_reported=False)
    with pytest.raises(ValueError):
        compare_readings([row], [dict(row, values={"n_fido": "F2"})])


def test_reader_comparison_keeps_false_phases_outside_the_visible_denominator() -> None:
    from layout_fields import compare_readings
    row = dict(id="one", shape="1912x1012@100", values={"stato": "APP"}, pair="a",
               status={"stato": "correct"}, blank_phase_reported=False)
    delta = compare_readings([row], [dict(row, blank_phase_reported=True)])
    assert delta["invented_phases"] == ["one"]
    assert delta["all"]["retained"] == 1
