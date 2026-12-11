# Expansion protocol: superseded safety guidance in current US generic drug labels

**Status:** PRE-REGISTERED. Written and committed on 2026-12-10, before any expanded data was fetched. Any change after this commit is logged in `expand/DEVIATIONS.md` with a date and reason.
**Prior work:** the 3-drug finding (metformin, famotidine, allopurinol; 162 labels; `verify/<drug>/FINDING.md`) follows this method and is the pilot.

## Question
For widely prescribed US generic drugs whose reference labeling added or changed safety guidance on a known date, how many current DailyMed labels still carry the superseded guidance, at least 2 years after the change?

## 1. Drug selection (fixed before labels are fetched)
1. **Universe.** The 200 most-prescribed US drugs by number of prescriptions, from the latest public ClinCalc DrugStats Top 300, which is based on MEPS. Keep single-ingredient generics with at least one ANDA. Combination products are allowed only if the change applies to the combination's own RLD label.
2. **Qualifying change.** A safety-related labeling change to the RLD (or, if the RLD is discontinued, to the reference standard), approved **on or before 2024-12-10**, that **adds or changes** at least one of:
   - renal or hepatic dose adjustment or restriction (DOSAGE AND ADMINISTRATION)
   - a contraindication
   - a boxed warning, added or materially changed
   - a maximum dose
   - a new dose-limiting interaction restriction stated as a dose or contraindication

   Sources: FDA's Safety-related Labeling Changes (SrLC) database, Drugs Safety Communications, and Drugs@FDA approval letters for labeling supplements. Changes that only add adverse reactions, or edit Warnings without a dose or contraindication consequence, are excluded.
3. **Mechanical markers.** A drug qualifies only if the change can be expressed as:
   - a **CURRENT marker**: a regex for text that exists only in the post-change label, and
   - a **SUPERSEDED marker**: a regex for text that the change removed or replaced, where such text exists.

   Both markers are validated against the RLD/RS label archive. The pre-change version must match SUPERSEDED (if defined) and not CURRENT; the post-change version must match CURRENT and not SUPERSEDED. Drugs whose change is an addition with no removed text use **CURRENT-absent** classification, under the guards in 3.4.
4. **Pre-registration of markers.** All per-drug markers, dates and sources are written to `expand/drugs.csv` and committed before the classification run over current labels.

## 2. Label universe per drug
- Every current DailyMed SPL for the drug's qualifying products (same active ingredient, route and dosage-form family as the RLD), enumerated by RxCUI and by name search, at ≤ 2 requests/s in aggregate across all workers.
- **Excluded:**
  - OTC monographs
  - 505(b)(2) or other NDAs with independent labeling, except the RLD itself
  - veterinary products, and kits or co-packages
  - SPLs without prescribing-information text
  - other dosage forms whose labeling legitimately differs
- **Role:** "original" (ANDA/NDA holder labels) vs "repackager/relabeler" (REPACK/RELABEL operation, or a source NDC), as in the pilot.
- **Marketing status:** an SPL counts as marketed if it has an active product NDC in the FDA NDC Directory. Unmarketed-but-current SPLs are reported separately.

## 3. Classification (script-level, applied identically to every label)
- **STALE**: SUPERSEDED present and CURRENT absent. For addition-only changes: CURRENT absent and the label's relevant section present and readable (guards below).
- **MIXED**: both present (partly updated). Reported, **not** counted in the headline.
- **CURRENT**: CURRENT present and SUPERSEDED absent.
- **NOT_ASSESSABLE**: the relevant section is missing, or its content is an image.

**Guards for addition-only (CURRENT-absent) findings.** A label is STALE only if:
- the section that would hold the guidance is present as text;
- the label is not a legitimate carve-out (section viii; safety information cannot be carved out, but indication-specific dosing can, so this is checked against the RLD's patent and exclusivity record);
- the label's own revision date predates or follows the change by a stated amount, reported as lag.

## 4. Headline and verification
- **Headline:** N = the number of STALE labels whose current version is dated (or whose content dates from) **≥ 2 years after** the qualifying change, i.e. the change was approved ≥ 2 years ago and the label still lacks it. D = the number of drugs with N_d ≥ 1. Reported with the marketed subset and the original/repackager split.
- **Precision check (before the headline is published):** for each drug, a seeded random sample of max(5, 10%) of STALE labels, plus every label named anywhere in the paper, site or outreach, is hand-checked against the **rendered DailyMed PDF**, with the decisive quote and page recorded. A drug whose sample precision is below 90% is dropped from the headline, with the reason logged, or its marker is fixed and the drug re-run as a logged deviation.
- **Independent verification:** a separate agent that did not build a drug's markers re-checks that drug's reference change, markers and sample.
- **No-cherry-picking rule:** every drug meeting §1 is reported, including drugs with N_d = 0.

## 5. Limits stated in advance
- Some labels may be updated in DailyMed without being marketed, or marketed under a label not yet posted.
- Label text is not the same as prescribing practice: this measures what the official label says.
- Repackager labels may lag their source legitimately for a short time; the 2-year threshold is chosen to exclude ordinary lag.
