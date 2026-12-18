"""Fit selected LiLT output rows on synthetic PEF training words and audit them on validation only."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from collections.abc import Iterator
import gzip
import hashlib
import json
from pathlib import Path
import sys
from typing import Any, TYPE_CHECKING

if TYPE_CHECKING:
    from torch import Tensor

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / sub) for sub in ("src", "src/edge-agent", "bper-emulator/desktop")]
from layout_fields import MODEL, Row, compare_readings, report_predictions, select_rows
from training.evaluation import classify_value, decode_fields
from training.model import encode_chunks
from tools.window_shape_corpus import lot_width_bucket

DATA = ROOT / "data/pef-beta/lilt-layout-v2"
TRAIN = DATA / "train/samples.jsonl.gz"
PROBE = DATA / "val/probe.jsonl.gz"
CLIENT = DATA / "val/client-inputs.jsonl.gz"
LEGACY = DATA.parent / "lilt/val/samples.jsonl.gz"
REPLAY = LEGACY.parents[1] / "train"
GUARANTEE = ["tooltip_descrizione_consap_dr_bis"]
LIST = ["creazione", "denominazione", "evidenze"]
NOTES = ["note_della_richiesta"]
# Select on the native probe only. Older practices and client preprocessing act as vetoes.
TARGETS = GUARANTEE + LIST + NOTES
VARIANTS = [GUARANTEE, ["creazione"], ["denominazione"], NOTES, ["creazione", "evidenze"] + NOTES,
            LIST + NOTES, GUARANTEE + ["creazione", "evidenze"] + NOTES, TARGETS]
NAME_CONFIDENCE = 0.99
POSITIVE_WEIGHT = 2.0
POSITIVE_WEIGHTS = {k: 8.0 if k in GUARANTEE else POSITIVE_WEIGHT for k in TARGETS}
L2 = 3e-6
ITERATIONS = 80


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read_rows(path: Path) -> list[Row]:
    with (gzip.open(path, "rt", encoding="utf-8") if path.suffix == ".gz" else path.open(encoding="utf-8")) as f:
        return [json.loads(line) for line in f]


def check_training(rows: list[Row], samples: list[Row], held: set[str]) -> None:
    allowed = select_rows(rows, True)
    ids = {r["id"]: r for r in allowed}
    if (not allowed or len(ids) != len(allowed) or len(samples) != len(ids)
            or len({r["sha256"] for r in allowed}) != len(ids) or set(ids) != {s["id"] for s in samples}):
        raise ValueError("Supply all and only the distinct fitting rows")
    for s in samples:
        row = ids[s["id"]]
        if (s["practice"] in held or len(s["words"]) != len(s["labels"])
                or any(s[k] != row[k] for k in ("split", "practice", "sha256", "image_size", "view", "values"))):
            raise ValueError(f"Training sample outside its manifest: {s['id']}")


def signature(sample: Row) -> str:
    inputs = {k: sample[k] for k in ("words", "image_size")}
    data = json.dumps(inputs, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(data.encode()).hexdigest()


def compare(before: list[Row], after: list[Row]) -> Row:
    delta = compare_readings(before, after)
    previous = {r["id"]: r for r in before}
    unsafe, gains, unresolved = [], [], []
    for row in after:
        uid = row["id"]
        old = previous[uid]
        for key, outcome in row["status"].items():
            was = old["status"][key]
            cell = dict(id=uid, field=key, before=was, after=outcome)
            # P1 withheld these two client popups because the credit link is unreadable.
            # A matching string alone cannot supply new evidence on identical OCR lines.
            if "practice_ok" in old and key in GUARANTEE and was == "missing" and outcome != "missing":
                unsafe.append(dict(**cell, reason="unlinked client guarantee"))
            if outcome != "correct":
                unresolved.append(cell)
                if outcome in ("wrong", "hallucinated") and (
                        was != outcome or old["predictions"].get(key) != row["predictions"].get(key)):
                    unsafe.append(cell)
            elif was != "correct":
                gains.append(cell)
        for key in row["extra_fields"]:
            if key not in old["extra_fields"] or old["predictions"].get(key) != row["predictions"].get(key):
                unsafe.append(dict(id=uid, field=key, reason="unverified extra value"))
        for key in ("practice_ok", "review"):
            if row.get(key) != old.get(key):
                unsafe.append(dict(id=uid, field=key, reason="changed client check"))
    return dict(**delta, gains=gains, unresolved=unresolved, unsafe=unsafe,
                safe=not (delta["losses"] or delta["invented_phases"] or unsafe))


def protect_names(labels: Tensor, scores: Tensor, name_index: int) -> Tensor:
    """Do not train against strong name tags on clipped, unannotated list cells."""
    mask = (labels == 0) & (scores.softmax(1)[:, name_index] > NAME_CONFIDENCE)
    return labels.masked_fill(mask, -100)


def fit_rows(x: Tensor, labels: Tensor, weight: Tensor, bias: Tensor, targets: list[int],
             weights: list[float] | None = None) -> tuple[Tensor, Tensor]:
    """Fit regularized logit shifts against each role's strongest frozen competitor."""
    import torch
    from torch.nn import functional as F

    if not targets or 0 in targets or len(set(targets)) != len(targets):
        raise ValueError("Expected distinct non-background roles")
    keep = labels != -100
    x, labels = x[keep], labels[keep]
    cols = torch.tensor(targets)
    y = (labels[:, None] == cols).float()
    if not y.any(0).all() or y.all(0).any():
        raise ValueError("Each role needs both positive and negative training words")
    z = F.linear(x, weight, bias)
    top = z.topk(2, dim=1)
    other = torch.where(top.indices[:, :1] == cols, top.values[:, 1:], top.values[:, :1])
    offset = z[:, cols] - other
    dw = torch.zeros_like(weight[cols], requires_grad=True)
    db = torch.zeros_like(bias[cols], requires_grad=True)
    optimizer = torch.optim.LBFGS([dw, db], max_iter=ITERATIONS, line_search_fn="strong_wolfe")
    positive = torch.tensor(weights if weights is not None else POSITIVE_WEIGHT)

    def loss() -> Tensor:
        optimizer.zero_grad()
        score = offset + F.linear(x, dw, db)
        error = F.binary_cross_entropy_with_logits(score, y, pos_weight=positive, reduction="sum")
        objective = error / len(x) + 0.5 * L2 * (dw.square().sum() + db.square().sum())
        objective.backward()
        return objective

    optimizer.step(loss)
    w, b = weight.clone(), bias.clone()
    w[cols] += dw.detach()
    b[cols] += db.detach()
    if not (w.isfinite().all() and b.isfinite().all()):
        raise ValueError("Non-finite classifier")
    return w, b


def bind_cache(folder: Path, inputs: dict[str, str]) -> None:
    """Reject the entire feature store when the encoder, tokenizer or chunking changes."""
    folder.mkdir(parents=True, exist_ok=True)
    identity = folder / "encoder.json"
    if identity.is_file():
        if json.loads(identity.read_text(encoding="utf-8")) != inputs:
            raise ValueError("Cache belongs to another encoder")
    elif any(folder.iterdir()):
        raise ValueError("Choose an empty directory for a new cache")
    else:
        identity.write_text(json.dumps(inputs, sort_keys=True), encoding="utf-8")


class Features:
    """Use only the first subword state of each word, exactly as training.model.predict does."""

    def __init__(self, path: Path, roles: list[str], dimension: int) -> None:
        self.folder, self.roles, self.dimension = path, roles, dimension
        self.model: Any = None
        self.tokenizer: Any = None

    def encode(self, sample: Row) -> Tensor:
        import torch
        from transformers import AutoTokenizer, LiltForTokenClassification

        if self.model is None:
            self.tokenizer = AutoTokenizer.from_pretrained(MODEL, use_fast=True, local_files_only=True)
            self.model = LiltForTokenClassification.from_pretrained(MODEL, local_files_only=True).eval()
        inputs = {k: sample[k] for k in ("words", "image_size")}
        out = torch.empty((len(inputs["words"]), self.dimension))
        seen = set()
        with torch.inference_mode():
            for chunk in encode_chunks(inputs, self.tokenizer, self.roles):
                tensors = {k: torch.tensor([chunk[k]]) for k in ("input_ids", "attention_mask", "bbox")}
                hidden = self.model.lilt(**tensors).last_hidden_state[0]
                for i, local in enumerate(chunk["word_ids"]):
                    if local is not None:
                        source = chunk["group"][local]
                        if source not in seen:
                            out[source] = hidden[i]
                            seen.add(source)
        if len(seen) != len(out):
            raise ValueError(f"Missing features for {sample['id']}")
        return out

    def read(self, group: str, sample: Row) -> Tensor:
        import numpy as np
        import torch
        name = sample["id"]
        if not name or Path(name).name != name:
            raise ValueError("Invalid sample name")
        path = self.folder / group / (name + ".npz")
        key = signature(sample)
        if path.exists():
            with np.load(path, allow_pickle=False) as archive:
                if archive["signature"].item() != key:
                    raise ValueError(f"Stale OCR features for {name}")
                x = torch.from_numpy(archive["x"])
        else:
            x = self.encode(sample)
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(".tmp")
            with tmp.open("wb") as stream:
                np.savez(stream, signature=key, x=x.numpy())
            tmp.replace(path)
        if (x.shape != (len(sample["words"]), self.dimension) or x.dtype != torch.float32
                or not x.isfinite().all()):
            raise ValueError(f"Invalid feature matrix for {name}")
        return x


def classify(features: Tensor, w: Tensor, b: Tensor, roles: list[str]) -> tuple[list[str], list[float]]:
    from torch.nn.functional import linear
    prob, indices = linear(features, w, b).softmax(-1).max(dim=1)
    return [roles[i] for i in indices.tolist()], [round(score, 6) for score in prob.tolist()]


def client_read(sample: Row, tags: list[str], scores: list[float]) -> tuple[Row, list[str], str | None]:
    from offline_extraction import build_extraction_result, _role_confidences, extract_practice_number
    from text_views import verify_credit_tips
    review: set[str] = set()
    inputs = {k: sample[k] for k in ("words", "image_size")}
    fields = decode_fields(inputs, tags, scores, review=review) if sample["in_scope"] else {}
    tips = verify_credit_tips(sample["lines"], fields)
    number, source = extract_practice_number(sample["words"], sample["lines"])
    result = build_extraction_result("Gestione Fidi e Garanzie", fields, _role_confidences(tags, scores),
                                     practice_number=number, practice_source=source, code_review=review, ocr_tips=tips)
    return {k: v["value"] for k, v in result["fields"].items() if v["value"] is not None}, sorted(review), number


def input_size(group: str, row: Row, folder: Path = DATA / "val") -> list[int]:
    """The client rescales smaller pages before producing OCR coordinates."""
    if group != "prep":
        return row["image_size"]
    from PIL import Image
    from image_ops import _auto_scale_factor

    with Image.open(folder / row["file"]) as image:
        if list(image.size) != row["image_size"]:
            raise ValueError(f"Native dimensions disagree for {row['file']}")
        scale = _auto_scale_factor(image)
        return [int(side * scale) for side in image.size]


def evaluate(group: str, samples: list[Row], rows: list[Row], xs: list[Tensor],
             w: Tensor, b: Tensor, roles: list[str]) -> Row:
    predictions = []
    results = []
    counts: dict[str, Counter[str]] = defaultdict(Counter)
    for s, row, x in zip(samples, rows, xs, strict=True):
        if s["id"] != row["id"] or s["sha256"] != row["sha256"] or s["image_size"] != input_size(group, row):
            raise ValueError(f"Image and OCR disagree for {s['id']}")
        tags, scores = classify(x, w, b, roles)
        metadata: Row = {}
        if group == "prep":
            fields, review, number = client_read(s, tags, scores)
            if row["view"] == "p7":
                raw = decode_fields({k: s[k] for k in ("words", "image_size")}, tags, scores)
                metadata["raw_guarantee"] = classify_value(GUARANTEE[0], row["values"][GUARANTEE[0]],
                                                            raw.get(GUARANTEE[0]))
            metadata.update(review=review, practice_ok=number == row["number"])
        else:
            inputs = {k: s[k] for k in ("words", "image_size")}
            fields = decode_fields(inputs, tags, scores) if s["in_scope"] else {}
        if group == "val":
            predictions.append(fields)
            continue
        width, height = row["image_size"]
        shape = row.get("shape", f"{width}x{height}@100")
        status = {k: classify_value(k, v, fields.get(k)) for k, v in row["values"].items()}
        for key, outcome in status.items():
            for label in ("all", "key:" + key, "view:" + row["view"], shape, "width:" + lot_width_bucket(width)):
                counts[label][outcome] += 1
        results.append(dict(id=s["id"], values=row["values"], shape=shape, pair=row.get("pair", s["id"]),
                            predictions=fields, status=status, extra_fields=sorted(set(fields) - set(status)),
                            blank_phase_reported=False, **metadata))
    if group == "val":
        return report_predictions(samples, rows, predictions)
    return dict(groups=counts, results=results)


def verify_baseline(group: str, scores: Row, reference: Row) -> None:
    saved = reference["results"]
    current = {r["id"]: r for r in scores["results"]}
    if len(saved) != len(current) or set(current) != {r["id"] for r in saved}:
        raise ValueError("Incomplete validation replay")
    for old in saved:
        row = current[old["id"]]
        if group == "prep":
            matches = (row["status"] == old["after"] and row["review"] == old["review"]
                       and row["practice_ok"] == old["practice_ok"])
        else:
            matches = all(row[k] == old[k] for k in ("status", "predictions", "blank_phase_reported", "values"))
        if not matches:
            raise ValueError(f"P1 baseline drift: {row['id']}")


def variants(weight: Tensor, bias: Tensor, fitted: tuple[Tensor, Tensor],
             roles: list[str]) -> Iterator[tuple[list[str], float, Tensor, Tensor]]:
    """Also try a conservative interpolation on the rare guarantee class."""
    for keys in VARIANTS:
        indices = [roles.index(k) for k in keys]
        w, b = weight.clone(), bias.clone()
        w[indices], b[indices] = fitted[0][indices], fitted[1][indices]
        if GUARANTEE[0] in keys:
            i = roles.index(GUARANTEE[0])
            mild_w, mild_b = w.clone(), b.clone()
            mild_w[i] = weight[i] + 0.9 * (w[i] - weight[i])
            mild_b[i] = bias[i] + 0.9 * (b[i] - bias[i])
            yield keys, 0.9, mild_w, mild_b
        yield keys, float(GUARANTEE[0] in keys), w, b


def load_head(path: Path, base_hash: str, roles: list[str]) -> tuple[Tensor, Tensor]:
    """Read an experimental head, never editing an installed checkpoint."""
    from safetensors import safe_open
    with safe_open(path, framework="pt", device="cpu") as f:
        meta = f.metadata() or {}
        if meta.get("base_sha256") != base_hash or json.loads(meta.get("roles", "[]")) != roles:
            raise ValueError("Candidate and base checkpoint are incompatible")
        w, b = f.get_tensor("classifier.weight"), f.get_tensor("classifier.bias")
    if w.ndim != 2 or w.shape[0] != len(roles) or b.shape != (len(roles),) or not (
            w.isfinite().all() and b.isfinite().all()):
        raise ValueError("Invalid candidate")
    return w, b


def validation_data() -> dict[str, tuple[list[Row], list[Row]]]:
    val = read_rows(DATA / "val/manifest.jsonl")
    probe = read_rows(PROBE)
    client = read_rows(CLIENT)
    legacy = read_rows(LEGACY)
    subset = select_rows(val, False)
    fidi = {r["id"]: r for r in subset if r["view"] in ("p5", "p6", "p7", "p8")}
    if (len(client) != len(fidi) or set(fidi) != {s["id"] for s in client}
            or any(s["split"] != "val" for s in probe + client + legacy)
            or any(digest(DATA / "val" / r["file"]) != r["sha256"] for r in subset)):
        raise ValueError("Invalid validation data")
    return {"val": (probe, subset), "prep": (client, [fidi[s["id"]] for s in client]), "legacy": (legacy, legacy)}


def base_model() -> tuple[list[str], Tensor, Tensor, dict[str, str]]:
    from safetensors import safe_open
    import transformers
    import torch

    roles = json.loads((MODEL / "labelmap.json").read_text(encoding="utf-8"))["roles"]
    mapping = json.loads((MODEL / "config.json").read_text(encoding="utf-8"))["id2label"]
    if roles[0] != "O" or mapping != {str(i): key for i, key in enumerate(roles)}:
        raise ValueError("Label ordering mismatch")
    checkpoint = MODEL / "model.safetensors"
    with safe_open(checkpoint, framework="pt", device="cpu") as f:
        w, b = f.get_tensor("classifier.weight"), f.get_tensor("classifier.bias")
    inputs = {path.name: digest(path) for path in (checkpoint, MODEL / "labelmap.json", MODEL / "config.json",
                                                 MODEL / "tokenizer.json", MODEL / "tokenizer_config.json",
                                                 ROOT / "src/training/model.py")}
    inputs.update(torch=str(torch.__version__), transformers=transformers.__version__)
    return roles, w, b, inputs


def choose(deltas: list[Row]) -> int | None:
    """Break ties by declaration order, favoring fewer edited rows."""
    eligible = [i for i, d in enumerate(deltas) if d["safe"] and not d.get("vetoes") and d["all"]["gained"] > 0]
    return max(eligible, key=lambda i: deltas[i]["all"]["gained"], default=None)


def rehearsal_rows(rows: list[Row], samples: list[Row], held: set[str]) -> list[Row]:
    """The earlier synthetic corpus has a different spelling of the long 457 popup."""
    allowed = [r for r in rows if r["vista"] == "p7" and r["fit"]]
    selected = [s for s in samples if s["view"] == "p7"]
    if not allowed or len(allowed) != len(selected) or len({r["sha256"] for r in allowed}) != len(allowed):
        raise ValueError("Invalid training replay population")
    for r, s in zip(allowed, selected, strict=True):
        if (r["split"] != "train" or r["practice"] in held or len(s["words"]) != len(s["labels"])
                or any(r[k] != s[k] for k in ("split", "practice", "id", "sha256", "image_size"))):
            raise ValueError(f"Forbidden replay row: {s['id']}")
    return selected


def fit(samples: list[Row], replay: list[Row], cache: Features, roles: list[str], w: Tensor, b: Tensor,
        training: Row) -> tuple[Tensor, Tensor]:
    import torch

    lookup = {role: i for i, role in enumerate(roles)}
    lookup["IGNORE"] = -100
    labels = torch.tensor([lookup[key] for s in samples for key in s["labels"]])
    xs = torch.cat([cache.read("train", s) for s in samples])
    targets = [roles.index(k) for k in TARGETS]
    updated = protect_names(labels, torch.nn.functional.linear(xs, w, b), roles.index("denominazione"))
    training["excluded_name_fragments"] = int((labels != updated).sum())
    labels = updated
    training["words_used"] = int((labels != -100).sum())
    print(f"Fitting {len(targets)} rows on {int((labels != -100).sum())} words", flush=True)
    fitted_w, fitted_b = fit_rows(xs, labels, w, b, targets, [POSITIVE_WEIGHTS[k] for k in TARGETS])
    # Rehearse only the guarantee. No update of another row may use the older inputs.
    extra = torch.cat([cache.read("replay", s) for s in replay])
    extra_labels = torch.tensor([lookup[key] for s in replay for key in s["labels"]])
    extra_labels = protect_names(extra_labels, torch.nn.functional.linear(extra, w, b), roles.index("denominazione"))
    training["guarantee_rehearsal"] = dict(ids=[s["id"] for s in replay], words=int((extra_labels != -100).sum()),
                                          positives=int((extra_labels == targets[0]).sum()))
    replay_w, replay_b = fit_rows(torch.cat([xs, extra]), torch.cat([labels, extra_labels]), w, b, [targets[0]],
                                  [POSITIVE_WEIGHTS[GUARANTEE[0]]])
    fitted_w[targets[0]], fitted_b[targets[0]] = replay_w[targets[0]], replay_b[targets[0]]
    return fitted_w, fitted_b


def audit(data: dict[str, tuple[list[Row], list[Row]]], cache: Features, roles: list[str],
          w: Tensor, b: Tensor, fitted: tuple[Tensor, Tensor], report: Row) -> tuple[Tensor, Tensor] | None:
    features = {g: [cache.read(g, s) for s in ss] for g, (ss, _) in data.items()}
    baseline = {g: evaluate(g, ss, rr, features[g], w, b, roles) for g, (ss, rr) in data.items()}
    for group, filename in (("val", "probe-results.json"), ("prep", "client-fidi.json")):
        verify_baseline(group, baseline[group], json.loads((DATA / "val" / filename).read_text(encoding="utf-8")))
    options = list(variants(w, b, fitted, roles))
    trials = []
    for keys, strength, cw, cb in options:
        panels = {}
        for group, (samples, rows) in data.items():
            trial = evaluate(group, samples, rows, features[group], cw, cb, roles)
            delta = compare(baseline[group]["results"], trial["results"])
            panels[group] = {k: delta[k] for k in ("safe", "all", "losses", "unsafe", "invented_phases")}
        vetoes = [g for g, d in panels.items() if not d["safe"]]
        trials.append(dict(rows=keys, strength=strength, vetoes=vetoes, panels=panels,
                           safe=panels["val"]["safe"], all=panels["val"]["all"]))
        print(keys, strength, panels["val"]["all"], "vetoes", vetoes, flush=True)
    report["trials"] = trials
    index = choose(trials)
    if index is None:
        return None

    keys, strength, candidate_w, candidate_b = options[index]
    report.update(selected_rows=keys, guarantee_strength=strength)
    accepted = True
    for group, (samples, rows) in data.items():
        before, xs = baseline[group], features[group]
        after = evaluate(group, samples, rows, xs, candidate_w, candidate_b, roles)
        delta = compare(before["results"], after["results"])
        report[group] = dict(pages=len(rows), before=before["groups"], after=after["groups"], comparison=delta)
        if group == "val":
            report[group].update(common=after["common"], blank_phase=after["blank_phase"],
                                 extras_before=before["extra_fields"], extras_after=after["extra_fields"])
        if group == "prep":
            report[group]["practice_ok"] = sum(r["practice_ok"] for r in after["results"])
            report[group]["guarantees"] = [
                dict(id=r["id"], raw_before=old["raw_guarantee"], raw_after=r["raw_guarantee"],
                     client_before=old["status"][GUARANTEE[0]], client_after=r["status"][GUARANTEE[0]])
                for old, r in zip(before["results"], after["results"], strict=True) if "raw_guarantee" in r]
        accepted &= delta["safe"]
        print(group, delta["all"], "safe", delta["safe"], flush=True)
    return (candidate_w, candidate_b) if accepted else None


def train(folder: Path, out: Path) -> bool:
    import torch
    from safetensors.torch import save_file
    from pef_layout import profiles

    if out.exists() or any(p.resolve().is_relative_to(MODEL.resolve()) for p in (out, folder)):
        raise ValueError("Choose a fresh candidate directory and keep all outputs outside models/lilt")
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    roles, w, b, inputs = base_model()
    base_hash = inputs["model.safetensors"]
    ref = json.loads((DATA / "val/probe-results.json").read_text(encoding="utf-8"))
    if (ref["model_sha256"] != base_hash or digest(PROBE) != ref["probe_sha256"]
            or any(digest(ROOT / path) != checksum for path, checksum in ref["inputs"].items())):
        raise ValueError("Expected the frozen P1 weights, decoder and native validation inputs")
    validation = validation_data()
    samples = read_rows(TRAIN)
    rows = read_rows(DATA / "train/manifest.jsonl")
    held = {p["practice"] for p in profiles() if p["split"] != "train"}
    held.update(r["practice"] for _, batch in validation.values() for r in batch)
    check_training(rows, samples, held)
    if len(samples) != json.loads((DATA / "summary.json").read_text(encoding="utf-8"))["train"]["fit"]:
        raise ValueError("Incomplete fitting corpus")
    manifests = read_rows(REPLAY / "manifest.jsonl")
    replay = rehearsal_rows(manifests, read_rows(REPLAY / "samples.jsonl.gz"),
                            held | {s["practice"] for s in samples})
    images = {s["sha256"] for s in samples} | {s["sha256"] for subset, _ in validation.values() for s in subset}
    for r in manifests:
        if r["vista"] == "p7" and r["fit"] and (
                r["sha256"] in images or digest(REPLAY / r["file"]) != r["sha256"]):
            raise ValueError("Duplicate or corrupt training replay image")
    bind_cache(folder, inputs)
    cache = Features(folder, roles, w.shape[1])
    paths = [TRAIN, PROBE, LEGACY, CLIENT, REPLAY / "manifest.jsonl", REPLAY / "samples.jsonl.gz",
             DATA / "train/manifest.jsonl", DATA / "val/manifest.jsonl",
             DATA / "val/probe-results.json", DATA / "val/client-fidi.json", ROOT / "src/edge-agent/text_views.py",
             ROOT / "src/edge-agent/image_ops.py",
             Path(__file__).resolve()]
    training = dict(pages=len(samples), practices=len({s["practice"] for s in samples}),
                    shapes=Counter(r["shape"] for r in select_rows(rows, True)),
                    in_scope=sum(s["in_scope"] for s in samples),
                    labels=Counter(key for s in samples for key in s["labels"]),
                    unmatched=Counter(key for s in samples for key in s["unmatched"]))
    report: Row = dict(encoder=inputs, inputs={str(p.relative_to(ROOT)): digest(p) for p in paths},
                       training=training, optimizer=dict(name="LBFGS", max_iter=ITERATIONS,
                       positive_weight=POSITIVE_WEIGHTS, name_confidence=NAME_CONFIDENCE, l2=L2), metric=ref["metric"], test_used=False)
    fitted = fit(samples, replay, cache, roles, w, b, training)
    candidate = audit(validation, cache, roles, w, b, fitted, report)
    out.mkdir(parents=True, exist_ok=False)
    report["validation_passed"] = candidate is not None
    if candidate is not None:
        head = out / "classifier.safetensors"
        save_file({"classifier.weight": candidate[0], "classifier.bias": candidate[1]}, head,
                  metadata={"base_sha256": base_hash, "roles": json.dumps(roles)})
        saved = load_head(head, base_hash, roles)
        if not all(torch.equal(x, y) for x, y in zip(saved, candidate, strict=True)):
            raise ValueError("Saved weights differ from the selected classifier")
        report["classifier_sha256"] = digest(head)
    (out / "validation.json").write_text(json.dumps(report, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
                                         encoding="utf-8")
    return candidate is not None


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", required=True, type=Path, help="Local frozen word features, outside the repository")
    parser.add_argument("--out", required=True, type=Path, help="New candidate directory")
    args = parser.parse_args()
    if not train(args.cache, args.out):
        raise SystemExit("No safe validation gain. No candidate exported.")


if __name__ == "__main__":
    main()
