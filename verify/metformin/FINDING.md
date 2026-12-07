# Metformin HCl immediate-release oral tablets: stale renal-dosing text (SCr → eGFR, 2016/2017)

Verification date: 2026-12-07. Scope: Rx, single-ingredient metformin HCl IR tablets (TABLET / TABLET, FILM COATED / TABLET, COATED; SPLs that list IR and ER products together are included). Nothing was posted, committed or sent anywhere.

## 1. Bottom line

| | count |
|---|---|
| Current DailyMed SPLs in scope | 280 (after 7 exclusions, see §2) |
| Original-manufacturer / own-label SPLs | 41 |
| — current eGFR guidance (all 4 criteria) | 30 |
| — **stale (serum-creatinine guidance, no eGFR text at all)** | **10** |
| — not assessable (SPL has no prescribing-information text) | 1 (Zydus Lifesciences 5043d03e v14, ANDA203686) |
| Repackager / relabeler SPLs | 239 |
| — stale (SCr only, no eGFR) | **69** |
| — mixed (eGFR guidance added but SCr contraindication kept) | 3 |
| — partial (eGFR thresholds present, "at least annually" missing) | 5 (not counted as stale) |
| — current | 161 |
| — no renal text in SPL | 1 |

Of the 10 stale original labels, **2 are still marketed** (product NDCs listed in the FDA NDC Directory, SPL marketing status active). One of them, Ascend 2d98aea3, sits under ANDA090564, the reference-standard application itself, and 27 of the 69 stale repackager SPLs name it as their source. The other 8 are legacy SPLs (2006–2013) whose NDCs are no longer in the NDC Directory. They are probably orphaned listings, not products on the market.

## 2. Method

1. **Enumeration (fresh, DailyMed v2, ≤2 req/s).** `spls.json?rxcui=` for the three IR SCDs (861004 1000 mg, 861007 500 mg, 861010 850 mg), plus `spls.json?drug_name=metformin`, `drug_name=metformin hydrochloride` and `title=metformin` (566 distinct setids including ER and combinations). I kept single-ingredient, non-ER tablet titles and unioned them with the 274 metformin records in `/tmp/label-run/labels.jsonl.gz`. That gave 287 candidates, and every candidate's `/spls/<setid>.xml` was fetched.
   - The fresh fetch found 13 setids that are not in the ingest, mostly Bryant Ranch, A-S Medication and others published in Dec 2026, plus Unyter.
   - Exclusions (7):
     - 5 SPLs under ANDA209313 (Granules b857eccf, Quallent ff196435, A-S Medication c6fddb05, Aphena 5c10eaa2, NuCare e2c52c13). The product name is "Metformin ER" and the text is extended-release, but the form is coded "TABLET".
     - 2 Physician Therapeutics KIT SPLs (0569d5d5, 63f7ac0f). These co-package metformin with a medical food, are not tablet SPLs, and carry stale text.
2. **Original vs repackager.** An SPL counts as a repackager/relabeler if any of these holds: an establishment operation is REPACK or RELABEL, the product has a source NDC (`asEquivalentEntity`), or the ingest flagged it as a repackager. Everything else is "original". That covers the ANDA holder, its affiliates, and own-label distributors whose SPL lists the manufacturer's establishment, e.g. Quallent, Westminster, Method, Lifsa, Metcure, Megalith, Mullan, Precision Dose, New Horizon Rx. In each original SPL, the ANDA number and the labeler's own NDC labeler code are checked against the Orange Book applicant (ingest `ob.applicant`). The full per-SPL table is in `all_labels.csv`.
3. **Renal text classification.** Regexes were run on the full SPL XML text for four criteria:
   - (A) contraindicated at eGFR < 30
   - (B) initiation not recommended at eGFR 30–45
   - (C) obtain eGFR at least annually
   - (D) reassess benefit/risk if eGFR falls below 45

   They were also run for the superseded markers "serum creatinine levels ≥1.5 mg/dL [males], ≥1.4 mg/dL [females]" and "abnormal creatinine clearance". All 41 original labels were then read section by section (quotes in §4). Every stale original was checked by hand in the DailyMed-rendered PDF (§5).
4. **Dating.** `history.json` for the RLD, the RS and every original label; DailyMed label archives (`/dailymed/archives/`) for the content of older RLD/RS versions; Drugs@FDA (openFDA `drugsfda`) for supplement approvals. Marketing status comes from the SPL `marketingAct` element and from the openFDA NDC Directory (`/drug/ndc.json`). `ndcs.json` returns NDCs for every SPL, including the 2006 ones, so it only shows what the SPL lists and is not evidence of marketing.

## 3. Reference change

- **FDA Drug Safety Communication, 4-8-2016**, "FDA revises warnings regarding use of the diabetes medicine metformin in certain patients with reduced kidney function":
  https://www.fda.gov/drugs/drug-safety-and-availability/fda-drug-safety-communication-fda-revises-warnings-regarding-use-diabetes-medicine-metformin-certain (legacy URL https://www.fda.gov/drugs/drugsafety/ucm493244.htm redirects to it).
  - fda.gov returned 404 to this automated client, so the text was read from the Wayback snapshot of 2026-02-12 (`web.archive.org/web/20260212044025/...`).
  - The snapshot carries "Safety Announcement [4-8-2016]" and the four recommendations ("contraindicated in patients with an eGFR below 30 mL/minute/1.73 m2", "Starting metformin in patients with an eGFR between 30-45 … is not recommended", "eGFR at least annually", "falls below 45 … assess the benefits and risks").
- **RLD:** Glucophage NDA020357 (EMD Serono / formerly BMS). All strengths are DISCN and RS=No in Drugs@FDA.
  - The eGFR language was approved under **S-039 (Prior Approval sNDA received 2016-05-06), approval letter dated 04/05/2017**. The letter cites the 505(o)(4) notification of April 8, 2016 (https://www.accessdata.fda.gov/drugsatfda_docs/appletter/2017/020357Orig1s037s039,021202Orig1s021s023ltr.pdf). The approved label (https://www.accessdata.fda.gov/drugsatfda_docs/label/2017/020357s037s039,021202s021s023lbl.pdf) reads: "Severe renal impairment (eGFR below 30 mL/min/1.73 m2)"; "Initiation … is not recommended in patients with eGFR between 30-45"; "Obtain an eGFR at least annually"; "whose eGFR falls below 45 … assess the benefit and risk of continuing therapy."
  - DailyMed Glucophage setid `4a0166c7-7097-4e4a-9036-6c9a60d08fc6` (archived): history.json lists v8 2015-06-24, v10 2017-02-21, v11 **2017-05-08**, v12 2017-06-16, and so on up to v18 2019-12-26. v11 (archiveid 261291, "Revised: 5/2017") is the earliest archived version. It carries the eGFR contraindication and no SCr cut-off. v10 is not archived and predates the approval, so **v11 (published 2017-05-08) is the first DailyMed RLD version with eGFR language**. That rests on the approval date; v10's content was not seen.
- **RS: ANDA090564 (Granules India) is confirmed.** In Drugs@FDA, the 1 GM product has reference_standard=Yes. Labeling supplements are S-13 (approved 2017-08-14) and S-15 (2019-02-22). The content of S-13 was not available, so it is unverified but is likely the eGFR update.
  - The RS's own DailyMed history cannot date the change. The RS setid `8cd5555c-f6b2-28d8-e053-2a95a90a5f1e` starts at v1 on 2019-07-05, and the companion Granules Pharmaceuticals setid `2387a618` history starts at v3 on 2019-07-31.
  - Every archived RS version already has the eGFR text: 2387a618 v3–v6 and 8cd5555c v10–v14.
  - Current RS v15 (2026-06-30), §2.3: "Metformin hydrochloride tablets are contraindicated in patients with an estimated glomerular filtration rate (eGFR) below 30 mL/minute/1.73 m2." / "Initiation … in patients with an eGFR between 30 to 45 mL/minute/1.73 m2 is not recommended." / "In patients taking metformin hydrochloride tablets whose eGFR later falls below 45 mL/min/1.73 m2, assess the benefit risk of continuing therapy." §5.1: "Obtain an eGFR at least annually in all patients taking metformin hydrochloride tablets."
- **Reference change date used for lag: 2017-04-05** (RLD approval). Lags against the DSC date (2016-04-08) are also given in the CSV.

## 4. Stale original-manufacturer labels (all 10 checked by hand against the PDF)

Every row carries the same decisive sentence in CONTRAINDICATIONS (old non-PLR format). The quote below is verbatim from the DailyMed PDF, and spacing around ≥ varies by label: **"[Metformin hydrochloride tablets are contraindicated in patients with:] Renal disease or renal dysfunction (e.g., as suggested by serum creatinine levels ≥1.5 mg/dL [males], ≥1.4 mg/dL [females] or abnormal creatinine clearance) …"**. No label in the table contains the string "eGFR" anywhere in the PDF.

"Lag" means the current version's published date minus 2017-04-05. A negative value means the label predates the change and was never updated. As of 2026-12-07 every row has gone 9.67 years without an update since the RLD change.

| labeler | setid | ver | published | application | PDF page of CI quote | lag (yr) | marketed? |
|---|---|---|---|---|---|---|---|
| PuraCap Laboratories dba Blu Pharmaceuticals | 5c2581e3-2b30-4da5-8bed-228173ca20d2 | 4 | 2019-01-07 (Revised 1/2019) | ANDA075965 (Epic Pharma) | p7 | **+1.76** | **YES**, NDCs 24658-790/791/792 in NDC Directory (exp 2026-12-31); SPL marketing active since 2016-04-01 |
| Ascend Laboratories | 2d98aea3-35ba-447a-b88f-a5a20b612b2f | 1 | 2017-02-08 (Revised 2/2017) | **ANDA090564 (the RS application, Granules)** | p9 | −0.15 | **YES**, NDCs 67877-561/562/563 in NDC Directory (exp 2026-12-31); SPL marketing active since 2017-02-06 |
| New Horizon Rx Group | 158b9adb-744f-41fd-a12d-52d5156961a3 | 3 | 2013-12-31 (Rev. 11/13) | ANDA090564 (Granules) | p6 | −3.26 | unclear/likely no (SPL marketing "active", NDC 58517-040 not in NDC Directory) |
| Zydus Pharmaceuticals (USA) | ed03e4ec-311e-4a63-b7fa-cb4258b4b5fb | 4 | 2011-05-17 (Revised 5/2011) | ANDA077064 (Zydus) | p5 | −5.89 | unclear/likely no (68382-028/029/030 not in NDC Directory) |
| Cadila Healthcare | 08acf5ac-bd95-46db-b183-efb3203bf6a4 | 3 | 2010-03-22 (Revised 3/2010) | ANDA077064 (Zydus) | p5 | −7.04 | unclear/likely no (65841-028/029/030 not in NDC Directory) |
| Caraco Pharmaceutical Laboratories | 542c7f49-abdc-4937-bca2-f51c553c5286 | 2 | 2008-11-14 (Revised 9/2008) | not stated (legacy SPL) | p9 | −8.39 | likely no (no marketing element; NDCs not in Directory) |
| Dr. Reddy's Laboratories | 468af59b-81e9-4876-9903-eacaecd28b3b | 2 | 2007-11-30 (Revised 0407) | not stated (legacy SPL) | p8 | −9.35 | likely no |
| Provident Pharmaceutical | 99eb1a81-8472-4cfb-bad8-739636ab5bec | 1 | 2007-05-17 (Revised 07/03) | not stated (legacy SPL) | p7 | −9.89 | likely no |
| Actavis Elizabeth | a3878e6a-abb9-4994-8d5a-ea4dc2e85226 | 1 | 2007-04-13 (Revised 3/2007) | not stated (legacy SPL) | p6 | −9.98 | likely no |
| Watson Laboratories | a757f9f8-a925-4e47-9b83-131cccf8e470 | 1 | 2006-08-29 (Revised 4/2006) | not stated (legacy SPL) | p7 | −10.60 | likely no |

More stale text in the two marketed labels, verbatim from the PDFs:
- Ascend 2d98aea3:
  - p10, WARNINGS/Lactic acidosis: "patients with serum creatinine levels above the upper limit of normal for their age should not receive Metformin Hydrochloride Tablets USP."
  - p11, PRECAUTIONS/Monitoring of renal function: "Before initiation of Metformin Hydrochloride Tablets USP therapy and at least annually thereafter, renal function should be assessed and verified as normal. … Metformin Hydrochloride Tablets USP discontinued if evidence of renal impairment is present."
  - p2: "should not be initiated in patients ≥80 years of age unless measurement of creatinine clearance demonstrates that renal function is not reduced".
- PuraCap/Blu 5c2581e3: the same sentences on p9 and p2.

Current originals (30): every one contains all four eGFR criteria. Most are in PLR §2.3, §4 and §5.1, and the per-label quotes are in `/tmp/label-verify-metformin/data/quotes_orig.json` (scratch). Mullan 082b4de9 and a few others were missed by the regex only because of "1.73 m 2and 45" spacing and were checked by reading.

## 5. Repackager labels with stale text

- 69 repackager SPLs carry the SCr-only text.
  - By application: ANDA090564 34, ANDA075967 9, ANDA077095 5, ANDA077064 5, ANDA091184 4, ANDA077880 3, others 1–2 each.
  - By source setid recorded in the ingest: **27 come from Ascend 2d98aea3** (the stale RS-application label above). 5 cite Aurobindo 4ac6d01a, 4 Ascend 0ff1ba75, 4 Zydus ed03e4ec, 2 Golden State f86bda10, 2 Zydus c82a10fa and 1 Amneal b090b18b, and these sources are now current, so those copies are repackager lag. 24 have no recorded source.
  - Ten of the 69 were published in 2026, e.g. PD-Rx, QPharma, Unit Dose Solutions, Northwind, Proficient Rx, RemedyRepack.
- 3 repackager SPLs are "mixed": Contract Pharmacy Services-PA 59a485b1, RPK 69517af8 and Medsource 7176a5f6, all ANDA090564 and old format. They add the eGFR guidance under PRECAUTIONS and DOSAGE AND ADMINISTRATION but keep the SCr contraindication, so the label contradicts itself.
- 5 repackager SPLs are "partial". They have eGFR <30, 30–45 and <45 but say "periodically thereafter" without "at least annually": Preferred e1ebb146, 0f251f2c and ca71c133 (ANDA209882), and Proficient 5f243894 and d51f3618 (ANDA090564). They are not counted as stale.

## 6. Confidence and caveats

- **High** that the 10 originals carry superseded SCr-based renal guidance and no eGFR text. Each was regex-flagged, read in the SPL XML, and confirmed in the DailyMed PDF (page given).
- **High** for the RLD change date: approval letter 04/05/2017; first DailyMed version with eGFR is v11 of 2017-05-08. **Medium** for the RS: the RS's DailyMed setids begin in 2019 already updated, so its own change is dated only by the Drugs@FDA labeling supplement S-13 (2017-08-14), whose content was not seen.
- **Marketed status:** only Ascend 2d98aea3 and PuraCap/Blu 5c2581e3 are positively marketed. A finding against the other 8 is about stale DailyMed listings, which their labelers have not retired, not about product in the supply chain.
- Ascend 2d98aea3 is labeled under ANDA090564 (Granules). Ascend's NDC labeler code is 67877, and its other metformin SPLs (0ff1ba75 under ANDA091184/206145 and 8c7835fa under ANDA213320) are current. Because Ascend is the distributor and Granules the applicant, responsibility for the stale text is shared or uncertain. Keep the wording neutral and say "the DailyMed SPL displays…".
- Own-label distributors are counted as "original" because their SPLs carry no source NDC and no repack operation. New Horizon Rx Group 158b9adb is the weakest of these classifications.
- The regex pass undercounts "current" when PDF/SPL spacing splits "1.73 m 2" (one repackager, AHP dd54d30b, was corrected by hand). Stale and mixed calls need an explicit SCr string, so they are not affected.

Files: `FINDING.md`, `stale_labels.csv` (10 rows), `all_labels.csv` (all 287 candidates with class and renal-text verdict).
