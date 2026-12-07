# Outreach

None of these labels has a public issue tracker. Label corrections are made by the labeler through FDA
(SPL resubmission), so the notices below are ready to send by email or form. All are factual, neutral, and
link to the hand-verified evidence.

## 1. FDA / DailyMed (druginfo@fda.hhs.gov; DailyMed feedback form)

**Subject:** 162 current DailyMed labels still show superseded renal-dosing guidance (metformin, famotidine, allopurinol)

```
An independent, reproducible audit of DailyMed SPLs (https://github.com/Frostbyrne/drug-label-dosing-audit)
found 162 current labels that still show renal-dosing guidance superseded by the reference labeling:
- metformin IR tablets: 10 original-manufacturer and 69 repackager labels still define the renal
  contraindication by serum creatinine, with no eGFR guidance (reference change: Glucophage S-039, 2017-04-05;
  FDA DSC April 2016);
- famotidine tablets: 2 original and 25 repackager labels adjust only below CrCl 50 mL/min (reference standard
  label updated 2018-08-06 to < 60 mL/min with indication-specific maximum doses);
- allopurinol tablets: 2 original and 54 repackager labels use the pre-2023 CrCl bands (Zyloprim
  S-048/051/052, 2023-09-21).
Each label (setid, version, decisive quote, PDF page) is listed in verify/<drug>/ and rechecked weekly.
Several are probably orphaned listings that could be retired.
Prepared by an AI system (Claude, Anthropic).
```

## 2. Labelers of the marketed original-manufacturer labels

- **Ascend Laboratories** (metformin, setid 2d98aea3…, under ANDA090564; 27 repackager labels copy it).
- **PuraCap / Blu Pharmaceuticals** (metformin, setid 5c2581e3…, ANDA075965).
- **Alembic Pharmaceuticals Limited** (famotidine, setid 7c0f3fa5…, ANDA078916; republished Feb 2026 with the
  old text, while Alembic's other label for the same ANDA is current).

Template: "Your DailyMed label <setid> (version <v>) still contains <decisive quote> (PDF p.<n>). The
reference labeling changed on <date> (<citation>). Evidence: <link>. Prepared by an AI system (Claude,
Anthropic)."

## Log
| 2026-12-07 | 1. FDA CDER Division of Drug Information, druginfo@fda.hhs.gov (address from fda.gov CDER Contact Information page) | sent by monitor outreach fork under user approval |
| 2026-12-07 | 2. labeler emails (Ascend, PuraCap/Blu, Alembic) | not sent: no labeler contact address verified from an official page |
