"""Derive the process navigator and CSV from the single desktop manifest."""
import csv
from collections import Counter
import json
from pathlib import Path
import sys
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "bper-emulator"))
from mutui import workflow  # noqa: E402

DATA = ROOT / "data"
INDEX = DATA / "processo-mutui"
LOT = DATA / "desktop-multiapp"


Record = dict[str, Any]


def dump(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))


def write_rows(path: Path, rows: list[Record]) -> None:
    path.write_text("".join(dump(row)+"\n" for row in rows), encoding="utf-8", newline="\n")


def records(directory: Path) -> list[Record]:
    return [json.loads(line) for line in (directory / "manifest.jsonl").read_text(encoding="utf-8").splitlines()]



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

    from pef_exercises import exercises

    graph = workflow(capture_only=True)
    graph["exercises"] = exercises()
    rows = [dict(r, file="../desktop-multiapp/"+r["file"]) for r in records(LOT)]
    write_transfers(workflow(operational=True))
    write_recordings_index()
    columns = ("id vista uso ammesso_trainer file split nel_processo ruolo applicativo_esatto pagina step_grafo stato_vista "
               "pratica_emulatore tipologia tipo stato fase stato_qtask scatto_atteso classe_head container "
               "window_state dimensione viewport_box foreground_box riferimenti sha256").split()
    with (INDEX/"schermate.csv").open("w",encoding="utf-8-sig",newline="") as stream:
        writer=csv.DictWriter(stream,fieldnames=columns,lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({k:dump(row[k]) if isinstance(row.get(k),list) else row.get(k) for k in columns})
    template=Path(__file__).with_name("mutui-index.html").read_text(encoding="utf-8")
    bundle=dict(graph=graph,events=write_timeline(graph),rules=catalog(graph),rows=[{k:r.get(k) for k in [*columns,"titolo","percorso","fonte_forma","campi_dom"]} for r in rows])
    (INDEX/"indice.html").write_text(template.replace("/*COUNT*/", f"{len(rows):,}".replace(",",".")).replace("/*DATA*/",dump(bundle).replace("<",r"\u003c")),encoding="utf-8",newline="\n")
    write_register(INDEX/"registro.html")
    for field in ("split","ruolo","classe_head","applicativo_esatto","stato_vista","window_state"):
        print(field, Counter(r[field] for r in rows))


if __name__ == "__main__":
    main()
