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
