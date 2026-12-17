"""Case-specific instructions and expected answers. Field IDs come from the process graph."""

from datetime import date, timedelta
from bper_synthetic_db import _money


def money(cents: int) -> str:
    return _money(cents, decimals=True)


def rate(bp: int) -> str:
    return money(bp)


def ratio(amount: int, base: int) -> str:
    if not base:
        return ""
    return rate((amount * 10000 + base // 2) // base) + " %"


def qtask_values(p: dict, day: date) -> dict:
    f = p["flow"]
    lead = f["people"][0]
    producer = f["producer"] or {}
    n = f["serial"]
    code = f["creditCode"]
    title = {
        "340176": "F.do prima casa 80%",
        "340174": "F.do prima casa 50%",
        "340177": "Surroga Mutui Consap",
        "340173": "Surroghe",
        "340170": "Standard",
        "340175": "Mutui frontalieri",
        "340110": "Non fondiari",
    }[code]
    kind = f["kind"]
    if kind == "famiglia":
        title = "F.do prima casa " + str(f["coverage"]) + "%"
    note = f"{p['scenario']} · {p['number']} · {p['creditTotal']} EUR. {f['channel']}."
    issues = [r["type"] + " (" + r["state"] + ")" for r in f["documents"] if r["state"] != "presente"]
    if issues:
        note += "\nIntegrare " + ", ".join(issues) + "."
    if f["sal"]:
        note += f"\nSAL con {f['pre']} mesi di preammortamento. Verificare tranche e stima finale."
    if f["prior"]:
        note += "\nRiscontrare il conteggio estintivo con l’atto originario."
    if f["consap"]:
        note += f"\nGaranzia Fondo al {f['coverage']}%. Controllare linea e requisiti."
    if n == 8:
        note += "\nRichiesta Fondo senza linea di garanzia."
    v = dict(
        da_03=(day + timedelta(days=60)).strftime("%d/%m/%Y"),
        da_04=p["creditTotal"],
        da_05=f["term"],
        da_06="Sì" if f["pre"] else "No",
        da_07=f["pre"] or "",
        da_10=p["branchName"],
        da_11=p["branch"],
        da_12=producer.get("name", ""),
        da_13=f["agreement"],
        da_14=producer.get("code", ""),
        da_15=f["ratePurpose"] if f["broker"] else "",
        da_16=money(f["commission"]) if f["broker"] else "",
        da_18=f["purpose"],
        da_19="34" if kind == "lavori" else "",
        da_20=title + " - " + code,
        da_21="CRIF" if f["property"] else "",
        da_22="Atto unico" if not f["sal"] else "Doppio atto",
        da_23=f["proposal"],
        da_24=p["created"],
        da_26=f["region"],
        ta_01=f["ratePurpose"],
        ta_02=f["rateType"],
        ta_03=(
            "ICA001"
            if f["cpi"]
            else (
                {"surroga": "IS0003", "fondo": "CU36TF", "green": "PROMO"}.get(
                    kind, "CRC003" if f["sal"] else "IC0003"
                )
                if f["rateType"] == "Fisso"
                else "VAR-" + str(f["rate"])
            )
        ),
        ta_04=rate(f["rate"]),
        ta_05=rate(f["cap"]) if f["cap"] else "",
        ta_07=money(f["fees"]),
        ta_08=money(f["collection"]),
        ta_09="No" if kind == "nonFond" else "Sì",
        ta_10=money(f["tax"]),
        ca_01="Sì" if f["consap"] else "No",
        ca_10=money((f["principal"] * f["mortgagePct"] + 50) // 100) if f["property"] else "",
        sa_01=f["property"],
        sa_03=_money(f["price"]) if f["price"] else "",
        sa_06=_money(f["value"]) if f["value"] and n != 59 else "",
        sa_08=_money(f["value"] * 8 // 10) if f["value"] else "",
        as_01="Protezione abitazione" if f["property"] else "",
        as_02=money(f["fire"] * 9 // 10),
        as_03=money(f["fire"]),
        as_05=money(f["cpi"]),
        rd_01=p["ndg"],
        rd_02="Mutuatario",
        rd_03="Coniugato in separazione dei beni" if f["joint"] else "Celibe/Nubile",
        rd_04=money(lead["monthly"]),
        rd_05=f["household"],
        rd_06=f["dependents"],
        rd_07=money(lead["pay"]) if lead["periods"] != 1 else "",
        no_01=note,
        no_04=p["assigned"],
        no_05=p["created"],
        no_06=p["notes"],
        no_07=f["fics"],
        no_09=p["creditTotal"],
        no_10=f["term"],
        no_11=f["pre"],
        no_12=f["term"] - f["pre"],
        no_13=f["property"],
        no_14=_money(f["value"]) if f["value"] else "",
        no_15=_money(f["value"]) if f["value"] else "",
        no_17=f["energy"],
    )
    if f["consap"]:
        v.update(
            ca_02=str(f["coverage"]) + "%",
            ca_03="Famiglia numerosa" if kind == "famiglia" else "Under 36" if kind != "base" else "Ordinaria",
            ca_05=ratio(f["principal"], f["value"]),
        )
    if f["sal"]:
        v.update(
            sa_04=_money(f["works"]),
            sa_05=money(f["price"] + f["works"]) if f["price"] else "",
            sa_07=_money(f["final"]),
            sa_10=ratio(f["principal"], f["value"]) if n != 59 else "",
            sa_11=ratio(f["principal"], f["final"]),
            no_16=_money(f["works"]),
        )
    if f["surroga"]:
        prior = f["prior"]
        start = day.replace(year=day.year - prior["years"])
        v.update(
            su_01=prior["bank"],
            su_02=(start + timedelta(days=3)).strftime("%d/%m/%Y"),
            su_03=_money(prior["original"]),
            su_04=f["town"],
            su_05="Sì" if prior["securitized"] else "No",
            su_08=p["ndg"],
            su_09=start.strftime("%d/%m/%Y"),
            su_12="SIM-" + p["number"],
        )
        if prior["securitized"]:
            v.update(su_14="22/07/2024", su_15="12/07/2024", su_16="01/08/2024")
    return v


def discrepancies(p: dict) -> list[dict]:
    """The actual conflicting data live on their respective pages, not just in this key."""
    f = p["flow"]
    n = f["serial"]
    if n == 8:
        return [
            dict(
                code="FONDO-ASSENTE",
                source="p5",
                observed="Solo ipoteca",
                expected="Ipoteca e linea CONSAP",
                action="Verificare la linea CONSAP assente e mantenere la pratica archiviata.",
                video="V05",
                timestamp="00:06:06",
            )
        ]
    if not 49 <= n <= 60:
        return []
    code = f"AUD-{n-48:02}"
    if n == 49:
        row = next(g for g in p["guarantees"] if g["ndgName"])
        evidence = ("p5", row["tooltip"][:3], "457", "Abbandonare la richiesta BStore con linea Fondo errata.")
    elif n == 50:
        evidence = (
            "qcase",
            sum(r["im_12"] == "C6" for r in f["properties"]),
            1,
            "Segnalare il doppio C6 e abbandonare.",
        )
    elif n == 51:
        evidence = ("price", f["priceRate"], "Fisso", "Recuperare il tasso ICA001 dal listino in vigore.")
    elif n == 52:
        evidence = (
            "qnotes",
            f["journal"][0]["text"],
            "Seconda casa · 94",
            "Dare precedenza alla domanda firmata e correggere la nota.",
        )
    elif n == 53:
        evidence = ("p1", p["typeCode"], "BMM o BMB BM", "Ricaricare sul canale mediatori.")
    elif n == 54:
        evidence = ("fund", f["values"]["ca_05"], "≤ 100 %", "Verificare perizia e LTV prima di procedere.")
    elif n == 55:
        evidence = (
            "check",
            f["status"],
            "archive",
            "Riconciliare la rinuncia in PEF con l’incarico ancora aperto.",
        )
    elif n == 56:
        evidence = (
            "qnotes",
            f["journal"][0]["text"],
            "Prima casa · 93",
            "Restituire per chiarimento sulla destinazione.",
        )
    elif n == 57:
        evidence = (
            "print",
            f["priceTerm"],
            354,
            "Riciclare la proposta scorporando i sei mesi di preammortamento.",
        )
    elif n == 58:
        evidence = (
            "documents",
            "Affitto garante senza contratto",
            "Contratto acquisito",
            "Chiedere contratto e giustificativi del garante.",
        )
    elif n == 59:
        evidence = (
            "estate_detail",
            money(f["estateValue"]),
            money(f["value"]),
            "Verificare OMV con GEP e integrare il valore attuale vuoto in Q-Task.",
        )
    else:
        evidence = (
            "viewer",
            f["prior"]["secondRole"],
            "Cointestatario",
            "Verificare i ruoli nell’atto e abbandonare la surroga difforme.",
        )
    source, observed, expected, action = evidence
    times = [
        "06:22",
        "06:06",
        "15:01",
        "38:15",
        "00:55",
        "06:25",
        "11:22",
        "13:02",
        "23:36",
        "23:17",
        "33:30",
        "38:24",
    ]
    return [
        dict(
            code=code,
            source=source,
            observed=observed,
            expected=expected,
            action=action,
            video="V05" if n <= 52 else "V06",
            timestamp="00:" + times[n - 49],
        )
    ]


def matrix(p: dict) -> dict[str, str]:
    f = p["flow"]
    v = f["values"]
    home = f["properties"][0] if f["properties"] else {}
    fields = [
        f["task"],
        p["number"],
        p["branch"],
        p["ndg"],
        v["da_12"],
        p["created"],
        v["da_14"],
        v["no_07"],
        v["da_13"],
        v["da_20"],
        v["da_23"],
        v["da_18"],
        v["da_05"],
        v["ta_04"],
        v["da_07"] or 0,
        v["da_04"],
        v["ta_08"],
        v["ta_07"],
        p["name"],
        f["people"][0]["role"],
        v["rd_03"],
        v["rd_07"],
        home.get("im_05", ""),
        v["no_13"],
        " / ".join(str(home[k]) for k in ("im_08", "im_09", "im_10")) if home else "",
        v.get("sa_04", ""),
        v["sa_03"],
        home.get("im_14", ""),
        f["equity"],
    ]
    return {f"ma_{i:02}": str(value) for i, value in enumerate(fields, 1)}


def exercise(p: dict, graph: dict) -> dict:
    f = p["flow"]
    n = f["serial"]
    anomalies = discrepancies(p)
    missing = [d for d in f["documents"] if d["state"] != "presente"]
    # V03: a missing SAL detail is noted and forwarded with the checklist.
    blocking = bool(missing) and not f["allowMissing"]
    status = f["status"]
    advance = status == "check" and not blocking
    result = (
        "integrazione"
        if blocking
        else (
            "compilazione"
            if advance
            else {"archive": "abbandono", "wait": "riesame", "compile": "verifica"}[status]
        )
    )
    action = "Confrontare la matrice con le fonti e verificare lo stato."
    if advance:
        action = "Salvare Nota Checklister in Note Arad, esportare e imbarcare la matrice Excel aggiornata, poi eseguire la transizione."
    if missing:
        detail = ", ".join(d["type"] + " · " + d["ndg"] for d in missing)
        action = (
            "Annotare la carenza e proseguire con la checklist. " if advance else "Richiedere integrazione. "
        ) + detail
    if anomalies:
        action = anomalies[0]["action"] + " " + action
        result = {
            49: "abbandono",
            50: "abbandono",
            53: "abbandono",
            55: "riconciliazione",
            56: "reso",
            57: "riciclo",
            58: "riciclo",
            59: "integrazione",
            60: "abbandono",
        }.get(n, result)
    # Ordered views for the guide. Source applications are opened by F3, not by fictional graph edges.
    route = ["qsearch", "qlist", "qcase", "search", "p1", "p2"]
    if 3 in p["availableSteps"]:
        route.append("p3")
    if p["state"] in ("ABB", "SOS"):
        route.append("reason")
    route += ["menu", "p4"]
    if p["phase"] == "VEP":
        route += ["alerts", "resolutions"]
    route += [f"p{i}" for i in p["availableSteps"] if 5 <= i <= 9] + [
        "note_open",
        "documents",
        "viewer",
        "people",
        "person",
        "contacts",
        "private",
    ]
    if f["property"]:
        route += ["estate", "estate_detail", "gep", "gep_files", "property"]
    route += ["offers", "price", "print"]
    if f["broker"] or f["cpi"] or f["kind"] == "green":
        route += ["tariffs", "sheet"]
    if status == "compile" or f["channel"] == "BStore Mediatori":
        route += [f"f{i}" for i in range(11, 20)]
    route += ["data", "loan"]
    route += [k for k, flag in (("fund", "consap"), ("sal", "sal"), ("transfer", "surroga")) if f[flag]]
    route += ["insurance", "notes", "qnotes"]
    if advance:
        route += ["noteform"]
    route += ["reports", "matrix"]
    if advance:
        route += ["qdocs", "upload", "check", "compile"]
    else:
        route += ["check", status] if status != "check" else ["check"]
    # Each multi-row value retains its subject / unit order. Do not copy the guarantee fund as a person.
    fields = {}

    def add(key: str, value: object) -> None:
        rule = graph["reconciliation"][key]
        sources = [k for k in rule["source"] if k in route]
        targets = [k for k in rule["target"] if k in route]
        fields[key] = dict(
            source=sources or rule["source"], target=targets[-1] if targets else rule["target"][0], value=value
        )

    for k, v in f["values"].items():
        if v != "":
            add(k, v)
    for rows in (f["contacts"], f["properties"]):
        if rows:
            for k in rows[0]:
                vals = [r.get(k, "") for r in rows]
                if any(vals):
                    add(k, vals)
    if n == 59:
        add("sa_06", _money(f["value"]))
    edges = {(e["src"], e["dst"]): e for e in graph["edges"]}
    actions = []
    for src, dst in zip(route, route[1:]):
        edge = edges.get((src, dst))
        # A consultation may open an already reached state. It must not simulate an extra transition.
        if edge and (edge["effect"] != "compile" or advance):
            actions.append(edge["action"])
        else:
            actions.append("F3 · " + dst)
    return dict(
        initial=dict(
            pef=p["state"], phase=p["phase"], qtask=status, ndg=p["ndg"], task=f["task"], number=p["number"]
        ),
        route=route,
        actions=actions,
        fields=fields,
        anomalies=anomalies,
        exceptions=[dict(subject=r["ndg"], document=r["type"], issue=r["state"]) for r in missing],
        expected=dict(
            result=result,
            action=action,
            canAdvance=advance,
            pef=p["state"],
            qtask="compile" if advance else status,
            attribute=f["attribute"],
            matrix=matrix(p),
        ),
    )
