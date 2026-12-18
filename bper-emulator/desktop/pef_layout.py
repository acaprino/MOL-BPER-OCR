"""Paired native PEF renders. Only structural descriptors come from the video index."""
from __future__ import annotations

import csv
import json
import math
from pathlib import Path
import sys
from typing import Any, Iterator

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE.parent))
from tools.window_shape_corpus import random_viewports
from pef_exercises import SOURCE, _exercise
from desktop_cases import money

Row = dict[str, Any]
STEPS = json.loads((ROOT / "src/edge-agent/assets/workflow.json").read_text())["applications"][0]["steps"]
FIELDS = {k for step in STEPS for k in step["expected_fields"]}
CREDIT = set(STEPS[4]["expected_fields"])
SPLITS = {"train": range(1, 25), "val": (1, 3, 4, 8, 10, 13, 20, 24),
          "test": (2, 6, 9, 12, 14, 17, 20, 22)}
EXTRA = [(1280,1025), (1920,1053), (1912,1030), (2160,1200), (1536,940)]
SURNAMES = ("ALBINI BARATTI CAVALLERI DESIO FABBRINI GALLONE LANFRANCHI MARCONI "
            "NARDI OLIVIERI PIRANI RONDINI SALVETTI TANZI VILLA ZORZI").split()
GIVEN = "LUCIA SERGIO IRENE GUIDO GIULIA PIETRO EMILIA ENRICO BIANCA LUCA TERESA DANIELE MARA NICOLO".split()


def _identity(p: Row, index: int) -> None:
    people = [s for s in p["subjects"] if s["profile"] not in ("fund","joint")]
    for j, member in enumerate(people):
        serial = 3 * index + j
        old = member["name"]
        new = SURNAMES[serial % len(SURNAMES)] + " " + GIVEN[(serial % len(SURNAMES) * 3 + serial // len(SURNAMES)) % len(GIVEN)]
        for s in p["subjects"]:
            s["name"] = s["name"].replace(old, new)
        for g in p["guarantees"]:
            g["ndgName"] = g["ndgName"].replace(old, new)
        p["notes"] = p["notes"].replace(old, new)
    p["name"] = p["subjects"][0]["name"]
    # The exercise factory uses its small original serial to estimate SAL costs.
    f = p["flow"]
    if f["sal"] and len(p["fidi"]) == 1:
        works = int(p["creditTotal"].replace(".", "")) + 5000
        for base in (0, f["value"]):
            p["notes"] = p["notes"].replace(money(f["works"] + base), money(works + base))
        f["works"] = works


def profiles() -> Iterator[Row]:
    with SOURCE.open(encoding="utf-8-sig", newline="") as stream:
        templates = {int(r["id"]): r for r in csv.DictReader(stream)}
    with SOURCE.with_name("casi-pef-beta.csv").open(encoding="utf-8-sig", newline="") as stream:
        observations = list(csv.DictReader(stream))
    serial = 0
    for split, numbers in SPLITS.items():
        for position, number in enumerate(numbers):
            serial += 1
            base = templates[number]
            for obs in observations:
                if obs["Esercizio"] != f"pef-{number:03}":
                    continue
                phase = obs["Fase letta"]
                row = dict(base, id=str(1000 + serial), stato=obs["Stato letto"],
                           fase="" if phase == "vuota" else phase)
                if number == 3:
                    row["opzioni"] += " dual"
                p = _exercise(row)
                _identity(p, serial)
                p.update(split=split, practice=p["key"], context=obs["Contesto nel registro"],
                         observation=obs["Video"]+"@"+obs["Tempo"], table=obs["Tabella"],
                         extra=position % len(EXTRA))
                p["key"] += "-" + p["state"]
                yield p


def shapes(p: Row) -> Iterator[tuple[int,int,int]]:
    yield from [(1912,1012,100), (2560,1440,100), (2880,1620,100), (1912,1012,90), (1912,1012,110)]
    yield (*EXTRA[p["extra"]], 100)


def views(p: Row) -> Iterator[str]:
    for step in p["availableSteps"]:
        yield f"p{step}"
        if step == 1 and p["typeCode"] == "BMB":
            yield "hover"
        if step == 9:
            yield "note_open"
            yield "instruction"
    if p["split"] == "val" and p["context"] == "C01":
        yield from ("home", "search")


def expected(view: str, fields: list[Row], note: str) -> dict[str, str]:
    if view in ("home", "search", "instruction", "p9"):
        return {}
    values: dict[str, list[str]] = {}
    for item in fields:
        k = item["campo"]
        if k not in FIELDS or (k in CREDIT and item.get("riga") != 1):
            continue
        if k == "tipo" and view not in ("p1","p2","p3","hover"):
            continue
        values.setdefault(k, []).append(item["valore"])
    result = {k: " ".join(v) for k,v in values.items()}
    if view == "note_open":
        if "".join(result.get("note_della_richiesta", "").split()) != "".join(note.split()):
            return {}
        result["note_della_richiesta"] = note
    return result


def missing_fields(step: int | None, fields: list[Row], consap: bool) -> list[str]:
    required = STEPS[step-1]["required_fields"] if step else []
    if step == 6 and not consap:
        required = ["tooltip_descrizione_fido"]
    return sorted(set(required) - {item["campo"] for item in fields})


def check_values(p: Row, values: dict[str, str]) -> None:
    from bper_simulator_truth import practice_truth_record
    truth = practice_truth_record(p)
    # Detail carries the long name. The list alone supplies a three-letter type.
    truth["tipo"] = p["typeCode"]
    for field, value in values.items():
        if "".join(value.split()) != "".join(truth[field].split()):
            raise ValueError(f"{p['key']}: unexpected value for {field}")


def physical_box(box: list[int], scale: float) -> list[int]:
    x,y,right,bottom = box
    return [math.floor(x*scale), math.floor(y*scale), math.ceil(right*scale), math.ceil(bottom*scale)]


def supplementary(p: Row) -> Iterator[tuple[int,int,float]]:
    yield (*random_viewports(p["practice"])[0], 1.0)
    if p["context"] in ("C01","C06","C12"):
        yield (1536,864,1.25)
