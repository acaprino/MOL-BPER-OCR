"""Content labels of the Gestione Fidi guarantee tooltips (views 7 and 8) for corpora captured with row labels.

The guide names a guarantee tooltip by its text, not by its row (docs/guida-pef.md 2.7): view 7 is the tooltip that
fills tooltip_descrizione_consap_dr_bis, view 8 the one that fills tooltip_descrizione_ipoteca, in any row; a
guarantee tooltip that fills neither field (49-FIDEJUSSIONE SOLIDALE LIMITATA IN ATTO) is no view. Before its 7/8 fix
the emulator labelled them by row (fidi-tip-7 under the first guarantee, fidi-tip-8 under the second) and kept the
field-less tooltip as a state. The corpora captured then (emulator-hd-v1, emulator-shapes-v1, v2, train-v1) stay as
captured: a manifest per corpus in LABELS_ROOT gives each of their row-labelled frames its content label, or DROPPED.
A reader given the manifest (window_shape_corpus.read_shape_corpus, dino_router_benchmark.routing_examples) uses
those labels and refuses a manifest that misses a frame, names another image or belongs to another corpus. Corpora
captured after the fix carry content labels already and have no manifest.

Stdlib only: the readers and the Modal builder (tools/modal_content_labels.py) share it.
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from dataclasses import asdict, dataclass
from pathlib import Path

LABELS_ROOT = "/recvol/labels-7-8-v1"
LABELS_MARKER = {"source": "bper-emulator-7-8-content-labels", "version": 1}
VIEW_FIELDS = {"tooltip_descrizione_consap_dr_bis": "7", "tooltip_descrizione_ipoteca": "8"}
ROW_LABELLED = {"fidi-tip-7": "7", "fidi-tip-8": "8"}  # the kinds the emulator named by row before the fix
DROPPED = "dropped"
RULE = ("7 fills tooltip_descrizione_consap_dr_bis, 8 fills tooltip_descrizione_ipoteca, in any row; a guarantee "
        "tooltip that fills neither is dropped (docs/guida-pef.md 2.7)")


@dataclass(frozen=True)
class Relabel:
    file: str  # the corpus's path of the image, as its screen table writes it
    sha256: str
    old: str  # the row label the corpus stores
    new: str  # the content label: "7", "8" or DROPPED


def content_label(fields: Iterable[str]) -> str:
    """The view a guarantee tooltip frame shows, from the fields its DOM truth fills (outcome other than VUOTO)."""
    views = {VIEW_FIELDS[field] for field in fields if field in VIEW_FIELDS}
    if len(views) > 1:
        raise ValueError("A tooltip frame fills both guarantee fields")
    return views.pop() if views else DROPPED


def write_labels(path: Path, corpus_marker: dict[str, object], frames: list[Relabel]) -> None:
    files = [frame.file for frame in frames]
    if len(set(files)) != len(files):
        raise ValueError(f"Duplicate frame in the content labels: {path}")
    document = {**LABELS_MARKER, "corpus": corpus_marker, "rule": RULE, "frames": [asdict(frame) for frame in frames]}
    path.write_text(json.dumps(document, indent=1), encoding="utf-8")


def read_labels(path: Path, corpus_marker: dict[str, object]) -> dict[str, Relabel]:
    """The manifest's frames by file, refusing one written for another corpus or with an unknown label."""
    document = json.loads(path.read_text(encoding="utf-8"))
    if {key: document.get(key) for key in LABELS_MARKER} != LABELS_MARKER:
        raise ValueError(f"Missing content-label provenance: {path}")
    if document.get("corpus") != corpus_marker:
        raise ValueError(f"Content labels of another corpus: {path} ({document.get('corpus')})")
    frames = [Relabel(**frame) for frame in document["frames"]]
    if any(frame.old not in ROW_LABELLED.values() or frame.new not in (*VIEW_FIELDS.values(), DROPPED)
           for frame in frames):
        raise ValueError(f"Unknown label in the content labels: {path}")
    return {frame.file: frame for frame in frames}


def apply_labels(frames: Iterable[tuple[str, str, str, str]], labels: dict[str, Relabel]) -> dict[str, str]:
    """The content label of each row-labelled frame, given as (file, sha256, kind, stored label): every such frame
    must have its manifest entry, for the same image and stored label, and every entry its frame."""
    found: dict[str, str] = {}
    for file, sha256, kind, stored in frames:
        if kind not in ROW_LABELLED:
            continue
        entry = labels.get(file)
        if entry is None:
            raise ValueError(f"No content label for a row-labelled frame: {file}")
        if entry.sha256 != sha256 or entry.old != stored:
            raise ValueError(f"The content label was written for another image or label: {file}")
        found[file] = entry.new
    if unused := set(labels) - set(found):
        raise ValueError(f"Content labels for frames outside the corpus: {sorted(unused)[:3]}")
    return found
