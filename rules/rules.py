#!/usr/bin/env python3
"""Comparison and classification rules for the cross-manufacturer dosing audit.

Normative description: rules/RULES.md (rule ids R*, C*, L*, S* below refer to it).
Stdlib only. Pure functions: the extraction pipeline supplies "facts" (one dict per
atomic dosing statement, schema below); this module decides comparator, normalises,
diffs, applies the legitimacy carve-outs, the RLD-lag rule, and grades severity.

Fact schema (minimal subset of scout/method.md 3.2; extra keys are ignored):
  {
    "kind": "max_daily" | "dose" | "renal" | "hepatic" | "pediatric" | "contraindication"
            | "frequency" | "statement",
    "indication": str|None,      # normalised indication label ("gout flare", "AF", ...) or None = all
    "population": str|None,      # "adult" | "pediatric" | "elderly" | "neonate" | None
    "condition": {               # optional
        "renal": {"metric": "CLcr"|"eGFR_abs"|"eGFR_indexed"|"unspecified",
                  "lo": float|None, "lo_incl": bool, "hi": float|None, "hi_incl": bool,
                  "dialysis": "HD"|"PD"|"CRRT"|None},
        "hepatic": {"system": "ChildPugh"|"NCI"|"qualitative", "class": "A"|"B"|"C"|"mild"|"moderate"|"severe"},
        "age": {"lo": float|None, "hi": float|None, "unit": "y"|"mo"|"d"},
        "weight": {"lo": float|None, "hi": float|None}},
    "amount": float|None, "unit": "mg"|"mcg"|"g"|"ng"|"mEq"|"mmol"|"units"|"IU"|"mL"|None,
    "basis": "per_dose"|"per_day"|"per_kg"|"per_kg_day"|"per_m2"|"per_week"|None,
    "moiety": "base"|"salt"|None,
    "interval_h": float|None, "n_per_day": float|None,
    "action": "no_adjust"|"reduce_to"|"reduce_by_pct"|"extend_interval"|"avoid"|
              "contraindicated"|"not_recommended"|"not_studied"|"use_caution"|None,
    "section": "2.x"|"4"|"8.6"|..., "text": verbatim span, "table": bool
  }

Label context dict ("label") used by the classifier:
  {"set_id", "version", "published": "YYYY-MM-DD", "appl": "A090564"/"N020357",
   "appl_type": "ANDA"|"NDA"|"BLA"|"OTC_MONOGRAPH"|"UNAPPROVED", "rx_otc": "RX"|"OTC",
   "ob_df_route": "TABLET;ORAL", "strengths": ["500MG", ...], "active_set": ["METFORMIN"],
   "is_repackager": bool, "source_appl": appl of the original ANDA/NDA for repackagers,
   "indications": [normalised indication labels present in section 1],
   "has_pediatric_exclusivity_statement": bool,  # 505A(o) style "not labeled for pediatric use ... marketing exclusivity"
   "pediatric_safety_present": bool,             # pediatric warnings/contraindications retained
   "marketed": bool, "rld_reference": "N020357" (from Drugs@FDA / approval letter if known)}

Run `python3 rules.py --selftest` for the built-in synthetic checks (incl. seeded
mg->mcg and 10x mutations, carve-out, lag and consensus cases).
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import math
from collections import Counter

# ----------------------------------------------------------------------------- constants
SEVERITY_NAMES = {0: "S0_LEGITIMATE", 1: "S1_CRITICAL", 2: "S2_HIGH", 3: "S3_MODERATE", 4: "S4_LOW"}

# R-UNIT: mass units to mg. Other dimensions are kept apart and never cross-converted
# without an explicit product factor (EQUIV below).
MASS_TO_MG = {"g": 1000.0, "mg": 1.0, "mcg": 1e-3, "µg": 1e-3, "ug": 1e-3, "ng": 1e-6}
DIMENSIONS = {"mg": "mass", "g": "mass", "mcg": "mass", "µg": "mass", "ug": "mass", "ng": "mass",
              "mEq": "mEq", "mmol": "mmol", "units": "units", "IU": "units", "mL": "volume"}

# R-SALT: salt -> active-moiety mass factor (moiety MW / salt MW; hydrates as marketed).
# Approximate (3 significant figures) from standard MWs; used ONLY to recognise
# salt-vs-base EXPRESSION differences (|ratio - factor| <= SALT_TOL), never to rewrite doses.
SALT_FACTOR = {
    "METFORMIN HYDROCHLORIDE": 0.780, "VALACYCLOVIR HYDROCHLORIDE": 0.899,
    "CIPROFLOXACIN HYDROCHLORIDE": 0.859, "TRAMADOL HYDROCHLORIDE": 0.878,
    "OXYCODONE HYDROCHLORIDE": 0.896, "HYDROMORPHONE HYDROCHLORIDE": 0.887,
    "METHADONE HYDROCHLORIDE": 0.895, "MORPHINE SULFATE": 0.752,  # pentahydrate
    "PHENYTOIN SODIUM": 0.920, "WARFARIN SODIUM": 0.933, "ONDANSETRON HYDROCHLORIDE": 0.802,
    "SITAGLIPTIN PHOSPHATE": 0.778, "OSELTAMIVIR PHOSPHATE": 0.761,
    "DABIGATRAN ETEXILATE MESYLATE": 0.867, "METHOTREXATE SODIUM": 0.912,
    "SOTALOL HYDROCHLORIDE": 0.882, "CEFEPIME HYDROCHLORIDE": 0.857,
    "VANCOMYCIN HYDROCHLORIDE": 0.976, "FAMOTIDINE": 1.0,
}
SALT_TOL = 0.03

# R-EQUIV: label-stated cross-dimension equivalences (product-specific).
EQUIV = {
    ("LITHIUM CARBONATE", "mg", "mEq"): 8.12 / 300.0,   # 300 mg lithium carbonate = 8.12 mEq Li+
    ("ENOXAPARIN SODIUM", "mg", "units"): 100.0,         # 1 mg = 100 IU anti-Factor Xa
}

NUMERIC_TOL = 0.05          # R-TOL: relative difference treated as rounding (e.g. 0.6 vs 0.625)
UNIT_ERROR_RATIOS = (10.0, 100.0, 1000.0, 1e6)
RATIO_TOL = 0.02            # how close to 10^n a ratio must be to be called a unit/decimal error

LAG_GRACE_DAYS = 90         # L2: audit convention, NOT a regulatory deadline (FDA 2024 guidance: "earliest time possible")
LAG_LONG_DAYS = 365         # L3: stale beyond 1 year -> flagged long_lag
UNDERDOSE_CRITICAL = ("anti-infective", "antiepileptic", "anticoagulant", "immunosuppressant")

# ----------------------------------------------------------------------------- normalisation

def to_canonical(amount, unit, ingredient=None, target_dim=None):
    """R-UNIT. Return (value, dimension). Mass -> mg. Other dimensions unchanged unless
    an explicit EQUIV exists and target_dim is requested."""
    if amount is None or unit is None:
        return None, None
    dim = DIMENSIONS.get(unit)
    if dim == "mass":
        v = amount * MASS_TO_MG[unit]
        if target_dim and target_dim != "mass" and ingredient:
            for (ing, u1, u2), f in EQUIV.items():
                if ing == ingredient and u1 == "mg" and DIMENSIONS.get(u2) == target_dim:
                    return v * f, target_dim
        return v, "mass"
    if dim and target_dim == "mass" and ingredient:
        for (ing, u1, u2), f in EQUIV.items():
            if ing == ingredient and DIMENSIONS.get(u2) == dim:
                return amount / f, "mass"
    return amount, dim


def daily_amount(fact):
    """R-DAILY: explicit per-day value if given, else per-dose x n/day (derived, flagged)."""
    a = fact.get("amount")
    if a is None:
        return None, False
    b = fact.get("basis")
    if b in ("per_day", "per_kg_day"):
        return a, False
    n = fact.get("n_per_day") or (24.0 / fact["interval_h"] if fact.get("interval_h") else None)
    if b in ("per_dose", "per_kg") and n:
        return a * n, True
    if b == "per_week":
        return a / 7.0, True
    return None, False


def unit_error_ratio(r):
    """R-10N: True if r (or 1/r) is within RATIO_TOL of 10, 100, 1000 or 1e6."""
    if r is None or r <= 0:
        return None
    for k in UNIT_ERROR_RATIOS:
        if abs(r / k - 1) <= RATIO_TOL:
            return k
        if abs((1 / r) / k - 1) <= RATIO_TOL:
            return -k
    return None


def is_salt_expression(r, ingredient):
    f = SALT_FACTOR.get((ingredient or "").upper())
    if not f or f == 1.0 or r is None:
        return False
    return abs(r - f) <= SALT_TOL or abs(r - 1 / f) <= SALT_TOL * (1 / f)


# ----------------------------------------------------------------------------- renal intervals (R-BAND)

class Band:
    """Half-open/closed interval on one renal metric. None = unbounded."""
    def __init__(self, lo=None, hi=None, lo_incl=True, hi_incl=False, metric="CLcr", dialysis=None):
        self.lo, self.hi, self.lo_incl, self.hi_incl = lo, hi, lo_incl, hi_incl
        self.metric, self.dialysis = metric or "unspecified", dialysis

    @classmethod
    def from_fact(cls, f):
        r = (f.get("condition") or {}).get("renal")
        if not r:
            return None
        return cls(r.get("lo"), r.get("hi"), r.get("lo_incl", True), r.get("hi_incl", False), r.get("metric"), r.get("dialysis"))

    def contains(self, x):
        if self.lo is not None and (x < self.lo or (x == self.lo and not self.lo_incl)):
            return False
        if self.hi is not None and (x > self.hi or (x == self.hi and not self.hi_incl)):
            return False
        return True

    def key(self):
        return (self.metric, self.dialysis, self.lo, self.hi)

    def notation_equivalent(self, other, slack=1.0):
        """R-BAND-NOTATION: '>30 to 59' vs '30-59' vs '30 to <60' are notation-only when every
        endpoint differs by <= slack mL/min (integer-boundary conventions)."""
        if self.metric != other.metric or self.dialysis != other.dialysis:
            return False
        def close(a, b):
            return (a is None and b is None) or (a is not None and b is not None and abs(a - b) <= slack)
        return close(self.lo, other.lo) and close(self.hi, other.hi)

    def __repr__(self):
        lb = "[" if self.lo_incl else "("
        rb = "]" if self.hi_incl else ")"
        return f"{self.metric}{lb}{self.lo},{self.hi}{rb}{'/'+self.dialysis if self.dialysis else ''}"


def renal_threshold(facts):
    """Highest renal-function value at which ANY adjustment/avoidance starts (the 'adjustment onset').
    Permissive generic = lower onset than comparator (D4b permissive)."""
    onset = None
    for f in facts:
        if f.get("kind") != "renal" or f.get("action") in (None, "no_adjust"):
            continue
        b = Band.from_fact(f)
        if b and b.hi is not None:
            onset = b.hi if onset is None else max(onset, b.hi)
    return onset


# ----------------------------------------------------------------------------- comparator selection (C1-C4)

def choose_comparator(target, labels, asof=None):
    """C1-C4. target: a row of targets/targets.csv (dict). labels: list of label contexts with
    'appl' and optional 'facts'. Returns (mode, comparator_label_or_None, note).
      C1 RLD_MARKETED: the current RLD label (by application number) is the comparator.
      C2 RLD_DISCN_USE_RS: RLD discontinued -> the reference standard (RS) ANDA label; the
         discontinued RLD's last DailyMed version (if any) is a secondary comparator.
      C3 NO_RLD_USE_RS / no comparator label found -> group CONSENSUS (see consensus()).
      C4 MULTI_RLD_PARTITION: compare each generic against the RLD it references
         (label['rld_reference'] from Drugs@FDA/approval letter, else TE-code/strength mapping);
         unresolved generics fall back to C3 within the partition."""
    rule = target.get("comparator_rule", "")
    want = target.get("comparator_appl", "")
    if rule == "MULTI_RLD_PARTITION":
        return "C4", None, "partition by each generic's referenced RLD; see compare_partition()"
    by_appl = [l for l in labels if l.get("appl") == want and not l.get("is_repackager")]
    if by_appl:
        best = max(by_appl, key=lambda l: (l.get("published") or "", int(l.get("version") or 0)))
        return ("C1" if rule == "RLD_MARKETED" else "C2"), best, f"comparator {want}"
    return "C3", None, f"comparator label for {want or 'RLD'} not found -> consensus"


def consensus(values, applicants, min_applicants=3, min_share=0.6, tol=NUMERIC_TOL):
    """C3. values: list of normalised comparable values (numbers or hashable tuples), one per label;
    applicants: parallel list of ANDA/NDA applicant ids. Repackagers must already be collapsed (R2).
    One vote per applicant (latest label). Returns (consensus_value|None, share, n_applicants)."""
    per = {}
    for v, a in zip(values, applicants):
        per[a] = v
    n = len(per)
    if n < min_applicants:
        return None, 0.0, n
    vals = list(per.values())
    if all(isinstance(v, (int, float)) for v in vals if v is not None):
        clusters = []
        for v in vals:
            for c in clusters:
                if v is not None and c[0] is not None and abs(v - c[0]) <= tol * max(abs(c[0]), 1e-9):
                    c.append(v)
                    break
            else:
                clusters.append([v])
        top = max(clusters, key=len)
        share = len(top) / n
        return (top[0] if share >= min_share else None), share, n
    cnt = Counter(json.dumps(v, sort_keys=True) for v in vals)
    k, c = cnt.most_common(1)[0]
    share = c / n
    return (json.loads(k) if share >= min_share else None), share, n


# ----------------------------------------------------------------------------- diffing

def fact_key(f):
    """Facts are compared only when kind, indication, population and condition class match."""
    cond = f.get("condition") or {}
    r = cond.get("renal")
    h = cond.get("hepatic")
    return (f.get("kind"), (f.get("indication") or "*").lower(), (f.get("population") or "adult"),
            "renal" if r else "", (h or {}).get("class", "") if h else "")


def diff_facts(gen_facts, comp_facts, ingredient=None):
    """Produce raw differences (before legitimacy tests). Each diff dict has:
       dtype (D-code), key, gen, comp, ratio, direction ('permissive'|'restrictive'|'neutral'), notes."""
    out = []
    gi, ci = {}, {}
    for f in gen_facts:
        gi.setdefault(fact_key(f), []).append(f)
    for f in comp_facts:
        ci.setdefault(fact_key(f), []).append(f)

    # D4a/D5a/D6 absence: comparator has an adjustment the generic lacks entirely
    for k, cf in ci.items():
        if k not in gi:
            kind = k[0]
            act = {f.get("action") for f in cf}
            if kind == "renal" and act - {None, "no_adjust"}:
                sev_act = "contraindicated" if act & {"contraindicated", "avoid", "not_recommended"} else "reduce"
                out.append(dict(dtype="D4a", key=k, gen=None, comp=cf, ratio=None, direction="permissive", notes=f"renal {sev_act} missing"))
            elif kind == "hepatic" and act - {None, "no_adjust"}:
                out.append(dict(dtype="D5a", key=k, gen=None, comp=cf, ratio=None, direction="permissive", notes="hepatic adjustment missing"))
            elif kind == "contraindication":
                out.append(dict(dtype="D4f" if k[3] == "renal" else "CI_MISSING", key=k, gen=None, comp=cf, ratio=None, direction="permissive", notes="contraindication missing"))
            elif kind == "pediatric" or k[2] in ("pediatric", "neonate"):
                out.append(dict(dtype="D6_MISSING", key=k, gen=None, comp=cf, ratio=None, direction="neutral", notes="pediatric dosing missing (carve-out test applies)"))
            elif kind == "max_daily":
                out.append(dict(dtype="D3c", key=k, gen=None, comp=cf, ratio=None, direction="permissive", notes="maximum dose statement missing"))
            else:
                out.append(dict(dtype="D_MISSING", key=k, gen=None, comp=cf, ratio=None, direction="neutral", notes="statement missing"))
    for k, gf in gi.items():
        if k not in ci:
            out.append(dict(dtype="D_EXTRA", key=k, gen=gf, comp=None, ratio=None, direction="neutral", notes="statement absent from comparator"))

    # comparator renal bands with no notation-equivalent band in the generic -> D4a (band missing)
    for k in set(gi) & set(ci):
        for c in ci[k]:
            cb = Band.from_fact(c)
            if not cb or c.get("action") in (None, "no_adjust"):
                continue
            gbs = [Band.from_fact(g) for g in gi[k] if Band.from_fact(g)]
            if any(gb.notation_equivalent(cb) for gb in gbs):
                continue
            if any(gb.metric != cb.metric for gb in gbs):
                continue  # reported as D4d below
            strong = c.get("action") in ("contraindicated", "avoid", "not_recommended")
            out.append(dict(dtype="D4a", key=k, gen=None, comp=[c], ratio=None, direction="permissive",
                            notes=f"renal band {cb} ({c.get('action')}) missing" + (" contraindicated" if strong else "")))

    # numeric comparisons for shared keys
    for k in set(gi) & set(ci):
        for g in gi[k]:
            # pair with the comparator fact in the same renal band (or the only one)
            gb = Band.from_fact(g)
            cands = ci[k]
            if gb:
                same = [c for c in cands if Band.from_fact(c) and Band.from_fact(c).notation_equivalent(gb)]
                if not same:
                    cb_metrics = {Band.from_fact(c).metric for c in cands if Band.from_fact(c)}
                    if gb.metric not in cb_metrics and cb_metrics:
                        out.append(dict(dtype="D4d", key=k, gen=[g], comp=cands, ratio=None, direction="neutral", notes=f"renal metric {gb.metric} vs {sorted(cb_metrics)}"))
                    else:
                        out.append(dict(dtype="D4b", key=k, gen=[g], comp=cands, ratio=None, direction=_band_direction(g, cands), notes=f"band {gb} not in comparator bands"))
                    continue
                cands = same
            c = cands[0]
            if g.get("action") != c.get("action") and k[0] in ("renal", "hepatic", "contraindication"):
                strong = {"contraindicated", "avoid", "not_recommended"}
                if (c.get("action") in strong) and (g.get("action") not in strong):
                    out.append(dict(dtype="D4f" if k[0] == "renal" else "D5d", key=k, gen=[g], comp=[c], ratio=None, direction="permissive", notes=f"{c.get('action')} -> {g.get('action')}"))
                    continue
                if (g.get("action") in strong) and (c.get("action") not in strong):
                    out.append(dict(dtype="D4f" if k[0] == "renal" else "D5d", key=k, gen=[g], comp=[c], ratio=None, direction="restrictive", notes=f"{c.get('action')} -> {g.get('action')}"))
                    continue
            gv, gd = to_canonical(g.get("amount"), g.get("unit"), ingredient)
            cv, cd = to_canonical(c.get("amount"), c.get("unit"), ingredient)
            if gv is None or cv is None:
                continue
            if gd != cd:
                gv2, gd2 = to_canonical(g.get("amount"), g.get("unit"), ingredient, target_dim=cd)
                if gd2 == cd:
                    gv = gv2
                else:
                    out.append(dict(dtype="D7_DIM", key=k, gen=[g], comp=[c], ratio=None, direction="neutral", notes=f"dimension {gd} vs {cd}"))
                    continue
            if g.get("basis") != c.get("basis"):
                gday, _ = daily_amount(g)
                cday, _ = daily_amount(c)
                if gday is None or cday is None:
                    out.append(dict(dtype="D8", key=k, gen=[g], comp=[c], ratio=None, direction="neutral", notes="basis differs (per dose vs per day)"))
                    continue
                gv, cv = to_canonical(gday, g.get("unit"), ingredient)[0], to_canonical(cday, c.get("unit"), ingredient)[0]
            r = gv / cv if cv else None
            if r is None or abs(r - 1) <= NUMERIC_TOL:
                # same amount: check frequency
                gn = g.get("n_per_day") or (24 / g["interval_h"] if g.get("interval_h") else None)
                cn = c.get("n_per_day") or (24 / c["interval_h"] if c.get("interval_h") else None)
                if gn and cn and abs(gn / cn - 1) > NUMERIC_TOL:
                    out.append(dict(dtype="D8", key=k, gen=[g], comp=[c], ratio=gn / cn, direction="permissive" if gn > cn else "restrictive", notes="frequency differs"))
                continue
            ue = unit_error_ratio(r)
            if ue:
                out.append(dict(dtype="D1" if abs(ue) >= 1000 else "D2", key=k, gen=[g], comp=[c], ratio=r, direction="permissive" if r > 1 else "restrictive", notes=f"ratio ~{ue:g}"))
                continue
            if is_salt_expression(r, ingredient):
                out.append(dict(dtype="EXPR_SALT", key=k, gen=[g], comp=[c], ratio=r, direction="neutral", notes="salt vs base expression"))
                continue
            dtype = {"max_daily": "D3", "renal": "D4c", "hepatic": "D5c", "pediatric": "D6a"}.get(k[0], "D3" if k[0] == "dose" else "D_NUM")
            if k[2] in ("pediatric", "neonate") and dtype == "D3":
                dtype = "D6a"
            out.append(dict(dtype=dtype, key=k, gen=[g], comp=[c], ratio=r, direction="permissive" if r > 1 else "restrictive", notes=f"ratio {r:.3g}"))
    return out


def _band_direction(g, cands):
    """A generic band whose upper edge (adjustment onset) is LOWER than the comparator's is permissive."""
    gb = Band.from_fact(g)
    his = [Band.from_fact(c).hi for c in cands if Band.from_fact(c) and Band.from_fact(c).hi is not None]
    if gb is None or gb.hi is None or not his:
        return "neutral"
    return "permissive" if gb.hi < max(his) else "restrictive"


# ----------------------------------------------------------------------------- legitimacy tests (R1-R7)

def comparability(gen, comp):
    """R1 (step 1). Returns None if comparable, else NOT_COMPARABLE reason code."""
    if gen.get("rx_otc") != comp.get("rx_otc"):
        return "NC_OTC_RX"
    if gen.get("appl_type") in ("OTC_MONOGRAPH", "UNAPPROVED"):
        return "NC_NO_RLD_" + gen["appl_type"]
    if gen.get("ob_df_route") and comp.get("ob_df_route") and gen["ob_df_route"] != comp["ob_df_route"]:
        return "NC_FORM_ROUTE"
    if sorted(gen.get("active_set") or []) != sorted(comp.get("active_set") or []):
        return "NC_COMBO"
    if gen.get("appl_type") == "NDA" and gen.get("appl") != comp.get("appl"):
        return "NC_505B2"
    return None


def carveout_test(diff, gen, grounds, asof):
    """R4/R5 (step 4). grounds: entry from targets/ob_carveout_grounds.json for the RLD
    {use_codes:{code:{latest_expiry,text}}, exclusivities:[{code,expires}]}.
    Returns (code, explanation) or (None, None).
      CARVE_OUT_VIII  : content tied ONLY to an indication/regimen absent from the generic's
                        section 1 AND an unexpired method-of-use code covers it.
      CARVE_OUT_PED   : pediatric dosing omitted, pediatric safety statements retained (or the
                        505A(o) exclusivity statement present) AND unexpired PED/NPP/pediatric
                        use code exists.
      CARVE_OUT_EXPIRED: looks like a carve-out but no unexpired ground remains (FDA 2024
                        guidance fn 17: carved-out content is to be added back) -> S4 lag-type.
      CARVE_OUT_UNSAFE: carve-out removed safety-critical dosing (renal/hepatic/max/CI) for a
                        RETAINED indication -> NOT legitimate (21 CFR 314.127(a)(7))."""
    asof = asof if isinstance(asof, _dt.date) else _dt.date.fromisoformat(asof)
    live_uc = {c: v for c, v in (grounds or {}).get("use_codes", {}).items()
               if _dt.date.fromisoformat(v["latest_expiry"]) >= asof}
    live_ex = [e for e in (grounds or {}).get("exclusivities", []) if _dt.date.fromisoformat(e["expires"]) >= asof]
    ind = diff["key"][1]
    gen_inds = {i.lower() for i in gen.get("indications") or []}
    safety_kind = diff["key"][0] in ("renal", "hepatic", "max_daily", "contraindication")
    is_ped = diff["key"][2] in ("pediatric", "neonate") or diff["dtype"].startswith("D6")

    if ind != "*" and ind not in gen_inds:
        # indication not carried by the generic at all
        if live_uc or live_ex:
            return "CARVE_OUT_VIII", f"indication '{ind}' omitted; live grounds {sorted(live_uc) + [e['code'] for e in live_ex]}"
        return "CARVE_OUT_EXPIRED", f"indication '{ind}' omitted but no unexpired patent use code/exclusivity"
    if is_ped and diff["gen"] is None:
        ped_ground = any("PED" in e["code"] or e["code"] == "NPP" for e in live_ex) or \
            any("PEDIATRIC" in (v.get("text") or "").upper() for v in live_uc.values())
        if ped_ground and (gen.get("pediatric_safety_present") or gen.get("has_pediatric_exclusivity_statement")):
            return "CARVE_OUT_PED", "505A(o): pediatric dosing omitted with safety statements retained"
        if ped_ground:
            return "CARVE_OUT_UNSAFE", "pediatric dosing AND pediatric safety statements omitted (505A(o) permits FDA to require the latter)"
        return None, None
    if safety_kind and diff["gen"] is None and ind in gen_inds | {"*"}:
        return "CARVE_OUT_UNSAFE" if (live_uc or live_ex) else None, \
            ("safety-critical dosing removed for a retained indication" if (live_uc or live_ex) else None)
    return None, None


def lag_test(diff, rld_history, gen_published, asof, value_of):
    """L1-L4 (step 5). rld_history: list of comparator versions, oldest->newest, each
    {"version": int, "published": "YYYY-MM-DD", "facts": [...]}. value_of(facts) -> comparable value
    for this diff's key (None if absent). The generic value is value_of(diff['gen'] or []).
    Returns dict(code, lag_days, matched_version, rld_change_published) or None.
      L1 LAG: the generic equals the value in an earlier comparator version and differs from the
         current one. lag_days = asof - published date of the FIRST comparator version carrying
         the current value (the RLD change date as seen on DailyMed).
      L2 LAG_RECENT: lag_days <= LAG_GRACE_DAYS (convention; FDA sets no fixed deadline).
      L3 LAG_LONG: lag_days > LAG_LONG_DAYS.
      L4 LAG_UNCERTAIN: generic was published AFTER the RLD change but still matches the old
         version (may be a pending supplement; still LAG, flagged)."""
    if not rld_history or len(rld_history) < 2:
        return None
    asof = asof if isinstance(asof, _dt.date) else _dt.date.fromisoformat(asof)
    gval = value_of(diff.get("gen") or [])
    cur = value_of(rld_history[-1]["facts"])
    if _eq(gval, cur):
        return None
    # first version (walking back from newest) where value changed to current
    change_idx = len(rld_history) - 1
    while change_idx > 0 and _eq(value_of(rld_history[change_idx - 1]["facts"]), cur):
        change_idx -= 1
    for v in reversed(rld_history[:change_idx]):
        if _eq(value_of(v["facts"]), gval):
            changed = _dt.date.fromisoformat(rld_history[change_idx]["published"])
            lag = (asof - changed).days
            code = "LAG_RECENT" if lag <= LAG_GRACE_DAYS else ("LAG_LONG" if lag > LAG_LONG_DAYS else "LAG")
            if gen_published and _dt.date.fromisoformat(gen_published) > changed:
                code += "+UNCERTAIN"
            return dict(code=code, lag_days=lag, matched_version=v["version"], rld_change_published=rld_history[change_idx]["published"])
    return None


def _eq(a, b):
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(a - b) <= NUMERIC_TOL * max(abs(b), 1e-9)
    return a == b


# ----------------------------------------------------------------------------- severity (S rules)

def base_severity(diff, therapeutic_class=None):
    """S-BASE: severity from D-code, direction and ratio, before modifiers."""
    d, dirn, r = diff["dtype"], diff["direction"], diff.get("ratio")
    if d.startswith("EXPR") or d == "D_EXTRA":
        return 4
    if d in ("D1", "D2"):
        return 1 if dirn == "permissive" else 2          # >=10x overdose direction is S1; 10x underdose S2
    if d in ("D4a", "D4f", "CI_MISSING") and dirn == "permissive":
        txt = diff.get("notes", "")
        return 1 if ("contraindicated" in txt or d in ("D4f", "CI_MISSING")) else 2
    if d == "D3c":
        return 2
    if d in ("D3", "D4c", "D5c", "D6a", "D_NUM") and r is not None:
        if r >= 2.0:
            return 1                                       # task S1: could cause >=2x overdose
        if r > 1 + NUMERIC_TOL:
            return 2
        # restrictive
        if therapeutic_class in UNDERDOSE_CRITICAL and r <= 0.5:
            return 2
        return 3
    if d in ("D4b",):
        return 2 if dirn == "permissive" else (2 if therapeutic_class in UNDERDOSE_CRITICAL else 3)
    if d in ("D5a", "D5d"):
        return 2 if dirn == "permissive" else 3
    if d == "D4d":
        return 2
    if d in ("D4f",) and dirn == "restrictive":
        return 3
    if d == "D6_MISSING":
        return 3
    if d in ("D8", "D7_DIM", "D_MISSING"):
        return 3
    return 3


def apply_modifiers(sev, target_categories, diff, gen):
    """S-MOD: raise one level (max S1) if ISMP high-alert or NTI, or the population is pediatric,
    or the drug is predominantly renally cleared and the diff is renal -- at most ONE raise in total.
    Lower one level (min S4) if only a repackager copy differs from a correct source, or the label is
    not currently marketed. Never raise S3 restrictive/wording differences above S2."""
    cats = set((target_categories or "").split(";"))
    raise_ = bool(cats & {"NTI", "ISMP_HA"}) or diff["key"][2] in ("pediatric", "neonate") or \
        ("renal" in cats and diff["key"][0] == "renal")
    s = sev
    if raise_ and s > 1 and diff["direction"] == "permissive":
        s -= 1
    if gen.get("is_repackager_only_diff") or gen.get("marketed") is False:
        s = min(4, s + 1)
    return s


# ----------------------------------------------------------------------------- top-level classifier

def classify(diff, gen, comp, target, grounds=None, rld_history=None, value_of=None, asof=None,
             therapeutic_class=None, consensus_mode=False, matches_secondary_comparator=False):
    """Apply steps 1-6 (RULES.md section 3) and return a finding dict:
    {status, reason, severity, severity_name, dtype, lag, notes}. status is one of
    NOT_COMPARABLE | REPACKAGER_LAG | EXPRESSION_ONLY | REFERENCE_AMBIGUOUS | CARVE_OUT | LAG | SUSPECT.
    consensus_mode: comparator is the C3 group consensus (severity lowered one level).
    matches_secondary_comparator: C2/L6 -- the generic matches the discontinued RLD's last text."""
    asof = asof or _dt.date.today().isoformat()
    res = dict(dtype=diff["dtype"], key=list(diff["key"]), ratio=diff.get("ratio"), notes=diff.get("notes"), lag=None)
    nc = comparability(gen, comp)
    if nc:
        return {**res, "status": "NOT_COMPARABLE", "reason": nc, "severity": 0, "severity_name": SEVERITY_NAMES[0]}
    if gen.get("is_repackager") and gen.get("source_matches_comparator"):
        return {**res, "status": "REPACKAGER_LAG", "reason": "R2", "severity": 4, "severity_name": SEVERITY_NAMES[4]}
    if diff["dtype"].startswith("EXPR"):
        return {**res, "status": "EXPRESSION_ONLY", "reason": "R3_" + diff["dtype"], "severity": 0, "severity_name": SEVERITY_NAMES[0]}
    if matches_secondary_comparator:
        return {**res, "status": "REFERENCE_AMBIGUOUS", "reason": "C2_L6", "severity": 4, "severity_name": SEVERITY_NAMES[4]}
    co, why = carveout_test(diff, gen, grounds, asof)
    if co in ("CARVE_OUT_VIII", "CARVE_OUT_PED"):
        return {**res, "status": "CARVE_OUT", "reason": co, "severity": 0, "severity_name": SEVERITY_NAMES[0], "notes": why}
    if co == "CARVE_OUT_EXPIRED":
        return {**res, "status": "CARVE_OUT", "reason": co, "severity": 4, "severity_name": SEVERITY_NAMES[4], "notes": why}
    sev = apply_modifiers(base_severity(diff, therapeutic_class), target.get("categories"), diff, gen)
    if co == "CARVE_OUT_UNSAFE":
        sev = min(sev, 2)
    if consensus_mode:
        sev = min(4, sev + 1)
    lag = lag_test(diff, rld_history, gen.get("published"), asof, value_of) if (rld_history and value_of) else None
    if lag:
        res["lag"] = lag
        if lag["code"].startswith("LAG_RECENT"):
            sev = max(sev, 3)   # expected lag window: reported, capped at S3
        return {**res, "status": "LAG", "reason": lag["code"], "severity": sev, "severity_name": SEVERITY_NAMES[sev]}
    return {**res, "status": "SUSPECT", "reason": co or "GENUINE_UNEXPLAINED", "severity": sev, "severity_name": SEVERITY_NAMES[sev]}


# ----------------------------------------------------------------------------- self test

def _selftest():
    ok = 0
    def check(cond, msg):
        nonlocal ok
        assert cond, msg
        ok += 1
    tgt = {"categories": "renal", "comparator_rule": "RLD_MARKETED", "comparator_appl": "N020235"}
    gen = {"rx_otc": "RX", "appl_type": "ANDA", "appl": "A1", "ob_df_route": "CAPSULE;ORAL", "active_set": ["GABAPENTIN"], "indications": ["phn", "epilepsy"], "published": "2026-01-01"}
    comp = {**gen, "appl_type": "NDA", "appl": "N020235"}
    band = lambda lo, hi, m="CLcr": {"renal": {"metric": m, "lo": lo, "hi": hi, "lo_incl": False, "hi_incl": True}}
    rld = [dict(kind="renal", condition=band(30, 59), amount=1400, unit="mg", basis="per_day", action="reduce_to"),
           dict(kind="renal", condition=band(None, 15), amount=300, unit="mg", basis="per_day", action="reduce_to"),
           dict(kind="max_daily", amount=3600, unit="mg", basis="per_day")]
    # 1. identical -> no diffs
    check(diff_facts(rld, rld, "GABAPENTIN") == [], "identical facts produce no diff")
    # 2. seeded mg->mcg (D1 restrictive) and 10x overdose (D2 permissive -> S1)
    g = [dict(f) for f in rld]; g[2] = dict(g[2], amount=36000)
    d = diff_facts(g, rld, "GABAPENTIN")
    check(len(d) == 1 and d[0]["dtype"] == "D2" and d[0]["direction"] == "permissive", "10x max detected")
    check(classify(d[0], gen, comp, tgt)["severity"] == 1, "10x overdose is S1")
    g = [dict(f) for f in rld]; g[1] = dict(g[1], unit="mcg")
    d = diff_facts(g, rld, "GABAPENTIN")
    check(d and d[0]["dtype"] == "D1", "mg->mcg detected as D1")
    # 3. notation-only band difference ('>30 to 59' vs '30-60')
    g = [dict(f) for f in rld]; g[0] = dict(g[0], condition=band(30, 60))
    check(diff_facts(g, rld, "GABAPENTIN") == [], "band notation-only difference ignored")
    # 4. missing severe-renal adjustment -> D4a, renal drug permissive -> S1/S2
    g = [rld[0], rld[2]]
    d = diff_facts(g, rld, "GABAPENTIN")
    check(any(x["dtype"] == "D4c" or x["dtype"] == "D4a" or x["dtype"] == "D4b" for x in d), "missing band detected")
    # 5. metric mismatch
    g = [dict(rld[0], condition=band(30, 59, "eGFR_indexed")), rld[1], rld[2]]
    d = diff_facts(g, rld, "GABAPENTIN")
    check(any(x["dtype"] == "D4d" for x in d), "metric mismatch D4d")
    # 6. salt vs base expression (metformin HCl 1000 mg vs 780 mg base)
    m_rld = [dict(kind="max_daily", amount=2550, unit="mg", basis="per_day")]
    m_gen = [dict(kind="max_daily", amount=2550 * 0.780, unit="mg", basis="per_day")]
    d = diff_facts(m_gen, m_rld, "METFORMIN HYDROCHLORIDE")
    check(d and d[0]["dtype"] == "EXPR_SALT", "salt expression recognised")
    check(classify(d[0], gen, comp, tgt)["status"] == "EXPRESSION_ONLY", "salt -> EXPRESSION_ONLY")
    # 7. 1.5x higher max for NTI -> S2 base raised to S1
    d = diff_facts([dict(kind="max_daily", amount=1.5, unit="mg", basis="per_day")], [dict(kind="max_daily", amount=1.0, unit="mg", basis="per_day")], "DIGOXIN")
    check(classify(d[0], gen, comp, {"categories": "NTI"})["severity"] == 1, "NTI modifier raises S2->S1")
    # 8. pediatric carve-out with live PED exclusivity
    ped = [dict(kind="pediatric", population="pediatric", amount=10, unit="mg", basis="per_kg_day")]
    d = diff_facts([], ped, "APIXABAN")
    grounds = {"use_codes": {}, "exclusivities": [{"code": "PED", "expires": "2028-10-17"}]}
    r = classify(d[0], dict(gen, pediatric_safety_present=True), comp, {"categories": "ISMP_HA"}, grounds=grounds, asof="2026-12-07")
    check(r["status"] == "CARVE_OUT" and r["reason"] == "CARVE_OUT_PED", "505A(o) pediatric carve-out")
    r = classify(d[0], gen, comp, {"categories": "ISMP_HA"}, grounds={"use_codes": {}, "exclusivities": [{"code": "PED", "expires": "2020-01-01"}]}, asof="2026-12-07")
    check(r["status"] != "CARVE_OUT" or r["reason"] == "CARVE_OUT_EXPIRED", "expired ground is not a live carve-out")
    # 9. section viii: indication omitted with live use code
    fmf = [dict(kind="dose", indication="FMF", amount=2.4, unit="mg", basis="per_day")]
    d = diff_facts([], fmf, "COLCHICINE")
    grounds = {"use_codes": {"U-1116": {"latest_expiry": "2029-02-17", "text": "FMF"}}, "exclusivities": []}
    r = classify(d[0], dict(gen, indications=["gout flare"]), comp, {"categories": "renal"}, grounds=grounds, asof="2026-12-07")
    check(r["reason"] == "CARVE_OUT_VIII", "section viii indication carve-out")
    # 10. RLD lag (metformin SCr -> eGFR change)
    old = [dict(kind="renal", condition={"renal": {"metric": "SCr", "lo": 1.5, "hi": None}}, action="contraindicated")]
    new = [dict(kind="renal", condition={"renal": {"metric": "eGFR_indexed", "lo": None, "hi": 30}}, action="contraindicated")]
    hist = [{"version": 10, "published": "2015-01-01", "facts": old}, {"version": 11, "published": "2017-02-01", "facts": new}]
    vo = lambda fs: tuple(sorted((f["condition"]["renal"]["metric"], f["condition"]["renal"].get("lo"), f["condition"]["renal"].get("hi")) for f in fs if f.get("kind") == "renal"))
    dd = dict(dtype="D4d", key=("renal", "*", "adult", "renal", ""), gen=old, comp=new, ratio=None, direction="neutral", notes="")
    r = classify(dd, gen, comp, {"categories": "renal"}, rld_history=hist, value_of=vo, asof="2026-12-07")
    check(r["status"] == "LAG" and r["lag"]["code"].startswith("LAG_LONG") and r["lag"]["matched_version"] == 10, "RLD lag recognised")
    # 11. consensus: one vote per applicant, threshold
    v, share, n = consensus([3600, 3600, 3600, 2400, 3600], ["a", "b", "c", "d", "a"])
    check(v == 3600 and n == 4 and abs(share - 0.75) < 1e-9, "consensus one vote per applicant")
    v, share, n = consensus([1, 2], ["a", "b"])
    check(v is None and n == 2, "consensus needs >=3 applicants")
    # 12. OTC vs Rx never compared
    check(classify(d[0], dict(gen, rx_otc="OTC"), comp, tgt)["status"] == "NOT_COMPARABLE", "OTC vs RX not comparable")
    # 13. 505(b)(2) NDA vs RLD not comparable
    check(comparability(dict(gen, appl_type="NDA", appl="N999999"), comp) == "NC_505B2", "505(b)(2) stratum")
    # 14. lithium mg vs mEq equivalence
    d = diff_facts([dict(kind="dose", amount=8.12, unit="mEq", basis="per_dose")], [dict(kind="dose", amount=300, unit="mg", basis="per_dose")], "LITHIUM CARBONATE")
    check(d == [], "lithium mEq vs mg equivalence")
    # 15. consensus mode lowers severity; secondary comparator match is REFERENCE_AMBIGUOUS
    d = diff_facts([dict(kind="max_daily", amount=1.5, unit="mg", basis="per_day")], [dict(kind="max_daily", amount=1.0, unit="mg", basis="per_day")], "X")
    check(classify(d[0], gen, comp, {"categories": ""}, consensus_mode=True)["severity"] == 3, "consensus lowers S2->S3")
    check(classify(d[0], gen, comp, {"categories": ""}, matches_secondary_comparator=True)["status"] == "REFERENCE_AMBIGUOUS", "C2/L6")
    print(f"selftest OK ({ok} checks)")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        _selftest()
    else:
        ap.print_help()
