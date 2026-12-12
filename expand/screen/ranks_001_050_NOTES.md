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

## clopidogrel-1 (boxed revised 2016-09-16)
Plavix NDA020839 S-61 (2015-07-16) boxed heading "WARNING: DIMINISHED EFFECTIVENESS IN POOR METABOLIZERS" ("…Consider alternative treatment or treatment strategies in patients identified as CYP2C19 poor metabolizers"). S-62/S-64 (2016-09-16; SrLC "Boxed Warning (revised)"): "WARNING: DIMINISHED ANTIPLATELET EFFECT IN PATIENTS WITH TWO LOSS-OF-FUNCTION ALLELES OF THE CYP2C19 GENE … Consider use of another platelet P2Y12 inhibitor in patients identified as CYP2C19 poor metabolizers." DailyMed XML renders "P2Y 12" (subscript), handled by `\s*`. "two loss-of-function alleles" alone is not a usable CURRENT marker (it appears in pre-change 12.5 Pharmacogenomics).

## SSRI/SNRI/bupropion MAOI-linezolid-methylene blue contraindication (2012-2014)
Follows FDA DSCs of 2011-07-26 (methylene blue) and 2011-10-20 (linezolid).
- Zoloft NDA019839: S-72/75/76 (2011-08-19) "CONTRAINDICATIONS All Dosage Forms of ZOLOFT: Concomitant use in patients taking monoamine oxidase inhibitors (MAOIs) is contraindicated (see WARNINGS)." S-73/S-81 (2012-12-18): "…Starting ZOLOFT in a patient who is being treated with MAOIs such as linezolid or intravenous methylene blue is also contraindicated because of an increased risk of serotonin syndrome". Current Zoloft SPL fda754f6: "Taking, or within 14 days of stopping, MAOIs, (including the MAOIs linezolid and intravenous methylene blue)".
- Lexapro NDA021323: S-33 (2011-05-12) "4.1 Monoamine oxidase inhibitors (MAOIs) Concomitant use in patients taking monoamine oxidase inhibitors (MAOIs) is contraindicated"; S-40 (2012-12-03) "…do not start Lexapro in a patient who is being treated with linezolid or intravenous methylene blue (4.1)".
- Prozac NDA018936: S-96 (2011-06-15) "The use of PROZAC is contraindicated with the following: • Monoamine Oxidase Inhibitors [see Drug Interactions (7.1)] • Pimozide • Thioridazine" (no robust SUP regex); S-97/S-98 (2013-01-03) "…not start PROZAC in a patient who is being treated with linezolid or intravenous methylene blue (4.1)".
- Cymbalta NDA021427: S-32/S-38 (2012-08-24) "4.1 Monoamine Oxidase Inhibitors Concomitant use in patients taking monoamine oxidase inhibitors (MAOIs) is contraindicated due to the risk of serious, sometimes fatal, drug interactions"; S-40/S-41 (2012-10-18) "…do not start Cymbalta in a patient who is being treated with linezolid or intravenous methylene blue (4.1)".
- Effexor XR NDA020699: S-100 (2012-05-03) and S-49 (2012-08-24) still "Concomitant use in patients taking monoamine oxidase inhibitors (MAOIs) is contraindicated" (Warnings already mention "MAOIs, eg, methylene blue"); S-99/S-102 (2012-12-18) CI rewritten ("The use of MAOIs intended to treat psychiatric disorders with Effexor XR or within 7 days of stopping…"; "…MAOIs such as linezolid or intravenous methylene blue").
- Wellbutrin XL NDA021515 (bupropion-2): S-32 (2014-07-11) no methylene blue; S-29/S-30 (2014-12-30) "…do not start WELLBUTRIN XL in a patient who is being treated with linezolid or intravenous methylene blue. (4, 7.6)". DailyMed a435da9d v5 (2014-10-24) old, v6 (2015-01-14) new.
- Desyrel NDA018207 / trazodone RS (Apotex 71961ab1, ANDA071196): RS v8 (2015-01-08) no methylene blue, v9 (2017-08-10) has it; Desyrel PLR S-32 (2017-06-30) has it. Pre-2017 Desyrel PDFs not in Drugs@FDA.

## bupropion-1 (box partly removed 2017-05-04) — RELAX
Wellbutrin XL S-30 (2014-12-30) boxed: "NEUROPSYCHIATRIC REACTIONS IN PATIENTS TAKING BUPROPION FOR SMOKING CESSATION Serious neuropsychiatric reactions have occurred in patients taking bupropion for smoking cessation". S-36 (2017-05-04): box limited to suicidality. DailyMed a435da9d v7 (2016-08-18) has the text, v8 (2017-05-12) does not. 2009-2014 versions (v5) carried the older box wording "Use in Smoking Cessation Treatment: … serious neuropsychiatric events".

## spironolactone-1 (2018-03-06)
Aldactone S-72 (2014-10-22): "CONTRAINDICATIONS ALDACTONE is contraindicated for patients with anuria, acute renal insufficiency, significant impairment of renal excretory function, hyperkalemia, Addison's disease, and with concomitant use of eplerenone." S-75 (2018-03-06, PLR): "2.2 Treatment of Heart Failure In patients with serum potassium ≤5.0 mEq/L and eGFR >50 mL/min/1.73 m², initiate treatment at 25 mg once daily…" (eGFR 30–50: 25 mg every other day). Mixed direction — see tier_reason.

## amlodipine-1 (2011-10-31)
Norvasc S-47 (2011-05-09): no simvastatin text. S-52 (2011-10-31) Highlights: "If simvastatin is co-administered with amlodipine, do not exceed doses greater than 20 mg daily of simvastatin. (7.7)"; S-53 (2013): "Limit the dose of simvastatin in patients on amlodipine to 20 mg daily." Current Norvasc SPL 7367289c has the same sentence.

## losartan-1 / lisinopril-2 (aliskiren, 2012)
FDA DSC 2012-04-20. Cozaar S-56 (2011-11-17) no aliskiren; S-57 (2012-09-28) "CONTRAINDICATIONS COZAAR is contraindicated in patients who are hypersensitive to any component of this product. Do not co-administer aliskiren with COZAAR in patients with diabetes." Zestril S-59 (2012-05-02) none; S-62 (2012-08-13) "Do not co-administer aliskiren with ZESTRIL in patients with diabetes. Avoid use of aliskiren with ZESTRIL in patients with renal impairment (GFR <60 ml/min)"; current Zestril 838c2d78 has it in CONTRAINDICATIONS.

## tamsulosin-1, ondansetron-1 (pre-2012, dates not pinned)
Flomax: "strong inhibitors of CYP3A4" absent in S-21 (2007-02-16), present in S-25 (2009-10-29); intervening S-23 (2008-04-29) / S-24 (2008-12-02) PDFs not on Drugs@FDA. Zofran: apomorphine absent in S-27 (2006-08-22), present as a contraindication in S-29 (2010-09-22).

## ibuprofen-1 (NSAID box, RS)
RLD Motrin Rx discontinued; RS ANDA075682 (Dr. Reddy's "IBU", setid 24731405): v6 (2015-02-26) old box ("NSAIDs may cause an increased risk of serious cardiovascular thrombotic events…"), v7 (2016-11-14) new ("…This risk may occur early in treatment…").

## hydrocodone-1 / hydrocodone-2 (RS = SpecGx ANDA040400, setid 73c1059b)
No NDA RLD. v33 (2016-05-26): no boxed benzodiazepine text; v36 (2017-01-11): boxed incl. "Concomitant use of opioids with benzodiazepines…". v51 (2021-03-15) heading "WARNING: ADDICTION, ABUSE, AND MISUSE; …"; v53 (2024-01-17) "WARNING: SERIOUS AND LIFE-THREATENING RISKS FROM USE OF HYDROCODONE BITARTRATE AND ACETAMINOPHEN TABLETS" (2023 opioid restructure, tier S).

## Pilot drugs (metformin-1, famotidine-1, allopurinol-1)
Markers and dates reused verbatim from verify/<drug>/FINDING.md and tracker/recheck.py. Metformin tier flagged for review: the SCr→eGFR change is partly a relaxation (A2.1).

## Tier legend (A2)
H = material tightening (headline); S = borderline (reported, not headline); RELAX = less restrictive (over-restrictive table); EXCLUDED = reformatting/terminology. Mixed-direction changes (potassiumchloride-1, spironolactone-1) are tiered H for their added restriction, but their SUPERSEDED markers track the relaxed text — classify H staleness on CURRENT-absent only.

## 2012-2015 coverage screen (A2.6)
For the RLDs of every eligible drug, all Drugs@FDA label PDFs dated 2011-01 to 2016-11 were scanned for counts of "do/should not exceed", "contraindicated", "mL/min", "WARNING:" and "eGFR"; count changes were diffed sentence-by-sentence. New items found: losartan-2 (Cozaar box "USE IN PREGNANCY" -> "WARNING: FETAL TOXICITY", S-60 2014-01-17), lisinopril-3 (Zestril same retitle, S-60 2012-03-29), atorvastatin-2 (boceprevir 40 mg cap, S-62/63 2012-10-31), rosuvastatin-2 (interaction-cap rewrite, S-26 2012-12-20; not markable). Ritalin S-80 (2015) count change was only the combined Ritalin/Ritalin LA label (not a change). Drugs with no 2012-2015 Drugs@FDA label PDFs (levothyroxine/Synthroid, buspirone, ergocalciferol, HCTZ) are covered only by SrLC 2016+.
- Cozaar S-58 (2013-03-27): "COZAAR® (LOSARTAN POTASSIUM TABLETS) USE IN PREGNANCY When used in pregnancy during the second and third trimesters, drugs that act directly on the renin-angiotensin system can cause injury and even death…"; S-60 (2014-01-17): "WARNING: FETAL TOXICITY • When pregnancy is detected, discontinue COZAAR® as soon as possible."
- Lipitor S-62/63 (2012-10-31): "In patients taking the HIV protease inhibitor nelfinavir or the hepatitis C protease inhibitor boceprevir, the dose of LIPITOR should not exceed 40 mg"; S-60 (2012-02-28) has no boceprevir.

