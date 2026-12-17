"""Verify the synthetic PNG lot, emit trainer targets and a browsable, local cross-lot index.

Run with python -m tools.index_mutui from the repository. The robustness lot never enters examples.jsonl.
"""
import csv
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys
from typing import Any

from PIL import Image

from tools.screen_head_corpus import CLASSES, EXTRANEOUS, OTHER_PEF, STEP_PAGE, _row

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "bper-emulator"))
from mutui import workflow  # noqa: E402

DATA = ROOT / "data"
INDEX = DATA / "processo-mutui"
LOT = DATA / "mutui-desktop"
OLD = DATA / "desktop-multiapp"


Record = dict[str, Any]


def dump(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))


def write_rows(path: Path, rows: list[Record]) -> None:
    path.write_text("".join(dump(row)+"\n" for row in rows), encoding="utf-8", newline="\n")


def records(directory: Path) -> list[Record]:
    return [json.loads(line) for line in (directory / "manifest.jsonl").read_text(encoding="utf-8").splitlines()]


def legacy(row: Record) -> Record:
    pef = row["applicativo"] == "pef"
    vista = row.get("vista")
    sub = row.get("sottopagina")
    screen = vista.replace("s", "p") if (pef and vista) else ("search" if sub == "ricerca" else None)
    capture = bool(row.get("scatto_pef_atteso", pef and vista is not None))
    pef3 = screen in ("p1", "search") or sub == "home"
    return dict(row, id="rob"+Path(row["file"]).stem, step_grafo=screen,
                nel_processo=pef, ruolo="operativo" if pef else "esterno", stato=None, stato_qtask=None,
                stato_vista="storica", split="robustezza", scatto_atteso=capture, riferimenti=[],
                applicativo_esatto=("PEF 3.0" if pef3 else "PEF 2.0") if pef else row["applicativo"])


def target(row: Record, graph: Record, cases: dict[str, Record]) -> Record:
    n = graph["nodes"][row["step_grafo"]]
    p = cases[row["caso_generatore"]]
    expected = STEP_PAGE[n["screen"]] if n["screen"] else (
        OTHER_PEF if n["app"].startswith("PEF") or n["app"] == "Gestione documentale" else EXTRANEOUS)
    external = n["role"] == "esterno"
    if (row["applicativo_esatto"] != n["app"] or row["classe_head"] != expected or row["split"] != p["flow"]["split"]
            or row["scatto_atteso"] != bool(n["screen"]) or row["nel_processo"] == external
            or row["archi_uscenti"] != [e["id"] for e in graph["edges"] if e["src"] == row["step_grafo"]]
            or row["titolo"] != n["title"] or row["stato"] != (None if external else p["state"]) or row["riferimenti"] != n["sources"]
            or row["pratica_emulatore"] != (None if external else p["key"])
            or row["stato_qtask"] != (None if external else graph["nodes"][p["flow"]["status"]]["title"])
            or row["fase"] != (None if external else p["phase"] or None)):
        raise ValueError(f"{row['id']}: label differs from graph or practice")
    w, h = row["dimensione"]
    x, y, right, bottom = row["window_box"]
    for field in ("viewport_box", "foreground_box"):
        l, t, r, b = row[field]
        if not (0 <= x <= l < r <= right <= w and 0 <= y <= t < b <= bottom <= h):
            raise ValueError(f"{row['id']}: invalid {field}")
    ref = row["viewport_box"] == [4, 28, 1916, 1040] and [w, h] == [1920, 1080]
    # The current trainer uses 'practice' to decide whether to measure PEF box overlap.
    return _row(row["split"], expected, "native_desktop", id=row["id"], content=row["file"],
                sha256=row["sha256"], practice=None if expected == EXTRANEOUS else p["key"],
                group=p["key"], page=n["screen"] or row["step_grafo"], reference=ref, monitor=[w,h],
                window_state=row["window_state"], window_box=row["window_box"], viewport_box=row["viewport_box"],
                theme=row["tema"])


def verify(rows: list[Record], source: Path, seen: set[str]) -> None:
    names = {path.relative_to(source).as_posix() for path in (source/"immagini").glob("*.png")}
    if len(names) != len(rows) or names != {r["file"] for r in rows}:
        raise ValueError(f"{source}: duplicate or missing files")
    for row in rows:
        path = source/row["file"]
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest in seen or digest != row["sha256"]:
            raise ValueError(f"{path}: duplicate or unexpected hash")
        seen.add(digest)
        with Image.open(path) as image:
            if list(image.size) != row["dimensione"] or image.format != "PNG":
                raise ValueError(f"{path}: invalid native size")
            image.verify()


# A video classifier label often spans multiple views. Preserve alternatives and unknown periods.
CANDIDATES = {
    "call": "", "os": "", "load": "", "browser": "", "unknown": "",
    "qlist": "qsearch qlist qcase people contacts check compile wait archive",
    "qdata": "data loan fund sal transfer insurance", "qnote": "notes", "qim": "property",
    "qsub": "person", "qreport": "reports", "qmatrix": "matrix", "bspace": "portal",
    "search": "search", "loading": "loading", "list": "p1 p2 p3 reason menu",
    "subjects": "p4", "pef": "p4 alerts p5 p9 instruction resolutions", "note": "p9 note_open",
    "fidi": "p5 p6 p7 p8", "doc": "documents", "wait": "viewer", "pdf": "viewer",
    "desk": "offers price", "offer": "print", "drive": "files", "file": "pdf",
    "manual": "handbook", "rate": "tariffs", "xl": "sheet", "calc": "calc",
    "web": "bing google", "vat": "iva result",
}


def source_table(name: str) -> list[dict[str, str]]:
    with (DATA / "recordings-index" / f"{name}.csv").open(encoding="utf-8-sig") as file:
        return list(csv.DictReader(file))


def timeline(graph: Record) -> list[Record]:
    result = []
    for r in source_table("intervalli"):
        nodes = CANDIDATES[r["classe"]].split()
        if any(node not in graph["nodes"] for node in nodes):
            raise ValueError(f"{r['id']}: unknown node")
        result.append(dict(video=r["video"], inizio=r["inizio"], fine_esclusa=r["fine_esclusa"],
                           applicativo=r["applicativo"], vista=r["vista"], classe=r["classe"],
                           candidati=nodes, primo_frame=int(r["primo_frame"]), ultimo_frame=int(r["ultimo_frame"]),
                           pratica=r.get("pratica", ""), bucket_verificato=r.get("bucket_verificato", ""),
                           schermata_verificata=r.get("schermata_verificata", ""),
                           stato_verifica=r.get("stato_verifica", "")))
    return result


def write_timeline(graph: Record) -> list[Record]:
    events = timeline(graph)
    with (INDEX/"cronologia.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=["file", *events[0]], lineterminator="\n")
        writer.writeheader()
        for row in events:
            writer.writerow(dict(row, file=graph["videos"][row["video"]], candidati=" | ".join(row["candidati"])))
    return events


def catalog(graph: Record) -> dict[str, Record]:
    rules = {}
    for r in source_table("campi"):
        rules[r["sezione"]] = dict(app=r["applicativo"], use=r["uso"], rule=r["condizione"],
                                    sources=r["riscontri_sezione"].split(" | ") if r["riscontri_sezione"] else [])
    if set(graph["fields"]) != set(rules):
        raise ValueError("Missing or orphaned field sections")
    return rules



def write_transfers(graph: Record) -> None:
    with (INDEX/"riscontro-campi.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["chiave", "campo", "sezione", "nodi_fonte", "nodi_destinazione", "controllo_proposto",
                         "tempi_sezione", "natura", "requisito", "applicabilita"])
        for r in source_table("campi"):
            rule = graph["reconciliation"][r["chiave"]]
            writer.writerow([r["chiave"], r["campo"], r["sezione"], " | ".join(rule["source"]),
                             " | ".join(rule["target"]), rule["control"], r["riscontri_sezione"],
                             "percorso di verifica proposto", rule["requirement"], rule["when"]])


def write_recordings_index() -> None:
    tables = {"video":"video", "riscontri":"riscontri", "pratiche":"pratiche", "stati":"stati_pef",
              "campi":"campi", "intervalli":"intervalli", "ocr":"marcatori_ocr", "app":"applicativi",
              "riletture":"riletture"}
    db = {key:source_table(name) for key, name in tables.items()}
    template = Path(__file__).with_name("recordings-index.html").read_text(encoding="utf-8")
    page = template.replace("/*DATA*/", dump(db).replace("<", r"\u003c"))
    (DATA/"recordings-index"/"indice.html").write_text(page, encoding="utf-8", newline="\n")


def main() -> None:
    from tools.registro_data_entry import write_register

    graph = workflow(capture_only=True)
    cases = {p["key"]:p for p in graph["cases"]}
    old, new = records(OLD), records(LOT)
    seen = set()
    verify(old, OLD, seen)
    verify(new, LOT, seen)
    examples = [target(r, graph, cases) for r in new]
    if len(new) != 800 or len(set(r["id"] for r in new)) != len(new):
        raise ValueError("Incomplete lot")
    missing = set(graph["nodes"]) - {r["step_grafo"] for r in new}
    if missing:
        raise ValueError(f"Uncovered nodes: {missing}")
    for split in {p["flow"]["split"] for p in cases.values()}:
        if {r["label"] for r in examples if r["split"] == split} != set(CLASSES):
            raise ValueError(f"{split}: missing training classes")
    write_rows(LOT/"examples.jsonl", examples)
    rows = []
    for source, items in [(OLD, [legacy(r) for r in old]), (LOT, new)]:
        for record in items:
            r = {k:v for k,v in record.items() if k != "prompt"}
            r.update(lotto=source.name, file="../"+source.name+"/"+record["file"])
            rows.append(r)
    write_rows(INDEX/"manifest.jsonl", rows)
    write_transfers(workflow(operational=True))
    write_recordings_index()
    columns = ("id lotto file split nel_processo ruolo applicativo_esatto pagina step_grafo stato_vista "
               "pratica_emulatore tipologia tipo stato fase stato_qtask scatto_atteso classe_head container "
               "window_state dimensione viewport_box foreground_box riferimenti sha256").split()
    with (INDEX/"schermate.csv").open("w",encoding="utf-8-sig",newline="") as stream:
        writer=csv.DictWriter(stream,fieldnames=columns,lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({k:dump(row[k]) if isinstance(row.get(k),list) else row.get(k) for k in columns})
    template=Path(__file__).with_name("mutui-index.html").read_text(encoding="utf-8")
    bundle=dict(graph=graph,events=write_timeline(graph),rules=catalog(graph),rows=[{k:r.get(k) for k in [*columns,"titolo","percorso","fonte_forma","campi_dom"]} for r in rows])
    (INDEX/"indice.html").write_text(template.replace("/*DATA*/",dump(bundle).replace("<",r"\u003c")),encoding="utf-8",newline="\n")
    write_register(INDEX/"registro.html")
    for field in ("split","ruolo","classe_head","applicativo_esatto","stato_vista","window_state"):
        print(field, Counter(r[field] for r in new))


if __name__ == "__main__":
    main()
