"""Publish one inventory, trainer projection, quality report and gallery for desktop-multiapp."""
import argparse
from collections import Counter, defaultdict
import csv
from hashlib import sha256
import json
from pathlib import Path
import shutil
import sys

from PIL import Image

from tools.desktop_audit import review
from tools.index_mutui import ROOT, LOT, INDEX, dump, write_rows, main as write_navigator
from tools.screen_head_corpus import CLASSES, EXTRANEOUS, OTHER_PEF, STEP_PAGE, SPLITS, _row

sys.path.insert(0, str(ROOT / "bper-emulator/desktop"))
from plan import CUSTOM, GRAPH_DATA, PARENT, SCREENS, dossiers, eligible, plan
from desktop_cases import case
from bper_synthetic_db import synthetic_practices
from bper_profiles import load_profiles

CASES = {p["key"]:p for p in dossiers()}
STEPS = json.loads((ROOT / "src/edge-agent/assets/workflow.json").read_text(encoding="utf-8"))["applications"][0]["steps"]
APPS = dict(offers="DeskWorkflow", filtered="DeskWorkflow", price="PriceLab", rate="PriceLab",
            instalments="PriceLab", print="PriceLab", nextpdf="PriceLab", price_wait="PriceLab", transition="PEF 3.0")
BASE = "872da74c2f77ebeea4c893a388fe65424578065f"


def load(path):
    with path.open(encoding="utf-8") as file:
        return [json.loads(line) for line in file]


def table(path, columns, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as out:
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(columns.split())
        writer.writerows(rows)


def examples(rows):
    for r in rows:
        if not r["ammesso_trainer"]:
            continue
        if (r["provenienza"] != "emulatore_mutui_desktop" or r["split"] not in SPLITS
                or r["uso"] != ("test" if r["split"] == "controllo" else r["split"])):
            raise ValueError(f"{r['id']}: uso non ammesso")
        label = r["classe_head"]
        # The placeholder is only for the trainer's scene adapter. A bare desktop has no detection box.
        monitor = [0, 0, *r["dimensione"]]
        yield _row(r["split"], label, "native_desktop", corpus="desktop-multiapp", id=r["id"], content=r["file"],
                   sha256=r["sha256"], practice=None if label == EXTRANEOUS else r["pratica_emulatore"],
                   group=r["caso_generatore"], page=r["step"] or r["vista"], reference=r["variante"] == "reference",
                   monitor=r["dimensione"], window_state=r["window_state"], window_box=r["window_box"] or monitor,
                   viewport_box=r["viewport_box"] or monitor, theme=r["tema"], occlusions=r["occlusioni"])


def identity_keys(p):
    yield "key", p["key"]
    yield "number", p["number"]
    for s in p["subjects"]:
        if s["ndg"] != "99800000":  # institutional guarantee
            yield "name", s["name"].upper().strip()
            yield "ndg", s["ndg"]


def identities():
    exercises = {p["key"] for p in load(INDEX/"casi.jsonl")}
    if exercises.intersection(CASES):
        raise ValueError("Chiave del piano in conflitto con il catalogo degli esercizi")
    legacy = synthetic_practices() + [case(i) for i in range(48)]
    for src in sorted((ROOT / "bper-emulator/profiles").glob("*.json")):
        legacy.extend(load_profiles(src, archive=None))
    known = {value for p in legacy for value in identity_keys(p)}
    for p in CASES.values():
        for value in identity_keys(p):
            if value in known:
                raise ValueError(f"{p['key']}: collisione {value[0]}")
            known.add(value)
    return len(legacy)


def inside(box, target):
    return target[0] <= box[0] < box[2] <= target[2] and target[1] <= box[1] < box[3] <= target[3]


def clip(box, target):
    b = [max(box[0], target[0]), max(box[1], target[1]), min(box[2], target[2]), min(box[3], target[3])]
    return b if b[0] < b[2] and b[1] < b[3] else None


def required(r):
    if not r["step"]:
        return []
    if r["step"] == 6 and not CASES[r["caso_generatore"]]["flow"]["consap"]:
        return ["tooltip_descrizione_fido"]
    return STEPS[r["step"]-1]["required_fields"]


def node(key):
    if key in CUSTOM:
        return ("estensione." if key == "word_case" else "esterno.") + key
    return PARENT.get(key,key)


def annotate(r):
    for ent in [r, *r["altre_finestre"]]:
        k = ent["vista"]
        ent["step_grafo"] = node(k)
        if k == "private_search":
            ent["ruolo"] = "successivo"
        # Separate the moment when a UI is seen from a reconstructed action within it.
        if k in ("note_saved","uploaded","handoff","work_modal","instruction"):
            ent["riferimenti"] = {
                "note_saved":["V01@00:42:19"],
                "uploaded":["V01@00:43:02","V07@00:48:12"],
                "handoff":["V01@00:43:41.250","V01@00:43:47.125"],
                "work_modal":["V08@00:13:11"],
                "instruction":["V05@00:21:05"],
            }[k]
            ent["fonte_forma"] = "contesto" if k in ("note_saved","uploaded","handoff") else "pagina"
        if k in ("credit_wait","price_wait","q_wait","management","file_open","file_save"):
            ent["fonte_forma"]="contesto"
        if k == "management":
            ent["righe_elenco"] = None
        ent["applicativo_esatto"] = APPS.get(k, ent["applicativo_esatto"])
        ent["tipologia_gruppo"] = CASES[ent["caso_generatore"]]["scenario"]
        ent["piattaforma"] = "AS/400" if ent["applicativo_esatto"] in ("FICS","AS/400") else None
        ent["formato"] = "PDF" if k in ("pdf","manual","viewer","print","nextpdf","tariffs","handbook") else None
        ent["estensione"] = ent["ruolo"] == "successivo" or k == "word_case"
        ent["riscontro"] = ("simulazione" if ent["fonte_forma"] == "simulazione" else
            "contesto" if ent["fonte_forma"] == "contesto" else
            "pagina_video" if any(s.startswith("V") for s in ent["riferimenti"]) else "documentazione")
        if ent["applicativo_esatto"] != "PEF 3.0" or k in ("search","home","loading","empty"):
            ent["righe_elenco"] = None
        if ent["applicativo_esatto"] != "PEF 2.0":
            ent["pannello"] = None
        # The browser rounds line rectangles outwards. Drop even a one-pixel overshoot.
        vp = ent["viewport_box"]
        ent["campi_leggibili"] = [f for f in ent["campi_leggibili"] if inside(f["box"],vp)]
        if k in ("p9","note_open"):
            shown = "".join(f["valore"] for f in ent["campi_leggibili"] if f["campo"]=="note_della_richiesta")
            full = CASES[ent["caso_generatore"]]["notes"]
            ent["nota_integrale"] = "".join(shown.split()) == "".join(full.split())
            ent["nota_espansa"] = k == "note_open"
        if k in ("person","property","sticky","calc","othercalc") and r["variante"] in ("free","maximized"):
            ent["dialoghi"] = []
        for overlay in ent["dialoghi"]:
            if not overlay["tipo"]:
                overlay["tipo"]="conferma"
            overlay["visibile"] = clip(overlay["box"],vp)
        ent["foreground_box"] = next((o["visibile"] for o in reversed(ent["dialoghi"]) if o["visibile"]),None)
        ent["campi_richiesti"] = required(ent)
        ent["campi_assenti"] = sorted(set(required(ent)) - {f["campo"] for f in ent["campi_leggibili"]})

    if r["motivo_no"]=="fuori_catalogo":
        r["motivo_no"] = {
            "home":"navigazione", "search":"ricerca", "many":"più_pratiche",
            "empty":"nessun_risultato", "access_error":"errore_accesso","work_modal":"blocco_pratica",
            "logout":"uscita","warning":"conferma_uscita","check_error":"requisiti_incompleti",
            "docs_missing":"allegato_assente","file_save":"dialogo_file","file_open":"dialogo_file",
        }.get(r["vista"],"fuori_catalogo")
    r["stato_vista"] = ("nota_espansa" if r["vista"]=="note_open" else "nota_compatta" if r["vista"]=="p9" else
                        "tooltip_tipo" if r.get("tooltip_tipo") else
                        "tooltip" if r["step"] in (3,6,7,8) else "caricamento" if r["vista"] in
                        ("loading","transition","price_wait","q_wait","credit_wait") else
                        "sovrapposizione" if r["dialoghi"] else "pronta")
    return r


def fingerprint(rows):
    # The seals cover the image bytes, membership, use and synthetic case assignment.
    lines = ("|".join([r["id"],r["split"],r["uso"],r["caso_generatore"] or "",r["sha256"]])+"\n" for r in rows)
    return sha256("".join(sorted(lines)).encode()).hexdigest()


def audit_release(all_rows, folder, stage=None, *, additions=False):
    rows = [r for r in all_rows if r["ammesso_trainer"]]
    reserved = [r for r in all_rows if not r["ammesso_trainer"]]
    if fingerprint(reserved) != "2ed0b8b8bc65a6262ea611b54ba6e7890d9cccbfc8f3fc705ddb86198cefc6d0":
        raise ValueError("Immagini riservate, gruppi o destinazioni modificati")
    if fingerprint(r for r in rows if r["split"]=="controllo") != "add25c86d024898db1309f3c156cbfed5bda9e65a4c342b4ff9c913f6303c239":
        raise ValueError("Test interno modificato")
    owners = {}
    ids = {r["id"] for r in all_rows}
    if len(ids) != len(all_rows):
        raise ValueError("ID non univoci")
    for r in all_rows:
        if (r["file"] != f"immagini/{r['id']}.png" or "lotto" in r or
                (r.get("analogo") and r["analogo"] not in ids)):
            raise ValueError(f"{r['id']}: riferimento non canonico")
        for key in [r["pratica_emulatore"],r["caso_generatore"],*r["pratiche_visibili"]]:
            if key and owners.setdefault(key, r["split"]) != r["split"]:
                raise ValueError(f"{key}: pratica presente in più split")
    hashes = {r["sha256"] for r in reserved}
    pixels = {r["qualita"]["pixel_sha256"] for r in reserved}
    if len(hashes) != len(reserved) or len(pixels) != len(reserved):
        raise ValueError("Duplicati nelle immagini riservate")
    jobs = {j["id"]:j for j in plan(list(CASES.values()))}
    if set(jobs) != {r["id"] for r in rows} or len(jobs) != len(rows):
        raise ValueError("ID mancanti o duplicati")
    clean = set()
    for r in rows:
        name = r["id"]
        j = jobs[name]
        p = CASES[j["case"]]
        split = p["flow"]["split"]
        k = j["key"]
        step = GRAPH_DATA["nodes"].get(k, {}).get("screen")
        if (r["provenienza"] != "emulatore_mutui_desktop" or r["uso"] != ("test" if split=="controllo" else split) or r["step"] != step
                or r["file"] != f"immagini/{name}.png" or r["dimensione"] != j["size"] or r["split"] != split
                or r["caso_generatore"] != j["case"] or r["vista"] != k or r["variante"] != j["mode"]
                or ("window" in j and r["window_original"] != j["window"])
                or r["seed"] != j["seed"] or ("zoom" in j and r["zoom"] != j["zoom"]) or r["step_grafo"] != node(k) or not eligible(p,k)
                or len(r["sha256"]) != 64 or r["sha256"] in hashes or r["qualita"]["pixel_sha256"] in pixels):
            raise ValueError(f"{name}: piano, provenienza o impronta")
        hashes.add(r["sha256"])
        pixels.add(r["qualita"]["pixel_sha256"])
        monitor = [0,0,*j["size"]]
        if len(r["altre_finestre"]) != int(j["mode"] in ("behind","tile","overlap")):
            raise ValueError(f"{name}: finestre")
        for index,ent in enumerate([r,*r["altre_finestre"]]):
            owner = j["peer"] if index else j["case"]
            q = CASES[owner]
            key = j["other"] if index else k
            external = ent["ruolo"] == "esterno"
            st = GRAPH_DATA["nodes"]["compile" if key=="handoff" else q["flow"]["status"]]["title"]
            if (ent["vista"] != key or ent["caso_generatore"] != owner or ent["nel_processo"] == external
                    or ent["pratica_emulatore"] != (None if external else owner)
                    or ent["tipologia"] != (None if external else q["scenario"])
                    or ent["stato"] != (None if external else q["state"])
                    or ent["stato_qtask"] != (None if external else st)
                    or (not external and owner not in ent["pratiche_visibili"])
                    or any(x not in CASES or CASES[x]["flow"]["split"] != split for x in [owner,*ent["pratiche_visibili"]])):
                raise ValueError(f"{name}: pratica, etichette o split")
            if key=="note_open" and r["difficolta"]=="pulita" and not ent["nota_integrale"]:
                raise ValueError(f"{name}: nota espansa incompleta")
            if key == "desktop":
                if ent["window_box"] or ent["viewport_box"] or ent["campi_leggibili"]:
                    raise ValueError(name)
                continue
            vp = ent["viewport_box"]
            cover = ent["occlusioni"]
            if (not inside(ent["window_box"],monitor) or not inside(vp,ent["window_box"])
                    or clip(ent["viewport_original"],monitor)!=vp or not 0 <= ent["visibilita"] <= 1
                    or any(not inside(b,vp) for b in cover) or not ent["applicativo_esatto"] or not ent["pagina"]
                    or any(not f["valore"] or not inside(f["box"],vp) or any(clip(f["box"],b) for b in cover)
                           for f in ent["campi_leggibili"])):
                raise ValueError(f"{name}: geometria o campo")
        missing = set(required(r)) - {f["campo"] for f in r["campi_leggibili"]}
        pef = r["applicativo_esatto"].startswith("PEF") or r["applicativo_esatto"] == "Gestione documentale"
        positive = bool(step) and not missing and r["visibilita"] == 1
        label = STEP_PAGE[step] if positive else OTHER_PEF if pef else EXTRANEOUS
        if (r["scatto_atteso"] != positive or bool(r["motivo_no"]) == positive or r["classe_head"] != label
                or (positive and not r["campi_leggibili"]) or (step and r["difficolta"] == "pulita" and not positive)):
            raise ValueError(f"{name}: etichetta incompatibile {missing}")
        if positive and r["difficolta"] == "pulita":
            clean.add((p["key"],k))
    for p in CASES.values():
        for k in SCREENS:
            if eligible(p,k) and (p["key"],k) not in clean:
                raise ValueError(f"{p['key']}: manca {k} senza disturbi")
    for split in SPLITS:
        selected = [r for r in rows if r["split"]==split]
        for key in [*GRAPH_DATA["nodes"], *PARENT]:
            modes = {r["variante"] for r in selected if r["vista"] == key}
            expected = {"empty"} if key=="desktop" else {"maximized","free","overlap","behind"}
            if not expected <= modes:
                raise ValueError(f"{split} {key}: modalità {modes}")
        if {r["classe_head"] for r in selected} != set(CLASSES):
            raise ValueError(f"{split}: classi")
    paths = {r["file"] for r in all_rows}
    existing = {"immagini/"+f.name for f in (folder/"immagini").glob("*.png")}
    if stage:
        supplied = {"immagini/"+f.name for f in (stage/"immagini").glob("*.png")}
        expected = {r["file"] for r in rows}
        if additions:
            expected -= existing
        if supplied != expected:
            raise ValueError("Cattura parziale o PNG fuori piano")
        existing.update(supplied)
    if paths != existing:
        raise ValueError("Immagini mancanti o fuori piano")
    for r in all_rows:
        use_stage = stage and r["ammesso_trainer"] and (not additions or r["file"] in supplied)
        path = (stage if use_stage else folder) / r["file"]
        if sha256(path.read_bytes()).hexdigest() != r["sha256"]:
            raise ValueError(f"{path}: hash")
        with Image.open(path) as im:
            if im.format != "PNG" or list(im.size) != r["dimensione"]:
                raise ValueError(f"{path}: formato")


def extend_fit(stage: Path, published: list[dict], *, include_validation: bool = False) -> list[dict]:
    """Append planned fit scenes and, only on explicit request, planned validation scenes."""
    old = {r["id"] for r in published}
    expected = {j["id"]: j for j in plan(list(CASES.values())) if j.get("supplement") and j["id"] not in old}
    paths = sorted((stage/"rows").glob("*.json"))
    if not expected or {path.stem for path in paths} != set(expected):
        raise ValueError("Estensione incompleta o già pubblicata")
    new = []
    for path in paths:
        r = annotate(json.loads(path.read_text(encoding="utf-8")))
        job = expected[path.stem]
        split = CASES[job["case"]]["flow"]["split"]
        allowed = SPLITS[:2] if include_validation else SPLITS[:1]
        if (r["id"] != path.stem or r["file"] != f"immagini/{path.stem}.png"
                or split not in allowed or r["caso_generatore"] != job["case"]
                or r["split"] != split or not r["ammesso_trainer"] or r["uso"] != split):
            raise ValueError(f"{path}: esempio fuori dal piano di {', '.join(allowed)}")
        r.update(origine=dict(id=r["id"], file="data/desktop-multiapp/"+r["file"], pratica=r["caso_generatore"]),
                 azione="inclusa")
        new.append(r)
    return [r for r in published if r["ammesso_trainer"]] + new + [r for r in published if not r["ammesso_trainer"]]


def read_capture(stage, published):
    by_id = {r["id"]:r for r in published}
    rows = []
    for path in sorted((stage/"rows").glob("*.json")):
        r = annotate(json.loads(path.read_text(encoding="utf-8")))
        prior = by_id[r["id"]]
        if (not prior["ammesso_trainer"] or r["sha256"] != prior["sha256"] or r["file"] != prior["file"]
                or path.stem != r["id"]):
            raise ValueError(f"{path}: immagine pubblicata diversa o riservata")
        r.update(origine=prior["origine"],azione="inclusa")
        rows.append(r)
    return rows+[r for r in published if not r["ammesso_trainer"]]


def coverage(rows):
    by_view = defaultdict(list)
    by_cell = Counter()
    for r in rows:
        k = (r["vista"],r["split"])
        if r["ammesso_trainer"]:
            by_view[k].append(r)
        by_cell[r["applicativo_esatto"],r["pagina"],r["vista"],r["step_grafo"],r["step"] or "",
                r["tipologia"] or "fuori processo", r["tipo"] or "",r["difficolta"] or "non_misurata",
                "%dx%d"%tuple(r["dimensione"]),str(r["zoom"] or ""),r["split"],r["uso"],int(r["ammesso_trainer"]),r["classe_head"],int(r["scatto_atteso"])] += 1
    table(LOT/"copertura.csv","applicativo pagina vista nodo step tipologia tipo difficolta risoluzione zoom split uso ammesso_trainer classe scatto n",
          [(*key,n) for key,n in sorted(by_cell.items())])
    expected = Counter((j["key"], CASES[j["case"]]["flow"]["split"]) for j in plan(list(CASES.values())))
    catalogue, matrix = {}, []
    for (key,split), goal in expected.items():
        sub = by_view[key,split]
        r = sub[0]
        catalogue[key] = {k:r[k] for k in ("applicativo_esatto","pagina","step","step_grafo","ruolo","riscontro",
                                           "estensione","riferimenti","nel_processo","piattaforma","formato")}
        counts = Counter(x["variante"] for x in sub)
        clean = [x for x in sub if x["difficolta"]=="pulita"]
        matrix.append([key,r["applicativo_esatto"],r["step"] or "",split,goal,len(sub),
                       len({x["caso_generatore"] for x in clean}),counts["maximized"],counts["free"],len(clean),
                       sum(x["difficolta"]=="operativa" for x in sub),sum(x["difficolta"]=="limite" for x in sub),
                       len({tuple(x["dimensione"]) for x in sub}),sum(x["scatto_atteso"] for x in sub)])
    table(LOT/"matrice.csv","vista app step split previste ottenute casi_puliti massimizzate libere pulite operative limite risoluzioni scatti",matrix)
    planned = set(catalogue)
    for r in rows:
        key = r["vista"]
        if key not in catalogue:
            catalogue[key] = {k:r.get(k) for k in ("applicativo_esatto","step","step_grafo","ruolo","riscontro",
                                                   "estensione","riferimenti","nel_processo","piattaforma","formato")}
            catalogue[key]["pagine"] = sorted({x["pagina"] for x in rows if x["vista"] == key})
        catalogue[key]["ammesso_trainer"] = key in planned
    (LOT/"catalogo.json").write_text(json.dumps(dict(grafo=GRAPH_DATA["id"],viste=catalogue),
                                              indent=2,ensure_ascii=False)+"\n", encoding="utf-8")
    return len(planned)


def trace(rows):
    table(LOT/"tracciabilita.csv","id file sha256 split uso ammesso_trainer origine_id origine_file azione segnali analogo",
          [[r["id"],r["file"],r["sha256"],r["split"],r["uso"],int(r["ammesso_trainer"]),r["origine"]["id"],
            r["origine"]["file"],r["azione"]," | ".join(r["segnali"]),r.get("analogo")] for r in rows])


def statistics(all_rows, audit, views, known):
    rows = [r for r in all_rows if r["ammesso_trainer"]]
    previous = [r for r in all_rows if not r["ammesso_trainer"]]
    mutui = [r for r in previous if r["split"] != "robustezza"]
    def summary(items):
        return dict(n=len(items), acquisizioni=sum(r["scatto_atteso"] for r in items),
                    dimensioni=len(set(tuple(r["dimensione"]) for r in items)),
                    classi=Counter(r["classe_head"] for r in items),
                    pratiche=len(set(r["caso_generatore"] for r in items if r["caso_generatore"])),
                    split=Counter(r["split"] for r in items))
    report = dict(base=BASE, prima=summary(previous), storico=summary(mutui), inventario=summary(all_rows),
                  viste_inventario=len({r["vista"] for r in all_rows}),
                  usi=Counter(r["uso"] for r in all_rows), regressioni=len(audit)-len(all_rows), audit=len(audit),
                  con_segnali=sum(bool(r["segnali"]) for r in audit),
                  segnali=Counter(s for r in audit for s in r["segnali"]),azioni=Counter(r["azione"] for r in audit),
                  profili_storici=known, dopo=summary(rows), viste=views, nodi=len(GRAPH_DATA["nodes"]),
                  campi=sum(len(w["campi_leggibili"]) for r in rows for w in [r,*r["altre_finestre"]]),
                  multi_pratica=sum(len(r["pratiche_visibili"])>1 for r in rows),
                  controlli_vuoti=sum(r["vista"]=="desktop" for r in rows),
                  simili=sum(r["qualita"]["rms"]<=6 for r in all_rows),
                  impronte_distinte=len({r["sha256"] for r in all_rows}),
                  pixel_distinti=len({r["qualita"]["pixel_sha256"] for r in all_rows}),
                  hash_archivi={str(path.relative_to(ROOT)):sha256(path.read_bytes()).hexdigest() for path in
                       [INDEX/"grafo.json",LOT/"manifest.jsonl",LOT/"examples.jsonl",LOT/"audit.jsonl",LOT/"pratiche.jsonl"]},
                  fuori_archivio="Corpus Modal assenti. Dati reali e fotogrammi esclusi.",
                  ripartizione={})
    for split in SPLITS:
        sub = [r for r in rows if r["split"]==split]
        totals = summary(sub)
        totals.update(pulite_positive=sum(r["scatto_atteso"] and r["difficolta"]=="pulita" for r in sub),
                      per_step={str(i):dict(pulite=sum(x["difficolta"]=="pulita" for x in sub if x["step"]==i),
                                 positive=sum(x["scatto_atteso"] for x in sub if x["step"]==i),
                                 negative=sum(not x["scatto_atteso"] for x in sub if x["step"]==i)) for i in range(1,10)})
        for k in ("difficolta","variante","riscontro","ruolo","zoom","applicativo_esatto","motivo_no"):
            totals[k] = Counter(str(r[k]) for r in sub if r[k] is not None)
        report["ripartizione"][split] = totals
    (LOT/"rapporto.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    return report


def gallery(rows, report):
    import base64
    import gzip

    index, details = [], []
    for r in rows:
        index.append(dict(id=r["id"],file=r["file"],uso=r["uso"],trainer="Sì" if r["ammesso_trainer"] else "No",
                          app=r["applicativo_esatto"],pagina=r["pagina"],vista=r["vista"],step=r["step"],
                          split=r["split"],pratica=r["pratica_emulatore"],tipo=r["tipologia"],
                          esito="Sì" if r["scatto_atteso"] else "No",motivo=r["motivo_no"],
                          classe=r["classe_head"],livello=r["difficolta"],ris="%d×%d"%tuple(r["dimensione"]),
                          modo=r["variante"],fonti=r["riscontro"],estensione=r["estensione"],zoom=r["zoom"],
                          ambito=r["ruolo"],flag=r["segnali"]))
        details.append(base64.b64encode(gzip.compress(dump(r).encode(),compresslevel=2,mtime=0)).decode())
    template = Path(__file__).with_name("desktop-multiapp.html").read_text(encoding="utf-8")
    page = template.replace("/*INDEX*/",dump(index).replace("<",r"\u003c")).replace("/*REPORT*/",dump(report))
    (LOT/"indice.html").write_text(page.replace("/*DETAILS*/",dump(details)),encoding="utf-8",newline="\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", type=Path, nargs="?", help="complete replay of the native capture plan")
    extension = parser.add_mutually_exclusive_group()
    extension.add_argument("--extend-planned", action="store_true", help="append scheduled fit and validation scenes")
    extension.add_argument("--extend-fit", action="store_true", help="append new fit rows only from stage")
    parser.add_argument("--cache", type=Path, help="inspection records indexed by PNG SHA-256")
    args = parser.parse_args()
    known = identities()
    rows = load(LOT/"manifest.jsonl")
    additions = args.extend_fit or args.extend_planned
    if additions:
        if not args.stage:
            parser.error("L'estensione richiede la cartella di cattura")
        rows = extend_fit(args.stage, rows, include_validation=args.extend_planned)
    elif args.stage:
        rows = read_capture(args.stage, rows)
    audit = review(rows, args.cache, args.stage, additions=additions)
    audit_release(rows, LOT, args.stage, additions=additions)
    targets = list(examples(rows))
    profiles = {p["key"]:p for p in synthetic_practices()+[case(i) for i in range(48)]}
    profiles.update(CASES)
    splits = {r["caso_generatore"]:r["split"] for r in rows if r["caso_generatore"]}
    practices = [dict(profiles[k],split=splits[k],ammesso_trainer=k in CASES) for k in sorted(splits)]
    if args.stage:
        for r in rows:
            dest = LOT/r["file"]
            if dest.exists():
                if sha256(dest.read_bytes()).hexdigest() != r["sha256"]:
                    raise ValueError(f"{dest}: impronta pubblicata diversa")
            else:
                shutil.copyfile(args.stage/r["file"],dest)
    write_rows(LOT/"manifest.jsonl",rows)
    write_rows(LOT/"audit.jsonl",audit)
    write_rows(LOT/"examples.jsonl",targets)
    write_rows(LOT/"pratiche.jsonl",practices)
    views = coverage(rows)
    trace(rows)
    report = statistics(rows,audit,views,known)
    gallery(rows,report)
    write_navigator()
    print(report["inventario"],report["dopo"])


if __name__ == "__main__":
    main()
