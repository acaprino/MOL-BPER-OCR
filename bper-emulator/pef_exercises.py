"""Structured local PEF exercises. They never enter either frozen capture catalogue."""
import csv
import json
from pathlib import Path
from typing import Any

from pef_scenarios import annotate, euros as _money, scenarios, terms
from bper_simulator_truth import available_steps
from bper_synthetic_db import (BRANCHES, BROKER, CONS_KEY, FUND_KEY, FUND_NAME, FUND_NDG,
                               MORTGAGE_KEY, bstore_template, product_for)

SOURCE = Path(__file__).resolve().parents[1] / "data/processo-mutui/pratiche-pef.csv"
NAMES = "ANITA BRUNO CHIARA DAVIDE EMMA FABIO GIORGIA IVANO LEA MARCO NADIA PAOLO".split()
SURNAMES = "BELFIORE CARMINI DOMIZI ERBETTI FALCONE GIOVELLI LINETTI MONTANI NOVELLI OLMETTI PONTINI RAVINI SARTORI TOSELLI VENTURI".split()
RATES = {"PROMO": "275", "GREEN": "290", "CU36TF": "310", "BCE": "085", "CAP": "125"}
ROLES = {"garante": "Garante", "garantePensione": "Garante", "datore": "Terzo datore d’ipoteca"}
PROFILES = {
    "dipendente": "Impiegato imprese private", "pubblico": "Dipendente pubblico",
    "pensione": "Pensionato", "garantePensione": "Pensionato", "garante": "Lavoratore dipendente",
    "esente": "Redditi esenti", "socio": "Socio d’impresa", "autonomo": "Autonomo in regime semplificato",
    "forfettario": "Autonomo in regime forfettario", "frontaliere": "Lavoratore frontaliere",
    "agricolo": "Imprenditore agricolo", "misto": "Lavoro dipendente e autonomo", "datore": "Proprietario",
}
FUND_PRODUCTS = {"456": "CONSAP L. BIL. 2024", "457": "CONSAP DR BIS", "458": "FONDO PRIMA CASA"}
PRODUCTS = {"340176": "M.CONSAP >=80%", "340174": "M.CONSAP 50%", "340177": "SURROGA CONSAP",
            "340173": "SURROGA ATTIVA", "340110": "NON FONDIARIO", "340175": "M.FRONTALIERI"}
Record = dict[str, Any]


def _members(i: int, labels: str, share: int) -> list[Record]:
    members = []
    for pos, job in enumerate(labels.split("+")):
        name = f"{SURNAMES[(i + 2*pos) % len(SURNAMES)]} {NAMES[(i//len(SURNAMES) + 3*pos) % len(NAMES)]}"
        members.append(dict(ndg=str(85200000 + i*10 + pos), name=name, role=ROLES.get(job, "Richiedente"),
                            profile=job, profession=PROFILES[job], income=1350 + (i*327 + 180*pos) % 2050))
    applicants = [r for r in members if r["role"] == "Richiedente"]
    if len(applicants) > 1:
        members.insert(0, dict(ndg=str(85100000+i), name=", ".join(r["name"] for r in applicants),
                               role="Cointestazione", profile="joint"))
    if share:
        members.append(dict(ndg=FUND_NDG, name=FUND_NAME, role="Garante Fondo Prima Casa", profile="fund"))
    return members


def _exercise(row: dict[str, str]) -> Record:
    i = int(row["id"])
    options = set(row["opzioni"].split())
    channel, evidence = row["tipo"], row["evidenza"]
    broker = evidence == "BM" or channel == "BMM"
    kind = BROKER if broker else "BPI Mutui"
    product = product_for(kind, evidence)
    if not product or channel != product[0]:
        raise ValueError(f"Unknown distribution channel in {row['id']}")
    share, mortgage, term = (int(row[k]) for k in ("fondo", "ipoteca", "mesi"))
    people = _members(i, row["profili"], share)
    lead = people[0]
    branch, office, town = BRANCHES[(i*5) % len(BRANCHES)]
    year = 2026 if i >= 24 else 2025
    month = 11 if i == 24 else 9
    created = f"{1+i%21:02}/{month:02}/{year}"
    due = f"{28:02}/{month:02}/{year+term//12}"
    total = 78000 + i*13000 % 160000
    value = total + (23000 if share else 55000)
    capital = [total-31000,31000] if "dual" in options else [total]
    works = (31000 if "dual" in options else 35000 + 1000*i) if "sal" in options else None
    numbers = terms(row, people) if "variant" in row else None
    if numbers:
        branch, office, town = numbers["branch"]
        term, total, works, value = (numbers[k] for k in ("term", "total", "works", "value"))
        capital = [total-works, works] if "dual" in options else [total]
        created = numbers["created"].strftime("%d/%m/%Y")
        due = numbers["assigned"].replace(day=28, year=year+term//12).strftime("%d/%m/%Y")
    categories = row["beni"].split("+") if row["beni"] else []
    # The first asset carries the balance, so the appraisal matches the sum of its parts.
    parts = [14000 if tag.startswith("C") else 35000 for tag in categories[1:]]
    assets = [dict(code=str(7600000+i*10+j), category=tag, sub=j+1, value=amount)
              for j, (tag, amount) in enumerate(zip(categories, [value-sum(parts), *parts]))]
    expected = {0:"", 50:"458", 80:"457", 85:"456", 90:"456"}[share]
    fund_code = "456" if "wrongFund" in options else expected
    description = PRODUCTS.get(row["fido"], "M.FOND.PRIVATI")
    fidi, guarantees = [], []
    def guarantee(credit: str, label: str, amount: int, tooltip: str, field: str | None = None,
                  holder: Record | None = None) -> None:
        guarantees.append(dict(id=f"G{len(guarantees)+1}", creditId=credit, description=label,
                               amount=_money(amount), operation="Nuova / In Lavoraz.", tooltip=tooltip,
                               tooltipField=field, ndgName=f"{holder['ndg']} {holder['name']}" if holder else ""))
    for j, amount in enumerate(capital, 1):
        key = f"F{j}"
        title = description if j == 1 else "LAVORI A SAL"
        operation = {"ABB":"Abbandonata", "APP":"Attivo"}.get(row["stato"],
                    {4:"In Carico", 8:"Nuova Finanza", 20:"Richiesta"}.get(i, "In Lavoraz."))
        if numbers and row["stato"] == "RESP":
            operation = "Respinta"
        code = row["fido_pef"] or row["fido"]
        text = {"451": "IMP. MUTUO FONDIARIO PRIVATI", "3018": "MUTUI IPOT.ACQ.CASA AB.PRINC."}.get(code, title)
        fidi.append(dict(id=key, account=f"034 {branch} 0017 {97110000+10*i+j}",
                         description=title, amount=_money(amount), due=due, operation=operation,
                         tooltip=f"{code} - {text}",
                         tooltipField=CONS_KEY if share >= 80 and "transfer" not in options else None))
        if mortgage:
            second = "second" in options
            guarantee(key, "IPOTECA II GR." if second else "IPOTECA I GR.", amount*mortgage//100,
                      "IPOTECA DI SECONDO GRADO" if second else (row["ipoteca_pef"] or "55")+"-IPOTECA DI PRIMO GRADO",
                      None if second else MORTGAGE_KEY, next((p for p in people if p["profile"] == "datore"), None))
    if share:
        name = FUND_PRODUCTS[fund_code]
        guarantee("F1", name, total*share//100, f"{fund_code} - {name}",
                  FUND_KEY if fund_code == "457" else None, people[-1])
        guarantees[-1]["fundCode"] = fund_code
        if i % 2:
            guarantees.reverse()
            for j, g in enumerate(guarantees, 1):
                g["id"] = f"G{j}"
    for member in people:
        if member["role"] == "Garante":
            guarantee("F1", "FID LIM INATTO", total//2, "49-FIDEJUSSIONE SOLIDALE LIMITATA IN ATTO", holder=member)
    existing = []
    if options & {"transfer", "replace", "consolidate", "second", "assumption", "substitution"}:
        balances = [total-18000,18000] if "consolidate" in options else [
            total - 30000 if "replace" in options else 61000 if "second" in options else total]
        existing = [dict(id=f"E{n+1}", ndg=lead["ndg"], account=str(90600000+10*i+n),
                         product="Mutuo in essere" if "second" in options else "Mutuo in estinzione",
                         due=f"30/09/{year+12}", amount=_money(amount)) for n,amount in enumerate(balances)]
    else:
        balances = []
    proposal = str(8940000+i)
    fics = f"017/{6930000+i}"
    if numbers:
        fics = "017/" + fidi[0]["account"][-7:]
    property_code = assets[0]["code"] if assets else ""
    rate = "290" if "green" in options and works else RATES.get(row["tasso"], "330")
    if numbers:
        rate = f"{numbers['spread'] or numbers['rate']:03}"
    rate_type = {"BCE":"Variabile BCE", "CAP":"Variabile con CAP"}.get(row["tasso"],"FISSO")
    if "rateType" in row:
        rate_type = row["rateType"]
    note = bstore_template(fics=fics, proposal=proposal, appraisal=_money(value)+",00 €",
                           property_cents=value*100, home="SECONDA" if row["finalita"] in {"94","33"} else "PRIMA",
                           requested_cents=total*100, property_code=property_code) if evidence else (
        f"Finanziamento FICS {fics}. Proposta {proposal}.\n")
    product_name = row["variante"].split(" · ")[0]
    if i == 24:
        product_name = "Mutuo sostituzione + liquidità tasso fisso"
    if "wrongFund" in options and not numbers:
        product_name = "Prima casa CONSAP Under 36"
    if "error" in options:
        product_name = "Surroga"
    rate_label = rate_type if row["tasso"] in {"FISSO","BCE","CAP"} else f"{rate_type} {row['tasso']}"
    note += f"{product_name.upper()}\nImporto richiesto € {_money(total)},00 in {term} mesi. {rate_label}."
    if row["rete"]:
        note += f"\nRete esterna {row['rete']}." + (f" Accordo {row['accordo']}." if row["accordo"] else "")
    if assets:
        note += f"\nImmobile a {town}. Perizia € {_money(value)},00. Unità " + ", ".join(
            f"{a['category']} sub. {a['sub']}" for a in assets) + "."
    if works:
        note += f"\nLavori € {_money(works)},00. Preammortamento {row['preamm']} mesi. Valore finale € {_money(value+works)}."
    if share:
        note += f"\nFondo prima casa {share}%. Linea di garanzia {expected if numbers else fund_code}."
    if "transfer" in options:
        note += f"\nCapitale residuo € {_money(total)}. Richiesta portabilità."
    if "cpi" in options:
        note += "\nMUTUO ASSICURATO. CPI separata dalla polizza incendio."
    if "substitution" in options:
        note += f"\nEstinzione € {_money(total)} senza nuova liquidità."
    if "replace" in options:
        note += f"\nEstinzione € {_money(total-30000)}. Liquidità € 30.000."
    note += "\n" + " · ".join(f"{r['role']} {r['name']} ({r['profession']}), netto € {_money(r['income'])}"
                               for r in people if "income" in r)
    status = row["incarico"] or None
    p = dict(key=f"pef-{i:03}", ndg=lead["ndg"], name=lead["name"], number=str(89000000+i),
             scenario=row["variante"], region="MD-DIREG" if i==24 else "", area="RE-AREA" if i==24 else "",
             branch=branch, branchName=office, abi="5387",
             operatorId="901500", assignee="901500", assigneeName="BPI MUTUI", officeCode="09001",
             operatorName="Nora Bellariva", noteAuthor="Nora Bellariva", role="sintetica", scheda=None,
             type=kind, typeCode=channel, typeName=product[1], state=row["stato"], phase=row["fase"],
             date=created, created=created, assigned=created, evidence=evidence,
             decision=f"{5+i%21:02}/{month:02}/{year}" if row["stato"] in {"ABB","APP"} else "",
             vat=str(99000000000+i+48),
             evidenceTooltip={"B":"Origination BSTORE","BM":"Origination BSTORE Mediatori"}.get(evidence,""), subjects=people, notes=note,
             fidi=fidi, guarantees=guarantees, creditTotal=_money(total if fidi else 0),
             guaranteeTotal=_money(sum(int(g["amount"].replace(".","")) for g in guarantees)),
             existingCredits=existing, existingTotal=_money(sum(balances)),
             flow=dict(exercise=True, source=row["video"] or None, start=row["inizio"] or None, split=None,
                       end=row["fine"] or None, outcome=row["esito"] or None,
                       network=row["rete"], agreement=row["accordo"], productName=product_name,
                       check=row["controllo"], flags=sorted(options), rateType=rate_type, rateCode="" if "rateType" in row else row["tasso"],
                       rate=rate, broker=broker, serial=i+48, fics=fics, proposal=proposal, term=term, town=town,
                       amount=_money(total), assets=assets, property=property_code, value=value if assets else None,
                       voucher="voucher" in options, works=works, pre=int(row["preamm"]), sal="sal" in options,
                       purchase=row["finalita"] in {"19","21","93","94"} and not options &
                           {"transfer","voucher","restore","assumption"},
                       purpose=row["finalita"], creditCode=row["fido"], mortgage=mortgage, fundShare=share,
                       fundCode=fund_code, expectedFund=expected, consap=bool(share), surroga="transfer" in options,
                       status=status, task=str(7930000+i) if status else None,
                       reason=row["esito"] if row["stato"] in {"ABB","SOS"} else ""))
    if numbers:
        operator_id, operator, desk = numbers["operator"]
        p.update(operatorId=operator_id, assignee=operator_id, assigneeName=desk, operatorName=operator,
                 noteAuthor=operator, assigned=numbers["assigned"].strftime("%d/%m/%Y"),
                 decision=numbers["end"].strftime("%d/%m/%Y") if p["state"] in {"APP", "RESP", "ABB"} else "")
        annotate(p, row, numbers)
    if i == 22:
        # A distinct synthetic relationship office guards against reading the header's Filiale.
        p["relationshipBranch"] = " - ".join(BRANCHES[(i*5+1) % len(BRANCHES)][:2])
    if "blocked" in options:
        p["pages"] = ["elenco","soggetti"]
    p["availableSteps"] = available_steps(p)
    return p


def exercises() -> list[Record]:
    with SOURCE.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    return [_exercise(row) for row in [*rows, *scenarios(rows)]]


def export_catalogue() -> str:
    """One reproducible machine-readable oracle per case, independent of browser session edits."""
    records = []
    for p in exercises():
        f = p["flow"]
        if not f.get("generated"):
            continue
        record = dict(id=p["key"], numero=p["number"], origine="simulata", modello=f["template"],
                      percorso=f"/?percorso=p1&caso={p['key']}", canale=p["typeCode"], prodotto=p["scenario"],
                      stato=p["state"], fase=p["phase"], incarico=f["status"], controllo=f["testCode"],
                      atteso=f["check"], ndg=p["ndg"], soggetti=p["subjects"], immobili=f["assets"],
                      richiesta=dict(fics=f["fics"], codice=f["creditCode"], finalita=f["purpose"],
                                     importo=f["amount"], mesi=f["term"], preammortamento=f["pre"],
                                     tipo_tasso=f["rateType"], tan_punti_base=f["tan"], spread_punti_base=f["spread"],
                                     capitale_originario=f.get("originalPrincipal"),
                                     spese_istruttoria=f["fees"], lavori=f["works"], sal=f["sal"], rata=f["payment"], reddito=f["income"],
                                     impegni=f["debt"], rapporto_percentuale=f["burden"]),
                      fidi_iniziali={c["id"]: c["amount"] for c in p["fidi"]},
                      garanzie_iniziali=[{k: g[k] for k in ("id", "creditId", "description", "amount")}
                                         for g in p["guarantees"]],
                      fidi_attesi=f["proposalLines"], ipoteca_percentuale=f["mortgage"],
                      fondo_atteso=f["expectedFund"], da_integrare=f.get("missingDocument"))
        records.append(json.dumps(record, ensure_ascii=False, separators=(",", ":")))
    return "\n".join(records) + "\n"


if __name__ == "__main__":
    SOURCE.with_name("collaudo-pef.jsonl").write_text(export_catalogue(), encoding="utf-8", newline="\n")

