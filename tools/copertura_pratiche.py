"""Write the P0 coverage inventory. Run python -m tools.copertura_pratiche.

Only aggregate metadata is read from the reserved splits. Do not use this
inventory as a training manifest or as evidence that OCR decoded a value.
"""

from __future__ import annotations

import csv
import hashlib
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from src.training.schema import field_role, vocabulary

ROOT = Path(__file__).resolve().parents[1]
PROCESS = ROOT / "data/processo-mutui"
DESKTOP = ROOT / "data/desktop-multiapp"
LILT = ROOT / "models/lilt/training_manifest.json"
FIT = "addestramento"
OPERATIVE = ("Mutui", "PEF")
TRAIN = "Desktop"
SOURCES = (*OPERATIVE, "SQLite", TRAIN)
FIELDS = vocabulary()[0]


def rows(path):
    with path.open(encoding="utf-8-sig") as file:
        for line in file:
            yield json.loads(line)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def value_status(value):
    values = value if isinstance(value, list) else [value]
    n = sum(v is not None and bool(str(v).strip()) for v in values)
    return "vuoto" if not n else "parziale" if n < len(values) else "pieno"


def annotations(image):
    """Deduplicate DOM fragments per image. Keep the exact key, including any prefix."""
    width, height = image["dimensione"]
    return {f["campo"] for f in image["campi_leggibili"]
            for x1, y1, x2, y2 in [f["box"]]
            if 0 <= x1 < x2 <= width and 0 <= y1 < y2 <= height
            and value_status(f["valore"]) == "pieno"}


def correspondence(cases):
    groups = defaultdict(list)
    for p in cases:
        groups[p["number"], p["ndg"]].append(p["key"])
    return {key: sorted(set(group) - {key}) for group in groups.values() for key in group}


def desktop(profiles):
    """Use only the allow-list, joining geometry and annotations by frame ID."""
    examples = list(rows(DESKTOP / "examples.jsonl"))
    allow = {x["id"]: x for x in examples}
    if len(allow) != len(examples):
        raise ValueError("ID desktop duplicato")
    split = {p["key"]: p["split"] for p in profiles}
    fit, totals = [], Counter()
    groups = defaultdict(set)
    for r in rows(DESKTOP / "manifest.jsonl"):
        e = allow.pop(r["id"], None)
        if bool(e) != r["ammesso_trainer"]:
            raise ValueError(f"Elenco ammessi incoerente {r['id']}")
        if not e:
            totals[r["uso"], "esclusi"] += 1
            continue
        key = e["group"]
        if (key != r["caso_generatore"] or e["label"] != r["classe_head"]
                or e["split"] != r["split"] or split.get(key) != e["split"]
                or e["sha256"] != r["sha256"]):
            raise ValueError(f"Identità, classe o partizione incoerente {r['id']}")
        part = e["split"]
        groups[part].add(key)
        totals[part, "positivi" if r["scatto_atteso"] else "negativi"] += 1
        if part == FIT:
            if r["scatto_atteso"] and r["pratica_emulatore"] != key:
                raise ValueError(f"Pratica attiva ambigua {r['id']}")
            fit.append(r)
    if allow or set(split) != set().union(*groups.values()):
        raise ValueError("Gruppi o immagini mancanti")
    return fit, [
        dict(uso=part, gruppi=len(groups[part]) if part in groups else None,
             positivi=totals[part, "positivi"], negativi=totals[part, "negativi"],
             esclusi=totals[part, "esclusi"])
        for part in sorted({p for p, _ in totals}, key=lambda p: (p not in groups, p != FIT, p))
    ]


def people(p, source):
    flow = p.get("flow", {})
    if source == "Mutui":
        return [dict(ruolo=s["role"], lavoro=s["job"], contratto=s["contract"],
                     gruppo="Pensionato" if s["job"] == "Pensionato" else
                     "Autonomo" if s["contract"] == "LAVORATORE AUTONOMO" else
                     "Dipendente" if s["contract"].startswith("TEMPO ") else "Da classificare")
                for s in flow["people"]]
    if source == "PEF":
        profiles = {"dipendente": "Dipendente", "pubblico": "Dipendente", "garante": "Dipendente",
                    "autonomo": "Autonomo", "forfettario": "Autonomo", "agricolo": "Imprenditore",
                    "socio": "Socio", "garantePensione": "Pensionato", "pensione": "Pensionato",
                    "misto": "Misto", "frontaliere": "Frontaliere", "esente": "Esente", "datore": "Proprietario"}
        return [dict(ruolo=s["role"], lavoro=s["profession"], gruppo=profiles[s["profile"]])
                for s in p["subjects"] if s["profile"] not in ("joint", "fund")]
    return []


def describe(p, source, partners, images, truth, steps):
    flow, exercise = p.get("flow", {}), p.get("exercise", {})
    subjects = p["subjects"]
    persons = people(p, source)
    roles = Counter(s["ruolo"] for s in persons)
    flags = flow.get("flags", [])
    mortgage = [g["description"] for g in p["guarantees"] if "IPOTECA" in g["description"]]
    issues = [d["state"] + " · " + d["type"] for d in flow.get("documents", []) if d["state"] != "presente"]
    if flow.get("missingDocument"):
        issues.append("mancante · " + flow["missingDocument"])
    elif "missing" in flags:
        issues.append("mancante · vedi controllo PEF")
    transcriptions = defaultdict(list)
    for k, item in exercise.get("fields", {}).items():
        transcriptions[value_status(item["value"])].append(k)
    anomalies = [{k: a[k] for k in ("code", "video", "timestamp")} for a in exercise.get("anomalies", [])]
    expected = exercise.get("expected", {})
    record = truth(p)
    fit = [r for r in images if r["scatto_atteso"]]
    return dict(
        id=p["key"], fonte=source, collisioni=partners[p["key"]], scenario=p["scenario"],
        famiglia=flow.get("kind"), prodotto=flow.get("productName") or p["scenario"],
        codice=p["typeCode"], canale=flow.get("channel"), rete=flow.get("network"),
        modello=flow.get("template"), stato=p["state"], fase=p["phase"], qtask=flow.get("status"),
        esito=expected.get("result") or flow.get("outcome"), avanzamento=expected.get("canAdvance"),
        passi=steps(p), percorso=exercise.get("route", []), righe=len(subjects),
        ruoli=[s["role"] for s in subjects], persone=persons,
        richiedenti=(roles["Mutuatario"] + roles["Cointestatario"] + roles["Richiedente"]) if persons else None,
        garanti=(roles["Fideiussore"] + roles["Garante"]) if persons else None,
        terzi=sum(v for k, v in roles.items() if k.startswith("Terzo datore")) if persons else None,
        coobbligati=roles["Coobbligato"] if persons else None,
        nucleo=flow.get("household"), carico=flow.get("dependents", flow.get("dependants")),
        lavoro_scheda=record.get("professione_principale"), fidi=len(p["fidi"]),
        garanzie=[g["description"] for g in p["guarantees"]], ipoteche=mortgage,
        immobili=len(flow.get("properties", flow.get("assets", []))) if source in OPERATIVE else None,
        consap=flow.get("consap"), quota=flow.get("coverage", flow.get("fundShare")),
        sal=flow.get("sal"), surroga=flow.get("surroga"), tasso=flow.get("rateType"),
        durata=flow.get("term"), anomalie=anomalies, controllo=flow.get("testCode"), varianti=flags,
        documenti=issues, deroga=flow.get("allowMissing"), indicazione=flow.get("check"),
        video=flow.get("source"), inizio=flow.get("start"), fine=flow.get("end"),
        campi={state: [k for k in FIELDS if k in record and bool(record[k]) == full]
               for state, full in (("pieno", True), ("vuoto", False))},
        trascrizioni=dict(transcriptions), positivi=len(fit), negativi=len(images) - len(fit),
        viste=dict(Counter(r["vista"] for r in fit)),
    )


def state(p):
    return " / ".join((p["stato"] or "∅", p["fase"] or "∅", p["qtask"] or "n.d."))


def shape(p):
    if p["consap"] is None:
        return None
    return (f"Righe {p['righe']} · Fidi {p['fidi']} · "
            + ("CONSAP" if p["consap"] else "senza CONSAP")
            + f" · Ipoteche {len(p['ipoteche'])}")


def axes(p):
    """Comparable literal labels are distinct from source-specific descriptors."""
    yield "Scenario e codice", p["scenario"] + " / " + p["codice"]
    yield "Stato / fase PEF", (p["stato"] or "∅") + " / " + (p["fase"] or "∅")
    yield "Righe soggetto", str(p["righe"])
    yield "Fidi", str(p["fidi"])
    yield "Numero ipoteche", str(len(p["ipoteche"]))
    yield "Codice pratica", p["codice"]
    for field in ("consap", "sal", "surroga"):
        if p[field] is not None:
            yield field.upper(), "Sì" if p[field] else "No"
    if shape(p):
        yield "Configurazione", shape(p)
        if p["qtask"]:
            yield "Stato / fase / Q-Task", state(p)
    for field, axis in (("famiglia", "Famiglia mutui"), ("canale", "Canale mutui"),
                        ("rete", "Rete PEF"), ("controllo", "Controllo PEF"), ("nucleo", "Nucleo"),
                        ("carico", "Persone a carico"), ("richiedenti", "Richiedenti"),
                        ("garanti", "Garanti personali"), ("terzi", "Terzi datori"),
                        ("coobbligati", "Coobbligati"), ("immobili", "Immobili"),
                        ("esito", "Esito simulato"), ("lavoro_scheda", "Lavoro Scheda Privati")):
        if p[field] is not None and p[field] != "":
            yield axis, str(p[field])
    if p["fonte"] == "PEF":
        yield "Prodotto PEF", p["prodotto"]
    if p["quota"]:
        yield "Quota CONSAP", str(p["quota"]) + "%"
    for a in p["anomalie"]:
        yield "Anomalia mutui", a["code"]
    for person in p["persone"]:
        yield "Profilo lavorativo", person["gruppo"]
        yield "Professione", person["lavoro"]
        yield "Ruolo persona", person["ruolo"]
    for axis, name in (("Variante PEF", "varianti"), ("Garanzia", "garanzie"),
                       ("Problema documentale", "documenti"), ("Ruolo a video", "ruoli")):
        for value in p[name]:
            yield axis, value


def comparisons(cases):
    groups = defaultdict(list)
    for p in cases:
        for axis in set(axes(p)):
            groups[axis].append(p)
    comparable = {axis for r in cases if r["fonte"] == TRAIN for axis, _ in axes(r)}
    for (axis, value), group in sorted(groups.items()):
        counts = Counter(p["fonte"] for p in group)
        yield dict(asse=axis, valore=value, **{s: counts[s] for s in SOURCES},
                   confrontabile=axis in comparable, positivi=sum(p["positivi"] for p in group),
                   esempi={s: next((p["id"] for p in group if p["fonte"] == s), None) for s in SOURCES})


def extraction(cases, images):
    words = json.loads(LILT.read_text(encoding="utf-8"))["dataset_manifest"]["training_role_words"]
    literal, other, alias, positive_groups = Counter(), Counter(), Counter(), defaultdict(set)
    for r in images:
        keys = annotations(r)
        if r["scatto_atteso"]:
            literal.update(keys)
            for k in keys:
                positive_groups[k].add(r["caso_generatore"])
        else:
            other.update(keys)
            alias.update(k.removeprefix("fields.") for k in keys if k.startswith("fields."))
    for k in FIELDS:
        counts = Counter(p["fonte"] for p in cases if k in p["campi"]["pieno"])
        empty = sum(k in p["campi"]["vuoto"] for p in cases)
        yield dict(chiave=k, ruolo=field_role(k), parole=words.get(field_role(k), 0),
                   **{s: counts[s] for s in SOURCES}, vuoti=empty, assenti=len(cases)-counts.total()-empty,
                   positivi=literal[k], gruppi=len(positive_groups[k]), negativi=other[k], prefisso=alias[k])


def process_fields(cases):
    mutui = [r for r in cases if r["fonte"] == "Mutui"]
    planned = defaultdict(lambda: defaultdict(list))
    for p in mutui:
        for status, keys in p["trascrizioni"].items():
            for k in keys:
                planned[k][status].append(p["id"])
    with (PROCESS / "riscontro-campi.csv").open(encoding="utf-8-sig", newline="") as file:
        rules = list(csv.DictReader(file))
    if set(planned).difference(r["chiave"] for r in rules):
        raise ValueError("Trascrizione priva di requisito")
    for rule in rules:
        k = rule["chiave"]
        index = planned[k]
        yield {**{field: rule[field] for field in ("chiave", "campo", "sezione", "requisito",
                                                  "applicabilita", "nodi_fonte", "nodi_destinazione")},
               "estrazione": k in FIELDS, "non_previsto": len(mutui) - sum(map(len, index.values())),
               **{status: len(index[status]) for status in ("pieno", "vuoto", "parziale")},
               "esempi": {s: ids[0] for s, ids in index.items() if ids}}


def views(cases, images):
    graph = json.loads((PROCESS / "grafo.json").read_text(encoding="utf-8"))
    nodes = {**graph["nodes"], **graph["execution"]["nodes"]}
    routes = Counter(k for p in cases for k in set(p["percorso"]))
    frames = defaultdict(list)
    for r in images:
        frames[r["vista"]].append(r)
    for key in dict.fromkeys([*nodes, *sorted(frames.keys() - nodes.keys())]):
        examples = frames[key]
        node = nodes.get(key, {})
        pos = [r for r in examples if r["scatto_atteso"]]
        step = next((r["step"] for r in examples if r["step"]), None)
        yield dict(vista=key, app=node.get("app") or examples[0]["applicativo_esatto"],
                   pagina=node.get("title") or examples[0]["pagina"],
                   origine="Grafo" if key in graph["nodes"] else "Estensione" if node else "Variante",
                   nodi=sorted({r["step_grafo"] for r in examples}), percorsi=routes[key], passo=step,
                   raggiungibili=sum(step in p["passi"] for p in cases if p["fonte"] in OPERATIVE)
                   if step and key == f"p{step}" else None,
                   gruppi=len({r["caso_generatore"] for r in pos}), positivi=len(pos),
                   negativi=len(examples) - len(pos), classi=dict(Counter(r["classe_head"] for r in examples)),
                   zoom=dict(Counter(str(r["zoom"]) for r in pos)),
                   finestre=dict(Counter(r["window_state"] for r in pos)),
                   esempio=examples[0]["id"] if examples else None)


def geometries(images):
    groups = defaultdict(Counter)
    for r in images:
        if not r["scatto_atteso"]:
            continue
        x1, y1, x2, y2 = r["window_box"]
        monitor = " × ".join(map(str, r["dimensione"]))
        key = (monitor, f"{x2-x1} × {y2-y1}", r["window_state"], r["zoom"])
        groups[key][r["vista"]] += 1
    for (monitor, size, mode, zoom), counts in sorted(groups.items()):
        yield dict(monitor=monitor, finestra=size, modo=mode, zoom=zoom, positivi=counts.total(),
                   viste=dict(counts))


def inventory():
    emulator = ROOT / "bper-emulator"
    sys.path.insert(0, str(emulator))
    try:
        from bper_simulator_truth import CSV_LABELS, available_steps, practice_truth_record
        from bper_synthetic_db import synthetic_practices
        from pef_exercises import exercises
    finally:
        sys.path.pop(0)
    if set(CSV_LABELS) != set(FIELDS):
        raise ValueError("Chiavi di estrazione incoerenti")
    files = [
        PROCESS / "casi.jsonl", PROCESS / "pratiche-pef.csv", PROCESS / "grafo.json",
        PROCESS / "riscontro-campi.csv", DESKTOP / "examples.jsonl", DESKTOP / "manifest.jsonl",
        DESKTOP / "pratiche.jsonl", LILT, ROOT / "src/training/schema.py", ROOT / "src/extraction/fields.py",
        *(emulator / (name + ".py") for name in
          ("pef_exercises", "pef_scenarios", "bper_simulator_truth", "bper_synthetic_db")),
    ]
    hashes = {path.relative_to(ROOT).as_posix(): digest(path) for path in files}
    recorded = json.loads((DESKTOP / "rapporto.json").read_text(encoding="utf-8"))["hash_archivi"]
    for path in hashes.keys() & recorded.keys():
        if hashes[path] != recorded[path]:
            raise ValueError(f"Archivio non allineato al rapporto desktop {path}")
    profiles = [p for p in rows(DESKTOP / "pratiche.jsonl") if p["ammesso_trainer"]]
    images, splits = desktop(profiles)
    catalogues = dict(zip(SOURCES, (list(rows(PROCESS / "casi.jsonl")), exercises(),
                                    synthetic_practices(), profiles), strict=True))
    all_cases = [p for group in catalogues.values() for p in group]
    partners = correspondence(all_cases)
    if len(partners) != len(all_cases):
        raise ValueError("Chiave pratica duplicata")
    by_group = defaultdict(list)
    for r in images:
        by_group[r["caso_generatore"]].append(r)
    cases = [describe(p, source, partners, by_group[p["key"]], practice_truth_record, available_steps)
             for source, group in catalogues.items() for p in group
             if source != TRAIN or p["split"] == FIT]
    train = [p for p in cases if p["fonte"] == TRAIN and p["positivi"]]
    for p in cases:
        if p["fonte"] in OPERATIVE:
            p["analoghi"] = {
                "scenario": sum((p["scenario"], p["codice"]) == (t["scenario"], t["codice"]) for t in train),
                "configurazione": sum(shape(p) == shape(t) for t in train),
                "stato": sum(state(p) == state(t) for t in train) if p["qtask"] else None,
            }
    return dict(versione=1, fonti=hashes, partizioni=splits, pratiche=cases,
                confronti=list(comparisons(cases)), estrazione=list(extraction(cases, images)),
                requisiti=list(process_fields(cases)), viste=list(views(cases, images)),
                geometrie=list(geometries(images)))


if __name__ == "__main__":
    result = inventory()
    out = PROCESS / "copertura-p0.json"
    # One record per line keeps the generated file diffable without repeating values from the cases.
    sections = []
    for name, section in result.items():
        if isinstance(section, list):
            payload = "[\n" + ",\n".join("    " + json.dumps(r, ensure_ascii=False) for r in section) + "\n  ]"
        else:
            payload = json.dumps(section, ensure_ascii=False)
        sections.append(f'  "{name}": {payload}')
    out.write_text("{\n" + ",\n".join(sections) + "\n}\n", encoding="utf-8", newline="\n")
    print(out, {k: len(v) for k, v in result.items() if isinstance(v, list)})

