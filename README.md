# Drug Label Dosing Audit

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24943352.svg)](https://doi.org/10.5281/zenodo.24943352)

**Do all current US labels for the same drug carry the same renal-dosing guidance?**

US generic labels must match the reference drug's labeling, apart from permitted differences, and
repackagers copy the label of their source product. This project audits **dosing statements** across
manufacturers' labels on DailyMed: renal and hepatic adjustments, maximum doses, pediatric dosing and
units, covering 44 high-risk ingredients and 4,404 labels. Every label it names was **hand-verified against
the rendered DailyMed PDF**, and each one is **rechecked weekly**.

Results page: https://frostbyrne.github.io/drug-label-dosing-audit/

## Headline finding (2026-12-07)

For three widely used, renally cleared drugs, **162 current DailyMed labels still show renal-dosing guidance
that the reference labeling replaced years ago.** 14 are original-manufacturer labels and **148 are
repackager or relabeler labels**. Most of those repackager labels copy a source whose own current label has
already been updated.

| Drug | Reference change | Original labels stale | Repackager labels stale | Superseded guidance |
|---|---|---|---|---|
| **Metformin** IR tablets | FDA Drug Safety Communication Apr 2016; Glucophage S-039 approved 2017-04-05 | 10 / 41 (2 still marketed) | 69 / 239 | Contraindication defined by serum creatinine, with no eGFR < 30 contraindication and no eGFR monitoring |
| **Famotidine** tablets | Reference-standard label v3, 2018-08-06 (after Pepcid S-039) | 2 / 21 (1 marketed; republished Feb 2026, still stale) | 25 / 145 | Adjustment only below CrCl 50 instead of < 60, with no indication-specific maximum |
| **Allopurinol** tablets | Zyloprim S-048/051/052 approved 2023-09-21 | 2 / 23 | 54 / 150 | CrCl bands with no reduction above CrCl 20, instead of the eGFR-based gout table |

Each drug's details are in [`verify/<drug>/FINDING.md`](verify/): the decisive quote, PDF page, lag, and the
evidence used to decide whether the product is still marketed. The weekly status is in
[`tracker/status.csv`](tracker/status.csv).

These are **labeling lags**, not evidence that any product is unsafe or that any company acted improperly.
Several stale labels are probably orphaned listings that were never retired.

## What is new

Earlier brand-versus-generic label studies covered adverse-reaction sections (Duke et al. 2012) or non-US
labels. As far as we could find, no published, reproducible study has measured cross-manufacturer
consistency of **dosing** statements in US labels, or how often repackager labels keep safety-relevant
text that has been superseded. Sources for the prior-art review are in [`scout/prior.md`](scout/prior.md).

## How it works

- [`ingest/`](ingest/) builds each product universe from DailyMed RxNorm mappings and the Orange Book (RLD /
  reference standard), then **streams** each SPL and keeps only the dosing sections (4,404 labels, 13 MB).
- [`extract/`](extract/) is a deterministic dosing-fact extractor (renal bands, Child-Pugh, max daily dose,
  pediatric mg/kg, units) with 72 tests built from real label sentences.
- [`rules/`](rules/) compares each generic label with its reference label under 21 CFR 314.94(a)(8)(iv).
  It accounts for permitted differences, live patent or exclusivity carve-outs, and expected lag, and grades
  severity.
- [`audit.py`](audit.py) runs the full comparison. [`AUDIT_QA.md`](AUDIT_QA.md) documents the precision work:
  hand-reviewed samples, false-positive causes that were fixed, and a 12/12 mutation-injection sensitivity
  test.
- [`tracker/`](tracker/) runs the weekly DailyMed recheck of every flagged label.

Designed and executed autonomously by an AI system (Claude, Anthropic). Code: MIT.
