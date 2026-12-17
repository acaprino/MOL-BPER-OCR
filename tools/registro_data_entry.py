"""Generate an offline, searchable audit of the operator workflow, without images or customer records."""
import argparse
from collections import Counter, defaultdict, deque
from itertools import pairwise
from collections.abc import Iterable
from typing import Any
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "bper-emulator"))
from confronta_mutui import FLOW, INDEX, analogue, annotate, document, read
from mutui import workflow

EFFECTS = {
    "work": ("LAV, fase invariata", "invariato"),
    "assign": ("solo assegnatario", "invariato"),
    "suspend": ("SOS, fase invariata", "invariato"),
    "abandon": ("ABB, fase invariata", "invariato"),
    "reviewed": ("VEP → IST in lavorazione", "invariato"),
    "compile": ("invariato", "Checklist → Compilazione PEF"),
    "logout": ("uscita tecnica, codici invariati", "invariato"),
    "close": ("scheda chiusa, codici invariati", "invariato"),
    "wait": ("invariato", "fuori perimetro, azione disabilitata"),
}
LOCAL = {
    "report": "Anomalia aperta, inoltro bloccato", "resolve": "Riscontro annotato, aggiornare la matrice",
    "recycle": "Riciclo motivato, nota da riportare", "return_case": "Restituzione, inoltro bloccato",
    "save": "Salvataggio, matrice da rigenerare", "finish": "Fine data entry, inoltro distinto",
}
CONDITIONS = {
    "hit":"Riga trovata", "archived":"Incarico archiviato", "reviewArchive":"Risultato archiviato",
    "reviewWait":"Risultato in attesa delibera", "reviewCompile":"Risultato in compilazione",
    "opening":"Apertura da menu", "searching":"Ricerca in corso", "reviewed":"Presa visione di tutti i soggetti in VEP",
    "canReport":"Checklist senza anomalia", "canResolve":"Anomalia presente, riscontro richiesto",
    "canComplete":"Checklist, controlli superati, nota e matrice attuali",
    "editable":"PEF modificabile", "bubble":"Stato ATT, ABB o SOS", "bstore":"Evidenza disponibile",
    "surroga":"Surroga", "consap":"Fondo", "sal":"Lavori o SAL", "compiled":"Fase successiva",
    "checklist":"Checklist, dati coerenti, nota e matrice correnti, attributo verificato",
    **{k:"Anomalia aperta, esito previsto per il canale" for k in ("return_case","recycle","abandon","suspend")},
}


def times(occurrences: list[dict[str, Any]]) -> str:
    parts = []
    for x in occurrences:
        stamps = x.get("timestamps") or [x.get("start_ts", "") + "–" + x.get("end_ts", "")]
        parts.extend(x["video_id"]+" "+s for s in stamps if s.strip("–"))
    return " · ".join(parts) or "Tempo non disponibile"


def classify_gap(app: str, title: str) -> str:
    """Describe the limitation without inferring the identity of an unseen screen."""
    if app == "Teams / Desktop / OS":
        return "Fuori processo"
    if app == "Da identificare":
        return "Evidenza insufficiente"
    title = title.lower()
    if any(part in title for part in ("logout", "chiusura", "avviso", "legacy")):
        return "Uscita o avviso da scomporre"
    if any(part in title for part in ("loading", "caricamento", "avanzamento")):
        return "Caricamento o passaggio transitorio"
    if any(part in title for part in ("->", "→", "onedrive", "bspace")):
        return "Più viste o applicativi"
    return "Vista da riesaminare"


def review_pairs(changes: list[dict], edges: list[dict]) -> list[dict]:
    """Show up to two intermediate windows, without applying effects or satisfying guards."""
    neighbours = defaultdict(set)
    for edge in edges:
        if not edge["effect"] and not edge["condition"]:
            neighbours[edge["src"]].add(edge["dst"])

    def suggestion(src: str, dst: str) -> str:
        pending = deque([[src]])
        visited = {src}
        while pending:
            path = pending.popleft()
            if len(path) >= 4:
                continue
            for key in sorted(neighbours[path[-1]] - visited):
                if key == dst:
                    return " → ".join([*path, key])
                visited.add(key)
                pending.append([*path, key])
        return ""

    gaps = defaultdict(list)
    for row in changes:
        if row["Arco nel simulatore"] == "Senza arco diretto":
            gaps[row["Da"], row["A"]].append(f'{row["Video"]} {row["Caso"]} {row["Intervallo"]}')
    result = []
    for (src, dst), references in sorted(gaps.items(), key=lambda entry: (-len(entry[1]), entry[0])):
        path = suggestion(src, dst)
        question = ("Verificare il passaggio intermedio o il cambio di finestra."
                    if path else "Identificare comando, condizioni ed eventuale conferma con MOL.")
        result.append({"Da":src, "A":dst, "Occorrenze":len(references), "Percorso ipotetico":path,
                       "Verifica richiesta":question, "Riferimenti":" · ".join(references)})
    return result


def register() -> dict[str, list[dict[str, Any]]]:
    g = workflow(operational=True)
    spec, nodes = g["execution"], g["nodes"]
    data = json.loads((INDEX/"catalogo-unificato.json").read_text(encoding="utf-8"))

    def name(k: str) -> str:
        return k+" · "+nodes[k]["app"]+" / "+nodes[k]["title"]

    def refs(sources: Iterable[str]) -> str:
        return " · ".join(f"{r[:3]} {spec['intervals'][r]} ({r[4:]})" if r in spec["intervals"] else r
                          for r in dict.fromkeys(sources)) or "Nessun intervallo attribuito"

    fields, controls, steps, links = [], [], [], []
    for section, pairs in g["fields"].items():
        for key, label in pairs:
            rule = g["reconciliation"][key]
            fields.append({"Chiave":key, "Campo":label, "Sezione":section,
                           "Origine":" • ".join(map(name,rule["source"])),
                           "Destinazione":" • ".join(map(name,rule["target"])),
                           "Requisito":rule["requirement"], "Applicabilità":rule["when"],
                           "Verifica proposta":rule["control"],
                           "Contesto delle fonti":refs(r for k in rule["source"] for r in nodes[k]["sources"])})
    for key,(label,src,dst,req,check) in spec["local_fields"].items():
        controls.append({"Controllo":key, "Campo":label, "Origine":src, "Destinazione":dst,
                         "Requisito":req, "Regola simulata":check,
                         "Contesto":refs(r for k in dst.split() for r in nodes[k]["sources"])})
    for key,n in nodes.items():
        if n["role"]=="esterno":
            continue
        outgoing = [a for a in g["edges"] if a["src"]==key]
        keys = [k for k,r in g["reconciliation"].items() if key in r["source"]+r["target"]]
        if key in {"noteform", "qnotes"}:
            keys.append("no_01")
        elif key not in {"qdocs", "upload"}:
            keys.extend(k for s in n["sections"] for k, _ in g["fields"][s])
        keys += [k for k,(_,a,b,*_) in spec["local_fields"].items() if key in (a+" "+b).split()]
        keys = list(dict.fromkeys(keys))
        scope = "Successivo, fuori perimetro" if n["role"]=="successivo" else "Analisi e data entry"
        if key in {"wait", "archive"}:
            scope = "Sola consultazione di un incarico già lavorato"
        steps.append({"Passo":key, "Applicativo":n["app"], "Pagina":n["title"], "Ruolo":n["role"], "Perimetro":scope,
                      "Ingresso":n["entry"], "Lettura e azione":n["check"], "Campi e controlli":", ".join(keys),
                      "Uscite":" · ".join(e["action"]+" → "+e["dst"] for e in outgoing),
                      "Blocco o recupero":n["recovery"], "Riscontro":n["scope"], "Intervalli":refs(n["sources"])})
        for edge in outgoing:
            dst, effect = edge["dst"],edge["effect"]
            pef, qt = EFFECTS.get(effect,("invariato","invariato"))
            links.append({"Partenza":name(key), "Azione":edge["action"], "Arrivo":name(dst),
                          "Condizione":CONDITIONS[edge["condition"]] if edge["condition"] else nodes[dst]["entry"],
                          "PEF":pef,"Q-Task":qt,"Operazione locale":LOCAL.get(effect,""),
                          "Recupero":n["recovery"],"Evidenza arco":edge["evidence"],"Riferimenti arco":refs(edge["sources"])})
    timeline = read(FLOW/"cronologia.csv")
    annotate(timeline,read(INDEX/"passaggi.csv"))
    events = []
    supported = set(nodes)
    for r in timeline:
        key, method = analogue(r, supported)
        correction = spec["exceptions"].get(r["video"]+"@"+r["inizio"],{})
        events.append({"Video":r["video"],"Da":r["inizio"],"A escluso":r["fine_esclusa"],"Caso":r["pratica"],
                       "Applicativo":r["bucket_verificato"],"Vista del registro":r["schermata_verificata"],
                       "Titolo precedente":correction.get("original_title",""),
                       "Analogo":key,"Criterio":method,
                       "Classificazione":"" if key else classify_gap(r["bucket_verificato"], r["schermata_verificata"]),
                       "Facsimile PDF":document(r["schermata_verificata"]) if key == "viewer" else "",
                       "Riesame":correction.get("reason",""),
                       "Indicazione iniziale":r["candidati"],"Verifica":r["stato_verifica"],"Cambio":r.get("passaggio","")})
    # A matched pair describes order only. It cannot establish a click or confirm a write.
    changes = []
    times_by_pair = defaultdict(list)
    by_pair = {(e["src"], e["dst"]): e for e in g["edges"]}
    for previous, current in pairwise(events):
        case, video = current["Caso"], current["Video"]
        pair = previous["Analogo"], current["Analogo"]
        if (previous["Video"] != video or previous["Caso"] != case or not case.startswith("C")
                or not all(pair) or pair[0] == pair[1] or previous["A escluso"] != current["Da"]):
            continue
        span = previous["Da"] + "–" + current["A escluso"]
        edge = by_pair.get(pair)
        times_by_pair[pair].append(f"{video} {case} {span}")
        changes.append({"Da":pair[0], "A":pair[1], "Caso":case, "Video":video, "Intervallo":span,
                        "Cambio alla posizione":current["Da"], "Vista iniziale":previous["Vista del registro"],
                        "Vista finale":current["Vista del registro"],
                        "Arco nel simulatore":edge["action"] if edge else "Senza arco diretto",
                        "Tipo":edge["evidence"] if edge else "Verificare il passaggio intermedio"})
    for link in links:
        pair = link["Partenza"].split(" · ")[0], link["Arrivo"].split(" · ")[0]
        link["Finestre consecutive proposte"] = " · ".join(times_by_pair[pair]) or "Nessuna coppia indicizzata"
    counts=Counter(r["Video"] for r in events if not r["Analogo"])
    videos=[{"Video":r["video"],"Contesto":r["contesto"],"Durata":r["durata"],"Casi":r["casi"] or "Solo PEF",
             "Intervalli":r["intervalli"],"Senza analogo":counts[r["video"]],"SHA-256":r["sha256"]}
            for r in read(INDEX/"video.csv")]
    gestures = []
    for app in data["applicativi"]:
        for e in app["transizioni_navigazione"]:
            gestures.append({"Applicativo":app["applicativo"],"Inizio":e["da"],"Azione":e["azione"],
                             "Fine":e["verso"],"Riferimenti":times(e["occorrenze"])})
    transfers = [{"Origine":r["app_sorgente"]+" / "+r["schermata_sorgente"],"Dato":r["campo_sorgente"],
                  "Destinazione":r["app_destinazione"]+" / "+r["schermata_destinazione"],"Campo":r["campo_destinazione"],
                  "Regola":r["regola_trasformazione"],"Condizione riportata":r["condizione_obbligatorieta"],
                  "Valori":r["valori_o_dropdown"],"Riferimenti":times(r["occorrenze"])}
                 for r in data["dati_da_ricopiare_e_verificare"]]
    exceptions = [{"Caso":r["titolo"],"Applicativi":" · ".join(r["applicativi"]),"Condizione":r["condizione"],
                   "Azione riportata":r["azione_o_ramo"],"Riferimenti":times(r["occorrenze"])}
                  for r in data["condizioni_alternative_casi_limite"]]
    exercises = [{"Caso":p["key"],"Esercizio":p["scenario"],"Esito previsto":p["exercise"]["expected"]["result"],
                  "Canale":p["flow"]["channel"],"PEF iniziale":p["state"]+" / "+(p["phase"] or "—"),
                  "Q-Task iniziale":nodes[p["flow"]["status"]]["title"],
                  "Operazione attesa":p["exercise"]["expected"]["action"],"Attributo":p["flow"]["attribute"],
                  "Riferimento affine":p["flow"]["source"] or "Variante sintetica"} for p in g["cases"]]
    variants = [{"Variante":v["key"],"Esercizio":v["scenario"],"Base":v["base"],"Riferimento affine":v["source"],
                 "PEF iniziale":v["state"]+" / "+v["phase"],
                 "Q-Task iniziale":nodes[v["status"]]["title"] if v["status"] else "Nessun incarico"}
                for v in spec["cases"]]
    return {"Passi":steps,"Archi":links,"Campi":fields,"Controlli":controls,"Trasferimenti":transfers,
            "Eccezioni":exceptions, "Gesti":gestures, "PEF":g["pef"],"Q-Task":g["qtask"],
            "Esercizi":exercises,"Varianti":variants,"Video":videos,"Riletture":read(INDEX/"riletture.csv"),
            "Cambi":changes,"Coppie da verificare":review_pairs(changes, g["edges"]),"Intervalli":events,"Senza analogo":[r for r in events if not r["Analogo"]]}


def write_register(out: Path) -> None:
    template = Path(__file__).with_suffix(".html").read_text(encoding="utf-8")
    payload = json.dumps(register(), ensure_ascii=False, separators=(",",":")).replace("<",r"\u003c")
    out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(template.replace("/*DATA*/",payload),encoding="utf-8")


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,default=FLOW/"registro.html")
    write_register(parser.parse_args().out)
