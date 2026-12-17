"""Deterministic practice factory for the desktop capture plan."""
from pathlib import Path
from typing import Any

from bper_simulator_truth import available_steps
from bper_synthetic_db import BROKER, BRANCHES, bstore_template, product_for

GRAPH = Path(__file__).resolve().parents[2] / "data" / "processo-mutui" / "grafo.json"
# The source is an example of a branch. No reconstructed contract is a transcription of a customer.
FAMILIES = (
    ("Prima casa CONSAP 80%", "BMB", "V01", "LAV", "VEP", "Fondo prima casa e verifica della linea di garanzia."),
    ("Acquisto prima casa", "BMS", "V09", "ATT", "IST", "Verificare il preliminare e i mezzi propri."),
    ("Acquisto con lavori", "BMS", "V03", "ATT", "IST", "Due richiedenti. Prima erogazione SAL da integrare."),
    ("Acquisto seconda casa", "BMB", "V11", "LAV", "VEP", "Confrontare prezzo e stima della seconda abitazione."),
    ("Prima casa CONSAP 80%", "BMM", "V08", "ATT", "IST", "Controllare priorità, ISEE e garanzia pubblica."),
    ("Surroga", "BMS", "V10", "ATT", "IST", "Controllare conteggio estintivo e iscrizione originaria."),
    ("Acquisto con mediatore", "BMM", "V07", "APP", "", "Verificare il mandato e la provvigione del mediatore."),
    ("Riesame garanzia", "BMB", "V05", "ABB", "IST", "Linea di garanzia CONSAP assente. Verificare il motivo."),
    ("Ristrutturazione", "BMS", "V06", "SOS", "IST", "Lavori in più erogazioni. Richiesta integrazione preventivo."),
    ("Liquidità ipotecaria", "BMB", None, "LAV", "PRO", "Liquidità per esigenze familiari con garanzia ipotecaria."),
    ("Acquisto tramite BStore e mediatore", "BMB", None, "LAV", "DEL", "Verificare il canale di origination e il mandato."),
    ("Prima casa standard", "BMS", "V02", "LAV", "IST", "Confrontare la richiesta con il prezzo di vendita."),
)
SURNAMES = "LUCENTI BERNARDI VALLINI RONCARI MARTELLI CARLI FIORINI COLLINI RAVENNI GALVANI RUBINI TREVISI".split()
NAMES = "CARLA DARIO ALESSIA MAURO TERESA MARCO ROBERTA ANDREA MONICA STEFANO LIDIA ALDO".split()


def money(value: int) -> str:
    return f"{value:,}".replace(",", ".")


def beta_cases() -> list[dict[str, Any]]:
    """Fresh fit-only identities. V01 and V10 supply role layouts, never personal data."""
    surnames = ("MONTISI", "SERNAGI", "VALLERINI", "SALVIONI", "BRUNELLI")
    given = ("IRENE", "PAOLO", "GIADA", "ROBERTO", "LORENZO", "GIULIA", "CARLO", "SARA",
             "GIORGIO", "BIANCA", "MARCO", "ALESSIA", "MAURO", "SABRINA", "ELIO", "ANNA")
    result = []
    for replica in range(4):
        for family, kind in enumerate((0, 5, 3, 4, 2)):
            serial = 1 + len(result)
            p = case((12 + replica) * len(FAMILIES) + kind, split="addestramento")
            p["key"] = f"schermo-{144+serial:03}"
            p["number"] = str(89450000 + serial)
            p["flow"]["beta"] = True
            p["flow"]["rate"] = str(270 + serial * 3)
            p["ndg"] = str(86500000 + 10 * serial)
            def subject(slot: int, role: str) -> dict[str, str]:
                return dict(ndg=str(int(p["ndg"]) + slot), role=role,
                            name=f"{surnames[family]} {given[4*replica+slot]}")

            applicant = subject(0, "Richiedente")
            p["name"] = applicant["name"]
            if kind in (0, 4):
                p["subjects"] = [applicant, p["subjects"][-1], subject(2, "Cointestazione")]
            elif kind == 5:
                p["subjects"] = [applicant, subject(1, "Nuovo Garante/nuovo Datore Di Pegno"),
                                 subject(2, "Cointestato"), subject(3, "Cointestato")]
            elif kind == 2:
                p["subjects"] = [applicant, subject(1, "Richiedente"), subject(2, "Cointestazione")]
                # Synthetic two-line SAL variant. Alternate the order of the associated mortgages.
                works = 24000 + 3000 * replica
                old = p["flow"]["works"]
                p["flow"]["works"] = works
                for base in (0, p["flow"]["value"]):
                    p["notes"] = p["notes"].replace(money(old + base) + ",00", money(works + base) + ",00")
                total = int(p["creditTotal"].replace(".", ""))
                p["fidi"][0]["amount"] = money(total - works)
                p["fidi"].append(dict(p["fidi"][0], id="F2", amount=money(works),
                                      account=f"034 {p['branch']} 0017 {86150000+serial}"))
                p["guarantees"][0]["amount"] = money((total - works) * 18 // 10)
                p["guarantees"].append(dict(p["guarantees"][0], id="G2", creditId="F2", amount=money(works * 18 // 10)))
                if replica % 2:
                    p["guarantees"].reverse()
            else:
                p["subjects"] = [applicant]
            p["availableSteps"] = available_steps(p)
            result.append(p)
    return result + review_cases()


def review_cases() -> list[dict[str, Any]]:
    """New identities for the remaining observed shapes. Q-Task is context only."""
    joint = ("Cointestazione", "Richiedente", "Richiedente")
    layouts = [
        (10, "V04", "LAV", "VEP", "check", joint, "Acquisto con mediatore e redditi esenti"),
        (7, "V05", "ATT", "IST", "wait", ("Richiedente",), "Riesame prima casa con box"),
        (6, "V06", "ABB", "IST", "wait", ("Richiedente",), "Rinuncia con incarico aperto"),
        (7, "V06", "ATT", "IST", "compile", ("Richiedente", "Garante", "Garante"), "Lavori con due garanti"),
        (7, "V06", "ATT", "IST", "compile", (*joint, "Garante"), "Ristrutturazione con ipoteca di secondo grado"),
        (7, "V06", "ABB", "IST", "archive", joint, "Surroga con rientro da monitoraggio"),
    ]
    families = ("VALLONE", "RIVOLI", "SARTINI", "MONTARSI", "SERINI", "BELLIGI")
    result = []
    for i, (kind, source, state, phase, task, roles, label) in enumerate(layouts):
        p = case((16+i) * len(FAMILIES) + kind, split="addestramento")
        people = [dict(ndg=str(86600000 + 10*i + j), role=role, name=f"{families[i]} {NAMES[j]}")
                  for j, role in enumerate(roles)]
        if roles[0] == "Cointestazione":
            people[0]["name"] = f"{families[i]} {NAMES[1][0]}. E {NAMES[2][0]}."
        p.update(key=f"schermo-{165+i:03}", number=str(89450101+i), ndg=people[0]["ndg"],
                 name=people[0]["name"], subjects=people, scenario=label, state=state, phase=phase)
        flow = p["flow"]
        flow.update(beta=True, source=source, status=task, rate=str(290+5*i),
                    sal=i in (3, 4), surroga=i==5)
        if task == "compile":
            # Only the list and subject details are available on these blocked dossiers.
            p["pages"] = ["elenco", "soggetti"]
            flow["works"] = 26000 + 1500*i
        if i == 4:
            p["guarantees"][0].update(description="IPOTECA II GR.", tooltip="IPOTECA DI SECONDO GRADO",
                                       tooltipField=None)
        if state == "ABB":
            p["fidi"][0]["operation"] = "Abbandonata"
        p["notes"] = (f"Finanziamento FICS {flow['fics']}. Proposta {flow['proposal']}.\n"
                      f"{label.upper()}.\nImporto richiesto € {p['creditTotal']},00 in {flow['term']} mesi. "
                      f"Immobile a {flow['town']}. Perizia € {money(flow['value'])},00.")
        p["availableSteps"] = available_steps(p)
        result.append(p)
    return result


def case(index: int, *, split: str | None = None) -> dict[str, Any]:
    group, kind = divmod(index, len(FAMILIES))
    label, channel, source, state, phase, memo = FAMILIES[kind]
    seq = index + 1
    broker = channel == "BMM" or kind == 10
    evidence = ("BM" if broker else "B") if channel == "BMB" else ""
    product = BROKER if broker else "BPI Mutui"
    code, long_name = product_for(product, evidence)
    branch, office, town = BRANCHES[(index * 5 + group) % len(BRANCHES)]
    year = 2025 + group % 2
    day = 2 + index % 20
    created = f"{day:02}/09/{year}"
    term = [240, 300, 360, 180][(kind + group) % 4]
    amount = 88000 + ((seq * 17) % 135) * 1000
    value = amount + (25000 if kind in (0, 4) else 62000)
    works = (22000 + 1000 * seq) if kind in (2, 8) else None
    proposal = str(8807100 + seq)
    fics = f"017/{6801000 + seq}"
    asset = str(7701000 + seq)
    ndg = str(87000000 + 10 * seq)
    name = f"{SURNAMES[kind]} {NAMES[(kind + group * 3) % 12]}"
    subjects = [dict(ndg=ndg, name=name, role="Richiedente")]
    if kind == 2 or (group == 2 and kind % 2 == 0):
        subjects.append(dict(ndg=str(int(ndg)+1), name=f"{SURNAMES[(kind+4)%12]} {NAMES[(kind+group+5)%12]}",
                             role="Richiedente"))
    guarantee = kind in (0, 4)
    if guarantee:
        subjects.append(dict(ndg="99800000", name="FONDO DI GARANZIA PER LA PRIMA CASA",
                             role="Nuovo Garante/nuovo Datore Di Pegno"))
    if kind in (3, 10, 11) and group % 2:
        subjects.append(dict(ndg=str(int(ndg)+2), name=f"{SURNAMES[(kind+3)%12]} {NAMES[(group+7)%12]}",
                             role="Nuovo Garante/nuovo Datore Di Pegno"))
    note = bstore_template(fics=fics, proposal=proposal, appraisal=money(value)+",00 €", property_cents=value*100,
                           home="SECONDA" if kind == 3 else "PRIMA", requested_cents=amount*100,
                           property_code=asset) if evidence and kind != 9 else f"Finanziamento FICS {fics}. Proposta {proposal}.\n"
    note += f"{label.upper()}. {memo}\nImporto richiesto € {money(amount)},00 in {term} mesi. Immobile a {town}. "
    note += f"Perizia € {money(value)},00. Reddito mensile netto € {1880+13*seq},00."
    if works:
        note += f" Lavori € {money(works)},00. Valore a fine lavori € {money(value+works)},00."
    fidi = [dict(id="F1", account=f"034 {branch} 0017 {86312000+seq*79}",
                 description="M.CONSAP >=80%" if guarantee else "M.FOND.PRIVATI",
                 due=f"30/09/{year + term//12}", amount=money(amount), operation="In Lavoraz.",
                 tooltip="340176 - MUTUO FOND PRIV CONSAP >=80%" if guarantee else "310910 - MUTUO FONDIARIO ABITAZIONE",
                 tooltipField="tooltip_descrizione_m_consap" if guarantee else None)]
    rows = [("IPOTECA I GR.", amount*18//10, "55-IPOTECA DI PRIMO GRADO", "tooltip_descrizione_ipoteca", "")]
    if guarantee:
        rows.insert(group % 2, ("CONSAP DR BIS", amount*8//10, "457-IMP. FID. F.DO 1 CASA DR SOSTEGNI BIS",
                                "tooltip_descrizione_consap_dr_bis", "99800000 FONDO DI GARANZIA PER LA PRIMA CASA"))
    guarantees = [dict(id=f"G{j}", creditId="F1", description=desc, amount=money(euros), operation="Nuova / In Lavoraz.",
                       tooltip=tip, tooltipField=field, ndgName=who)
                  for j, (desc, euros, tip, field, who) in enumerate(rows, 1)]
    status = "archive" if state == "ABB" else "wait" if phase in ("PRO", "DEL") or state == "APP" else "check"
    if kind == 8:
        status = "compile"
    result = dict(key=f"mutui-{seq:03}", ndg=ndg, name=name, number=str(88000000+seq), scenario=label,
                  branch=branch, branchName=office, abi="5387", assignee="901500", assigneeName="BPI MUTUI",
                  operatorId="901500", operatorName="Nora Bellariva", officeCode="09001", noteAuthor="Nora Bellariva",
                  type=product, typeCode=code, typeName=long_name, state=state, phase=phase, date=created, created=created,
                  assigned=created, evidence=evidence, evidenceTooltip="Origination BSTORE" if evidence == "B" else "",
                  subjects=subjects, notes=note, creditTotal=money(amount), guaranteeTotal=money(sum(row[1] for row in rows)),
                  fidi=fidi, guarantees=guarantees, role="sintetica", scheda=None,
                  flow=dict(fics=fics, proposal=proposal, serial=seq, task=str(7810000+seq), status=status, term=term,
                            town=town, property=asset, value=value, works=works, consap=guarantee, broker=broker,
                            sal=bool(works), surroga=kind == 5, source=source, rate=f"{280+seq*3:03d}",
                            split=split or ("addestramento", "addestramento", "validazione", "controllo")[group]))
    result["availableSteps"] = available_steps(result)
    return result
