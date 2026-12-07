# Allopurinol oral tablets (T11): renal-dosing guidance, current vs superseded

Verified 2026-12-07. Status: hand-verified. Nothing has been posted or committed.
Data: `stale_labels.csv` in this directory. It lists all 56 stale SPLs: 2 original-manufacturer and 54 repackager.

## 1. Method

1. **Universe (fresh).** I fetched DailyMed `spls.json?drug_name=allopurinol` (db_published_date Dec 04, 2026), which returned 177 SPLs.
   - 4 are injections (Aloprim and generic allopurinol sodium for injection) and are excluded.
   - The other **173 are Rx oral tablets**. This set matches the ingest file `/tmp/label-run/labels.jsonl.gz` exactly: same setids and same versions, with nothing missing in either direction.
   - For each of the 173 I downloaded the current SPL XML (`/spls/<setid>.xml`) and `ndcs.json`, keeping to ≤2 req/s.
2. **Original vs repackager.** A label is classified as a repackager when any of the following holds:
   - the SPL declares source NDCs (`asEquivalentEntity`), which applies to 149 labels;
   - the labeler's own establishment operations are REPACK/RELABEL;
   - the ingest repackager signals say so.

   The ingest file's classification was kept, with one change. **H. J. Harkins (5e218569)** was moved from "original" to "repackager". It declares no source NDC, but its only establishment is H. J. Harkins with operations manufacture/repack/relabel, and it carries NDA018877, which is held by Watson/Actavis.

   Result: **23 original labels and 150 repackager labels.** "Original" includes application holders and private-label distributors that hold their own NDC labeler code and declare no source NDC, e.g. Rising, Arise, Heritage, NorthStar and AvPAK. These are marked in the table.
3. **Text classification.** The renal text was parsed from each SPL's XML, with tables rendered row by row.
   - CURRENT means the gout eGFR table rows are present: `> 30 to 60 mL/minute | 50 mg daily`, `> 15 to 30 | 50 mg every other day`, `5 to 15 | 50 mg twice weekly`, `< 5 | 50 mg once weekly`. All four rows were confirmed in all 117 CURRENT labels.
   - STALE means the sentence "creatinine clearance of 10 to 20 mL/min, a daily dosage of 200 mg … is suitable" is present.
   - No label contained both texts.
   - One Direct_Rx label (426262e6) prints the table as untagged lines. I read it by hand and it is CURRENT.
4. **Hand verification.** For the 2 stale original labels, plus the reclassified H. J. Harkins label, I downloaded the rendered DailyMed PDF (`downloadpdffile.cfm?setId=`), extracted the text page by page and quoted the stale text. The PDFs were deleted afterwards.
5. **Marketed status.** For each stale label I collected three things:
   - the SPL `marketingAct` status;
   - `ndcs.json`;
   - a lookup of each own product NDC in the FDA NDC Directory, via the openFDA `drug/ndc` endpoint (export 2026-12-04).

   To check that the lookup works, I ran it on two labels with known current listings: Indoco 14445-170 and Rising 16571-883 were both found, listed to 2027-12-31.

## 2. Reference change: Zyloprim (NDA016084)

- **Current holder and labeler.** The Orange Book applicant for NDA016084 is **CASPER PHARMA LLC** (RLD).
  - DailyMed has no current SPL titled ZYLOPRIM from Casper.
  - The current NDA016084 SPL is **Rising Pharma Holdings, "Allopurinol tablet", setid 30ad5ba2-1cef-4933-b104-0597f6a2aaa2**. Its tablets are engraved "ZYLOPRIM 100/200/300".
  - Rising versions 1–4 say "Manufactured by: Casper Pharma Private Limited … Distributed by: Rising Pharma Holdings" (v1/v2 also name Casper Pharma LLC, East Brunswick, NJ).
  - Version 5 names Cohance Lifesciences as the manufacturing establishment.
  - **Confirmed:** Rising is the distributor of the NDA016084 (Casper) product.
- **When the change was approved.** Drugs@FDA (openFDA `drugsfda`) shows NDA016084 **S-048/S-051/S-052 (labeling), approved 2023-09-21**.
  - Label: https://www.accessdata.fda.gov/drugsatfda_docs/label/2023/016084s048s051s052lbl.pdf ("Revised: 9/2023", Reference ID 5247946).
  - Its section 2.6 contains Table 1, quoted below.
  - The FDA NDC Directory gives Rising 16571-883 a marketing start of 20230921, the same day.
- **DailyMed history** (`/spls/30ad5ba2-…/history.json`). Each version's zip was downloaded and read.

  | version | published | effective | renal text |
  |---|---|---|---|
  | 1 | Oct 12, 2022 | — | old CrCl sentence (D&A) |
  | 2 | Mar 31, 2023 | 20230223 | old CrCl sentence (D&A) |
  | **3** | **Oct 04, 2023** | 20230925 | **first version with the eGFR tables (PLR, section 2.6)** |
  | 4 | Dec 19, 2023 | — | eGFR tables |
  | 5 | Jun 05, 2026 | 20260521 | eGFR tables (current) |

- **Reference change date.** I used **2023-09-21**, the Drugs@FDA approval. RULES L7 gives the approval date precedence over the DailyMed date. The first DailyMed publication was 2023-10-04, only 13 days later, so lag figures barely depend on the choice.
- **Current text** (Rising v5, section 2.6, Table 1, "Recommended Initial Dosage in Adult Patients with Gout"): eGFR > 60 mL/minute: no dosage modification; > 30 to 60: 50 mg daily; > 15 to 30: 50 mg every other day; 5 to 15: 50 mg twice weekly; < 5: 50 mg once weekly. "The maximum dosage that should be used in patients with various levels of renal impairment is not defined at different eGFR levels."
  - Table 2, for hyperuricemia associated with cancer therapy, still reads: eGFR > 20 to 60: no modification; 10 to 20: 200 mg/day; < 10: 100 mg/day; on dialysis: 50 mg q12h or 100 mg q24h.
  - Section 2.3: "In patients with renal impairment the initial dosage is 50 mg orally daily…".
- **Superseded text** (Rising v1/v2 and older generics, DOSAGE AND ADMINISTRATION): "With a creatinine clearance of 10 to 20 mL/min, a daily dosage of 200 mg of allopurinol is suitable. When the creatinine clearance is less than 10 mL/min, the daily dosage should not exceed 100 mg. With extreme renal impairment (creatinine clearance less than 3 mL/min) the interval between doses may also need to be lengthened."

## 3. Original-manufacturer labels: 23 total, 21 current, 2 stale

**Current (21).** Each has the eGFR table in section 2.6:
- Accord 682dd8b8 v14
- Actavis 0591 (NDA018832/018877) a80fe56f v17
- Aurobindo 311ca755 v2
- AvPAK* 5d330416 v1
- Camber* 60750373 v4
- Chartwell cdc3f33b v3
- Dr. Reddy's 19a138b8 v15
- Florida Pharm. Products* 815af471 v5
- Harman 0780dc78 v2
- Heritage* ad6950d4 v8
- Indoco* 48a9a6c3 v2
- Leading* f2e8b7fc v11
- Mylan bdbf5ad4 v20
- NorthStar* 95a1ca8c v5
- Par 0603 fbac3b4f v36
- Rising* (NDA016084, reference) 30ad5ba2 v5
- Sun fd8f8b8b v11
- Unichem e3face45 v11
- XLCare* fc7973c8 v1
- Zydus Lifesciences 9232f484 v6
- Zydus USA 8b926e62 v6

(\* = labeler is not the Orange Book applicant; private-label distributor with its own NDC labeler code and no source NDC.)

**Stale (2).** The lag in years is analysis date 2026-12-07 minus the reference change 2023-09-21 = 1,173 days, which is **3.21 y (LAG_LONG)**. "Predates change" is the reference change date minus the label's current version date.

| labeler | setid | version | published (effective) | application | section | decisive quote (XML = PDF) | PDF page | lag (y) | predates change (y) | marketed? |
|---|---|---|---|---|---|---|---|---|---|---|
| Prometheus Laboratories Inc. ("ZYLOPRIM") | 342832b5-1a32-4bea-bc49-ab0fd152154e | 2 | 2009-12-16 (20091130) | NDA016084 (the RLD's own application; holder now Casper) | DOSAGE AND ADMINISTRATION (non-PLR, unnumbered) | "With a creatinine clearance of 10 to 20 mL/min, a daily dosage of 200 mg of ZYLOPRIM is suitable. When the creatinine clearance is less than 10 mL/min, the daily dosage should not exceed 100 mg. With extreme renal impairment (creatinine clearance less than 3 mL/min) the interval between doses may also need to be lengthened." | p9 of 13 (PDF footer "Revised: 11/2009") | 3.21 | 13.76 | **Doubtful.** ndcs.json lists 3 NDCs (65483-991-10, 65483-993-10, 65483-993-50), and the SPL marketingAct says "active". Neither product NDC (65483-991, 65483-993) is in the FDA NDC Directory. This is a legacy SPL from a former NDA holder that was never retired. |
| Arise Pharmaceuticals LLC (distributor; "Manufactured by: Indoco Remedies Ltd.") | 41b98a30-befb-42af-b7c9-a9d5efe451e1 | 1 | 2020-03-16 (20191209) | ANDA204467 (OB applicant REGCON HOLDINGS LLC) | DOSAGE & ADMINISTRATION (non-PLR, unnumbered) | "With a creatinine clearance of 10 to 20 mL/min, a daily dosage of 200 mg of allopurinol tablets is suitable. When the creatinine clearance is less than 10 mL/min, the daily dosage should not exceed 100 mg. With extreme renal impairment (creatinine clearance less than 3 mL/min) the interval between doses may also need to be lengthened." | p11 of 16 (PDF footer "Revised: 12/2019") | 3.21 | 3.52 | **Doubtful.** ndcs.json lists 6 NDCs (69967-008-01/-02/-03, 69967-009-01/-02/-03), and the SPL marketingAct says "active". Neither product NDC (69967-008, 69967-009) is in the FDA NDC Directory. Every other label under ANDA204467 is current: Indoco 48a9a6c3 v2 (2025-08-25), Heritage, NorthStar, AvPAK, Florida. |

Notes on the two stale labels:
- Both were consistent with the RLD when they were published. The RLD changed after their last version, so both are **RLD lag, not drafting errors**.
- Neither label has published a version since the change, so L4 (+UNCERTAIN) does not apply.
- Both have the CrCl-based text in the old non-PLR format. They have no eGFR table and no 50 mg renal-impairment starting dose.
- The rendered PDFs show exactly the XML text. Neither PDF contains "eGFR".
- Neither label's NDCs appear in the current FDA NDC Directory. That suggests the listings are not current, but it does **not** prove the products are off the market. DailyMed still shows both SPLs as live labels.

## 4. Repackager labels with the stale text: 54 of 150

- 49 of the 54 inherit from a source application whose current original label carries the eGFR table, which makes them REPACKAGER_LAG (R2). Those sources include Actavis 0591, Par 0603, Sun 53489, Accord 16729, Mylan 0378, Dr. Reddy's 55111, Unichem 29300, Heritage 23155, NorthStar 16714-577, Camber 31722 and Zydus 70710.
- 5 have no source label on DailyMed:
  - IPCA 63304 (ANDA090637), via State of Florida DOH and Blenheim
  - 60429 (ANDA071587), via Aphena eeb51b29
  - NorthStar 16714-042 (ANDA078253, OB not marketed), via NuCare d5801a33
  - H. J. Harkins 5e218569 (NDA018877, no source NDC declared). Its PDF was checked: the stale sentence is on p9, footer "Revised: 11/2017".
- 24 of the 54 have at least one own product NDC still in the FDA NDC Directory. These are the stale texts most likely to reach patients now. Repackagers among them include Aphena, Proficient Rx, Bryant Ranch, A-S Medication, NuCare, Direct_Rx, Redpharm, Advanced Rx and Coupler.
- 10 of the 54 were published on or after 2023-09-21 and still carry the old text:
  - Bryant Ranch 7003e410 v13 (2024-05-24)
  - NuCare 44bcc8df v7 (2024-08-15)
  - A-S Medication 869e09f7 and d9a20bf5 (2024-10-23; sourced from Camber, whose own label is current)
  - Advanced Rx ec09fbcf (2025-01-01)
  - Redpharm 0a22fa72 (2025-01-24)
  - NuCare faf55184 (2025-02-06)
  - Direct_Rx f3bd5852 and f6c83ee9 (2026-03-09)
  - Coupler 65171cf0 (published 2026-05-25, effective 20180418)
- Labelers with the most stale labels: Aphena (13), A-S Medication (5), NuCare (7 across two name spellings), Proficient Rx (4) and Direct_Rx (4).
- Repackager decisive quotes come from XML text only. Their PDFs were not individually checked, apart from H. J. Harkins.

## 5. Clinical significance (stated cautiously)

The stale text has no renal dose reduction above a CrCl of 20 mL/min, and for CrCl 10–20 mL/min it calls **200 mg/day "suitable"**. For gout, the current RLD instead recommends:
- an **initial 50 mg daily** at eGFR > 30–60;
- **50 mg every other day** at > 15–30;
- **50 mg twice weekly** at 5–15;
- **50 mg once weekly** below 5;

with slow titration (50 mg/day steps every 2–4 weeks) to lower the risk of drug-induced serious adverse reactions. The current label cross-references Warnings section 5.1 and 5.3.

Two caveats limit this comparison:
- The 2023 values are *initial* doses with titration, and the 200 mg figure is an older all-indication statement. The two are therefore not strictly like-for-like.
- The 200 mg/day at 10–20 value survives unchanged in the current label's **Table 2 (cancer-therapy hyperuricemia)**.

The meaningful gap is therefore **gout patients with CKD**. Under the stale text, a patient with CrCl 20–60 gets no reduction and a patient with CrCl 10–20 gets 200 mg/day. The current label starts these patients at 50 mg daily, or 50 mg every other day or less. This is the RULES D4d metric change (CrCl → eGFR) plus a missing initial-dose reduction band (D4a). The ingest audit graded it S2.

## 6. Confidence and limitations

**High** confidence on:
- the counts;
- the reference change (Drugs@FDA approval 2023-09-21, plus the DailyMed version-by-version diff, v2 old → v3 new);
- the two stale original texts. Both were hand-verified in the rendered PDF, page cited.

**Moderate** confidence on the original-vs-repackager boundary. Private-label distributors (Arise, Heritage and others) are counted as originals. Harkins is counted as a repackager.

**Low** confidence on "still marketed". DailyMed still shows both labels with active marketing status, but their NDCs are absent from the FDA NDC Directory. That points to lapsed listings, but nothing here confirms market withdrawal.

Neither stale original label is a claim of manufacturer error. Both are lag on labels with no revision since the RLD change. The Prometheus SPL in particular is a legacy SPL from a former holder of the RLD application, and responsibility for retiring it is unclear.

I did not check every version of NDA016084 through Drugs@FDA. The 2022 S-049 label PDF from FDA was empty or unreadable, so the "before" state rests on Rising v1/v2 in DailyMed.

Scratch data is in `/tmp/label-verify-allopurinol/` (XML, ndcs, history, scripts). All PDFs have been deleted.
