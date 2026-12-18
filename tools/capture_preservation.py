"""Compare two capture_gate --mode heads reports over time, including accepted crops.

A preserved comparison can still contain unsafe captures. It never grants promotion.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
from typing import Any

from tools.capture_gate import paired_failures

Row = dict[str, Any]


def _index(rows: list[Row]) -> dict[str, Row]:
    by_id = {row["id"]: row for row in rows}
    if not by_id or len(by_id) != len(rows):
        raise ValueError("Empty or duplicate observations")
    return by_id


def _results(pairs: list[Row]) -> Row:
    groups: dict[str, Counter] = defaultdict(Counter)
    changes, recovered, changed_crops, unsafe = [], [], [], []
    for row in pairs:
        uid = row["id"]
        before, after = row["installed"], row["candidate"]
        area = row["share"]
        cohort = "small" if area < .45 else "medium" if area < .75 else "large"
        labels = ["total", "shape:" + row["state"], "size:" + row["size"], "theme:" + row["theme"]]
        if row["expected"]:
            labels.append(cohort)
            if row["reference"]:
                labels.append("reference")
        for group in labels:
            groups[group]["before_" + before["result"]] += 1
            groups[group]["after_" + after["result"]] += 1
        if after["result"] == "correct":
            if before["result"] != "correct":
                recovered.append(uid)
            elif before["crop"] != after["crop"]:
                changed_crops.append(uid)
        elif after["result"] != "reject" and after["result"] != "miss":
            unsafe.append(uid)
        if any(before[k] != after[k] for k in ("head", "page", "result", "crop")):
            changes.append(dict(id=uid, expected=row["expected"], share=area, before=before, after=after))
    regressions = paired_failures(pairs)
    return dict(preserved=not (regressions or changed_crops), regressions=regressions, recovered=recovered,
                changed_valid_crops=changed_crops, unsafe=unsafe, changes=changes, groups=groups)


def compare(before: Row, after: Row) -> Row:
    """Compare installed to installed and candidate to candidate, paired by ID on each route."""
    if any(not before[field] or before[field] != after[field] for field in ("manifest", "installed")):
        raise ValueError("Different corpus or installed weights")
    routes = set(before["runs"])
    if (not routes or routes != set(after["runs"])
            or not routes <= {"monitor_heads", "window_heads", "session_heads"}):
        raise ValueError("Supply matching heads reports")
    runs = {}
    for route in sorted(routes):
        old, new = (_index(report["runs"][route]["rows"]) for report in (before, after))
        if old.keys() != new.keys() or any(
                old[uid][field] != new[uid][field] for uid in old
                for field in ("expected", "share", "state", "reference", "theme", "size")):
            raise ValueError("Different frames or labels")
        runs[route] = {
            key: _results([dict(old[uid], installed=old[uid][key], candidate=new[uid][key]) for uid in old])
            for key in ("installed", "candidate")
        }
    return dict(manifest=before["manifest"], installed=before["installed"],
                previous=before["candidate"], candidate=after["candidate"], runs=runs,
                preserved=all(report["preserved"] for run in runs.values() for report in run.values()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--before", type=Path, required=True)
    parser.add_argument("--after", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    result = compare(json.loads(args.before.read_bytes()), json.loads(args.after.read_bytes()))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    if not result["preserved"]:
        raise SystemExit(1)
