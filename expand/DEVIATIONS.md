# Deviations and amendments to expand/PROTOCOL.md

## A1, 2026-12-10: Stage 2 full sweep added (scope widened before any current-label classification)

**Why:** a standing user directive asks for the national scale, not a top-200 sample. This amendment is committed **before** any current DailyMed label has been classified under the protocol. Only Stage 1 screening has run so far, which reads reference-label archives and estimates label counts.

**Stage 1 (unchanged, primary for named examples):** top-200 universe, with hand-built and archive-validated markers.

**Stage 2 (new, primary for the national headline):**
1. **Change universe:** every RLD (or RS where the RLD is discontinued) for a human Rx drug with ≥ 1 ANDA, plus every NDA product with relabelers or repackagers, that has a qualifying safety labeling change approved between 2012-01-01 and 2024-12-10. "Qualifying" means renal or hepatic dosing, a contraindication, a boxed warning, a maximum dose, or a dose-limiting interaction (PROTOCOL §1.2). Sources are the FDA Safety-related Labeling Changes (SrLC) database and Drugs@FDA labeling supplements.
2. **Automatic markers:** for each change, the RLD versions just before and just after the change are fetched, and the affected section(s) diffed sentence by sentence after normalisation.
   - Added sentences carrying a number, a threshold or contraindication wording become CURRENT candidates; removed sentences become SUPERSEDED candidates.
   - A marker pair is kept only if it passes the PROTOCOL §1.3 archive validation: pre-change matches SUPERSEDED (if any) and not CURRENT; post-change and the current RLD/RS label match CURRENT and not SUPERSEDED.
   - Unvalidated changes are reported as NOT MARKABLE, not dropped silently.
3. **Calibration against Stage 1:** where a Stage 1 drug is also in Stage 2, automatic and hand-built markers must agree on ≥ 95% of that drug's labels. Otherwise the automatic generator is fixed (logged here) before any Stage 2 count is reported.
4. **Label universe:** all current human Rx SPLs in the openFDA drug label dataset (bulk files, streamed, never stored whole on disk), matched to the change by active ingredient (UNII), route and dosage-form family. The PROTOCOL §2 exclusions apply.
5. **Classification, headline rule (≥ 2 years after the change), MIXED handling and guards:** unchanged from PROTOCOL §3–4. The 2-year threshold is measured from the change approval date to the snapshot date.
6. **Verification:** PROTOCOL §4 per drug, plus a pooled seeded random sample of 200 Stage 2 STALE labels hand-checked against the rendered DailyMed PDF. The pooled precision and its 95% CI are published, and the headline is reported as N with that precision. A drug below 90% sample precision is excluded from the headline, and its exclusion is listed.
7. **Every named label** (paper, site, outreach) is hand-verified against the PDF, without exception.

## A2, 2026-12-12: rulings on change materiality (made before any current-label classification)

These rulings were prompted by the ranks 51–100 screen and apply to all slices and to Stage 2.
1. **Relaxations are excluded from the headline.** A change that makes the label *less* restrictive (e.g. a contraindication removed or narrowed: pravastatin 2022, ezetimibe 2023, dapagliflozin 2021 eGFR < 30) cannot make a stale label unsafe. Stale labels for relaxations are counted and reported in a separate "over-restrictive" table.
2. **Headline tier (H) = material tightening.** The change adds or tightens a dose limit, renal or hepatic adjustment, contraindication, or boxed-warning content that a prescriber would act on (e.g. citalopram 40 mg / 20 mg caps; zolpidem dose for women; benzodiazepine–opioid co-use box; NSAID box content; aliskiren and neprilysin-inhibitor contraindications).
3. **Secondary tier (S) = borderline materiality, reported but not in the headline N:**
   - boxed warnings that were mainly restructured or retitled with little new restriction (e.g. the 2023 opioid box);
   - section renames whose scope change is modest (the "USE IN PREGNANCY" → "FETAL TOXICITY" box);
   - changes approved within 2 years + 60 days of the snapshot (e.g. tizanidine 2024-11-22).
4. **Excluded entirely:** pure PLR reformatting, terminology-only edits, and retitles whose old text already carried the same instruction (valsartan/olmesartan 2012 box retitles).
5. **Tier assignment** is recorded per change in `expand/drugs.csv` (column `tier`: H, S, RELAX or EXCLUDED, with a reason) and committed before classification. When the tier is disputed, a second agent that did not build the marker reviews it, and the more conservative tier wins.
6. **Coverage note:** the SrLC database covers 2016 onward and NDA-held references only. Changes from 2012 to 2015 are taken from Drugs@FDA labeling-supplement letters and Drug Safety Communications. Drugs whose reference is an ANDA are screened against their RS label history. Any "no qualifying change" result is labelled with the window it actually covers.

## A3, 2026-12-12: tier rulings for the ranks 1–50 screen (before any current-label classification)
- **Statin hepatic-contraindication rewrites** (atorvastatin-1, rosuvastatin-1, simvastatin-1): **RELAX**. The contraindication was narrowed.
- **Metformin (pilot):** **S**. The change narrows the contraindication (SCr thresholds → eGFR < 30) while adding eGFR-based initiation limits and monitoring, so it is mixed rather than a clean tightening. The published pilot statement that these labels carry *superseded* guidance stands. They are excluded from the expansion headline, and the paper says so explicitly.
- **Potassium chloride and spironolactone:** **H**, but STALE is decided on CURRENT-absent only (with the §3 guards). Their SUPERSEDED markers track text that was relaxed, and they are not used for the headline class.
- **Tamsulosin:** **S**. "Should not be used" is not a formal contraindication.
- **Hydrocodone/APAP:** has no NDA RLD in the Orange Book. Under PROTOCOL §1.1 the reference standard (ANDA) is used, because no RLD is marketed. Accepted.
- **Bracketed change dates** (tamsulosin-1, ondansetron-1): lag is computed from the *later* bracket bound, which is conservative.

## A4, 2026-12-12: lisdexamfetamine tier
- **lisdexamfetamine-1 (2023 stimulant box): S**, consistent with dexmethylphenidate-1, amphetamine-1 and methylphenidate-1 from the same class rewrite. The old box already carried the abuse and dependence warning and the pre-prescribing assessment.
- **Stage 1 has no lower date bound** (PROTOCOL §1.2), so the 2011 changes azithromycin-1 and paroxetine-1 are included in Stage 1. Stage 2's change universe starts 2012-01-01 (A1.1).
