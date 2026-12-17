"""Publish or verify the JSONL, operator index and coverage of the mortgage workbench."""

import argparse
from collections import Counter
import csv
from datetime import datetime
from decimal import Decimal
import hashlib
from io import StringIO
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

from bper_profiles import archive_identities
from bper_simulator_truth import available_steps
from bper_synthetic_db import FUND_NDG, _money, product_for
from mutui import COUNT, DIRECTORY, NETWORKS, PRODUCTS, SEED, VERSION, generate, read_graph
from mutui_plan import discrepancies, exercise, matrix, qtask_values


def parse_amount(text: str) -> int:
    return int(Decimal(text.replace(".", "").replace(",", ".")) * 100)


def validate(rows: list[dict]) -> dict[str, Counter[str]]:
    graph = read_graph()
    edges = {(e["src"], e["dst"]): e for e in graph["edges"]}
    real_ids, real_names = archive_identities()
    seen = set()
    counts = {}

    def count(axis: str, value: object) -> None:
        counts.setdefault(axis, Counter())[str(value)] += 1

    def cents(text: str) -> int:
        try:
            return parse_amount(text)
        except ArithmeticError as exc:
            raise ValueError(f"{p['key']} · importo non valido") from exc

    def unique(key: str, value: object) -> None:
        require(value and (key, value) not in seen, key + " assente o duplicato")
        seen.add((key, value))

    def require(ok: object, message: str) -> None:
        if not ok:
            raise ValueError(f"{p['key']} · {message}")

    if len(rows) != COUNT:
        raise ValueError(f"Attese {COUNT} pratiche")
    for n, p in enumerate(rows, 1):
        f = p["flow"]
        ex = p["exercise"]
        v = f["values"]
        expected = ex["expected"]
        require(p["key"] == f"mutui-{n:03}" and n == f["serial"] and p["role"] == "sintetica", "identità")
        for key in ["key", "number", "notes"]:
            unique(key, p[key])
        for key in ["task", "proposal", "fics"]:
            unique(key, f[key])
        require((p["typeCode"], p["typeName"]) == product_for(p["type"], p["evidence"]), "tipo")
        require((p["typeCode"], p["evidence"]) == NETWORKS[f["channel"]][:2], "canale")
        require(f["broker"] == (p["typeCode"] == "BMM" or p["evidence"] == "BM"), "mediatore")
        require(p["creditTotal"] in p["notes"] and f["proposal"] in p["notes"] and f["fics"] in p["notes"], "nota")
        require(f["creditCode"] == PRODUCTS[f["kind"]][3], "codice fido")
        require(f["serial"] == 55 or (p["state"] == "ABB") == (f["status"] == "archive"), "stato")
        require((p["state"] == "APP") == (not p["phase"]), "fase")
        require(
            ex["initial"]
            == dict(
                pef=p["state"],
                phase=p["phase"],
                qtask=f["status"],
                ndg=p["ndg"],
                task=f["task"],
                number=p["number"],
            ),
            "dati iniziali",
        )
        require(p["ndg"] == p["subjects"][0]["ndg"] and p["name"] == p["subjects"][0]["name"], "testata")
        require(len(f["people"]) == len(f["contacts"]) == len(p["subjects"]) - int(f["consap"]), "soggetti")
        for j, person in enumerate(f["people"]):
            s = p["subjects"][j]
            c = f["contacts"][j]
            unique("ndg", person["ndg"])
            require(person["ndg"] == s["ndg"] == c["pr_05"] and person["role"] == c["pr_01"], "NDG o ruolo")
            require(person["name"] == s["name"] == c["pr_04"] + " " + c["pr_03"], "nome")
            require(person["ndg"] not in real_ids and person["name"] not in real_names, "collisione con archivio")
            require(not c["co_10"] or c["co_10"].endswith("@example.invalid"), "recapito")
            require(
                person["annual"] == 12 * person["monthly"]
                and abs(person["annual"] - person["periods"] * person["pay"]) <= 7,
                "reddito",
            )
            if j <= int(f["joint"]):
                require(person["age"] * 12 + f["term"] <= 75 * 12, "età alla scadenza")
            count("ruoli", person["role"])
            count("professioni", person["job"])
        require(
            f["household"] == 1 + int(f["joint"]) + f["dependents"]
            and f["income"] == sum(r["annual"] for r in f["people"][: 1 + f["joint"]]),
            "nucleo",
        )
        day = datetime.strptime(p["created"], "%d/%m/%Y").date()
        require(v == qtask_values(p, day), "Q-Task")
        require(v["da_04"] == p["creditTotal"] and cents(p["creditTotal"]) == f["principal"], "capitale")
        require(sum(cents(r["amount"]) for r in p["fidi"]) == f["principal"], "totale fidi")
        require(sum(cents(r["amount"]) for r in p["guarantees"]) == cents(p["guaranteeTotal"]), "totale garanzie")
        ids = {r["id"]: cents(r["amount"]) for r in p["fidi"]}
        require(len(ids) == len(p["fidi"]), "identificativi fido")
        for line in p["fidi"]:
            unique("rapporto", line["account"])
            due = datetime.strptime(line["due"], "%d/%m/%Y").date()
            require((due.year - day.year) * 12 + due.month - day.month == f["term"], "scadenza")
        for g in p["guarantees"]:
            require(g["creditId"] in ids and cents(g["amount"]) > 0, "legame garanzia")
            if g["ndgName"]:
                require(g["ndgName"] in {s["ndg"] + " " + s["name"] for s in p["subjects"]}, "garante")
            if g["description"].startswith("IPOTECA"):
                require(abs(100 * cents(g["amount"]) - ids[g["creditId"]] * f["mortgagePct"]) <= 50, "ipoteca")
            count("garanzie", g["description"])
        fund = [g for g in p["guarantees"] if g["ndgName"].startswith(FUND_NDG)]
        require(len(fund) == int(f["consap"]), "linea Fondo")
        if fund:
            require(
                f["principal"] <= 25000000
                and abs(cents(fund[0]["amount"]) * 100 - f["coverage"] * f["principal"]) <= 50,
                "quota Fondo",
            )
            require(f["principal"] <= f["value"] or n == 54, "LTV Fondo")
            require(not f["surroga"] or p["typeCode"] == "BMS", "canale surroga Fondo")
            require((n == 49 or f["kind"] == "famiglia") == fund[0]["tooltip"].startswith("456"), "codice Fondo")
        holders = {
            s["ndg"]
            for s in f["people"]
            if f["property"] and s["role"] in {"Mutuatario", "Cointestatario", "Terzo datore"}
        }
        require(
            {o["ndg"] for o in f["owners"]} == holders
            and sum(o["share"] for o in f["owners"]) == (100 if holders else 0),
            "quote di proprietà",
        )
        for d in f["debts"]:
            unique("rapporto", d["account"])
            require(d["ndg"] == p["ndg"] and d["bank"] and d["balance"] > 0, "rapporto preesistente")
            count("creditore", d["bank"])
            if d["closed"]:
                require(d["monthly"] == 0 and (not f["prior"] or d["bank"] == f["prior"]["bank"]), "estinzione")
                continue
            due = datetime.strptime(d["due"], "%d/%m/%Y").date()
            require((due.year - day.year) * 12 + due.month - day.month == d["remaining"] > 0, "scadenza rapporto")
            r = d["rate"] / 120000
            require(abs(d["balance"] - d["monthly"] * (1 - (1 + r) ** -d["remaining"]) / r) <= 0.50001, "residuo")
            if "security" in d:
                require(
                    d["bank"] == "BPER"
                    and d["original"] > d["balance"]
                    and abs(100 * d["security"] - 180 * d["original"]) <= 50,
                    "ipoteca preesistente",
                )
        require(
            any("security" in d for d in f["debts"])
            == any(g["description"] == "IPOTECA II GR." for g in p["guarantees"]),
            "grado ipotecario",
        )
        if f["prior"]:
            require(
                sum(r["balance"] for r in f["debts"] if r["closed"]) == f["prior"]["residual"],
                "debito da estinguere",
            )
        if f["kind"] == "consolidamento":
            require(sum(r["balance"] for r in f["debts"] if r["closed"]) == f["principal"], "saldo prestiti")
        if f["surroga"]:
            require(
                f["prior"]["residual"] == f["principal"] < f["prior"]["original"]
                and not any([f["fees"], f["collection"], f["tax"], f["price"]]),
                "surroga",
            )
        require(
            f["pre"] >= 0 and f["term"] > f["pre"] and bool(f["pre"]) == f["sal"] == bool(f["works"]), "durata SAL"
        )
        require(f["priceTerm"] == f["term"] - (0 if n == 57 else f["pre"]), "durata PriceLab")
        require(f["priceRate"] == ("" if n == 51 else f["rateType"]), "tasso PriceLab")
        require(
            f["rate"] == f["indexBP"] + f["spreadBP"]
            and f["spreadBP"] > 0
            and (not f["cap"] or f["cap"] >= f["rate"]),
            "parametro e spread",
        )
        rate = f["rate"] / 120000
        require(
            abs(f["payment"] - f["principal"] * rate / (1 - (1 + rate) ** (f["pre"] - f["term"]))) <= 0.50001,
            "rata",
        )
        charge = f["payment"] + f["collection"] + sum(d["monthly"] for d in f["debts"] if not d["closed"])
        require(abs(f["dti"] - charge * 120000 / f["income"]) <= 0.5, "servizio del debito")
        require(abs(f["tax"] - f["principal"] * f["taxBP"] / 10000) <= 0.5, "imposta")
        require(0 < f["dti"] <= 3801 and f["fees"] >= 0 and f["collection"] >= 0, "sostenibilità")
        require(sum(cents(r["im_14"]) for r in f["properties"]) == f["value"] == f["final"] - f["works"], "stima")
        require(f["estateValue"] == f["value"] + (1280000 if n == 59 else 0), "OMV")
        require(bool(f["properties"]) == bool(f["property"]) == (f["kind"] != "voucher"), "immobile")
        if f["property"]:
            unique("scheda", f["property"])
        require(
            len({(r["im_08"], r["im_09"], r["im_10"]) for r in f["properties"]}) == len(f["properties"]), "catasto"
        )
        for item in f["properties"]:
            count("catasto", item["im_12"])
        for d in f["documents"]:
            require(
                d["state"] in {"presente", "scaduto", "incompleto", "mancante"}
                and d["ndg"] in {x["ndg"] for x in f["people"]},
                "documento",
            )
            count("documenti", d["state"])
        require(p["availableSteps"] == available_steps(p), "tooltip")
        route = ex["route"]
        require(
            route[0] == "qsearch"
            and set(route) <= set(graph["nodes"]) | {"qnotes", "noteform", "qdocs", "upload"},
            "percorso",
        )
        require(len(ex["actions"]) == len(route) - 1, "numero azioni")
        for a, b, action in zip(route, route[1:], ex["actions"]):
            if action == "F3 · " + b:
                continue
            edge = edges.get((a, b))
            require(
                edge and edge["action"] == action and (edge["effect"] != "compile" or expected["canAdvance"]),
                "azione non valida",
            )
        require(all(f"p{k}" in route for k in p["availableSteps"]), "vista")
        require(
            all(
                (node in route) == f[flag]
                for node, flag in (("transfer", "surroga"), ("fund", "consap"), ("sal", "sal"))
            ),
            "rami",
        )
        required = {k: value for k, value in v.items() if value != ""}
        for records in [f["properties"], f["contacts"]]:
            for key in {k for record in records for k in record}:
                values = [record.get(key, "") for record in records]
                if any(values):
                    required[key] = values
        if n == 59:
            required["sa_06"] = _money(f["value"])
        require({k: r["value"] for k, r in ex["fields"].items()} == required, "trascrizioni")
        for key, field in ex["fields"].items():
            count("campi", key)
            require(
                key in graph["reconciliation"] and field["target"] in route and set(field["source"]) <= set(route),
                "flusso " + key,
            )
            rule = graph["reconciliation"][key]
            require(
                set(field["source"]) <= set(rule["source"])
                and field["source"]
                and field["target"] in rule["target"],
                "fonte o destinazione " + key,
            )
        require(expected["pef"] == p["state"], "stato finale PEF")
        cost = f["price"] + f["works"]
        require((cents(f["equity"]) == max(0, cost - f["principal"])) if cost else not f["equity"], "mezzi propri")
        require(expected["matrix"] == matrix(p), "matrice")
        require(bool(expected["canAdvance"]) == ("upload" in route) and expected["qtask"] == route[-1], "esito")
        require(
            [a["code"] for a in ex["anomalies"]]
            == (["FONDO-ASSENTE"] if n == 8 else [f"AUD-{n-48:02}"] if 49 <= n <= 60 else []),
            "eccezioni",
        )
        require(ex["anomalies"] == discrepancies(p), "riscontro difformità")
        require(
            ex["exceptions"]
            == [
                dict(subject=r["ndg"], document=r["type"], issue=r["state"])
                for r in f["documents"]
                if r["state"] != "presente"
            ],
            "carenze documentali",
        )
        require(f["documentationComplete"] == (not ex["exceptions"]), "completezza documentale")
        require(
            expected["canAdvance"] == (f["status"] == "check" and (n == 3 or f["documentationComplete"])),
            "transizione",
        )
        require(f["attribute"] == expected["attribute"] and f["allowMissing"] == (n == 3), "attributi")
        # Reconstruct the directions from the sources, including manual jumps and the expected decision.
        require(ex == exercise(p, graph), "percorso o soluzione discordante")
        for a in ex["anomalies"]:
            require(a["observed"] != a["expected"] and a["source"] in route, "anomalia")
            count("audit" if a["code"].startswith("AUD-") else "altreAnomalie", a["code"])
        for k, value in dict(
            prodotto=f["kind"],
            canale=f["channel"],
            fonte=f["source"] or "catalogo",
            stato=p["state"] + "/" + p["phase"] + "/" + f["status"],
            soggetti=len(p["subjects"]),
            nucleo=f["household"],
            provenienza=f["origin"] or "nessuna",
            fidi=len(p["fidi"]),
            rapporti=len(f["debts"]),
            tassi=f["rateType"],
            durate=f["term"],
            spese=f["fees"],
            esito=expected["result"],
            centesimi=bool(f["principal"] % 100),
            note=len(p["notes"]) // 100 * 100,
            combinazioni=f["kind"] + "/" + f["channel"],
        ).items():
            count(k, value)
    for axis, minimum in {
        "prodotto": len(PRODUCTS),
        "canale": len(NETWORKS),
        "stato": 9,
        "soggetti": 4,
        "nucleo": 5,
        "ruoli": 5,
        "campi": 100,
        "creditore": 4,
        "professioni": 9,
        "catasto": 7,
        "provenienza": 6,
        "garanzie": 6,
        "fidi": 2,
        "rapporti": 3,
        "tassi": 6,
        "durate": 9,
        "spese": 7,
        "documenti": 4,
        "audit": 12,
        "esito": 7,
        "note": 6,
        "combinazioni": 72,
    }.items():
        if len(counts[axis]) < minimum:
            raise ValueError(f"Copertura insufficiente · {axis}")
    if len({tuple(p["exercise"]["route"]) for p in rows}) < 70:
        raise ValueError("Percorsi troppo uniformi")
    if min(counts["prodotto"].values()) < 2 or min(counts["canale"].values()) < 2:
        raise ValueError("Varianti rare insufficienti")
    if counts["centesimi"]["True"] < 20 or sum(f["flow"]["principal"] % 100000 != 0 for f in rows) < 180:
        raise ValueError("Importi troppo uniformi")
    return counts


def artifacts(seed: str) -> dict[str, str]:
    rows = list(generate(seed))
    counts = validate(rows)
    lines = "".join(json.dumps(p, ensure_ascii=False, separators=(",", ":")) + "\n" for p in rows)
    manifest = dict(
        version=VERSION,
        seed=seed,
        count=len(rows),
        routes=len({tuple(p["exercise"]["route"]) for p in rows}),
        sha256=hashlib.sha256(lines.encode()).hexdigest(),
        coverage=counts,
    )
    stream = StringIO()
    writer = csv.writer(stream, delimiter=";", lineterminator="\n")
    writer.writerow(
        [
            "Caso",
            "Pratica",
            "Incarico",
            "NDG",
            "Richiedente",
            "Prodotto",
            "Canale",
            "Produttore",
            "Tipo",
            "Stato",
            "Fase",
            "Q-Task",
            "Capitale EUR",
            "Mesi",
            "Preamm.",
            "Tipo tasso",
            "TAN %",
            "Rata EUR",
            "Soggetti",
            "Immobili",
            "Documentazione da integrare",
            "Anomalie",
            "Esito",
            "Azione",
            "Video di riferimento",
        ]
    )
    for p in rows:
        f = p["flow"]
        ex = p["exercise"]
        writer.writerow(
            [
                p["key"],
                p["number"],
                f["task"],
                p["ndg"],
                p["name"],
                p["scenario"],
                f["channel"],
                f["values"]["da_12"],
                p["typeCode"],
                p["state"],
                p["phase"],
                f["status"],
                p["creditTotal"],
                f["term"],
                f["pre"],
                f["rateType"],
                f["values"]["ta_04"],
                _money(f["payment"], decimals=True),
                len(p["subjects"]),
                len(f["properties"]),
                ", ".join(d["type"] + " (" + d["state"] + ")" for d in f["documents"] if d["state"] != "presente"),
                ", ".join(a["code"] for a in ex["anomalies"]),
                ex["expected"]["result"],
                ex["expected"]["action"],
                f["source"],
            ]
        )
    return {
        "casi.jsonl": lines,
        "catalogo.csv": stream.getvalue(),
        "copertura.json": json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", default=SEED)
    parser.add_argument("--out", type=Path, default=DIRECTORY)
    parser.add_argument(
        "--write", action="store_true", help="Scrive i file validati. Senza questa opzione verifica il catalogo."
    )
    args = parser.parse_args()
    if args.seed != SEED and args.out.resolve() == DIRECTORY.resolve():
        parser.error("Usare --out per un seme sperimentale")
    files = artifacts(args.seed)
    if args.write:
        args.out.mkdir(parents=True, exist_ok=True)
    for name, data in files.items():
        path = args.out / name
        if args.write:
            # A concurrent reader must never see a partially written case.
            with NamedTemporaryFile(dir=args.out, delete=False) as tmp:
                tmp.write(data.encode())
            Path(tmp.name).replace(path)
        elif not path.exists() or path.read_bytes() != data.encode():
            raise SystemExit(f"{path} assente o non riproducibile")
    print(VERSION, COUNT, "pratiche verificate", json.loads(files["copertura.json"])["sha256"])
