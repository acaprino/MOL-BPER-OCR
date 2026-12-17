"""Deterministic PEF test inputs. Combinations are simulations, never observations."""
from datetime import date, timedelta
from random import Random
from typing import Any, Iterator

from bper_synthetic_db import BRANCHES, OPERATORS

Row = dict[str, str]
Record = dict[str, Any]
# Stable order: the four neighbouring cases exercise the same product at different points.
BASES = (1, 2, 3, 4, 7, 8, 9, 10, 11, 15, 16, 17, 19, 22, 23, 24, *range(25, 49))
# Additional combinations use existing product codes. No invented ABI or product identifiers.
COMBINATIONS = [
    (40, dict(variante="Acquisto e lavori Green con box", opzioni="sal dual green", profili="pubblico+autonomo")),
    (22, dict(variante="Surroga con cessione e terzo datore", opzioni="transfer assigned", profili="pubblico+datore")),
    (26, dict(variante="Prima casa CONSAP ordinaria con pertinenze", beni="A3+C2+C6", profili="pubblico+dipendente")),
    (44, dict(variante="Asta con garante pensionato", profili="forfettario+garantePensione", beni="A2+C6")),
    (32, dict(variante="Costruzione Green su terreno donato", opzioni="sal construction green donation")),
    (41, dict(variante="Accollo cointestato con ipoteca frazionata", profili="dipendente+autonomo", beni="A2+C2+C6")),
    (23, dict(variante="Seconda casa assicurata con terzo datore", profili="misto+datore")),
    (30, dict(variante="Sostituzione Green con due richiedenti e garante", profili="pubblico+dipendente+garante")),
    (2, dict(variante="Prima casa a tasso fisso rivedibile", rateType="Fisso rivedibile")),
    (9, dict(variante="Seconda casa a tasso rivedibile con opzione", rateType="Fisso rivedibile + Opzione")),
    (15, dict(variante="Prima casa con opzione sul fisso", rateType="Fisso + Opzione")),
    (19, dict(variante="Prima casa a tasso scontato", rateType="Fisso scontato")),
    (45, dict(variante="Prima casa a tasso variabile", rateType="Variabile")),
    (45, dict(variante="Prima casa a tasso variabile con opzione", rateType="Variabile + Opzione")),
    (9, dict(variante="Seconda casa con cessione del contratto di locazione", opzioni="lease")),
    (24, dict(variante="Sostituzione senza nuova liquidità", opzioni="substitution", profili="pubblico", beni="A3")),
    (37, dict(variante="Frontaliere iscritto AIRE", opzioni="border aire")),
    (2, dict(variante="Prima casa con richiedente extra UE", opzioni="presenter nonEU")),
    (3, dict(variante="Ristrutturazione in unica erogazione", opzioni="singleWork", preamm="0", profili="pubblico")),
    (3, dict(variante="Ristrutturazione a SAL oltre soglia", opzioni="sal threshold", profili="pubblico")),
]
TITLES = {3: "Ristrutturazione seconda casa a SAL", 10: "Surroga attiva", 24: "Sostituzione con liquidità"}
FIRST = "ELISA ALESSIO NICCOLÒ LAURA SIMONE MARTA ANNA LUCA ANDREA NOEMI GIULIA CARLO SARA PIETRO CARLA ENRICO".split()
LAST = "D'ALBA BERTINI GORI POLLI TORRISI MARTINI LEONI MARTELLI RIZZI AMATI SERRA ROSSI ORSI ZANETTI LODI BIANCHI".split()
SPECIAL_DOCS = {
    "sal": "Stato avanzamento lavori", "transfer": "Conteggio estintivo",
    "green": "Certificazione energetica APE", "cpi": "Adesione alla polizza CPI",
    "replace": "Conteggio estintivo", "consolidate": "Prospetto debiti da estinguere",
    "auction": "Decreto di trasferimento", "donation": "Atto di donazione",
    "inherit": "Dichiarazione di successione", "assumption": "Atto di accollo",
    "presenter": "Modulo del presentatore", "border": "Attestazione del reddito estero",
    "assigned": "Comunicazione di cessione del credito", "construction": "Titolo edilizio",
    "lease": "Cessione del contratto di locazione", "substitution": "Conteggio estintivo",
    "aire": "Certificato di iscrizione AIRE", "nonEU": "Permesso di soggiorno in corso di validità",
    "singleWork": "Preventivo dei lavori di ristrutturazione",
    "second": "Visura ipotecaria aggiornata", "restore": "Rogito di acquisto",
}
LATE_STATES = [
    ("LAV", "PRO", "wait"), ("LAV", "PAR", "wait"), ("LAV", "DEL", "wait"),
    ("APP", "", "wait"), ("RESP", "", "archive"), ("ABB", "IST", "archive"),
    ("SOS", "IST", "compile"), ("LAV", "IST", "compile"),
]


def scenarios(rows: list[Row]) -> Iterator[Row]:
    templates = {int(r["id"]): r for r in rows}
    families = [(k, {}) for k in BASES] + COMBINATIONS
    for family, (base, changes) in enumerate(families):
        source = templates[base] | changes
        flags = set(source["opzioni"].split()) - {"blocked", "review", "missing", "warning", "confirm", "lock"}
        title = changes.get("variante", TITLES.get(base, source["variante"]))
        for variant in range(4):
            i = 49 + 4*family + variant
            options = flags.copy()
            state, phase, task = "LAV", "IST", "compile"
            if variant == 0:
                if source["evidenza"]:
                    phase = "VEP"
                    options.update(("review", "refresh"))
                task = "check"
            elif variant == 1:
                state, task = "ATT", "check"
                options.add(("confirm", "lock")[family % 2])
            elif variant == 3:
                state, phase, task = LATE_STATES[family % len(LATE_STATES)]
                if family % len(LATE_STATES) == 7:
                    options.add("returned")
            if variant == 2 and source["fondo"] == "80":
                options.add("wrongFund")
            yield dict(source, id=f"{i:03}", base=f"pef-{base:03}", variant=str(variant),
                       variante=title, stato=state, fase=phase, incarico=task, opzioni=" ".join(sorted(options)),
                       video="", inizio="", fine="", esito="", controllo="")


def business_day(day: date) -> date:
    return day + timedelta(days=7-day.weekday()) if day.weekday() > 4 else day


def terms(row: Row, people: list[Record]) -> Record:
    """Generate the request before introducing any defect into the proposal."""
    i = int(row["id"])
    rng = Random(260901 + i)
    flags = set(row["opzioni"].split())
    share = int(row["fondo"])
    term = int(row["mesi"])
    if row["tasso"] != "CU36TF":
        term = max(120, min(360, term + rng.choice((-60, 0, 0, 60))))
    if "pensione" in row["profili"]:
        term = min(180, term)
    limit = 235 if share else 310
    low = 65
    if "other" in flags:
        low, limit = 18, 59
    elif flags & {"cash", "consolidate"}:
        low, limit = 42, 105
    elif "sal" in flags and "dual" not in flags and "construction" not in flags:
        low, limit = 32, 112
    elif "dual" in flags:
        low = 135
    total = rng.randint(low, limit) * 1000
    if "transfer" in flags:
        total -= rng.randint(1, 999)
    works = None
    if "sal" in flags:
        works = rng.choice((31000, 41700, 57500, 66000)) if "dual" in flags else total + rng.randrange(0, 17)*1000
    if "singleWork" in flags:
        total = works = (29999, 30000, 30000, 29850)[int(row["variant"])]
    if "threshold" in flags:
        total = works = (30001, 30100, 30500, 31000)[int(row["variant"])]
    ltv = rng.randint(82, 96) if share >= 80 else rng.randint(48, 79)
    value = round((total + (61000 if "second" in flags else 0)) * 100 / ltv / 500)*500
    if "construction" in flags:
        value = rng.randint(50, 105)*1000
    if "voucher" in flags:
        value = 0
    rate = rng.choice((265, 280, 305, 315, 330, 345, 355, 375))
    if "green" in flags:
        rate -= 15
    spread = rng.choice((85, 95, 105, 125)) if "variable" in flags else None
    if spread:
        rate = 225 + spread  # Index fixed at 2.25% solely for the illustrative instalment.
    monthly = rate / 120000
    payment = round(total * monthly / (1 - (1 + monthly) ** -(term - int(row["preamm"]))), 2)
    debt = rng.choice((0, 0, 95, 167, 224, 340)) + (360 if "second" in flags else 0)
    applicants = [r for r in people if r["role"] == "Richiedente"]
    for j, person in enumerate(s for s in people if s["profile"] not in {"joint", "fund"}):
        profile = person["profile"]
        name_index = (i*73+j*41) % 256
        first = FIRST[name_index//16] + (" MARIA" if name_index % 19 == 0 else "")
        person.update(name=LAST[name_index%16]+" "+first, first=first, last=LAST[name_index%16])
        age = rng.randint(24, min(54, 76-term//12))
        if profile in {"pensione", "garantePensione"}:
            age = rng.randint(63, 70)
        elif profile in {"garante", "datore"}:
            age = rng.randint(46, 65)
        elif row["tasso"] == "CU36TF":
            age = rng.randint(24, 34)
        income = rng.randint(1340, 2800) if profile not in {"frontaliere", "autonomo", "socio"} else rng.randint(2250, 4500)
        if profile == "datore":
            income = 0
        if profile == "esente":
            income = rng.randint(470, 970)
        person.update(birth=f"{rng.randint(1,28):02}/{rng.randint(1,12):02}/{2026-age}",
                      income=income, instalments=debt if not j else 0)
    if len(applicants) > 1:
        people[0]["name"] = ", ".join(r["name"] for r in applicants)
    income = sum(s["income"] for s in applicants)
    # Avoid accidental outliers. Retain some high-commitment households for manual review.
    target = rng.randint(42, 55) if row["stato"] == "RESP" or i % 13 == 0 else rng.randint(28, 40)
    increase = max(0, round((payment + debt) * 100 / target) - income)
    applicants[0]["income"] += increase
    income += increase
    kids = {85: 4, 90: 5}.get(share, rng.choice((0, 0, 1, 2, 3)))
    created = business_day(date(2026, 1, 7) + timedelta(days=rng.randrange(310)))
    assigned = business_day(created + timedelta(days=rng.randrange(4)))
    end = business_day(assigned + timedelta(days=rng.randint(3, 19)))
    return dict(term=term, total=total, works=works, value=value, rate=rate, spread=spread, payment=payment,
                dependants=kids, debt=debt, income=income, burden=round(100*(payment+debt)/income, 2),
                branch=rng.choice(BRANCHES[1:]), operator=rng.choice(OPERATORS), created=created,
                assigned=assigned, end=end, size=rng.randint(48, 172))


def annotate(p: Record, row: Row, numbers: Record) -> None:
    """Save immutable expected amounts, then change one field on the visible proposal."""
    f = p["flow"]
    variant = int(row["variant"])
    flags = set(f["flags"])
    f.update(generated=True, template=row["base"], **{key: numbers[key] for key in
             ("payment", "income", "dependants", "debt", "burden", "size", "spread")})
    f["tan"] = numbers["rate"]
    f["fees"] = min(2950, max(750, round(numbers["total"] * .012)))
    f["decisionDate"] = numbers["end"].strftime("%d/%m/%Y")
    f["residency"] = "AIRE" if "aire" in flags else "Extra UE" if "nonEU" in flags else "Italia"
    f["required"] = [label for flag, label in SPECIAL_DOCS.items() if flag in flags]
    if f["consap"]:
        f["required"].append(f"Richiesta Fondo Prima Casa {f['fundShare']}%")
    if row["profili"].split("+")[0] in {"autonomo", "agricolo", "forfettario", "socio", "misto"}:
        f["required"].append("Dichiarazione dei redditi con ricevuta di presentazione")
    if f["voucher"]:
        f["required"].append("Richiesta di predelibera reddituale")
    f["proposalLines"] = {c["id"]: c["amount"] for c in p["fidi"]}
    code, action = "REGOLARE", "Completare i controlli di istruttoria e trasmettere la proposta."
    if p["phase"] == "VEP":
        action = "Eseguire Refresh e presa visione di tutti i soggetti. " + action
    if variant == 1 or p["state"] == "SOS":
        if f["required"]:
            code = "DOCUMENTO"
            f["missingDocument"] = f["required"][-1]
            action = "Integrare il documento «" + f["missingDocument"] + "»."
        else:
            code = "FIRMA"
            f["flags"].append("unsigned")
            action = "Acquisire la richiesta di perizia firmata."
        if p["state"] == "SOS":
            f["reason"] = action
            action = "Sospesa, sola consultazione. " + action
    elif variant == 2:
        if "wrongFund" in flags:
            code, action = "CONSAP", "Sostituire la linea 456 con la 457 per il Fondo all’80%."
        elif "dual" in flags:
            code, action = "LEGAME", "Ricollegare la seconda ipoteca al fido F2 dei lavori."
            p["guarantees"][1]["creditId"] = "F1"
        elif f["mortgage"] and (int(row["id"])//4 % 2 or f["consap"]):
            code = "IPOTECA"
            g = next(g for g in p["guarantees"] if g["description"].startswith("IPOTECA"))
            action = f"Rettificare {g['id']} a € {g['amount']} ({f['mortgage']}% del capitale)."
            g["amount"] = euros(amount(g) - 1000)
            p["guaranteeTotal"] = euros(sum(amount(r) for r in p["guarantees"]))
        else:
            code = "CAPITALE"
            action = f"Allineare F1 a € {f['amount']} come da richiesta."
            p["creditTotal"] = p["fidi"][0]["amount"] = euros(numbers["total"] + 1500)
    elif variant == 3:
        if p["state"] in {"APP", "RESP", "ABB"}:
            code = p["state"]
            f["reason"] = {"APP": "Delibera favorevole", "RESP": "Esito negativo della delibera",
                           "ABB": "Rinuncia scritta del richiedente"}[code]
            action = "Verificare l’esito in sola lettura. " + f["reason"] + "."
        elif "returned" in flags:
            code = "RESTITUITA"
            f["returnNote"] = "Riesaminare le entrate documentate e gli impegni mensili dei richiedenti."
            action = "Leggere la nota di restituzione, riesaminare i redditi e riproporre."
        else:
            code = p["phase"]
            action = {"PRO": "Verificare il riepilogo e inviare al parere.",
                      "PAR": "Motivare il parere o restituire la pratica.",
                      "DEL": "Registrare un esito motivato o restituire la pratica."}[code]
    f.update(testCode=code, check=action)
    p["notes"] += (f"\nPersone a carico {f['dependants']}. Impegni residui mensili € {f['debt']}. "
                   + "Rata indicativa € " + f"{f['payment']:.2f}".replace(".", ",") + ".")
    tan = f"{f['tan']/100:.2f}".replace(".", ",")
    p["notes"] += f" TAN indicativo {tan}%."
    if f["surroga"]:
        # The 2017 mortgage is larger than today's amount being transferred.
        principal = 1000 * round(numbers["total"] * (1.25 + .03 * (int(row["id"]) % 8)) / 1000)
        f["originalPrincipal"] = euros(principal)
        p["notes"] += f" Mutuo originario del 14/04/2017 di € {f['originalPrincipal']}."
    if f["residency"] != "Italia":
        p["notes"] += " Profilo anagrafico " + f["residency"] + "."
    if f["mortgage"]:
        p["notes"] += f" Ipoteca richiesta al {f['mortgage']}%."
    if "dual" in flags:
        p["notes"] += f" Acquisto € {f['proposalLines']['F1']}, lavori € {f['proposalLines']['F2']}."


def euros(value: int) -> str:
    return f"{value:,}".replace(",", ".")


def amount(line: Record) -> int:
    return int(line["amount"].replace(".", ""))

