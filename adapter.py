"""Adapter: extract/facts.py fact schema (v1.0)  ->  rules/rules.py fact schema.

The two modules were written separately.  This file is the single place where their
vocabularies are reconciled.  Differences handled here:

  extract/facts.py                         rules/rules.py
  ---------------------------------------  ---------------------------------------------
  fact_type max_dose                       kind "max_daily" (any capped amount; basis says
                                           per_day / per_dose / per_kg_day ...)
  fact_type renal_adjustment (band)        kind "renal", condition.renal{metric,lo,hi,...}
  renal_adjustment (no band, strong        kind "contraindication", condition.renal with
    action: contraindicated/avoid/...)     metric "unspecified" (categorical statement)
  fact_type hepatic_adjustment             kind "hepatic", condition.hepatic{system,class},
                                           one adapted fact per Child-Pugh class/severity
  fact_type pediatric_dose                 kind "pediatric", population "pediatric",
                                           condition.age / condition.weight
  fact_type dialysis                       kind "dose", condition.renal.dialysis, "_dialysis"
                                           (supplemental dosing; rules has no dialysis kind)
  band {lo, lo_inclusive, hi, hi_inclusive}  {lo, lo_incl, hi, hi_incl}
  metric "CrCl" / "eGFR" + unit            "CLcr" / "eGFR_indexed" (mL/min/1.73m2) /
                                           "eGFR_abs" (mL/min) / "unspecified"
  quantity.per ["kg","day"] etc.           basis per_kg_day / per_kg / per_day / per_m2 /
                                           per_week / per_dose (frequency known) / None
  quantity.frequency_per_day               n_per_day
  actions [list]                           action (single, strongest; see ACTION_PRIORITY)
  population.group                         population adult|pediatric|elderly
  indication_context (heading/row label)   indication (normalised, "*" when the heading is
                                           not indication-like)
  sentence (verbatim)                      text (verbatim), plus provenance in "_src"

Rules-side keys are plain; adapter-private keys start with "_" (rules ignores extra keys).
Only facts that rules can reason about are produced; everything else is dropped with a
reason (see `adapt_with_log`).
"""
from __future__ import annotations

import re

# extractor actions -> rules action, strongest first
ACTION_PRIORITY = [
    ("contraindicated", "contraindicated"),
    ("not_recommended", "not_recommended"),
    ("avoid", "avoid"),
    ("discontinue", "avoid"),
    ("reduce", "reduce_to"),
    ("dose", "reduce_to"),
    ("adjust", "reduce_to"),
    ("no_adjustment", "no_adjust"),
    ("not_studied", "not_studied"),
    ("limited_data", "not_studied"),
    ("use_caution", "use_caution"),
]
STRONG = {"contraindicated", "not_recommended", "avoid"}

_IND_STOP = set("""a an the of for in with and or to on by as at dosage dosing dose doses dosages recommended
recommendation recommendations usual adult adults patients patient general administration information
important instructions tablets tablet capsules capsule oral suspension injection usp mg table therapy
treatment use
renal hepatic kidney liver impairment insufficiency dysfunction function impaired disease pediatric paediatric children
child infants infant neonates neonatal adolescents geriatric elderly older younger aged age ages months month years year
weeks week days weight weighing greater less than equal more kg body adjustment adjustments modification modifications
dialysis hemodialysis cirrhosis severe moderate mild normal population populations specific special considerations
initial starting maintenance titration switching conversion converting discontinuation missed overview""".split())
_IND_CUE = re.compile(r"(?i)\b(?:dosage|dosing|dose)\s+(?:for|in)\b|\btreatment\b|\bprophylaxis\b|\bprevention\b|"
                      r"\breduction of\b|\binfections?\b|\bherpes\b|\bzoster\b|\bsores\b|\bulcer\b|\bGERD\b|"
                      r"\bseizures?\b|\bepilep|\bneuralgia\b|\bfibromyalgia\b|\bfibrillation\b|\bthrombo|\bembolism\b|"
                      r"\bDVT\b|\bPE\b|\bgout\b|\bFMF\b|\bfever\b|\bpain\b|\btransplant|\bdiabetes\b|\bhypertension\b|"
                      r"\bheart failure\b|\bedema\b|\barthritis\b|\bpsoriasis\b|\bleukemia\b|\binfluenza\b|\bbipolar\b|"
                      r"\bmania\b|\bmigraine\b|\bspasticity\b|\bnausea\b|\bvomiting\b|\bangina\b|\bmyocardial\b|"
                      r"\bpneumonia\b|\bsinusitis\b|\bbronchitis\b|\bpharyngitis\b|\botitis\b|\banthrax\b|\bplague\b|"
                      r"\burinary\b|\bskin\b|\bmeningitis\b|\bfebrile\b|\bneutropenia\b|\bhyperuricemia\b|\bcalculi\b|"
                      r"\bopioid\b|\bconversion\b|\bdetoxification\b|\bmaintenance treatment\b", re.I)
_BAND_LIKE = re.compile(r"^\s*(?:[<>≥≤]|greater|less|more|at least|\d)", re.I)
_NUMBERING = re.compile(r"^\s*\d+(?:\.\d+)*\s*")
_HEAD_NUM = re.compile(r"^\s*\d{1,2}(?:\.\d{1,2})*\.?\s+(?=[A-Za-z])")


def indication_tokens(label: str | None, drug_words=()) -> frozenset:
    if not label:
        return frozenset()
    s = _NUMBERING.sub("", label.lower())
    s = re.sub(r"\[.*?\]|\(.*?\)", " ", s)
    toks = re.findall(r"[a-z][a-z\-]+", s)
    dw = {w.lower() for w in drug_words}
    return frozenset(t for t in toks if t not in _IND_STOP and t not in dw and len(t) > 2)


def norm_indication(ctx: str | None, drug_words=()) -> str:
    """'2.3 Dosage for Postherpetic Neuralgia' -> 'postherpetic neuralgia'; non-indication
    headings ('2 DOSAGE AND ADMINISTRATION', 'Metformin Hydrochloride Tablets', '≥ 60') -> '*'."""
    if not ctx or ctx in ("^", "<"):
        return "*"
    ctx = _HEAD_NUM.sub("", ctx)           # "2.3 Dosage for ..." -> "Dosage for ..."
    if _BAND_LIKE.match(ctx):
        return "*"
    if not _IND_CUE.search(ctx):
        return "*"
    toks = indication_tokens(ctx, drug_words)
    if not toks:
        return "*"
    return " ".join(sorted(toks))


def _metric(f) -> str:
    m = f.get("metric")
    unit = f.get("unit") or (f.get("band") or {}).get("unit") or ""
    if m == "CrCl":
        return "CLcr"
    if m == "eGFR":
        return "eGFR_indexed" if ("1.73" in unit or f.get("unit_indexed_bsa")) else ("eGFR_abs" if unit else "eGFR_unitless")
    return "unspecified"


def _action(acts, sentence: str = "") -> str | None:
    acts = set(acts or [])
    if "discontinue" in acts and _PERIPROC.search(sentence or ""):
        acts.discard("discontinue")
    for a, r in ACTION_PRIORITY:
        if a in acts:
            return r
    return None


def _basis(q) -> tuple[str | None, float | None]:
    per = q.get("per") or []
    n = q.get("frequency_per_day")
    if "kg" in per:
        return ("per_kg_day" if ("day" in per or q.get("per_day")) else "per_kg"), n
    if "m2" in per:
        return "per_m2", n
    if "day" in per or q.get("per_day"):
        return "per_day", None
    if "week" in per:
        return "per_week", None
    if n:
        return "per_dose", n
    return None, None


def basis_family(basis: str | None) -> str:
    return {"per_kg_day": "kg", "per_kg": "kg", "per_m2": "m2"}.get(basis or "", "abs")


def _dose_summary(doses):
    """Pick the representative amount for a band/class: the highest per-day amount if any
    per-day quantity is stated, else the highest per-dose amount with its frequency.
    Returns dict(amount, unit, basis, n_per_day, all=[...]) or None."""
    ds = [q for q in (doses or []) if q.get("kind") in ("dose", None) and q.get("dimension") in ("mass", "amount", "volume")]
    if not ds:
        return None
    tagged = []
    for q in ds:
        b, n = _basis(q)
        v = q["value_hi"] if q.get("value_hi") is not None else q["value"]
        tagged.append((b, n, v, q))
    for pref in ("per_day", "per_kg_day", "per_m2", "per_kg", "per_dose", None, "per_week"):
        c = [t for t in tagged if t[0] == pref]
        if c:
            # same dimension as the first candidate; mass compared in mg
            d0 = c[0][3].get("dimension")
            c = [t for t in c if t[3].get("dimension") == d0]
            fac = {"g": 1000.0, "mg": 1.0, "mcg": 1e-3, "ng": 1e-6}
            b, n, v, q = max(c, key=lambda t: t[2] * fac.get(t[3]["unit"], 1.0))
            return {"amount": v, "lo": q["value"], "unit": q["unit"], "basis": b, "n_per_day": n,
                    "all": [(t[2], t[3]["unit"], t[0]) for t in tagged], "moiety": (q.get("moiety") or {}).get("form"),
                    "values_mg": sorted({round(x * {"g": 1000.0, "mg": 1.0, "mcg": 1e-3, "ng": 1e-6}[t[3]["unit"]], 6)
                                         for t in tagged if t[3]["unit"] in ("g", "mg", "mcg", "ng")
                                         for x in (t[3]["value"], t[3].get("value_hi")) if x is not None})}
    return None


def _pop(group) -> str:
    return {"pediatric": "pediatric", "geriatric": "elderly"}.get(group or "", "adult")


_PED = re.compile(r"\b(?:pediatric|paediatric|children|child|infants?|neonates?|newborns?|adolescents?)\b", re.I)
_ADULT = re.compile(r"\badults?\b", re.I)


def statement_population(f) -> str:
    """Population of a renal/hepatic statement: pediatric if the sentence (or, failing an
    explicit 'adult', its nearest heading or row label) names a pediatric group."""
    s = f.get("sentence") or ""
    if _PED.search(s) and not _ADULT.search(s):
        return "pediatric"
    if _ADULT.search(s):
        return "adult"
    h = " ".join((f.get("headings") or [])[-2:]) + " " + (f.get("row_label") or "")
    if _PED.search(h) and not _ADULT.search(h):
        return "pediatric"
    return "adult"


_ROW_NOT_IND = re.compile(r"(?i)^\W*(?:normal|mild|moderate|severe|end[- ]stage|esrd|hemodialysis|dialysis|"
                          r"peritoneal|capd|crrt|renal|kidney|creatinine|crcl|clcr|egfr|patients?|all|none|"
                          r"total|adults?|pediatric|children)\b")


def row_indication(row_label: str | None, drug_words=()) -> str:
    """Table row label used as indication (renal tables with indications as rows, e.g. Valtrex,
    Xarelto).  Band-like or severity-like labels are not indications."""
    if not row_label or row_label in ("^", "<") or _BAND_LIKE.match(row_label) or _ROW_NOT_IND.match(row_label):
        return "*"
    if re.search(r"(?i)mL\s*/\s*min|\bkg\b|years?\b", row_label):
        return "*"
    toks = indication_tokens(row_label, drug_words)
    return " ".join(sorted(toks)) if toks else "*"


def heading_indication(f, drug_words=()) -> str:
    """Indication scope of a prose statement: the nearest heading, if it names an indication
    (e.g. Xarelto 8.6 'Prophylaxis of DVT Following Hip or Knee Replacement Surgery')."""
    hs = f.get("headings") or []
    return norm_indication(hs[-1], drug_words) if hs else "*"


_RENAL_WORDS = re.compile(r"(?i)creatinine|clearance|\bCrCl\b|\bCLcr\b|\bCcr\b|e?GFR|glomerular|renal|kidney|mL\s*/\s*min|mL per min|dialysis|ESRD")
# drug-induced liver injury statements ("history of cholestatic jaundice/hepatic dysfunction associated
# with AUGMENTIN") are hypersensitivity/ADR contraindications, not hepatic-impairment dosing
_HEP_ADR = re.compile(r"(?i)history of [^.]{0,60}(?:jaundice|hepatic dysfunction|hepatotoxicity|liver injury)|"
                      r"(?:jaundice|hepatic dysfunction|hepatotoxicity)[^.]{0,40}associated with")
_PERIPROC = re.compile(r"(?i)\b(?:before|prior to)\b[^.]{0,60}\b(?:surgery|procedure|intervention)|\bsurgery\b|\bprocedures?\b|\bcontrast\b")


_ROW_FREQ = [(re.compile(r"(?i)\bevery\s+(\d+)\s*(?:h|hr|hrs|hours?)\b"), None),
             (re.compile(r"(?i)\bq\s?(\d+)\s?h\b"), None)]


def row_frequency(sentence: str):
    """Frequency for a table row when the extractor found none ('Every 12 h', 'q12h').
    Only when exactly one interval expression is present."""
    hits = []
    for rx, _ in _ROW_FREQ:
        hits += [int(m.group(1)) for m in rx.finditer(sentence or "")]
    hits = [h for h in hits if h > 0]
    if len(set(hits)) == 1:
        return 24.0 / hits[0]
    return None


def _common(f, kind, indication="*", population="adult"):
    return {
        "kind": kind, "indication": indication, "population": population,
        "section": f.get("section"), "text": f.get("sentence"), "table": f.get("source_kind") == "table_row",
        "_conf": f.get("confidence"), "_mode": f.get("mode", "recommendation"),
        "_reasons": list(f.get("low_confidence_reasons") or []), "_src": f,
        "_headings": f.get("headings") or [],
    }


def adapt_fact(f, drug_words=()) -> tuple[list[dict], str | None]:
    """One extractor fact -> list of rules facts, plus a drop reason (None if adapted)."""
    ft = f.get("fact_type")
    if ft == "max_dose":
        if f.get("dimension") == "count":
            return [], "max_count_units"
        q = f.get("quantity") or {}
        if q.get("kind") not in ("dose", "rate", None):
            return [], "max_not_dose"
        pop = f.get("population") or {}
        if q.get("per_kg"):
            basis = "per_kg_day" if (f.get("basis") == "per_day" or "day" in (q.get("per") or [])) else "per_kg"
            amount, n = f.get("value_hi") or f.get("value"), f.get("frequency_per_day")
        elif q.get("per_m2"):
            basis, amount, n = "per_m2", f.get("value_hi") or f.get("value"), None
        elif f.get("daily_value") is not None:
            basis, amount, n = "per_day", f["daily_value"], None
            if f.get("daily_value_source") == "derived_from_frequency":
                basis, amount, n = "per_dose", f.get("value_hi") or f.get("value"), f.get("frequency_per_day")
        elif f.get("basis") == "per_dose":
            basis, amount, n = "per_dose", f.get("value_hi") or f.get("value"), f.get("frequency_per_day")
        else:
            basis, amount, n = None, f.get("value_hi") or f.get("value"), None
        a = _common(f, "max_daily", norm_indication(f.get("indication_context"), drug_words), _pop(pop.get("group")))
        cond = {}
        if pop.get("renal_band"):
            rb = pop["renal_band"]
            cond["renal"] = {"metric": "unspecified", "lo": rb.get("lo"), "hi": rb.get("hi"),
                             "lo_incl": bool(rb.get("lo_inclusive", True)), "hi_incl": bool(rb.get("hi_inclusive"))}
        if pop.get("hepatic"):
            cond["hepatic"] = {"system": "qualitative", "class": "any"}
        if pop.get("age_bands"):
            ab = pop["age_bands"][0]
            cond["age"] = {"lo": ab.get("lo_years"), "hi": ab.get("hi_years"), "unit": "y"}
        a.update({"condition": cond or None, "amount": amount, "unit": f.get("unit"), "basis": basis,
                  "n_per_day": n, "interval_h": None, "action": None,
                  "moiety": (q.get("moiety") or {}).get("form"),
                  "_qualifiers": f.get("qualifiers") or [], "_ctx": f.get("indication_context"),
                  "_span_text": (q.get("text") or "")})
        return [a], None

    if ft == "renal_adjustment":
        acts = f.get("actions") or []
        band = f.get("band")
        ind = row_indication(f.get("row_label"), drug_words)
        if ind == "*":
            ind = heading_indication(f, drug_words)
        pop = statement_population(f)
        if band is None:
            act = _action(acts, f.get("sentence"))
            if act in STRONG:
                a = _common(f, "contraindication", "*", pop)
                a.update({"condition": {"renal": {"metric": "unspecified", "lo": None, "hi": None, "lo_incl": True,
                                                  "hi_incl": False, "dialysis": None,
                                                  "severity": sorted(f.get("severity") or []),
                                                  "esrd": bool(f.get("esrd"))}},
                          "amount": None, "unit": None, "basis": None, "n_per_day": None, "interval_h": None,
                          "action": act, "_categorical": True})
                return [a], None
            a = _common(f, "renal_note", "*", pop)
            a.update({"condition": None, "action": act, "amount": None, "unit": None, "basis": None,
                      "severity": sorted(f.get("severity") or []), "_categorical": True})
            return [a], None
        # table rows whose "band" sits in a non-renal column (e.g. levofloxacin 'Duration (days) | 7 to 14'
        # under a caption naming CrCl >= 50): the extractor reads the number pair as a CrCl band
        if f.get("source_kind") == "table_row" and f.get("band_source") in ("row", None):
            tbl = f.get("table") or {}
            hdr = (tbl.get("header") or "").replace(tbl.get("caption") or "\x00", "")
            if not (_RENAL_WORDS.search(hdr) or _RENAL_WORDS.search(band.get("text") or "") or
                    _RENAL_WORDS.search(f.get("row_label") or "")):
                return [], "renal_band_in_non_renal_column"
        act = _action(acts, f.get("sentence"))
        # the normal-function band of a dose table ("≥ 60 | 900 to 3600") is not an adjustment
        if act == "reduce_to" and set(acts) <= {"dose"} and band.get("hi") is None and (band.get("lo") or 0) >= 50:
            act = "no_adjust"
        ds = _dose_summary(f.get("doses"))
        dial = None
        if f.get("dialysis"):
            dial = "HD" if "HD" in f["dialysis"] else sorted(f["dialysis"])[0]
        a = _common(f, "renal", ind, pop)
        n_fb = None
        if ds and ds["basis"] is None and f.get("source_kind") == "table_row":
            n_fb = row_frequency(f.get("sentence"))
            if n_fb:
                ds = dict(ds, basis="per_dose", n_per_day=n_fb)
        a.update({"condition": {"renal": {"metric": _metric(f), "lo": band.get("lo"), "hi": band.get("hi"),
                                          "lo_incl": bool(band.get("lo_inclusive", True)) if band.get("lo") is not None else True,
                                          "hi_incl": bool(band.get("hi_inclusive")) if band.get("hi") is not None else False,
                                          "dialysis": dial}},
                  "amount": ds["amount"] if ds else None, "unit": ds["unit"] if ds else None,
                  "basis": ds["basis"] if ds else None, "n_per_day": ds["n_per_day"] if ds else None,
                  "interval_h": None, "action": act, "moiety": ds["moiety"] if ds else None,
                  "_doses": ds["all"] if ds else [], "_values_mg": ds["values_mg"] if ds else [], "_band_text": band.get("text"),
                  "_initiation_only": bool(f.get("initiation_only")), "_esrd": bool(f.get("esrd"))})
        return [a], None

    if ft == "hepatic_adjustment":
        if _HEP_ADR.search(f.get("sentence") or ""):
            return [], "hepatic_adverse_reaction_not_impairment"
        act = _action(f.get("actions"), f.get("sentence"))
        classes = list(f.get("child_pugh_classes") or [])
        system = "ChildPugh" if classes else "qualitative"
        sev2cp = f.get("severity_to_child_pugh") or {}
        if not classes:
            classes = list(f.get("severity") or []) or ["any"]
        ds = _dose_summary(f.get("doses"))
        out = []
        for c in classes:
            a = _common(f, "hepatic", heading_indication(f, drug_words), statement_population(f))
            a.update({"condition": {"hepatic": {"system": system, "class": c}},
                      "amount": ds["amount"] if ds else None, "unit": ds["unit"] if ds else None,
                      "basis": ds["basis"] if ds else None, "n_per_day": ds["n_per_day"] if ds else None,
                      "interval_h": None, "action": act, "_sev2cp": sev2cp, "_values_mg": ds["values_mg"] if ds else [],
                      "_severity": list(f.get("severity") or [])})
            out.append(a)
        return out, None

    if ft == "pediatric_dose":
        ds = _dose_summary(f.get("doses"))
        if not ds:
            return [], "pediatric_no_dose"
        ab = (f.get("age_bands") or [None])[0]
        wb = (f.get("weight_bands") or [None])[0]
        cond = {}
        if ab:
            cond["age"] = {"lo": ab.get("lo_years"), "hi": ab.get("hi_years"), "unit": "y"}
        if wb:
            cond["weight"] = {"lo": wb.get("lo"), "hi": wb.get("hi")}
        a = _common(f, "pediatric", norm_indication(f.get("indication_context"), drug_words), "pediatric")
        a.update({"condition": cond or None, "amount": ds["amount"], "unit": ds["unit"], "basis": ds["basis"],
                  "n_per_day": ds["n_per_day"], "interval_h": None, "action": None, "_doses": ds["all"],
                  "_values_mg": ds["values_mg"],
                  "_ctx": f.get("indication_context")})
        return [a], None

    if ft == "dialysis":
        acts = set(f.get("actions") or [])
        ds = _dose_summary(f.get("doses"))
        mods = f.get("modalities") or []
        a = _common(f, "dose", "*")
        a.update({"condition": {"renal": {"metric": "unspecified", "lo": None, "hi": None, "lo_incl": True, "hi_incl": False,
                                          "dialysis": ("HD" if "HD" in mods else (sorted(mods)[0] if mods else "unspecified"))}},
                  "amount": ds["amount"] if ds else None, "unit": ds["unit"] if ds else None,
                  "basis": ds["basis"] if ds else None, "n_per_day": ds["n_per_day"] if ds else None,
                  "interval_h": None, "action": _action(acts),
                  "_dialysis": True, "_supplemental": bool(acts & {"supplemental_dose", "dose_after_dialysis"}),
                  "_no_supplemental": "no_supplemental_dose" in acts})
        return [a], None
    return [], f"unhandled_{ft}"


def adapt(facts, drug_words=()) -> list[dict]:
    out = []
    for f in facts:
        a, _ = adapt_fact(f, drug_words)
        out += a
    return out


def adapt_with_log(facts, drug_words=()):
    out, dropped = [], {}
    for f in facts:
        a, why = adapt_fact(f, drug_words)
        out += a
        if why:
            dropped[why] = dropped.get(why, 0) + 1
    return out, dropped


def is_firm(a) -> bool:
    """A fact firm enough to support a finding on its own (comparator side of 'missing',
    either side of a numeric difference)."""
    return a.get("_conf") == "high" and a.get("_mode") == "recommendation"
