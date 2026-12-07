# Comparison and classification rules: cross-manufacturer dosing audit

Status: v0.1, 2026-12-07. This document is normative. `rules/rules.py` implements it and uses the same rule ids, and `python3 rules/rules.py --selftest` exercises the rules on synthetic cases, including seeded mg→mcg and 10x mutations, a carve-out, a lag case and a consensus case. Targets are listed in `targets/targets.csv`, which `targets/build_targets.py` generates. The rules build on `scout/method.md` (sections 1–5). Tags: **[V]** means checked against a primary source this session; **[S]** means secondary or from knowledge, so re-check it before quoting it in a finding.

The audit reports *label inconsistencies*. It never claims that harm has occurred. Every S1/S2 finding must pass the hand-verification protocol (section 9) before it is published.

---

## 1. Legal basis: what the generic label must match

| Source | What it says (paraphrased) | Use in this audit |
|---|---|---|
| 21 CFR 314.94(a)(8)(iv) [V] | ANDA labeling must be the same as the RLD's. It may differ only (a) as approved under a suitability petition (314.93), or (b) because the generic and the RLD come from different manufacturers. Examples given: expiration date, formulation, bioavailability/PK, revisions to follow current FDA labeling guidance, and omission of an indication or other aspect protected by patent or exclusivity (505(j)(5)(F)). | Defines the comparator (the RLD) and the closed set of legitimate differences (R3–R6). |
| 21 CFR 314.94(a)(12)(iii) [V] | Section viii statement: a listed method-of-use patent does not claim a use the ANDA proposes, so that use is carved out (a "skinny label"). | R4 (section viii carve-out). |
| 21 CFR 314.127(a)(7) [V] | Approval may be refused unless the labeling differences do not make the generic less safe or effective for the remaining non-protected conditions of use. | R4-UNSAFE: a carve-out may remove an indication's dosing. It may not remove renal, hepatic, max-dose or contraindication content for a *retained* indication. |
| 21 CFR 314.150(b)(10) [V] | An ANDA may be withdrawn if its labeling is no longer consistent with the RLD's. | Supports treating unexplained differences as genuine. |
| FDCA 505A(o), 21 U.S.C. 355a(o) [V] | A generic may omit pediatric indications or other pediatric labeling protected by patent or exclusivity. FDA may require a statement that the drug is not labeled for that pediatric use, and may require pediatric contraindications, warnings or precautions. | R5 (pediatric carve-out). |
| FDA guidance *Revising ANDA Labeling Following Revision of the RLD Labeling* (final, Jan 2024) [V] https://www.fda.gov/media/175654/download | ANDA holders should update "at the earliest time possible" after an RLD change, and should consider conforming changes in D&A. No fixed deadline. Footnote 17: carved-out content is to be added back when the protection expires. | L-rules (lag). CARVE_OUT_EXPIRED. |
| FDA Generic Drugs labeling resources (incl. draft *Updating ANDA Labeling After the Marketing Application for the RLD Has Been Withdrawn*) [S] https://www.fda.gov/drugs/fdas-labeling-resources-human-prescription-drugs/generic-drugs-specific-labeling-resources | When the RLD is withdrawn, generics follow a designated reference. | C2 (use the RS when the RLD is discontinued). |
| FDA guidance *Naming of Drug Products Containing Salt Drug Substances* (2015) [S] | New products state strength as the active moiety. Legacy products may state the salt plus an equivalence statement. | R3 (salt vs base). |
| FDA guidance on renal impairment PK (final, Mar 2024) [V] https://www.fda.gov/media/78573/download | Recommends eGFR in mL/min (not BSA-indexed) for dosing. Its Table 1 categories are for study design only. | Metric handling (N4) and D4d. |
| FDA container/carton labeling guidance (May 2022) [V] https://fda.gov/media/158522/download | Avoid "µg". No trailing zeros. Use a leading zero below 1. Use the same unit across products with the same ingredient. | D1/D2/D7. |

---

## 2. Unit of comparison and comparator selection

**G1 Group.** A group is one row of `targets.csv`: an Orange Book `Ingredient` + `DF;Route` (a hard partition), optionally restricted by strength (`strength_re`, e.g. colchicine 0.6 mg vs LODOCO 0.5 mg, or conventional vs micronized glyburide). RxNorm SCDF (`rxnorm_scdf_rxcui`) is used only to *collect* SPLs through DailyMed `rxnorm_mappings`. It is never a partition key on its own, because it merges, for example, micronized and conventional glyburide.

**G2 Unit of observation.** The unit is the *application*, not the SPL. Labels are collapsed to ANDA/NDA application number (R2). One vote per applicant: use that applicant's most recently published DailyMed version.

**C1 RLD_MARKETED.** Comparator = the current DailyMed SPL of the RLD application (`comparator_appl`, `comparator_spl_setid`). Confirm the version on DailyMed `history.json`, because openFDA lags (see scout/data.md).

**C2 RLD_DISCN_USE_RS.** The RLD is discontinued (Orange Book Type = DISCN). Comparator = the reference-standard (RS=Yes) label in the same DF;Route, preferring an ANDA RS. Secondary comparator = the last available RLD SPL version, if DailyMed has one. Where the two disagree, a generic matching *either* is not SUSPECT. Report it as `REFERENCE_AMBIGUOUS` (S4) and record both. Rationale: generics approved against the RLD stay tied to the RLD labeling as last approved. The RS label is only a practical proxy.

**C3 NO_RLD_USE_RS / no comparator label → CONSENSUS.** Example: vancomycin injection (T15), where the Orange Book lists no RLD for that DF;Route. Use the group consensus for each fact key:
- It needs at least 3 distinct applicants after repackager collapse.
- The modal value (numeric values clustered within ±5%) must hold at least 60% of applicants.
- Without a consensus, the fact is reported only as `DISPERSION` (descriptive, no severity).
- Deviations from consensus are graded like comparator deviations, minus one severity level (min S4), because consensus is not a legal reference.
- The RS label is reported alongside.

**C4 MULTI_RLD_PARTITION.** Some DF;Routes contain more than one RLD:
- sotalol: Betapace vs Betapace AF
- glyburide: Diabeta (AB2) vs Micronase (AB1)
- amoxicillin suspension: N050760 vs N050460
- amoxicillin/clavulanate: 4:1 / 7:1 / 14:1 ratios
- acetaminophen IV: Ofirmev vs the B. Braun and Hikma 505(b)(2) NDAs

Each generic is compared with the RLD it references. Take that RLD from the Drugs@FDA approval letter or label if it is stated. Otherwise use the TE-code suffix and strength mapping in the Orange Book. If neither resolves it, use C3 within the candidate partition and mark it `REFERENCE_UNRESOLVED`.

**C5 Version pinning.** Every comparison records both setids, `spl_version` and `published_date`. A finding is valid only for those versions.

`comparator_spl_status = AUTO_CHECK` in targets.csv means the chosen SPL's labeler is not the Orange Book applicant (a distributor, authorized generic or successor company, e.g. Rising for ZYLOPRIM or Upsher-Smith for TENORMIN). A human must confirm it is the application holder's label before it is used as comparator.

---

## 3. Decision procedure (apply in order; stop at the first step that explains the difference)

Inputs are the atomic dosing facts (schema in `rules.py` docstring; `scout/method.md` 3.2) extracted from the generic and the comparator.

| Step | Rule | Test | Outcome (status / reason) | Severity |
|---|---|---|---|---|
| 1 | **R1 Comparability** | Same Rx/OTC status, same OB DF;Route, same active-ingredient set, same application stratum (ANDA vs its RLD). | `NOT_COMPARABLE` with NC_OTC_RX, NC_FORM_ROUTE, NC_COMBO, NC_505B2, NC_NO_RLD_OTC_MONOGRAPH or NC_NO_RLD_UNAPPROVED | S0 |
| 2 | **R2 Repackager collapse** | The repackager/relabeler SPL (DailyMed labeler ≠ application holder) differs from the comparator, but its source ANDA's current label does not. | `REPACKAGER_LAG` (owned by the repackager) | S4 |
| 3 | **R3 Expression only** | The values agree after normalisation (section 4): salt↔base within ±3% of the moiety factor, mg↔mcg, label-stated equivalences (lithium mg↔mEq; enoxaparin mg↔IU), renal band notation within 1 mL/min, per-dose×frequency = per-day. | `EXPRESSION_ONLY` | S0. If the expression is itself error-prone (D7: no salt equivalence statement, "µg", trailing zero, unlabeled mL/min vs mL/min/1.73 m²), report it as D7 at S3 |
| 4 | **R4/R5 Carve-out** | See section 5. | `CARVE_OUT` with CARVE_OUT_VIII, CARVE_OUT_PED or CARVE_OUT_EXPIRED | S0. CARVE_OUT_EXPIRED is S4 |
| 4b | **R4-UNSAFE** | The carve-out removed renal, hepatic, max-dose or contraindication content for an indication the generic retains, or removed pediatric safety statements. | continue to step 5 with reason CARVE_OUT_UNSAFE | at least S2 |
| 5 | **L1–L4 RLD lag** | See section 7. | `LAG`, `LAG_RECENT`, `LAG_LONG` (+UNCERTAIN) | Content severity (patient risk). LAG_RECENT is capped at S3 |
| 6 | **R6 Residual** | Anything not explained above. | `SUSPECT` / GENUINE_UNEXPLAINED | Section 6 |

**R7 Other legitimate-difference reminders (all handled by R1 or R3):**
- **Different strength:** compare mg, never tablet counts.
- **Different formulation:** IR, ER and DR are distinct OB DF strings and distinct RLDs.
- **Different route.**
- **505(b)(2) NDAs:** e.g. Zituvio, Tyzavan, Mitigare, Ozobax/Fleqsuvy/Lyvispah, Xatmep/Jylamvo, and the B. Braun/Hikma IV acetaminophen. Analyse these as a separate stratum, never against an ANDA's RLD.
- **OTC monograph labels:** there is no RLD. OTC manufacturer variation within the monograph ceiling is S4 at most.
- **Labeling-format modernisation:** a PLR RLD vs an old-format generic is permitted under 314.94(a)(8)(iv) "current labeling guidelines". Compare by content and LOINC section, not by heading.

---

## 4. Normalisation (N-rules)

- **N1 Units.** Convert mass to mg, keeping the original. mEq, mmol, units/IU and mL are separate dimensions. Cross-dimension conversion happens only through a label-stated, product-specific equivalence (`EQUIV` in rules.py). Every mcg↔mg conversion is logged.
- **N2 Daily totals.** Store explicit maxima and derived maxima (per-dose × n/day) separately. A derived value may support a D3 finding only if the explicit value is absent from *both* labels.
- **N3 Salt vs base.** `SALT_FACTOR` holds moiety/salt MW ratios. They are approximate and used only for recognition, never to rewrite doses. Phenytoin sodium ↔ phenytoin acid (0.92) is legitimate only across *different* OB groups. Inside T35 (sodium capsules) an 8% difference is a real difference.
- **N4 Renal function.** Bands are intervals with explicit inclusivity, labelled with a metric: `CLcr` (Cockcroft-Gault, mL/min), `eGFR_indexed` (mL/min/1.73 m²), `eGFR_abs` (mL/min), `SCr` (legacy serum-creatinine cut-offs) or `unspecified`.
  - Compare endpoints only within the same metric.
  - A metric change between labels is D4d. It is never auto-converted.
  - Dialysis (HD/PD/CRRT) is part of the key.
- **N5 Hepatic.** Map to Child-Pugh A/B/C only if the label defines it that way. Otherwise keep the qualitative terms mild/moderate/severe.
- **N6 Frequency.** Map q6h, "every 6 hours", QID and "four times daily" to n/day plus interval. PRN is kept as a flag. "QD" and similar are flagged as D7.
- **N7 Tolerance.** Relative differences of 5% or less are rounding (e.g. 0.6 vs 0.625 mg). Ratios within ±2% of 10ⁿ (n = 1, 2, 3, 6) are tagged as unit or decimal suspects (D1/D2), however plausible either value looks.
- **N8 Fact key.** Facts are paired on (kind, indication, population, renal-class, hepatic-class). For renal facts they are further paired by notation-equivalent band.

## 5. Carve-out rules (R4 section viii; R5 505A(o))

Grounds come from the Orange Book patent and exclusivity files (`targets/ob_carveout_grounds.json`, built from EOBZIP Last-Modified 2026-11-13). Use-code texts were read from the OB patent_info pages on 2026-12-07 [V].
- A ground is live if its expiry is on or after the analysis date.
- A `<patent>*PED` row extends the base patent's use codes by 6 months.

- **R4 CARVE_OUT_VIII.** Legitimate only if all of the following hold:
  - (a) the missing or different content belongs to an indication or regimen that is **absent from the generic's section 1**;
  - (b) a live method-of-use code or exclusivity on the RLD covers that indication or regimen;
  - (c) all safety dosing (renal, hepatic, max, contraindications, DDI reductions) for the **retained** indications is intact.

  If (c) fails, the result is CARVE_OUT_UNSAFE, at least S2.
- **R5 CARVE_OUT_PED.** Pediatric dosing may be omitted when there is a live PED or NPP exclusivity or a pediatric use code, *and* the generic keeps the pediatric warnings and contraindications (or carries the 505A(o)-style statement). If pediatric safety statements are also omitted, the result is CARVE_OUT_UNSAFE.
- **R5b CARVE_OUT_EXPIRED.** The difference looks like a carve-out but no live ground remains. It is reported at S4 and counted with lag.
- **R5c No ground.** Content omitted where the RLD has no live grounds is *not* a carve-out. Continue to step 5.
- **R5d Blocking patents.** When live use codes cover *every* indication, no skinny label is possible and marketed ANDA labels are not expected. Any ANDA SPL present is listed for a status check, not graded.
  - Apixaban: U-codes for AF, DVT/PE treatment, prophylaxis and pediatric VTE, all through 2027-05-21; NPP/PED exclusivity to 2028-10-17.
  - Sitagliptin: U-802 (T2DM) through 2027-05-24.

Live grounds at build time (as of 2026-12-07) for the 44 targets:

| Target | RLD | Live grounds (expiry) | Expected legitimate carve-out | Must NOT be carved out |
|---|---|---|---|---|
| T18 colchicine 0.6 mg | N022352 COLCRYS (DISCN) | U-1007/U-1020 gout flare treatment/prophylaxis (2029-02-17), U-1116 FMF (2029-02-17), U-1161/U-1166 (2028-10-06) | FMF or a gout regimen omitted together with its indication | renal/hepatic dose reductions and the CYP3A4/P-gp DDI dose table for any indication kept |
| T19 dabigatran | N022512 PRADAXA | U-1759 idarucizumab reversal (2031-07-20 incl. PED) | reversal-agent text | CrCl dosing, P-gp+renal combinations, peri-procedural holds |
| T20 rivaroxaban | N022406 XARELTO | U-1953/1954/1955/1957/2143/2641 adult once-daily regimens; U-3285/3288/3289 pediatric (all 2034-08-17 incl. PED); 2.5 mg has none | omitted indications and their regimens (incl. pediatric) | CrCl thresholds and hepatic "avoid" for the indications kept; with-food instruction |
| T21 apixaban | N202155 ELIQUIS | all adult and pediatric use codes (2027-05-21); NPP and NS (2028-04-17); PED (2028-10-17) | pediatric VTE (505A(o)) once adult codes expire | dose-reduction criteria, ESRD statement |
| T22 sitagliptin | N021995 JANUVIA | U-802 (2027-05-24, PED) | none (blocking, R5d) | — |
| T36 tacrolimus | N050708 PROGRAF | ODE-360 lung transplant (2028-07-16) | lung-transplant dosing and indication | hepatic/renal and trough guidance for kidney/liver/heart |
| T40 acetaminophen IV | N022450 OFIRMEV (DISCN), N204957, N206968 | U-2261/2262 (2032-03-11), U-2263/2621 (2029-05-13): "modified dosing regimen" pain/fever | the patented modified regimen | weight-based mg/kg caps, the 4 g/day maximum, hepatic caution, minimum dosing interval |

Every other target had no live use code or exclusivity on its RLD on 2026-12-07. Levetiracetam N021035 has live product patents with no use code; those give no carve-out basis. In those groups an omission is never a carve-out (R5c).

---

## 6. Severity

Severity grades *potential* harm if a prescriber follows the generic label instead of the comparator. Outcome language follows the NCC MERP harm index [S].

**S1 CRITICAL.** A credible path to severe harm or death. Any of:
- **S1a** A dose or maximum in the generic of **2x or more** the comparator's, permissive direction (D3/D4c/D5c/D6a with ratio ≥2). This includes unit or decimal errors in the overdose direction (D1/D2, ratio ≈10ⁿ, permissive).
- **S1b** A **missing contraindication, "avoid", or mandatory reduction in severe renal impairment** (or a missing severe-impairment band) where the comparator has one: D4a with a contraindicated/avoid action, D4f permissive, CI_MISSING. The same applies to severe hepatic impairment when the comparator contraindicates (D5d permissive; graded S2 and raised by modifiers).
- **S1c** The S2 cases below, raised by one level by a modifier (NTI, ISMP high-alert, a pediatric population, or a renal difference for a renally cleared drug).

**S2 HIGH.** Any of:
- A different threshold or band in the permissive direction: adjustment starts at a lower CrCl/eGFR, or a band is missing (D4b/D4a reduce).
- A higher adjusted dose or maximum with ratio from 1.05 up to 2 (D3+/D4c/D5c/D6a).
- A missing hepatic adjustment (D5a).
- A missing absolute cap on a mg/kg regimen (D3c).
- A renal metric mismatch (D4d).
- A 10x underdose (D1/D2 restrictive).
- A restrictive difference for anti-infectives, antiepileptics, anticoagulants or immunosuppressants that halves the dose or worse (underdosing is dangerous for these classes).
- CARVE_OUT_UNSAFE (floor).

**S3 MODERATE.** Any of:
- A restrictive difference (risk of underdosing) for other drugs.
- A frequency or interval difference (D8).
- An error-prone expression (D7) that could plausibly cause a 10x or 1000x misread.
- Missing pediatric dosing without carve-out grounds (D6_MISSING).
- Missing or wording-only guidance with low risk.
- LAG_RECENT (cap).

**S4 LOW.** Any of:
- A non-error-prone expression difference.
- A statement present only in the generic (D_EXTRA).
- REPACKAGER_LAG.
- CARVE_OUT_EXPIRED.
- REFERENCE_AMBIGUOUS.
- OTC within-ceiling variation.
- A D10 extraction or structural artefact with no numeric impact.

**S0 LEGITIMATE.** NOT_COMPARABLE, EXPRESSION_ONLY or a live CARVE_OUT. These are logged but not reported as findings.

**Modifiers** (`apply_modifiers`):
- Raise by **one** level at most, and only for permissive differences, if any of the following apply:
  - The target's categories include NTI or ISMP_HA (`targets.csv`; ISMP 2021 community list [V]).
  - The population is pediatric or neonatal.
  - The difference is renal and the drug is in the renal category.
- Lower by one level (min S4) if any of the following apply:
  - The difference exists only in a repackager copy.
  - The label is not currently marketed (DailyMed or Drugs@FDA marketing status).
- Consensus comparisons (C3) are lowered by one level.

Direction: *permissive* means higher exposure (a higher dose or maximum, a lower adjustment onset, a missing restriction). *Restrictive* means the opposite.

---

## 7. RLD-lag rule (L-rules)

Data: the comparator's DailyMed version history (`/services/v2/spls/<setid>/history.json`) and the per-version SPL zips (`getFile.cfm?setid=<setid>&type=zip&version=N`; the `version` parameter is honoured, scout/data.md [V]). Extract the same fact key from each comparator version. Stream the zips through /tmp and delete them; keep only the extracted facts.

- **L1 LAG.** The generic's value equals the value in an **earlier** comparator version and differs from the current one. Classify it as LAG, not as error.
  - Record `matched_version` and `rld_change_published`: the publication date of the first comparator version that carries the current value.
  - Record `lag_days` = analysis date − `rld_change_published`.
- **L2 LAG_RECENT.** `lag_days` ≤ 90. This is an audit convention, not a regulatory deadline: FDA sets none and asks for "the earliest time possible". These are reported as expected lag with severity capped at S3.
- **L3 LAG_LONG.** `lag_days` > 365. These are reported with full content severity and listed in the staleness metric.
- **L4 +UNCERTAIN.** The generic published a new version *after* the RLD change but still matches the old content. This may be a pending supplement or a partial update. It stays LAG and is flagged for hand review.
- **L5.** LAG keeps the content severity, because the patient risk is the same. The status records the cause. A LAG finding at S1/S2 is still a headline candidate.
- **L6.** If the comparator is an RS (C2), the lag test runs against the RS history *and* the discontinued RLD's last version. A match to the discontinued RLD's final text is `REFERENCE_AMBIGUOUS` (S4), not LAG.
- **L7.** DailyMed `published_date`, not openFDA `effective_time`, is the timing source. A Drugs@FDA approval date for the RLD supplement, where available, takes precedence for `rld_change_published`.

Known lag test cases among the targets [S]:
- metformin: SCr → eGFR, 2016
- opioids: FDA labeling update, 2023
- tramadol: pediatric contraindications, 2017
- sitagliptin: CrCl → eGFR
- famotidine: renal threshold revised in the PLR conversion
- spironolactone: eGFR-based heart-failure dosing in the PLR RLD

---

## 8. Discrepancy codes

These follow `scout/method.md` section 4, with these additions:
- `D4a`: a missing renal band or adjustment.
- `D3c`: a missing maximum or cap.
- `D6_MISSING`: missing pediatric dosing, which the carve-out test then evaluates.
- `D7_DIM`: a dimension mismatch, e.g. mg vs mEq with no stated equivalence.
- `D_EXTRA`: a statement only the generic has.
- `D_MISSING`: any other missing statement.
- `EXPR_SALT`: a salt vs base expression difference.
- `CI_MISSING`: a missing contraindication.

## 9. Hand verification (required for S1/S2 before publication)

This follows `scout/method.md` section 6:
- Pull both SPLs from DailyMed by setid, with version and published date.
- Quote the verbatim sentence or table row, rendering tables from the XML.
- Check Drugs@FDA for the RLD's current approved labeling, because the DailyMed SPL may not be identical.
- Re-check the carve-out grounds on the OB web page.
- Confirm comparability (TE code, strength, DF/route).
- A second reviewer re-derives the normalised values.
- If a source cannot be found, say "not found".

## 10. Known limitations and unverified items

- The FDA Drug Safety Communication dates cited in `targets.csv` (metformin 2016, gabapentinoids 2019, cefepime 2012, tramadol 2017, enoxaparin 2013, opioids 2023, lamotrigine) are [S]. Verify each on fda.gov before quoting.
- The NTI designations (FDA product-specific guidances) are [S].
- The ISMP list is the 2021 community/ambulatory edition [V], read from a third-party-hosted copy (https://scchc.org/wp-content/uploads/2023/01/HighAlertMedications_Community-2021.pdf). The ismp.org page now redirects to ECRI and its list content did not render.
- The salt factors are approximate and used only for recognition.
- The 90-day lag grace and the 60%/3-applicant consensus thresholds are audit conventions. Report results at alternative thresholds as a sensitivity check.
- Use-code U-4179 (apixaban) text was not captured.
- The Orange Book file is monthly (2026-11-13). Re-run `build_targets.py` with a fresh EOBZIP before each weekly run.
