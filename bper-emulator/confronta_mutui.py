"""Audit locale del percorso F3. Le miniature reali rimangono nella cache privata, mai nei report."""
import argparse
import csv
import gzip
import hashlib
import json
import os
import re
from pathlib import Path
from functools import lru_cache
import shutil
import subprocess
from typing import Any

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
INDEX = ROOT / "data/recordings-index"
FLOW = ROOT / "data/processo-mutui"
Record = dict[str, Any]
Images = dict[str, np.ndarray]
DIALOGS = {"busy", "exit_dialog", "logout"}
EXTRA = ("editall qnotes qdocs noteform upload producer tasks comms private_search sticky "
         "explorer outlook checklist access_error").split()
PREVIEWS = {"visura": "Visura catastale", "caren": "CaReN", "rata": "Simulazione della rata",
            "generico": "Documento di identità", "identita": "Documento di identità",
            "redditi": "Redditi PF", "stipendio": "Busta paga", "pensione": "Cedolino pensione",
            "energia": "APE", "planimetria": "Planimetria", "estinzione": "Conteggio estintivo",
            "perizia": "Perizia", "domanda": "Domanda di mutuo", "isee": "ISEE",
            "preliminare": "Preliminare", "cessione": "Avviso di cessione", "rogito": "Rogito",
            "lavori": "Preventivo lavori", "fondo": "Domanda Fondo prima casa"}
PREVIEW_CASES = {"stipendio": "002", "pensione": "065", "energia": "059", "estinzione": "006",
                 "cessione": "018", "rogito": "093", "lavori": "003"}
# A title may describe a sequence. Avoid choosing arbitrarily between two different families.
DOCUMENT_TYPES = {
    "identita": r"cie|(?:carta|documento) (?:di |d[’'] ?)?identit[àa]",
    "redditi": r"730|redditi pf|modello unico|dichiarazione dei redditi",
    "stipendio": r"busta paga|buste pag[ah]e?|cedolino (?:stipendio|paga)",
    "pensione": r"cedolin[oi] (?:di |della )?(?:pensione|inps)|obism",
    "energia": r"ape|attestato di prestazione energetica",
    "planimetria": r"planimetri[ae]", "estinzione": r"conteggio estintivo",
    "perizia": r"(?:relazione di |pdf |modale )perizia|perizia (?:tecnica|immobiliare|estimativa)",
    "domanda": r"domanda (?:di )?mutuo", "isee": r"isee", "preliminare": r"preliminare (?:di )?(?:vendita|compravendita)",
    "cessione": r"avviso di cessione", "rogito": r"rogito", "lavori": r"preventivo (?:dei |per i )?lavori",
    "fondo": r"domanda (?:di accesso al )?(?:fondo prima casa|consap)",
}
CASES = dict(reason="008", sal="003", transfer="006", wait="010", archive="008",
             compile="009", person="003")


def read(path: Path) -> list[Record]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def write(path: Path, rows: list[Record]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)


def seconds(stamp: str) -> float:
    hours, minutes, value = stamp.split(":")
    return 3600 * int(hours) + 60 * int(minutes) + float(value)


def scan(video: Record, events: list[Record], cache: Path) -> None:
    name = video["video"]
    path = ROOT / "data/recordings" / video["file"]
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != video["sha256"]:
            raise ValueError(f"{name}: file diverso dal video indicizzato o puntatore LFS")
    with gzip.open(INDEX / "fotogrammi" / (name + ".csv.gz"), "rt") as source:
        for index, row in enumerate(csv.DictReader(source)):
            if int(row["frame"]) != index:
                raise ValueError(f"{name}: salto nell'indice")
    if index + 1 != int(video["fotogrammi"]) or index != int(events[-1]["ultimo_frame"]):
        raise ValueError(f"{name}: indice incompleto")
    # V12 has a 16 Hz index but a native constant 30 Hz stream. Consume every original frame.
    command = ["ffmpeg", "-v", "error", "-xerror", "-threads", "2", "-i", str(path),
               "-filter_threads", "1", "-vf", "scale=160:90:flags=fast_bilinear",
               "-fps_mode", "passthrough", "-pix_fmt", "rgb24", "-f", "rawvideo", "-"]
    screens, stats = [], []
    count = indexed = 0
    with subprocess.Popen(command, stdout=subprocess.PIPE) as proc:
        for event in events:
            if int(event["primo_frame"]) != indexed:
                raise ValueError(f"{name}: intervalli non contigui")
            indexed = int(event["ultimo_frame"]) + 1
            end = round(seconds(event["fine_esclusa"]) * 30) if name == "V12" else indexed
            size = end - count
            frames = np.frombuffer(proc.stdout.read(160 * 90 * 3 * size), np.uint8).reshape(size, 90, 160, 3)
            reference = frames[size // 2]
            screens.append(reference.copy())
            delta = np.mean(np.abs(frames.astype("i2") - reference), axis=(1, 2, 3))
            stats.append([count + size // 2, delta.mean(), delta.max(), count + delta.argmax()])
            count = end
        if proc.stdout.read(1) or proc.wait():
            raise ValueError(f"{name}: decodifica non allineata")
    np.savez(cache, screens=np.stack(screens), stats=np.array(stats))


def capture(directory: Path, nodes: dict[str, Record], port: int) -> None:
    from playwright.sync_api import sync_playwright
    directory.mkdir(exist_ok=True, parents=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROME_PATH") or None)
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        for key in [*nodes, *EXTRA]:
            page.goto(f"http://127.0.0.1:{port}/?percorso={key}&caso=mutui-{CASES.get(key,'001')}&fermo=1&loading=off")
            page.wait_for_selector(f'#frame[data-node="{key}"]', state="attached")
            page.evaluate("document.fonts.ready")
            if key == "private":
                page.frame_locator("#mut-sheet").locator("body[data-ready]").wait_for(state="attached")
            page.screenshot(path=directory / (key + ".png"))
        for variant, name in PREVIEWS.items():
            case = PREVIEW_CASES.get(variant, "001")
            page.goto(f"http://127.0.0.1:{port}/?percorso=documents&caso=mutui-{case}&fermo=1&loading=off")
            page.get_by_role("button", name="Visualizza " + name).first.click()
            page.wait_for_selector(".pv-sheet")
            page.evaluate("document.fonts.ready")
            page.screenshot(path=directory / f"viewer-{variant}.png")
        page.goto(f"http://127.0.0.1:{port}/?percorso=p4&modal=1&loading=off")
        page.wait_for_selector(".pm-dialog")
        page.screenshot(path=directory / "busy.png")
        page.locator(".pm-buttons button").last.click()
        page.click('[data-action="exit"]')
        page.wait_for_selector(".pd-alert")
        page.screenshot(path=directory / "exit_dialog.png")
        page.click('[data-alert="confirm"]')
        page.wait_for_selector(".pd-logout")
        page.screenshot(path=directory / "logout.png")
        browser.close()


def document(title: str) -> str:
    text = title.lower()
    for part, kind in [("visura", "visura"), ("caren", "caren"), ("rata/reddito", "rata"),
                       ("simulatore rata", "rata"), ("preventivo mutuionline", "preventivo")]:
        if part in text:
            return kind
    matches = [kind for kind, pattern in DOCUMENT_TYPES.items() if re.search(r"\b(?:" + pattern + r")\b", text)]
    return matches[0] if len(matches) == 1 else "generico"


def route(app: str, title: str) -> str:
    # A proposed analogue, not evidence that the controls or the interaction are identical.
    text = title.lower()
    def first(pairs: list[tuple[str, str]], default: str) -> str:
        return next((key for fragment, key in pairs if fragment in text), default)

    if "esplora file" in text:
        return "explorer"
    if app.startswith("Q-Task"):
        return first([("produttore", "producer"), ("popupdocument", "upload"),
                      ("imbarco", "upload"), ("inserisci documento", "upload"), ("tab documenti", "qdocs"),
                      ("inserisci nota", "noteform"), ("popupnota", "noteform"), ("popupnote", "noteform"),
                      ("popupinseriscinota", "noteform"), ("tab note", "qnotes"), ("workflow", "check"),
                      ("view report", "matrix"), ("matrice", "matrix"), ("report", "reports"), ("persona.", "person"), ("inserimento persona", "person"),
                      ("persone", "people"), ("popupimmobile", "property"), ("inserimento immobile", "property"),
                      ("comunicazioni", "comms"), ("attività", "tasks"), ("popupdat", "editall"),
                      ("popup dati", "editall"), ("note checklist", "notes"), ("dati aggiuntiv", "data"),
                      ("loading", ""),
                      ("risultati", "qlist"), ("elenco incarichi", "qlist"),
                      ("ricerca", "qsearch")], "qcase")
    if app.startswith("PEF"):
        if text == "pagina logout pef":
            return "logout"
        return first([("pdcgpc0002a", "busy"), ("avviso errore pef 2.0", "access_error"),
                      ("avvertenza", "exit_dialog"), ("pdcgpc0012a", "exit_dialog"),
                      ("logout", ""), ("chiusura", ""), ("avviso", ""),
                      ("checklist finanziaria", "documents"), ("verifiche/perizie", "viewer"),
                      ("caricamento", "loading"), ("calcolatrice", "calc"),
                      ("elenco pratiche", "p1"), ("ricerca pratica", "search"), ("visura", "viewer"),
                      ("<n_doc>", "viewer"), ("caren", "viewer"), ("pdf", "viewer"), ("viewer", "viewer"), ("anteprima", "viewer"), ("dettaglio allegato", "viewer"),
                      ("document", "documents"), ("segnalazioni", "alerts"), ("delibere", "resolutions"),
                      ("nota della richiesta", "note_open"), ("note da richiesta", "note_open"), ("note a istruttoria", "instruction"),
                      ("fidi", "p5"), ("soggetti", "p4"), ("loading", "loading")], "")
    if app.startswith("Nuova PEF"):
        return first([("errore", ""), ("chiusura", ""), ("logout", ""), ("legacy", ""), ("input", ""),
                      ("listini", "tariffs"), ("pdf", "viewer"), ("viewer", "viewer"), ("document", "documents"),
                      ("tooltip abb", "reason"), ("menu azioni","menu"), ("caricamento","loading"),
                      ("elenco", "p1"), ("ricerca", "search"), ("cruscotto", "home"), ("(home)", "home")], "")
    if app.startswith("PriceLab"):
        return first([("ricerca", "offers"), ("pdf", "print")], "price")
    if app.startswith("OneDrive"):
        return first([("pdf", "tariffs"), ("viewer", "tariffs")], "files")
    if app.startswith("Visualizzatore"):
        return first([("proposta", "print"), ("manuale", "handbook")], "pdf")
    if "Excel" in app:
        return "checklist" if "check" in text else "sheet"
    if app.startswith("Agenzia"):
        return "result" if "risultato" in text else "iva"
    if app.startswith("Browser"):
        return first([("bing", "bing"), ("google", "google")], "")
    return next((key for term, key in [("Outlook","outlook"), ("Note Windows","sticky"),
                 ("BSpace","portal"), ("Esplora File","explorer"), ("Calcolatrice","calc"),
                 ("Esplora file","explorer")] if term in app), "")


def references(occurrences: list[Record]) -> str:
    links = []
    for occ in occurrences:
        stamps = occ.get("timestamps") or [occ.get("start_ts", "")]
        for stamp in stamps:
            if stamp:
                links.append(occ["video_id"] + "@" + stamp)
    return " | ".join(links)


def catalogue(data: Record, directory: Path) -> list[Record]:
    rows = []
    for app in data["applicativi"]:
        name = app["applicativo"]
        for page in app["schermate_e_struttura"]:
            title = page["schermata"]
            rows.append(dict(tipo="schermata", app=name, voce=title, proposta=route(name, title),
                             riferimenti=references(page["occorrenze"])))
        for edge in app["transizioni_navigazione"]:
            label = " → ".join([edge["da"], edge["azione"], edge["verso"]])
            rows.append(dict(tipo="passaggio", app=name, voce=label, proposta="",
                             riferimenti=references(edge["occorrenze"])))
    for field in data["dati_da_ricopiare_e_verificare"]:
        rows.append(dict(tipo="campo", app=field["app_destinazione"], voce=field["campo_destinazione"],
                         proposta="", riferimenti=references(field["occorrenze"])))
    for rule in data["condizioni_alternative_casi_limite"]:
        rows.append(dict(tipo="condizione", app=" / ".join(rule["applicativi"]), voce=rule["titolo"],
                         proposta="", riferimenti=references(rule["occorrenze"])))
    write(directory / "funzioni.csv", rows)
    return rows


def thumbnails(directory: Path | None) -> Images:
    if not directory:
        return {}
    result = {}
    for path in directory.glob("*.png"):
        with Image.open(path) as image:
            result[path.stem] = np.asarray(image.convert("RGB").resize((96, 60)), dtype="i2")
    return result


@lru_cache(maxsize=1)
def corrections() -> dict[str, Record]:
    return json.loads((FLOW / "grafo.json").read_text(encoding="utf-8"))["execution"]["exceptions"]


def analogue(event: Record, available: set[str]) -> tuple[str, str]:
    app = event["bucket_verificato"]
    proposed = route(app, event["schermata_verificata"])
    candidates = event["candidati"].split(" | ") if event["candidati"] else []
    # Select by the evidence, independent of both images and of any improvement in the score.
    key = proposed if proposed in available else ""
    method = "titolo" if key else "senza analogo"
    if not key and len(candidates) == 1 and candidates[0] in available and event["applicativo"] == app:
        key, method = candidates[0], "candidato unico"
    if app in ("Teams / Desktop / OS", "Da identificare") or (not proposed and any(
            x in event["schermata_verificata"].lower() for x in ("logout", "avvertenza", "chiusura pratica"))):
        key, method = "", "senza analogo"
    correction = corrections().get(event["video"] + "@" + event["inizio"])
    if correction:
        key = correction["node"] if correction["node"] in available else ""
        method = "rilettura video" if key else "senza analogo"
    return key, method


def compare(event: Record, frame: np.ndarray, stats: np.ndarray, before: Images, after: Images) -> Record:
    app = event["bucket_verificato"]
    key, method = analogue(event, set(after))
    # Teams shares include black margins or a participant strip. Approximate working rectangle.
    bright = (frame.mean(axis=2) > 45).mean(axis=0)
    cols = np.flatnonzero(bright > .48)
    left, right = (int(cols[0]), int(cols[-1])+1) if len(cols)>75 else (0,160)
    if event["video"] != "V12":
        right = min(right, 140)
    crop = frame[7:87, left:right]
    ref = np.asarray(Image.fromarray(crop).resize((96,60)), dtype="i2")
    def score(pages: Images, key: str) -> float | str:
        return round(float(np.abs(ref-pages[key]).mean()), 2) if key in pages else ""
    variant = document(event["schermata_verificata"]) if key == "viewer" else ""
    capture_key = f"viewer-{variant}" if variant in PREVIEWS else key
    return dict(video=event["video"], inizio=event["inizio"], fine=event["fine_esclusa"],
                fotogramma_nativo=int(stats[0]), variabilita=round(stats[1],2), picco=round(stats[2],2),
                app=app, titolo=event["schermata_verificata"], passaggio=event.get("passaggio", ""),
                criterio=method, stato=event["stato_verifica"], candidati=event["candidati"],
                vista_proposta=key, modello=variant, cattura=capture_key,
                mae_prima=score(before,key), mae_dopo=score(after,capture_key))


def annotate(timeline: list[Record], transitions: list[Record]) -> None:
    by_time = {(r["video"], r["inizio"]): r for r in timeline}
    for transition in transitions:
        key = transition["video"], transition["tempo"]
        if key not in by_time:
            raise ValueError(f"{key}: passaggio senza intervallo")
        by_time[key]["passaggio"] = transition["da"] + " → " + transition["a"]


def report(out: Path, rows: list[Record], functions: list[Record], videos: list[Record], before: Path | None) -> None:
    if before:
        (out / "prima").mkdir(exist_ok=True)
        for key in {r["vista_proposta"] for r in rows if r["mae_prima"] != ""}:
            source = before / (key + ".png")
            target = out / "prima" / source.name
            if source.resolve() != target.resolve():
                shutil.copyfile(source, target)
    data = dict(rows=rows, functions=functions, videos={v["video"]: v["file"] for v in videos})
    template = Path(__file__).with_name("confronto.html").read_text(encoding="utf-8")
    payload = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
    (out / "indice.html").write_text(template.replace("/*DATA*/null", payload), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--cache", type=Path, required=True, help="Cache locale riservata dei fotogrammi")
    parser.add_argument("--prima", type=Path, help="Catture a parità di viewport della versione precedente")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--riusa", action="store_true", help="Riusa immagini e scansione già prodotte")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    args.cache.mkdir(parents=True, exist_ok=True)
    timeline = read(FLOW / "cronologia.csv")
    annotate(timeline, read(INDEX / "passaggi.csv"))
    videos = read(INDEX / "video.csv")
    graph = json.loads((FLOW / "grafo.json").read_text(encoding="utf-8"))
    functions = catalogue(json.loads((INDEX / "catalogo-unificato.json").read_text(encoding="utf-8")), args.out)
    if not args.riusa:
        capture(args.out / "viste", graph["nodes"], args.port)
    before, after = thumbnails(args.prima), thumbnails(args.out / "viste")
    missing = (set(graph["nodes"]) | set(EXTRA) | DIALOGS | {f"viewer-{k}" for k in PREVIEWS}) - set(after)
    if missing:
        raise ValueError(f"Catture mancanti: {sorted(missing)}")
    rows = []
    for video in videos:
        key = video["video"]
        events = [t for t in timeline if t["video"] == key]
        cache = args.cache / (key + ".npz")
        if not args.riusa:
            scan(video, events, cache)
        with np.load(cache) as data:
            for event, frame, stats in zip(events, data["screens"], data["stats"], strict=True):
                rows.append(compare(event, frame, stats, before, after))
    write(args.out / "confronti.csv", rows)
    report(args.out, rows, functions, videos, args.prima)
    print(f"{len(rows)} intervalli, {sum(bool(r['vista_proposta']) for r in rows)} con analogo proposto")


if __name__ == "__main__":
    main()
