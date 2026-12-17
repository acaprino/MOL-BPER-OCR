"""Replay the released LiLT on the frozen OCR words and compare the decoder one field at a time."""
from collections import Counter, defaultdict
from pathlib import Path
import argparse
import gzip
import hashlib
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from training.evaluation import METRIC_VERSION, classify_value, decode_fields
from training.model import predict

MODEL = ROOT / "models/lilt"


def compare(rows, reference, predictions):
    previous = {r["id"]: r["mismatches"] for r in reference["errors"]}
    counts = defaultdict(Counter)
    changes, review = [], {}
    if {r["id"] for r in rows} != reference["role_hashes"].keys() or len(rows) != len(reference["role_hashes"]):
        raise ValueError("The reference and current evaluation populations differ")
    for row, (roles, probabilities) in zip(rows, predictions, strict=True):
        uid = row["id"]
        if hashlib.sha256(json.dumps(roles).encode()).hexdigest() != reference["role_hashes"][uid]:
            raise ValueError(f"{uid}: LiLT predictions changed, cannot isolate decoder effect")
        rejected = set()
        values = decode_fields(row, roles, probabilities, review=rejected)
        if rejected:
            review[uid] = sorted(rejected)
        width, height = row["image_size"]
        groups = ("total", f"{width}x{height}", row["view"])
        for key, expected in row["values"].items():
            before = previous.get(uid, {}).get(key, "correct")
            after = classify_value(key, expected, values.get(key))
            for group in (*groups, "field:"+key):
                counts[group]["before_"+before] += 1
                counts[group]["after_"+after] += 1
            if before != after:
                changes.append(dict(id=uid, field=key, before=before, after=after))
    totals = counts["total"]
    if any(totals["before_"+s] != reference["metrics"]["all"].get(s, 0) for s in ("correct","wrong","missing")):
        raise ValueError("Field baseline mismatch")
    passed = all(c["after"] == "correct" for c in changes)
    return dict(passed=passed, pages=len(rows), counts=counts, changes=changes, review=review)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    from transformers import AutoTokenizer, LiltForTokenClassification

    roles = json.loads((MODEL / "labelmap.json").read_text(encoding="utf-8"))["roles"]
    tokenizer = AutoTokenizer.from_pretrained(MODEL, use_fast=True, local_files_only=True)
    model = LiltForTokenClassification.from_pretrained(MODEL, local_files_only=True).eval()
    result = dict(metric=METRIC_VERSION)
    for split, name in (("val", "validation"), ("test", "holdout")):
        path = ROOT / "data/pef-beta/lilt" / split / "samples.jsonl.gz"
        with gzip.open(path, "rt", encoding="utf-8") as file:
            rows = list(map(json.loads, file))
        ref = ROOT / f"models/pef-beta/lilt-{name}.json"
        baseline = json.loads(ref.read_text(encoding="utf-8"))["baseline"]
        result[split] = compare(rows, baseline, (predict(model, tokenizer, r, roles) for r in rows))
        result[split]["samples_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    result["passed"] = (result["val"]["passed"] and result["test"]["passed"]
                        and result["test"]["counts"]["total"]["after_correct"] >= 465)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2)+"\n", encoding="utf-8")
    if not result["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
