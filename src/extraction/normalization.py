"""Text normalization, field classification, and dataset mismatch guard."""
import re
from difflib import SequenceMatcher
from typing import Dict, Any, Optional, Tuple, List
from extraction.fields import CSV_TO_SCHEMA
from training.evaluation import normalize_value as _strict_value

# ============================================================
# Post-processing (categorical mapping)
# ============================================================
TIPO_MAPPING: Dict[str, str] = {
    "mutui spesa": "BPI Mutui",
    "mutuo spesa": "BPI Mutui",
    "bpi mutui": "BPI Mutui",
}

def normalize_tipo(val: Any) -> Any:
    if val is None:
        return None
    s = str(val).strip()
    if not s:
        return None
    key = s.lower()
    return TIPO_MAPPING.get(key, s)

# ============================================================
# Basic Normalizers
# ============================================================
def is_nullish(v: Any) -> bool:
    if v is None:
        return True
    s = str(v).strip().lower()
    return s in ("", "n/d", "nd", "---", "null", "none", "nan")

def norm_text(x: Any) -> str:
    s = "" if x is None else str(x)
    s = s.strip()
    s = re.sub(r"\s+", " ", s)
    return s.lower()

def normalize_ndg(value: Any) -> Optional[str]:
    """Identity key for an NDG, or None when it was not read.

    Deliberately not norm_number_str(): that is a quantity normalizer and reads
    the dot as a decimal separator, so "12.345" becomes "12.35" (splitting one
    practice in two) and "12345/A" becomes "12345.00" (merging two distinct
    practices). An NDG is an identifier: keep the alphanumerics, uppercase, and
    drop leading zeros only when what remains is all digits.
    """
    if is_nullish(value):
        return None
    cleaned = re.sub(r"[^0-9A-Za-z]", "", str(value)).upper()
    if cleaned.isdigit():
        cleaned = cleaned.lstrip("0") or "0"
    return cleaned or None

def norm_number_str(x: Any) -> str:
    if x is None:
        return ""
    s = str(x).strip().replace("€", "").replace(" ", "")
    neg = s.startswith("-")
    if "," in s:
        # Italian format: comma is the decimal separator, dots are thousands.
        s = s.replace(".", "").replace(",", ".")
    elif s.count(".") > 1:
        # Multiple dots, no comma -> all thousands separators (e.g. 1.234.567).
        s = s.replace(".", "")
    # A single dot with no comma is genuinely ambiguous (thousands vs decimal);
    # left untouched so a plain decimal like "36177.00" is not corrupted.
    s = re.sub(r"[^\d.]", "", s)
    try:
        if not s:
            return ""
        val = float(s)
        return f"{-val:.2f}" if neg else f"{val:.2f}"
    except ValueError:
        return s.strip()

def escape_csv_formula(value: Any) -> Any:
    """Neutralize CSV/formula injection (CWE-1236).

    Extracted values are untrusted OCR content and the exports are opened in
    Excel. Prefix any string a spreadsheet would evaluate as a formula
    (leading =, +, -, @, tab, or CR) with a single quote so it renders as text.
    Non-string values pass through unchanged.
    """
    if isinstance(value, str) and value[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + value
    return value

# ============================================================
# Field handling
# ============================================================
def apply_pef_coherence(fields: dict[str, dict[str, Any]]) -> None:
    t_evid_b = safe_field(fields, "tooltip_evidenze_b")
    if not is_nullish(t_evid_b.get("value")):
        curr_evid = safe_field(fields, "evidenze")
        val_evid = str(curr_evid.get("value") or "")
        if is_nullish(val_evid) or re.match(r"^\d+(\.\d+)?$", val_evid):
            safe_set_field(fields, "evidenze", value="B", confidence=t_evid_b.get("confidence"))

    key = "tooltip_descrizione_bmb"
    tooltip = safe_field(fields, key)
    text = tooltip["value"]
    if is_nullish(text):
        return
    tipo = safe_field(fields, "tipo")["value"]
    # Product and evidence hovers both contain "Origination Bstore".
    # Only the product includes the BPI Mutui prefix (or an explicit BMB code).
    product = re.search(r"\bBMB\b|\bBPI\s+Mutui\s+Origination\s+Bstore\b", str(text), re.I)
    if not product or norm_text(tipo) in {"bms", "bmm"}:
        fields[key] = safe_field({}, key)
    elif is_nullish(tipo):
        safe_set_field(fields, "tipo", value="BMB", confidence=tooltip["confidence"])


def safe_field(fields: Dict[str, Any], key: str) -> Dict[str, Any]:
    f = (fields or {}).get(key)
    if isinstance(f, dict):
        return {
            "value": f.get("value"),
            "confidence": float(f.get("confidence", 0.0) or 0.0),
            "evidence_text": f.get("evidence_text"),
            "section": f.get("section"),
        }
    return {"value": None, "confidence": 0.0, "evidence_text": None, "section": None}

def safe_set_field(fields: Dict[str, Any], key: str, *, value=None, confidence=None, evidence_text=None, section=None) -> None:
    if fields is None:
        return
    f = fields.get(key)
    if not isinstance(f, dict):
        f = {"value": None, "confidence": 0.0, "evidence_text": None, "section": None}
        fields[key] = f
    if value is not None or f.get("value") is None:
        f["value"] = value
    if confidence is not None:
        f["confidence"] = float(confidence or 0.0)
    if evidence_text is not None:
        f["evidence_text"] = evidence_text
    if section is not None:
        f["section"] = section

def pick_best(f1: Dict[str, Any], f2: Dict[str, Any]) -> Dict[str, Any]:
    v1 = f1.get("value")
    v2 = f2.get("value")
    if is_nullish(v1) and not is_nullish(v2):
        return f2
    if not is_nullish(v1) and is_nullish(v2):
        return f1
    c1 = f1.get("confidence", 0.0) or 0.0
    c2 = f2.get("confidence", 0.0) or 0.0
    return f1 if c1 >= c2 else f2

def merge_field_sources(
    field_sources: Dict[str, str],
    field_key: str,
    current: Dict[str, Any],
    candidate: Dict[str, Any],
    candidate_source: str,
) -> Dict[str, Any]:
    # Contract: pick_best() must return one of its two inputs by identity (never
    # a copy/merge). Source attribution relies on the `chosen is candidate`
    # check below — if pick_best ever returns a new dict, sources silently freeze
    # on the current value.
    chosen = pick_best(current, candidate)
    if chosen is candidate:
        field_sources[field_key] = candidate_source
    return chosen

# ============================================================
# Classification (Accuracy)
# ============================================================
# Compared as quantities ("36.177,00" == "36177.00").
QUANTITY_FIELDS = frozenset({"importo_euro"})
# Compared as codes: an "F1" read as "1" or "G1" is a different fido (ADR 0054).
IDENTIFIER_CODE_FIELDS = frozenset({"n_fido", "rapporto"})

def classify_field(gt_val: Any, pred_val: Any, field_key: Optional[str] = None) -> Tuple[str, str]:
    """Returns (status, reason). Status: OK, WRONG, MISSING, HALLUCINATED, OK_NULL."""
    gt_null = is_nullish(gt_val) or (str(gt_val).strip().lower() == "nan")
    pr_null = is_nullish(pred_val)

    if gt_null and pr_null:
        return "OK_NULL", ""
    if not gt_null and pr_null:
        return "MISSING", "Valore presente in GT ma non estratto."
    if gt_null and not pr_null:
        return "HALLUCINATED", f"Valore estratto ('{pred_val}') ma assente in GT."

    # Both present
    if field_key and field_key.lower() in ("ndg", "ndg_1", "ndg_2", "ndg_3", "ndg_4"):
        gt_ndg = normalize_ndg(gt_val)
        pr_ndg = normalize_ndg(pred_val)
        if gt_ndg == pr_ndg:
            return "OK", ""
        return "WRONG", f"Mismatch NDG: GT='{gt_ndg}' vs PRED='{pr_ndg}'"

    # Fido and rapporto codes are identifiers, not quantities or prose: compared
    # like the training evaluator does, ignoring only spacing and case (ADR 0054).
    if field_key in IDENTIFIER_CODE_FIELDS:
        if _strict_value(field_key, gt_val) == _strict_value(field_key, pred_val):
            return "OK", ""
        return "WRONG", f"Mismatch codice: GT='{gt_val}' vs PRED='{pred_val}'"

    # Check if it's a numeric field
    if field_key and field_key.lower() in QUANTITY_FIELDS:
        gt_n = norm_number_str(gt_val)
        pr_n = norm_number_str(pred_val)
        if gt_n == pr_n:
            return "OK", ""
        return "WRONG", f"Mismatch numerico: GT='{gt_n}' vs PRED='{pr_n}'"

    # Text fields
    t1 = norm_text(gt_val)
    t2 = norm_text(pred_val)
    if t1 == t2:
        return "OK", ""
    
    # Fuzzy match for long texts
    if len(t1) > 20:
        ratio = SequenceMatcher(None, t1, t2).ratio()
        if ratio >= 0.85:
            return "OK", f"Fuzzy match: {ratio:.2f}"
        return "WRONG", f"Fuzzy match insufficient: {ratio:.2f}"

    return "WRONG", f"Mismatch testuale: GT='{t1}' vs PRED='{t2}'"

def get_pred_value_for_gt_key(pred: Dict[str, Any], gt_key: str) -> Tuple[Optional[str], Any, float, Optional[str], Optional[str]]:
    """Helper for evaluation to find the predicted value and meta given a GT key."""
    schema_key = CSV_TO_SCHEMA.get(gt_key)
    if not schema_key:
        return None, None, 0.0, None, None
    
    f_data = safe_field(pred.get("fields", {}), schema_key)
    return schema_key, f_data["value"], f_data["confidence"], f_data["evidence_text"], f_data["section"]

# ============================================================
# Dataset Mismatch Guard
# ============================================================
def _resolve_anchor_value(fields: Dict[str, Any], soggetti: List[Dict[str, Any]], key: str) -> Optional[str]:
    # Try fields first
    val = (fields.get(key) or {}).get("value")
    if not is_nullish(val):
        return str(val)
    # Try soggetti
    for s in soggetti:
        val = s.get(key)
        if not is_nullish(val):
            return str(val)
    return None

def dataset_mismatch_guard(gt_kv: Dict[str, Any], pred: Dict[str, Any]) -> bool:
    """True if NDG or Denominazione mismatch heavily, suggesting wrong GT row for this screen."""
    gt_ndg = gt_kv.get("NDG") or gt_kv.get("ndg")
    gt_den = gt_kv.get("Denom.") or gt_kv.get("DENOMINAZIONE")
    
    pred_fields = pred.get("fields", {}) or {}
    soggetti = pred.get("soggetti") or []
    
    pr_ndg = _resolve_anchor_value(pred_fields, soggetti, "ndg")
    pr_den = _resolve_anchor_value(pred_fields, soggetti, "denominazione")
    
    if gt_ndg and pr_ndg and normalize_ndg(gt_ndg) != normalize_ndg(pr_ndg):
        return True
    if gt_den and pr_den and norm_text(gt_den) != norm_text(pr_den):
        return True
    return False
