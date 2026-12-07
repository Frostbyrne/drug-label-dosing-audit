# AUDIT_QA: hand-checked precision of `audit.py` output

Run date: 2026-12-07. Input: `/tmp/label-run/labels.jsonl.gz` (4,404 SPL records, 44 targets). Output: `/tmp/label-run/out/discrepancies.csv` (1,110 rows) and `summary.txt`.
Code: `audit.py` (pairing, guards, classification), `adapter.py` (extract/facts.py schema → rules.py schema), `labeltext.py` (ingest text → facts.py text convention). Tests: `tests/test_adapter.py` (17 tests on verbatim label snippets).

Every verdict below comes from reading both labels' section text in the JSONL, not from the extracted facts. Nothing was fetched from DailyMed. Read the precision figures together with the small sample sizes noted next to them.

## 1. Final counts

Each row is one finding for one distinct generic text, which is a unit. A unit is an application plus a text hash. Repackager labels that carry a text are counted on that text's row. Repackager-only texts whose finding the source application's own text also has are folded into that original's row (`n_repackager_labels_other_text_same_finding`) and are not repeated.

| classification | severity | rows |
|---|---|---|
| SUSPECT | S1 | 2 |
| SUSPECT | S2 | 4 |
| SUSPECT | S3 | 2 |
| NEEDS_REVIEW (guarded; content severity kept in `content_severity`) | S4 | 706 (272 on original-manufacturer texts) |
| REPACKAGER_LAG (R2) | S4 | 65 |
| CARVE_OUT (CARVE_OUT_VIII / _PED live grounds) | S0 | 200 (195 rivaroxaban) |
| CARVE_OUT_EXPIRED | S4 | 4 |
| NOT_COMPARABLE (R1): 58 OTC famotidine, 36 other-NDA/505(b)(2), 28 no application in SPL, 4 veterinary, 1 combination | S0 | 127 |

Units compared: 2,380 distinct texts, of which 733 are original-manufacturer texts. 428 units have at least one row.

The guards behind NEEDS_REVIEW apply to absence findings only. The table gives the original rows, followed by the guard's meaning.
- G-NUM (404 rows): the comparator's band or amount is written in the generic's text, but the extractor did not produce the fact.
- G-IMAGE (76): the generic's relevant passage holds more images than the comparator's, or the comparator has a table where the generic has none. Tables published as images cannot be read.
- G-FORMAT (132): non-PLR generic against a PLR comparator. The restriction may sit in CONTRAINDICATIONS/WARNINGS/PRECAUTIONS, which the ingest does not keep.
- G-SECTION (82): the generic has no renal, hepatic, pediatric or dialysis text at all in the ingested sections.
- G-PHRASE (9): restrictive wording sits next to the domain term.
- G-SCOPE (3): the product scope differs, e.g. a pediatric-only 2 g meropenem vial.

## 2. Final SUSPECT rows: all 8 hand-checked

| # | target | generic (setid, version) | finding | verdict |
|---|---|---|---|---|
| 1–2 | T06 famotidine | Wockhardt 199c7249 v2 (ANDA075786, non-PLR, 2012) | Generic starts renal adjustment at CrCl < 50 (moderate) and < 10 (severe). The comparator (RS Aurobindo b0798337 v10) starts at CrCl < 60. D4b, permissive, S1. | TRUE textual discrepancy. Probably RLD lag (the PLR famotidine label moved the threshold to < 60), but history was not checked. The two rows come from one sentence (two bands). 1 repackager carries the same text; 4 more repackager texts share the finding. |
| 3 | T11 allopurinol | Arise 41b98a30 v1 (ANDA204467, non-PLR) | Generic: "With a creatinine clearance of 10 to 20 mL/min, a daily dosage of 200 mg … is suitable" (CrCl). Comparator (Rising 30ad5ba2 v5, NDA016084, AUTO_CHECK): eGFR table, "> 30 to 60 mL/minute: 50 mg daily". D4d, S2. | TRUE. 18 of the 21 original allopurinol texts carry the eGFR table. Only the stale non-PLR texts differ. |
| 4 | T11 | Prometheus 342832b5 v2 (NDA016084 "ZYLOPRIM", 2009) | as #3 | TRUE. A stale SPL under the RLD application itself. |
| 5–8 | T11 | Aphena 3dc4980c, Rebel c87fceaa, Blenheim 4aaacdca, NuCare d5801a33 (repackagers whose source has no original label in the universe) | as #3 (S2, S2, S3, S3) | TRUE |

Final SUSPECT precision: **8/8** (S1/S2: 6/6). The exact 95% lower bound for n = 8 is about 63%. This is far below the requested ≥30 rows because only 8 SUSPECT rows remain, so the figure is weak evidence. Every row is a real textual difference against the comparator. All of them are old-format (non-PLR) texts, so RLD lag (L1–L3) is the likely cause. The comparator version histories needed to apply the L-rules were not fetched.

## 3. How precision got here: iterations and the systematic causes fixed

| run | S1+S2 SUSPECT | checked by hand | true | FP causes found |
|---|---|---|---|---|
| 1 (first full run) | 273 | 56 rows across T01, T03, T04, T11, T19, T20 | 6 (allopurinol D4d, duplicated per band) ≈ 11% | Generic renal tables published as `[image]` (Cipla, BluePoint, Granules and repackagers). Stale non-PLR metformin labels flagged as "contraindication missing" although CONTRAINDICATIONS is not ingested. Rivaroxaban 2.5 mg carve-out labels paired with other indications' statements. Pediatric renal statements of dabigatran/rivaroxaban treated as adult. "Every 12 h" not parsed, giving D8. One D4d emitted per comparator band. |
| 3 | 51 | all 51 | 5 ≈ 10% (S1 alone: 1/28) | Image tables. Sentences glued without a space ("bolus.Initiate", "(2.4)].Oseltamivir"). Weight-band rows paired across bands (levofloxacin, oseltamivir). Multi-dose sentences compared on one dose (meropenem 500 mg vs 2 g). Periprocedural "discontinue … before surgery" read as a renal restriction. Pediatric-only 2 g meropenem vial. Colchicine statements paired with different statements. |
| 5 | 19 (37 SUSPECT in total) | all 37 | 1/19 for S1/S2 | Rivaroxaban pediatric eGFR statement scoped by a two-level heading. Merged table cells holding both bands (dabigatran P-gp rows) or both regimens (famotidine EE row). Levetiracetam age band taken from the wrong heading. Metformin "PLR" SPLs with old-format content. Augmentin "history of cholestatic jaundice associated with AUGMENTIN" read as hepatic dosing. Bullet markers on their own lines turned list items into headings (colchicine FMF). |
| later | 6–8 | all | all true | Bugs found by the unit tests and by the CARVE_OUT/NOT_COMPARABLE review. (a) Numbered headings ("2.3 Dosage for …") were treated as band-like, so indications were lost. (b) Population headings ("Dosage in Pediatric Patients … with Renal Impairment") were treated as indications. (c) A dialysis pseudo-indication fed the carve-out test, giving false CARVE_OUT_EXPIRED. (d) rules.classify re-applied R1 and labelled the RLD's own stale SPLs NC_505B2. (e) The levofloxacin indication table's "Duration (days) 7 to 14" column was read as a CrCl band. |

Fixes, by layer:
- `labeltext.py`
  - `[TABLE]` blocks become row lines plus a caption line. Inline `[footnote: …]` becomes `*` plus a note line. Spacer rows are dropped.
  - `m^2` → `m2`, including when glued to the next word.
  - Footnote superscripts (`^a`, `^1`, `^(®)`) become `*`.
  - Box-drawing and minus dashes become `–`.
  - Lone bullet lines are attached to their item.
  - Lines broken mid-sentence are rejoined. A space is inserted after `.` when the next sentence is glued to it.
- `adapter.py`
  - The normal-function renal row becomes `no_adjust`.
  - Renal bands are dropped when they sit in a non-renal column.
  - Periprocedural "discontinue" is not treated as a restriction.
  - Hepatic ADR contraindications are dropped.
  - Row and heading indications are recognised, minus population words.
  - Statement population is taken from the sentence and the last two headings.
  - Row frequency falls back to a parse of "Every 12 h".
  - Dose summaries are normalised to mg across units.
- `audit.py`
  - Pairing respects population and indication.
  - Action differences require the two sentences to be ≥ 0.5 similar. They are ignored when the comparator's wording also occurs in the generic statement.
  - A numeric difference is suppressed when the other side's amount is written in the paired statement or in its dose list.
  - One D4d per unit.
  - Guards: G-NUM (band written as a band expression ±1, or amount written near a max trigger), G-IMAGE (image count against the comparator, by fact kind), G-FORMAT, G-SECTION, G-SCOPE.
  - Indication presence uses headings plus token co-occurrence in one line, because section 1 is not ingested.
  - A pediatric omission in a generic that carries the 505A(o) statement ("due to … marketing exclusivity rights, this drug product is not labeled with that information") with no live ground is CARVE_OUT_EXPIRED (S4), not SUSPECT.

## 4. Sensitivity: seeded mutations

Mutated copies of real comparator labels were compared against the unmutated label (`tests/test_adapter.py`, plus an ad-hoc harness on the full JSONL records). All 12 seeded discrepancies were reported unguarded:
- Neurontin
  - 400–1400 → 400–2800 mg/day in the CrCl > 30–59 row: D4c ×2.0
  - one CrCl row deleted: D4a
  - band > 30–59 → > 15–59: D4a + D4b
  - 40 → 60 mg/kg/day: D6a ×1.5
- metformin RS
  - eGFR < 30 → < 15 contraindication: D4b permissive
  - max 2,550 → 3,550 mg: D3 ×1.39
  - max 2,550 mg → mcg: D1
  - hepatic "not recommended" deleted: D5a
- Keppra
  - 250–750 → 250–1500 mg: D4c ×2.0
  - < 30 → < 15: D4a + D4b
- Lyrica: adult max 600 → 900 mg/day: D3 ×1.5
- Lovenox: max 75 → 150 mg for the first two doses: D3 ×2.0

Identical texts give zero findings, and the same deleted row published as an image is guarded.

## 5. What NEEDS_REVIEW hides: two random samples of 30 original-text rows

- **Sample A** (seed 7, penultimate run).
  - Real discrepancies hidden: 1, Alembic famotidine 7c0f3fa5 v4 (non-PLR, "moderate (creatinine clearance < 50 mL/min)" against comparator < 60).
  - Unverifiable: 2, old metformin labels without the hepatic statement in the ingested sections.
  - The rest are extractor gaps. The comparator's statement is present in the generic but laid out differently: merged table cells (dabigatran), a footnote glued into a cell (gabapentin), a run-on table (Granules gabapentin, Aurolife ciprofloxacin), a truncated SPL text (Alivio tramadol), the "elderly" vs "adult" population split (tramadol "over 75 years … 300 mg/day").
- **Sample B** (seed 21, final run).
  - Real: 3 (Wockhardt and Alembic famotidine: renal-impairment dose table absent from the old-format labels; Cadila metformin 08acf5ac v3, non-PLR 2010: no eGFR-based initiation/contraindication text).
  - Uncertain: 1 (Aurobindo colchicine: the gout-flare-in-renal-impairment statement may be carved out under U-1007/U-1166).
  - The rest are not discrepancies:
    - amoxicillin/clavulanate ES-600 texts compared against the regular Augmentin label (a C4 comparator limitation, see below)
    - a Lamictal statement about the chewable dispersible form
    - merged dabigatran table cells
    - text present but glued
    - rivaroxaban 2.5 mg carve-out labels

About 10% (3–4 of 30) of guarded original rows are real. All of them are stale old-format (non-PLR) labels: the RLD-lag population. `reason` starting `G-FORMAT` (132 rows; 16 metformin, 4 tramadol, 2 famotidine, 2 sotalol and 1 ciprofloxacin originals) is the queue to review first.

## 6. Other categories, spot-checked

- **REPACKAGER_LAG** (65): 6 of 6 sampled are correct. In each, the repackager's text is an older version than its source application's current text. Examples: allopurinol CrCl text under Direct_Rx, Aphena and NuCare; famotidine < 50 under Medsource.
- **CARVE_OUT_VIII** (rivaroxaban): 6 of 6 sampled are correct. The 2.5 mg generics omit the AF/DVT/PE/hip-knee regimens and their CrCl rows, and those use codes run to 2034-08-17. The renal statements for the CAD/PAD indication that the generics retain are compared normally.
- **NOT_COMPARABLE** (127): 58 famotidine OTC (Pepcid AC-type) labels; LODOCO 0.5 mg (N215727) for colchicine; allopurinol and vancomycin/meropenem labels under other NDAs; Augmentin ES-600 (N050755) against the regular Augmentin comparator; 2 amoxicillin/clavulanate ANADA veterinary labels; 28 pre-2009 SPLs with no application; 1 oxycodone/acetaminophen combination.
  - An earlier run had 37 NC_COMBO units. Almost all were moiety-naming artefacts: "AMOXICILLIN" vs "AMOXICILLIN ANHYDROUS", "OSELTAMIVIR ACID" vs "OSELTAMIVIR CARBOXYLATE", legacy SPLs with no moiety.
  - R1 now treats only a different number of active ingredients as a combination difference. Those texts are compared, and none became SUSPECT.

## 7. Known limitations

- **L-rules not applied.** Comparator version histories were not fetched, so LAG / LAG_RECENT / LAG_LONG are never assigned. Every SUSPECT row here looks like lag on an old-format label.
- **CONTRAINDICATIONS, WARNINGS and Indications (section 1) are not ingested.**
  - Absence of a contraindication cannot be verified (G-FORMAT/G-SECTION).
  - Indication presence for the carve-out test is inferred from D&A headings and text.
- **Images.** Tables or equations published as `[image]` hide content. They are guarded, not compared.
- **Comparator choices.**
  - Targets marked AUTO_CHECK in targets.csv (T02, T07, T11, T12, T17, T24, T28, T30, T32, T37, T41, T42) use a distributor or successor label as comparator, unconfirmed. For T11, Rising's NDA016084 label is newer than Prometheus's ZYLOPRIM SPL under the same NDA.
  - C4 multi-RLD targets (sotalol, glyburide, amoxicillin, amoxicillin/clavulanate, IV acetaminophen) pick the best-matching candidate RLD label. When the right RLD has no label in the universe, e.g. Augmentin ES-600 N050755, the generic is compared with the wrong product. Those rows end up NEEDS_REVIEW (G-SECTION), not SUSPECT.
  - C3 (vancomycin) uses the RS label with severity lowered one level. The fact-level consensus from RULES C3 is not implemented.
- **Coverage is limited to what the extractor parses.**
  - Kinds compared: renal bands and actions, categorical renal restrictions, hepatic actions by class, maximum doses, pediatric doses (absence, plus values with matching age and weight bands), and dialysis supplemental dosing.
  - Not compared: general indication dosing (the `dose` kind), frequencies outside these contexts, DDI dose tables (except via max triggers), and D7 notation anomalies.
- **Guards trade recall for precision.**
  - G-NUM can hide a real omission when the same numbers appear in another band expression.
  - The elderly/adult population split hides some matches (tramadol "over 75").
  - The NEEDS_REVIEW samples suggest about 10% of guarded original rows are real.
- **Verbatim spans.** `generic_statement` and `comparator_statement` are verbatim for prose. For table rows they are the ingest row text (cells joined by ` | `, footnote marks normalised to `*`). The sup/sub normalisation applies to both.
- **Severity follows rules.py unchanged**, including the renal-drug modifier that makes a missing reduce band S1 for renally cleared drugs, and CARVE_OUT_UNSAFE for any absence when the RLD has any live ground.
