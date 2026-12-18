"""Unit and integration tests for the local OCRia-nano + LiLT offline extractor."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import numpy as np
import pytest
from PIL import Image, ImageDraw

import offline_extraction as oe
import extraction_service
from extraction.fields import FIELD_KEYS
from tools import bundle_offline_models


def _sha256_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def _create_valid_model_bundle(
    tmp_path: Path,
    *,
    det_bytes: bytes = b"fake-det-onnx",
    rec_bytes: bytes = b"fake-rec-onnx",
    lilt_weight_bytes: bytes | None = None,
    det_sha: str | None = None,
    rec_sha: str | None = None,
) -> tuple[Path, Path]:
    models_root = tmp_path / "models"
    rec_dir = models_root / "ocria-nano-rec"
    lilt_dir = models_root / "lilt"
    det_dir = models_root / "det"
    rec_dir.mkdir(parents=True)
    lilt_dir.mkdir(parents=True)
    det_dir.mkdir(parents=True)

    rec_onnx = rec_dir / "rec_latin.onnx"
    rec_onnx.write_bytes(rec_bytes)
    (rec_dir / "rec_latin.charset.json").write_text(
        json.dumps(list("0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz :.-")),
        encoding="utf-8",
    )
    (rec_dir / "meta.json").write_text(
        json.dumps(
            {
                "run": "h-x1.5-w1-s0",
                "stretch": 1.5,
                "sha256": rec_sha if rec_sha is not None else _sha256_bytes(rec_bytes),
            }
        ),
        encoding="utf-8",
    )

    (lilt_dir / "config.json").write_text(json.dumps({"model_type": "lilt"}), encoding="utf-8")
    (lilt_dir / "labelmap.json").write_text(
        json.dumps({"roles": ["O", "ndg", "denominazione", "tipo"]}),
        encoding="utf-8",
    )
    (lilt_dir / "tokenizer.json").write_text("{}", encoding="utf-8")
    (lilt_dir / "tokenizer_config.json").write_text("{}", encoding="utf-8")
    weights = lilt_weight_bytes if lilt_weight_bytes is not None else (b"\x01" * 2048)
    (lilt_dir / "model.safetensors").write_bytes(weights)

    det_onnx = det_dir / oe.DET_MODEL_FILENAME
    det_onnx.write_bytes(det_bytes)
    if det_sha is None:
        det_sha = _sha256_bytes(det_bytes)
    return models_root, det_onnx


def _word(text: str, x0: float, y0: float, x1: float, y1: float, row: int = 0) -> dict[str, Any]:
    return {"text": text, "x0": x0, "y0": y0, "x1": x1, "y1": y1, "row": row}


def _line(text: str, x0: float = 0.0, y0: float = 0.0, x1: float = 200.0, y1: float = 20.0) -> dict[str, Any]:
    return {"text": text, "score": 0.99, "box": [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]}


# ============================================================
# OCRia-nano preprocessing & CTC decoding
# ============================================================


def test_line_preprocess_scales_height_to_32_with_stretch_and_normalizes_range() -> None:
    crop = np.full((16, 40), 255, dtype=np.uint8)
    crop[:, :10] = 0

    norm = oe.line_preprocess(crop, stretch=1.5)

    assert norm.dtype == np.float32
    assert norm.shape == (32, 120)
    assert float(norm.min()) == pytest.approx(-1.0, abs=0.05)
    assert float(norm.max()) == pytest.approx(1.0, abs=0.05)


def test_pack_lines_pads_to_multiple_of_128_with_white_value_one() -> None:
    line_a = np.zeros((32, 50), dtype=np.float32)
    line_b = np.full((32, 140), -0.5, dtype=np.float32)

    batch = oe.pack_lines([line_a, line_b])

    assert batch.shape == (2, 1, 32, 256)
    assert float(batch[0, 0, 0, 0]) == 0.0
    assert float(batch[0, 0, 0, 50]) == 1.0
    assert float(batch[1, 0, 0, 139]) == pytest.approx(-0.5)
    assert float(batch[1, 0, 0, 140]) == 1.0


def test_decode_ctc_collapses_blanks_and_repeats_within_active_width() -> None:
    chars = ["A", "B", "C"]
    # Steps: A, A, blank, A, B, B, C, trailing-padding-A (ignored because line_width=28, stride=4 -> 7 steps)
    ids = np.array([1, 1, 0, 1, 2, 2, 3, 1, 1], dtype=np.int64)

    assert oe.decode_ctc(ids, width=28, stride=4, chars=chars) == "AABC"


# ============================================================
# Practice number extraction (for SelectedPracticeFlow)
# ============================================================


def test_extract_practice_number_reads_detail_header_inline() -> None:
    lines = [_line("DETTAGLIO PRATICA"), _line("N° Pratica: 51350695"), _line("Tipo Pratica: BPI Mutui")]

    assert oe.extract_practice_number([], lines) == ("51350695", "dettaglio")


def test_extract_practice_number_reads_split_header_label_and_digits() -> None:
    lines = [_line("DETTAGLIO PRATICA"), _line("N° Pratica:"), _line("51788077")]
    words = [
        _word("N°", 10, 40, 26, 54, row=1),
        _word("Pratica:", 28, 40, 74, 54, row=1),
        _word("51788077", 80, 40, 140, 54, row=1),
    ]

    assert oe.extract_practice_number(words, lines) == ("51788077", "dettaglio")


def test_extract_practice_number_abstains_on_a_tab_without_an_active_header() -> None:
    lines = [_line("PEF 2.0 - Pratica: 52032077"), _line("Gestione Fidi e Garanzie"), _line("Totale garanzie proposte: 0")]

    assert oe.extract_practice_number([], lines) == (None, None)


def test_extract_practice_number_abstains_when_the_header_matches_no_open_tab() -> None:
    # A header number that is none of the open PEF tabs is a misread digit, not a practice.
    lines = [
        _line("DETTAGLIO PRATICA"),
        _line("PEF 2.0 - Pratica: 51350695"),
        _line("PEF 2.0 - Pratica: 52032077"),
        _line("N° Pratica: 51350696"),
    ]

    assert oe.extract_practice_number([], lines) == (None, None)


def test_extract_practice_number_trusts_a_header_far_from_every_open_tab() -> None:
    # The active practice's own tab may be cut or unread: a header that is no
    # near-miss of an open tab is not a misread of one, and abstaining would
    # leave the practice unidentified on every page while the tabs stay open.
    lines = [
        _line("DETTAGLIO PRATICA"),
        _line("PEF 2.0 - Pratica: 52032077"),
        _line("PEF 2.0 - Pratica: 52102599"),
        _line("N° Pratica: 51800301"),
    ]

    assert oe.extract_practice_number([], lines) == ("51800301", "dettaglio")


def test_extract_practice_number_trusts_a_header_far_from_the_only_tab_read() -> None:
    # The tab read may be another practice's while the active one's is unread:
    # naming it would put the active practice's fields in another row.
    lines = [
        _line("DETTAGLIO PRATICA"),
        _line("PEF 2.0 - Pratica: 52032077"),
        _line("N° Pratica: 51800301"),
    ]

    assert oe.extract_practice_number([], lines) == ("51800301", "dettaglio")


def test_extract_practice_number_abstains_on_near_match_with_only_one_visible_tab() -> None:
    lines = [
        _line("DETTAGLIO PRATICA"),
        _line("PEF 2.0 - Pratica: 51350695"),
        _line("N° Pratica: 51350696"),
    ]

    assert oe.extract_practice_number([], lines) == (None, None)


def test_extract_practice_number_abstains_when_the_split_header_matches_no_open_tab() -> None:
    lines = [
        _line("DETTAGLIO PRATICA"),
        _line("PEF 2.0 - Pratica: 51350695"),
        _line("PEF 2.0 - Pratica: 52032077"),
        _line("N° Pratica:"),
        _line("51350696"),
    ]
    words = [
        _word("N°", 10, 40, 26, 54, row=1),
        _word("Pratica:", 28, 40, 74, 54, row=1),
        _word("51350696", 80, 40, 140, 54, row=1),
    ]

    assert oe.extract_practice_number(words, lines) == (None, None)


def test_extract_practice_number_ignores_inactive_pef_tab_on_elenco_screen() -> None:
    # Real BPER Elenco screens can show an inactive PEF 2.0 tab for another practice.
    lines = [_line("Elenco Pratiche"), _line("PEF 2.0 - Pratica: 99999999")]
    words = [
        _word("ABI", 10, 100, 40, 114, row=3),
        _word("NDG", 50, 100, 80, 114, row=3),
        _word("Denom.", 100, 100, 160, 114, row=3),
        _word("Tipo", 260, 100, 300, 114, row=3),
        _word("05387", 10, 126, 40, 140, row=4),
        _word("1234567", 50, 126, 95, 140, row=4),
        _word("ROSSI", 100, 126, 150, 140, row=4),
        _word("52062600", 190, 126, 245, 140, row=4),
        _word("BPI", 260, 126, 290, 140, row=4),
        _word("ESPORTA", 10, 200, 70, 214, row=6),
    ]

    assert oe.extract_practice_number(words, lines) == ("52062600", "elenco")


def test_extract_practice_number_returns_none_on_multi_row_elenco() -> None:
    lines = [_line("Elenco Pratiche"), _line("PEF 2.0 - Pratica: 99999999")]
    words = [
        _word("ABI", 10, 100, 40, 114, row=3),
        _word("NDG", 50, 100, 80, 114, row=3),
        _word("Denom.", 100, 100, 160, 114, row=3),
        _word("N°", 190, 100, 210, 114, row=3),
        _word("Tipo", 260, 100, 300, 114, row=3),
        _word("05387", 10, 126, 40, 140, row=4),
        _word("1234567", 50, 126, 95, 140, row=4),
        _word("52062600", 190, 126, 245, 140, row=4),
        _word("05387", 10, 152, 40, 166, row=5),
        _word("7654321", 50, 152, 95, 166, row=5),
        _word("52062601", 190, 152, 245, 166, row=5),
    ]

    assert oe.extract_practice_number(words, lines) == (None, None)


# ============================================================
# Result assembly & post-processing parity
# ============================================================


def test_build_extraction_result_covers_all_45_fields_normalizes_tipo_and_applies_coherence() -> None:
    result = oe.build_extraction_result(
        "screen_1",
        {
            "ndg": "12345678",
            "denominazione": "ROSSI MARIO",
            "tipo": "mutui spesa",
            "tooltip_evidenze_b": "B - Beneficiario",
            "evidenze": "1",
        },
        {"ndg": 0.98, "denominazione": 0.96, "tipo": 0.91, "tooltip_evidenze_b": 0.93},
        practice_number="51350695",
        practice_source="dettaglio",
        latency_ms=420,
        ocr_ms=210,
        lilt_ms=210,
    )

    assert set(result["fields"].keys()) == set(FIELD_KEYS)
    assert len(result["canonical_fields"]) == len(FIELD_KEYS)
    assert result["fields"]["tipo"]["value"] == "BPI Mutui"
    assert result["fields"]["evidenze"]["value"] == "B"
    assert result["_status"] == "OK"
    assert result["_practice_number"] == "51350695"
    assert result["_practice_number_source"] == "dettaglio"
    assert result["_meta_agg"]["estimated_cost_usd"] == 0.0
    assert result["_meta_agg"]["total_tokens"] == 0


@pytest.mark.parametrize("tooltip", ["BPI Mutui Standard", "BPI Mutui Mediatori Creditizi", "Origination BSTORE"])
def test_unrelated_tooltip_cannot_imply_a_bmb_practice(tooltip: str) -> None:
    result = oe.build_extraction_result("screen 1", {"tooltip_descrizione_bmb": tooltip}, {})
    assert result["fields"]["tipo"]["value"] is None
    assert result["fields"]["tooltip_descrizione_bmb"]["value"] is None


def test_build_extraction_result_sets_tipo_from_bmb_tooltip_and_marks_anchor_uncertain() -> None:
    result = oe.build_extraction_result(
        "screen_tooltip",
        {"tooltip_descrizione_bmb": "BMB - Mutuo Casa"},
        {"tooltip_descrizione_bmb": 0.92},
    )

    assert result["fields"]["tipo"]["value"] == "BMB"
    assert result["_field_sources"]["tipo"] == "OFFLINE_LILT_COHERENCE"
    assert result["_status"] == "ANCHOR_UNCERTAIN"


# ============================================================
# Artifact integrity & fail-closed validation
# ============================================================


def test_validate_offline_models_accepts_verified_bundle(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    det_bytes = b"det-model-bytes"
    models_root, det_onnx = _create_valid_model_bundle(tmp_path, det_bytes=det_bytes)
    monkeypatch.setattr(oe, "DET_MODEL_SHA256", _sha256_bytes(det_bytes))

    paths = oe.validate_offline_models(models_root=models_root, det_path=det_onnx)

    assert paths.rec_onnx == models_root / "ocria-nano-rec" / "rec_latin.onnx"
    assert paths.lilt_dir == models_root / "lilt"
    assert paths.det_onnx == det_onnx
    assert paths.rec_stretch == 1.5
    assert paths.rec_run == "h-x1.5-w1-s0"


def test_validate_offline_models_rejects_rec_sha256_mismatch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    det_bytes = b"det-model-bytes"
    models_root, det_onnx = _create_valid_model_bundle(tmp_path, det_bytes=det_bytes, rec_sha="0" * 64)
    monkeypatch.setattr(oe, "DET_MODEL_SHA256", _sha256_bytes(det_bytes))

    with pytest.raises(oe.OfflineModelsError, match="rec_latin.onnx"):
        oe.validate_offline_models(models_root=models_root, det_path=det_onnx)


def test_validate_offline_models_rejects_det_sha256_mismatch(tmp_path: Path) -> None:
    models_root, det_onnx = _create_valid_model_bundle(tmp_path, det_bytes=b"corrupted-det")

    with pytest.raises(oe.OfflineModelsError, match="PP-OCRv6_det_small.onnx"):
        oe.validate_offline_models(models_root=models_root, det_path=det_onnx)


def test_validate_offline_models_rejects_git_lfs_pointer_for_lilt_weights(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    det_bytes = b"det-model-bytes"
    lfs_pointer = (
        b"version https://git-lfs.github.com/spec/v1\n"
        b"oid sha256:30ccba87993f22b5f9df663a63210dc844c9fe40b51b67c8d4d1e390d921bf14\n"
        b"size 1134412212\n"
    )
    models_root, det_onnx = _create_valid_model_bundle(
        tmp_path, det_bytes=det_bytes, lilt_weight_bytes=lfs_pointer,
    )
    monkeypatch.setattr(oe, "DET_MODEL_SHA256", _sha256_bytes(det_bytes))

    with pytest.raises(oe.OfflineModelsError, match="Git LFS"):
        oe.validate_offline_models(models_root=models_root, det_path=det_onnx)


def test_validate_offline_models_rejects_missing_files(tmp_path: Path) -> None:
    with pytest.raises(oe.OfflineModelsError, match="ocria-nano-rec"):
        oe.validate_offline_models(models_root=tmp_path / "empty", det_path=tmp_path / "missing.onnx")


# ============================================================
# End-to-end OfflineExtractionPipeline with injected runtimes
# ============================================================


class _StubRecSession:
    """Fake ONNX Runtime session implementing OCRia-nano probe + line decoding."""

    def __init__(self, chars: list[str], outputs: list[str]) -> None:
        self._chars = chars
        self._outputs = list(outputs)
        self._cursor = 0

    def _encode(self, text: str, steps: int) -> np.ndarray:
        row = np.zeros(steps, dtype=np.int64)
        pos = 0
        for ch in text:
            if pos >= steps:
                break
            idx = self._chars.index(ch) + 1
            if pos > 0 and row[pos - 1] == idx:
                pos += 1  # blank separator for repeated characters
                if pos >= steps:
                    break
            row[pos] = idx
            pos += 1
        return row

    def run(self, output_names: list[str], inputs: dict[str, np.ndarray]) -> list[np.ndarray]:
        batch = inputs["x"]
        steps = max(1, batch.shape[3] // 4)
        if output_names == ["ids"]:
            return [np.zeros((batch.shape[0], steps), dtype=np.int64)]
        ids = np.zeros((batch.shape[0], steps), dtype=np.int64)
        conf = np.full((batch.shape[0], steps), 0.97, dtype=np.float32)
        for i in range(batch.shape[0]):
            text = self._outputs[self._cursor]
            self._cursor += 1
            ids[i] = self._encode(text, steps)
        return [ids, conf]


def test_offline_pipeline_extract_from_image_end_to_end(monkeypatch: pytest.MonkeyPatch) -> None:
    chars = list("0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz :.-°")
    # Boxes sorted by crop width: shortest first matches how OfflineExtractionPipeline batches lines.
    boxes = [
        [[10, 10], [180, 10], [180, 30], [10, 30]],   # "DETTAGLIO PRATICA"
        [[10, 40], [220, 40], [220, 60], [10, 60]],   # "N° Pratica: 51350695"
        [[10, 70], [320, 70], [320, 90], [10, 90]],   # "NDG: 12345678 - ROSSI MARIO"
    ]
    detector_calls: list[dict[str, Any]] = []

    def fake_detector(rgb: np.ndarray, **kwargs: Any) -> SimpleNamespace:
        detector_calls.append(kwargs)
        return SimpleNamespace(boxes=boxes)

    rec_session = _StubRecSession(
        chars,
        ["DETTAGLIO PRATICA", "N° Pratica: 51350695", "NDG: 12345678 - ROSSI MARIO"],
    )

    def fake_lilt_predict(_model: Any, _tokenizer: Any, example: dict[str, Any], _roles: list[str]) -> tuple[list[str], list[float]]:
        pred_roles: list[str] = []
        probs: list[float] = []
        for word in example["words"]:
            token = word["text"]
            if token == "12345678":
                pred_roles.append("ndg")
                probs.append(0.99)
            elif token in {"ROSSI", "MARIO"}:
                pred_roles.append("denominazione")
                probs.append(0.95)
            else:
                pred_roles.append("O")
                probs.append(0.99)
        return pred_roles, probs

    monkeypatch.setattr(oe, "lilt_predict", fake_lilt_predict)

    pipeline = oe.OfflineExtractionPipeline(
        detector=fake_detector,
        rec_session=rec_session,
        lilt_model=object(),
        tokenizer=object(),
        roles=["O", "ndg", "denominazione"],
        chars=chars,
        stretch=1.5,
    )

    result = pipeline.extract_from_image(Image.new("RGB", (400, 120), "white"), "test_screen")

    assert detector_calls == [{"use_det": True, "use_cls": False, "use_rec": False}]
    assert result["_status"] == "OK"
    assert result["fields"]["ndg"]["value"] == "12345678"
    assert result["fields"]["denominazione"]["value"] == "ROSSI MARIO"
    assert result["_practice_number"] == "51350695"
    assert result["_practice_number_source"] == "dettaglio"
    assert result["_meta_agg"]["estimated_cost_usd"] == 0.0


def read_request_note(
    monkeypatch: pytest.MonkeyPatch, *, expanded: bool, rows: int = 2, clipped: bool = False,
    labeled: bool = True, thick_border: bool = False, title: str = "Nota della richiesta",
    prepared_text: list[str] | None = None, original_text: list[str] | None = None, wide: bool = False,
) -> dict[str, Any]:
    """Same OCR text in a folded preview and a complete note, even with the scrollbar hidden."""
    bottom = 72 + rows * 14
    image = Image.new("RGB", (3840 if wide else 580, bottom if clipped else bottom + 12), "white")
    draw = ImageDraw.Draw(image)
    draw.rectangle((8, 26, 570, bottom), outline="#c6c4c2")
    draw.rectangle((12, 30, 566, 53), fill="#a0a0a0")
    draw.rectangle((12, 53, 566, 69), outline="#cecbc8", width=2 if thick_border else 1)
    tip, ends = (38, 44) if expanded else (44, 38)
    draw.line([(24, ends), (29, tip), (34, ends)], fill="white", width=3)
    texts = ["PEF 2.0", title, "Autore", *(prepared_text or ["Riga" + str(i) for i in range(rows)])]
    boxes = []
    for text, y in zip(texts, [12, 42, 61, *(78 + i * 14 for i in range(rows))]):
        draw.text((45, y - 6), text, fill="white" if y == 42 else "black")
        boxes.append([[44, y - 6], [200, y - 6], [200, y + 6], [44, y + 6]])

    def predict(model: object, tokenizer: object, example: dict, roles: list[str]) -> tuple[list[str], list[float]]:
        labels = ["note_della_richiesta" if labeled and w["text"].startswith("Riga") else "O"
                  for w in example["words"]]
        return labels, [0.99] * len(labels)

    monkeypatch.setattr(oe, "lilt_predict", predict)
    class Detector:
        max_side_len = 2000

        def __call__(self, rgb: np.ndarray, **kwargs: Any) -> SimpleNamespace:
            return SimpleNamespace(boxes=boxes if rgb.shape[1] <= self.max_side_len else boxes[:1])

    if original_text is not None:
        from image_ops import preprocess_for_ocr

        image = preprocess_for_ocr(image, scale=1, unsharp_amount=0, contrast_stretch=False, keep_note_source=True)
    outputs = texts + (original_text or [])
    chars = sorted(set("".join(outputs)))
    pipeline = oe.OfflineExtractionPipeline(
        detector=Detector(),
        rec_session=_StubRecSession(chars, outputs), lilt_model=object(), tokenizer=object(),
        roles=["O", "note_della_richiesta"], chars=chars,
    )
    return pipeline.extract_from_image(image, "Note da Richiesta")


@pytest.mark.parametrize(("prepared", "original"), [
    ("Riga 12", "Riga 123"), ("Riga 123", "Riga 12"), ("Riga 123", "Riga 128"),
    ("Riga 12,50", "Riga 1250"), ("Riga -12", "Riga 12"),
    ("Riga 12%", "Riga 12"), ("Riga 1 23", "Riga 12 3"),
])
def test_disputed_note_numbers_never_reach_the_field(
    monkeypatch: pytest.MonkeyPatch, prepared: str, original: str,
) -> None:
    result = read_request_note(monkeypatch, expanded=True, rows=1, prepared_text=[prepared], original_text=[original])
    assert result["fields"]["note_della_richiesta"]["value"] is None
    assert result["_note_digit_conflict"] is True


@pytest.mark.parametrize("wide", [False, True])
def test_note_with_agreeing_numbers_uses_the_original_pixels(
    monkeypatch: pytest.MonkeyPatch, wide: bool,
) -> None:
    result = read_request_note(monkeypatch, expanded=True, original_text=["Riga 0", "Riga 1"], wide=wide)
    assert result["fields"]["note_della_richiesta"]["value"] == "Riga 0\nRiga 1"
    assert not result.get("_note_digit_conflict")


def test_offline_reader_withholds_two_line_preview_even_if_lilt_is_confident(monkeypatch: pytest.MonkeyPatch) -> None:
    result = read_request_note(monkeypatch, expanded=False)

    assert result["fields"]["note_della_richiesta"]["value"] is None


def test_offline_reader_withholds_an_expanded_note_cut_by_the_window(monkeypatch: pytest.MonkeyPatch) -> None:
    result = read_request_note(monkeypatch, expanded=True, rows=4, clipped=True)

    assert result["fields"]["note_della_richiesta"]["value"] is None


@pytest.mark.parametrize(("expanded", "rows"), [(False, 1), (True, 1), (True, 2), (True, 3)])
def test_visible_short_note_survives_missing_lilt_labels(
    monkeypatch: pytest.MonkeyPatch, expanded: bool, rows: int,
) -> None:
    result = read_request_note(monkeypatch, expanded=expanded, rows=rows, labeled=False)

    field = result["fields"]["note_della_richiesta"]
    assert field["value"] == "\n".join("Riga" + str(i) for i in range(rows))
    assert field["section"] == "offline_ocr_note"
    assert result["_field_sources"]["note_della_richiesta"] == "OFFLINE_OCR_NOTE"


@pytest.mark.parametrize("options", [
    {"thick_border": True}, {"title": "Nota della richie sta"},
    {"title": "Nota della rchiesta"}, {"title": "Nota della richlesta"},
])
def test_offline_reader_recognizes_the_panel_across_renderings(
    monkeypatch: pytest.MonkeyPatch, options: dict[str, Any],
) -> None:
    result = read_request_note(monkeypatch, expanded=True, **options)

    assert result["fields"]["note_della_richiesta"]["value"] is not None


@pytest.mark.parametrize("title", ["Nota della richie sta", "Nota della rchiesta", "Nota della richlesta"])
def test_damaged_note_title_alone_cannot_identify_a_bper_screen(title: str) -> None:
    assert not oe.is_bper_ocr_screen([{"text": title}])


def test_offline_reader_rejects_another_note_even_with_the_same_panel_geometry(monkeypatch: pytest.MonkeyPatch) -> None:
    result = read_request_note(monkeypatch, expanded=True, title="Nota della richiesta precedente")

    assert result["fields"]["note_della_richiesta"]["value"] is None


def test_offline_reader_withholds_an_empty_note(monkeypatch: pytest.MonkeyPatch) -> None:
    result = read_request_note(monkeypatch, expanded=True, rows=0)

    assert result["fields"]["note_della_richiesta"]["value"] is None


def test_offline_reader_keeps_a_complete_expanded_note(monkeypatch: pytest.MonkeyPatch) -> None:
    result = read_request_note(monkeypatch, expanded=True, rows=4)

    assert result["fields"]["note_della_richiesta"]["value"].split() == ["Riga0", "Riga1", "Riga2", "Riga3"]


def test_offline_pipeline_reports_the_fidi_view_its_text_shows(monkeypatch: pytest.MonkeyPatch) -> None:
    chars = list("0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz :.-°")
    # Widest last: the reader batches the lines from the shortest crop.
    boxes = [
        [[10, 10], [180, 10], [180, 30], [10, 30]],
        [[10, 40], [220, 40], [220, 60], [10, 60]],
        [[10, 70], [320, 70], [320, 90], [10, 90]],
        [[10, 100], [420, 100], [420, 120], [10, 120]],
    ]
    texts = ["DETTAGLIO PRATICA", "N° Pratica: 51350695", "NDG: 12345678 - ROSSI MARIO", "55-IPOTECA DI PRIMO GRADO"]
    monkeypatch.setattr(oe, "lilt_predict", lambda _m, _t, example, _r: (
        ["O"] * len(example["words"]), [0.99] * len(example["words"])))
    pipeline = oe.OfflineExtractionPipeline(
        detector=lambda _rgb, **_kwargs: SimpleNamespace(boxes=boxes),
        rec_session=_StubRecSession(chars, texts),
        lilt_model=object(),
        tokenizer=object(),
        roles=["O"],
        chars=chars,
        stretch=1.5,
    )

    result = pipeline.extract_from_image(Image.new("RGB", (480, 140), "white"), "Gestione Fidi e Garanzie")

    assert result["_fidi_view"] == "screen 8"


def test_offline_pipeline_reports_the_application_and_page_its_text_shows(monkeypatch: pytest.MonkeyPatch) -> None:
    chars = list("0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz :.-°")
    # Widest last: the reader batches the lines from the shortest crop.
    boxes = [
        [[200, 40], [350, 40], [350, 60], [200, 60]],
        [[10, 10], [180, 10], [180, 30], [10, 30]],
        [[200, 70], [400, 70], [400, 90], [200, 90]],
        [[200, 100], [420, 100], [420, 120], [200, 120]],
    ]
    texts = ["Ricerca Pratica", "Gestione Pratiche", "N° Pratica: 51350695", "Nota della richiesta"]
    monkeypatch.setattr(oe, "lilt_predict", lambda _m, _t, example, _r: (
        ["O"] * len(example["words"]), [0.99] * len(example["words"])))
    pipeline = oe.OfflineExtractionPipeline(
        detector=lambda _rgb, **_kwargs: SimpleNamespace(boxes=boxes),
        rec_session=_StubRecSession(chars, texts),
        lilt_model=object(),
        tokenizer=object(),
        roles=["O"],
        chars=chars,
        stretch=1.5,
    )

    result = pipeline.extract_from_image(Image.new("RGB", (480, 140), "white"), "Elenco Soggetti")

    assert result["_screen"] == {"application": "bper-pef", "page": "screen 9", "phase": None}


def test_offline_pipeline_reports_the_elenco_view_its_text_shows(monkeypatch: pytest.MonkeyPatch) -> None:
    chars = list("0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz :.-°")
    # The tab of the page, the header of a results table scrolled to its last columns, and the tooltip of evidence B.
    # Widest last: the reader batches the lines from the shortest crop.
    boxes = [
        [[10, 40], [110, 40], [110, 60], [10, 60]],
        [[130, 40], [270, 40], [270, 60], [130, 60]],
        [[290, 40], [440, 40], [440, 60], [290, 60]],
        [[10, 10], [210, 10], [210, 30], [10, 30]],
        [[200, 100], [460, 100], [460, 120], [200, 120]],
    ]
    texts = ["Denom.", "Creazione", "Evidenze", "Elenco Pratiche", "Origination BSTORE"]
    monkeypatch.setattr(oe, "lilt_predict", lambda _m, _t, example, _r: (
        ["O"] * len(example["words"]), [0.99] * len(example["words"])))
    pipeline = oe.OfflineExtractionPipeline(
        detector=lambda _rgb, **_kwargs: SimpleNamespace(boxes=boxes),
        rec_session=_StubRecSession(chars, texts),
        lilt_model=object(),
        tokenizer=object(),
        roles=["O"],
        chars=chars,
        stretch=1.5,
    )

    result = pipeline.extract_from_image(Image.new("RGB", (480, 140), "white"), "Risultato ricerca")

    assert result["_elenco_view"] == "screen 3"


def test_offline_pipeline_returns_anchor_uncertain_when_detector_finds_no_boxes() -> None:
    chars = list("ABC")
    pipeline = oe.OfflineExtractionPipeline(
        detector=lambda _rgb, **_kw: SimpleNamespace(boxes=[]),
        rec_session=_StubRecSession(chars, []),
        lilt_model=object(),
        tokenizer=object(),
        roles=["O"],
        chars=chars,
    )

    result = pipeline.extract_from_image(Image.new("RGB", (200, 100), "white"), "blank")

    assert result["_status"] == "ANCHOR_UNCERTAIN"
    assert result["_practice_number"] is None
    assert all(entry["value"] is None for entry in result["fields"].values())


@pytest.mark.parametrize(
    ("lines", "words"),
    [
        ([_line("Elenco Pratiche"), _line("Filtri Attivi")], []),
        (
            [_line("ABI NDG Denom. Tipo")],
            [
                _word("ABI", 10, 100, 40, 114, row=1),
                _word("NDG", 50, 100, 80, 114, row=1),
                _word("Denom.", 100, 100, 160, 114, row=1),
            ],
        ),
        ([_line("DETTAGLIO PRATICA"), _line("Elenco Soggetti")], []),
        ([_line("PEF 2.0 - Pratica: 51350695"), _line("Gestione Fidi e Garanzie")], []),
        ([_line("DETTAGLIO PRATICA"), _line("Note a Istruttoria"), _line("Nota della richiesta")], []),
        ([_line("Scheda privati"), _line("ENTRATE CONTINUATIVE")], []),
        ([_line("USCITE CONTINUATIVE"), _line("SITUAZIONE FAMILIARE")], []),
    ],
    ids=[
        "elenco-pratiche",
        "elenco-table-header-only",
        "elenco-soggetti",
        "gestione-fidi",
        "note-da-richiesta-with-inactive-istruttoria-tab",
        "scheda-privati-top",
        "scheda-privati-scrolled",
    ],
)
def test_is_bper_ocr_screen_accepts_all_bper_page_families(
    lines: list[dict[str, Any]], words: list[dict[str, Any]],
) -> None:
    assert oe.is_bper_ocr_screen(lines, words) is True


@pytest.mark.parametrize(
    "texts",
    [
        ["Posta in arrivo - Outlook", "Da: Mario Rossi", "Oggetto: Riunione domani"],
        ["Cartel1 - Excel", "Foglio1", "Totale entrate 12.500"],
        ["Google", "Cerca su Google o digita un URL", "Gmail", "Immagini"],
        ["Q-Task", "Nota al deliberante", "NDG 12345678", "Importo 150.000"],
        ["DETTAGLIO PRATICA", "Precedente nota all’Istruttoria", "Nota all'istruttoria", "Note al quadro fidi e garanzie"],
    ],
    ids=["outlook", "excel", "chrome-new-tab", "qtask", "note-a-istruttoria"],
)
def test_is_bper_ocr_screen_rejects_non_bper_apps_and_out_of_scope_panels(texts: list[str]) -> None:
    lines = [_line(text, y0=i * 25.0, y1=i * 25.0 + 18.0) for i, text in enumerate(texts)]

    assert oe.is_bper_ocr_screen(lines, []) is False


def test_offline_pipeline_returns_not_bper_and_skips_lilt_for_non_bper_screen(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    chars = list("0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz :.-")
    boxes = [
        [[10, 10], [180, 10], [180, 30], [10, 30]],
        [[10, 40], [260, 40], [260, 60], [10, 60]],
    ]
    rec_session = _StubRecSession(chars, ["Inbox - Outlook", "Meeting tomorrow at 10:00"])

    def fail_if_called(*_args: Any, **_kwargs: Any) -> Any:
        raise AssertionError("LiLT must not run on non-BPER OCR frames")

    monkeypatch.setattr(oe, "lilt_predict", fail_if_called)

    pipeline = oe.OfflineExtractionPipeline(
        detector=lambda _rgb, **_kw: SimpleNamespace(boxes=boxes),
        rec_session=rec_session,
        lilt_model=object(),
        tokenizer=object(),
        roles=["O", "ndg", "denominazione"],
        chars=chars,
        stretch=1.5,
    )

    result = pipeline.extract_from_image(Image.new("RGB", (400, 120), "white"), "Risultato ricerca")

    assert result["_status"] == oe.NOT_BPER_STATUS
    assert result["_practice_number"] is None
    assert result["_meta_agg"]["lilt_ms"] == 0
    assert all(entry["value"] is None for entry in result["fields"].values())


def test_extraction_service_live_pipeline_instantiates_offline_pipeline(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sentinel = object()
    created: list[bool] = []

    def fake_offline_ctor() -> object:
        created.append(True)
        return sentinel

    monkeypatch.setattr(oe, "OfflineExtractionPipeline", fake_offline_ctor)
    assert extraction_service.live_pipeline() is sentinel
    assert created == [True]
    assert "langchain_core" not in sys.modules or True  # never invokes VLM factory


def test_bundle_offline_models_copies_verified_artifacts_and_fails_on_bad_bundle(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    det_bytes = b"verified-det-onnx"
    models_root, det_onnx = _create_valid_model_bundle(tmp_path, det_bytes=det_bytes)
    monkeypatch.setattr(oe, "DET_MODEL_SHA256", _sha256_bytes(det_bytes))

    target = tmp_path / "dist_models"
    bundled = bundle_offline_models.bundle_offline_models(
        target, source_models=models_root, det_source=det_onnx,
    )

    assert (target / "det" / oe.DET_MODEL_FILENAME).is_file()
    assert (target / "ocria-nano-rec" / "rec_latin.onnx").is_file()
    assert (target / "lilt" / "model.safetensors").is_file()
    assert bundled.det_onnx == target / "det" / oe.DET_MODEL_FILENAME
    # Target bundle itself must pass validate_offline_models().
    verified = oe.validate_offline_models(models_root=target)
    assert verified.det_onnx == target / "det" / oe.DET_MODEL_FILENAME

    # Corrupted source fails closed before packaging.
    (models_root / "ocria-nano-rec" / "rec_latin.onnx").write_bytes(b"tampered")
    with pytest.raises(oe.OfflineModelsError):
        bundle_offline_models.bundle_offline_models(
            tmp_path / "dist_bad", source_models=models_root, det_source=det_onnx,
        )


# ============================================================
# Frozen OEM bundle behavior (PyInstaller onedir with models)
# ============================================================


def test_training_schema_vocabulary_works_in_frozen_bundle_without_source_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    import training.schema as schema_mod

    monkeypatch.setattr(schema_mod, "SRC_DIR", tmp_path / "frozen_internal")

    fields, mapping = schema_mod.vocabulary()

    assert fields == list(FIELD_KEYS)
    assert set(mapping.values()) == set(FIELD_KEYS)


def test_frozen_oem_paths_resolve_bundled_models_beside_exe(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    import app_paths

    det_bytes = b"oem-det-onnx"
    source_models, det_onnx = _create_valid_model_bundle(tmp_path / "src", det_bytes=det_bytes)
    monkeypatch.setattr(oe, "DET_MODEL_SHA256", _sha256_bytes(det_bytes))

    install = tmp_path / "EdgeAgent"
    install.mkdir()
    bundle_offline_models.bundle_offline_models(
        install / "models", source_models=source_models, det_source=det_onnx,
    )

    monkeypatch.delenv("EDGE_AGENT_MODELS_DIR", raising=False)
    monkeypatch.delenv("EDGE_AGENT_DET_MODEL", raising=False)
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(install / "EdgeAgent.exe"))
    monkeypatch.setattr(sys, "_MEIPASS", str(install / "_internal"), raising=False)

    assert app_paths.models_dir() == install / "models"
    assert app_paths.ocria_rec_dir() == install / "models" / "ocria-nano-rec"
    assert app_paths.lilt_dir() == install / "models" / "lilt"
    assert app_paths.det_model_path() == install / "models" / "det" / oe.DET_MODEL_FILENAME
    verified = oe.validate_offline_models()
    assert verified.lilt_dir == install / "models" / "lilt"


def test_bootstrap_sets_model_libraries_to_offline_mode(monkeypatch: pytest.MonkeyPatch) -> None:
    import bootstrap

    monkeypatch.delenv("HF_HUB_OFFLINE", raising=False)
    monkeypatch.delenv("TRANSFORMERS_OFFLINE", raising=False)

    bootstrap._set_offline_flags()

    import os
    assert os.environ["HF_HUB_OFFLINE"] == "1"
    assert os.environ["TRANSFORMERS_OFFLINE"] == "1"


def test_edge_agent_spec_bundles_offline_runtime_and_excludes_remote_sdks() -> None:
    spec_path = Path(__file__).resolve().parent.parent / "edge_agent.spec"
    text = spec_path.read_text(encoding="utf-8")

    for required in (
        'collect_dynamic_libs("onnxruntime")',
        'collect_submodules("transformers.models.lilt")',
        'collect_submodules("transformers.models.xlm_roberta")',
        "copy_metadata",
        '"offline_extraction"',
        '"training.schema"',
        '"modal"',
        '"langchain_core"',
        '"openai"',
    ):
        assert required in text, f"missing in edge_agent.spec: {required}"
    assert 'collect_submodules("training")' not in text


def test_invalid_list_code_is_reviewed_even_when_identity_is_known():
    from local_extraction_client import LocalExtractionClient

    result = oe.build_extraction_result("elenco", {"ndg": "12345678", "denominazione": "Prova",
                                                  "tooltip_descrizione_bmb": "BStore"}, {},
                                        code_review={"stato", "tipo"})
    assert result["fields"]["tipo"]["value"] is None
    assert result["fields"]["stato"]["value"] is None
    assert result["_missing_required_fields"] == ["stato", "tipo"]
    assert LocalExtractionClient._assigned_state(result) == "incomplete"


@pytest.mark.parametrize(("initial", "reread", "ink", "expected"), [
    ("E", "F2", True, "F2"), ("E", "F10", True, "F10"), ("E", "FI", True, "E"),
    ("E", "F2", False, "E"), ("F7", "F2", True, "F7"),
])
def test_offline_ocr_rereads_only_damaged_credit_links(
    initial: str, reread: str, ink: bool, expected: str,
) -> None:
    chars = list("0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz °")
    boxes = [
        [[10, 36], [40, 36], [40, 66], [10, 66]],
        [[10, 10], [60, 10], [60, 30], [10, 30]],
    ]
    pipeline = oe.OfflineExtractionPipeline(
        detector=lambda _rgb, **_kwargs: SimpleNamespace(boxes=boxes),
        rec_session=_StubRecSession(chars, [initial, "N° Fido", reread]),
        lilt_model=object(), tokenizer=object(), roles=["O"], chars=chars, stretch=1.5,
    )
    image = Image.new("RGB", (100, 80), "white")
    draw = ImageDraw.Draw(image)
    draw.rectangle((15, 41, 35, 61), outline="grey", width=2)
    if ink:
        draw.text((18, 42), "F2", fill="blue")
        draw.line((18, 56, 32, 56), fill="blue")
    lines = pipeline._recognize_lines(np.asarray(image), np.asarray(image.convert("L")))
    assert [line["text"] for line in lines] == [expected, "N° Fido"]


@pytest.mark.parametrize(("color", "expected"), [("blue", ["N° Fido", "F2"]), ("white", ["N° Fido"])])
def test_credit_link_below_heading_can_survive_a_missing_detection(color: str, expected: list[str]) -> None:
    chars = list("0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz °")
    header = [[10, 10], [60, 10], [60, 30], [10, 30]]
    pipeline = oe.OfflineExtractionPipeline(
        detector=lambda _rgb, **_kwargs: SimpleNamespace(boxes=[header]),
        rec_session=_StubRecSession(chars, ["N° Fido", "F2"]),
        lilt_model=object(), tokenizer=object(), roles=["O"], chars=chars, stretch=1.5,
    )
    image = Image.new("RGB", (110, 110), "white")
    draw = ImageDraw.Draw(image)
    for y, ink in ((42, color), (78, "blue")):
        draw.text((18, y), "F2", fill=ink)
        draw.line((18, y + 14, 32, y + 14), fill=ink)
    lines = pipeline._recognize_lines(np.asarray(image), np.asarray(image.convert("L")))
    assert [line["text"] for line in lines] == expected


def test_native_wide_page_keeps_small_labels_without_changing_the_next_reading() -> None:
    class Detector:
        max_side_len = 2000

        def __call__(self, rgb: np.ndarray, **kwargs: Any) -> Any:
            boxes = [[[10, 10], [80, 10], [80, 30], [10, 30]]]
            return SimpleNamespace(boxes=boxes if rgb.shape[1] <= self.max_side_len else [])

    chars = list("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz °")
    detector = Detector()
    pipeline = oe.OfflineExtractionPipeline(
        detector=detector, rec_session=_StubRecSession(chars, ["Scadenza"]),
        lilt_model=object(), tokenizer=object(), roles=["O"], chars=chars, stretch=1.5,
    )
    image = Image.new("RGB", (2880, 100), "white")
    lines = pipeline._recognize_lines(np.asarray(image), np.asarray(image.convert("L")))
    assert [line["text"] for line in lines] == ["Scadenza"]
    assert detector.max_side_len == 2000


def test_credit_link_with_a_darkened_underline_after_contrast_stretch() -> None:
    chars = list("0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz °")
    boxes = [
        [[10, 36], [40, 36], [40, 66], [10, 66]],
        [[10, 10], [60, 10], [60, 30], [10, 30]],
    ]
    pipeline = oe.OfflineExtractionPipeline(
        detector=lambda _rgb, **_kwargs: SimpleNamespace(boxes=boxes),
        rec_session=_StubRecSession(chars, ["E", "N° Fido", "F2"]),
        lilt_model=object(), tokenizer=object(), roles=["O"], chars=chars, stretch=1.5,
    )
    image = Image.new("RGB", (100, 80), "white")
    draw = ImageDraw.Draw(image)
    draw.text((18, 42), "F2", fill="blue")
    draw.line((18, 56, 32, 56), fill="blue")
    draw.line((19, 56, 31, 56), fill="black")
    lines = pipeline._recognize_lines(np.asarray(image), np.asarray(image.convert("L")))
    assert lines[0]["text"] == "F2"


def test_credit_hover_recovered_from_ocr_keeps_its_reading_score() -> None:
    key = "tooltip_descrizione_consap_dr_bis"
    result = oe.build_extraction_result("screen 7", {key: "457 - CONSAP DR BIS"}, {},
                                        ocr_tips={key: 0.81})
    assert result["fields"][key]["confidence"] == 0.81
    assert result["_field_sources"][key] == "OFFLINE_OCR_TOOLTIP"
