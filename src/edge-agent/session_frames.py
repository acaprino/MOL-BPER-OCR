"""Lossless, versioned payloads for the encrypted capture journal."""

from __future__ import annotations

from datetime import datetime
import io
import json
from typing import Any, NamedTuple

from PIL import Image

from image_ops import NOTE_SOURCE_PNG, png_bytes


class CaptureStamp(NamedTuple):
    process_id: str
    process_revision: int
    image_digest: str | None = None
    view_requirements: tuple[tuple[str, tuple[str, ...]], ...] = ()


class CaptureOrigin(NamedTuple):
    """When a frame was captured (an ISO time with its offset) and by which operator, if recorded."""
    captured_at: str
    operator: str | None


PendingHeader = tuple[int, str, float, str, int | None, str | None, str | None, bool, CaptureStamp | None]


def json_bytes(value: Any) -> bytes:
    return json.dumps(value, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")


def encode_pixels(image: Image.Image) -> bytes:
    """Keep the P1 header and single PNG for ordinary shots. N1 frames contain two PNGs."""
    pixels = png_bytes(image)
    original = image.info.get(NOTE_SOURCE_PNG)
    if original is None:
        return pixels
    return b"N1\n" + len(original).to_bytes(4, "big") + original + pixels


def pack_pending(pixels: bytes, page_no: int, page_type: str, confidence: float,
                 view: str, context: int | None, practice: str | None,
                 header_signature: str | None = None, view_from_text: bool = False,
                 stamp: CaptureStamp | None = None, origin: CaptureOrigin | None = None) -> bytes:
    header: list[Any] = [page_no, page_type, confidence, view, context, practice, header_signature, view_from_text]
    if stamp is not None or origin is not None:
        header.append(stamp)
    if origin is not None:
        header.append(_checked_origin(list(origin)))
    return b"P1\n" + json_bytes(header) + b"\n" + pixels


def _checked_origin(raw: Any) -> CaptureOrigin:
    if not isinstance(raw, list) or len(raw) != 2:
        raise ValueError("Origine della cattura non valida.")
    captured_at, operator = raw
    if operator is not None and not isinstance(operator, str):
        raise ValueError("Operatore della cattura non valido.")
    try:
        aware = isinstance(captured_at, str) and datetime.fromisoformat(captured_at).utcoffset() is not None
    except ValueError:
        aware = False
    if not aware:
        raise ValueError("Ora della cattura non valida.")
    return CaptureOrigin(captured_at, operator)


def _read_header(source: io.BytesIO) -> tuple[PendingHeader, CaptureOrigin | None]:
    if source.readline() != b"P1\n":
        raise ValueError("Formato della cattura in attesa sconosciuto.")
    header = json.loads(source.readline())
    # Captures since the operator was recorded append their origin after the workflow stamp.
    origin = _checked_origin(header.pop()) if len(header) == 10 else None
    if len(header) == 3:  # Archives predating practice selection.
        header.append("")
    if len(header) == 4:  # Captures predating immutable context ownership.
        header.extend([None, None])
    if len(header) == 6:  # Captures predating the header signature.
        header.append(None)
    if len(header) == 7:  # Captures predating views read from the text (ADR 0050).
        header.append(False)
    if len(header) == 8:  # Captures predating recorded workflow ownership.
        header.append(None)
    page_no, page_type, confidence, view, context, practice, header_signature, view_from_text, raw_stamp = header
    if view not in ("", "list", "detail", "selection", "unknown"):
        raise ValueError("Contesto della cattura non riconosciuto.")
    if context is not None and (type(context) is not int or context < 0 or not view):
        raise ValueError("Identificativo del contesto non valido.")
    if practice is not None and (context is None or not isinstance(practice, str) or not practice.isascii()
                                 or not practice.isdigit()):
        raise ValueError("Identificativo della pratica di cattura non valido.")
    if header_signature is not None and not isinstance(header_signature, str):
        raise ValueError("Impronta della testata non valida.")
    if type(view_from_text) is not bool:
        raise ValueError("Origine della vista non valida.")
    stamp = None
    if raw_stamp is not None:
        process, revision, digest, requirements = raw_stamp
        if (not isinstance(process, str) or not process or not isinstance(revision, int)
                or isinstance(revision, bool) or revision < 1 or (digest is not None and not isinstance(digest, str))):
            raise ValueError("Riferimento al processo non valido.")
        if not isinstance(requirements, list) or any(
            not isinstance(rule, list) or len(rule) != 2 or not isinstance(rule[0], str)
            or not isinstance(rule[1], list) or any(not isinstance(field, str) for field in rule[1])
            for rule in requirements
        ):
            raise ValueError("Campi richiesti della cattura non validi.")
        stamp = CaptureStamp(process, revision, digest, tuple((view, tuple(fields)) for view, fields in requirements))
    return (page_no, page_type, confidence, view, context, practice, header_signature, view_from_text,
            stamp), origin


def pending_metadata(data: bytes) -> PendingHeader:
    with io.BytesIO(data) as source:
        return _read_header(source)[0]


def pending_origin(data: bytes) -> CaptureOrigin | None:
    """Capture time and operator of a pending frame; None for frames journaled before they were recorded."""
    with io.BytesIO(data) as source:
        return _read_header(source)[1]


def unpack_pending(
    data: bytes,
) -> tuple[Image.Image, *PendingHeader]:
    with io.BytesIO(data) as source:
        header, _ = _read_header(source)
        pixels = source.read()
        original = None
        if pixels.startswith(b"N1\n"):
            end = 7 + int.from_bytes(pixels[3:7], "big")
            if not 7 < end < len(pixels):
                raise ValueError("Cattura della nota incompleta.")
            original, pixels = pixels[7:end], pixels[end:]
        with Image.open(io.BytesIO(pixels), formats=["PNG"]) as image:
            if original is not None:
                image.info[NOTE_SOURCE_PNG] = original
            return (image.copy(), *header)
