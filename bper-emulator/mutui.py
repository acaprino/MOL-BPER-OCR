"""Synthetic mortgage workbench. Currency amounts in the model are integer cents, rates in bp."""

from collections.abc import Iterator
from datetime import date
from decimal import Decimal
import hashlib
import json
from pathlib import Path
from random import Random

from bper_simulator_truth import available_steps
from bper_synthetic_db import (
    BRANCHES,
    BROKER,
    CONS_KEY,
    FUND_KEY,
    FUND_NAME,
    FUND_NDG,
    MORTGAGE_KEY,
    OPERATORS,
    _account_tail,
    _money,
    bstore_template,
    product_for,
)
from pef_exercises import exercises
from mutui_plan import exercise, money, qtask_values

ROOT = Path(__file__).resolve().parents[1]
DIRECTORY = ROOT / "data" / "processo-mutui"
GRAPH = DIRECTORY / "grafo.json"
VERSION = "mutui/2"
SEED = "bper-mutui-2026-12"
COUNT = 366
CAPTURE_COUNT = 48

# Weight, label, main purpose, credit code, rate purpose, evidence. Refs denote a
# comparable branch, never an assertion that the whole simulated combination was observed.
PRODUCTS = {
    "prima": (58, "Acquisto prima casa", "93", "340170", "Acquisto (Uso residenziale)", "V09"),
    "seconda": (21, "Acquisto seconda casa", "94", "340170", "Acquisto (Uso residenziale)", "V11"),
    "fondo": (44, "Prima casa CONSAP 80%", "93", "340176", "Consap Under 36", "V01"),
    "famiglia": (6, "CONSAP famiglia numerosa", "93", "340176", "Acquisto (Uso residenziale)", ""),
    "base": (8, "Prima casa CONSAP 50%", "93", "340174", "Acquisto (Uso residenziale)", ""),
    "sal": (15, "Ristrutturazione", "34", "340170", "Costruzione e Ristrutturazione", "V03"),
    "sal2": (5, "Lavori seconda casa", "33", "340170", "Costruzione e Ristrutturazione", "V03"),
    "lavori": (14, "Acquisto con lavori", "93", "340170", "Costruzione e Ristrutturazione", ""),
    "costruzione": (5, "Costruzione su terreno proprio", "32", "340170", "Costruzione e Ristrutturazione", ""),
    "green": (15, "Acquisto Green", "93", "340170", "Mutui Green", "V05"),
    "greenSal": (8, "Riqualificazione Green SAL", "34", "340170", "Green Sal", "V06"),
    "surroga": (27, "Surroga", "93", "340173", "Surroga", "V10"),
    "surrogaGreen": (5, "Surroga Green", "93", "340173", "Surroga green", ""),
    "surrogaFondo": (5, "Surroga CONSAP", "93", "340177", "Surroga Consap Under 36", ""),
    "liquidita": (9, "Liquidità ipotecaria", "24", "340170", "Liquidità", ""),
    "ripristino": (4, "Ripristino liquidità entro l’anno", "93", "340170", "Acquisto (Uso residenziale)", "V05"),
    "sostituzione": (7, "Sostituzione più liquidità", "24", "340170", "Liquidità", "V12"),
    "consolidamento": (5, "Consolidamento di prestiti", "26", "340170", "Liquidità", ""),
    "assicurato": (12, "Prima casa assicurata", "93", "340170", "Mutuo Assicurato", "V05"),
    "assicurato2": (6, "Seconda casa assicurata", "94", "340170", "Mutuo Assicurato", "V11"),
    "frontiera": (4, "Prima casa frontalieri", "93", "340175", "Frontalieri", ""),
    "nonFond": (4, "Acquisto non fondiario", "94", "340110", "Acquisto (Uso residenziale)", ""),
    "voucher": (4, "Voucher senza immobile", "93", "340170", "Acquisto (Uso residenziale)", ""),
}
WORKS = {"sal", "sal2", "lavori", "greenSal", "costruzione"}
NETWORKS = {
    "BStore": ("BMB", "B", "", [""]),
    "BStore Mediatori": ("BMB", "BM", "P013", ["Auxilia", "Rete del Levante"]),
    "Diretto": ("BMS", "", "", [""]),
    "Comparatore": ("BMS", "", "P001", ["MutuiOnline", "Facile.it", "Mutuisupermarket"]),
    "Presentatore": ("BMS", "", "U001", ["UnipolSai", "Bibanca"]),
    "Mediatore": ("BMM", "", "P004", ["WeUnit", "Più Mutui Casa", "Auxilia", "Rete del Levante"]),
    "Deroga tecnica": ("BMS", "", "", [""]),
}
# Stable identities, navigation constraints and folds of the published 800 captures.
CAPTURE = [
    ("fondo", "BStore", "LAV", "VEP", "check"),
    ("prima", "Comparatore", "ATT", "IST", "check"),
    ("lavori", "Comparatore", "ATT", "IST", "check"),
    ("seconda", "BStore", "LAV", "VEP", "check"),
    ("fondo", "Mediatore", "ATT", "IST", "check"),
    ("surroga", "Diretto", "ATT", "IST", "check"),
    ("prima", "Mediatore", "APP", "", "wait"),
    ("prima", "BStore", "ABB", "IST", "archive"),
    ("sal", "Diretto", "SOS", "IST", "compile"),
    ("liquidita", "BStore", "LAV", "PRO", "wait"),
    ("prima", "BStore Mediatori", "LAV", "DEL", "wait"),
    ("prima", "Presentatore", "LAV", "IST", "check"),
]
# First twelve documented examples (EUR, months). No progression used for the population.
EXAMPLES = [
    (105, 240),
    (122, 300),
    (139, 360),
    (156, 180),
    (173, 240),
    (190, 300),
    (207, 360),
    (89, 180),
    (106, 240),
    (123, 300),
    (140, 360),
    (157, 180),
]
# 049..060 correspond to AUD-01..12. 061 onward cover less common branches.
SPECIAL = [
    ("fondo", "BStore", "ABB", "IST", "archive"),
    ("fondo", "BStore", "ABB", "IST", "archive"),
    ("assicurato", "BStore", "LAV", "IST", "check"),
    ("seconda", "Comparatore", "LAV", "IST", "check"),
    ("prima", "Diretto", "ABB", "IST", "archive"),
    ("fondo", "Mediatore", "SOS", "IST", "compile"),
    ("prima", "Mediatore", "ABB", "IST", "wait"),
    ("prima", "Mediatore", "SOS", "IST", "compile"),
    ("sal", "BStore Mediatori", "SOS", "IST", "compile"),
    ("sal", "BStore Mediatori", "SOS", "IST", "compile"),
    ("greenSal", "BStore Mediatori", "SOS", "IST", "compile"),
    ("surroga", "BStore Mediatori", "ABB", "IST", "archive"),
    ("surroga", "Comparatore", "ATT", "IST", "check"),
    ("surrogaFondo", "Diretto", "LAV", "IST", "check"),
    ("voucher", "Diretto", "LAV", "VEP", "check"),
    ("sostituzione", "BStore", "ABB", "IST", "archive"),
    ("sal2", "Comparatore", "ATT", "IST", "check"),
    ("green", "Presentatore", "APP", "", "wait"),
    ("prima", "BStore Mediatori", "ATT", "IST", "check"),
    ("famiglia", "Diretto", "LAV", "IST", "check"),
    ("base", "Presentatore", "LAV", "IST", "check"),
    ("nonFond", "Diretto", "ATT", "IST", "check"),
    ("frontiera", "Diretto", "LAV", "IST", "check"),
    ("fondo", "BStore", "LAV", "IST", "check"),
    ("prima", "Deroga tecnica", "ATT", "IST", "check"),
    ("green", "Deroga tecnica", "LAV", "IST", "compile"),
]
# Guarantee a small floor even for rare products, independently of the seed.
# Everything else is sampled conditionally, including networks and operational stages.
RARE = [kind for kind, product in PRODUCTS.items() if product[0] < 10 or not product[-1]]
STAGES = [
    ("ATT", "IST", "check"),
    ("LAV", "VEP", "check"),
    ("LAV", "IST", "check"),
    ("LAV", "IST", "compile"),
    ("SOS", "IST", "compile"),
    ("LAV", "PRO", "wait"),
    ("LAV", "DEL", "wait"),
    ("APP", "", "wait"),
    ("ABB", "IST", "archive"),
]


def scenario(n: int, rng: Random) -> tuple[str, str, str, str, str]:
    if n <= CAPTURE_COUNT:
        return CAPTURE[(n - 1) % len(CAPTURE)]
    if n <= CAPTURE_COUNT + len(SPECIAL):
        return SPECIAL[n - CAPTURE_COUNT - 1]
    kind = rng.choices(list(PRODUCTS), [p[0] for p in PRODUCTS.values()])[0]
    slot = n - CAPTURE_COUNT - len(SPECIAL) - 1
    if slot < 2 * len(RARE):
        kind = RARE[slot // 2]
    channel = rng.choices(list(NETWORKS), [28, 12, 16, 20, 7, 16, 1])[0]
    if kind in {"surrogaFondo", "voucher", "frontiera"}:
        channel = "Diretto"
    if kind == "voucher":
        return kind, channel, "LAV", "VEP", "check"
    if kind.startswith("surroga") and "Mediator" in channel:
        channel = "Comparatore"
    return kind, channel, *rng.choices(STAGES, [21, 14, 21, 9, 8, 6, 6, 10, 5])[0]


def portion(cents: int, numerator: int, denominator: int = 100) -> int:
    return (cents * numerator + denominator // 2) // denominator


def installment(amount: int, rate: int, months: int) -> int:
    r = Decimal(rate) / 120000
    return round(amount * r / (1 - (1 + r) ** -months))


def shift(day: date, months: int) -> str:
    year, m = divmod(day.year * 12 + day.month - 1 + months, 12)
    return date(year, m + 1, day.day).strftime("%d/%m/%Y")


def finance(n: int, kind: str, rng: Random, broker: bool, has_fund: bool) -> dict:
    sal, transfer = kind in WORKS, kind.startswith("surroga")
    voucher = kind == "voucher"
    pre = rng.choice([3, 6, 6, 12, 18]) if sal else 0
    term = rng.choices([96, 120, 144, 180, 216, 240, 264, 300, 324, 360], [1, 5, 2, 11, 3, 22, 3, 17, 2, 21])[0]
    if kind in {"liquidita", "consolidamento", "sal", "sal2", "greenSal"}:
        term = rng.choice([120, 144, 180, 240])
    if n in (57, 59, 65):
        term, pre = {57: (360, 6), 59: (360, 12), 65: (120, 6)}[n]
    amount = rng.triangular(48000, 296000, 141000)
    if kind in {"liquidita", "consolidamento", "sal", "sal2", "greenSal"}:
        amount = rng.triangular(24500, 125000, 69000)
    if has_fund:
        amount = min(amount, 247500)
    unit = rng.choice([1, 50, 100, 100, 250, 500, 500, 1000, 1000])
    principal = round(amount / unit) * unit * 100
    if transfer:
        principal += rng.randint(1, 99)
    if n <= 12:
        thousands, term = EXAMPLES[n - 1]
        principal, pre = thousands * 100000, (6 if sal else 0)
    # The amount of a SAL is bounded by the works budget or the combined purchase cost.
    works = (
        rng.randint(16000, 58000) * 100
        if kind == "lavori"
        else portion(principal, rng.randint(115, 155)) if sal else 0
    )
    if n == 3:
        works = 2500000
    ratio = rng.randint(81, 98) if has_fund and kind != "base" else rng.randint(48, 79)
    if kind == "liquidita":
        ratio = rng.randint(35, 60)
    value = 0 if voucher else round(principal / ratio / 500) * 50000
    if n <= 12:
        value = principal + (2500000 if has_fund else 6200000)
    if n in (54, 72):
        value = principal - (325000 if n == 54 else 0)
    purchase = not (
        voucher
        or transfer
        or kind in {"liquidita", "sostituzione", "consolidamento"}
        or (sal and kind != "lavori")
    )
    price = (
        max(
            principal,
            value - rng.randint(0, min(16000, (value - principal) // 200 if value > principal else 0)) * 100,
        )
        if purchase
        else 0
    )
    if purchase and not has_fund and kind != "nonFond":
        price = max(price, portion(principal, 125))
    if purchase and n <= 12:
        price = value - 400000
    if n == 54:
        price = principal + 125000
    fixed = kind.startswith("assicurato") or n <= 72 or has_fund
    mode = (
        "Fisso"
        if fixed
        else rng.choices(
            [
                "Fisso",
                "Variabile",
                "Variabile Bce",
                "Variabile Protetto",
                "Misto",
                "Fisso+Opzione",
                "Variabile DF + Opzione",
            ],
            [65, 12, 5, 5, 5, 5, 3],
        )[0]
    )
    rate = 283 if n == 1 else rng.randint(259, 419) - (15 if "green" in kind.lower() else 0)
    prior = None
    if transfer or kind == "sostituzione":
        residual = principal if transfer else portion(principal, rng.randint(50, 85))
        original = 23900000 if n == 6 else portion(residual, rng.randint(114, 178))
        prior = dict(
            original=original,
            residual=residual,
            bank=rng.choice(["Credito Valsereno", "Banca Altavia"]),
            securitized=n == 61 or rng.random() < 0.22,
            years=rng.randint(3, 10),
        )
    fees = 0 if transfer else rng.choice([0, 49500, 75000, 90000, min(180000, portion(principal, 8, 1000))])
    collection = 0 if transfer else rng.choice([0, 150, 225, 275, 300])
    coverage = (
        (rng.choice([80, 85, 90]) if kind == "famiglia" else 50 if kind == "base" else 80) if has_fund else 0
    )
    tax = 0 if transfer or voucher else 200 if PRODUCTS[kind][2] in ("94", "33") else 25
    index_name = "BCE" if mode == "Variabile Bce" else "Euribor 3M" if mode.startswith("Variabile") else ""
    index_bp = {"BCE": 200, "Euribor 3M": 205, "": 0}[index_name]
    return dict(
        indexName=index_name,
        indexBP=index_bp,
        spreadBP=rate - index_bp,
        principal=principal,
        value=value,
        works=works,
        final=value + works,
        price=price,
        term=term,
        pre=pre,
        rate=rate,
        rateType=mode,
        cap=650 if mode == "Variabile Protetto" else None,
        payment=installment(principal, rate, term - pre),
        fees=fees,
        collection=collection,
        taxBP=tax,
        tax=portion(principal, tax, 10000),
        commission=portion(principal, rng.choice([1, 2])) if broker else 0,
        fire=0 if voucher else rng.randint(8900, 41000),
        cpi=portion(principal, 2) if kind.startswith("assicurato") else 0,
        mortgagePct=0 if voucher else 150 if n == 54 or (broker and rng.random() < 0.2) else 180,
        prior=prior,
        coverage=coverage,
        consap=has_fund,
        sal=sal,
        surroga=transfer,
        broker=broker,
    )


# Fictional identity components independent of the recordings, archive and data-entry corpus.
SURNAMES = (
    "VALLERIVA",
    "D'ALTOMARE",
    "DEL POGGIO",
    "SERRALUCE",
    "BELLAVALLE",
    "DELLA ROCCA",
    "NARDÒ",
    "CORTELAGO",
    "VILLABRUNA",
    "RIVAFIORE",
    "VALLINELLI",
    "PIANAFORTE",
    "CAVALVENTO",
    "TORRECALDA",
    "DI ROCCAVERDE",
    "FONTEALTA",
    "MONTELIDO",
    "RIVACHIARA",
    "D'ALBAVILLA",
    "LO SPINETO",
    "SANT'ELIA",
)
FIRST = (
    (
        "ANNA",
        "CARLA",
        "GIULIA",
        "CHIARA",
        "GIORGIA",
        "MARTA",
        "NADIA",
        "MARIA ELENA",
        "SOFIA",
        "ALICE",
        "ZOË",
        "INÈS",
    ),
    (
        "ELIA",
        "LEONARDO",
        "PIETRO",
        "GIAN PAOLO",
        "ANDREA",
        "JOSÉ",
        "DARIO",
        "LUCA",
        "MARCO",
        "DANIELE",
        "NICOLÒ",
        "OMAR",
    ),
)
JOBS = [
    "Impiegato privato",
    "Operaio specializzato",
    "Dipendente PA",
    "Sanitario",
    "Libero professionista",
    "Artigiano",
    "Autonomo forfettario",
    "Socio SNC",
    "Commerciante",
    "Pensionato",
]
STREETS = [
    "Via delle Vigne",
    "Piazza del Gelso",
    "Via dell'Antica Fornace",
    "Vicolo dei Gelsomini",
    "Corso dei Mulini",
]
REGIONS = {
    "Modena": ("MO", "Emilia-Romagna"),
    "Bologna": ("BO", "Emilia-Romagna"),
    "Roma": ("RM", "Lazio"),
    "Brescia": ("BS", "Lombardia"),
    "Pescara": ("PE", "Abruzzo"),
    "Cagliari": ("CA", "Sardegna"),
    "Torino": ("TO", "Piemonte"),
    "Firenze": ("FI", "Toscana"),
    "Catania": ("CT", "Sicilia"),
    "Parma": ("PR", "Emilia-Romagna"),
    "Genova": ("GE", "Liguria"),
}


def people(n: int, f: dict, day: date, rng: Random) -> None:
    kind = f["kind"]
    joint = n in (3, 57, 59, 60, 65, 67) or (n not in (1, 8, 49, 50, 54, 58) and rng.random() < 0.37)
    roles = ["Mutuatario"] + (["Cointestatario"] if joint else [])
    if n in (57, 58):
        roles += ["Fideiussore", "Fideiussore"]
    elif n in (59, 65) or (not f["consap"] and kind != "voucher" and n not in (1, 8) and rng.random() < 0.23):
        roles.append(
            rng.choice(["Fideiussore", "Fideiussore", "Terzo datore", "Coobbligato"])
            if n not in (59, 65)
            else "Fideiussore"
        )
    if len(roles) == 3 and roles[-1] == "Fideiussore" and rng.random() < 0.35:
        roles.append("Terzo datore")
    if n == 65:
        roles = ["Mutuatario", "Cointestatario", "Fideiussore"]
    if n == 60:
        roles = ["Mutuatario", "Cointestatario"]
    dependents = (
        {80: 3, 85: 4, 90: 5}[f["coverage"]]
        if kind == "famiglia"
        else rng.choices([0, 1, 2, 3], [48, 28, 21, 3])[0]
    )
    debts = []
    if f["prior"]:
        debts.append(dict(type="Mutuo da estinguere", balance=f["prior"]["residual"], closed=True, monthly=0))
    if kind == "consolidamento":
        left = portion(f["principal"], rng.randint(30, 60))
        for t, balance in (("Prestito auto", left), ("Prestito personale", f["principal"] - left)):
            debts.append(dict(type=t, balance=balance, closed=True, monthly=0))
    if n == 59 or rng.random() < 0.37:
        monthly = rng.randint(84, 340) * 100
        debts.append(
            dict(
                type=(
                    "Mutuo I grado BPER"
                    if n == 59
                    else rng.choice(["Prestito auto", "Cessione del quinto", "Prestito al consumo"])
                ),
                remaining=rng.randint(10, 55),
                monthly=monthly,
                closed=False,
            )
        )
    charge = f["payment"] + f["collection"] + sum(d["monthly"] for d in debts)
    target = max((160000 + dependents * 35000), portion(charge, 100, rng.randint(24, 38)))
    members, contacts = [], []
    for j, role in enumerate(roles):
        sex = rng.randrange(2)
        surname = rng.choice(SURNAMES)
        if rng.random() < 0.22:
            surname += " " + rng.choice([s for s in SURNAMES if s != surname])
        given = rng.choice(FIRST[sex])
        if rng.random() < 0.17:
            given += "-" + rng.choice([s for s in FIRST[sex] if s != given])
        if any(m["name"] == surname + " " + given for m in members):
            surname += " VALDORO"
        if n == 1 and j == 0:
            surname, given, sex = "LUCENTI", "CARLA", 0
        ndg = str(87000000 + 10 * n + j)
        young = kind in ("fondo", "surrogaFondo")
        max_age = 35 if young else min(58, 75 - f["term"] // 12)
        age = rng.randint(25, max_age) if j <= int(joint) else rng.randint(46, 70)
        job = rng.choices(JOBS, [25, 15, 12, 9, 10, 7, 9, 4, 6, 3])[0]
        if (n, j) in ((65, 0), (58, 1)):
            age, job = 64, "Pensionato"
        if not young and f["term"] <= 120 and j <= int(joint) and kind != "frontiera" and rng.random() < 0.22:
            age, job = rng.randint(62, 65), "Pensionato"
        if job == "Pensionato" and age < 62:
            job = "Dipendente PA"
        if kind == "frontiera" and not j:
            job = "Lavoratore frontaliero"
        independent = job in JOBS[4:9]
        contract = (
            "LAVORATORE AUTONOMO"
            if independent
            else (
                ""
                if job == "Pensionato"
                else "TEMPO DETERMINATO" if rng.random() < 0.12 else "TEMPO INDETERMINATO"
            )
        )
        periods = 1 if independent else 13 if job in ("Pensionato", "Dipendente PA") else rng.choice([13, 13, 14])
        share = 0.55 if joint and j == 0 else 0.45 if joint and j == 1 else 1
        monthly = (
            max(rng.randint(128000, 201000), round(target * share))
            if j <= int(joint)
            else rng.randint(152000, 325000)
        )
        annual = monthly * 12
        if annual > 4500000 and job in ("Operaio specializzato", "Dipendente PA", "Impiegato privato"):
            job = "Quadro direttivo" if annual < 7200000 else "Dirigente"
            contract = "TEMPO INDETERMINATO"
        members.append(
            dict(
                ndg=ndg,
                name=surname + " " + given,
                role=role,
                job=job,
                contract=contract,
                periods=periods,
                annual=annual,
                monthly=monthly,
                pay=portion(annual, 1, periods),
                age=age,
                employer=(
                    ""
                    if independent or not contract
                    else (
                        "Unione dei Comuni del Rio Chiaro"
                        if job == "Dipendente PA"
                        else (
                            "Centro Medico Vallenera"
                            if job == "Sanitario"
                            else rng.choice(
                                ["Servizi Vallechiara", "Officine Altariva", "Consorzio Pian del Sole"]
                            )
                        )
                    )
                ),
                since=day.year - rng.randint(1, max(1, age - (61 if not contract else 21))),
            )
        )
        contacts.append(
            dict(
                pr_01=role,
                pr_02="Persona Fisica",
                pr_03=given,
                pr_04=surname,
                pr_05=ndg,
                pr_06=str(99000000000 + 10 * n + j) if independent else "",
                pr_08="SIM" + ndg + "00000",
                pr_10=shift(date(day.year, day.month, rng.randint(1, day.day)), -age * 12 - rng.randrange(12)),
                pr_11="FM"[sex],
                pr_12="ITALIANA",
                pr_13="ITALIA",
                co_01=rng.choice(["Carta di identità", "Passaporto"]),
                co_02=shift(day, 0),
                co_03="Residenza",
                co_04=rng.choice(STREETS) + " " + str(rng.randint(2, 189)),
                co_06="",
                co_10="" if (n, j) == (3, 1) else f"cliente.{ndg}@example.invalid",
            )
        )
    income = sum(p["annual"] for p in members[: 1 + joint])
    f.update(
        people=members,
        contacts=contacts,
        debts=debts,
        dependents=dependents,
        household=1 + joint + dependents,
        income=income,
        dti=portion(charge, 120000, income),
        joint=joint,
    )


def _portfolio(p: dict, day: date, rng: Random) -> None:
    """Distinguish other lenders, accounts to settle and active lines on our own books."""
    f = p["flow"]
    owners = [
        s for s in f["people"] if f["property"] and s["role"] in {"Mutuatario", "Cointestatario", "Terzo datore"}
    ]
    shares = {0: (), 1: (100,), 2: (50, 50), 3: (40, 40, 20)}[len(owners)]
    f["owners"] = [dict(ndg=s["ndg"], share=share) for s, share in zip(owners, shares, strict=True)]
    for j, d in enumerate(f["debts"], 1):
        key = "E" + str(j)
        tail = _account_tail(p["key"], key)
        d.update(id=key, ndg=p["ndg"], account="EST-" + p["number"] + "-" + tail)
        if d["closed"]:
            d["bank"] = f["prior"]["bank"] if f["prior"] else rng.choice(["Finanza Arco", "Credito Valsereno"])
            continue
        first = d["type"] == "Mutuo I grado BPER"
        d["bank"] = "BPER" if first else rng.choice(["BPER", "Finanza Arco", "Banca Altavia"])
        if d["bank"] == "BPER":
            d["account"] = f"034 {p['branch']} 0017 {tail}"
        d["rate"] = 235 if first else rng.randint(410, 835)
        monthly_rate = Decimal(d["rate"]) / 120000

        def balance(months: int) -> int:
            return round(d["monthly"] * (1 - (1 + monthly_rate) ** -months) / monthly_rate)

        d.update(balance=balance(d["remaining"]), due=shift(day, d["remaining"]))
        if first:
            # The registered mortgage covers the original loan, not just the current balance.
            d.update(original=balance(240), security=portion(balance(240), 180))


def estate(n: int, f: dict, rng: Random) -> None:
    if not f["value"]:
        f.update(properties=[], property="", origin="", energy="", estateValue=0)
        return
    origin = rng.choices(
        ["Compravendita", "Successione", "Donazione", "Asta", "Accollo", "Divisione"], [66, 12, 7, 5, 5, 5]
    )[0]
    if f["consap"] and origin == "Asta":
        origin = "Compravendita"
    if f["kind"] == "costruzione":
        origin = "Terreno di proprietà"
    if f["kind"] == "ripristino":
        origin = "Compravendita entro 12 mesi"
    if n == 50:
        extras = ["C6", "C6"]
    elif n == 59:
        extras = ["C6"]
    else:
        extras = rng.choices([[], ["C6"], ["C2"], ["C6", "C2"], ["C7"]], [45, 25, 15, 11, 4])[0]
    category = "T" if f["kind"] == "costruzione" else rng.choice(["A2", "A2", "A3", "A4", "A7"])
    address = rng.choice(STREETS) + " " + str(rng.randint(1, 190)) + rng.choice(["", "", "", "/B", " int. 5"])
    plot = rng.randint(50, 1900)
    sheet = 13 if n == 1 else rng.randint(3, 260)
    sub = rng.randint(1, 40)
    shares = [rng.randint(3, 9) for _ in extras]
    amounts = [portion(f["value"], s) for s in shares]
    rows = []
    for j, (cat, cents) in enumerate(zip([category, *extras], [f["value"] - sum(amounts), *amounts])):
        rows.append(
            dict(
                im_01=j + 1,
                im_02="Italia",
                im_03=f["province"],
                im_04=f["town"],
                im_05=address,
                im_06="Terreni" if cat == "T" else "Fabbricati",
                im_08=sheet,
                im_09=plot,
                im_10=sub + j,
                im_12=cat,
                im_13="Pertinenza" if j else "Residenziale",
                im_14=_money(cents),
                im_15=rng.randint(8, 31) if j else rng.randint(55, 178),
                im_16=origin if not j else "Pertinenza dell’unità 1",
            )
        )
    f.update(
        properties=rows,
        property=str(7701000 + n),
        origin=origin,
        energy=rng.choice(
            ["A2", "A3", "A4", "B"] if "green" in f["kind"].lower() else ["B", "C", "D", "E", "F", "G"]
        ),
        estateValue=f["value"] + (1280000 if n == 59 else 0),
    )


def credit(n: int, p: dict, f: dict, day: date, rng: Random) -> None:
    """F1 and any works tranche are new capital. Existing debt is tracked apart."""
    purpose, code = PRODUCTS[f["kind"]][2:4]
    labels = {
        "340176": "M.CONSAP >=80%",
        "340174": "M.CONSAP 50%",
        "340177": "SURROGA CONSAP",
        "340173": "M. SURROGA",
        "340175": "M. FRONTALIERI",
        "340110": "NON FONDIARIO",
    }
    label = labels.get(code, "M. SAL" if f["sal"] else "M.FOND.PRIVATI")
    f.update(purpose=purpose, creditCode=code)
    lines = [f["principal"]]
    if f["kind"] == "lavori" and n != 3:
        works = min(portion(f["principal"], 27), portion(f["works"], 70))
        lines = [f["principal"] - works, works]
    for j, cents in enumerate(lines, 1):
        key = "F" + str(j)
        name = "M. LAVORI" if j == 2 else label
        p["fidi"].append(
            dict(
                id=key,
                account=f"034 {p['branch']} 0017 {_account_tail(p['key'],key)}",
                description=name,
                due=shift(day, f["term"]),
                amount=_money(cents),
                operation="Deliberato" if p["state"] == "APP" else "In Lavoraz.",
                tooltip=f"{code} - {name} · {p['scenario'].upper()}",
                tooltipField=CONS_KEY if code == "340176" else None,
            )
        )
    groups = []
    for j, cents in enumerate(lines, 1):
        if not f["mortgagePct"]:
            continue
        second = n == 59
        groups.append(
            (
                j,
                "IPOTECA II GR." if second else "IPOTECA I GR.",
                portion(cents, f["mortgagePct"]),
                "56-IPOTECA DI SECONDO GRADO" if second else "55-IPOTECA DI PRIMO GRADO",
                None if second else MORTGAGE_KEY,
                "",
            )
        )
    if f["consap"]:
        guarantee = "456" if n == 49 or f["kind"] == "famiglia" else "458" if f["coverage"] == 50 else "457"
        title = {"457": "DR SOSTEGNI BIS", "456": "L. BILANCIO 2024", "458": "FONDO ORDINARIO"}[guarantee]
        where = 0 if n == 1 else 1 if n == 13 else rng.randrange(2)
        groups.insert(
            where,
            (
                1,
                "CONSAP DR BIS" if guarantee == "457" else "CONSAP " + guarantee,
                portion(f["principal"], f["coverage"]),
                guarantee + "-IMP. FID. F.DO 1 CASA " + title,
                FUND_KEY if guarantee == "457" else None,
                FUND_NDG + " " + FUND_NAME,
            ),
        )
    for person in f["people"]:
        if person["role"] == "Fideiussore":
            groups.append(
                (
                    1,
                    "FID LIM INATTO",
                    portion(lines[0], rng.choice([30, 50, 100])),
                    "FIDEIUSSIONE LIMITATA",
                    None,
                    person["ndg"] + " " + person["name"],
                )
            )
        if person["role"] == "Terzo datore":
            groups[0] = (*groups[0][:-1], person["ndg"] + " " + person["name"])
    p["guarantees"] = [
        dict(
            id=f"G{j}",
            creditId=f"F{line}",
            description=desc,
            amount=_money(cents),
            operation="Deliberata" if p["state"] == "APP" else "Nuova / In Lavoraz.",
            tooltip=tip,
            tooltipField=field,
            ndgName=who,
        )
        for j, (line, desc, cents, tip, field, who) in enumerate(groups, 1)
    ]
    p["guaranteeTotal"] = _money(sum(row[2] for row in groups))
    p["creditTotal"] = _money(f["principal"])


def documents(n: int, f: dict, rng: Random) -> None:
    required = ["Domanda di mutuo", "Preventivo MutuiOnline", "Simulazione della rata"]
    if f["property"]:
        required.extend(["Visura catastale", "Perizia", "Planimetria"])
    if f["price"]:
        required.append("Preliminare" if f["kind"] != "ripristino" else "Rogito")
    if f["sal"]:
        required += ["Preventivo lavori", "Prima erogazione SAL"]
    if f["consap"]:
        required += ["ISEE", "Domanda Fondo prima casa"]
    if f["broker"]:
        required.append("Mandato mediatore")
    if f["channel"] == "Deroga tecnica":
        required.append("Mail di deroga tecnica")
    if f["prior"]:
        required.extend(["Conteggio estintivo", "Atto originario"])
        if f["prior"]["securitized"]:
            required.append("Avviso di cessione")
    if f["origin"] in ("Donazione", "Successione", "Asta", "Accollo"):
        required.append("Atto di provenienza")
    if "green" in f["kind"].lower():
        required.append("APE")
    rows = []
    for j, person in enumerate(f["people"]):
        proof = (
            "Redditi PF"
            if person["periods"] == 1
            else "Cedolino pensione" if not person["contract"] else "Busta paga"
        )
        for title in ["Documento di identità", "CaReN", proof] + (required if not j else []):
            rows.append(dict(ndg=person["ndg"], type=title, state="presente"))
    if n in (3, 9, 58):
        missing = {3: "Prima erogazione SAL", 9: "Preventivo lavori", 58: "Contratto di locazione garante"}[n]
        if n == 58:
            rows.append(dict(ndg=f["people"][1]["ndg"], type=missing, state="mancante"))
        else:
            next(r for r in rows if r["type"] == missing)["state"] = "mancante"
    elif n > 72 and f["status"] in ("check", "compile") and rng.random() < 0.23:
        row = rng.choice([r for r in rows if r["type"] not in ("Domanda di mutuo", "Preventivo MutuiOnline")])
        row["state"] = rng.choice(["mancante", "mancante", "incompleto", "scaduto"])
    f["documents"] = rows
    f["documentationComplete"] = all(r["state"] == "presente" for r in rows)


def notes(n: int, p: dict, f: dict, rng: Random) -> str:
    if p["evidence"] and f["purpose"] in ("93", "94"):
        head = bstore_template(
            fics=f["fics"],
            proposal=f["proposal"],
            appraisal=_money(f["value"], decimals=True) + " €",
            property_cents=f["value"],
            home="SECONDA" if f["purpose"] == "94" else "PRIMA",
            requested_cents=f["principal"],
            property_code=f["property"],
        )
    else:
        head = rng.choice(
            [
                "FICS {0} · DESK {1}\n",
                "Rif. proposta {1}, finanziamento {0}.\n",
                "Finanziamento {0}. Pratica collegata alla proposta {1}.\n",
            ]
        ).format(f["fics"], f["proposal"])
    body = [f"{p['scenario']}. Richiesti € {p['creditTotal']} in {f['term']} mesi."]
    if f["property"]:
        body.append(f"{f['town']}, scheda {f['property']}. Stima € {_money(f['value'])}.")
    if f["prior"]:
        body.append(f"Debito residuo € {_money(f['prior']['residual'])} presso {f['prior']['bank']}.")
    if f["sal"]:
        body.append(f"Lavori € {_money(f['works'])}. SAL con {f['pre']} mesi di preammortamento.")
    if f["broker"]:
        body.append(f"Mandato {f['producer']['name']}, compenso € {_money(f['commission'])}.")
    if f["indexName"]:
        body.append(
            f"TAN iniziale {_money(f['rate'],decimals=True)}% ({f['indexName']} più spread {_money(f['spreadBP'],decimals=True)}%)."
        )
    if n == 8:
        body.append("Richiesta Fondo da riesaminare. Linea CONSAP assente, pratica abbandonata.")
    if rng.random() < 0.55:
        body.extend(f"{x['name']} — {x['job'].lower()}, netto annuo € {_money(x['annual'])}." for x in f["people"])
    if rng.random() < 0.35:
        body.extend(
            f"{d['type']}, residuo € {_money(d['balance'])}. "
            + ("Estinzione contestuale." if d["closed"] else "Rata in essere € " + _money(d["monthly"]) + ".")
            for d in f["debts"]
        )
        body.append(
            f"Rata iniziale € {_money(f['payment'],decimals=True)} oltre spese di incasso. "
            f"Verificare gli impegni su {f['household']} componenti, di cui {f['dependents']} a carico."
        )
    return head + rng.choice([" ", "\n", "\n\n"]).join(body)


def case(index: int, seed: str = SEED, graph: dict | None = None) -> dict:
    n = index + 1
    if not 1 <= n <= COUNT:
        raise ValueError("Indice fuori dal catalogo")
    rng = Random(f"{VERSION}/{seed}/{n}")
    kind, channel, state, phase, status = scenario(n, rng)
    _, label, _, code, purpose, video = PRODUCTS[kind]
    _, evidence, agreement, names = NETWORKS[channel]
    broker = channel in ("Mediatore", "BStore Mediatori")
    firm = rng.choice(names) if n != 53 else "Rete del Levante"
    if firm == "Bibanca":
        agreement = "F004"
    producer = (
        dict(
            name=firm,
            code=str(89670000 + sorted({x for _, _, _, lst in NETWORKS.values() for x in lst}).index(firm)),
        )
        if firm
        else None
    )
    product = BROKER if broker else "BPI Mutui"
    type_code, long_name = product_for(product, evidence)
    branch, office, town = rng.choice(BRANCHES)
    province, region = REGIONS[town]
    operator, user, unit = rng.choice([u for u in OPERATORS if "MUTUI" in u[2]])
    day = date(rng.choice([2025, 2026]), rng.randint(1, 11), rng.randint(1, 28))
    f = finance(n, kind, rng, broker, code in ("340174", "340176", "340177"))
    f.update(
        serial=n,
        kind=kind,
        channel=channel,
        agreement=agreement,
        producer=producer,
        task=str(7810000 + n),
        proposal=str(8807100 + n),
        fics=f"017/{6801000+n}",
        status=status,
        town=town,
        region=region,
        province=province,
        ratePurpose=purpose,
        source={3: "V03", 5: "V08", 7: "V07", 8: "V05", 12: "V02", 67: "V04"}.get(n, video or None),
        split=(
            ("addestramento", "addestramento", "validazione", "controllo")[(n - 1) // 12]
            if n <= 48
            else "esercizio"
        ),
        priceTerm=f["term"] if n == 57 else f["term"] - f["pre"],
        priceRate="" if n == 51 else f["rateType"],
        reason="Rinuncia del cliente" if state == "ABB" else "Integrazione documentale" if state == "SOS" else "",
    )
    if n == 8:
        label = "Riesame garanzia"
    if kind == "famiglia":
        label += " " + str(f["coverage"]) + "%"
    people(n, f, day, rng)
    estate(n, f, rng)
    lead = f["people"][0]
    subjects = [
        dict(
            ndg=x["ndg"],
            name=x["name"],
            role={
                "Mutuatario": "Richiedente",
                "Cointestatario": "Cointestazione",
                "Fideiussore": "Nuovo Garante/nuovo Datore Di Pegno",
            }.get(x["role"], x["role"]),
        )
        for x in f["people"]
    ]
    if f["consap"]:
        subjects.append(dict(ndg=FUND_NDG, name=FUND_NAME, role="Nuovo Garante/nuovo Datore Di Pegno"))
    created = shift(day, 0)
    p = dict(
        key=f"mutui-{n:03}",
        ndg=lead["ndg"],
        name=lead["name"],
        number=str(88000000 + n),
        scenario=label,
        branch=branch,
        branchName=office,
        abi="5387",
        assignee=operator,
        assigneeName=unit,
        operatorId=operator,
        operatorName=user,
        officeCode="09001",
        noteAuthor=user,
        type=product,
        typeCode=type_code,
        typeName=long_name,
        state=state,
        phase=phase,
        date=created,
        created=created,
        assigned=created,
        evidence=evidence,
        evidenceTooltip="Origination BSTORE" if evidence == "B" else "",
        subjects=subjects,
        fidi=[],
        role="sintetica",
        scheda=None,
        flow=f,
    )
    _portfolio(p, day, Random(f"{VERSION}/{seed}/{n}/portfolio"))
    credit(n, p, f, day, rng)
    documents(n, f, rng)
    f["attribute"] = "CONSAP" if f["consap"] else "VOUCHER" if kind == "voucher" else ""
    f["allowMissing"] = n == 3
    if 49 <= n <= 60:
        f["source"] = "V05" if n <= 52 else "V06"
    f["journal"] = []
    if n in (52, 56):
        f["journal"].append(
            dict(
                type="Note Arad" if n == 52 else "Note al deliberante",
                text="Ristrutturazione" if n == 52 else "Abitazione non principale",
            )
        )
    if n == 60:
        f["prior"]["secondRole"] = "Fideiussore"
    if n == 58:
        f["people"][1]["rent"] = 61000
    cost = f["price"] + f["works"]
    f["equity"] = money(max(0, cost - f["principal"])) if cost else ""
    p["notes"] = notes(n, p, f, rng)
    p["availableSteps"] = available_steps(p)
    f["values"] = qtask_values(p, day)
    ex = p["exercise"] = exercise(p, graph or read_graph())
    if state in ("ABB", "SOS") and (ex["anomalies"] or ex["exceptions"]):
        f["reason"] = ex["expected"]["action"].split(".")[0]
    return p


def read_graph() -> dict:
    return json.loads(GRAPH.read_text(encoding="utf-8"))


def generate(seed: str = SEED) -> Iterator[dict]:
    graph = read_graph()
    for i in range(COUNT):
        yield case(i, seed, graph)


def _expand(graph: dict) -> None:
    """Keep the original capture labels stable. Resolve UI routes only for the workbench."""
    spec = graph["execution"]
    nodes = graph["nodes"]
    nodes.update(spec.pop("nodes"))
    for key, instructions in spec.pop("instructions").items():
        nodes[key].update(instructions)
    for key, sources in spec.pop("additional_sources").items():
        nodes[key]["sources"].extend(sources)
    edges = {e["id"]: e for e in graph["edges"]}
    rules = graph["reconciliation"]
    if spec["requirements"].keys() != rules.keys():
        raise ValueError("Classificazione campi incompleta")
    for key, (requirement, when) in spec.pop("requirements").items():
        rules[key].update(requirement=requirement, when=when)
    # Workbench controls have a separate namespace from the 269 domain fields.
    groups = [{"from": k, "to": v} for k, v in spec.pop("routes").items()] + spec.pop("shared")
    for group in groups:
        for src in group["from"].split():
            for dst in group["to"].split():
                key = f"{src}>{dst}"
                if key in edges or src == dst:
                    continue
                if src not in nodes or dst not in nodes:
                    raise ValueError(f"Percorso sconosciuto: {key}")
                edges[key] = dict(id=key, src=src, dst=dst, action="Apri " + nodes[dst]["title"],
                                  condition="", effect="", evidence="simulato", sources=[])
    # Consecutive windows of one case give a route for consulting a source, never a save.
    for src, destinations in spec.pop("switches").items():
        for dst in destinations.split():
            key = f"{src}>{dst}"
            if key in edges or src not in nodes or dst not in nodes:
                raise ValueError(f"Cambio finestra ambiguo: {key}")
            edges[key] = dict(id=key, src=src, dst=dst, action="Passa a " + nodes[dst]["title"],
                              condition="", effect="", evidence="successione_indicizzata", sources=[])
    for overrides, attribute in [("actions", "action"), ("guards", "condition"), ("effects", "effect")]:
        for key, value in spec.pop(overrides).items():
            edges[key][attribute] = value
    graph["edges"] = list(edges.values())


def workflow(*, capture_only: bool = False, operational: bool = False) -> dict:
    """Serve the versioned snapshot, never derive a different case for a second application."""
    graph = read_graph()
    release = json.loads((DIRECTORY / "copertura.json").read_text(encoding="utf-8"))
    data = (DIRECTORY / "casi.jsonl").read_bytes()
    if (release["version"], release["seed"], release["sha256"]) != (
        VERSION,
        SEED,
        hashlib.sha256(data).hexdigest(),
    ):
        raise ValueError("Catalogo mutui alterato o di versione diversa. Eseguire mutui_check.py")
    cases = [json.loads(line) for line in data.splitlines()]
    if len(cases) != COUNT:
        raise ValueError("Catalogo mutui incompleto")
    if not capture_only:
        graph["exercises"] = exercises()
    if operational:
        # The PEF sandbox has independent state and only the original navigation routes.
        if not capture_only:
            graph["exerciseGraph"] = {k: v for k, v in read_graph().items() if k != "execution"}
        _expand(graph)
    else:
        graph.pop("execution")
    return dict(
        graph,
        version=VERSION,
        seed=SEED,
        captureCount=CAPTURE_COUNT,
        cases=cases[:CAPTURE_COUNT] if capture_only else cases,
    )
