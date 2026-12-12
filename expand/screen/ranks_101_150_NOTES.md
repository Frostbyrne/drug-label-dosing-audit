# Screening notes, ranks 101-150 (screen_3)

Screened 2026-12-10/12. Sources: openFDA drugsfda (ANDA/RLD/RS), FDA SrLC database (searched by drug, detail pages parsed incl. underlined additions), Drugs@FDA label PDFs (pdftotext) and DailyMed history.json + getFile archived zips. Regexes are applied case-insensitively to whitespace-normalised text. Counts are the DailyMed `spls.json?drug_name=` total (upper bound: includes all forms, OTC, combinations).

## Excluded / no qualifying change
Ineligible: 101 loratadine (OTC only), 106 Trelegy (no ANDA), 108 acetaminophen (oral OTC; Rx only IV, no qualifying change), 110 thyroid (unapproved), 122 insulin degludec and 125 adalimumab (biologics), 150 Breo (no ANDA).

Eligible but no qualifying change on/before 2024-12-10 (SrLC + Drugs@FDA reviewed; details in CSV notes): 103, 107, 109, 111, 113, 114, 118, 120, 121, 123, 124, 126, 128, 130, 136, 137, 139, 140, 141, 142, 143, 146, 148, 149. Note: clindamycin (BW 2026-09-01), atomoxetine (BW/CI 2026-06-29), progesterone (CI 2026-02-12) and valacyclovir (CI 2025-11-12) have changes AFTER the cutoff.

## 112 Naproxen — naproxen-1 (boxed, 2016-05-09, NDA017581 S-112)
- Pre (Drugs@FDA label 2013-03-22 S-111): boxed "Cardiovascular Risk: NSAIDs may cause an increased risk of serious cardiovascular thrombotic events, myocardial infarction, and stroke, which can be fatal. This risk may increase with duration of use."
- Post (2016-05-09 S-112; SrLC text): "Nonsteroidal anti-inflammatory drugs (NSAIDs) cause an increased risk of serious cardiovascular thrombotic events, including myocardial infarction and stroke, which can be fatal. This risk may occur early in treatment and may increase with duration of use."
- Markers validated on 9 RLD PDFs 2006–2021 (see CSV). SUPERSEDED is removed text (strong).

## 144 Dexmethylphenidate — dexmethylphenidate-1 (boxed, 2023-10-13)
- Pre (Focalin 2021-06-26 S-29 / XR S-39): boxed "WARNING: ABUSE AND DEPENDENCE ... CNS stimulants ... have a high potential for abuse and dependence"; pre-2019 old-format Focalin: "DRUG DEPENDENCE: Focalin should be given cautiously to patients with a history of drug dependence or alcoholism".
- Post (2023-10-13 S-31/S-41): "WARNING: ABUSE, MISUSE, AND ADDICTION ... high potential for abuse and misuse, which can lead to the development of a substance use disorder, including addiction..."
- Validated on 28 RLD PDF versions (CSV).

## 117 Levetiracetam — levetiracetam-1 (contraindication, 2017-04-24, S-99)
- Pre (Keppra 2016-10-26 S-96): "4 CONTRAINDICATIONS None."
- Post (2017-04-24 S-99): "4 CONTRAINDICATIONS KEPPRA is contraindicated in patients with a hypersensitivity to levetiracetam. Reactions have included anaphylaxis and angioedema [see Warnings and Precautions (5.4)]."
- Caveat: pre-PLR (≤2009) labels had an older hypersensitivity CI wording; they match neither marker.

## 115 Esomeprazole — esomeprazole-1 (interaction CI, 2021-08-25, S-56)
- SrLC: "4 Contraindications — Newly added information: Proton pump inhibitors (PPIs), including NEXIUM, are contraindicated in patients receiving rilpivirine-containing products [see Drug Interactions (7)]."
- Pre-change RLD labels (2012–2020-11-27) never mention rilpivirine; post labels do (highlights "Patients receiving rilpivirine-containing products. (4, 7)").

## 105 EE/norgestimate — norgestimate-1 (interaction CI, 2017-08-09)
- SrLC (Ortho-Cyclen S-58): CI addition "Use of Hepatitis C drug combinations containing ombitasvir/paritaprevir/ritonavir, with or without dasabuvir, due to the potential for ALT elevations"; W&P 5.3 newly added; DI 7.4 "Do not co-administer...".
- Post RLD highlights (2017-08-09): "Co-administration with Hepatitis C drug combinations containing ombitasvir/paritaprevir/ritonavir, with or without dasabuvir (4)". Pre (2015-05-01) RLD and Sprintec v7 (2016-08-19) lack "ombitasvir".

## 135 SMX-TMP — sulfamethoxazole-trimethoprim-1 (interaction CI, 2021-04-30)
- SrLC raw HTML underlines only "the following situations:" and "concomitant administration with dofetilide (see PRECAUTIONS)." in the CI list.
- RLD PDFs before 2021 contain no "dofetilide"; S-83 (2021-04-30): "...severe renal insufficiency when renal function status cannot be monitored; concomitant administration with dofetilide (see PRECAUTIONS)."

## 127 Sitagliptin — sitagliptin-1 (renal, 2018-02-09, S-42)
- Pre (Januvia 2017-08-10 S-40, D&A 2.2): "For patients with moderate renal insufficiency (CrCl greater than or equal to 30 to less than 50 mL/min, approximately corresponding to serum creatinine levels of greater than 1.7 to less than or equal to 3.0 mg/dL in men ...) the dose of JANUVIA is 50 mg once daily."
- Post (2018-02-09 S-42): "Dosage adjustment is recommended for patients with eGFR less than 45 mL/min/1.73 m2 ... eGFR greater than or equal to 30 mL/min/1.73 m2 to less than 45 mL/min/1.73 m2: 50 mg once daily; eGFR less than 30 ...: 25 mg once daily". SrLC W&P 5.3 also revised to eGFR.

## 133 Irbesartan — irbesartan-1 (interaction CI, 2012-09-12, S-60)
- Pre (Avapro 2012-01-18 S-58): CONTRAINDICATIONS "AVAPRO is contraindicated in patients who are hypersensitive to any component of this product." (no aliskiren anywhere).
- Post (2012-09-12 S-60): "... Do not co-administer aliskiren with AVAPRO in patients with diabetes (see PRECAUTIONS, Drug Interactions)." PLR 2016: "Co-administration with aliskiren in patients with diabetes. (4)"

## 132 Ketoconazole (oral tablets) — ketoconazole-1 (boxed + CI, 2013-07-25, S-40)
- Pre (RS-family DailyMed 8ca815a8 v2, 2011-10-07): boxed "WARNING When used orally, ketoconazole has been associated with hepatic toxicity, including some fatalities... Coadministration of terfenadine with ketoconazole tablets is contraindicated..."
- Post (Nizoral 2013-07-25 S-40): "WARNING: NIZORAL® Tablets should be used only when other effective antifungal therapy is not available or tolerated and the potential benefits are considered to outweigh the potential risks. Hepatotoxicity ..."; RS v4 2013-08-28 identical structure.

## 102 Warfarin — warfarin-1 (boxed added, 2006-10-04, S-102)
- Pre (Coumadin 2005-09-02 S-101): no boxed warning. Post (S-102): "WARNING: BLEEDING RISK ... COUMADIN can cause major or fatal bleeding..."

## 131 Pioglitazone — pioglitazone-1 (boxed added, 2007-08-14, S-31)
- Pre (Actos 2007-02-25 S-26): no boxed warning. Post (S-31): "WARNING: CONGESTIVE HEART FAILURE • Thiazolidinediones, including ACTOS, cause or exacerbate congestive heart failure..."

## 145 Methotrexate tablets — methotrexate-1 (boxed/CI, 2020-05-04, NDA008085 S-71)
- Pre (2018-03-15 S-68, old format): boxed "METHOTREXATE SHOULD BE USED ONLY BY PHYSICIANS WHOSE KNOWLEDGE AND EXPERIENCE INCLUDE THE USE OF ANTIMETABOLITE THERAPY ... METHOTREXATE SHOULD BE USED ONLY IN LIFE THREATENING NEOPLASTIC DISEASES, OR IN PATIENTS WITH PSORIASIS OR RHEUMATOID ARTHRITIS..."
- Post (2020-05-04 S-71, PLR): "WARNING: EMBRYO-FETAL TOXICITY, HYPERSENSITIVITY REACTIONS, and SEVERE ADVERSE REACTIONS ... Methotrexate Tablets is contraindicated in patients with a history of severe hypersensitivity reactions to methotrexate, including anaphylaxis"; RMC: Boxed Warning 5/2020, D&A 5/2020, CI 5/2020.
- RS Hikma d71b1856 switched at v13 (2020-06-30).

## 134 Hydroxychloroquine — hydroxychloroquine-1 (max dose, 2017-01-27)
- Pre (Plaquenil 2007-06-20 S-41; DailyMed RLD v2 2016-05-13): "Lupus erythematosus—Initially, the average adult dose is 400 mg (=310 mg base) once or twice daily. This may be continued for several weeks or months... For prolonged maintenance therapy, a smaller dose, from 200 mg to 400 mg (=155 mg to 310 mg base) daily will frequently suffice."
- Post (2017-01-27 S-37/45/47; RLD v3 2017-02-13): "Lupus Erythematosus The recommended adult dosage is 200 to 400 mg (155 to 310 mg base) daily, administered as a single daily dose or in two divided doses. Doses above 400 mg a day are not recommended."
- PLR 2021-05-03 S-53: "The recommended dosage is 200 mg given once daily, or 400 mg given once daily or in two divided doses."

## 119 Tadalafil
- tadalafil-1 (Cialis S-26, 2015-09-16): highlights "Administration with guanylate cyclase (GC) stimulators, such as riociguat (4.3)"; 2014-04-29 S-23 has no "riociguat".
- tadalafil-2 (Adcirca S-11, 2020-09-15): SrLC underlined additions in 4.1: "is contraindicated" and "Do not use nitrates within 48 hours of the last dose of ADCIRCA." Borderline vs §1.2 (dose-limiting interaction restriction stated in CI); flag for coordinator decision.

## 116 Mirtazapine / 147 Desvenlafaxine (linezolid / IV methylene blue CI)
- Remeron S-26 (2012-10-30): "Starting REMERON in a patient who is being treated with MAOIs such as linezolid or intravenous methylene blue is also contraindicated because of an increased risk of serotonin syndrome". Pre (2011-12-27 S-22) mentions linezolid only in PRECAUTIONS list ("such as tryptophan, triptans, linezolid, ...") -> marker uses "methylene blue".
- Pristiq S-34 (2012-12-07) highlights: "do not start PRISTIQ in a patient who is being treated with linezolid or intravenous methylene blue (4.2)". Pre (2012-03-07 S-30) lacks it.

## 138 Isosorbide (riociguat CI)
- Monoket S-24 (2014-10-02): "Do not use monoket in patients who are taking the soluble guanylate cyclase stimulator riociguat. Concomitant use can cause hypotension." Lannett NDA020215 label v1 (2012) lacks "riociguat"; v5 (2017) has it.
- Isordil S-52 (2015-01-14): "Do not use Isordil Titradose in patients who are taking the soluble guanylate cyclase stimulator riociguat." Pre-change not validated.

## 104 Budesonide/formoterol — budesonide-formoterol-1 (boxed removal, 2017-12-20, S-42)
- Pre (Symbicort 2017-09-11 S-41): "WARNING: ASTHMA-RELATED DEATH ... Long-acting beta2-adrenergic agonists (LABA)... increase the risk of asthma-related death".
- Post (S-42): no boxed warning; W&P 5.1 "Serious Asthma-Related Events – Hospitalizations, Intubations, Death". Removal-type change; coordinator to decide whether removals count.

## 129 Chlorthalidone — Thalitone 2019-09-17 S-17 added "anuria" to CI (SrLC underline). Not markable for the generic RLD family; listed for completeness.

## Amendment A2 update (2026-12-12)
- Added `tier` and `tier_reason` columns. H: naproxen-1, levetiracetam-1, esomeprazole-1, norgestimate-1, SMX-TMP-1, hydroxychloroquine-1, ketoconazole-1, irbesartan-1, warfarin-1, pioglitazone-1, tadalafil-1, mirtazapine-1, desvenlafaxine-1, isosorbide-1/-2, atomoxetine-1/-2. S: dexmethylphenidate-1 (class box restructure), methotrexate-1 (mostly PLR rewrite), tadalafil-2 (timing sentence). RELAX: sitagliptin-1 (CrCl<50 -> eGFR<45), budesonide-formoterol-1 (box removed). EXCLUDED: chlorthalidone-1.
- 2012–2015 window: for each no-change drug with NDA label PDFs in Drugs@FDA, consecutive 2009–2016 labels were diffed for sentences mentioning contraindications, boxed warnings, max dose, renal/hepatic dosing; hits were checked by regex across all versions. Each no-change row now states the window it covers. Rows marked "2012-2015 NOT covered" (methocarbamol, baclofen, norethindrone, cyanocobalamin, hydralazine, methylprednisolone, clobetasol) had no label PDFs in that window.
- New from the window check — atomoxetine (rank 143, previously "no change"): atomoxetine-1, CI pheochromocytoma (Strattera S-35, 2011-03-07); atomoxetine-2, CI severe cardiac or vascular disorders (S-40/42, 2013-08-05). Both validated on 16 Strattera PDFs (absent through 2010-07-29 / 2012-08-16; present from the change onward). Generic launch 2017, so few stale labels are expected.
- Checked and rejected: Imitrex 2013 PLR (the severe-hepatic CI was already there), Amaryl (sulfonamide CI present since 2005), Ditropan XL 2013 PLR ("should not exceed 30 mg" restates "maximum of 30 mg/day"), Macrobid 2013 (the hypersensitivity CI was already there).
