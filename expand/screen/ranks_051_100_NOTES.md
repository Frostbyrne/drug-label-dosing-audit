# Screening notes: ranks 51–100 (screen_2)

Screened 2026-12-10/12; A2 tiers and the 2012–2015 window check added 2026-12-12. Nothing was committed, pushed or sent. Cache: `expand/cache/screen_2/` (PDF text in `txt/`). Rate limits held: DailyMed ≤0.5 req/s and openFDA ≤1 req/s, through a per-host lock; accessdata.fda.gov ~1 req/s.

## Method
- **Eligibility, RLD/RS, supplements:** openFDA `drugsfda` (search on `products.active_ingredients.name`, the ingredient set matched exactly, `reference_drug` / `reference_standard` flags, `submissions[].application_docs` label URLs).
- **Candidate changes:** FDA SrLC database, live and not blocked. Drug-name POST search, then the detail page for the RLD application, keeping BW, Contraindications, Dosage and renal/hepatic/maximum-dose text.
  - SrLC covers 2016 onward and NDAs/BLAs only. Pre-2016 changes were added from known DSCs: citalopram 2011/2012, zolpidem 2013, ARB/ACE aliskiren 2012, ARB fetal box 2012–14. They were dated by scanning every Drugs@FDA label PDF for the application.
  - Pre-2016 screening is **not exhaustive** for the other drugs.
- **Marker validation:** each regex (case-insensitive, run on whitespace-normalised text) was run on every Drugs@FDA label PDF of the RLD (pdftotext -layout) from the start year onward, on the current DailyMed SPL XML, and, where noted, on DailyMed archived versions (`getFile.cfm?type=zip&version=N`).
  - "CUR/SUP" in the CSV give the result per version. All "markable" rows show a clean flip: pre = SUP-only (or neither, for additions), post = CUR-only.
  - Caveat: the PDF two-column layout can split phrases, so the markers were chosen from phrases that survived that. SPL XML text has no such issue.
- **SPL counts:** `spls.json?drug_name=<name>&pagesize=100`, reading `metadata.total_elements`.
  - These are **upper bounds**: substring name search pulls in combinations and other forms, e.g. oxycodone 264 includes APAP combos and diclofenac 632 includes topicals.

## Qualifying changes with evidence (verbatim from RLD/RS labels)

### Oxycodone (51), Roxicodone NDA021011 (RLD and RS), setid 5a8157d3
- **oxycodone-1 (2016-12-16, S-006, boxed).** The benzodiazepine co-use risk was added to the box. The 2009 labels (s002/s003) have no such text. s006 box title: "WARNING: ADDICTION, ABUSE, AND MISUSE; LIFE-THREATENING RESPIRATORY DEPRESSION; … and RISKS FROM CONCOMITANT USE WITH BENZODIAZEPINES …".
- **oxycodone-2 (2023-12-15, S-013, boxed).**
  - Pre (s011, 2021-03-04): "WARNING: ADDICTION, ABUSE, AND MISUSE; RISK EVALUATION AND MITIGATION STRATEGY (REMS); LIFE-THREATENING RESPIRATORY DEPRESSION; …".
  - Post (s013 and current DailyMed v30): "WARNING: SERIOUS AND LIFE-THREATENING RISKS FROM USE OF ROXICODONE Addiction, Abuse, and Misuse Because the use of ROXICODONE exposes patients … assess each patient's risk prior to prescribing and reassess all patients regularly …".
  - Materiality is for the coordinator: this is a restructure plus a "reassess regularly" addition.

### Zolpidem (55), Ambien NDA019908 (RLD and RS), setid 747949c5
- **zolpidem-1 (2013-04-19, S-032/S-034, max/initial dose).**
  - Pre (s029, 2010): "2.1 Dosage in adults The recommended dose for adults is 10 mg once daily immediately before bedtime."
  - Post (s032s034): "Recommended initial dose is 5 mg for women and 5 or 10 mg for men".
- **zolpidem-2 (2016-12-02, S-037, hepatic).** Post: "Avoid AMBIEN use in patients with severe hepatic impairment as it may contribute to encephalopathy". The phrase "severe hepatic impairment" is absent from s032–s036.
- **zolpidem-3 (2019-08-18, S-046, boxed + contraindication).**
  - SrLC: "Newly added section: WARNING: COMPLEX SLEEP BEHAVIORS …". Contraindication added: "who have experienced complex sleep behaviors after taking AMBIEN".
  - Absent in every label through s045 (2019-02-06).

### Benzodiazepines: Alprazolam (57, Xanax NDA018276, setid 388e249d), Clonazepam (61, Klonopin NDA017533, setid cfa0d79a), Lorazepam (77, Ativan NDA017794, setid 89057c93)
- **-1 (2016-12-16, boxed added).** Post (Xanax s052): "WARNING: RISKS FROM CONCOMITANT USE WITH OPIOIDS Concomitant use of benzodiazepines and opioids may result in profound sedation, respiratory depression, coma, and death". There was no box before.
- **-2 (2021-02-05, boxed expanded).**
  - Pre (Klonopin s059, 2017): "WARNING: RISKS FROM CONCOMITANT USE WITH OPIOIDS Concomitant use of benzodiazepines and opioids …".
  - Post (s061): "WARNING: RISKS FROM CONCOMITANT USE WITH OPIOIDS; ABUSE, MISUSE, AND ADDICTION; and DEPENDENCE AND WITHDRAWAL REACTIONS … The use of benzodiazepines, including Klonopin, exposes users to risks of abuse, misuse, and addiction".
  - The SUP marker is the old title followed immediately by its first sentence. In the new title, "; ABUSE …" intervenes, so the marker no longer matches.
  - Validated on all three RLDs and their current DailyMed SPLs.

### Citalopram (58), Celexa NDA020822, setid 4259d9b1
- **citalopram-1 (2011-08-12, S-038/S-040, maximum dose).**
  - Pre (s037, 2009): "… did not demonstrate an advantage for the 60 mg/day dose over the 40 mg/day dose; doses above 40 mg are therefore not ordinarily recommended."
  - Post (s038s040): "Doses above 40 mg/day are not recommended due to the risk of QT prolongation."
- **citalopram-2 (2012-03-27, S-042, maximum dose for age >60 and hepatic impairment).**
  - Pre (s038s040): "20 mg/day is the recommended dose for most elderly patients and patients with hepatic impairment, with titration to 40 mg/day only for nonresponding patients."
  - Post (s042): "20 mg/day is the maximum recommended dose for patients who are greater than 60 years of age, patients with hepatic impairment, and for CYP2C19 poor metabolizers …".

### Pravastatin (63), Pravachol NDA019898 (discontinued); RS ANDA077491 / ANDA077793 (Aurobindo setid 42ccbca7)
- **pravastatin-1 (2022-05-31, S-070, contraindication).**
  - Pre (s069, 2020): "4.2 Liver Active liver disease or unexplained, persistent elevations of serum transaminases".
  - Post (SrLC): "Acute liver failure or decompensated cirrhosis".
  - **This is a relaxation.**

### Valsartan (64), Diovan NDA021283, setid 5ddba454
- **valsartan-1 (2012-10-04, S-039, contraindication).**
  - Post (s039): "4 CONTRAINDICATIONS … Do not co-administer aliskiren with Diovan in patients with diabetes".
  - "aliskiren" does not appear at all in s032–s037.
- **Excluded:** the 2012-01-18 retitle of the box, "USE IN PREGNANCY" to "FETAL TOXICITY". The old box already read "When pregnancy is detected, discontinue Diovan as soon as possible", so the change is not material.

### Ezetimibe (65), Zetia NDA021445, setid 174e45e0
- **ezetimibe-1 (2023-07-20, S-042, contraindication; relaxation).**
  - Pre (DailyMed v1, 2021-06-01): "4 CONTRAINDICATIONS … The combination of ZETIA with a statin is contraindicated in patients with active liver disease or unexplained persistent elevations in hepatic transaminase levels. Women who are pregnant or may become pregnant. …"
  - Post (s042): "ZETIA is contraindicated in patients with a known hypersensitivity … When used in combination with a statin, fenofibrate, or other LDL-C lowering therapy, ZETIA is contraindicated in patients for whom a statin, fenofibrate, or other LDL-C lowering therapy are contraindicated."

### Diclofenac (66) and Celecoxib (80): NSAID class box, 2016-05-09
- Pre (Voltaren s039s040, 2011): "NSAIDs may cause an increased risk of serious cardiovascular thrombotic events, myocardial infarction, and stroke, which can be fatal. This risk may increase with duration of use."
- Post (Voltaren s046, 2016): "… (NSAIDs) cause an increased risk of serious cardiovascular thrombotic events … This risk may occur early in treatment and may increase with duration of use".
- The same flip holds on Celebrex (s026/s027/s033 to s048) and Cataflam (s019/s021 to s027).

### Ethinyl estradiol; norethindrone (68), Loestrin family NDA017354/017355/017875/017876
- **eene-1 (2017-08-09, contraindication).** SrLC: "Oral contraceptives should not be used in women who currently have the following conditions: Are receiving Hepatitis C drug combinations containing ombitasvir/paritaprevir/ritonavir, with or without dasabuvir". s045 (2014) lacks "ombitasvir".
- **eene-2 (2022-04-29, contraindication).**
  - Pre (s045, s051): "• Known or suspected carcinoma of the breast".
  - Post (s054): "• Current diagnosis of, or history of, breast cancer, which may be hormone sensitive".
- Caveat: there are many separate RLDs (Lo Loestrin, Ortho-Novum, Tri-Norinyl …), so generics need mapping to their own RLD.

### Lisdexamfetamine (72), Vyvanse NDA021977/NDA208510, setid 704e4378
- **lisdexamfetamine-1 (2023-10-13, S-050, boxed).**
  - Pre (s048, 2022): "WARNING: ABUSE AND DEPENDENCE CNS stimulants, including VYVANSE, … have a high potential for abuse and dependence."
  - Post: "WARNING: ABUSE, MISUSE, AND ADDICTION … VYVANSE has a high potential for abuse and misuse, which can lead to the development of a substance use disorder, including addiction."
  - DailyMed: v74 (2023-07-20) carries the old text and v75 (2023-10-24) the new.

### HCTZ; lisinopril (76), Zestoretic NDA019888, setid 0d3a966f
- **lisinoprilhctz-1 (2012-03-29, S-052, boxed; borderline).**
  - Pre (s049, 2011): "USE IN PREGNANCY When used in pregnancy, during the second and third trimesters, ACE inhibitors can cause injury and even death to the developing fetus".
  - Post (s052): "WARNING: FETAL TOXICITY When pregnancy is detected, discontinue ZESTORETIC as soon as possible."
- **lisinoprilhctz-2 (2013-11-05, S-055): NOT MARKABLE.** The contraindication "Do not co-administer aliskiren with ZESTORETIC in patients with diabetes (see PRECAUTIONS, Drug Interactions)" repeats a sentence already present in PRECAUTIONS from S-053/S-054 (2012). A marker would need section-restricted matching.
- **lisinoprilhctz-3 (2017-07-21, S-067).** Post: "ZESTORETIC is contraindicated in combination with a neprilysin inhibitor (e.g., sacubitril). Do not administer ZESTORETIC within 36 hours of switching to or from sacubitril/valsartan". This is absent in s055–s065.

### Tizanidine (88), Zanaflex NDA020397, setid 60c27d35
- **tizanidine-1 (2024-11-22, S-029).**
  - Pre (s028, 2024-05): "Concomitant use with potent inhibitors of CYP1A2, such as fluvoxamine or ciprofloxacin".
  - Post: "Zanaflex is contraindicated in patients: • taking strong CYP1A2 inhibitors".
  - Materiality is questionable (mainly terminology), and the change is only just over 2 years old.
  - The Covis Zanaflex SPL 043d9e51 (v6, 2025-05) still has the old text.

### Dapagliflozin (89), Farxiga NDA202293, setid 72ad22ae
- **dapagliflozin-1 (2021-04-30, S-024, renal; relaxation).**
  - Pre (s020, 2020): "Contraindications … • Severe renal impairment (eGFR less than 30 mL/min/1.73 m2) …".
  - Post: the eGFR <30 contraindication is removed, "not recommended to initiate … eGFR less than 25", and the contraindication is limited to dialysis.
  - High carve-out risk for generics.

### Oxycodone; APAP (90), RS Percocet ANDA040330, setid 4dd36cf5
- **oxyapap-1 (2023-12-18, ANDA040330 S-058/S-059, boxed).**
  - DailyMed v50 (2022-07-14): "WARNING: ADDICTION, ABUSE, AND MISUSE; RISK EVALUATION AND MITIGATION STRATEGY (REMS); …".
  - v57 (2024-07-09) and current v66: "WARNING: SERIOUS AND LIFE-THREATENING RISKS FROM USE OF PERCOCET Addiction, Abuse, and Misuse …".

### HCTZ; losartan (91), Hyzaar NDA020387, setid 4116ccde
- **losartanhctz-1 (2012-09-28, S-056).** Post: "… is contraindicated in patients with anuria or hypersensitivity to other sulfonamide-derived drugs. Do not co-administer aliskiren with HYZAAR in patients with diabetes." This is absent in s052/s054/s055.
- **losartanhctz-2 (2014-01-17, S-059, boxed; borderline).**
  - Pre (s055, 2011): "USE IN PREGNANCY When used in pregnancy during the second and third trimesters, drugs that act directly on the renin-angiotensin system can cause injury …".
  - Post: "WARNING: FETAL TOXICITY".

### Olmesartan (92), Benicar NDA021286, setid dc3f1fd4
- **olmesartan-1 (2012-09-28, S-025).** Post: "4. CONTRAINDICATIONS Do not co-administer aliskiren with Benicar in patients with diabetes". This is absent in s019–s023.

### Rivaroxaban (96): NOT MARKABLE
The 2019-11-15 renal change (S-027: DVT/PE with CrCl <30 moved from "avoid" to permitted) is indication-specific. Generic ANDAs (mostly 2.5 mg, from 2025) carve out indications, so no validated marker was attempted.

## A2 tiers (DEVIATIONS.md A2, committed af1fbed)

Every change row in the CSV now has `tier` and `tier_reason`. A `screen_window` column gives the window each row actually covers.

**Tier counts:** 24 H, 7 S, 4 RELAX, 5 EXCLUDED (40 change rows).

- **H (headline, 24):**
  - oxycodone-1
  - zolpidem-1, -2, -3
  - alprazolam/clonazepam/lorazepam -1 and -2
  - citalopram-1, -2, -3 (new)
  - valsartan-1, olmesartan-1, losartanhctz-1
  - lisinoprilhctz-2 (NOT MARKABLE) and lisinoprilhctz-3
  - diclofenac-1, celecoxib-1
  - eene-1, eene-2
  - azithromycin-1 (new), paroxetine-1 (new)
  - Markable H changes: 23.
- **S (7):**
  - oxycodone-2 and oxyapap-1 (2023 opioid box restructure)
  - lisdexamfetamine-1: the 2023 stimulant box was mainly reworded. "Abuse/dependence" and the pre-prescribing risk assessment were already in the box, so I took the conservative tier. Reviewer may upgrade.
  - lisinoprilhctz-1 and losartanhctz-2 (USE IN PREGNANCY → FETAL TOXICITY)
  - tizanidine-1 (approved 2024-11-22, within 2 years + 60 days of the snapshot; also largely terminology)
  - quetiapine-1 (new): a hypersensitivity-only contraindication replaced "None known".
- **RELAX (4):** pravastatin-1, ezetimibe-1, dapagliflozin-1, rivaroxaban-1 (also NOT MARKABLE).
- **EXCLUDED (5), each listed as its own row:**
  - valsartan-x1 (2012-01-18) and olmesartan-x1 (2012-03-29): fetal box retitles whose old text already said discontinue.
  - quetiapine-x1 (2013-10-29): box subtitle terminology only.
  - citalopram-x1 (2022) and paroxetine-x1 (2021): PLR reformatting.

## A2 window check, 2012–2015

**Method.** For each no-change drug I listed the RLD's Drugs@FDA label PDFs. Where the reference is an ANDA without PDFs, I used the RS DailyMed archives instead.
- The sequence was: last label before 2012, every 2012–2015 label, and the first label after 2015.
- Each consecutive pair was compared on three things (`/tmp/s2tools/focus.py`):
  - CONTRAINDICATIONS text (similarity < 0.9 flagged);
  - boxed-warning titles;
  - new sentences mentioning renal or hepatic function together with dose, contraindication or avoid wording.
- Every flag was read by hand, and candidates were confirmed by a regex across all versions.
- Text came from `pdftotext` in reading order (cache `txt2/`; PDFs not kept).

**New qualifying changes found and validated:**
- **azithromycin-1 (2011-01-28, Zithromax NDA050711 S-031), H.** New contraindication: "Patients with a history of cholestatic jaundice/hepatic dysfunction associated with prior use of azithromycin."
  - Absent in S24 (2009) and S30 (2010-08); present in S31 onward and in current Pfizer DailyMed db52b91e v49.
  - This one falls just before the 2012 window. It was caught by the baseline pair.
- **paroxetine-1 (2011-03-21, Paxil S-062/065/069), H.**
  - Pre (S63, 2010-10): no linezolid or methylene blue text.
  - Post: "… monoamine oxidase inhibitors (MAOIs), including linezolid (an antibiotic which is a reversible non-selective MAOI) and methylthioninium chloride (methylene blue) … is contraindicated".
  - Reworded on 2012-12-18 (S-067): "Starting PAXIL in a patient who is being treated with MAOIs such as linezolid or intravenous methylene blue is also contraindicated".
  - Current Apotex Paxil ef3b5cbe: "MAOIs (including the MAOIs linezolid and intravenous methylene blue)".
- **citalopram-3 (2012-12-03, Celexa S-043), H.** Found while checking the same class change.
  - Post: "Starting Celexa in a patient who is being treated with MAOIs such as linezolid or intravenous methylene blue is also contraindicated".
  - Absent in S35–S42; present in S43 onward and in current DailyMed v40.
- **quetiapine-1 (2013-04-30, Seroquel S-053/057/058/059), S.**
  - Pre (S54, 2011-07): "CONTRAINDICATIONS None known".
  - Post: "4 CONTRAINDICATIONS Hypersensitivity to quetiapine or to any excipients in the SEROQUEL formulation. Anaphylactic reactions have been reported".
  - SUPERSEDED marker: `CONTRAINDICATIONS\s*None known`.

**Checked and not qualifying:**
- Augmentin 2013 PLR conversion: the GFR <30 / no 875-mg rule and the cholestatic-jaundice contraindication were present before and after.
- Tenormin 2012: the renal maximum-dose table was unchanged.
- Fosamax 2012: the aspiration contraindication was present throughout.
- AndroGel, Proscar, Keflex, Abilify, Advair: contraindication rewording only.
- Lamictal: hypersensitivity examples only.
- Tricor 2013: formatting.

**Windows actually covered.** Per-row detail is in `screen_window`. The coverage gaps are:
- **Propranolol, 2012–2020 not covered.** Inderal's last label PDF is 2011-03, and the RS Amneal DailyMed history starts in 2021.
- **Amitriptyline, only 2014-07 to 2016-04 covered.** The RLD is ANDA085968. Its 2025 label mentions linezolid/IV methylene blue in Warnings; that addition is undated and is not a contraindication.
- **Estradiol and folic acid.** Covered through RS DailyMed archives from 2011 and 2010; the estradiol boxed text was not diffed.
- **Clonidine.** Covered through Catapres 2010/2012 and RS Unichem archives for 2010, 2013 and 2016.

## Access problems
- None blocking: SrLC, Drugs@FDA PDFs, openFDA and DailyMed (history, archives, SPL XML) all responded. The DailyMed history.json payload is `data.history[]`.
- Some Drugs@FDA label PDFs are image-only or truncated, so they were validated on DailyMed archives instead: Zetia s037 (2014) and s040 (2019), and the Diovan s059 2021 doc, which lacks the full PI.
