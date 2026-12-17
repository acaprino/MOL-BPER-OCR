"""Reproduce the two capture decisions on the same pixels. The locator lane needs only Pillow and NumPy.

Run from the repository root with python -m tools.capture_gate. Reports are written even on refusal.
Validation is for development. Use the independent lot only with fixed code and weights.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from PIL import Image

from tools.desktop_scenes import patch_grid, patch_labels
from tools.train_screen_head import APPLICATION, PAGE_KEY, STEP_PAGE, Embedder, corpus_rows, screen_picture
from dinov3_router import SCREEN_WIDTH, screen_geometry
from screen_decision import box_to_pixels, decide_page
from screen_head import ScreenReading, read_head
from screen_identity import ScreenIdentity
from frame_normalize import narrows_monitor, window_clipped_sides
from window_finder import frame_window_in_work_area

ROOT = Path(__file__).resolve().parents[1]
INSTALLED = ROOT / "src/edge-agent/assets/templates/bper/screen-head.json"
CANDIDATE = ROOT / "models/pef-beta/screen-head-patch.json"
CORPUS = ROOT / "data/desktop-multiapp"
HOLDOUT = ROOT / "data/pef-beta/desktop"


def crop_complete(crop, viewport, window):
    """Include the entire viewport, including the identity strip. Allow the window's own chrome."""
    def contains(outer, inner):
        return (outer[0] <= inner[0] and outer[1] <= inner[1]
                and inner[2] <= outer[2] and inner[3] <= outer[3])

    return bool(crop and viewport and window and contains(crop, viewport) and contains(window, crop))


def patch_boxes(size, viewport):
    """Round like the label rasterizer, then move one boundary at a time by one patch."""
    ys, xs = np.nonzero(patch_labels(size, viewport, 1, SCREEN_WIDTH))
    if not len(xs):
        raise ValueError(f"No visible patch in {viewport}")
    limits = patch_grid(size, SCREEN_WIDTH) * 2
    base = [int(xs.min()), int(ys.min()), int(xs.max()+1), int(ys.max()+1)]
    variants = [base]
    for side in range(4):
        for delta in (-1, 1):
            shifted = base.copy()
            shifted[side] += delta
            if (0 <= shifted[side] <= limits[side] and
                    shifted[0] < shifted[2] and shifted[1] < shifted[3]):
                variants.append(shifted)
    return [tuple(round(x*s/n) for x,s,n in zip(box, size*2, limits)) for box in variants]


def paired_failures(rows):
    failures = []
    for r in rows:
        a, b = r["installed"]["result"], r["candidate"]["result"]
        if ((a == "correct" and a != b) or
                (b in {"wrong", "invalid_crop", "false_capture"} and
                 (b != a or r["installed"].get("page") != r["candidate"].get("page")))):
            failures.append(r["id"])
    return failures


def summary(rows):
    """An aggregate gain can never offset one lost page, new false accept or invalid crop."""
    missing = []
    for label, check in (("small", lambda r: r["share"] < .45),
                         ("reference", lambda r: r["reference"]),
                         ("maximized", lambda r: r["state"] == "maximized"),
                         ("free", lambda r: r["state"] == "free")):
        if not any(r["expected"] and check(r) for r in rows):
            missing.append(label)
    if not any(not r["expected"] for r in rows):
        missing.append("negative")
    groups = defaultdict(lambda: defaultdict(Counter))
    for row in rows:
        for group in ("total", row["state"], row["size"], "theme:"+row["theme"],
                      "bar:"+row.get("bar", "unknown")+"/"+row["theme"],
                      row["expected"] or "negative", "small" if row["share"] < .45 else "large"):
            for name in ("installed", "candidate"):
                for step in ("raw", "after", "result"):
                    if step not in row[name]:
                        continue
                    groups[group][name][step+"_"+row[name][step]] += 1
    lost = paired_failures(rows)
    required = [r["id"] for r in rows if r["expected"] and (r["reference"] or r["share"] < .45)
                and r["candidate"]["result"] != "correct"]
    unsafe = [r["id"] for r in rows if r["candidate"]["result"] in {"wrong", "invalid_crop", "false_capture"}]
    return dict(passed=not (missing or lost or required or unsafe), unsafe=unsafe, missing_coverage=missing, regressions=lost,
                required_misses=required, counts=groups)


def outcome(expected, page):
    if not expected:
        return "false_capture" if page else "reject"
    return "correct" if page == expected else "wrong" if page else "miss"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def ensure_independent(rows, previous):
    for field in ("id", "group", "sha256"):
        seen = {r[field] for r in previous}
        if any(not r[field] or r[field] in seen for r in rows):
            raise ValueError(f"Missing or reused {field}")


def records(source, fresh):
    if source == "validation":
        rows = [r for r in corpus_rows(CORPUS) if r["split"] == "validazione"]
        by_id = {r["id"]: r for r in rows}
        with (CORPUS / "manifest.jsonl").open(encoding="utf-8") as file:
            for entry in map(json.loads, file):
                if entry["id"] in by_id:
                    by_id[entry["id"]]["window_original"] = entry.get("window_original")
                    by_id[entry["id"]]["bar"] = entry.get("barra", "unknown")
        return CORPUS, rows
    folder = HOLDOUT if source == "holdout" else fresh
    if not folder:
        raise ValueError("Supply the independent directory with --fresh")
    rows = [json.loads(line) for line in (folder / "manifest.jsonl").read_text(encoding="utf-8").splitlines()]
    if not rows or any(r["split"] != "test" or r["fit"] is not False for r in rows):
        raise ValueError("Only a separate held-out set is eligible")
    if len({r["id"] for r in rows}) != len(rows) or len({r["sha256"] for r in rows}) != len(rows):
        raise ValueError("Duplicate image or ID")
    if source == "fresh":
        ensure_independent(rows, corpus_rows(CORPUS) + records("holdout", None)[1])
    return folder, rows


def sample(folder, row, route):
    path = folder / (row.get("content") or row["file"])
    if not path.resolve().is_relative_to(folder.resolve()) or digest(path) != row["sha256"]:
        raise ValueError(f"{path}: hash mismatch")
    image = Image.open(path).convert("RGB")
    if list(image.size) != row["monitor"]:
        raise ValueError(f"{path}: size mismatch")
    window, page = row["window_box"], row["viewport_box"]
    clipped = ()
    if route == "window" and window:
        clipped = window_clipped_sides(row.get("window_original") or window,
                                       dict(width=image.width, height=image.height))
        image = image.crop(window)
        page = tuple(v-window[i%2] for i,v in enumerate(page)) if page else None
        window = (0, 0, *image.size)
    size = (page[2]-page[0], page[3]-page[1]) if page else (0, 0)
    meta = dict(clipped=clipped, bar=row.get("bar", "unknown"), id=row["id"], state=row["window_state"], theme=row["theme"], view=row["page"],
                monitor=row["monitor"], size=f"{size[0]}x{size[1]}", reference=size == (1912,1012),
                expected=PAGE_KEY.get(row["label"]), share=size[0]*size[1]/float(np.prod(row["monitor"])))
    return image, window, page, meta


def observe(image, reading, expected, viewport, window, monitor_size, clipped=()):
    rect, reason = None, "outside"
    raw = reading.identity.page
    page = None
    if raw and reading.box:
        box = box_to_pixels(reading.box, image.size)
        within_os = narrows_monitor(image.size, monitor_size)
        rect, visibility = frame_window_in_work_area(image, box, within_os_window=within_os)
        decision = decide_page(image, reading, rect)
        reason = decision.reason or ("partial" if visibility.partial or clipped else "visible")
        page = None if visibility.partial or clipped else decision.page
    after = outcome(expected, page)
    result = "invalid_crop" if after == "correct" and not crop_complete(rect, viewport, window) else after
    return dict(raw=outcome(expected, raw), head=raw, box=reading.box, share=reading.share, crop=rect,
                reason=reason, page=page, after=after, result=result)


def locate(image, window, viewport, meta):
    page = meta["expected"] or PAGE_KEY[STEP_PAGE[meta["view"]]]
    observations = []
    for box in patch_boxes(image.size, viewport):
        normalized = tuple(v/s for v,s in zip(box, image.size*2))
        reading = ScreenReading(ScreenIdentity(APPLICATION, page), 1., normalized)
        observations.append(observe(image, reading, meta["expected"], viewport, window, meta["monitor"], meta["clipped"]))
    first = observations[0]
    return dict(**meta, base=first, changed=any(o["page"] != first["page"] for o in observations),
                crop_changed=any(o["crop"] != first["crop"] for o in observations),
                variants=observations[1:])


def locator_summary(rows):
    groups = defaultdict(Counter)
    issues = []
    for r in rows:
        for group in ("total", r["state"] if r["expected"] else "blocked"):
            groups[group][r["base"]["result"]] += 1
            groups[group]["changed"] += int(r["changed"])
            groups[group]["crop_changed"] += int(r["crop_changed"])
        if any(o["result"] not in {"correct", "reject"} for o in [r["base"], *r["variants"]]):
            issues.append(r["id"])
    return dict(passed=bool(rows) and not issues, issues=issues, counts=groups)


def measure(folder, rows, route, lane, candidate, tokens=None):
    if lane == "worker":
        from tools.capture_worker_probe import measure_worker
        return measure_worker(folder, rows, route, candidate)
    outputs = []
    if lane == "heads":
        heads = {key: read_head(path, screen_geometry()) for key,path in
                 (("installed", INSTALLED), ("candidate", candidate))}
        embedder = None if tokens else Embedder()
    for i, row in enumerate(rows):
        if i % 50 == 0:
            print(route, lane, i+1, "/", len(rows), flush=True)
        if lane == "locator" and row["label"] not in PAGE_KEY and not (
                row["window_state"] in ("outside", "overlap") and row["label"] == "pef_altra"
                and isinstance(row["page"], int) and row["page"] in STEP_PAGE):
            continue
        frame, window, viewport, meta = sample(folder, row, route)
        if lane == "locator":
            outputs.append(locate(frame, window, viewport, meta))
        else:
            if tokens:
                patches, grid = tokens.of(i)
            else:
                _, patches, grid = embedder.tokens(screen_picture(frame))
                if folder == CORPUS and route == "monitor":
                    patches = patches.astype(np.float16).astype(np.float32)
            for name, head in heads.items():
                meta[name] = observe(frame, head.read(patches, grid), meta["expected"], viewport, window,
                                     meta["monitor"], meta["clipped"])
            outputs.append(meta)
    stats = locator_summary(outputs) if lane == "locator" else summary(outputs)
    return dict(**stats, rows=outputs)


def gate_passes(runs):
    """Require paired validation as well as both paths on the independent cases."""
    expected = {route+"_"+stage for route in ("monitor", "window") for stage in ("locator", "heads", "worker")}
    expected.add("validation_locator")
    return (all(runs.get(key, {}).get("passed") for key in expected)
            and all(runs.get(key, {}).get("regressions") == []
                    for key in ("validation_heads", "holdout_monitor", "holdout_window")))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", choices=("validation","holdout","fresh"), default="validation")
    parser.add_argument("--fresh", type=Path)
    parser.add_argument("--route", choices=("monitor","window","session","both"), default="both")
    parser.add_argument("--mode", choices=("locator","heads","worker","gate"), default="locator")
    parser.add_argument("--candidate", type=Path, default=CANDIDATE)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.mode == "gate" and (args.source != "fresh" or args.route != "both"):
        parser.error("Use --source fresh --fresh DIR and both routes for the promotion gate")
    folder, rows = records(args.source, args.fresh)
    routes = ("monitor", "window") if args.route == "both" else (args.route,)
    lanes = ("locator", "heads", "worker") if args.mode == "gate" else (args.mode,)
    runs = {}
    for route in routes:
        for lane in lanes:
            runs[route+"_"+lane] = measure(folder, rows, route, lane, args.candidate)
    if args.mode == "gate":
        holdout, probes = records("holdout", None)
        for route in routes:
            runs["holdout_"+route] = measure(holdout, probes, route, "heads", args.candidate)
        validation, examples = records("validation", None)
        for lane in ("locator", "heads"):
            runs["validation_"+lane] = measure(validation, examples, "monitor", lane, args.candidate)
    passed = args.mode == "gate" and gate_passes(runs)
    result = dict(source=args.source, installed=digest(INSTALLED), candidate=digest(args.candidate),
                  manifest=digest(folder / ("examples.jsonl" if folder == CORPUS else "manifest.jsonl")),
                  passed=passed, runs=runs)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=1, ensure_ascii=False)+"\n", encoding="utf-8")
    print(("PASS" if passed else "BLOCKED") if args.mode == "gate" else "MEASURED", args.out)
    if args.mode == "gate" and not passed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
