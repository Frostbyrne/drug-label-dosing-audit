"""Deterministic extraction of normalised DOSING FACTS from drug-label text.

No LLMs, no third-party dependencies (stdlib only).  Designed for precision:
every fact carries provenance (section, heading path, character span, exact
source sentence) and a confidence flag with machine-readable reasons.

Input text may be
  * our row-wise flattening of SPL XML (spl_text.py): one table row per line,
    cells joined by " | ", grid markers "<" (colspan) and "^" (rowspan); or
  * openFDA-style run-on text (tables flattened with no row delimiters) -
    parsed best-effort and always marked low confidence.

Fact types (see README.md for the full schema):
  max_dose          maximum dose statements
  renal_adjustment  renal bands (CrCl / eGFR) or descriptive renal statements
  dialysis          dialysis guidance
  hepatic_adjustment  Child-Pugh / descriptive hepatic statements
  pediatric_dose    pediatric dosing (mg/kg, mg/m2, age/weight bands, max)
  dose_quantity     every dose quantity with unit + anomaly flags

Public API:
  extract_facts(text, section=None, base_offset=0, types=None) -> list[dict]
  extract_label(sections) -> list[dict]     # sections: [{"section","title","text"}]
  parse_quantities(text) -> list[dict]
  parse_band(text) -> dict | None
CLI:
  python3 facts.py FILE   # FILE: plain text, or JSON from spl_text.py; prints JSONL
"""
from __future__ import annotations

import json
import re
import sys

SCHEMA_VERSION = "1.0"

# ---------------------------------------------------------------------------
# Lexicon
# ---------------------------------------------------------------------------
NUM = r"(?:\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?|\.\d+)"

# unit alternation -> canonical unit, dimension, factor-to-mg (mass only)
_UNIT_TABLE = [
    (r"milligrams?", "mg", "mass", 1.0),
    (r"micrograms?", "mcg", "mass", 1e-3),
    (r"nanograms?", "ng", "mass", 1e-6),
    (r"grams?", "g", "mass", 1000.0),
    (r"mcg", "mcg", "mass", 1e-3),
    (r"[µμ]g", "mcg", "mass", 1e-3),
    (r"ug", "mcg", "mass", 1e-3),
    (r"mg", "mg", "mass", 1.0),
    (r"ng", "ng", "mass", 1e-6),
    (r"gm", "g", "mass", 1000.0),
    (r"g", "g", "mass", 1000.0),
    (r"milliliters?|millilitres?", "mL", "volume", None),
    (r"mL|ml", "mL", "volume", None),
    (r"cc", "mL", "volume", None),
    (r"International Units?|IU", "IU", "amount", None),
    (r"(?:USP )?[Uu]nits?", "units", "amount", None),
    (r"mEq", "mEq", "amount", None),
    (r"mmol", "mmol", "amount", None),
]
_UNIT_ALT = "|".join(f"(?:{p})" for p, *_ in _UNIT_TABLE)
UNIT = rf"(?:{_UNIT_ALT})(?![A-Za-zµμ])"
_DEN_WORD = r"(?:kg|m\s?2|m²|day|d|dose|hours?|hr|h|min(?:ute)?|mL|L|dL|week|wk|24\s*hours)"
DEN = rf"(?:\s*/\s*{_DEN_WORD}(?![A-Za-z])|\s+per\s+(?:kg(?:\s+of\s+body\s*weight)?|m2|m²|day|dose|hour|minute|mL|week))"

QTY_RE = re.compile(
    rf"(?<![\w.,/])(?P<a>{NUM})"
    rf"(?:\s*-?\s*(?P<ua>{UNIT})(?P<da>(?:{DEN}){{0,3}}))?"
    rf"(?:\s*(?P<sep>to|through|-|–|—)\s*(?P<b>{NUM}))?"
    rf"\s*-?\s*(?P<u>{UNIT})(?P<den>(?:{DEN}){{0,3}})"
)

FREQ_PATTERNS = [
    (r"\bonce (?:a |per )?day\b|\bonce daily\b|\bQD\b|\bq\.?d\.?\b|\bevery 24 hours\b|\bsingle daily dose\b", 1.0),
    (r"\btwice (?:a |per )?day\b|\btwice daily\b|\btwo times (?:a |per )?day\b|\b2 times (?:a |per )?day\b|\b2 times daily\b|\bBID\b|\bevery 12 hours\b", 2.0),
    (r"\bthree times (?:a |per )?day\b|\bthree times daily\b|\b3 times (?:a |per )?day\b|\b3 times daily\b|\bTID\b|\bevery 8 hours\b", 3.0),
    (r"\bfour times (?:a |per )?day\b|\bfour times daily\b|\b4 times (?:a |per )?day\b|\b4 times daily\b|\bQID\b|\bevery 6 hours\b", 4.0),
    (r"\bevery 4 hours\b", 6.0),
    (r"\bevery 48 hours\b|\bevery other day\b", 0.5),
    (r"\bonce weekly\b|\bonce a week\b", 1 / 7),
    (r"\btwice weekly\b|\btwice a week\b", 2 / 7),
]
FREQ_RES = [(re.compile(p, re.I if "QD" not in p and "BID" not in p and "TID" not in p and "QID" not in p else 0), n)
            for p, n in FREQ_PATTERNS]
EVERY_H_RE = re.compile(r"\bevery (\d+) (?:to \d+ )?hours\b", re.I)

# Renal
CRCL_RE = re.compile(r"\b(?:creatinine clearances?|CrCl|CLcr|CLCR|CLCr|CrCL|Ccr|CCr|CL\s?CR)\b", re.I)
EGFR_RE = re.compile(r"\b(?:eGFR|estimated glomerular filtration rate|GFR|glomerular filtration rate)\b", re.I)
RUNIT = (r"(?:mL|ml)\s*(?:/\s*|\s+per\s+)min(?:ute)?s?"
         r"(?:\s*(?:/\s*|\s+per\s+)1\.73\s*m\s*(?:2|²)(?:\s*(?:BSA|body surface area))?)?")
RUNIT_RE = re.compile(RUNIT, re.I)
_GE = r"≥|>=|=>|greater than or equal to|equal to or greater than|at least|not less than|no less than"
_GT = r">|greater than|more than|above|higher than|exceeding"
_LE = r"≤|<=|=<|less than or equal to|equal to or less than|not more than|no more than"
_LT = r"<|less than|below|lower than|under"
CMP = rf"(?:{_GE}|{_LE}|{_GT}|{_LT})"
_GE_RE = re.compile(rf"^(?:{_GE})$", re.I)
_GT_RE = re.compile(rf"^(?:{_GT})$", re.I)
_LE_RE = re.compile(rf"^(?:{_LE})$", re.I)
_LT_RE = re.compile(rf"^(?:{_LT})$", re.I)
_BN = r"\d{1,3}(?:\.\d+)?"
BAND_RANGE_RE = re.compile(
    rf"(?P<pre>between\s+|from\s+)?(?:(?P<c1>{CMP})\s*)?(?P<n1>{_BN})(?!\.\d)\s*(?P<u1>{RUNIT})?"
    rf"\s*(?P<sep>to|through|and|–|—|-)\s*(?:(?P<c2>{CMP})\s*)?(?P<n2>{_BN})(?![\d.])\s*(?P<u2>{RUNIT})?", re.I)
BAND_SINGLE_RE = re.compile(
    rf"(?:(?P<c>{CMP})\s*(?P<n>{_BN})(?![\d.])\s*(?P<u>{RUNIT})?)"
    rf"|(?:(?P<n_b>{_BN})(?![\d.])\s*(?P<u_b>{RUNIT})?\s*(?P<post>or (?:greater|more|higher|above)|and (?:above|greater|higher|over)|or (?:less|lower|below)|and below))",
    re.I)
EQUATION_RES = [
    (re.compile(r"Cockcroft[- ]?(?:and |& )?Gault|\bC-G\b", re.I), "cockcroft-gault"),
    (re.compile(r"\bMDRD\b|Modification of Diet in Renal Disease", re.I), "mdrd"),
    (re.compile(r"CKD[- ]EPI", re.I), "ckd-epi"),
    (re.compile(r"(?:updated|bedside|modified|original)?\s*Schwartz", re.I), "schwartz"),
]
RENAL_SEVERITY_RE = re.compile(
    r"\b(?P<sev>(?:mild|moderate|severe)(?:(?:\s*(?:,|to|or|and|and/or)\s*)+(?:mild|moderate|severe))*)"
    r"(?:\s*\([^)]{0,60}\))?\s+(?:renal|kidney)\s+(?:impairment|insufficiency|dysfunction|disease|failure)", re.I)
RENAL_MENTION_RE = re.compile(
    r"\b(?:renal|kidney)\s+(?:impairment|insufficiency|dysfunction|function|disease|failure)|"
    r"\bimpaired renal function|\bend[- ]stage renal disease|\bESRD\b|\bcompromised renal function", re.I)
ESRD_RE = re.compile(r"\bend[- ]stage renal disease|\bESRD\b|\bkidney failure\b", re.I)
NOT_DIALYSIS_RE = re.compile(r"\bnot (?:on|undergoing|receiving|requiring|treated with) (?:\w+ ){0,2}dialysis\b", re.I)
DIALYSIS_RE = re.compile(
    r"\b(?:hemodialysis|haemodialysis|peritoneal dialysis|dialysis|CAPD|CRRT|CVVHD?F?|CAVHD|hemofiltration)\b", re.I)

# Hepatic
HEPATIC_MENTION_RE = re.compile(
    r"\b(?:hepatic|liver)\s+(?:impairment|insufficiency|dysfunction|disease|function)|"
    r"\bimpaired hepatic function|\bcirrhosis\b|\bChild[- ]Pugh\b", re.I)
CHILD_PUGH_RE = re.compile(
    r"Child[- ]Pugh\s*(?:\(CP\)\s*)?(?:class(?:es)?|category|score|grade)?\s*"
    r"(?P<cls>[ABC](?:\s*(?:,|or|and|to|and/or|-|–)\s*[ABC])*)\b"
    r"|Child[- ]Pugh\s*(?:score|points?)\s*(?:of\s*)?(?P<s1>\d{1,2})\s*(?:to|-|–)\s*(?P<s2>\d{1,2})", re.I)
HEP_SEVERITY_RE = re.compile(r"\b(mild|moderate|severe)\b", re.I)

# Population
PED_RE = re.compile(
    r"\b(?:pediatric|paediatric|children|child|infants?|neonates?|newborns?|adolescents?|"
    r"toddlers?|juvenile|birth)\b", re.I)
ADULT_RE = re.compile(r"\badults?\b", re.I)
GER_RE = re.compile(r"\b(?:elderly|geriatric|older adults?|aged 65|65 years)\b", re.I)
ANIMAL_RE = re.compile(r"\b(?:rats?|mice|mouse|dogs?|rabbits?|monkeys?|animals?|postnatal day|juvenile (?:rats|dogs|animals))\b", re.I)
OVERDOSE_RE = re.compile(r"\boverdos", re.I)

AGEU = r"(?:years?|yrs?|months?|weeks?|days?)"
AGE_RANGE_RE = re.compile(
    rf"(?P<pre>(?:from\s+)?birth|(?P<lo>\d+(?:\.\d+)?)\s*(?P<lou>{AGEU})?)\s*(?:to|-|–|through|up to)\s*"
    rf"(?P<hicmp>less than|younger than|<|≤|under)?\s*(?P<hi>\d+(?:\.\d+)?)\s*(?P<hiu>{AGEU})"
    rf"(?:\s+(?:of age|old))?", re.I)
AGE_OPEN_RE = re.compile(
    rf"(?:(?P<cmp>≥|>|<|≤|greater than or equal to|less than or equal to|less than|younger than|older than|over|under|below the age of|at least|aged)\s*(?P<n>\d+(?:\.\d+)?)\s*(?P<u>{AGEU})(?:\s+(?:of age|old))?)"
    rf"|(?:(?P<n2>\d+(?:\.\d+)?)\s*(?P<u2>{AGEU})\s*(?:of age\s*)?(?P<post>(?:and|or)\s+(?:older|above|over|greater)|(?:and|or)\s+younger))", re.I)
KG = r"kg(?![A-Za-z/])"
WEIGHT_RANGE_RE = re.compile(
    rf"(?<![/\w.])(?P<lo>\d+(?:\.\d+)?)\s*(?:{KG})?\s*(?:to|-|–|through)\s*(?P<hicmp>less than|<|≤)?\s*(?P<hi>\d+(?:\.\d+)?)\s*{KG}", re.I)
WEIGHT_OPEN_RE = re.compile(
    rf"(?:(?P<cmp>≥|>|<|≤|less than|more than|greater than|at least|over|under|above|below)\s*(?P<n>\d+(?:\.\d+)?)\s*{KG})"
    rf"|(?:(?<![/\w.])(?P<n2>\d+(?:\.\d+)?)\s*{KG}\s*(?P<post>or (?:more|greater|above|less|below)|and (?:above|over|below)))", re.I)
WEIGHT_CONTEXT_RE = re.compile(r"\bweigh(?:ing|s|t)?\b|\bbody weight\b", re.I)

# Max dose triggers
MAX_TRIGGER_RE = re.compile(
    r"\bmaxim(?:um|al)\b|\bnot to exceed\b|\b(?:should|must|do|does|cannot|can not|may) not exceed\b|"
    r"\bnot exceeding\b|\bdo not take more than\b|\bno more than\b", re.I)
MAX_GAP_BLOCK_RE = re.compile(
    r"\b(?:time|interval|effect|duration|concentrations?|quantity|exposure|plasma|days? of treatment|tolerated dose in animals)\b", re.I)
COUNT_UNIT_RE = re.compile(r"(?P<n>\d+)\s+(?P<u>tablets?|capsules?|caplets?|softgels?|gelcaps?|lozenges?|packets?)\b", re.I)
PER_DAY_AFTER_RE = re.compile(
    r"^\s*(?:\)|,)?\s*(?:total\s+)?(?:per day|a day|daily|/day|each day|in (?:any |a )?24[- ]hours?(?: period)?|in 24 hours|per 24 hours|total daily dose|daily dose)\b", re.I)
PER_DOSE_AFTER_RE = re.compile(r"^\s*(?:per dose|/dose|as a single dose|single dose|for the first (?:two|2) doses)", re.I)

# Statement mode / actions
# Statement mode.  STRONG cues mark trial/PK narration regardless of wording;
# WEAK cues (exposure, AUC, ...) only if no recommendation phrase is present
# (e.g. "Because exposure is increased ..., a dosage adjustment is recommended").
DESC_STRONG_RE = re.compile(
    r"\b(?:trials?|stud(?:y|ies)|subjects|enrolled|placebo|were administered|was administered|received|"
    r"p\s*[=<]\s*0|responders?|statistically|was evaluated|were evaluated|in these cases|"
    r"(?:have|has)(?: also)? been (?:administered|given|used)|well tolerated|(?:dose|dosage)s? (?:was|were)|"
    r"target dose|treated with|postmarketing reports?|there have been reports)\b|\bmean\b", re.I)
DESC_WEAK_RE = re.compile(
    r"\b(?:exposure|AUC|Cmax|half-life|pharmacokinetics?|concentrations?|resulting in|result in|"
    r"expected to (?:result|give)|was observed|were observed|increased by|incidence|produced|"
    r"effectiveness of|efficacy of)\b", re.I)
RECOMMEND_RE = re.compile(
    r"\b(?:is|are) recommended\b|\bshould\b|\bmust\b|\bdo not\b|\bavoid\b|\bcontraindicated\b|"
    r"\bnot recommended\b|\bno (?:dose |dosage )?adjustment\b|\badjust\b|\breduce\b|\binitiate\b|"
    r"\badminister\b|\bdiscontinue\b|\buse (?:a |the )?(?:lower|reduced)\b", re.I)
DESCRIPTIVE_RE = DESC_STRONG_RE  # backwards-compatible name
_NEG_CONTRA = re.compile(r"\bnot contraindicated\b", re.I)
ACTION_RES = [
    ("contraindicated", re.compile(r"\bcontraindicated\b", re.I)),
    ("not_recommended", re.compile(r"\b(?:is|are|was|be)\s+not\s+recommended\b|\bnot recommended\b|\bshould not be used\b|\bdo not use\b|\bdosing recommendations cannot be provided\b", re.I)),
    ("avoid", re.compile(r"\bavoid\b", re.I)),
    ("discontinue", re.compile(r"\bdiscontinue\b", re.I)),
    ("no_adjustment", re.compile(r"\bno\s+(?:\w+\s+){0,2}(?:dose|dosage|dosing)?\s*(?:adjustments?|modifications?|reductions?|changes?)\b|\bno reduction\b|\b(?:does|do) not (?:need to be|require) (?:dose |dosage )?adjust", re.I)),
    ("reduce", re.compile(
        r"\breduce (?:the |daily |total |maintenance )*(?:dose|dosage|dosing)|\b(?:dose|dosage)s? (?:should |must |may )?(?:be )?reduced\b|"
        r"\b(?:dose|dosage) reductions?\b|\breduction (?:in|of) (?:the )?(?:dose|dosage)|\breduced (?:dose|dosage)s?\b|"
        r"\blower (?:doses?|dosages?|starting|initial)\b|\bdecrease the (?:dose|dosage)\b|\bdoses? lower than\b|"
        r"\blow(?:er)? (?:initial|starting) dos|\bsmaller than usual\b|\bmay be reduced\b|\breduce the dose\b", re.I)),
    ("adjust", re.compile(r"\b(?:dose|dosage|dosing)\s+(?:adjustments?|modifications?)\b|\badjust (?:the )?(?:\w+ )?(?:dose|dosage)\b|\b(?:dose|dosage)s?\s+should be adjusted\b", re.I)),
    ("not_studied", re.compile(r"\bnot been (?:studied|evaluated|established)\b|\bnot (?:been )?studied\b|\bno (?:clinical )?data\b|\bdata are not available\b|\binsufficient (?:data|information)\b|\bno information\b|\bnot been performed\b|\bno study was performed\b|\bnot defined\b", re.I)),
    ("limited_data", re.compile(r"\blimited (?:clinical )?(?:data|experience)\b", re.I)),
    ("use_caution", re.compile(r"\bcaution\b|\bcare should be taken\b|\bmonitor\b|\bobserve\b", re.I)),
]

ABBREV = {"e.g", "i.e", "approx", "vs", "fig", "no", "dr", "u.s", "etc", "al", "ca", "incl", "resp", "st"}

# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def _num(s: str) -> float:
    return float(s.replace(",", ""))


def _unit_info(raw: str):
    for pat, canon, dim, fac in _UNIT_TABLE:
        if re.fullmatch(pat, raw):
            return canon, dim, fac
    return raw, "unknown", None


def _norm_den(den: str) -> list[str]:
    out = []
    for tok in re.findall(r"(?:/|per)\s*([A-Za-z²0-9 ]+?)(?=\s*/|\s+per\s|$)", den.strip()):
        t = tok.strip().lower().replace(" ", "")
        t = {"m2": "m2", "m²": "m2", "d": "day", "hr": "hour", "h": "hour", "hours": "hour",
             "minute": "min", "wk": "week", "24hours": "day", "kgofbodyweight": "kg"}.get(t, t)
        if t == "ml":
            t = "mL"
        if t == "dl":
            t = "dL"
        if t == "l":
            t = "L"
        out.append(t)
    return out


def frequency_per_day(text: str):
    """Return (n_per_day, matched_text) for the first frequency phrase, else (None, None)."""
    best = None
    for rx, n in FREQ_RES:
        m = rx.search(text)
        if m and (best is None or m.start() < best[2]):
            best = (n, m.group(0), m.start())
    m = EVERY_H_RE.search(text)
    if m and (best is None or m.start() < best[2]):
        h = int(m.group(1))
        if h > 0:
            best = (24.0 / h, m.group(0), m.start())
    return (best[0], best[1]) if best else (None, None)


# ---------------------------------------------------------------------------
# Quantities
# ---------------------------------------------------------------------------

# Flags that describe notation only (not error-prone per FDA/ISMP guidance).
STYLE_FLAGS = {"hyphenated", "thousands_separator"}


def parse_quantities(text: str, offset: int = 0) -> list[dict]:
    """All numeric quantities with a dose-type unit (mass, volume, amount).

    Excludes renal clearance units (mL/min), body weight (kg alone), m2.
    Each quantity: value, value_hi, unit, unit_raw, dimension, per (list of
    denominators: kg, m2, day, dose, hour, min, mL, L, dL, week), kind
    (dose | concentration | rate | lab), value_mg/value_hi_mg (mass only),
    flags (naked_decimal, trailing_zero, microgram_symbol, cc_abbreviation,
    hyphenated, thousands_separator, unit_switch_in_range), moiety (salt/base
    hints), span, text."""
    out = []
    for m in QTY_RE.finditer(text):
        if "\n" in m.group(0):
            continue   # never join a number to a unit on the next line / table row
        u_raw = m.group("u")
        den_raw = m.group("den") or ""
        # exclude renal clearance units: mL/min, mL per minute
        if re.fullmatch(r"mL|ml", u_raw) and re.match(r"\s*(?:/|per)\s*min", den_raw, re.I):
            continue
        after = text[m.end():m.end() + 12]
        if re.fullmatch(r"mL|ml", u_raw) and re.match(r"\s*(?:/|per)\s*min", after, re.I):
            continue
        a_s, b_s = m.group("a"), m.group("b")
        ua_raw = m.group("ua")
        flags = []
        unit, dim, fac = _unit_info(u_raw)
        den = _norm_den(den_raw)
        if ua_raw:
            ua, _, _ = _unit_info(ua_raw)
            da = _norm_den(m.group("da") or "")
            if (ua, da) != (unit, den):
                flags.append("unit_switch_in_range")
        a = _num(a_s)
        b = _num(b_s) if b_s else None
        # "30-49" style hyphen with no unit before second number but a unit after: fine.
        for s_ in (a_s, b_s or ""):
            if s_.startswith("."):
                flags.append("naked_decimal")
            if re.fullmatch(r"\d+\.\d*0", s_.replace(",", "")):
                flags.append("trailing_zero")
            if "," in s_:
                flags.append("thousands_separator")
        if re.fullmatch(r"[µμ]g|ug", u_raw):
            flags.append("microgram_symbol")
        if u_raw == "cc":
            flags.append("cc_abbreviation")
        if re.search(rf"{NUM}-\s*{re.escape(u_raw)}", m.group(0)):
            flags.append("hyphenated")
        if re.match(r"\s*\)?\s*of (?:water|liquid|juice|apple\s?sauce|applesauce|milk|infant formula|formula|food|dextrose|D5W|sterile water|diluent|SSV)\b", text[m.end():m.end() + 30], re.I):
            kind = "vehicle"
        elif (_STRENGTH_AFTER_RE.match(text, m.end()) or re.search(rf"(?:{_FORM_WORDS})\s*\(\s*$", text[max(0, m.start() - 20):m.start()])) and not den:
            kind = "strength"
        elif any(d in ("mL", "L", "dL") for d in den):
            kind = "lab" if "dL" in den else "concentration"
        elif any(d in ("min", "hour") for d in den):
            kind = "rate"
        else:
            kind = "dose"
        q = {
            "value": a, "value_hi": b, "unit": unit, "unit_raw": u_raw, "dimension": dim,
            "per": den, "per_kg": "kg" in den, "per_m2": "m2" in den,
            "per_day": "day" in den, "kind": kind,
            "span": [offset + m.start(), offset + m.end()], "text": m.group(0),
            "flags": sorted(set(f_ for f_ in flags if f_ not in STYLE_FLAGS)),
            "style_flags": sorted(set(f_ for f_ in flags if f_ in STYLE_FLAGS)),
        }
        if dim == "mass" and fac is not None:
            q["value_mg"] = round(a * fac, 9)
            q["value_hi_mg"] = round(b * fac, 9) if b is not None else None
        q["moiety"] = _moiety(text, m.end())
        out.append(q)
    return out


_FORM_WORDS = (r"tablets?|capsules?|caplets?|vials?|ampu?les?|syringes?|pens?|strengths?|packets?|patch(?:es)?|"
               r"suppositor(?:y|ies)|film-coated|scored|oral (?:suspension|solution)|extended-release|delayed-release|chewable")
_STRENGTH_AFTER_RE = re.compile(
    rf"(?:\s*,?\s*(?:or|and)?\s*{NUM}\s*-?\s*{UNIT})*\s*(?:[A-Z][A-Z®™\-]{{2,}}\s+){{0,3}}(?:(?:whole|intact|crushed|divided|unscored|single)\s+)?(?:{_FORM_WORDS})\b")
_SALTS = (r"hydrochloride|HCl|hydrobromide|sodium|potassium|calcium|magnesium|succinate|tartrate|hyclate|"
          r"monohydrate|dihydrate|trihydrate|mesylate|maleate|besylate|fumarate|sulfate|phosphate|citrate|"
          r"acetate|bromide|chloride|gluconate|lactate|bitartrate|valerate|propionate|dipropionate|"
          r"hemifumarate|tosylate|esylate|napsylate|pamoate|stearate|medoxomil|axetil|pivoxil")
_SALT_AFTER_RE = re.compile(rf"^\s*(?:of\s+)?(?:[A-Za-z][\w-]*\s+){{0,2}}?(?P<salt>{_SALTS})\b", re.I)
_EQUIV_RE = re.compile(rf"^[^.;]{{0,80}}?\b(?:equivalent to|equivalent of|corresponding to|equal to)\s+(?P<q>{NUM}\s*{UNIT})(?:\s+of)?\s*(?P<what>[A-Za-z][\w -]{{0,40}}?)(?=[.,;)]|$)", re.I)
_BASE_AFTER_RE = re.compile(r"^\s*(?:of\s+)?(?:[A-Za-z][\w-]*\s+){0,2}?(?:free\s+)?base\b", re.I)


def _moiety(text: str, end: int):
    tail = text[end:end + 120]
    m = _SALT_AFTER_RE.match(tail)
    if m:
        res = {"form": "salt", "term": m.group("salt")}
        e = _EQUIV_RE.match(tail)
        if e:
            res["equivalent_to"] = e.group("q").strip()
            res["equivalent_of"] = e.group("what").strip() or None
        return res
    if _BASE_AFTER_RE.match(tail):
        return {"form": "base", "term": "base"}
    e = _EQUIV_RE.match(tail)
    if e and len(tail) and tail.lstrip().startswith(("(", "equivalent", ",")):
        return {"form": "equivalence", "equivalent_to": e.group("q").strip(),
                "equivalent_of": e.group("what").strip() or None}
    return None


# ---------------------------------------------------------------------------
# Bands (renal thresholds)
# ---------------------------------------------------------------------------

def _cmp_kind(c: str | None):
    if not c:
        return None
    c = c.strip()
    for rx, k in ((_GE_RE, "ge"), (_LE_RE, "le"), (_GT_RE, "gt"), (_LT_RE, "lt")):
        if rx.match(c):
            return k
    return None


def _unit_kind(u: str | None):
    if not u:
        return None
    return "mL/min/1.73m2" if "1.73" in u else "mL/min"


def _band_from_match(m, single: bool) -> dict:
    notes = []
    if not single:
        c1, c2 = _cmp_kind(m.group("c1")), _cmp_kind(m.group("c2"))
        lo, hi = float(m.group("n1")), float(m.group("n2"))
        if c1 in ("lt", "le") or c2 in ("gt", "ge"):
            notes.append("odd_comparators")
        lo_incl = c1 != "gt"
        hi_incl = c2 != "lt"
        if c1 is None and c2 is None:
            notes.append("inclusive_assumed")
        if lo > hi:
            lo, hi, lo_incl, hi_incl = hi, lo, hi_incl, lo_incl
            notes.append("descending_range")
        unit = _unit_kind(m.group("u2") or m.group("u1"))
        band = {"lo": lo, "lo_inclusive": lo_incl, "hi": hi, "hi_inclusive": hi_incl}
    else:
        if m.group("c"):
            k, n, u = _cmp_kind(m.group("c")), float(m.group("n")), m.group("u")
        else:
            post = m.group("post").lower()
            n, u = float(m.group("n_b")), m.group("u_b")
            k = "ge" if any(w in post for w in ("greater", "more", "higher", "above", "over")) else "le"
        if k == "ge":
            band = {"lo": n, "lo_inclusive": True, "hi": None, "hi_inclusive": None}
        elif k == "gt":
            band = {"lo": n, "lo_inclusive": False, "hi": None, "hi_inclusive": None}
        elif k == "le":
            band = {"lo": None, "lo_inclusive": None, "hi": n, "hi_inclusive": True}
        else:
            band = {"lo": None, "lo_inclusive": None, "hi": n, "hi_inclusive": False}
        unit = _unit_kind(u)
    band["unit"] = unit
    band["text"] = m.group(0).strip()
    band["notes"] = notes
    return band


def find_bands(text: str, offset: int = 0, require_context: bool = True) -> list[dict]:
    """Find renal threshold expressions.  With require_context, a band is kept
    only if it carries a renal unit (mL/min[/1.73 m2]) or follows a renal
    metric word (CrCl, eGFR, ...) within 30 characters."""
    found = []
    taken = []

    def overlaps(s, e):
        return any(not (e <= a or s >= b) for a, b in taken)

    for rx, single in ((BAND_RANGE_RE, False), (BAND_SINGLE_RE, True)):
        for m in rx.finditer(text):
            s, e = m.start(), m.end()
            if overlaps(s, e):
                continue
            if not single:
                sep = m.group("sep").lower()
                if sep == "and" and not (m.group("pre") or (m.group("c1") and m.group("c2"))):
                    continue
            has_unit = bool((m.group("u1") or m.group("u2")) if not single else (m.group("u") or m.group("u_b")))
            # reject numbers immediately followed by other units (years, mg, kg, %, hours)
            tail = text[e:e + 12]
            if not has_unit and re.match(r"\s*(?:%|years?|months?|weeks?|days?|hours?|kg|mg|mcg|g\b|mL\b|m2|times?)", tail, re.I):
                continue
            pre = text[max(0, s - 30):s]
            metric_near = bool(CRCL_RE.search(pre) or EGFR_RE.search(pre))
            if require_context and not (has_unit or metric_near):
                continue
            b = _band_from_match(m, single)
            vals = [v for v in (b["lo"], b["hi"]) if v is not None]
            if any(v > 250 for v in vals):
                continue
            b["span"] = [offset + s, offset + e]
            found.append(b)
            taken.append((s, e))
    found.sort(key=lambda b: b["span"][0])
    return found


def parse_band(text: str):
    """Parse a cell / short string that IS a band (e.g. '>30 to 59', '≥ 60',
    'Less than 15', 'Mild (>60-90 mL/minute)').  Returns band dict or None."""
    bands = find_bands(text, require_context=False)
    if not bands:
        m = re.fullmatch(r"\s*(\d{1,3}(?:\.\d+)?)\s*\*?\s*(" + RUNIT + r")?\s*", text, re.I)
        if m:
            v = float(m.group(1))
            return {"lo": v, "lo_inclusive": True, "hi": v, "hi_inclusive": True,
                    "unit": _unit_kind(m.group(2)), "text": text.strip(), "notes": ["bare_number_band"],
                    "span": [m.start(1), m.end(1)]}
        return None
    return bands[0]


def _metric_for(text_before: str, sentence: str, header: str = "", heading: str = ""):
    """Nearest preceding metric mention; else sentence; else table header; else heading."""
    best = None
    for rx, name in ((CRCL_RE, "CrCl"), (EGFR_RE, "eGFR")):
        for m in rx.finditer(text_before):
            if best is None or m.start() > best[1]:
                best = (name, m.start())
    if best:
        return best[0], "sentence"
    for src, where in ((sentence, "sentence"), (header, "table_header"), (heading, "heading")):
        c, g = CRCL_RE.search(src or ""), EGFR_RE.search(src or "")
        if c and g:
            return ("CrCl" if c.start() < g.start() else "eGFR"), where
        if c:
            return "CrCl", where
        if g:
            return "eGFR", where
    return None, None


def _equations(text: str) -> list[str]:
    return sorted({name for rx, name in EQUATION_RES if rx.search(text)})


# ---------------------------------------------------------------------------
# Segmentation
# ---------------------------------------------------------------------------
_HEADING_NUM_RE = re.compile(r"^(\d{1,2}(?:\.\d{1,2}){0,3})\s+\S")


def _is_heading(line: str) -> bool:
    ln = line.strip()
    if not ln or " | " in ln or len(ln) > 140:
        return False
    if _HEADING_NUM_RE.match(ln) and not ln.endswith((".", ":")) and not re.search(r"\d\s*(?:mg|mcg|mL)\b", ln):
        return True
    if (len(ln) <= 90 and ln[0].isupper() and not ln.endswith((".", ";", ",", ":")) and
            not ln.startswith(("•", "*", "-", "Table", "TABLE")) and len(ln.split()) <= 14
            and not re.search(r"\b(?:is|are|should|must|was|were)\b", ln)):
        return True
    return False


def _heading_level(line: str) -> int:
    m = _HEADING_NUM_RE.match(line.strip())
    if m:
        return m.group(1).count(".") + 1
    return 9  # unnumbered: below numbered


def _split_sentences(line: str, start: int):
    """Yield (s, e) absolute spans of sentences inside a prose line."""
    i = 0
    n = len(line)
    seg_start = 0
    out = []
    while i < n:
        ch = line[i]
        if ch in ".?!" and i + 1 < n and line[i + 1] == " ":
            # decimals ("2.5 mg") never have a space after the dot; check abbreviations
            w = re.search(r"([A-Za-z.]+)$", line[seg_start:i])
            word = (w.group(1).lower().rstrip(".") if w else "")
            nxt = line[i + 2:i + 3]
            after_label = re.search(r"(?i)\b(?:table|figure|fig|section|equation|step)\s+\d+[A-Za-z]?$", line[seg_start:i])
            if word not in ABBREV and not after_label and (nxt.isupper() or nxt.isdigit() or nxt in "•([\"“"):
                out.append((seg_start, i + 1))
                seg_start = i + 2
        elif ch == "•" and i > seg_start:
            out.append((seg_start, i))
            seg_start = i
        i += 1
    if seg_start < n:
        out.append((seg_start, n))
    res = []
    for s, e in out:
        while s < e and line[s] in " •":
            s += 1
        while e > s and line[e - 1] == " ":
            e -= 1
        if e > s:
            res.append((start + s, start + e))
    return res


def segment(text: str):
    """Split text into units: dicts with kind (prose|row|heading), span, and
    context: heading path, table caption and table header rows."""
    units = []
    headings: list[tuple[int, str]] = []
    pos = 0
    table = None   # {"caption":..., "header_rows":[cells...], "rows":int}
    last_prose_line = ""
    for raw in text.split("\n"):
        line_start = pos
        pos += len(raw) + 1
        line = raw.rstrip()
        if not line.strip():
            continue
        lead = len(line) - len(line.lstrip())
        ls = line_start + lead
        stripped = line.strip()
        if " | " in stripped or stripped.startswith("| ") or stripped.endswith(" |"):
            cells = [c.strip() for c in stripped.split("|")]
            if table is None:
                cap = last_prose_line if re.match(r"(?i)^table\b", last_prose_line) else ""
                table = {"caption": cap, "header_rows": [], "data_seen": False, "band_header": None}
            is_data = _row_is_data(cells)
            all_band = _row_all_bands(cells)
            if not table["data_seen"] and not table["header_rows"] and is_data:
                # the first row of a table is a header unless it starts with a band
                lead_cells = [_clean_cell(c) for c in cells[:2]]
                if not any(_cell_is_band(c) or _weight_bands(c) or _age_bands(c) for c in lead_cells if c):
                    is_data = False
            if all_band:
                table["band_header"] = cells
                is_data = False
            elif not is_data:
                if table["data_seen"]:
                    table.setdefault("sub_header", {})
                    table["sub_header"] = cells
                else:
                    table["header_rows"].append(cells)
            else:
                table["data_seen"] = True
            units.append({"kind": "row", "span": [ls, ls + len(stripped)], "cells": cells,
                          "is_data": is_data, "table": table, "headings": [h for _, h in headings],
                          "sub_header": table.get("sub_header")})
            continue
        # non-row line
        if table is not None and not stripped.startswith("*") and not re.match(r"^[A-Z]{2,4}\s*=", stripped):
            table = None
        if _is_heading(stripped) and table is None:
            lvl = _heading_level(stripped)
            headings = [(l_, h) for l_, h in headings if l_ < lvl]
            headings.append((lvl, stripped))
            units.append({"kind": "heading", "span": [ls, ls + len(stripped)], "headings": [h for _, h in headings]})
            last_prose_line = stripped
            continue
        last_prose_line = stripped
        if re.match(r"(?i)^table\s+\d+[A-Za-z]?\s*[.:]?\s", stripped):
            units.append({"kind": "caption", "span": [ls, ls + len(stripped)], "headings": [h for _, h in headings]})
            continue
        for s, e in _split_sentences(stripped, ls):
            units.append({"kind": "prose", "span": [s, e], "headings": [h for _, h in headings],
                          "table": table if table is not None and stripped.startswith("*") else None})
    return units


_FREQ_TOKEN_RE = re.compile(r"\b(?:QD|BID|TID|QID|daily|once|twice|times|every)\b", re.I)


def _clean_cell(c: str) -> str:
    return c.replace("*", "").strip()


def _cell_is_band(c: str) -> bool:
    """True if the cell is (mostly) a band expression, e.g. '>30 to 59',
    'CrCl ≥15 mL/min', 'Mild (>60-90 mL/minute)'."""
    b = parse_band(c)
    return bool(b) and len(b["text"]) >= 0.4 * len(c.strip())


def _row_all_bands(cells) -> bool:
    real = [_clean_cell(c) for c in cells if _clean_cell(c) not in ("", "<", "^")]
    if len(real) < 2:
        return False
    return all(parse_band(c) is not None and not parse_quantities(c) for c in real)


def _row_is_data(cells) -> bool:
    real = [c for c in cells if c not in ("", "<", "^")]
    if not real:
        return False
    for c in real[1:] if len(real) > 1 else real:
        cc = _clean_cell(c)
        if re.search(r"\d", cc) and not re.fullmatch(r"\(?[A-Za-z /]*\(?(?:mg|mcg|mL|mg/day|mg/kg)[^)]*\)?\)?", cc):
            return True
        if ACTION_RES[1][1].search(cc) or ACTION_RES[2][1].search(cc) or ACTION_RES[4][1].search(cc):
            return True
    if len(real) >= 2 and (parse_band(_clean_cell(real[0])) and not parse_quantities(real[0])):
        return True
    return False


# ---------------------------------------------------------------------------
# Fact helpers
# ---------------------------------------------------------------------------

def _mode(sentence: str) -> str:
    if DESC_STRONG_RE.search(sentence):
        return "descriptive"
    if DESC_WEAK_RE.search(sentence) and not RECOMMEND_RE.search(sentence):
        return "descriptive"
    return "recommendation"


def _actions(clause: str) -> list[str]:
    acts = []
    for name, rx in ACTION_RES:
        if name == "contraindicated" and _NEG_CONTRA.search(clause):
            continue
        if rx.search(clause):
            if name == "adjust" and "no_adjustment" in acts:
                continue
            if name == "reduce" and "no_adjustment" in acts and re.search(r"\bno reduction\b", clause, re.I):
                continue
            acts.append(name)
    return acts


# Reasons that are recorded as notes but do not by themselves lower confidence.
INFO_NOTES = {"unit_from_header", "no_numeric_band", "severity_unspecified", "band_from_caption"}


def _base(fact_type, section, text, sent_span, span, headings, conf_reasons, source_kind, base_offset):
    s, e = sent_span
    notes = sorted({r for r in conf_reasons if r in INFO_NOTES})
    conf_reasons = [r for r in conf_reasons if r not in INFO_NOTES]
    return {
        "schema": SCHEMA_VERSION,
        "fact_type": fact_type,
        "section": section,
        "headings": headings,
        "sentence": text[s:e],
        "sentence_span": [s, e],          # shifted by base_offset in extract_facts()
        "span": [span[0], span[1]],
        "source_kind": source_kind,
        "confidence": "low" if conf_reasons else "high",
        "low_confidence_reasons": sorted(set(conf_reasons)),
        "notes": notes,
    }


def _shift(q: dict, delta: int) -> dict:
    q = dict(q)
    q["span"] = [q["span"][0] + delta, q["span"][1] + delta]
    return q


def _qty_with_freq(text: str, q: dict, rel_offset: int) -> dict:
    """Attach frequency found right after the quantity (<= 45 chars, same clause)."""
    after = text[q["span"][1] - rel_offset:q["span"][1] - rel_offset + 45]
    after = re.split(r"[;.]|\bor\b|\band\b(?!\s+(?:then|after))", after)[0]
    n, ft = frequency_per_day(after)
    q = dict(q)
    if n is not None and not q["per_day"]:
        q["frequency_per_day"] = n
        q["frequency_text"] = ft
    elif re.match(r"^\s*(?:daily|a day|per day)\b", after, re.I) and not q["per_day"]:
        q["per_day"] = True
        q["per_day_from_text"] = True
    return q


def _population(sentence: str, headings: list[str], row_label: str = "") -> dict:
    ctx = " ".join(headings[-2:]) + " " + row_label
    group = None
    if ADULT_RE.search(sentence) and PED_RE.search(sentence) and re.search(r"(?i)\badults? and (?:pediatric|adolescent)|\b(?:pediatric patients|adolescents) and adults\b", sentence):
        return {"group": "adolescent_and_adult" if re.search(r"(?i)adolescent|1[2-7] years", sentence) else "adult_and_pediatric",
                "age_bands": _age_bands(sentence), "weight_bands": _weight_bands(sentence)}
    if PED_RE.search(sentence) or (PED_RE.search(ctx) and not ADULT_RE.search(sentence)):
        group = "pediatric"
    elif ADULT_RE.search(sentence) or ADULT_RE.search(ctx):
        group = "adult"
    if GER_RE.search(sentence) and group is None:
        group = "geriatric"
    ages = _age_bands(re.sub(r"(?i)\baged\s+(?=greater|less|older|younger|≥|>|<|≤)", "", sentence)) or (_age_bands(row_label) if row_label else [])
    if not ages and group != "adult":
        ages = _age_bands(headings[-1]) if headings else []
    weights = _weight_bands(sentence) or (_weight_bands(row_label) if row_label else [])
    if group is None and ages:
        if all(a.get("hi") is None and (a.get("lo_years") or 0) >= 12 for a in ages):
            group = "adolescent_and_adult"
        elif any(a.get("hi_years") is not None and a["hi_years"] <= 18 for a in ages):
            group = "pediatric"
    return {"group": group, "age_bands": ages, "weight_bands": weights}


def _to_years(v, u):
    if v is None:
        return None
    u = (u or "years").lower()
    if u.startswith("month"):
        return round(v / 12, 4)
    if u.startswith("week"):
        return round(v / 52.18, 4)
    if u.startswith("day"):
        return round(v / 365.25, 5)
    return v


def _age_bands(text: str) -> list[dict]:
    out, taken = [], []
    for m in AGE_RANGE_RE.finditer(text):
        if re.search(r"(?i)\b(?:every|for|after|within|over|than|duration of|period of|increments)\s*$", text[max(0, m.start() - 14):m.start()]):
            continue
        hiu = m.group("hiu")
        if m.group("pre") and m.group("pre").lower().endswith("birth"):
            lo, lou = 0.0, hiu
        else:
            lo, lou = float(m.group("lo")), (m.group("lou") or hiu)
        hi = float(m.group("hi"))
        hi_incl = not m.group("hicmp")
        out.append({"lo": lo, "lo_unit": lou.lower(), "lo_inclusive": True, "hi": hi, "hi_unit": hiu.lower(),
                    "hi_inclusive": hi_incl, "lo_years": _to_years(lo, lou), "hi_years": _to_years(hi, hiu),
                    "text": m.group(0).strip()})
        taken.append((m.start(), m.end()))
    for m in AGE_OPEN_RE.finditer(text):
        if m.group("n") and m.group("cmp").lower() in ("under", "less than", "<", "≤") and re.search(r"(?i)\b(?:every|for|after|within|over)\s*$", text[max(0, m.start() - 10):m.start()]):
            continue
        if any(not (m.end() <= a or m.start() >= b) for a, b in taken):
            continue
        if m.group("n"):
            c, n, u = m.group("cmp").lower(), float(m.group("n")), m.group("u")
            if c in ("≥", "at least", "aged", "greater than or equal to"):
                d = {"lo": n, "lo_inclusive": True, "hi": None, "hi_inclusive": None}
                if c == "aged":
                    d = {"lo": n, "lo_inclusive": True, "hi": n + 1, "hi_inclusive": False}
                    d["notes"] = ["single_age"]
            elif c in (">", "older than", "over"):
                d = {"lo": n, "lo_inclusive": False, "hi": None, "hi_inclusive": None}
            elif c in ("≤", "less than or equal to"):
                d = {"lo": None, "lo_inclusive": None, "hi": n, "hi_inclusive": True}
            else:
                d = {"lo": None, "lo_inclusive": None, "hi": n, "hi_inclusive": False}
        else:
            n, u, post = float(m.group("n2")), m.group("u2"), m.group("post").lower()
            if "younger" in post:
                d = {"lo": None, "lo_inclusive": None, "hi": n, "hi_inclusive": True}
            else:
                d = {"lo": n, "lo_inclusive": True, "hi": None, "hi_inclusive": None}
        d.update({"lo_unit": u.lower() if d["lo"] is not None else None, "hi_unit": u.lower() if d["hi"] is not None else None,
                  "lo_years": _to_years(d["lo"], u), "hi_years": _to_years(d["hi"], u), "text": m.group(0).strip()})
        out.append(d)
    return out


_PLAIN_BAND_RE = re.compile(
    rf"^\s*(?:(?P<c1>{CMP})\s*)?(?P<lo>\d+(?:\.\d+)?)\s*(?:(?:to|-|–|through)\s*(?:(?P<c2>{CMP})\s*)?(?P<hi>\d+(?:\.\d+)?))?\s*$", re.I)


def _plain_band(cell: str):
    """Unitless band cell ('2.6 to less than 4', '≥ 50', '35 or more') -> band dict."""
    m = _PLAIN_BAND_RE.match(cell)
    if not m:
        m2 = re.match(r"^\s*(\d+(?:\.\d+)?)\s*(?:or (more|greater|above|less))\s*$", cell, re.I)
        if not m2:
            return None
        v = float(m2.group(1))
        if m2.group(2).lower() == "less":
            return {"lo": None, "lo_inclusive": None, "hi": v, "hi_inclusive": True, "text": cell.strip()}
        return {"lo": v, "lo_inclusive": True, "hi": None, "hi_inclusive": None, "text": cell.strip()}
    lo = float(m.group("lo"))
    if m.group("hi") is None:
        k = _cmp_kind(m.group("c1"))
        if k is None:
            return None
        return {"ge": {"lo": lo, "lo_inclusive": True, "hi": None, "hi_inclusive": None},
                "gt": {"lo": lo, "lo_inclusive": False, "hi": None, "hi_inclusive": None},
                "le": {"lo": None, "lo_inclusive": None, "hi": lo, "hi_inclusive": True},
                "lt": {"lo": None, "lo_inclusive": None, "hi": lo, "hi_inclusive": False}}[k] | {"text": cell.strip()}
    return {"lo": lo, "lo_inclusive": _cmp_kind(m.group("c1")) != "gt", "hi": float(m.group("hi")),
            "hi_inclusive": _cmp_kind(m.group("c2")) != "lt", "text": cell.strip()}


def _weight_bands(text: str) -> list[dict]:
    out, taken = [], []
    for m in WEIGHT_RANGE_RE.finditer(text):
        pre = text[max(0, m.start() - 3):m.start()]
        if "/" in pre:
            continue
        hi_incl = not m.group("hicmp")
        out.append({"lo": float(m.group("lo")), "lo_inclusive": True, "hi": float(m.group("hi")),
                    "hi_inclusive": hi_incl, "unit": "kg", "text": m.group(0).strip()})
        taken.append((m.start(), m.end()))
    for m in WEIGHT_OPEN_RE.finditer(text):
        if any(not (m.end() <= a or m.start() >= b) for a, b in taken):
            continue
        if m.group("n"):
            c, n = m.group("cmp").lower(), float(m.group("n"))
            if c in ("≥", "at least"):
                d = {"lo": n, "lo_inclusive": True, "hi": None, "hi_inclusive": None}
            elif c in (">", "more than", "greater than", "over", "above"):
                d = {"lo": n, "lo_inclusive": False, "hi": None, "hi_inclusive": None}
            elif c == "≤":
                d = {"lo": None, "lo_inclusive": None, "hi": n, "hi_inclusive": True}
            else:
                d = {"lo": None, "lo_inclusive": None, "hi": n, "hi_inclusive": False}
        else:
            n, post = float(m.group("n2")), m.group("post").lower()
            if any(w in post for w in ("more", "greater", "above", "over")):
                d = {"lo": n, "lo_inclusive": True, "hi": None, "hi_inclusive": None}
            else:
                d = {"lo": None, "lo_inclusive": None, "hi": n, "hi_inclusive": True}
        d.update({"unit": "kg", "text": m.group(0).strip()})
        out.append(d)
    return out


# ---------------------------------------------------------------------------
# Max dose
# ---------------------------------------------------------------------------

def _max_facts(text, unit, section, base_offset, conf_extra=(), row_label=""):
    s0, e0 = unit["span"]
    sent = text[s0:e0]
    if ANIMAL_RE.search(sent):
        return []
    facts = []
    qs = [q for q in parse_quantities(sent, s0) if q["kind"] in ("dose", "rate")]
    seen = set()
    for tm in MAX_TRIGGER_RE.finditer(sent):
        t_end = tm.end()
        # first dose quantity after trigger, within 90 chars, no sentence/clause break
        cand = None
        for q in qs:
            rel = q["span"][0] - s0
            if rel >= t_end and rel - t_end <= 90:
                cand = q
                break
        count = None
        cm = COUNT_UNIT_RE.search(sent, t_end, min(len(sent), t_end + 60))
        if cm and (cand is None or cm.start() < cand["span"][0] - s0):
            count = cm
        if cand is None and count is None:
            continue
        q_start = (cand["span"][0] - s0) if count is None else count.start()
        gap = sent[t_end:q_start]
        if re.search(r"[;]|\.\s", gap) or MAX_GAP_BLOCK_RE.search(gap) or MAX_GAP_BLOCK_RE.search(tm.group(0)):
            continue
        # gap may not contain a different number (e.g. "maximum of 6 tablets" handled by count)
        if count is None and re.search(r"\d", gap) and not re.search(r"\(\s*\d+(?:\.\d+)?\s*\)", gap):
            continue
        key = q_start
        if key in seen:
            continue
        seen.add(key)
        reasons = list(conf_extra)
        if _mode(sent) == "descriptive":
            reasons.append("descriptive_statement")
        if count is not None:
            f = _base("max_dose", section, text, unit["span"], (s0 + tm.start(), s0 + count.end()),
                      unit["headings"], reasons + ["count_units_need_strength"], unit["kind"], base_offset)
            after = sent[count.end():count.end() + 40]
            f.update({"value": float(count.group("n")), "value_hi": None, "unit": count.group("u").lower().rstrip("s"),
                      "dimension": "count", "basis": "per_day" if PER_DAY_AFTER_RE.match(after) else "unspecified",
                      "per_kg": False, "per_m2": False, "daily_value": None, "daily_value_source": None,
                      "trigger": tm.group(0), "qualifiers": [], "quantity": None})
            f["population"] = _population(sent, unit["headings"], row_label)
            f["indication_context"] = _indication_context(unit["headings"], row_label)
            facts.append(f)
            continue
        q = _qty_with_freq(sent, cand, s0)
        lead = sent[max(0, tm.start() - 15):q_start].lower()
        after = sent[cand["span"][1] - s0:cand["span"][1] - s0 + 60]
        qualifiers = []
        for w in ("initial", "single", "first two doses", "loading", "maintenance", "starting"):
            if w in lead or (w == "first two doses" and "first two doses" in after.lower()):
                qualifiers.append(w)
        basis = "unspecified"
        daily_value, daily_src = None, None
        lead_before = sent[max(0, tm.start() - 25):tm.start()].lower()
        per_day_lead = (re.search(r"\b(?:daily|per day)\b", sent[tm.start():q_start], re.I) or
                        re.search(r"\bdaily (?:dose|dosage)s?\s+(?:\w+\s+){0,2}$", lead_before))
        if q["per_day"] or per_day_lead:
            basis = "per_day"
        elif PER_DAY_AFTER_RE.match(after) and not q.get("frequency_per_day"):
            basis = "per_day"
        elif q.get("frequency_per_day") is not None or PER_DOSE_AFTER_RE.match(after) or "single" in qualifiers or "first two doses" in qualifiers:
            basis = "per_dose"
        if basis == "per_day":
            daily_value, daily_src = q["value"], "explicit"
        else:
            pm = re.match(rf"^[\sA-Za-z]{{0,30}}\(\s*({NUM})\s*({UNIT})\s*/\s*day\s*\)", after)
            if pm and _unit_info(pm.group(2))[0] == q["unit"]:
                daily_value, daily_src = _num(pm.group(1)), "explicit_parenthetical"
            elif basis == "per_dose" and q.get("frequency_per_day"):
                daily_value, daily_src = round(q["value"] * q["frequency_per_day"], 6), "derived_from_frequency"
        if basis == "unspecified":
            reasons.append("basis_unspecified")
        f = _base("max_dose", section, text, unit["span"], (s0 + tm.start(), cand["span"][1]),
                  unit["headings"], reasons, unit["kind"], base_offset)
        f.update({
            "value": q["value"], "value_hi": q["value_hi"], "unit": q["unit"], "dimension": q["dimension"],
            "basis": basis, "per_kg": q["per_kg"], "per_m2": q["per_m2"],
            "frequency_per_day": q.get("frequency_per_day"),
            "daily_value": daily_value, "daily_value_source": daily_src,
            "trigger": tm.group(0), "qualifiers": qualifiers, "quantity": q,
        })
        bands = find_bands(sent, s0)
        pop = _population(sent, unit["headings"], row_label)
        if bands:
            pop["renal_band"] = {k: v for k, v in bands[0].items() if k != "span"}
        if HEPATIC_MENTION_RE.search(sent):
            pop["hepatic"] = True
        f["population"] = pop
        f["indication_context"] = _indication_context(unit["headings"], row_label)
        facts.append(f)
    return facts


def _indication_context(headings, row_label=""):
    if row_label and row_label not in ("^", "<"):
        return row_label
    for h in reversed(headings):
        if re.search(r"(?i)\b(?:dosage|dosing|dose)\s+(?:for|in)\b|\btreatment\b|\bprophylaxis\b|\bprevention\b|\breduction\b", h):
            return h
    return headings[-1] if headings else None


# ---------------------------------------------------------------------------
# Renal / dialysis / hepatic in prose
# ---------------------------------------------------------------------------

def _renal_prose(text, unit, section, base_offset, equations, heading_text):
    s0, e0 = unit["span"]
    sent = text[s0:e0]
    facts = []
    if ANIMAL_RE.search(sent) or OVERDOSE_RE.search(sent):
        return facts
    bands = find_bands(sent, s0)
    mode = _mode(sent)
    qs_all = [_qty_with_freq(sent, q, s0) for q in parse_quantities(sent, s0) if q["kind"] == "dose"]
    # renal context gate: sentence must mention renal metric/impairment/ESRD
    renal_ctx = bool(CRCL_RE.search(sent) or EGFR_RE.search(sent) or RENAL_MENTION_RE.search(sent))
    if not renal_ctx and not (bands and re.search(r"(?i)renal|kidney", heading_text)):
        return facts
    if bands:
        first = bands[0]["span"][0] - s0
        prefix = sent[:first]
        segs = []
        for i, b in enumerate(bands):
            st = b["span"][0] - s0
            en = bands[i + 1]["span"][0] - s0 if i + 1 < len(bands) else len(sent)
            segs.append((st, en))
        prefix_qs = [q for q in qs_all if q["span"][0] - s0 < first]
        prefix_acts = _actions(prefix)
        interleaved = any(any(st <= q["span"][0] - s0 < en for q in qs_all) for st, en in segs[:-1]) and len(bands) > 1
        for i, b in enumerate(bands):
            st, en = segs[i]
            seg = sent[st:en]
            seg_qs = [q for q in qs_all if st <= q["span"][0] - s0 < en]
            reasons = []
            # keep only the segment portion up to a clause break for actions
            seg_clause = re.split(r";|\.\s", seg)[0]
            acts = _actions(seg_clause[len(b["text"]):]) if seg_clause else []
            doses = seg_qs
            if not doses and prefix_qs and not interleaved:
                doses = prefix_qs
            if not acts:
                acts = prefix_acts
            if not doses and not acts:
                continue
            if doses and "dose" not in acts:
                acts = acts + ["dose"]
            if interleaved:
                reasons.append("ambiguous_band_dose_assignment")
            if mode == "descriptive":
                reasons.append("descriptive_statement")
            metric, msrc = _metric_for(sent[:b["span"][0] - s0], sent, "", heading_text)
            if metric is None:
                reasons.append("metric_unspecified")
            unit_k = b["unit"]
            if unit_k is None:
                # unit stated elsewhere in sentence (e.g. "CrCl 30 to 50 mL/min")
                um = RUNIT_RE.search(sent, b["span"][1] - s0)
                if um:
                    unit_k = _unit_kind(um.group(0))
                else:
                    reasons.append("unit_missing")
            f = _base("renal_adjustment", section, text, unit["span"], b["span"], unit["headings"],
                      reasons + b["notes"] * 0, "prose", base_offset)
            band = {k: v for k, v in b.items() if k not in ("span",)}
            band["unit"] = unit_k
            # local context: from the end of the previous band to the end of this band's segment
            prev_end = (bands[i - 1]["span"][1] - s0) if i else 0
            b_end = b["span"][1] - s0
            local = (sent[prev_end:b_end] if i + 1 < len(bands) else sent[prev_end:]) if len(bands) > 1 else sent
            sevs = list(RENAL_SEVERITY_RE.finditer(sent[prev_end:b["span"][1] - s0] if len(bands) > 1 else sent))
            f.update({
                "metric": metric, "metric_source": msrc, "unit": unit_k,
                "unit_indexed_bsa": (unit_k == "mL/min/1.73m2") if unit_k else None,
                "equation": equations, "band": band,
                "severity": _sev_list(sevs[-1].group("sev")) if sevs else None,
                "esrd": bool(ESRD_RE.search(local)),
                "dialysis": _dialysis_modalities(local),
                "actions": acts, "doses": doses, "mode": mode,
                "initiation_only": bool(re.search(r"(?i)\binitiat", sent)) and "not_recommended" in acts,
            })
            facts.append(f)
        return facts
    # descriptive renal statement without numeric band
    if not RENAL_MENTION_RE.search(sent) and not (CRCL_RE.search(sent) or EGFR_RE.search(sent)):
        return facts
    acts = _actions(sent)
    if not acts and not qs_all:
        return facts
    if not acts and qs_all and not RENAL_SEVERITY_RE.search(sent) and not ESRD_RE.search(sent):
        return facts
    reasons = ["no_numeric_band"]
    if mode == "descriptive":
        reasons.append("descriptive_statement")
    sev_ms = list(RENAL_SEVERITY_RE.finditer(sent))
    if len(sev_ms) > 1 and qs_all:
        # "12.5 mg ... in patients with moderate renal impairment and 6.25 mg ... in severe renal impairment"
        doses_first = (qs_all[0]["span"][0] - s0) < sev_ms[0].start()
        for i, sm in enumerate(sev_ms):
            if doses_first:
                lo = sev_ms[i - 1].end() if i else 0
                hi = sm.start()
            else:
                lo = sm.end()
                hi = sev_ms[i + 1].start() if i + 1 < len(sev_ms) else len(sent)
            dq = [q for q in qs_all if lo <= q["span"][0] - s0 < hi]
            if not dq:
                continue
            f = _base("renal_adjustment", section, text, unit["span"], (s0 + sm.start(), s0 + sm.end()),
                      unit["headings"], reasons + ["severity_dose_pairing_heuristic"], "prose", base_offset)
            f.update({"metric": None, "metric_source": None, "unit": None, "unit_indexed_bsa": None,
                      "equation": equations, "band": None, "severity": _sev_list(sm.group("sev")),
                      "esrd": False, "dialysis": [], "actions": (acts or []) + ["dose"], "doses": dq,
                      "mode": mode, "initiation_only": False, "band_absent": True})
            facts.append(f)
        if facts:
            return facts
    m = RENAL_MENTION_RE.search(sent) or CRCL_RE.search(sent) or EGFR_RE.search(sent)
    sev = sev_ms[0] if sev_ms else None
    if not acts and qs_all:
        acts = ["dose"]
    f = _base("renal_adjustment", section, text, unit["span"], (s0 + m.start(), s0 + m.end()),
              unit["headings"], reasons, "prose", base_offset)
    f.update({"metric": None, "metric_source": None, "unit": None, "unit_indexed_bsa": None,
              "equation": equations, "band": None,
              "severity": _sev_list(sev.group("sev")) if sev else None,
              "esrd": bool(ESRD_RE.search(sent)), "dialysis": _dialysis_modalities(sent),
              "actions": acts, "doses": qs_all, "mode": mode, "initiation_only": False})
    f["band_absent"] = True
    facts.append(f)
    return facts


def _sev_list(s: str) -> list[str]:
    words = [w.lower() for w in re.findall(r"mild|moderate|severe", s, re.I)]
    if re.search(r"(?i)mild\s+to\s+severe", s):
        return ["mild", "moderate", "severe"]
    if re.search(r"(?i)mild\s+to\s+moderate", s):
        return ["mild", "moderate"]
    if re.search(r"(?i)moderate\s+to\s+severe", s):
        return ["moderate", "severe"]
    return sorted(set(words), key=["mild", "moderate", "severe"].index)


def _dialysis_modalities(s: str) -> list[str]:
    s = NOT_DIALYSIS_RE.sub(" ", s)
    mods = set()
    for m in DIALYSIS_RE.finditer(s):
        w = m.group(0).lower()
        if w in ("hemodialysis", "haemodialysis"):
            mods.add("HD")
        elif w in ("peritoneal dialysis", "capd"):
            mods.add("PD")
        elif w.startswith(("crrt", "cvvh", "cavhd", "hemofiltration")):
            mods.add("CRRT")
        else:
            mods.add("unspecified")
    if len(mods) > 1:
        mods.discard("unspecified")
    return sorted(mods)


DIALYSIS_ACTION_RES = [
    ("supplemental_dose", re.compile(r"\bsupplement(?:al|ary)\b", re.I)),
    ("dose_after_dialysis", re.compile(r"\bafter (?:each |every |alternate )?(?:\d+[- ]hour )?(?:hemo)?dialysis\b|\bfollowing (?:each |every )?(?:\d+[- ]hour )?(?:hemo)?dialysis\b|\bpost-?(?:hemo)?dialysis\b|\bafter (?:every |each |alternate )?hemodialysis cycles?\b", re.I)),
    ("timing_independent", re.compile(r"\bwithout regard to (?:the )?timing of (?:the )?(?:hemo)?dialysis\b", re.I)),
]


def _dialysis_prose(text, unit, section, base_offset):
    s0, e0 = unit["span"]
    sent = text[s0:e0]
    if not DIALYSIS_RE.search(NOT_DIALYSIS_RE.sub(" ", sent)) or OVERDOSE_RE.search(sent) or ANIMAL_RE.search(sent):
        return []
    if re.search(r"(?i)\bmay benefit from\b|\buntil renal function is restored\b|\bremoved by\b|\bremoval of\b", sent):
        return []
    acts = [n for n, rx in DIALYSIS_ACTION_RES if rx.search(sent)]
    if "supplemental_dose" in acts and re.search(r"(?i)\b(?:not|no)\b[^.]{0,40}\b(?:required|necessary|needed)\b|\bno supplement", sent):
        acts = ["no_supplemental_dose" if a == "supplemental_dose" else a for a in acts]
    acts += [a for a in _actions(sent) if a in ("not_recommended", "contraindicated", "avoid", "no_adjustment", "adjust", "not_studied", "reduce")]
    qs = [_qty_with_freq(sent, q, s0) for q in parse_quantities(sent, s0) if q["kind"] == "dose"]
    if not acts and not qs:
        return []
    mode = _mode(sent)
    if not acts and mode == "descriptive":
        return []
    reasons = ["descriptive_statement"] if mode == "descriptive" else []
    m = DIALYSIS_RE.search(sent)
    f = _base("dialysis", section, text, unit["span"], (s0 + m.start(), s0 + m.end()), unit["headings"],
              reasons, "prose", base_offset)
    f.update({"modalities": _dialysis_modalities(sent), "actions": sorted(set(acts), key=acts.index),
              "doses": qs, "esrd": bool(ESRD_RE.search(sent)), "mode": mode})
    return [f]


def _hepatic_prose(text, unit, section, base_offset, row_label=""):
    s0, e0 = unit["span"]
    sent = text[s0:e0]
    if ANIMAL_RE.search(sent):
        return []
    mentions = list(HEPATIC_MENTION_RE.finditer(sent))
    if not mentions:
        return []
    classes, sevs, mapping = [], [], {}
    for cm in CHILD_PUGH_RE.finditer(sent):
        if cm.group("cls"):
            cl = re.findall(r"[ABC]", cm.group("cls"))
            if re.search(r"(?i)\bA\s*(?:to|-|–)\s*C\b", cm.group("cls")):
                cl = ["A", "B", "C"]
            classes += cl
        else:
            s1, s2 = int(cm.group("s1")), int(cm.group("s2"))
            for c, (lo, hi) in (("A", (5, 6)), ("B", (7, 9)), ("C", (10, 15))):
                if s1 <= hi and s2 >= lo:
                    classes.append(c)
        # descriptors right before "(Child-Pugh X)" define a mapping, e.g.
        # "moderate (Child-Pugh B)" or "mild to moderate hepatic impairment (Child-Pugh A and B)"
        if cm.group("cls"):
            pre = sent[max(0, cm.start() - 60):cm.start()]
            pre = re.split(r"[;.]|\)", pre)[-1]
            descs = [w.lower() for w in re.findall(r"\b(mild|moderate|severe)\b", pre, re.I)]
            cls_here = re.findall(r"[ABC]", cm.group("cls"))
            if len(descs) == len(cls_here):
                for d_, c_ in zip(descs, cls_here):
                    mapping[d_] = c_
            elif descs and len(cls_here) == 1:
                mapping[descs[-1]] = cls_here[0]
    for hm in mentions:
        win = sent[max(0, hm.start() - 90):hm.start()]
        win = re.split(r"[;.]|\bor with\b|\bwith any\b", win)[-1]
        sevs += [w.lower() for w in HEP_SEVERITY_RE.findall(win)]
        if re.search(r"(?i)mild\s+to\s+severe", win):
            sevs += ["moderate"]
    sevs = sorted(set(sevs), key=["mild", "moderate", "severe"].index)
    classes = sorted(set(classes))
    acts = _actions(sent)
    qs = [_qty_with_freq(sent, q, s0) for q in parse_quantities(sent, s0) if q["kind"] == "dose"]
    if not acts and not qs:
        return []
    mode = _mode(sent)
    reasons = ["descriptive_statement"] if mode == "descriptive" else []
    if not classes and not sevs:
        reasons.append("severity_unspecified")
    if RENAL_MENTION_RE.search(sent) or CRCL_RE.search(sent) or EGFR_RE.search(sent):
        reasons.append("renal_and_hepatic_in_sentence")
    system = "child_pugh" if classes else ("nci" if re.search(r"\bNCI\b", sent) else "descriptive")
    f = _base("hepatic_adjustment", section, text, unit["span"], (s0 + mentions[0].start(), s0 + mentions[0].end()),
              unit["headings"], reasons, unit["kind"], base_offset)
    f.update({"system": system, "child_pugh_classes": classes, "severity": sevs,
              "severity_to_child_pugh": mapping, "actions": acts, "doses": qs, "mode": mode})
    return [f]


def _pediatric_prose(text, unit, section, base_offset, row_label="", row_qs=None, conf_extra=()):
    s0, e0 = unit["span"]
    sent = text[s0:e0]
    if ANIMAL_RE.search(sent):
        return []
    qs = row_qs if row_qs is not None else [_qty_with_freq(sent, q, s0) for q in parse_quantities(sent, s0)]
    qs = [q for q in qs if q["kind"] == "dose" or (q["kind"] == "rate" and q["dimension"] != "volume")]
    if not qs:
        return []
    pop = _population(sent, unit["headings"], row_label)
    if pop["group"] != "pediatric":
        return []
    mode = _mode(sent)
    reasons = list(conf_extra)
    if mode == "descriptive":
        reasons.append("descriptive_statement")
    if "not_studied" in _actions(sent):
        reasons.append("not_studied_statement")
    maxes = [m_ for m_ in _max_facts(text, unit, section, base_offset, row_label=row_label)]
    f = _base("pediatric_dose", section, text, unit["span"], (qs[0]["span"][0], qs[-1]["span"][1]),
              unit["headings"], reasons, unit["kind"], base_offset)
    f.update({
        "age_bands": pop["age_bands"], "weight_bands": pop["weight_bands"],
        "doses": qs, "per_kg": any(q["per_kg"] for q in qs), "per_m2": any(q["per_m2"] for q in qs),
        "max": [{"value": m_["value"], "unit": m_["unit"], "basis": m_["basis"], "per_kg": m_["per_kg"],
                 "daily_value": m_["daily_value"]} for m_ in maxes],
        "mode": mode, "indication_context": _indication_context(unit["headings"], row_label),
    })
    return [f]


# ---------------------------------------------------------------------------
# Tables
# ---------------------------------------------------------------------------
# Unit stated in a column header: "(mg/day)", "(mcg/kg)", ", mcg/kg/day", "Dosage (mg)".
_HDR_UNIT_RE = re.compile(
    r"(?:\(\s*|,\s*)(mg|mcg|g|mL|units?)((?:\s*/\s*(?:kg|day|dose|m2))*)\s*(?:\)|(?=[\s,;]|$))", re.I)


def _column_headers(table, ncols, sub_header=None):
    """Per-column header text, resolving '<' (colspan) to the left and '^' to above."""
    rows = list(table["header_rows"])
    if sub_header:
        rows = [sub_header]
    cols = [""] * ncols
    for r in rows:
        prev = ""
        for j in range(ncols):
            c = r[j] if j < len(r) else ""
            if c == "<":
                c = prev
            elif c == "^":
                c = ""
            if c:
                cols[j] = (cols[j] + " " + c).strip()
            prev = c if c else prev if j < len(r) and r[j] == "<" else c
    return cols


def _cell_quantities(cell: str, header: str, abs_start: int):
    """Quantities in a table cell; if unitless numbers, inherit unit from the
    column header ('(mg)', '(mg/day)').  Returns (quantities, inherited?)."""
    qs = parse_quantities(cell, abs_start)
    if qs:
        return [_qty_with_freq(cell, q, abs_start) for q in qs], False
    hm = _HDR_UNIT_RE.search(header or "")
    if not hm:
        return [], False
    unit_raw = hm.group(1)
    den = re.sub(r"\s+", "", hm.group(2) or "")
    out = []
    for m in re.finditer(rf"(?<![\w.])({NUM})(?:\s*(?:to|–|-)\s*({NUM}))?(?![\w.])", cell):
        if re.match(r"\s*(?:%|hours?|days?|years?)", cell[m.end():], re.I):
            continue
        synth = f"{m.group(0)} {unit_raw}{den.replace(' ', '')}"
        q = parse_quantities(synth, 0)
        if not q:
            continue
        q = q[0]
        q["span"] = [abs_start + m.start(), abs_start + m.end()]
        q["text"] = m.group(0)
        q["unit_from_header"] = True
        after = cell[m.end():m.end() + 30]
        n, ft = frequency_per_day(after)
        if n is not None and re.match(r"^\s*(?:QD|BID|TID|QID|once|twice|three|four|every)", after, re.I):
            q["frequency_per_day"], q["frequency_text"] = n, ft
        out.append(q)
    return out, bool(out)


def _table_row_facts(text, unit, section, base_offset, equations, state):
    """Facts from one table row.  `state` carries row-label inheritance."""
    facts = []
    s0, e0 = unit["span"]
    row = text[s0:e0]
    cells = unit["cells"]
    table = unit["table"]
    caption = table.get("caption", "")
    ncols = max(len(cells), max((len(r) for r in table["header_rows"]), default=0))
    headers = _column_headers(table, ncols, unit.get("sub_header"))
    header_text = " ".join(" | ".join(r) for r in table["header_rows"]) + " " + caption
    heading_text = " ".join(unit["headings"][-2:])
    # absolute start of each cell
    starts, p = [], 0
    for c in row.split("|"):
        lead = len(c) - len(c.lstrip())
        starts.append(s0 + p + lead)
        p += len(c) + 1
    starts += [s0] * (len(cells) - len(starts))
    if not unit["is_data"]:
        return facts
    if ANIMAL_RE.search(row) or OVERDOSE_RE.search(row):
        return facts

    renal_table = bool(CRCL_RE.search(header_text) or EGFR_RE.search(header_text) or
                       RENAL_MENTION_RE.search(caption) or re.search(r"(?i)renal|kidney", caption))
    # resolve row label (first non-band text cell), with ^ inheritance
    label = cells[0] if cells else ""
    if label == "^":
        label = state.get("label", "")
    else:
        state["label"] = label
    reasons_base = []

    # --- renal band: row band (in a cell) or caption band or column bands
    band_col, band = None, None
    for j, c in enumerate(cells[:3]):
        cc = _clean_cell(c)
        if cc in ("", "<", "^"):
            continue
        if parse_quantities(cc) and not RUNIT_RE.search(cc):
            continue
        b = []
        if CRCL_RE.search(cc) or EGFR_RE.search(cc) or RUNIT_RE.search(cc):
            b = find_bands(cc, starts[j], require_context=False)
        elif renal_table and _cell_is_band(cc):
            b = find_bands(cc, starts[j], require_context=False)
        if not b and renal_table and j == 0:
            pb = parse_band(cc)
            if pb and "bare_number_band" in pb["notes"]:
                pb = dict(pb)
                pb["span"] = [starts[j] + pb["span"][0], starts[j] + pb["span"][1]]
                b = [pb]
        if b:
            band_col, band = j, b[0]
            break
    dial_label = DIALYSIS_RE.search(NOT_DIALYSIS_RE.sub(" ", " ".join(_clean_cell(c) for c in cells[:2])))
    is_renal_row = renal_table or band is not None
    if is_renal_row:
        dose_cells = [(j, c) for j, c in enumerate(cells) if j != band_col and c not in ("", "<", "^")
                      and not (j == 0 and band_col is not None and band_col > 0)]
        if band is None and table.get("band_header") and (renal_table):
            # column-band layout (bands are columns)
            bh = table["band_header"]
            bands = [parse_band(_clean_cell(c)) for c in bh if _clean_cell(c) not in ("", "<", "^")]
            normal = find_bands(header_text, require_context=True)
            nb = len(bands)
            data_cells = [c for c in cells[1:]]
            if len(data_cells) == nb + 1 and normal:
                pairs = [(normal[0], data_cells[0], 1)] + [(bands[k], data_cells[k + 1], k + 2) for k in range(nb)]
                for bnd, cell, j in pairs:
                    cc = _clean_cell(cell)
                    if not cc or cc in ("<", "^"):
                        continue
                    qs, inh = _cell_quantities(cc, headers[j] if j < len(headers) else "", starts[j] if j < len(starts) else s0)
                    acts = _actions(cc)
                    if not qs and not acts:
                        continue
                    reasons = ["unit_from_header"] if inh else []
                    bnd = dict(bnd, span=None)   # band text lives in the header; provenance = this cell
                    f = _renal_fact(text, unit, section, base_offset, bnd, header_text, heading_text, equations,
                                    qs, acts, reasons, label, cell_span=(starts[j], starts[j] + len(cell.strip())),
                                    cell_text=" ".join(table["header_rows"][0]) if table["header_rows"] else "")
                    f["band_source"] = "column_header"
                    facts.append(f)
            return facts
        if band is None and renal_table:
            cb = find_bands(caption, require_context=True)
            if cb and len(cb) == 1:
                band = dict(cb[0])
                band["span"] = None
                band["notes"] = band["notes"] + ["band_from_caption"]
        all_qs, inherited, acts = [], False, []
        for j, c in dose_cells:
            cc = c.replace("*", " ")
            h = headers[j] if j < len(headers) else ""
            if re.search(r"(?i)\bmaxim", h):
                continue
            qs, inh = _cell_quantities(cc, h, starts[j] if j < len(starts) else s0)
            for q in qs:
                q["column"] = h or None
            all_qs += [q for q in qs if q["kind"] == "dose"]
            inherited = inherited or inh
            acts += [a for a in _actions(cc) if a not in acts]
        _attach_row_frequency(cells, all_qs)
        if band is not None:
            if not all_qs and not acts:
                return facts
            reasons = list(reasons_base)
            if inherited:
                reasons.append("unit_from_header")
            if "bare_number_band" in band["notes"]:
                reasons.append("bare_number_band")
            f = _renal_fact(text, unit, section, base_offset, band, header_text, heading_text, equations,
                            all_qs, acts, reasons, label if band_col != 0 else "",
                            cell_text=cells[band_col] if band_col is not None else "")
            f["band_source"] = "caption" if "band_from_caption" in band["notes"] else "row"
            if dial_label:
                f["dialysis"] = _dialysis_modalities(" ".join(cells[:2]))
            facts.append(f)
        if dial_label or (band is None and DIALYSIS_RE.search(NOT_DIALYSIS_RE.sub(" ", label or ""))):
            if all_qs or acts:
                reasons = ["unit_from_header"] if inherited else []
                hdr_all = " ".join(headers)
                dacts = [n for n, rx in DIALYSIS_ACTION_RES if rx.search(row + " " + (" ".join(unit.get("sub_header") or [])))]
                dacts += [a for a in acts if a not in dacts]
                m = DIALYSIS_RE.search(row)
                f = _base("dialysis", section, text, unit["span"], (s0 + m.start(), s0 + m.end()),
                          unit["headings"], reasons, "table_row", base_offset)
                f.update({"modalities": _dialysis_modalities(" ".join(cells[:2])), "actions": dacts,
                          "doses": all_qs, "esrd": bool(ESRD_RE.search(row)), "mode": "recommendation",
                          "table": {"caption": caption, "header": header_text.strip()}})
                facts.append(f)
        if band is None and not dial_label and ESRD_RE.search(label or "") and acts:
            f = _base("renal_adjustment", section, text, unit["span"], (s0, e0), unit["headings"], [],
                      "table_row", base_offset)
            f.update({"metric": None, "metric_source": None, "unit": None, "unit_indexed_bsa": None,
                      "equation": equations, "band": None, "severity": None, "esrd": True,
                      "dialysis": [], "actions": acts, "doses": all_qs, "mode": "recommendation",
                      "initiation_only": False, "band_absent": True, "row_label": label,
                      "table": {"caption": caption, "header": header_text.strip()}})
            facts.append(f)
    # --- pediatric / max from rows (any table)
    ped_ctx = bool(PED_RE.search(header_text + " " + heading_text + " " + label) or
                   re.search(r"(?i)body weight|\bweight\b|\bage\b", header_text))
    row_qs_all = []
    for j, c in enumerate(cells):
        if c in ("", "<", "^"):
            continue
        h = headers[j] if j < len(headers) else ""
        qs, inh = _cell_quantities(c.replace("*", " "), h, starts[j] if j < len(starts) else s0)
        for q in qs:
            q["column"] = h or None
            if inh:
                q["unit_from_header"] = True
        row_qs_all += qs
        # maximum column
        if re.search(r"(?i)\bmaxim", h):
            for q in qs:
                if q["kind"] != "dose":
                    continue
                if any(f_["fact_type"] == "max_dose" and f_["span"][0] == base_offset + q["span"][0] for f_ in facts):
                    continue
                reasons = ["unit_from_header"] if inh else []
                f = _base("max_dose", section, text, unit["span"], q["span"], unit["headings"], reasons,
                          "table_row", base_offset)
                q2 = q
                basis = "per_day" if q2["per_day"] else ("per_dose" if q2.get("frequency_per_day") else "unspecified")
                f.update({"value": q2["value"], "value_hi": q2["value_hi"], "unit": q2["unit"], "dimension": q2["dimension"],
                          "basis": basis, "per_kg": q2["per_kg"], "per_m2": q2["per_m2"],
                          "frequency_per_day": q2.get("frequency_per_day"),
                          "daily_value": q2["value"] if basis == "per_day" else None,
                          "daily_value_source": "explicit" if basis == "per_day" else None,
                          "trigger": "column:" + h, "qualifiers": [], "quantity": q2,
                          "population": _population(row, unit["headings"], label),
                          "indication_context": _indication_context(unit["headings"], label),
                          "table": {"caption": caption, "header": header_text.strip()}})
                facts.append(f)
    # in-cell max triggers ("not to exceed 600 mg/day")
    for mf in _max_facts(text, unit, section, base_offset, row_label=label):
        if not any(f_["fact_type"] == "max_dose" and f_["quantity"] and mf["quantity"] and
                   f_["quantity"]["span"] == mf["quantity"]["span"] for f_ in facts):
            mf["table"] = {"caption": caption, "header": header_text.strip()}
            facts.append(mf)
    if ped_ctx and row_qs_all and not is_renal_row:
        weights = []
        ages = []
        for j, c in enumerate(cells[:3]):
            cc = _clean_cell(c)
            h = headers[j] if j < len(headers) else ""
            w, a = _weight_bands(cc), _age_bands(cc)
            if not w and not a and cc:
                gb = _plain_band(cc)
                if gb and re.search(r"(?i)\bweight\b", h) and re.search(r"(?i)\bkg\b", h):
                    gb["unit"] = "kg"
                    gb["unit_from_header"] = True
                    w = [gb]
                elif gb and re.search(r"(?i)\bage\b", h):
                    um = re.search(r"(?i)\b(years?|months?|weeks?|days?)\b", h)
                    if um:
                        u = um.group(1).lower()
                        gb.update({"lo_unit": u, "hi_unit": u, "lo_years": _to_years(gb["lo"], u),
                                   "hi_years": _to_years(gb["hi"], u), "unit_from_header": True})
                        a = [gb]
            weights += w
            ages += a
        row_qs_all = [q for q in row_qs_all if not re.search(r"(?i)dosage form|formulation|strength|product|presentation", q.get("column") or "")]
        pop = _population(row, unit["headings"], label)
        if weights or ages or PED_RE.search(label or ""):
            qs = [q for q in row_qs_all if q["kind"] in ("dose", "rate")]
            if qs:
                reasons = ["unit_from_header"] if any(q.get("unit_from_header") for q in qs) else []
                if len(cells) < ncols:
                    reasons.append("row_shorter_than_header")
                f = _base("pediatric_dose", section, text, unit["span"], (qs[0]["span"][0], qs[-1]["span"][1]),
                          unit["headings"], reasons, "table_row", base_offset)
                f.update({"age_bands": ages or pop["age_bands"], "weight_bands": weights or pop["weight_bands"],
                          "doses": qs, "per_kg": any(q["per_kg"] for q in qs), "per_m2": any(q["per_m2"] for q in qs),
                          "max": [{"value": m_["value"], "unit": m_["unit"], "basis": m_["basis"], "per_kg": m_["per_kg"],
                                   "daily_value": m_["daily_value"]} for m_ in facts if m_["fact_type"] == "max_dose"],
                          "mode": "recommendation", "indication_context": _indication_context(unit["headings"], label),
                          "row_label": label,
                          "table": {"caption": caption, "header": header_text.strip()}})
                facts.append(f)
    # hepatic rows
    if HEPATIC_MENTION_RE.search(row) or (re.search(r"(?i)hepatic|child-pugh", header_text) and CHILD_PUGH_RE.search(row)):
        facts += _hepatic_prose(text, unit, section, base_offset, label)
    return facts


def _attach_row_frequency(cells, qs):
    """If a row has a cell that is only a frequency ('Every 12 hours', 'QD'),
    attach it to doses in the row that have none."""
    freq_cells = []
    for c in cells:
        cc = _clean_cell(c)
        if cc and not re.search(r"\d+\s*(?:mg|mcg|g|mL)\b", cc):
            n, ft = frequency_per_day(cc)
            if n is not None and len(cc) <= 40:
                freq_cells.append((n, ft))
    if len(freq_cells) == 1:
        for q in qs:
            if q.get("frequency_per_day") is None and not q["per_day"]:
                q["frequency_per_day"], q["frequency_text"] = freq_cells[0]
                q["frequency_from_row"] = True


def _renal_fact(text, unit, section, base_offset, band, header_text, heading_text, equations,
                qs, acts, reasons, label, cell_span=None, cell_text=""):
    s0, e0 = unit["span"]
    metric, msrc = _metric_for(cell_text, "", header_text, heading_text)
    if msrc == "sentence":
        msrc = "table_cell"
    if metric is None:
        reasons = reasons + ["metric_unspecified"]
    unit_k = band.get("unit")
    if unit_k is None:
        um = RUNIT_RE.search(header_text)
        unit_k = _unit_kind(um.group(0)) if um else None
        if unit_k is None:
            reasons = reasons + ["unit_missing"]
    span = band["span"] if band.get("span") else (cell_span or (s0, e0))
    f = _base("renal_adjustment", section, text, unit["span"], span, unit["headings"], reasons,
              "table_row", base_offset)
    b = {k: v for k, v in band.items() if k != "span"}
    b["unit"] = unit_k
    sev = re.search(r"(?i)\b(mild|moderate|severe)\b", label or "")
    f.update({"metric": metric, "metric_source": msrc, "unit": unit_k,
              "unit_indexed_bsa": (unit_k == "mL/min/1.73m2") if unit_k else None,
              "equation": equations, "band": b,
              "severity": [sev.group(1).lower()] if sev else None,
              "esrd": bool(ESRD_RE.search(label or "")), "dialysis": _dialysis_modalities(label or ""),
              "actions": acts if acts else (["dose"] if qs else []), "doses": qs, "mode": "recommendation",
              "initiation_only": False, "row_label": label or None,
              "table": {"caption": unit["table"].get("caption", ""), "header": header_text.strip()}})
    if qs and "dose" not in f["actions"]:
        f["actions"] = f["actions"] + ["dose"]
    return f


# ---------------------------------------------------------------------------
# Run-on (openFDA) tables
# ---------------------------------------------------------------------------
_RUNON_BAND_RE = re.compile(rf"(?:(?:{_GE}|{_GT}|{_LE}|{_LT})\s*\d{{1,3}}(?:\s*(?:to|–|-)\s*\d{{1,3}})?)(?![\d.])(?!\s*(?:mL|ml))", re.I)


def _runon_facts(text, unit, section, base_offset, equations):
    """openFDA flattens tables into one run of tokens.  If a prose unit has a
    renal metric and >= 2 comparator-prefixed bands without units, split at
    bands and read the following numbers (unit from a '(mg...)' header
    fragment).  Always low confidence."""
    s0, e0 = unit["span"]
    sent = text[s0:e0]
    if not (CRCL_RE.search(sent) or EGFR_RE.search(sent)):
        return []
    bands = [m for m in _RUNON_BAND_RE.finditer(sent) if not RUNIT_RE.match(sent, m.end()) and
             not re.match(r"\s*mL", sent[m.end():])]
    if len(bands) < 2:
        return []
    hm = _HDR_UNIT_RE.search(sent[:bands[0].start()])
    if not hm:
        return []
    header = sent[:bands[0].start()]
    metric, _ = _metric_for("", "", header, "")
    facts = []
    for i, bm in enumerate(bands):
        seg_end = bands[i + 1].start() if i + 1 < len(bands) else len(sent)
        seg = sent[bm.end():seg_end]
        # stop at first alphabetic run that is not a frequency token
        stop = re.search(r"\b(?!(?:to|QD|BID|TID|QID)\b)[A-Za-z]{3,}", seg)
        seg = seg[:stop.start()] if stop else seg
        qs, _ = _cell_quantities(seg, header[hm.start():], s0 + bm.end())
        # in run-on text only ranges ("900 to 3600") or regimen tokens ("300 TID") are trusted
        qs = [q for q in qs if q["value_hi"] is not None or q.get("frequency_per_day") is not None]
        if not qs:
            continue
        b = parse_band(bm.group(0))
        b = dict(b)
        b["span"] = [s0 + bm.start(), s0 + bm.end()]
        um = RUNIT_RE.search(header)
        b["unit"] = _unit_kind(um.group(0)) if um else None
        f = _base("renal_adjustment", section, text, unit["span"], b["span"], unit["headings"],
                  ["runon_table", "unit_from_header"], "runon_table", base_offset)
        bb = {k: v for k, v in b.items() if k != "span"}
        f.update({"metric": metric, "metric_source": "runon_header", "unit": b["unit"],
                  "unit_indexed_bsa": (b["unit"] == "mL/min/1.73m2") if b["unit"] else None,
                  "equation": equations, "band": bb, "severity": None, "esrd": False, "dialysis": [],
                  "actions": ["dose"], "doses": qs, "mode": "recommendation", "initiation_only": False,
                  "band_source": "runon"})
        facts.append(f)
    return facts


# ---------------------------------------------------------------------------
# Driver
# ---------------------------------------------------------------------------
ALL_TYPES = ("max_dose", "renal_adjustment", "dialysis", "hepatic_adjustment", "pediatric_dose", "dose_quantity")


def extract_facts(text: str, section: str | None = None, base_offset: int = 0, types=None) -> list[dict]:
    """Extract dosing facts from one section's text.

    `section`: free-text section name recorded in each fact (e.g. openFDA
    field name or SPL LOINC title).  `base_offset`: added to every span (use
    when `text` is a slice of a larger document).  Spans index into `text`
    (+ base_offset); `fact['sentence'] == text[sentence_span]` holds."""
    types = set(types or ALL_TYPES)
    equations = _equations(text)
    units = segment(text)
    facts: list[dict] = []
    state: dict = {}
    for u in units:
        if u["kind"] in ("heading", "caption"):
            continue
        heading_text = " ".join(u["headings"][-2:])
        if u["kind"] == "row":
            facts += _table_row_facts(text, u, section, base_offset, equations, state)
            continue
        state = {}
        sent = text[u["span"][0]:u["span"][1]]
        if re.match(r"(?i)^table\s+\d+[.:]?\s", sent):
            continue   # table captions describe, they do not instruct
        if "max_dose" in types:
            facts += _max_facts(text, u, section, base_offset)
        if "renal_adjustment" in types:
            ro = _runon_facts(text, u, section, base_offset, equations)
            if ro:
                facts += ro
            else:
                facts += _renal_prose(text, u, section, base_offset, equations, heading_text)
        if "dialysis" in types:
            facts += _dialysis_prose(text, u, section, base_offset)
        if "hepatic_adjustment" in types:
            facts += _hepatic_prose(text, u, section, base_offset)
        if "pediatric_dose" in types:
            facts += _pediatric_prose(text, u, section, base_offset)
    if "dose_quantity" in types:
        sent_of = [(u["span"], u) for u in units if u["kind"] not in ("heading",)]
        for q in parse_quantities(text, 0):
            host = next((uu for sp, uu in sent_of if sp[0] <= q["span"][0] < sp[1]), None)
            if host is None:
                continue
            reasons = []
            f = _base("dose_quantity", section, text, host["span"], q["span"], host["headings"], reasons,
                      host["kind"], base_offset)
            f["quantity"] = _qty_with_freq(text, q, 0)
            f["quantity"]["span"] = list(q["span"])
            f["anomaly_flags"] = q["flags"]
            facts.append(f)
    facts = [f for f in facts if f["fact_type"] in types]
    if base_offset:
        for f in facts:
            f["span"] = [f["span"][0] + base_offset, f["span"][1] + base_offset]
            f["sentence_span"] = [f["sentence_span"][0] + base_offset, f["sentence_span"][1] + base_offset]
            if f.get("doses"):
                f["doses"] = [_shift(q, base_offset) for q in f["doses"]]
            if f.get("quantity") and f["fact_type"] != "dose_quantity":
                f["quantity"] = _shift(f["quantity"], base_offset)
    return facts


def extract_label(sections, types=None) -> list[dict]:
    """sections: iterable of {"section": name, "title": title, "text": text}.
    Each fact gets section = '<section>: <title>'."""
    out = []
    for s in sections:
        name = s.get("section") or ""
        if s.get("title"):
            name = f"{name}: {s['title']}" if name else s["title"]
        out += extract_facts(s["text"], section=name, types=types)
    return out


def _main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    path = argv[1]
    raw = open(path, encoding="utf-8").read()
    try:
        data = json.loads(raw)
    except ValueError:
        data = None
    if isinstance(data, dict) and "sections" in data:
        facts = extract_label(data["sections"])
    else:
        facts = extract_facts(raw, section=path)
    for f in facts:
        print(json.dumps(f, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(_main(sys.argv))
