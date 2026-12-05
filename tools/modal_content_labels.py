"""Write the 7/8 content-label manifests of the corpora captured before the emulator's 7/8 fix.

See tools/content_labels.py.

    modal run tools/modal_content_labels.py --dry-run   # build and count, write nothing
    modal run tools/modal_content_labels.py

One immutable root, LABELS_ROOT: labels.json (marker and counts) and one <corpus>.json per corpus, each frame the
emulator named fidi-tip-7 or fidi-tip-8 with its file, sha256, stored row label and content label from the corpus's
own DOM truth (valori.csv; emulator-shapes-v1 has none at its root, so its capture shards' per-screen fields). The
corpora are only read. Every manifest is built before anything is written; the run refuses an existing root, then
reads every manifest back through its corpus reader.
The test practices get their manifests too; no model reads them here.
"""

from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path
from typing import Any

import modal

from tools.content_labels import LABELS_MARKER, LABELS_ROOT, ROW_LABELLED, Relabel, content_label, write_labels

app = modal.App("bper-content-labels")
image = modal.Image.debian_slim(python_version="3.13").add_local_python_source(
    "tools.content_labels", "tools.window_shape_corpus", "tools.dino_router_benchmark", "tools.emulator_hd_corpus")
volume = modal.Volume.from_name("ocria-nano-train")
VOLUME = Path("/recvol")
HD = "emulator-hd-v1"
SHAPE_SETS = ("emulator-shapes-v2", "emulator-shapes-train-v1")
SHAPES_V1 = "emulator-shapes-v1"


def _csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream, delimiter=";"))


def _filled(rows: list[dict[str, str]]) -> dict[str, list[str]]:
    """The fields each screen's DOM truth fills (outcome other than VUOTO)."""
    found: dict[str, list[str]] = {}
    for row in rows:
        if row["Esito"] != "VUOTO":
            found.setdefault(row["Schermata"], []).append(row["Chiave"])
    return found


def _frames(rows: list[tuple[str, str, str, str, str]], filled: dict[str, list[str]]) -> list[Relabel]:
    """(screen, file, sha256, kind, practice) of every row-labelled frame -> its content label."""
    return [Relabel(file, sha256, ROW_LABELLED[kind], content_label(filled.get(screen, [])))
            for screen, file, sha256, kind, _ in rows if kind in ROW_LABELLED]


def _hd() -> tuple[dict[str, Any], list[Relabel], dict[str, str]]:
    archive = VOLUME / HD / "archive"
    meta = json.loads((archive / "screen_meta.json").read_text(encoding="utf-8"))
    roles = {row["Pratica"]: row["Ruolo"] for row in _csv(archive / "pratiche.csv")}
    rows = [(r["Schermata"], r["File"], r["SHA256"], meta[r["Schermata"].replace("/", "__")]["kind"], r["Pratica"])
            for r in _csv(archive / "schermate.csv")]
    marker = json.loads((archive / "corpus.json").read_text(encoding="utf-8"))
    return marker, _frames(rows, _filled(_csv(archive / "valori.csv"))), {r[1]: roles[r[4]] for r in rows}


def _shape_set(name: str) -> tuple[dict[str, Any], list[Relabel], dict[str, str]]:
    from tools.window_shape_corpus import _read_screens

    root = VOLUME / name
    screens = _read_screens(root)  # every screen, base-view duplicates included: the manifest covers them all
    rows = [(s.id, s.file, s.sha256, s.kind, s.practice) for s in screens]
    marker = json.loads((root / "corpus.json").read_text(encoding="utf-8"))
    return marker, _frames(rows, _filled(_csv(root / "valori.csv"))), {s.file: s.role for s in screens}


def _shard_entries(node: object) -> list[dict[str, Any]]:
    """Every screen record of a capture shard: a dict with its image hash and a list of field outcomes."""
    if isinstance(node, dict):
        truth = [key for key, value in node.items()
                 if isinstance(value, list) and value and isinstance(value[0], dict) and "field" in value[0]]
        found = [{**node, "_fields": node[truth[0]]}] if truth and "sha256" in node else []
        return found + [entry for value in node.values() for entry in _shard_entries(value)]
    return [entry for value in node for entry in _shard_entries(value)] if isinstance(node, list) else []


def _shapes_v1() -> tuple[dict[str, Any], list[Relabel], dict[str, str]]:
    root = VOLUME / SHAPES_V1
    roles = {row["Pratica"]: row["Ruolo"] for row in _csv(root / "pratiche.csv")}
    published = {r["File"]: r for r in _csv(root / "schermate.csv")}
    filled: dict[str, list[str]] = {}
    for shard in sorted((root / "capture-shards").glob("*.json")):
        for entry in _shard_entries(json.loads(shard.read_text(encoding="utf-8"))):
            row = published.get(entry.get("file", ""))
            if row is None or row["SHA256"] != entry["sha256"]:
                continue
            filled[row["Schermata"]] = [f["field"] for f in entry["_fields"] if f["outcome"] != "VUOTO"]
    rows = [(r["Schermata"], r["File"], r["SHA256"], r["Vista"], r["Pratica"]) for r in published.values()]
    missing = [r[1] for r in rows if r[3] in ROW_LABELLED and r[0] not in filled]
    if missing:
        raise ValueError(f"{SHAPES_V1}: no shard truth for {len(missing)} row-labelled frames, e.g. {missing[:3]}")
    marker = json.loads((root / "corpus.json").read_text(encoding="utf-8"))
    return marker, _frames(rows, filled), {r[1]: roles.get(r[4], "") for r in rows}


def _counts(frames: list[Relabel], roles: dict[str, str]) -> dict[str, dict[str, int]]:
    counts: dict[str, Counter] = {}
    for frame in frames:
        verdict = ("unchanged" if frame.new == frame.old else f"dropped (stored {frame.old})" if frame.new == "dropped"
                   else f"moved {frame.old}->{frame.new}")
        counts.setdefault(roles[frame.file], Counter())[verdict] += 1
    return {role: dict(sorted(found.items())) for role, found in sorted(counts.items())}


@app.function(image=image, cpu=2.0, memory=8192, timeout=1800, volumes={"/recvol": volume})
def write_manifests(dry_run: bool) -> dict[str, Any]:
    root = Path(LABELS_ROOT)
    if root.exists() and any(root.iterdir()):
        raise FileExistsError(f"The content labels are immutable: {root}")
    built = {HD: _hd(), SHAPES_V1: _shapes_v1(), **{name: _shape_set(name) for name in SHAPE_SETS}}
    summary: dict[str, Any] = {**LABELS_MARKER, "corpora": {
        name: {"corpus": marker, "frames": len(frames), "by_role": _counts(frames, roles)}
        for name, (marker, frames, roles) in built.items()}}
    if dry_run:
        return summary
    root.mkdir(parents=True, exist_ok=True)
    for name, (marker, frames, _) in built.items():
        write_labels(root / f"{name}.json", marker, frames)
    (root / "labels.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    volume.commit()
    return summary


@app.function(image=image, cpu=2.0, memory=8192, timeout=1800, volumes={"/recvol": volume})
def read_back() -> dict[str, Any]:
    """Every manifest through its reader: the label counts the measurements will see."""
    from tools.dino_router_benchmark import routing_examples
    from tools.emulator_hd_corpus import read_hd_corpus
    from tools.window_shape_corpus import read_shape_corpus

    volume.reload()
    root = Path(LABELS_ROOT)
    archive = VOLUME / HD / "archive"
    found: dict[str, Any] = {}
    for labels in (None, root / f"{HD}.json"):
        rows = routing_examples(read_hd_corpus(archive), labels)
        found[f"{HD} {'content' if labels else 'stored'}"] = {
            split: dict(sorted(Counter(r.label for r in rows
                                       if r.split == split and r.label in ("7", "8")).items()))
            for split in ("train", "calibration", "test")}
    for name in SHAPE_SETS:
        for labels in (None, root / f"{name}.json"):
            screens = read_shape_corpus(VOLUME / name, labels)
            found[f"{name} {'content' if labels else 'stored'}"] = {
                role: dict(sorted(Counter(s.label for s in screens
                                          if s.role == role and s.label in ("7", "8")).items()))
                for role in sorted({s.role for s in screens if s.role})}
    return found


@app.local_entrypoint()
def main(dry_run: bool = False) -> None:
    summary = write_manifests.remote(dry_run)
    print(json.dumps(summary["corpora"], indent=1))
    if not dry_run:
        print(json.dumps(read_back.remote(), indent=1))
