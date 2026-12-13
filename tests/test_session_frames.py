"""Pending capture payloads of the recovery journal: current and older headers."""

from __future__ import annotations

from collections.abc import Callable

import pytest
from PIL import Image

from session_frames import (
    CaptureOrigin, CaptureStamp, encode_pixels, json_bytes, pack_pending, pending_metadata, pending_origin,
    unpack_pending,
)

# Shape of a serialized header signature (header_signature.signature_to_string).
SIGNATURE = "hs1.730.40.15.254.16.708.eJxjYGBgAAAABAAB"
CAPTURED_AT = "2026-12-11T15:02:12.000001+00:00"
STAMP = CaptureStamp("bper-p1", 2, "fidi-pixels-digest", (("screen 5", ("n_fido",)),))


def _pixels() -> bytes:
    return encode_pixels(Image.new("L", (3, 2), 7))


def test_pending_note_preserves_both_pixel_sources_for_the_second_reading() -> None:
    from image_ops import note_source, preprocess_for_ocr

    original = Image.new("RGB", (81, 31), "white")
    original.putpixel((17, 7), (180, 90, 0))
    prepared = preprocess_for_ocr(original, keep_note_source=True)
    data = pack_pending(encode_pixels(prepared), 9, "Note da Richiesta", 1, "detail", 0, "31")
    recovered, *_ = unpack_pending(data)
    for frame in [prepared.copy(), recovered]:
        assert frame.tobytes() == prepared.tobytes()
        source = note_source(frame)
        assert source is not None and source.size == original.size
        assert source.tobytes() == original.convert("L").tobytes()


def test_header_signature_survives_the_pending_round_trip() -> None:
    data = pack_pending(_pixels(), 5, "Fidi", 0.9, "detail", 3, "31", SIGNATURE)

    image, *header = unpack_pending(data)

    assert image.size == (3, 2)
    assert tuple(header) == (5, "Fidi", 0.9, "detail", 3, "31", SIGNATURE, False, None)
    assert pending_metadata(data) == (5, "Fidi", 0.9, "detail", 3, "31", SIGNATURE, False, None)


def test_a_view_to_read_from_the_text_survives_the_pending_round_trip() -> None:
    data = pack_pending(_pixels(), 5, "Fidi", 0.9, "detail", 3, "31", SIGNATURE, view_from_text=True)

    assert pending_metadata(data) == (5, "Fidi", 0.9, "detail", 3, "31", SIGNATURE, True, None)


def test_process_revision_and_frame_identity_survive_the_pending_round_trip() -> None:
    stamp = CaptureStamp("bper-p1", 2, "fidi-pixels-digest", (("screen 5", ("n_fido",)),))
    data = pack_pending(_pixels(), 5, "Fidi", 0.9, "detail", 3, "31", stamp=stamp)

    assert pending_metadata(data)[-1] == stamp
    assert unpack_pending(data)[-1] == stamp


def test_pending_frame_saved_before_text_views_keeps_its_view() -> None:
    legacy = b"P1\n" + json_bytes([5, "Fidi", 0.9, "detail", 3, "31", SIGNATURE]) + b"\n" + _pixels()

    assert pending_metadata(legacy) == (5, "Fidi", 0.9, "detail", 3, "31", SIGNATURE, False, None)


def test_pending_frame_saved_before_header_signatures_reads_as_none() -> None:
    legacy = b"P1\n" + json_bytes([5, "Fidi", 0.9, "detail", 3, "31"]) + b"\n" + _pixels()

    assert pending_metadata(legacy) == (5, "Fidi", 0.9, "detail", 3, "31", None, False, None)


def test_pending_frame_predating_practice_selection_reads_as_none() -> None:
    legacy = b"P1\n" + json_bytes([5, "Fidi", 0.9]) + b"\n" + _pixels()

    assert pending_metadata(legacy) == (5, "Fidi", 0.9, "", None, None, None, False, None)


def test_a_text_view_flag_of_another_type_is_refused() -> None:
    corrupt = b"P1\n" + json_bytes([5, "Fidi", 0.9, "detail", 3, "31", SIGNATURE, "yes"]) + b"\n" + _pixels()

    with pytest.raises(ValueError):
        pending_metadata(corrupt)


def test_header_signature_of_another_type_is_refused() -> None:
    corrupt = b"P1\n" + json_bytes([5, "Fidi", 0.9, "detail", 3, "31", 12]) + b"\n" + _pixels()

    with pytest.raises(ValueError):
        pending_metadata(corrupt)


@pytest.mark.parametrize("operator", ["Mario Rossi", None])
def test_pending_origin_round_trips(operator: str | None) -> None:
    origin = CaptureOrigin(CAPTURED_AT, operator)
    data = pack_pending(_pixels(), 5, "Fidi", 0.9, "detail", 3, "31", SIGNATURE, stamp=STAMP, origin=origin)

    assert pending_origin(data) == origin


def test_frame_with_origin_unpacks_to_the_same_header() -> None:
    data = pack_pending(_pixels(), 5, "Fidi", 0.9, "detail", 3, "31", SIGNATURE, stamp=STAMP,
                        origin=CaptureOrigin(CAPTURED_AT, "Mario Rossi"))

    image, *header = unpack_pending(data)

    assert image.size == (3, 2)
    assert tuple(header) == (5, "Fidi", 0.9, "detail", 3, "31", SIGNATURE, False, STAMP)


def test_legacy_header_has_no_origin() -> None:
    legacy = b"P1\n" + json_bytes([5, "Fidi", 0.9, "detail", 3, "31", SIGNATURE, False, STAMP]) + b"\n" + _pixels()

    assert pending_origin(legacy) is None
    assert pending_metadata(legacy) == (5, "Fidi", 0.9, "detail", 3, "31", SIGNATURE, False, STAMP)


def test_origin_without_stamp_keeps_metadata() -> None:
    data = pack_pending(_pixels(), 5, "Fidi", 0.9, "detail", 3, "31", SIGNATURE,
                        origin=CaptureOrigin(CAPTURED_AT, "Mario Rossi"))

    assert pending_metadata(data) == (5, "Fidi", 0.9, "detail", 3, "31", SIGNATURE, False, None)


@pytest.mark.parametrize("reader", [pending_metadata, pending_origin])
@pytest.mark.parametrize("origin", [
    ["2026-12-11T15:02:12", "Mario Rossi"],
    [1765465332, "Mario Rossi"],
    ["not a time", "Mario Rossi"],
    [CAPTURED_AT, 7],
    [CAPTURED_AT],
    CAPTURED_AT,
])
def test_malformed_origin_is_refused(reader: Callable[[bytes], object], origin: object) -> None:
    corrupt = (b"P1\n" + json_bytes([5, "Fidi", 0.9, "detail", 3, "31", SIGNATURE, False, None, origin])
               + b"\n" + _pixels())

    with pytest.raises(ValueError):
        reader(corrupt)


def test_a_naive_origin_is_not_journaled() -> None:
    with pytest.raises(ValueError):
        pack_pending(_pixels(), 5, "Fidi", 0.9, "detail", 3, "31",
                     origin=CaptureOrigin("2026-12-11T15:02:12", "Mario Rossi"))
