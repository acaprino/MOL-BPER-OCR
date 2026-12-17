"""One independent dossier per split and family replica. No legacy inputs or frames."""
import json
import random
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT / "bper-emulator"))
from desktop_cases import beta_cases, case, GRAPH

SPLITS = ("addestramento", "validazione", "controllo")
# These are local UI states of graph nodes, not new edges in the bank workflow.
PARENT = dict(qnotes="qcase",noteform="qcase",qdocs="qcase",upload="qcase",producer="qcase",
              comms="qcase",tasks="qcase",editall="data",access_error="p4",private_search="private",
              outlook="qcase",explorer="files",sticky="files",checklist="sheet",
              legend="p1",filters="p1",work_modal="p4",warning="p4",logout="p4",
              transition="loading",many="p1",nextpdf="print",private_bottom="private",
              word_case="word",otherhost="f11",finance="office",bank="otherfiles",
              portal_hr="othersearch",shell="otherfiles",desktop="otherfiles",
              rate="price",instalments="price",filtered="offers",check_error="check",
              note_saved="qcase",uploaded="qcase",handoff="compile",docs_missing="qcase",
              teams="otherfiles",calendar="otherfiles",slides="otherfiles",office_mail="otherfiles")
TRANSIENT = {
    "credit_wait":("p4","Recupero Fidi e Garanzie in corso","V01@00:01:53"),
    "price_wait":("price","Caricamento della proposta","V01@00:09:17"),
    "q_wait":("qcase","Caricamento incarico","V01@00:00:51"),
    "management":("p1","Document management · checklist documentale","V07@00:46:03"),
    "file_open":("upload","Apri · allegato checklist","V01@00:43:13"),
    "file_save":("print","Salva con nome · proposta","V01@00:09:54"),
}
CUSTOM = {
    "word_case":("Word","Richiesta di integrazione documentale"),
    "otherhost":("AS/400","Interrogazione magazzino"),
    "finance":("Excel","Rendiconto dei centri di costo"),
    "bank":("Tesoreria","Portafoglio effetti e insoluti"),
    "portal_hr":("Intranet","Presenze e ferie"),
    "shell":("Terminale","Inventario delle postazioni"),
    "teams":("Teams","Conversazione di reparto"),
    "calendar":("Calendario","Agenda di reparto"),
    "slides":("PowerPoint","Andamento delle sedi"),
    "office_mail":("Outlook","Comunicazioni di servizio"),
    "desktop":("Desktop","Scrivania senza applicativi"),
}
ACTIONS = dict(rate="Condizioni · tasso fisso",instalments="Condizioni · rata",filtered="Proposta filtrata",
               check_error="Checklist · requisiti mancanti",note_saved="Note incarico · nota registrata",
               uploaded="Documenti · matrice allegata",handoff="Transizione a Compilazione PEF",
               docs_missing="Imbarco senza file",legend="Legenda icone",filters="Filtro per stato",work_modal="Pratica già in lavorazione",
               warning="Avvertenza",logout="Logout PEF",transition="Apertura pratica",
               many="Elenco con più pratiche",nextpdf="Proposta · condizioni",
               private_bottom="Scheda Privati · situazione economica")
ACTIONS.update({k:v[1] for k,v in TRANSIENT.items()})
PARENT.update({k:("qcase" if k=="file_open" else v[0]) for k,v in TRANSIENT.items()})
SCREENS = ["p"+str(i) for i in range(1,10)]+["note_open"]
GRAPH_DATA = json.loads(GRAPH.read_text(encoding="utf-8"))
SIZES = [(1366, 850),(1440,900),(1600,1000),(1920,1080),(1920,1200),(2048,1152),(2560,1440),(2560,1080)]
NATIVE = {"p1","p2","p3","p4","p5","p6","p7","p8","p9","note_open","qsearch","qcase","people","notes","check",
          "home","search","portal","loading","offers","price","google","othersearch","bing","iva","files","data",
          "documents","menu","reason","property","assign","empty","estate","gep","reports","people","loan","insurance"}


def dossiers():
    rng = random.Random(755)
    surnames = "RIZZI SALA PARISI GRASSI COLOMBO VILLA GALLO GRECO DE LUCA BOSCO FERRI FERRARA COSTA MONTI ROMANO MARINI RUSSO MORI MARCHI NERI BASSI GRANA DONATI CONTI BIANCHI VIOLA RIVA POZZI".split()
    names = "ANNA LUISA MARTA DIEGO DAVIDE LAURA LIVIA ELISA PAOLO ALICE SARA GUIDO NICOLA OSCAR LUCIA BRUNO IVANA".split()
    pool = [s+" "+n for s in surnames if s!="DE" for n in names]
    rng.shuffle(pool)
    result = []
    for family in range(12):
        roles = [0]*4+[1]*2+[2]*2
        rng.shuffle(roles)
        for rep,role in enumerate(roles):
            idx = (4+rep)*12+family
            p = case(idx,split=SPLITS[role])
            p["key"] = f"schermo-{idx+1:03}"
            f=p["flow"]
            for subject in p["subjects"]:
                if subject["ndg"] != "99800000":
                    subject["name"] = pool.pop()
            p["name"]=p["subjects"][0]["name"]
            f["rate"]=str(rng.randrange(235,436))
            if f["works"]:
                # Avoid very high work budgets produced by extrapolating the legacy serial.
                before=f["works"]
                f["works"]=22000+1000*(idx%22)
                for base in (0,f["value"]):
                    p["notes"]=p["notes"].replace(f"{before+base:,}".replace(",","."),f"{f['works']+base:,}".replace(",","."))
            f["memo"]=f"Verifica documenti {p['number']}\nControllare la perizia e il preventivo.\n{f['town']} · {p['created']}"
            result.append(p)
    for p in result:
        same=[c for c in result if c!=p and c["flow"]["split"]==p["flow"]["split"]]
        # Preserve the random stream for the published spreadsheet portfolios.
        random.Random("dm3-"+p["key"].split("-")[-1]).shuffle(same)
        p["flow"]["portfolio"]=[dict(ndg=c["ndg"],scenario=c["scenario"],amount=c["creditTotal"],
                                     **{k:c["flow"][k] for k in ("broker","serial","town")}) for c in [p,*same[:18]]]
    return result + beta_cases()


def eligible(p,k):
    f=p["flow"]
    if k in SCREENS:
        return GRAPH_DATA["nodes"][k]["screen"] in p["availableSteps"]
    if k in ("handoff","check_error","note_saved","uploaded","docs_missing"):
        return f["status"]=="check"
    if k in ("archive","wait","compile","check"):
        return k == f["status"]
    if k in ("transfer","fund","sal"):
        return f[dict(transfer="surroga",fund="consap",sal="sal")[k]]
    if k=="reason":
        return p["state"] in ("ATT","ABB","SOS")
    if k in ("assign","suspend","abandon","save","work_modal"):
        return p["state"]=="LAV"
    if k=="resolutions":
        return p["phase"] in ("PRO","DEL") or p["state"]=="APP"
    return True


def plan(cases):
    # Keep the entire published plan and its random streams stable.
    beta = [p for p in cases if p["flow"].get("beta")]
    cases = [p for p in cases if not p["flow"].get("beta")]
    rng = random.Random(7075)
    jobs = []
    for key in [*GRAPH_DATA["nodes"], *(k for k in PARENT if k not in TRANSIENT)]:
        for split in SPLITS:
            pool = [p for p in cases if p["flow"]["split"]==split and eligible(p,key)]
            rng.shuffle(pool)
            if not pool:
                raise ValueError((key, split))
            modes = ["maximized","free","behind","overlap"]
            if split==SPLITS[0]:
                modes += ["free","tile","outside"]
            if key in SCREENS:
                # The two rare tooltips are only legal for a subset of dossiers.
                modes += ["maximized","free","tile","outside","behind","free"]
                if split==SPLITS[0]:
                    modes += ["free","maximized","panel","behind","free","maximized","tile",
                              "panel","maximized","free","free","maximized","free","free"]
                if key in ("p1","p4","p5","p9"):
                    modes += ["reference"]
                if key in ("p4","p9"):
                    modes += ["maximized","free","free","panel"]*(3 if split==SPLITS[0] else 1)
            if key in NATIVE:
                modes.append("chromium")
            if key=="desktop":
                modes=["empty"]*(5 if split==SPLITS[0] else 2)
            for i,mode in enumerate(modes):
                p=pool[i%len(pool)]
                w,h=rng.choice(SIZES)
                if mode=="tile":
                    w,h=rng.choice(SIZES[-3:])
                if mode=="reference":
                    w,h=1920,1080
                if mode=="chromium":
                    w,h=1364,1024
                if mode in ("free","maximized") and key in ("private","private_bottom","editall","data","notes","matrix","person","people","insurance","loan","sal","fund","transfer","note_open","estate_detail"):
                    w,h=rng.choice([(2560,1440),(2304,1440),(2048,1280)])
                if key=="p2" and mode in ("free","maximized"):
                    w,h=rng.choice(SIZES[:2])
                if mode in ("free","maximized") and key in ("p4","p5","p6","p7","p8","p9","p3","p1","documents","viewer","resolutions","alerts"):
                    w,h=rng.choice(SIZES[2:])
                same = [c["key"] for c in cases if c!=p and c["flow"]["split"]==split]
                rng.shuffle(same)
                other = rng.choice(["qcase","pdf","sheet","word","people","files","outlook","qsearch"])
                if other==key:
                    other="property"
                jobs.append(dict(id=f"desktop-{len(jobs)+1001:06}",key=key,case=p["key"],mode=mode,
                                 size=[w,h],other=other,peer=same[0],seed=rng.randrange(2**30)))
    # Complete every eligible (practice, screen) cell with an unobstructed native view.
    covered={(j["key"],j["case"]) for j in jobs if j["mode"] in ("maximized","free","reference")}
    for k in SCREENS:
        for p in cases:
            if eligible(p,k) and (k,p["key"]) not in covered:
                size=rng.choice(SIZES[2:7]) if k!="p2" else rng.choice(SIZES[:2])
                if k=="note_open":
                    size=rng.choice([(2048,1280),(2304,1440),(1920,1200)])
                jobs.append(dict(id=f"desktop-{len(jobs)+1001:06}",key=k,case=p["key"],
                                 mode=rng.choice(["maximized","free"]),size=list(size),other="word",
                                 peer=p["key"],seed=rng.randrange(2**30)))
    # At full zoom the end-of-row tip runs past the right edge on the 1920-wide adapter.
    for j in jobs:
        if j["key"]=="p3" and j["mode"]=="maximized" and j["size"]==[1920,1080] and j["seed"]%4 in (1,2):
            j["size"]=[2304,1440]
    for key in TRANSIENT:
        for split in SPLITS:
            pool=[p for p in cases if p["flow"]["split"]==split]
            rng.shuffle(pool)
            modes=["maximized","free","behind","overlap"]
            if split==SPLITS[0]:
                modes+=["tile","free","outside"]
            for i,mode in enumerate(modes):
                jobs.append(dict(id=f"desktop-{len(jobs)+1001:06}",key=key,case=pool[i]["key"],mode=mode,
                                 size=list(rng.choice(SIZES[2:] if mode!="tile" else SIZES[-3:])),
                                 other=rng.choice(["pdf","outlook","people","sheet","files"]),peer=pool[-1]["key"],
                                 seed=rng.randrange(2**30)))
    # Native tabs share a fixed physical monitor. Vary layout per view, independently of class.
    seen = {}
    for j in jobs:
        if j["mode"]=="chromium":
            choices=seen.setdefault(j["key"],[90,100,110])
            requested=[90,100,100,110][j["seed"]%4]
            j["zoom"]=requested if requested in choices else random.Random(j["seed"]).choice(choices)
            choices.remove(j["zoom"])
    # Append only after the frozen plan. Do not consume its RNG or change existing assignments.
    rng = random.Random(2026121704)
    for key in [*SCREENS, "word", "otherhost", "f11", "qcase", "qdocs", "sheet"]:
        pool = [p for p in cases if p["flow"]["split"] == SPLITS[0] and eligible(p, key)]
        rng.shuffle(pool)
        for i in range(18 if key in SCREENS else 6):
            case = pool[i % len(pool)]["key"]
            peer = pool[(i+1) % len(pool)]["key"]
            sizes = SIZES[:2] if key=="p2" else [(1920,1200),(2048,1280),(2304,1440),(2560,1440)]
            mode = (["maximized","free"] if key in SCREENS else ["maximized","behind"])[i%2]
            jobs.append(dict(id=f"desktop-{len(jobs)+1001:06}",key=key,case=case,mode=mode,
                             size=list(sizes[(i//2)%len(sizes)]),other="word" if key=="qcase" else "qcase",
                             peer=peer,seed=rng.randrange(2**30),zoom=[100,90,100][i%3],supplement="simple"))
    rng = random.Random(2026121705)
    sizes = [(1920, 1200), (2048, 1280), (2304, 1440), (2560, 1440)]
    for index, p in enumerate(beta):
        variants = [(k, False) for k in SCREENS if eligible(p, k)]
        variants.extend([("p1", True), ("p1", True), ("p4", False)])
        if eligible(p, "p5"):
            variants.append(("p5", False))
        for i, (k, hover) in enumerate(variants):
            mode = "maximized" if (index + i) % 2 == 0 else "free"
            w, h = (SIZES[index % 2] if k == "p2" else sizes[(i+index) % len(sizes)])
            jobs.append(dict(id=f"desktop-{len(jobs)+1001:06}", key=k, case=p["key"], mode=mode,
                             size=[w,h], other="word", peer=p["key"], seed=rng.randrange(2**30),
                             zoom=90 if (i+index)%3 == 0 else 100, supplement="beta", type_hover=hover))
    return jobs
