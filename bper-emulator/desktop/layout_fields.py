"""Generate offline word labels and compare the shipped field reader on paired PEF renders."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import gzip
import hashlib
import json
from pathlib import Path
import sys
import unicodedata

from pef_layout import CREDIT, ROOT, Row

sys.path.insert(0, str(ROOT / "src"))
from training.schema import field_role
from training.evaluation import classify_value, decode_fields, METRIC_VERSION
from training.model import predict

CONTROL = "1912x1012@100"
MODEL = ROOT / "models/lilt"
# Fixed before scoring. Include supplementary settings when that practice was rendered.
PROBE = {"C01":"p1 hover p3 p6 p7", "C03":"p5", "C04":"p3", "C08":"p1 note_open",
         "C10":"p1 p8", "C13":"p1 p6", "C20":"p1 p2", "P_V12":"p4"}


def compact(text: str) -> str:
    return "".join(unicodedata.normalize("NFKC", text).casefold().split())


def align(row: Row, ocr: Row) -> Row:
    if (row["id"], row["sha256"]) != (ocr["id"], ocr["sha256"]):
        raise ValueError(f"OCR and image disagree for {row['id']}")
    words = ocr["words"]
    assignments: dict[int,set[str]] = defaultdict(set)
    ignore: set[int] = set()
    unmatched: set[str] = set()
    for item in row["fields"]:
        key = item["campo"]
        if key not in row["values"] or (key in CREDIT and item.get("riga") != 1):
            continue
        a,b,c,d = item["box"]
        inside = [i for i,w in enumerate(words) if a-2 <= (w["x0"]+w["x1"])/2 <= c+2
                  and b-2 <= (w["y0"]+w["y1"])/2 <= d+2]
        if compact(" ".join(words[i]["text"] for i in inside)) != compact(item["valore"]):
            unmatched.add(key)
            ignore.update(inside)
            ignore.update(i for i,w in enumerate(words) if min(c,w["x1"]) > max(a,w["x0"])
                          and min(d,w["y1"]) > max(b,w["y0"]))
        else:
            for i in inside:
                assignments[i].add(key)
    labels = []
    for i in range(len(words)):
        keys = assignments[i]
        if len(keys) > 1 or i in ignore:
            unmatched.update(keys)
            labels.append("IGNORE")
        else:
            labels.append(field_role(next(iter(keys))) if keys else "O")
    sample = {k: row[k] for k in ("id","practice","split","sha256","image_size","view","values")}
    return dict(sample, words=words, labels=labels, unmatched=sorted(unmatched), in_scope=ocr["in_scope"])


def paired(rows: list[Row], shape: str) -> Row:
    reference = {r["pair"]:r for r in rows if r["shape"] == CONTROL}
    result = dict(pairs=0, fields=0, control=0, current=0, lost=0, gained=0)
    for row in rows:
        if row["shape"] != shape:
            continue
        other = reference[row["pair"]]
        common = set(row["values"]) & set(other["values"])
        result["pairs"] += int(bool(common))
        for key in common:
            if row["values"][key] != other["values"][key]:
                raise ValueError(f"Different targets for {key} in {row['pair']}")
            before = other["status"][key] == "correct"
            after = row["status"][key] == "correct"
            result["fields"] += 1
            result["control"] += before
            result["current"] += after
            result["lost"] += before and not after
            result["gained"] += after and not before
    return result


def read_ocr(rows: list[Row], base: Path, cache: Path, detector: Path) -> None:
    import cv2
    import numpy as np
    from PIL import Image
    cv2.setNumThreads(1)
    sys.path.insert(0, str(ROOT / "src/edge-agent"))
    from offline_extraction import OfflineExtractionPipeline, build_ocr_words, is_bper_ocr_screen

    engine = OfflineExtractionPipeline(models_root=MODEL.parent, det_path=detector, threads=1,
                                       lilt_model=object(), tokenizer=object())
    cache.mkdir(parents=True, exist_ok=True)
    for row in rows:
        dest = cache / (row["id"]+".json")
        if dest.exists():
            if json.loads(dest.read_text(encoding="utf-8"))["sha256"] != row["sha256"]:
                raise ValueError(f"Stale cache: {dest}")
            continue
        path = base / row["file"]
        if hashlib.sha256(path.read_bytes()).hexdigest() != row["sha256"]:
            raise ValueError(f"Invalid image: {path}")
        with Image.open(path) as image:
            rgb = np.asarray(image.convert("RGB"))
            lines = engine._recognize_lines(rgb, np.asarray(image.convert("L")))
        words = [{k:v for k,v in w.items() if k in ("text","x0","x1","y0","y1","row","score")}
                 for w in build_ocr_words(lines, rgb)]
        result = dict(id=row["id"], sha256=row["sha256"], words=words, in_scope=is_bper_ocr_screen(lines,words))
        tmp = dest.with_suffix(".tmp")
        tmp.write_text(json.dumps(result, ensure_ascii=False, default=lambda x:x.item()), encoding="utf-8")
        tmp.replace(dest)


def evaluate(samples: list[Row], rows: list[Row]) -> Row:
    from transformers import AutoTokenizer, LiltForTokenClassification

    roles = json.loads((MODEL / "labelmap.json").read_text())["roles"]
    tokenizer = AutoTokenizer.from_pretrained(MODEL, use_fast=True, local_files_only=True)
    model = LiltForTokenClassification.from_pretrained(MODEL, local_files_only=True).eval()
    predictions = []
    for sample in samples:
        # No expected values, page type or state as model inputs.
        inputs = {k:sample[k] for k in ("words","image_size")}
        tags,confidence = predict(model,tokenizer,inputs,roles)
        predictions.append(decode_fields(inputs,tags,confidence) if sample["in_scope"] else {})
    return report_predictions(samples, rows, predictions)


def common_scores(rows: list[Row], shapes: list[str]) -> Row:
    """Intersect by practice, state, view and field, after removing identical PNGs."""
    series = {shape: {(r["pair"],k):v for r in rows if r["shape"] == shape
                      for k,v in r["status"].items()} for shape in shapes}
    shared = set.intersection(*(set(values) for values in series.values()))
    scores = {shape: Counter(values[key] for key in sorted(shared)) for shape,values in series.items()}
    diagnostics: Counter = Counter()
    by_view: dict[str,Counter] = defaultdict(Counter)
    for row in rows:
        if row["shape"] not in series:
            continue
        for key,outcome in row["status"].items():
            if (row["pair"],key) in shared:
                by_view[row["pair"].rsplit("-",1)[-1]][outcome] += 1
                if key in row["diagnostics"]:
                    diagnostics[row["diagnostics"][key]] += 1
    return dict(pairs=len({pair for pair,_ in shared}),fields=len(shared),scores=scores,
                by_view=by_view,diagnostics=diagnostics)


def explain_errors(sample: Row, status: dict[str,str]) -> dict[str,str]:
    """Counterfactual only. Keep the actual OCR words and decoder, replace predicted roles."""
    errors = {k for k,v in status.items() if v != "correct"}
    if not errors:
        return {}
    oracle = decode_fields(sample, sample["labels"])
    reasons = {}
    for key in sorted(errors):
        if key in sample["unmatched"]:
            reasons[key] = "unaligned"
        elif classify_value(key,sample["values"][key],oracle.get(key)) == "correct":
            reasons[key] = "recovered_from_roles"
        else:
            reasons[key] = "still_wrong_with_roles"
    return reasons


def report_predictions(samples: list[Row], rows: list[Row], predictions: list[Row]) -> Row:
    results = []
    groups: dict[str,Counter] = defaultdict(Counter)
    extras: Counter = Counter()
    blank_phase = dict(checked=0, invented=0)
    for sample,row,fields in zip(samples,rows,predictions,strict=True):
        if sample["id"] != row["id"]:
            raise ValueError("Prediction order mismatch")
        if row["state"] == "APP" and row["view"] in ("p1","p2","p3"):
            blank_phase["checked"] += 1
            blank_phase["invented"] += int(bool(fields.get("fase")))
        extras.update(set(fields)-set(row["values"]))
        status = {k:classify_value(k,v,fields.get(k)) for k,v in row["values"].items()}
        reasons = explain_errors(sample,status)
        shape = row["shape"]
        # Empty phases are a separate false-positive check, outside the visible-value denominator.
        for key,outcome in status.items():
            for group in ("all",shape,"view:"+row["view"],"key:"+key,"width:"+row["bucket"],"aspect:"+row["aspect"]):
                groups[group][outcome] += 1
                if outcome != "correct":
                    groups[group][reasons[key]] += 1
        results.append(dict(id=row["id"], shape=shape, pair=row["pair"], values=row["values"],
                            extra_fields=sorted(set(fields)-set(row["values"])),
                            status=status, diagnostics=reasons, unmatched=sample["unmatched"], predictions=fields,
                            in_scope=sample["in_scope"], blank_phase_reported=bool(
                                row["state"]=="APP" and row["view"] in ("p1","p2","p3") and fields.get("fase"))))
    primary = [CONTROL, "2560x1440@100", "2880x1620@100", "1912x1012@90", "1912x1012@110"]
    return dict(metric=METRIC_VERSION, groups=groups, extra_fields=extras, blank_phase=blank_phase,
                common=common_scores(results,primary),
                paired={shape:paired(results,shape) for shape in sorted({r["shape"] for r in rows})},
                results=results)


def compare_readings(before: list[Row], after: list[Row]) -> Row:
    """Track every formerly correct field even when more fields are gained elsewhere."""
    previous = {r["id"]: r for r in before}
    if len(previous) != len(before) or len(before) != len(after) or set(previous) != {r["id"] for r in after}:
        raise ValueError("Both runs must cover the same unique screenshots")
    total = Counter(retained=0, gained=0, lost=0, unresolved=0)
    by_shape: dict[str, Counter] = {}
    losses = []
    invented = []
    for row in after:
        old = previous[row["id"]]
        if any(row[key] != old[key] for key in ("pair", "values", "shape")):
            raise ValueError(f"Different comparison target for {row['id']}")
        counts = by_shape.setdefault(row["shape"], Counter(retained=0, gained=0, lost=0, unresolved=0))
        for key in row["values"]:
            was = old["status"][key] == "correct"
            now = row["status"][key] == "correct"
            if was and not now:
                losses.append({"id": row["id"], "field": key})
            outcome = ("retained" if now else "lost") if was else ("gained" if now else "unresolved")
            total[outcome] += 1
            counts[outcome] += 1
        if row["blank_phase_reported"] and not old["blank_phase_reported"]:
            invented.append(row["id"])
    return dict(all=total, by_shape=by_shape, losses=losses, invented_phases=invented)


def compare_baseline(folder: Path, samples: list[Row], report: Row) -> Row:
    """Bind the baseline to its original OCR archive and to the exact same PNGs."""
    previous = json.loads((folder / "probe-results.json").read_text(encoding="utf-8"))
    archive = (folder / "probe.jsonl.gz").read_bytes()
    if hashlib.sha256(archive).hexdigest() != previous["probe_sha256"]:
        raise ValueError("Baseline OCR digest mismatch")
    old = list(map(json.loads, gzip.decompress(archive).splitlines()))
    if sorted((r["id"], r["sha256"]) for r in old) != sorted((r["id"], r["sha256"]) for r in samples):
        raise ValueError("Baseline and candidate must use the same images")
    return dict(metric=previous["metric"], probe_sha256=previous["probe_sha256"],
                **compare_readings(previous["results"], report["results"]))


def select_rows(rows: list[Row], training: bool) -> list[Row]:
    split = "train" if training else "val"
    if not rows or any(r["split"] != split for r in rows):
        raise ValueError("Invalid partition")
    if training:
        return [r for r in rows if r["fit"] and not r["duplicate_of"]]
    return [r for r in rows if r["view"] in PROBE[r["context"]].split() and not r["duplicate_of"]]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base",type=Path)
    parser.add_argument("cache", type=Path)
    parser.add_argument("--detector", type=Path, help="Run OCR only, using this local detector")
    parser.add_argument("--train",action="store_true",help="Prepare all unique fitting rows instead of the validation probe")
    parser.add_argument("--baseline", type=Path, help="Compare validation fields with a frozen probe directory")
    args = parser.parse_args()
    if args.baseline and (args.detector or args.train or args.baseline.resolve() == (args.base / "val").resolve()):
        parser.error("--baseline needs a separate frozen directory and a validation scoring run")
    base = args.base / ("train" if args.train else "val")
    rows = list(map(json.loads,(base/"manifest.jsonl").read_text(encoding="utf-8").splitlines()))
    rows = select_rows(rows,args.train)
    if args.detector:
        read_ocr(rows,base,args.cache,args.detector)
        return
    samples = [align(r,json.loads((args.cache/(r["id"]+".json")).read_text(encoding="utf-8"))) for r in rows]
    report = None if args.train else evaluate(samples,rows)
    if report is not None and args.baseline:
        report["comparison"] = compare_baseline(args.baseline, samples, report)
    save(base, samples, report)
    if report is not None and args.baseline:
        delta = report["comparison"]
        print(delta["all"])
        if delta["losses"] or delta["invented_phases"]:
            raise SystemExit("Regression detected. See comparison in probe-results.json")


def save(base: Path, samples: list[Row], report: Row | None) -> None:
    name = "samples" if report is None else "probe"
    content = "".join(json.dumps(s,ensure_ascii=False)+"\n" for s in samples).encode()
    archive = gzip.compress(content,mtime=0)
    (base/(name+".jsonl.gz")).write_bytes(archive)
    if report is not None:
        report["probe_sha256"] = hashlib.sha256(archive).hexdigest()
        with (MODEL/"model.safetensors").open("rb") as stream:
            report["model_sha256"] = hashlib.file_digest(stream,"sha256").hexdigest()
        report["inputs"] = {str(f.relative_to(ROOT)):hashlib.sha256(f.read_bytes()).hexdigest()
                            for f in (MODEL/"tokenizer.json",MODEL/"labelmap.json",MODEL/"config.json",
                                      MODEL.parent/"ocria-nano-rec/rec_latin.onnx", ROOT/"src/training/evaluation.py",
                                      ROOT/"src/edge-agent/offline_extraction.py",Path(__file__).resolve())}
        (base/"probe-results.json").write_text(json.dumps(report,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
        print(report["paired"])


if __name__ == "__main__":
    main()
