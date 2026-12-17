"""Per-monitor inspection. Low resolution descriptors are used solely for QA, never as examples."""
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
from PIL import Image

DATA = Path(__file__).resolve().parents[1] / "data"
ROOT = DATA / "desktop-multiapp"
FIX = DATA.parent / "tests/fixtures/desktop"


def inspect(path, row):
    raw = path.read_bytes()
    with Image.open(path) as src:
        im = src.convert("RGB")
    fingerprint = sha256(raw).hexdigest()
    if row.get("sha256", fingerprint) != fingerprint or tuple(row.get("dimensione", im.size)) != im.size:
        raise ValueError(f"{path}: impronta o dimensione")
    win = row.get("window_box")
    box = row.get("viewport_box") or win or [0, 0, *im.size]
    for b in (box, win, row.get("foreground_box")):
        if b and not (0 <= b[0] < b[2] <= im.width and 0 <= b[1] < b[3] <= im.height):
            raise ValueError(f"{path}: {b}")
    crop = im.crop(box)
    levels = np.asarray(crop.convert("L"))
    changes = np.count_nonzero(np.abs(np.diff(levels.astype("int16"), axis=1)) > 35)
    features = np.asarray(im.resize((48, 27), Image.Resampling.BOX), dtype=np.float32).reshape(-1)
    return dict(sha256=fingerprint, pixel_sha256=sha256(im.tobytes()).hexdigest(),
                dimensione=im.size, area_misurata=box,
                contrasto=round(float(levels.std()), 2), bordi_per_mille=round(changes*1000/levels.size, 3),
                bianchi_pct=round(float((levels >= 248).mean())*100, 2)), features


def neighbors(rows, signatures):
    # RMS in RGB, not a judgement about semantic equivalence.
    x = np.stack(signatures)
    d = (x*x).sum(axis=1)
    diff = np.maximum(0, d[:, None] + d - 2*(x @ x.T)) / x.shape[1]
    np.fill_diagonal(diff, np.inf)
    for i, r in enumerate(rows):
        j = int(diff[i].argmin())
        r.update(vicino=rows[j]["id"], rms=round(float(np.sqrt(diff[i,j])), 2))


def review_fixture(row):
    # Direct inspection of the four frozen regression views. These are intended stressors.
    row["applicativo"] = "PEF 2.0"
    if row["id"] == "fixture-chromium-massimizzato-sotto-pannello":
        row["nodo"] = "p4"
        row["segnali"].append("banner_automazione")
    else:
        row["segnali"].append("dettaglio_tagliato_intenzionale")


def review(entries, cache=None, stage=None, *, additions=False):
    """Measure all screens and compare visual neighbours across the whole inventory."""
    rows, sig = [], []
    for r in entries:
        staged = stage and r["ammesso_trainer"] and (not additions or not (ROOT/r["file"]).exists())
        path = (stage if staged else ROOT) / r["file"]
        saved = cache / (r["sha256"]+".npz") if cache else None
        if saved and saved.exists():
            with np.load(saved) as z:
                metrics, vector = json.loads(str(z["stat"])), z["sig"]
            area = r["viewport_box"] or r["window_box"] or [0,0,*r["dimensione"]]
            if (r["sha256"] != metrics["sha256"] or area != metrics["area_misurata"]
                    or metrics["dimensione"] != r["dimensione"]):
                raise ValueError(f"{path}: cache non coerente")
        else:
            metrics, vector = inspect(path,r)
        flags = [f for f in r.get("segnali_iniziali",[]) if f not in ("area_chiara_estesa","aspetto_ripetuto")]
        if metrics["bianchi_pct"] > 90:
            flags.append("area_chiara_estesa")
        rows.append(dict(id=r["id"],file=r["file"],split=r["split"],uso=r["uso"],
                         applicativo=r["applicativo_esatto"],nodo=r["step_grafo"],pratica=r["pratica_emulatore"],
                         segnali=flags,azione=r["azione"],analogo=r.get("analogo"),**metrics))
        sig.append(vector)
    for path in sorted(FIX.glob("*.png")):
        metrics, vector = inspect(path,{})
        row = dict(id="fixture-"+path.stem,file="../../tests/fixtures/desktop/"+path.name,
                   split="regressione",uso="regressione",azione="conserva_test",
                   nodo="p"+path.stem[-1],segnali=[],**metrics)
        review_fixture(row)
        rows.append(row)
        sig.append(vector)
    for field in ("sha256","pixel_sha256"):
        if len({r[field] for r in rows}) != len(rows):
            raise ValueError(f"Duplicazione tra schermate o fixture: {field}")
    neighbors(rows,sig)
    for r in rows:
        if r["rms"] <= 6:
            r["segnali"].append("aspetto_ripetuto")
    for r,a in zip(entries,rows):
        r["segnali"] = a["segnali"]
        r["qualita"] = {k:a[k] for k in ("pixel_sha256","contrasto","bordi_per_mille","bianchi_pct","vicino","rms")}
    return rows
