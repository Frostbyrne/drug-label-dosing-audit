#!/usr/bin/env python3
"""Cross-manufacturer dosing audit: diff every generic label against its comparator.

Inputs   /tmp/label-run/labels.jsonl.gz, manifest.json (ingest/fetch.py),
         targets/targets.csv, targets/ingest_targets.csv, targets/ob_carveout_grounds.json
Output   OUT/discrepancies.csv (+ OUT/summary.txt)

Pipeline (RULES.md section 2-3):
 1. Per target: comparator label (targets.csv comparator_spl_setid, checked against
    rules.choose_comparator; C2 keeps the discontinued RLD's label as secondary comparator,
    C4 picks per generic the best-matching candidate RLD label, C3 = RS label + consensus
    severity reduction).  Generic units = distinct original-manufacturer texts (dedup_key =
    application + text sha); repackager labels are counted against the text they carry,
    repackager-only texts are compared too and classified REPACKAGER_LAG when the source
    application's own text does not share the finding (R2).
 2. labeltext.label_sections -> extract/facts.py -> adapter.adapt (rules schema).
 3. Pairing (this file) + rules.diff_facts on aligned fact pairs + rules.classify.
    Absence findings pass three guards before they may be SUSPECT:
      G-SECTION  the generic's corresponding text domain (renal/hepatic/pediatric/dialysis)
                 exists in the extracted sections, else NEEDS_REVIEW (absence unverifiable);
      G-NUM      the comparator statement's key numbers (band endpoints, max amount) do not
                 occur in the generic's domain text, else NEEDS_REVIEW (extractor gap);
      G-PHRASE   no categorical generic statement expresses the same restriction.
 4. Summary per target and severity on stdout.

Run:  nice -n 19 taskset -c 6,7 python3 audit.py [--labels ..] [--out DIR] [--asof YYYY-MM-DD]
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import difflib
import gzip
import json
import os
import re
import sys
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "extract"))
sys.path.insert(0, os.path.join(HERE, "rules"))
import facts as X          # noqa: E402  extract/facts.py
import rules as R          # noqa: E402  rules/rules.py
import adapter as A        # noqa: E402
import labeltext as LT     # noqa: E402

EXTRACT_TYPES = [t for t in X.ALL_TYPES if t != "dose_quantity"]

THERAPEUTIC_CLASS = {
    "T01": "antiepileptic", "T02": "antiepileptic", "T03": "antiepileptic", "T35": "antiepileptic",
    "T38": "antiepileptic", "T39": "antiepileptic",
    "T05": "anticoagulant", "T19": "anticoagulant", "T20": "anticoagulant", "T21": "anticoagulant",
    "T30": "anticoagulant",
    "T07": "anti-infective", "T08": "anti-infective", "T09": "anti-infective", "T10": "anti-infective",
    "T15": "anti-infective", "T16": "anti-infective", "T17": "anti-infective", "T28": "anti-infective",
    "T41": "anti-infective", "T42": "anti-infective", "T43": "anti-infective",
    "T36": "immunosuppressant",
}

SEV = {0: "S0", 1: "S1", 2: "S2", 3: "S3", 4: "S4"}


# ----------------------------------------------------------------------------- loading

def parse_date(s):
    if not s:
        return None
    for fmt in ("%b %d, %Y", "%Y%m%d", "%Y-%m-%d"):
        try:
            return dt.datetime.strptime(s, fmt).date().isoformat()
        except ValueError:
            pass
    return None


def appl_short(appl_id: str) -> str:
    """'ANDA090564' -> 'A090564', 'NDA020357' -> 'N020357' (rules/targets.csv convention)."""
    m = re.match(r"^(ANDA|NDA|BLA|ANADA|NADA)(\d+)$", appl_id or "")
    if not m:
        return appl_id or ""
    return {"ANDA": "A", "NDA": "N", "BLA": "B", "ANADA": "V", "NADA": "V"}[m.group(1)] + m.group(2)


def load_targets():
    T = list(csv.DictReader(open(os.path.join(HERE, "targets", "targets.csv"))))
    IT = {r["target_id"]: f"{r['ingredient']}|{r['dose_form']}" for r in csv.DictReader(open(os.path.join(HERE, "targets", "ingest_targets.csv")))}
    G = json.load(open(os.path.join(HERE, "targets", "ob_carveout_grounds.json")))
    for t in T:
        t["label_key"] = IT[t["target_id"]]
        t["grounds"] = G.get(t["target_id"], {})
    return T


def label_ctx(rec, tkey, target):
    """rules 'label context' for one SPL record and target."""
    apps = rec.get("applications") or []
    app = next((a for a in apps if (a.get("ob") or {}).get(tkey)), apps[0] if apps else None)
    cat = (app or {}).get("category") or ""
    role = (rec.get("role") or {}).get(tkey, "")
    if cat == "ANDA":
        at = "ANDA"
    elif cat.startswith("NDA"):
        at = "NDA"
    elif "OTC" in cat.upper() or "MONOGRAPH" in cat.upper():
        at = "OTC_MONOGRAPH"
    elif cat in ("ANADA", "NADA"):
        at = "VETERINARY"
    elif not app:
        at = "NO_APPLICATION"
    else:
        at = "UNAPPROVED"
    ob = ((app or {}).get("ob") or {}).get(tkey) or {}
    actives = set()
    for p in rec.get("products") or []:
        if (p.get("target_match") or {}).get(tkey):
            for a in p.get("active") or []:
                actives.add((a.get("moiety") or a.get("substance") or "").upper())
    return {
        "set_id": rec["setid"], "version": rec.get("version"), "published": parse_date(rec.get("published_date")) or parse_date(rec.get("effective_date")),
        "appl": appl_short((app or {}).get("id", "")), "appl_full": (app or {}).get("id", ""),
        "appl_type": at, "rx_otc": rec.get("product_type"), "role": role,
        "ob_df_route": ob.get("df_route") or target["ob_df_route"],
        "active_set": sorted(actives), "is_repackager": bool((rec.get("repackager") or {}).get("is_repackager")),
        "marketed": ob.get("marketed") if ob else None, "labeler": (rec.get("labeler") or {}).get("name"),
        "te_codes": ob.get("te_codes") or [], "strengths": ob.get("strengths") or [],
    }


# ----------------------------------------------------------------------------- extraction (cached per text)

class Extracted:
    __slots__ = ("text", "sections", "raw", "adapted", "dropped", "headings_ind", "qty_mg", "qty_any",
                 "ped_use", "plr", "setid")

    def __init__(self, rec, drug_words):
        self.setid = rec["setid"]
        old_refs = sum(len(re.findall(r"\((?:see |See )?(?:CONTRAINDICATIONS|WARNINGS|PRECAUTIONS|DOSAGE AND ADMINISTRATION)\b", s.get("text") or ""))
                       for s in rec.get("sections") or [])
        # PLR by document type, and not old-format content re-wrapped in PLR section codes
        self.plr = rec.get("format") == "PLR" and old_refs < 2
        self.ped_use = any(s.get("kind") == "pediatric_use" and (s.get("text") or "").strip() for s in rec.get("sections") or [])
        secs = LT.label_sections(rec)
        self.sections = secs
        self.text = "\n\n".join(s["text"] for s in secs)
        self.raw = X.extract_label(secs, types=EXTRACT_TYPES)
        self.adapted, self.dropped = A.adapt_with_log(self.raw, drug_words)
        inds = set()
        for s in secs:
            if s["kind"] != "dosage_and_administration":
                continue
            for u in X.segment(s["text"]):
                if u["kind"] == "heading":
                    h = s["text"][u["span"][0]:u["span"][1]]
                    ni = A.norm_indication(h, drug_words)
                    if ni != "*":
                        inds.add(ni)
        for a in self.adapted:
            if a.get("indication") not in (None, "*", "dialysis"):
                inds.add(a["indication"])
        self.headings_ind = inds
        self.qty_mg, self.qty_any = set(), set()
        for q in X.parse_quantities(self.text):
            for v in (q.get("value_mg"), q.get("value_hi_mg")):
                if v is not None:
                    self.qty_mg.add(round(v, 4))
            for v in (q.get("value"), q.get("value_hi")):
                if v is not None:
                    self.qty_any.add((round(v, 4), q["unit"]))


# ----------------------------------------------------------------------------- text guards

RENAL_CTX = re.compile(X.CRCL_RE.pattern + "|" + X.EGFR_RE.pattern + r"|\brenal\b|\bkidney\b|\bESRD\b|\bdialysis\b|\bcreatinine\b", re.I)
HEP_CTX = X.HEPATIC_MENTION_RE
PED_CTX = X.PED_RE
DIAL_CTX = X.DIALYSIS_RE


def windows(text, rx, w=350):
    out = []
    for m in rx.finditer(text):
        out.append(text[max(0, m.start() - w):m.end() + w])
    return out


IMAGE_NEAR = 1500


def guard_image(gen: Extracted, rx, comp: "Extracted" = None):
    """The generic's relevant passage contains more images than the comparator's (a table or dosing
    statement rendered as an image is invisible to the extractor): absence cannot be verified."""
    n_g = images_near(gen.text, rx)
    n_c = images_near(comp.text, rx) if comp is not None else 0
    kind = _CUR_COMP_FACT.get("kind")
    if n_g and (comp is None or n_g > n_c or
                (comp is not None and _CUR_COMP_FACT.get("table") and not any(
                    f.get("table") and f["kind"] == kind for f in gen.adapted))):
        return "NEEDS_REVIEW", "G-IMAGE:generic's relevant passage contains an image where the comparator has text/table"
    return None, None


_CUR_COMP_FACT = {}


def images_near(text, rx, w=IMAGE_NEAR):
    """Number of distinct '[image]' markers within w characters of a domain mention."""
    spans = [(max(0, m.start() - w), m.end() + w) for m in rx.finditer(text)]
    return sum(1 for m in re.finditer(r"\[image\]", text) if any(a <= m.start() < b for a, b in spans))


def band_text_present(text_windows, lo, hi):
    """The band is written in the other label (same numbers in one band expression, +/-1)."""
    def alt(n):
        return "(?:" + "|".join(re.escape(f"{x:g}") for x in {n - 1, n, n + 1}) + ")"
    pats = []
    sep = r"\s*(?:mL\s*/\s*min(?:ute)?\s*)?(?:to|-|–|—|and|through)\s*(?:<|≤|less than(?: or equal to)?)?\s*"
    if lo is not None and hi is not None:
        pats.append(rf"(?<![\d.]){alt(lo)}{sep}{alt(hi)}(?![\d.])")
    elif hi is not None:
        pats.append(rf"(?:<|≤|less than|below|under|up to|lower than|or less|not more than)\s*(?:or equal to\s*)?{alt(hi)}(?![\d.])")
        pats.append(rf"(?<![\d.]){alt(hi)}\s*(?:mL\s*/\s*min(?:ute)?\s*)?(?:or less|or below|and below)")
    elif lo is not None:
        pats.append(rf"(?:>|≥|greater than|above|at least|more than|over)\s*(?:or equal to\s*)?{alt(lo)}(?![\d.])")
        pats.append(rf"(?<![\d.]){alt(lo)}\s*(?:mL\s*/\s*min(?:ute)?\s*)?(?:or (?:greater|more|above|higher)|and (?:above|over|greater))")
    return any(re.search(p, w, re.I) for p in pats for w in text_windows)


def guard_band(gen: Extracted, c):
    """Renal band absent from the generic facts.  -> (status, reason)."""
    _CUR_COMP_FACT["table"] = bool(c.get("table")) or (c.get("text") or "").startswith("* ")   # table row or table note
    _CUR_COMP_FACT["kind"] = c.get("kind")
    r = (c.get("condition") or {}).get("renal") or {}
    wins = windows(gen.text, RENAL_CTX)
    if not wins:
        return "NEEDS_REVIEW", "G-SECTION:no renal text in generic's extracted sections"
    gi_ = guard_image(gen, RENAL_CTX, _CUR_COMP_FACT.get("comp"))
    if gi_[0]:
        return gi_
    lo, hi = r.get("lo"), r.get("hi")
    if (lo is not None or hi is not None) and band_text_present(wins, lo, hi):
        return "NEEDS_REVIEW", f"G-NUM:band {lo}/{hi} is written in generic renal text (extractor gap)"
    return None, None


def guard_hepatic(gen: Extracted, c):
    _CUR_COMP_FACT["table"] = bool(c.get("table")) or (c.get("text") or "").startswith("* ")   # table row or table note
    _CUR_COMP_FACT["kind"] = c.get("kind")
    wins = windows(gen.text, HEP_CTX, 250)
    if not wins:
        return "NEEDS_REVIEW", "G-SECTION:no hepatic text in generic's extracted sections"
    gi_ = guard_image(gen, HEP_CTX, _CUR_COMP_FACT.get("comp"))
    if gi_[0]:
        return gi_
    act = c.get("action")
    pats = {"contraindicated": r"contraindicat", "not_recommended": r"not recommended|should not|do not use",
            "avoid": r"\bavoid|not recommended|contraindicat", "reduce_to": r"reduc|lower|decreas|adjust|\d\s*mg"}
    p = pats.get(act)
    cls = ((c.get("condition") or {}).get("hepatic") or {}).get("class", "any")
    clsw = {"A": r"\bA\b|mild", "B": r"\bB\b|moderate", "C": r"\bC\b|severe", "mild": r"mild|\bA\b",
            "moderate": r"moderate|\bB\b", "severe": r"severe|\bC\b"}.get(cls, r".")
    if p and any(re.search(p, w, re.I) and re.search(clsw, w) for w in wins):
        return "NEEDS_REVIEW", f"G-PHRASE:generic hepatic text has '{act}' wording for class {cls} (extractor gap?)"
    return None, None


def guard_max(gen: Extracted, c, ingredient):
    _CUR_COMP_FACT["table"] = bool(c.get("table")) or (c.get("text") or "").startswith("* ")   # table row or table note
    _CUR_COMP_FACT["kind"] = c.get("kind")
    v, _ = R.to_canonical(c.get("amount"), c.get("unit"), ingredient)
    if v is None:
        return "NEEDS_REVIEW", "G-NUM:no comparable amount"
    if "[image]" in gen.text:
        gi_ = guard_image(gen, re.compile(r"(?i)maxim|not (?:to )?exceed|up to"), _CUR_COMP_FACT.get("comp"))
        if gi_[0]:
            return gi_
    if c.get("unit") in R.MASS_TO_MG:
        if any(abs(x - v) <= 0.01 * v for x in gen.qty_mg):
            return "NEEDS_REVIEW", f"G-NUM:{v:g} mg occurs in generic text (stated outside a max trigger)"
        f = R.SALT_FACTOR.get((ingredient or "").upper())
        if f and any(abs(x - v * f) <= 0.03 * v or abs(x - v / f) <= 0.03 * v for x in gen.qty_mg):
            return "NEEDS_REVIEW", "G-NUM:salt/base-equivalent amount occurs in generic text"
    elif any(abs(x - c["amount"]) <= 0.01 * c["amount"] and u == c.get("unit") for x, u in gen.qty_any):
        return "NEEDS_REVIEW", "G-NUM:amount occurs in generic text"
    return None, None


def guard_contra(gen: Extracted, c):
    _CUR_COMP_FACT["table"] = bool(c.get("table")) or (c.get("text") or "").startswith("* ")   # table row or table note
    _CUR_COMP_FACT["kind"] = c.get("kind")
    wins = windows(gen.text, RENAL_CTX, 200)
    if not wins:
        return "NEEDS_REVIEW", "G-SECTION:no renal text in generic's extracted sections"
    gi_ = guard_image(gen, RENAL_CTX, _CUR_COMP_FACT.get("comp"))
    if gi_[0]:
        return gi_
    if any(re.search(r"contraindicat|not recommended|should not be used|avoid|do not (?:use|administer)", w, re.I) for w in wins):
        return "NEEDS_REVIEW", "G-PHRASE:generic has restrictive wording near renal terms"
    return None, None


def guard_ped(gen: Extracted, c):
    _CUR_COMP_FACT["table"] = bool(c.get("table")) or (c.get("text") or "").startswith("* ")   # table row or table note
    _CUR_COMP_FACT["kind"] = c.get("kind")
    if not PED_CTX.search(gen.text):
        return "NEEDS_REVIEW", "G-SECTION:no pediatric text in generic's extracted sections"
    gi_ = guard_image(gen, PED_CTX, _CUR_COMP_FACT.get("comp"))
    if gi_[0]:
        return gi_
    if any(q[1] in ("mg", "mcg") for q in gen.qty_any) and re.search(r"mg\s*/\s*kg|mg per kg|mg/m", gen.text) and \
            re.search(r"(?i)pediatric|children", gen.text):
        return "NEEDS_REVIEW", "G-NUM:generic has weight-based pediatric dosing text (extractor gap?)"
    return None, None


def guard_dial(gen: Extracted, c):
    _CUR_COMP_FACT["table"] = bool(c.get("table")) or (c.get("text") or "").startswith("* ")   # table row or table note
    _CUR_COMP_FACT["kind"] = c.get("kind")
    wins = windows(gen.text, DIAL_CTX, 300)
    if not wins:
        return "NEEDS_REVIEW", "G-SECTION:no dialysis text in generic's extracted sections"
    gi_ = guard_image(gen, DIAL_CTX, _CUR_COMP_FACT.get("comp"))
    if gi_[0]:
        return gi_
    if any(re.search(r"supplement|after (?:each )?(?:hemo)?dialysis|following (?:hemo)?dialysis|post[- ]?(?:hemo)?dialysis", w, re.I) for w in wins):
        return "NEEDS_REVIEW", "G-PHRASE:generic mentions post-dialysis/supplemental dosing"
    return None, None


# ----------------------------------------------------------------------------- pairing

def sim(a, b):
    a = re.sub(r"\s+", " ", (a or "").lower())
    b = re.sub(r"\s+", " ", (b or "").lower())
    return difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()


def ind_map(gen_inds, comp_inds):
    """Map generic indication labels onto comparator ones (token Jaccard >= 0.5 or containment)."""
    m = {}
    for g in gen_inds:
        gt = set(g.split())
        best, bs = None, 0.0
        for c in comp_inds:
            ct = set(c.split())
            if not gt or not ct:
                continue
            j = len(gt & ct) / len(gt | ct)
            if gt <= ct or ct <= gt:
                j = max(j, 0.6)
            if j > bs:
                best, bs = c, j
        if best is not None and bs >= 0.5:
            m[g] = best
    return m


def band_overlap(a, b):
    """True if two renal intervals intersect (endpoint inclusivity ignored)."""
    if a is None or b is None:
        return False
    lo = max(x for x in (a.lo, b.lo, -1e9) if x is not None)
    hi = min(x for x in (a.hi, b.hi, 1e9) if x is not None)
    return lo <= hi


FORM_WORDS = {"tablet": r"tablets?", "capsule": r"capsules?", "suspension": r"suspensions?",
              "solution": r"solutions?", "injection": r"inject|intravenous|vials?|infusion"}
_OFF_FORM_TARGET = {"forms": set()}


def off_form(f) -> bool:
    """Statement explicitly scoped to another dosage form of the same SPL family
    (e.g. Xarelto 'Oral Suspension Only' rows when auditing tablets)."""
    forms = _OFF_FORM_TARGET["forms"]
    if not forms:
        return False
    src = f.get("_src") or {}
    scope = " ".join([src.get("row_label") or "", " ".join((f.get("_headings") or [])[-1:])])
    hit = {k for k, rx in FORM_WORDS.items() if re.search(rx, scope, re.I)}
    if re.search(r"(?i)\bonly\b", scope) and hit and not (hit & forms):
        return True
    return bool(hit) and not (hit & forms) and bool(re.search(r"(?i)oral suspension|oral solution|for injection|intravenous", scope))


def _align(f, **kw):
    g = dict(f)
    g.update(kw)
    return g


def rdiff(g, c, ingredient):
    """rules.diff_facts on one aligned pair (same key)."""
    gg = _align(g, kind=c["kind"], indication=c.get("indication"), population=c.get("population"))
    cc = c
    if c["kind"] != "renal":
        gg["condition"] = c.get("condition")
    # frequency unknown on one side ("Every 12 h" unparsed, or none stated): compare per-dose
    # amounts as stated instead of reporting a per-dose/per-day basis difference
    pd = {None, "per_dose"}
    if gg.get("basis") in pd and c.get("basis") in pd and gg.get("basis") != c.get("basis"):
        gg = dict(gg, basis="per_dose", n_per_day=gg.get("n_per_day"))
        cc = dict(c, basis="per_dose")
        if not (gg.get("n_per_day") and cc.get("n_per_day")):
            gg["n_per_day"] = cc["n_per_day"] = None
    ds = R.diff_facts([gg], [cc], ingredient)
    gv = (R.to_canonical(gg.get("amount"), gg.get("unit"), ingredient)[0] if gg.get("unit") in R.MASS_TO_MG else None)
    cv = (R.to_canonical(cc.get("amount"), cc.get("unit"), ingredient)[0] if cc.get("unit") in R.MASS_TO_MG else None)
    gvals, cvals = gg.get("_values_mg") or [], cc.get("_values_mg") or []

    def _in(v, vals):
        return v is not None and any(abs(x - v) <= 0.05 * max(v, 1e-9) for x in vals)
    # comparator's action wording is also present in the generic statement (multi-band rows, merged
    # sentences): not an action difference
    act_rx = {"contraindicated": r"contraindicat", "not_recommended": r"not recommended|should not be used|do not use",
              "avoid": r"\bavoid|not recommended|contraindicat", "reduce_to": r"\breduc|\blower|\bdecreas|\badjust",
              "no_adjust": r"no (?:\w+ ){0,2}(?:adjust|reduc|modif)|not (?:necessary|required|needed)"}
    rx = act_rx.get(cc.get("action"))
    if rx and re.search(rx, gg.get("text") or "", re.I):
        ds = [d for d in ds if d["dtype"] not in ("D4f", "D5d")]
    # "every 12 to 8 hours" vs "every 8 to 12 hours": same interval range written differently
    rng = re.compile(r"(?i)every\s+(\d+)\s*(?:to|-|–)\s*(\d+)\s*h")
    mg_, mc_ = rng.search(gg.get("text") or ""), rng.search(cc.get("text") or "")
    if mg_ and mc_ and sorted(mg_.groups()) == sorted(mc_.groups()):
        ds = [d for d in ds if d["dtype"] != "D8"]
    # the other side's amount is written in this statement too (merged table cells, multi-regimen rows)
    if (cv is not None and val_in_text(cc.get("amount"), cc.get("unit"), gg.get("text"))) or \
            (gv is not None and val_in_text(gg.get("amount"), gg.get("unit"), cc.get("text"))):
        ds = [d for d in ds if d["dtype"] not in ("D3", "D4c", "D5c", "D6a", "D_NUM", "D1", "D2", "EXPR_SALT")]
    # one statement listing several doses (e.g. per indication): a dose stated on both sides is not a difference
    if _in(gv, cvals) or _in(cv, gvals):
        ds = [d for d in ds if d["dtype"] not in ("D3", "D4c", "D5c", "D6a", "D_NUM", "D1", "D2", "EXPR_SALT")]
    return ds


def val_in_text(v, unit, text):
    """True if the amount v (in `unit`) is written in text with a mass unit (3600 mg, 3,600 mg, 3.6 g)."""
    if v is None or not text or unit not in R.MASS_TO_MG:
        return False
    mg = v * R.MASS_TO_MG[unit]
    for q in X.parse_quantities(text):
        for x in (q.get("value_mg"), q.get("value_hi_mg")):
            if x is not None and abs(x - mg) <= 0.01 * mg:
                return True
    return False


def collapse_renal(fs):
    """One fact per (indication, metric, band, dialysis): strongest action, table amount first."""
    rank = {"contraindicated": 0, "not_recommended": 1, "avoid": 2, "reduce_to": 3, "no_adjust": 4, "not_studied": 5, "use_caution": 6, None: 7}
    by = {}
    for f in fs:
        r = f["condition"]["renal"]
        k = (f.get("indication"), r["metric"], r["lo"], r["hi"], r.get("dialysis"))
        cur = by.get(k)
        if cur is None or (rank.get(f.get("action"), 7), 0 if f.get("table") else 1, 0 if f.get("amount") is not None else 1) < \
                (rank.get(cur.get("action"), 7), 0 if cur.get("table") else 1, 0 if cur.get("amount") is not None else 1):
            by[k] = f
    return list(by.values())


def compare(gen: Extracted, comp: Extracted, ingredient):
    """Return list of findings: dict(diff=<rules diff>, gen_fact, comp_fact, guard=(status, reason)|None)."""
    out = []
    gA, cA = gen.adapted, comp.adapted
    _CUR_COMP_FACT["comp"] = comp
    imap = ind_map(gen.headings_ind, comp.headings_ind)

    def gi(f):
        i = f.get("indication") or "*"
        return imap.get(i, i)

    # ---------------- renal bands
    cR = collapse_renal([f for f in cA if f["kind"] == "renal" and A.is_firm(f) and not off_form(f)])
    gR_all = [f for f in gA if f["kind"] == "renal" and f.get("_mode") == "recommendation"]
    gR = collapse_renal([_align(f, indication=gi(f)) for f in gR_all])
    g_strong_cat = [f for f in gA if f["kind"] == "contraindication"]
    g_has_ped = any(f["kind"] == "pediatric" for f in gA)
    d4d_done = set()
    for c in cR:
        cb = R.Band.from_fact(c)
        if c.get("action") in (None, "no_adjust", "not_studied", "use_caution"):
            continue
        cind = c.get("indication") or "*"
        cpop = c.get("population")
        if cpop == "pediatric" and not g_has_ped:
            continue      # pediatric dosing absent altogether: reported once as D6_MISSING
        pool = [g for g in gR if g.get("population") == cpop and (cind == "*" or (g.get("indication") or "*") in (cind, "*"))]
        same_metric = [g for g in pool if R.Band.from_fact(g).metric == cb.metric]
        loose = [g for g in pool if R.Band.from_fact(g).metric in ("unspecified", "eGFR_unitless") or cb.metric in ("unspecified", "eGFR_unitless")]
        match = [g for g in same_metric if R.Band.from_fact(g).notation_equivalent(cb)]
        if not match:
            match = [_align(g, condition={"renal": dict(g["condition"]["renal"], metric=cb.metric)}) for g in loose
                     if R.Band.from_fact(_align(g, condition={"renal": dict(g["condition"]["renal"], metric=cb.metric)})).notation_equivalent(cb)]
        if match:
            best = sorted(match, key=lambda g: (0 if g.get("action") == c.get("action") else 1,
                                                0 if A.is_firm(g) else 1, -sim(g["text"], c["text"])))[0]
            if (c.get("action") in A.STRONG) != (best.get("action") in A.STRONG) and sim(best["text"], c["text"]) < 0.5:
                match = []    # a different statement about the same band: not the counterpart
        if match:
            if c.get("action") in A.STRONG and best.get("action") not in A.STRONG and \
                    any(g.get("action") in A.STRONG and band_overlap(R.Band.from_fact(g), cb) for g in pool):
                continue      # the restriction is stated for an overlapping band elsewhere
            if not A.is_firm(best):
                continue      # presence established; a weak statement cannot carry a numeric/action finding
            if cind != "*" and (best.get("indication") or "*") != cind:
                continue      # generic statement not scoped to the comparator's indication: presence only
            gg = _align(best, indication=cind)
            for d in rdiff(gg, c, ingredient):
                out.append(dict(diff=d, gen_fact=best, comp_fact=c, guard=None))
            continue
        other_metric = [g for g in pool if R.Band.from_fact(g).metric not in (cb.metric, "unspecified", "eGFR_unitless")
                        and cb.metric not in ("unspecified", "eGFR_unitless")]
        if other_metric and not same_metric:
            gm = sorted({R.Band.from_fact(g).metric for g in other_metric})
            if (cpop, cb.metric) in d4d_done:
                continue
            d4d_done.add((cpop, cb.metric))
            g = sorted(other_metric, key=lambda g: -sim(g["text"], c["text"]))[0]
            d = dict(dtype="D4d", key=R.fact_key(c), gen=[g], comp=[c], ratio=None, direction="neutral",
                     notes=f"renal metric {'/'.join(gm)} (generic) vs {cb.metric} (comparator)")
            out.append(dict(diff=d, gen_fact=g, comp_fact=c, guard=None, sig=("D4d", cb.metric)))
            continue
        # strong comparator band (e.g. CrCl < 30 contraindicated) vs generic categorical statement
        if c.get("action") in A.STRONG and (cb.hi is not None and cb.hi <= 30 and cb.lo is None):
            cat = [g for g in g_strong_cat if g.get("population") == cpop and
                   (set(g["condition"]["renal"].get("severity") or []) & {"severe"} or g["condition"]["renal"].get("esrd"))]
            if cat:
                d = dict(dtype="EXPR_CATEGORICAL", key=R.fact_key(c), gen=cat[:1], comp=[c], ratio=None, direction="neutral",
                         notes="comparator numeric band vs generic categorical (severe/ESRD) statement")
                out.append(dict(diff=d, gen_fact=cat[0], comp_fact=c, guard=None))
                continue
        d = R.diff_facts([], [c], ingredient)
        d = [x for x in d if x["dtype"] in ("D4a", "D4f", "CI_MISSING")] or [dict(dtype="D4a", key=R.fact_key(c), gen=None, comp=[c], ratio=None, direction="permissive", notes=f"renal band {cb} ({c.get('action')}) missing")]
        x = d[0]
        if c.get("action") in A.STRONG and "contraindicated" not in x["notes"]:
            x["notes"] += " contraindicated"
        out.append(dict(diff=x, gen_fact=None, comp_fact=c, guard=guard_band(gen, c)))

    # generic bands that start adjustment where the comparator has none (D4b)
    for g in gR:
        if not A.is_firm(g) or g.get("action") in (None, "no_adjust", "not_studied", "use_caution"):
            continue
        gb = R.Band.from_fact(g)
        same = [c for c in cR if R.Band.from_fact(c).metric == gb.metric and c.get("population") == g.get("population")]
        if not same or any(R.Band.from_fact(c).notation_equivalent(gb) for c in same):
            continue
        d = dict(dtype="D4b", key=R.fact_key(g), gen=[g], comp=same, ratio=None, direction=R._band_direction(g, same),
                 notes=f"band {gb} not in comparator bands")
        cbest = sorted(same, key=lambda c: -sim(g["text"], c["text"]))[0]
        wins = windows(comp.text, RENAL_CTX)
        guard = None
        if band_text_present(wins, gb.lo, gb.hi):
            guard = ("NEEDS_REVIEW", f"G-NUM:band {gb.lo}/{gb.hi} is written in comparator renal text (extractor gap)")
        out.append(dict(diff=d, gen_fact=g, comp_fact=cbest, guard=guard))

    # ---------------- categorical renal restrictions
    cC = [f for f in cA if f["kind"] == "contraindication" and A.is_firm(f)]
    g_any_strong = [f for f in gA if (f["kind"] == "contraindication") or (f["kind"] == "renal" and f.get("action") in A.STRONG)]
    if cC and not g_any_strong:
        c = cC[0]
        d = R.diff_facts([], [c], ingredient)[0]
        out.append(dict(diff=d, gen_fact=None, comp_fact=c, guard=guard_contra(gen, c)))

    # ---------------- hepatic
    eq = {"A": "mild", "B": "moderate", "C": "severe"}
    inv = {v: k for k, v in eq.items()}
    cH = [f for f in cA if f["kind"] == "hepatic" and A.is_firm(f) and not off_form(f) and f.get("action") in A.STRONG | {"reduce_to"}]
    gH = [f for f in gA if f["kind"] == "hepatic" and f.get("_mode") == "recommendation"]
    seen_h = set()
    for c in cH:
        cc = c["condition"]["hepatic"]["class"]
        if c.get("population") == "pediatric" and not g_has_ped:
            continue
        if (cc, c.get("action")) in seen_h:
            continue
        seen_h.add((cc, c.get("action")))
        cands = [g for g in gH if g["condition"]["hepatic"]["class"] in (cc, eq.get(cc), inv.get(cc))]
        if not cands and cc == "any":
            cands = gH
        if not cands and cc != "any":
            cands = [g for g in gH if g["condition"]["hepatic"]["class"] == "any"]
        if cands:
            best = sorted(cands, key=lambda g: (0 if g.get("action") == c.get("action") else 1, -sim(g["text"], c["text"])))[0]
            if any(g.get("action") == c.get("action") for g in cands):
                if c.get("amount") is not None and best.get("amount") is not None and A.is_firm(best):
                    for d in rdiff(_align(best, condition=c["condition"]), c, ingredient):
                        if d["dtype"] not in ("D5d",):
                            out.append(dict(diff=d, gen_fact=best, comp_fact=c, guard=None))
                continue
            if A.is_firm(best) and sim(best["text"], c["text"]) >= 0.5:
                for d in rdiff(_align(best, condition=c["condition"]), c, ingredient):
                    out.append(dict(diff=d, gen_fact=best, comp_fact=c, guard=None))
                continue
        d = R.diff_facts([], [c], ingredient)
        if d:
            out.append(dict(diff=d[0], gen_fact=None, comp_fact=c, guard=guard_hepatic(gen, c)))

    # ---------------- maximum doses
    def mgroup(f):
        cond = f.get("condition") or {}
        return (f.get("population"), A.basis_family(f.get("basis")), "renal" if cond.get("renal") else "", "hep" if cond.get("hepatic") else "")

    cM = [f for f in cA if f["kind"] == "max_daily" and A.is_firm(f) and f.get("amount") is not None and not off_form(f)]
    gM = [f for f in gA if f["kind"] == "max_daily" and f.get("amount") is not None]

    def same_val(g, c):
        ds = rdiff(g, c, ingredient)
        return all(d["dtype"].startswith("EXPR") for d in ds)

    done_pairs = set()
    for c in cM:
        if c.get("population") == "pediatric" and not g_has_ped:
            continue
        grp = mgroup(c)
        G = [g for g in gM if mgroup(g) == grp]
        if any(same_val(g, c) for g in G):
            continue
        cands = [g for g in G if A.is_firm(g) and sim(g["text"], c["text"]) >= 0.5 and
                 (gi(g) == (c.get("indication") or "*") or "*" in (gi(g), c.get("indication") or "*"))]
        if cands:
            g = max(cands, key=lambda g: sim(g["text"], c["text"]))
            # the comparator's value may still be stated elsewhere in the generic, next to a max trigger
            if max_value_stated(gen, c):
                continue
            for d in rdiff(g, c, ingredient):
                done_pairs.add((id(g), id(c)))
                out.append(dict(diff=d, gen_fact=g, comp_fact=c, guard=None))
            continue
        d = R.diff_facts([], [_align(c, indication="*", population=c.get("population"))], ingredient)
        d = [x for x in d if x["dtype"] == "D3c"]
        if d:
            out.append(dict(diff=d[0], gen_fact=None, comp_fact=c, guard=guard_max(gen, c, ingredient)))
    for g in gM:
        if not A.is_firm(g):
            continue
        grp = mgroup(g)
        C = [c for c in cM if mgroup(c) == grp]
        if not C or any(same_val(g, c) for c in C):
            continue
        cands = [c for c in C if sim(g["text"], c["text"]) >= 0.5]
        if not cands:
            continue
        c = max(cands, key=lambda c: sim(g["text"], c["text"]))
        if (id(g), id(c)) in done_pairs:
            continue
        # comparator states the generic's value elsewhere -> not a difference
        gv, _ = R.to_canonical(g.get("amount"), g.get("unit"), ingredient)
        if gv is not None and any(abs(x - gv) <= 0.01 * gv for x in comp.qty_mg):
            continue
        for d in rdiff(g, c, ingredient):
            out.append(dict(diff=d, gen_fact=g, comp_fact=c, guard=None))

    # ---------------- pediatric
    cP = [f for f in cA if f["kind"] == "pediatric" and A.is_firm(f) and not off_form(f)]
    gP = [f for f in gA if f["kind"] == "pediatric"]
    if cP and not gP:
        c = cP[0]
        d = R.diff_facts([], [c], ingredient)
        if d:
            out.append(dict(diff=d[0], gen_fact=None, comp_fact=c, guard=guard_ped(gen, c)))
    elif cP and gP:
        for c in cP:
            ca = (c.get("condition") or {}).get("age")
            if not ca:
                continue
            G = []
            for g in gP:
                ga = (g.get("condition") or {}).get("age")
                if not ga or A.basis_family(g.get("basis")) != A.basis_family(c.get("basis")):
                    continue
                gw, cw = (g.get("condition") or {}).get("weight"), (c.get("condition") or {}).get("weight")
                if ga.get("lo") == ca.get("lo") and ga.get("hi") == ca.get("hi") and \
                        ((gw or {}).get("lo"), (gw or {}).get("hi")) == ((cw or {}).get("lo"), (cw or {}).get("hi")):
                    G.append(g)
            if not G or any(not rdiff(g, c, ingredient) for g in G):
                continue
            g = max(G, key=lambda g: sim(g["text"], c["text"]))
            if not A.is_firm(g) or sim(g["text"], c["text"]) < 0.5:
                continue
            # the comparator's pediatric amount is written in the generic too (age-band attribution of
            # headings is fragile, e.g. Keppra '6 Months to < 4 Years' vs '1 Month to < 6 Months')
            if c.get("basis") in ("per_kg", "per_kg_day") and c.get("amount") is not None and \
                    re.search(rf"(?<![\d.]){c['amount']:g}\s*mg\s*/\s*kg", gen.text):
                continue
            if c.get("basis") not in ("per_kg", "per_kg_day") and val_in_text(c.get("amount"), c.get("unit"), gen.text):
                continue
            for d in rdiff(g, c, ingredient):
                if d["dtype"] in ("D8",):
                    continue
                out.append(dict(diff=d, gen_fact=g, comp_fact=c, guard=None))

    # ---------------- dialysis supplemental dose
    cD = [f for f in cA if f.get("_dialysis") and A.is_firm(f) and f.get("_supplemental")]
    gD = [f for f in gA if f.get("_dialysis") and f.get("_supplemental")]
    if cD and not gD:
        c = cD[0]
        d = R.diff_facts([], [c], ingredient)
        if d:
            out.append(dict(diff=d[0], gen_fact=None, comp_fact=c, guard=guard_dial(gen, c)))
    return out


MAXTRIG = re.compile(r"(?i)maxim(?:um|al)|not (?:to )?exceed|should not exceed|do not exceed|no more than|up to")


def max_value_stated(gen: "Extracted", c):
    """Comparator maximum written (number+unit) within a sentence of the generic that has a max trigger."""
    for m in MAXTRIG.finditer(gen.text):
        seg = gen.text[max(0, m.start() - 40):m.end() + 120]
        if val_in_text(c.get("amount"), c.get("unit"), seg):
            return True
        if c.get("unit") not in R.MASS_TO_MG and c.get("amount") is not None and \
                re.search(rf"(?<![\d.]){c['amount']:g}\s*{re.escape(c.get('unit') or '')}", seg):
            return True
    return False


def indications_mentioned(gen: "Extracted", inds):
    """Comparator indication labels whose tokens all occur in one line of the generic's dosing text
    (old-format labels have no per-indication headings; section 1 is not ingested)."""
    out = set()
    lines = [ln.lower() for ln in gen.text.split("\n") if ln.strip()]
    for ind in inds:
        if not ind or ind in ("*", "dialysis"):
            continue
        toks = ind.split()
        stems = [t[:5] for t in toks]
        if any(all(st in ln for st in stems) for ln in lines):
            out.add(ind)
    return out


def n_findings(fs):
    return sum(1 for f in fs if not f["diff"]["dtype"].startswith("EXPR") and not f.get("guard"))


def finding_sig(f):
    c = f["comp_fact"] or {}
    return (f["diff"]["dtype"], c.get("kind"), (c.get("text") or "")[:120], f.get("sig"))


# ----------------------------------------------------------------------------- main

def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--labels", default="/tmp/label-run/labels.jsonl.gz")
    ap.add_argument("--out", default="/tmp/label-run/out")
    ap.add_argument("--asof", default="2026-12-07")
    ap.add_argument("--targets", default="", help="comma list of target ids (default all)")
    a = ap.parse_args(argv)
    os.makedirs(a.out, exist_ok=True)
    targets = load_targets()
    if a.targets:
        keep = set(a.targets.split(","))
        targets = [t for t in targets if t["target_id"] in keep]
    by_key = {t["label_key"]: t for t in targets}
    labels = defaultdict(list)
    with gzip.open(a.labels, "rt") as fh:
        for line in fh:
            r = json.loads(line)
            for k in r.get("targets") or []:
                if k in by_key:
                    labels[k].append(r)

    rows = []
    cache: dict[str, Extracted] = {}
    stats = defaultdict(Counter)

    def ext(rec, words):
        k = rec.get("content_sha1") or rec["setid"]
        if k not in cache:
            cache[k] = Extracted(rec, words)
        return cache[k]

    for t in targets:
        tid, tkey = t["target_id"], t["label_key"]
        recs = labels.get(tkey, [])
        stats[tid]["_name"] = tkey
        ingredient = t["ob_ingredient"].upper()
        words = set(re.findall(r"[a-z]+", (t["ob_ingredient"] + " " + t["rld_trade_name"] + " " + tkey.split("|")[0]).lower()))
        words |= {"hydrochloride", "sodium", "potassium", "phosphate", "sulfate", "mesylate", "etexilate", "carbonate"}
        ctxs = {r["setid"]: label_ctx(r, tkey, t) for r in recs}
        df = t["ob_df_route"].upper()
        _OFF_FORM_TARGET["forms"] = {k for k, w in (("tablet", "TABLET"), ("capsule", "CAPSULE"), ("suspension", "SUSPENSION"),
                                                    ("injection", "INJECT"), ("solution", "SOLUTION"), ("injection", "INTRAVENOUS"))
                                     if w in df}
        rec_by = {r["setid"]: r for r in recs}

        # ---- comparator (C1-C4)
        # an SPL can carry several applications (e.g. Neurontin capsule+tablet NDAs): present it to
        # rules.choose_comparator under the comparator application if it carries it
        lab_for_rules = [dict(ctxs[s], appl=(t["comparator_appl"] if t["comparator_appl"] in
                                             [appl_short(x["id"]) for x in rec_by[s]["applications"]] else ctxs[s]["appl"]))
                         for s in ctxs]
        _mode, chosen, note = R.choose_comparator(dict(t, comparator_rule=("RLD_MARKETED" if t["comparator_rule"] == "MULTI_RLD_PARTITION" else t["comparator_rule"])),
                                                  lab_for_rules, a.asof)
        comp_sid = t["comparator_spl_setid"] if t["comparator_spl_setid"] in rec_by else (chosen or {}).get("set_id")
        if t["comparator_rule"] == "NO_RLD_USE_RS":
            mode = "C3"
        elif t["comparator_rule"] == "MULTI_RLD_PARTITION":
            mode = "C4"
        elif t["comparator_rule"] == "RLD_DISCN_USE_RS":
            mode = "C2"
        else:
            mode = "C1"
        if chosen and chosen["set_id"] != comp_sid:
            stats[tid]["comparator_choice_differs_from_rules"] += 1
        candidates = []      # C4: candidate RLD labels
        secondary = None     # C2: discontinued RLD's last label
        if mode == "C4":
            for appl in [x for x in t["rld_appl"].split(";") if x] + [t["comparator_appl"]]:
                cs = [r for r in recs if appl in [appl_short(x["id"]) for x in r["applications"]] and not ctxs[r["setid"]]["is_repackager"]]
                if cs:
                    best = max(cs, key=lambda r: (ctxs[r["setid"]]["published"] or "", r.get("version") or 0))
                    if best["setid"] not in [c["setid"] for c in candidates]:
                        candidates.append(best)
        if mode == "C2":
            for appl in [x for x in t["rld_appl"].split(";") if x]:
                cs = [r for r in recs if appl in [appl_short(x["id"]) for x in r["applications"]] and not ctxs[r["setid"]]["is_repackager"]]
                if cs:
                    secondary = max(cs, key=lambda r: (ctxs[r["setid"]]["published"] or "", r.get("version") or 0))
        comp_rec = rec_by.get(comp_sid)
        if comp_rec is None:
            print(f"{tid}: comparator label not found; skipped", file=sys.stderr)
            continue
        comp_ctx = dict(ctxs[comp_sid], appl=t["comparator_appl"])
        comp_ext = ext(comp_rec, words)

        # ---- generic units: distinct texts
        units = defaultdict(list)
        for r in recs:
            units[r["dedup_key"]].append(r)
        orig_keys_by_app = defaultdict(set)
        for k, rs in units.items():
            if any(not ctxs[r["setid"]]["is_repackager"] for r in rs):
                orig_keys_by_app[ctxs[rs[0]["setid"]]["appl"]].add(k)
        repack_by_app = Counter(ctxs[r["setid"]]["appl"] for r in recs if ctxs[r["setid"]]["is_repackager"])

        unit_findings = {}
        orig_rows_by_sig = defaultdict(list)
        # originals first, so repackager-only texts can be folded into their source's findings (R2)
        for k, rs in sorted(units.items(), key=lambda kv: (0 if any(not ctxs[r["setid"]]["is_repackager"] for r in kv[1]) else 1, kv[0])):
            origs = [r for r in rs if not ctxs[r["setid"]]["is_repackager"]]
            reps = [r for r in rs if ctxs[r["setid"]]["is_repackager"]]
            rep_rec = max(origs or reps, key=lambda r: (ctxs[r["setid"]]["published"] or "", r.get("version") or 0))
            if rep_rec["setid"] in {comp_sid} | ({c["setid"] for c in candidates}) or (secondary and rep_rec["setid"] == secondary["setid"]):
                continue
            g = ctxs[rep_rec["setid"]]
            if comp_rec.get("content_sha1") == rep_rec.get("content_sha1") and g["appl"] == comp_ctx["appl"]:
                continue   # comparator's own text (e.g. its other setids)
            unit_type = "original" if origs else ("repackager_only" if orig_keys_by_app.get(g["appl"]) else "repackager_no_original_in_universe")
            stats[tid]["units"] += 1
            stats[tid]["unit_" + unit_type] += 1
            base = dict(target=tid, target_name=tkey, comparator_mode=mode, comparator_status=t["comparator_spl_status"],
                        generic_setid=g["set_id"], generic_version=g["version"], generic_published=g["published"],
                        generic_labeler=g["labeler"], generic_application=g["appl_full"], generic_role=g["role"],
                        unit_type=unit_type, n_original_labels_same_text=len(origs), n_repackager_labels_same_text=len(reps),
                        n_repackager_labels_same_appl=repack_by_app.get(g["appl"], 0))
            # NOT_COMPARABLE strata (R1) -- one row per unit, no fact diff
            nc = None
            nda_same_reference = False
            if g["appl_type"] == "VETERINARY":
                nc = "NC_VETERINARY"
            elif g["appl_type"] == "NO_APPLICATION":
                nc = "NC_NO_APPLICATION_IN_SPL"
            else:
                cctx = comp_ctx if mode != "C4" else dict(comp_ctx, appl=g["appl"] if g["appl"] in t["rld_appl"] else comp_ctx["appl"])
                nc = R.comparability(g, cctx)
                nda_same_reference = False
                if nc == "NC_505B2" and (g["appl"] in t["rld_appl"].split(";") + [t["comparator_appl"]] or "AUTHORIZED" in g["role"].upper()):
                    # the RLD's own (other/stale) SPLs, or an NDA authorized generic: same reference product
                    nc, nda_same_reference = None, True
                # SPL moiety naming varies ("AMOXICILLIN" vs "AMOXICILLIN ANHYDROUS", "OSELTAMIVIR ACID" vs
                # "OSELTAMIVIR CARBOXYLATE", legacy SPLs with no moiety): only a different NUMBER of
                # active ingredients is a real combination difference
                if nc == "NC_COMBO" and (not g["active_set"] or not comp_ctx["active_set"] or
                                         len(g["active_set"]) == len(comp_ctx["active_set"])):
                    nc = None
            if nc:
                stats[tid]["not_comparable"] += 1
                rows.append(dict(base, comparator_setid=comp_sid, comparator_version=comp_rec.get("version"),
                                 comparator_labeler=comp_ctx["labeler"], fact_kind="*", dtype="R1",
                                 classification="NOT_COMPARABLE", reason=nc, severity="S0", content_severity="S0",
                                 rule_ids=f"R1;{nc}", generic_statement="", comparator_statement="", notes=""))
                continue
            gen_ext = ext(rep_rec, words)
            if not gen_ext.text.strip():
                stats[tid]["no_dosing_text"] += 1
                continue
            # choose comparator for C4
            c_rec, c_ext, c_ctx, cmode = comp_rec, comp_ext, comp_ctx, mode
            if mode == "C4" and len(candidates) > 1:
                scored = []
                for cr in candidates:
                    ce = ext(cr, words)
                    scored.append((n_findings(compare(gen_ext, ce, ingredient)), cr["setid"] != comp_sid, cr, ce))
                scored.sort(key=lambda x: (x[0], x[1]))
                _, _, c_rec, c_ext = scored[0]
                c_ctx = dict(ctxs[c_rec["setid"]])
                cmode = "C4_BEST_MATCH"
            fs = compare(gen_ext, c_ext, ingredient)
            sec_fs = None
            if secondary is not None:
                sec_fs = compare(gen_ext, ext(secondary, words), ingredient)
            unit_findings[k] = (fs, g, unit_type)
            gen_rules_ctx = dict(g, indications=sorted(gen_ext.headings_ind | set(ind_map(gen_ext.headings_ind, c_ext.headings_ind).values())
                                                       | indications_mentioned(gen_ext, c_ext.headings_ind | {(x.get("indication") or "*") for x in c_ext.adapted})),
                                 pediatric_safety_present=gen_ext.ped_use,
                                 has_pediatric_exclusivity_statement=bool(re.search(r"(?i)marketing exclusivity", gen_ext.text)))
            if mode == "C4":
                gen_rules_ctx["appl_type"] = "ANDA" if g["appl_type"] == "NDA" and g["appl"] == c_ctx["appl"] else g["appl_type"]
            if nda_same_reference:
                gen_rules_ctx["appl_type"] = "ANDA"     # R1 already decided: compare as a copy of the reference
            # R1 was decided at unit level above (with the moiety-naming tolerance); keep rules.classify's
            # re-check from overturning it on naming differences
            gen_rules_ctx["active_set"] = c_ctx.get("active_set")
            if unit_type == "repackager_only":
                # R2: does the source application's own (original) text share this finding?
                src_sigs = set()
                for ok in orig_keys_by_app.get(g["appl"], ()):
                    if ok in unit_findings:
                        src_sigs |= {finding_sig(f) for f in unit_findings[ok][0]}
                    else:
                        o_rec = next(r for r in units[ok] if not ctxs[r["setid"]]["is_repackager"])
                        src_sigs |= {finding_sig(f) for f in compare(ext(o_rec, words), c_ext, ingredient)}
            for f in fs:
                d = f["diff"]
                gf, cf = f["gen_fact"], f["comp_fact"]
                if unit_type == "repackager_only" and finding_sig(f) in src_sigs:
                    # same finding as the source application's own text: counted there, not repeated
                    for row in orig_rows_by_sig.get((g["appl"], finding_sig(f)), []):
                        row["n_repackager_labels_other_text_same_finding"] += len(reps)
                    stats[tid]["folded_repackager_findings"] += 1
                    continue
                gctx = dict(gen_rules_ctx)
                if unit_type == "repackager_only":
                    gctx["source_matches_comparator"] = finding_sig(f) not in src_sigs
                matches_sec = False
                if sec_fs is not None:
                    matches_sec = not any(x["diff"]["dtype"] == d["dtype"] and (x["comp_fact"] or {}).get("kind") == (cf or {}).get("kind") for x in sec_fs)
                if d["dtype"].startswith("EXPR"):
                    res = {"status": "EXPRESSION_ONLY", "reason": "R3_" + d["dtype"], "severity": 0, "lag": None}
                else:
                    res = R.classify(d, gctx, dict(c_ctx, appl=c_ctx["appl"]), t, grounds=t["grounds"], asof=a.asof,
                                     therapeutic_class=THERAPEUTIC_CLASS.get(tid), consensus_mode=(mode == "C3"),
                                     matches_secondary_comparator=matches_sec)
                status, reason, sev = res["status"], res["reason"], res["severity"]
                content_sev = sev
                if status == "SUSPECT" and gf is None and (d["dtype"] == "D6_MISSING" or (cf or {}).get("population") == "pediatric") \
                        and gen_rules_ctx.get("has_pediatric_exclusivity_statement"):
                    status, reason, sev = ("CARVE_OUT", "CARVE_OUT_EXPIRED:generic cites pediatric marketing exclusivity (505A(o) "
                                           "statement) but no live PED/NPP ground in ob_carveout_grounds.json; re-check OB", 4)
                notes = d.get("notes") or ""
                if gf is None and status in ("SUSPECT", "LAG", "REPACKAGER_LAG") and not (f.get("guard") and f["guard"][0]) and \
                        (cf or {}).get("population") == "adult" and not re.search(r"(?i)\badults?\b", gen_ext.text):
                    f["guard"] = ("NEEDS_REVIEW", "G-SCOPE:generic dosing text never mentions adults (product/indication scope "
                                  "differs, e.g. pediatric-only strength)")
                if gf is None and status in ("SUSPECT", "LAG", "REPACKAGER_LAG") and not gen_ext.plr and c_ext.plr and not (f.get("guard") and f["guard"][0]):
                    f["guard"] = ("NEEDS_REVIEW", "G-FORMAT:non-PLR generic vs PLR comparator; restriction may sit in "
                                  "CONTRAINDICATIONS/WARNINGS/PRECAUTIONS (not ingested); likely RLD-lag candidate")
                if f.get("guard") and f["guard"][0] and status in ("SUSPECT", "LAG", "REPACKAGER_LAG"):
                    status, reason = f["guard"][0], f["guard"][1]
                    sev = 4
                # low-confidence comparator or generic fact never yields S1/S2 on its own
                if status == "SUSPECT" and gf is not None and not A.is_firm(gf):
                    status, reason, sev = "NEEDS_REVIEW", "LOWCONF:generic fact low confidence", 4
                rule_ids = ";".join(x for x in [cmode, d["dtype"], reason.split(":")[0] if reason else "", SEV[content_sev]] if x)
                if not gen_ext.plr and status == "SUSPECT":
                    notes += " | generic label is non-PLR (old format): RLD-lag likely, history not checked"
                row = dict(
                    base, comparator_setid=c_rec["setid"], comparator_version=c_rec.get("version"), comparator_labeler=c_ctx["labeler"],
                    fact_kind=(cf or gf or {}).get("kind"), dtype=d["dtype"], direction=d.get("direction"),
                    ratio=(f"{d['ratio']:.4g}" if d.get("ratio") else ""),
                    generic_statement=(gf or {}).get("text") or "", generic_section=(gf or {}).get("section") or "",
                    comparator_statement=(cf or {}).get("text") or "", comparator_section=(cf or {}).get("section") or "",
                    classification=status, reason=reason, severity=SEV[sev], content_severity=SEV[content_sev],
                    rule_ids=rule_ids, notes=notes, n_repackager_labels_other_text_same_finding=0)
                rows.append(row)
                if unit_type == "original":
                    orig_rows_by_sig[(g["appl"], finding_sig(f))].append(row)
                stats[tid][f"{status}:{SEV[sev]}"] += 1

    cols = ["target", "target_name", "generic_setid", "generic_version", "generic_published", "generic_labeler",
            "generic_application", "generic_role", "unit_type", "comparator_mode", "comparator_status", "comparator_setid",
            "comparator_version", "comparator_labeler", "fact_kind", "dtype", "direction", "ratio", "generic_statement",
            "comparator_statement", "classification", "reason", "severity", "content_severity", "rule_ids",
            "n_repackager_labels_same_text", "n_repackager_labels_other_text_same_finding", "n_original_labels_same_text",
            "n_repackager_labels_same_appl",
            "generic_section", "comparator_section", "notes"]
    path = os.path.join(a.out, "discrepancies.csv")
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for r in sorted(rows, key=lambda r: (r["target"], r.get("severity", ""), r["generic_labeler"] or "")):
            w.writerow(r)
    summarize(rows, stats, os.path.join(a.out, "summary.txt"))
    print(f"wrote {path} ({len(rows)} rows)")


def summarize(rows, stats, path):
    lines = []
    tot = Counter((r["classification"], r["severity"]) for r in rows)
    lines.append("== totals by classification x severity ==")
    for (c, s), n in sorted(tot.items()):
        lines.append(f"  {c:18s} {s}  {n}")
    lines.append("")
    lines.append("== per target: units compared / NOT_COMPARABLE / SUSPECT by severity / NEEDS_REVIEW / other ==")
    by_t = defaultdict(Counter)
    for r in rows:
        k = r["classification"] + ("_" + r["severity"] if r["classification"] == "SUSPECT" else "")
        by_t[r["target"] + " " + r["target_name"]][k] += 1
    names = {r["target"]: r["target_name"] for r in rows}
    for tid in sorted(set(stats) | set(names)):
        c = by_t.get(tid + " " + names.get(tid, ""), Counter())
        st = stats[tid]
        lines.append(f"  {tid} {stats[tid].get('_name', names.get(tid, '')):42s} units={st['units']:3d} "
                     f"(orig {st['unit_original']}, repack-only {st['unit_repackager_only'] + st['unit_repackager_no_original_in_universe']}, "
                     f"folded repack findings {st['folded_repackager_findings']}) " +
                     (" ".join(f"{k}={v}" for k, v in sorted(c.items())) or "no rows"))
    txt = "\n".join(lines)
    print(txt)
    open(path, "w").write(txt + "\n")


if __name__ == "__main__":
    main()
