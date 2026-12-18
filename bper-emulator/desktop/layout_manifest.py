"""Audit the entire render plan and publish one PNG per distinct image with all graph references."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import json
from pathlib import Path
import shutil
from typing import Iterator

from PIL import Image
from pef_layout import (FIELDS, ROOT, SOURCE, SPLITS, Row, check_values, profiles, shapes, supplementary, views)
from tools.window_shape_corpus import aspect_bucket, lot_width_bucket


def index_images(rows: list[Row]) -> None:
    groups: dict[str,list[Row]] = defaultdict(list)
    for row in rows:
        groups[row["sha256"]].append(row)
    for digest, entries in groups.items():
        first = min(entries, key=lambda r:(not r["eligible"],r["id"]))
        for row in entries:
            if row["split"] != first["split"]:
                raise ValueError(f"Image reused across splits: {digest}")
            if row["values"] != first["values"] or row["practice"] != first["practice"]:
                raise ValueError(f"Conflicting image labels: {digest}")
            row["duplicate_of"] = first["id"] if first is not row else None
            row["fit"] = row["split"] == "train" and row["eligible"] and first is row


def plan(p: Row) -> Iterator[tuple[int,int,int,float,str]]:
    for index,(w,h,zoom) in enumerate(shapes(p)):
        yield w,h,zoom,1.0,("paired" if index < 5 else "rotated")
    for w,h,scale in supplementary(p):
        yield w,h,100,scale,("random" if scale == 1 else "scale")


def audit(raw: Path) -> list[Row]:
    rows = []
    for p in profiles():
        for w,h,zoom,dpr,kind in plan(p):
            suffix = "" if dpr == 1 else f"-dpr{dpr:g}"
            shape = f"{w}x{h}@{zoom}{suffix}"
            for view in views(p):
                uid = f'{p["key"]}-{view}-{w}x{h}-{zoom}{suffix}'
                folder = raw / p["split"]
                row = json.loads((folder/(uid+".json")).read_text(encoding="utf-8"))
                size = (round(w*dpr),round(h*dpr))
                path = folder / (uid+".png")
                if row["id"] != uid or row["file"] != path.name or tuple(row["image_size"]) != size:
                    raise ValueError(f"Wrong image metadata: {uid}")
                if any(row[k] != p[k] for k in ("split","practice","number","context","observation","state","phase")):
                    raise ValueError(f"Wrong practice: {uid}")
                if row["type"] != p["typeCode"] or row["badge"] != p["evidence"] or row["view"] != view:
                    raise ValueError(f"Unexpected classification: {uid}")
                if hashlib.sha256(path.read_bytes()).hexdigest() != row["sha256"]:
                    raise ValueError(f"Image digest: {uid}")
                with Image.open(path) as image:
                    if image.size != size or image.format != "PNG":
                        raise ValueError(f"Wrong native dimensions: {uid}")
                    image.verify()
                check_values(p,row["values"])
                for field in row["fields"]:
                    a,b,c,d = field["box"]
                    if not (0 <= a < c <= size[0] and 0 <= b < d <= size[1]):
                        raise ValueError(f"Box outside image: {uid}")
                row.update(shape=shape, bucket=lot_width_bucket(size[0]), aspect=aspect_bucket(size),
                           layout=kind, viewport=[w,h], device_scale_factor=dpr)
                rows.append(row)
    index_images(rows)
    if {k for r in rows if r["fit"] for k in r["values"]} != FIELDS:
        raise ValueError("Incomplete fitting vocabulary")
    return rows


def coverage(rows: list[Row], history: set[tuple[str,str,str]]) -> list[Row]:
    groups: dict[tuple[str,str],list[Row]] = defaultdict(list)
    for row in rows:
        groups[row["practice"],row["observation"]].append(row)
    result = []
    for group in groups.values():
        r = group[0]
        triple = (r["type"],r["state"],r["phase"])
        unique = [item for item in group if not item["duplicate_of"]]
        result.append({"Gruppo":r["split"], "Pratica":r["practice"], "Contesto":r["context"],
                       "Esempio":r["scenario"], "Riferimento elenco":r["observation"],
                       "Tabella nel video":r["table_reference"], "Tipo":r["type"], "Evidenza":r["badge"],
                       "Stato":r["state"], "Fase":r["phase"],
                       "Terna nel train precedente":"sì" if triple in history else "no",
                       "Viste":" ".join(sorted({item["view"] for item in group})),
                       "PNG distinti":len(unique), "PNG per addestramento":sum(item["fit"] for item in unique),
                       "Campi visibili":len({k for item in unique for k in item["values"]})})
    return result


def sources() -> dict[str,str]:
    site = ROOT / "bper-emulator/site"
    folder = Path(__file__).parent
    files = [SOURCE,SOURCE.with_name("casi-pef-beta.csv"),SOURCE.with_name("grafo.json"),
             ROOT/"src/edge-agent/assets/workflow.json",folder/"evidence.js",folder/"pef_layout.py",
             folder/"render_pef_layout.py",folder.parent/"pef_exercises.py",
             *(f for f in site.rglob("*") if f.is_file() and f.suffix in (".html",".css",".js"))]
    return {str(f.relative_to(ROOT)):hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(files)}


def publish(raw: Path, dest: Path) -> None:
    rows = audit(raw)
    summary = {}
    for split in SPLITS:
        folder = dest / split
        folder.mkdir(exist_ok=True, parents=True)
        items = [r for r in rows if r["split"] == split]
        for row in items:
            if row["duplicate_of"]:
                row["file"] = row["duplicate_of"]+".png"
                continue
            path = raw/split/row["file"]
            target = folder/path.name
            if target.exists():
                if hashlib.sha256(target.read_bytes()).hexdigest() != row["sha256"]:
                    raise ValueError(f"Refusing to overwrite {target}")
            else:
                try:
                    target.hardlink_to(path)
                except OSError:
                    shutil.copyfile(path,target)
        if {f.name for f in folder.glob("*.png")} != {r["file"] for r in items}:
            raise ValueError("Untracked images in destination")
        content = "".join(json.dumps(r,ensure_ascii=False)+"\n" for r in items).encode()
        (folder/"manifest.jsonl").write_bytes(content)
        unique = [r for r in items if not r["duplicate_of"]]
        summary[split] = dict(practices=len({r["practice"] for r in items}), observations=len(items),
                              png=len(unique), eligible=sum(r["eligible"] for r in unique),
                              fit=sum(r["fit"] for r in unique), native=Counter(r["shape"] for r in unique),
                              keys=Counter(k for r in unique if r["eligible"] for k in r["values"]),
                              manifest_sha256=hashlib.sha256(content).hexdigest())
    old = ROOT / "data/pef-beta/lilt/train/manifest.jsonl"
    previous = {(r["tipo"],r["stato"],r["fase"] or "") for r in map(json.loads,old.read_text().splitlines())}
    matrix = coverage(rows,previous)
    with (dest/"copertura.csv").open("w",encoding="utf-8-sig",newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(matrix[0]))
        writer.writeheader()
        writer.writerows(matrix)
    summary["sources"] = sources()
    (dest/"summary.json").write_text(json.dumps(summary,indent=2)+"\n",encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw",type=Path)
    parser.add_argument("dest",type=Path)
    args = parser.parse_args()
    publish(args.raw, args.dest)
