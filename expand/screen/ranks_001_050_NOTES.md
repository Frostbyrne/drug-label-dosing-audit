# Screening notes: ranks 1–50 (screen_1)

Screened 2026-12-10/12 under expand/PROTOCOL.md. Sources: FDA SrLC database (accessed directly, 2016+ entries), Drugs@FDA label PDFs/approval letters via openFDA drugsfda application_docs, DailyMed history.json + archived version zips. Regexes are Python `re`, applied case-insensitive to whitespace-normalized text (HTML entities unescaped). Nothing committed, nothing sent.

## Statin class contraindication change (atorvastatin-1, rosuvastatin-1, simvastatin-1)
FDA statin class labeling (2021-2023) replaced the liver contraindication and removed pregnancy/lactation contraindications.
- **Lipitor NDA020702**, pre: S-77 label (2020-11-16) CONTRAINDICATIONS: "Active liver disease, which may include unexplained persistent elevations in hepatic transaminase levels (4)". Post: S-79 (approved 2022-12-07, https://www.accessdata.fda.gov/drugsatfda_docs/label/2022/020702Orig1s079correctedlbl.pdf): "Acute liver failure or decompensated cirrhosis (4). Hypersensitivity to atorvastatin or any excipient in LIPITOR (4)." SrLC S-79 lists "4 Contraindications ... Acute liver failure or decompensated cirrhosis". DailyMed Lipitor setid a60cc18b (Viatris) starts 2024-01-05, all versions current; the pre-change state is validated from the PDFs only.
- **Crestor NDA021366**, pre: S-42 (2020-09-25) "Active liver disease, which may include unexplained persistent elevations in hepatic transaminase levels (4)". Post: S-43/S-44 (2023-01-13) "Acute liver failure or decompensated cirrhosis. (4)". DailyMed 325a5d0e: v4 (2022-05-09) SUP only; v5 (2023-01-23) CUR only.

- **Zocor NDA019766** (simvastatin-1): pre S-101 (2020-09-25) CONTRAINDICATIONS "Active liver disease, which may include unexplained persistent elevations in hepatic transaminase levels (4, 5.2) • Women who are pregnant..."; post S-99 (2022-03-07) "Acute liver failure or decompensated cirrhosis (4, 5.3)". DailyMed 8f55d5de v1 (2021-06-01) old; v3 (2022-03-22) new.

## simvastatin-2 (80 mg restriction, 2011-06-08)
FDA DSC of 2011-06-08 restricted simvastatin 80 mg. Zocor pre (S-81, 2010-11-04, Highlights D&A): "Dose range is 5-80 mg/day. (2.1) • Recommended usual starting dose is 20-40 mg once a day in the evening"; post (S-77/S-82, approved 2011-06-08): "Due to the increased risk of myopathy, including rhabdomyolysis, use of the 80-mg dose of ZOCOR should be restricted to patients who have been taking simvastatin 80 mg chronically (e.g., for 12 months or more) without evidence of muscle toxicity. (2.2)". All 13 later Zocor label PDFs 2011-2019 carry CUR and lack SUP.

## lisinopril-1 (neprilysin inhibitor CI, 2017-07-21)
SrLC Zestril S-76 (2017-07-21) "4 Contraindications — Addition of the following: … Zestril is contraindicated in combination with a neprilysin inhibitor (e.g., sacubitril). Do not administer Zestril within 36 hours of switching to or from sacubitril/valsartan". Pre-change label S-74 (2016-04-21) has no "neprilysin" anywhere; S-76 Highlights: "Concomitant mTOR inhibitor or neprilysin inhibitor use may increase angioedema risk (7.7, 7.8)". Prinivil NDA019558 got the same CI on 2017-09-19 (S-61).

## PPI rilpivirine contraindication (omeprazole-1, pantoprazole-1)
- Prilosec NDA019810/022056 S-103/S-20 approved 2016-10-24 (SrLC): "4 Contraindications — Proton pump inhibitors (PPIs), including PRILOSEC, are contraindicated in patients receiving rilpivirine-containing products." Label PDF 2016 Highlights: "• Patients receiving rilpivirine-containing products. (4, 7)". Pre-change PDFs (2014-03-27, 2014-12-19) contain no "rilpivirine".
- Protonix NDA020987 S-53 approved 2017-07-06: "PROTONIX is contraindicated in patients with known hypersensitivity … Proton pump inhibitors (PPIs), including PROTONIX, are contraindicated in patients receiving rilpivirine-containing products." DailyMed 08098cb2: v29 (2017-03-03) no rilpivirine; v31 (2017-11-13) has it.

## montelukast-1 (boxed warning added 2020-04-29)
FDA DSC 2020-03-04; SrLC Singulair S-73 (2020-04-29): "Boxed Warning (newly added section) WARNING: SERIOUS NEUROPSYCHIATRIC EVENTS Serious neuropsychiatric (NP) events have been reported with the use of SINGULAIR … Reserve use of SINGULAIR for patients with allergic rhinitis who have an inadequate response or intolerance to alternative therapies." Pre-change PDFs (S-71 2018-12-21, S-72 2019-08-09) have no boxed warning.

## amphetamine-1 (stimulant boxed warning rewrite, 2023-10-13)
Adderall NDA011522 S-44 (2022-02-25) boxed: "…AMPHETAMINES HAVE A HIGH POTENTIAL FOR ABUSE… MISUSE OF AMPHETAMINE MAY CAUSE SUDDEN DEATH AND SERIOUS CARDIOVASCULAR ADVERSE EVENTS." S-45 (2023-10-13): "WARNING: ABUSE, MISUSE, AND ADDICTION ADDERALL has a high potential for abuse and misuse, which can lead to the development of a substance use disorder, including addiction. Misuse and abuse of CNS stimulants, including ADDERALL, can result in overdose and death…". RS label (Teva "Adderall" setid f22635fe): v18 (2023-07-24) old, v19 (2023-10-17) new.

## methylphenidate-1 (2023-10-13)
Ritalin NDA010187 S-93 (2021-06-26) Highlights: "WARNING: ABUSE AND DEPENDENCE"; S-92/S-96 (2023-10-13): "Ritalin has a high potential for abuse and misuse, which can lead to the development of a substance use disorder, including addiction. Misuse and abuse…". Concerta NDA021121 S-49 same date (SrLC: "WARNING: ABUSE, MISUSE, AND ADDICTION CONCERTA has a high potential for abuse and misuse…").

## meloxicam-1 (NSAID boxed, 2016-05-09)
Mobic NDA020938 S-18 (2008-06-27) boxed: "Cardiovascular Risk • NSAIDs may cause an increased risk of serious cardiovascular thrombotic events, myocardial infarction, and stroke, which can be fatal. This risk may increase with duration of use." S-24/S-25 (2016-05-09): "Nonsteroidal anti-inflammatory drugs (NSAIDs) cause an increased risk of serious cardiovascular thrombotic events, including myocardial infarction and stroke, which can be fatal. This risk may occur early in treatment and may increase with duration of use".

## tramadol-1 (2017-08-29)
Ultram NDA020281 S-39 (2017-08-29), boxed: "ULTRAM is contraindicated in children younger than 12 years of age and in children younger than 18 years of age following tonsillectomy and/or adenoidectomy (see CONTRAINDICATIONS)"; SrLC 4 Contraindications "(additions underlined) ULTRAM is contraindicated for: all children younger than 12 years of age…". Pre-change PDF (S-36/S-38, 2016-12-16) has no such text.

## hydroxyzine-1 (2016-02-18)
Vistaril NDA011459 S-50 (2016-02-18) CONTRAINDICATIONS: "…hydroxyzine is contraindicated in early pregnancy. Hydroxyzine is contraindicated in patients with a prolonged QT interval. Hydroxyzine pamoate is contraindicated for patients who have shown a previous hypersensitivity…". S-48 (2014-06-03) lacks the QT sentence.

## potassiumchloride-1 (2018-04-30)
K-Tab NDA018279 S-34 (2014-06-26) CONTRAINDICATIONS (old format) includes the solid-dosage-form CI for "structural, pathological (e.g., diabetic gastroparesis) or pharmacologic … cause arrest or delay in tablet passage" and "esophageal compression due to an enlarged left atrium"; S-37 (2018-04-30, PLR): "4 CONTRAINDICATIONS Potassium chloride is contraindicated in patients on triamterene or amiloride."

## metoprolol-1 (Toprol-XL boxed removal, 2022-01-12)
SrLC S-48: "Boxed Warning — The Box Warning has been removed in its entirety." Pre-change PDF S-44 (2014-05-06) Highlights: "WARNING: ISCHEMIC HEART DISEASE (See Full Prescribing Information for complete boxed warning)". S-48 and S-49 and current DailyMed 496ddfaa have no such heading. No text was added, so no CURRENT marker exists -> NOT MARKABLE as specified.

