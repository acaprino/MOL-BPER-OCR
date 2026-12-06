"""Pending capture payloads of the recovery journal: current and older headers."""

from __future__ import annotations

import pytest
from PIL import Image

from session_frames import CaptureStamp, encode_pixels, json_bytes, pack_pending, pending_metadata, unpack_pending

# Shape of a serialized header signature (header_signature.signature_to_string).
SIGNATURE = "hs1.730.40.15.254.16.708.eJxjYGBgAAAABAAB"


def _pixels() -> bytes:
    return encode_pixels(Image.new("L", (3, 2), 7))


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
