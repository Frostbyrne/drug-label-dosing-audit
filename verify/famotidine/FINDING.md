# Famotidine oral tablets (Rx): stale renal-dosing text, hand-verified

Run date: 2026-12-07. DailyMed database snapshot: "Dec 04, 2026 10:53:28PM EST" (from the `spls.json` metadata). Nothing was posted or committed.

## Result

| | count |
|---|---|
| Rx famotidine tablet SPLs on DailyMed (excluding ODT) | 166 |
| Original-manufacturer or distributor labels | 21 |
| Originals with the current renal text | 18 |
| **Originals with the superseded text** | **2** (Wockhardt 199c7249, Alembic Pharmaceuticals Limited 7c0f3fa5) |
| Originals with no prescribing text (package-label-only SPL) | 1 (Zydus Lifesciences 8c17f9e3 v3) |
| Repackager/relabeler labels | 145 |
| **Repackagers with the superseded text** | **25** (22 inherit from a source whose label is now current; 3 from the stale Wockhardt text) |

The XML classification splits cleanly. All 165 labels that have text contain exactly one of the two versions, never both.

## Reference label and the date of the change

- The RLD, Pepcid NDA019462 (Bausch), is discontinued. openFDA drugsfda lists both strengths as `reference_drug=Yes`, `reference_standard=No`, status Discontinued, with a Federal Register "not discontinued for safety or effectiveness" determination.
- The Orange Book reference standard is Aurobindo ANDA206530, 40 mg (drugsfda `reference_standard=Yes`; the ingest OB data gives `rs_strengths=['40MG']`). Its DailyMed setid is `b0798337-1a73-415e-8416-613984ce5c65`.
- DailyMed `history.json` for b0798337 lists v1 (Dec 28, 2015) through v10 (Mar 10, 2025). I fetched every archived version with `getFile.cfm?setid=…&type=zip&version=N` and classified each:
  - v1 (published Dec 28, 2015) and v2 (published Oct 24, 2017) carry the old text: "moderate (creatinine clearance <50 mL/min) or severe (creatinine clearance <10 mL/min)".
  - **v3, published Aug 06, 2018 (effectiveTime 20180725), introduced the current text.** v3 through v10 all carry it.
  - The current text, from §2.2 Dosage in Renal Impairment: "Dosage adjustments of famotidine tablets are recommended for patients with moderate to severe renal impairment (creatinine clearance less than 60 mL/min) [see Use in Specific Populations (8.6)]." It is followed by Table 2, which gives per-indication maximum doses for CrCl 30–60 and <30 mL/minute. §5.1 covers CNS adverse reactions and §8.6 Renal Impairment repeats the threshold.
- This is consistent with the RLD: drugsfda shows NDA019462 labeling supplement S-039 approved 2018-06-21 (the PLR conversion). Aurobindo's v3 followed about 6 weeks later.
- **Lag is measured from Aug 06, 2018**, the reference standard's v3 publication.

## Method

1. Enumeration. I pulled `spls.json?drug_name=famotidine` (438 SPLs, 5 pages) fresh. 328 single-ingredient tablet titles remained after removing combinations, powders and injections. I downloaded every SPL XML (`/spls/<setid>.xml`, 0.55 s spacing) and kept LOINC document type 34391-3 (Rx): 167 SPLs.
   - FLUXID ODT (Schwarz Pharma, 2006, no application number) was excluded as a different dosage form. That leaves 166.
   - All 166 are in the ingest. The ingest has no Rx famotidine setid that is missing from DailyMed, and no version changed since the ingest.
2. Original vs repackager. I used the ingest `repackager` signals (asEquivalentEntity source NDCs, repack/relabel establishment operations, labeler-name list), the SPL NDC labeler codes, and the OB applicant.
   - Originals are labels with their own labeler code and no source NDC: ANDA holders plus distributor labels such as Bausch (0187, under ANDA075805), BluePoint (68001, ANDA206530), Camber, Novadoz, Lifestar, Westminster, XLCare and Ascend.
   - Chartwell RX was flagged only by the name list. It is the OB applicant for ANDA075786 and its establishment operation is MANUFACTURE, so I counted it as an original.
3. Text. I searched each SPL's section text for the current criterion ("creatinine clearance less than 60 mL/min" or "< 60 mL/min" plus the "30 to 60 mL/minute" table) and for the superseded sentence "(creatinine clearance <50 mL/min)".
   - Zydus USA b165979b has its Table 2 as an image. Its §2.2 sentence "(creatinine clearance less than 60 mL/min) … Table 2 shows the recommended maximum dosage … by indication" is present, so it counts as current.
4. Each stale original was checked with `history.json`, `ndcs.json`, the openFDA NDC directory and the rendered DailyMed PDF (`downloadpdffile.cfm`) using `pdftotext`. I deleted the PDFs after checking.

## Stale original-manufacturer labels

| labeler | setid | version | published | application | decisive quote (section) | lag | marketed? | PDF check |
|---|---|---|---|---|---|---|---|---|
| Wockhardt Limited | 199c7249-4ffa-4889-a53a-ffd58653914f | v2 (history: v1 Mar 02, 2012; v2 Sep 07, 2012) | Sep 07, 2012 | ANDA075786 (OB applicant is now Chartwell RX) | DOSAGE AND ADMINISTRATION, "Dosage Adjustment for Patients with Moderate or Severe Renal Insufficiency": "In adult patients with moderate (creatinine clearance <50 mL/min) or severe (creatinine clearance <10 mL/min) renal insufficiency … the dose of famotidine may be reduced to half the dose or the dosing interval may be prolonged to 36-48 hours as indicated by the patient's clinical response." The PRECAUTIONS paragraph has the same thresholds. Old non-PLR format. | The version predates the change by 5.91 y and has never been updated. It has been stale for **8.34 y** (since 2018-08-06). | Doubtful. `ndcs.json` returns 6 NDCs (55648-936/937), but neither product NDC is in the openFDA NDC directory. The SPL marketingAct still says "active" (since 2001-04-16). The ANDA moved to Chartwell, whose own label 70714491 v3 (Nov 17, 2025) is current. This is most likely an orphaned legacy SPL. | Verified. 15-page PDF: p.7 (PRECAUTIONS) and p.11 (D&A) contain the <50/<10 text, and the PDF has no "60 mL/min" anywhere. The PDF was rendered in 2016, and HOW SUPPLIED lists NDC 64679-936/937 (Wockhardt USA). |
| Alembic Pharmaceuticals Limited | 7c0f3fa5-0a44-4a98-bc43-8bff8e95c462 | v4 (history: v1 Jan 29, 2016; v2 Sep 10, 2019; v3 Jan 30, 2023; v4 Feb 18, 2026) | Feb 18, 2026 (effective 20241031) | ANDA078916 | DOSAGE AND ADMINISTRATION, "Dosage Adjustment for Patients with Moderate or Severe Renal Insufficiency": "In adult patients with moderate (creatinine clearance <50 mL/min) or severe (creatinine clearance <10 mL/min) renal insufficiency … the dose of famotidine may be reduced to half the dose or the dosing interval may be prolonged to 36 to 48 hours as indicated by the patient's clinical response." PRECAUTIONS > General has the same thresholds. Old non-PLR format. | v4 was published **7.54 y** after the reference change and still carries the old text. It has been stale for 8.34 y. v2 and v3 (2019, 2023) were also checked and are also stale, so three revisions after the change kept the superseded text. | **Yes.** `ndcs.json` returns 10 package NDCs (46708-293/294). openFDA NDC lists both products as active ANDA listings, listing expiration 2027-12-31. | Verified. 16-page PDF rendered Feb 18, 2026: p.7 (PRECAUTIONS) and p.12 (D&A) contain the <50/<10 text, and there is no "60 mL/min". |

Mitigating context. The same ANDA078916 has a second labeler, Alembic Pharmaceuticals Inc. (f149ecc1 v13, Jan 21, 2026, NDC 62332). That label is current. The stale label is the Alembic Limited (46708) listing. Wockhardt's ANDA has also passed to a holder whose label is current.

## Clinical significance

Under the superseded text, no adjustment is triggered at CrCl 50–59 mL/min. Between 10 and 50 mL/min the advice is a vague "half the dose or every 36–48 h … as indicated by clinical response".

Under the current reference text, for CrCl 30–60 mL/min the maximum dose is 20 mg once daily or 40 mg every other day for DU, GU and erosive esophagitis, and 20 mg once daily for GERD. The reason is CNS adverse reactions (§5.1: confusion, delirium, hallucinations, seizures) and a 2-fold or greater AUC increase.

The worst case is erosive esophagitis at 40 mg twice daily. In a patient with CrCl 50–59 the stale label allows 80 mg/day. The current label allows at most 20 mg/day, so the stale label permits 4 times the current maximum.

Under `rules/RULES.md` this is D9 lag on renal dosing in the permissive direction (S2/S3 band, with the renally-cleared modifier). It is a lag with a distinct cause, not an unexplained discrepancy.

## Repackagers carrying the stale text (25)

All 25 are listed in `stale_labels.csv` with their source NDCs.

| source | stale repackager labels | source's own label now |
|---|---|---|
| Carlsbad ANDA075805 (61442) | 11 | current (a8b5c855 v7) |
| Alembic Inc. ANDA078916 (62332) | 6 | current (f149ecc1 v13) |
| Teva ANDA075511 (0172) | 3 | current (4c6f4f9e v21) |
| Wockhardt ANDA075786 (64679) | 3 | stale legacy text (Wockhardt) |
| Dr. Reddy's ANDA075718 (55111) | 2 | current (06d286ce v8) |

Twenty-two of these are REPACKAGER_LAG of a source that is now current.

Two were republished recently with the old text:
- Apace Packaging 6632e0c2 v2, Nov 26, 2026
- NuCare 505d3c4c v7, Nov 05, 2026

One oddity: Lake Erie Medical b85f7b42 has the SPL version number 1111777777.

## Confidence

High.
- Every one of the 166 Rx tablet SPLs was classified from fresh XML, and the current and old texts never co-occur.
- The two stale originals were confirmed by history.json, by every archived version (Alembic) and by the rendered PDF.
- The reference change date comes from the RS label's archived versions, and the RLD supplement date agrees with it.

Caveats:
- Whether Wockhardt's product is still marketed is uncertain. Its NDCs are missing from the openFDA directory, so it is probably not marketed.
- Zydus Lifesciences 8c17f9e3 has no prescribing text to assess.
- The 25 repackager labels were checked against XML only, not against PDFs.

Artifacts:
- `stale_labels.csv` in this directory.
- Scratch at `/tmp/label-verify-famotidine/`: XMLs, `parsed.json`, `classes_all.json`, the reference versions in `ver/`, and scripts in `scripts/`. The PDFs were deleted.
