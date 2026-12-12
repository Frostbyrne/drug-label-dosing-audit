# Screening notes: ranks 151-200 (screen_4)

Method: RLD/RS DailyMed setid; all archived versions fetched via `dailymed/archives/index.cfm?query=<setid>` + `getArchivalFile.cfm?archive_id=` (SPL zip), plus the current SPL; regex counts per version on whitespace-normalized, HTML-unescaped XML text. Change dates from openFDA drugsfda submissions (labeling supplement approval dates) and the linked approval letters/labels. The FDA SrLC database could not be queried (Akamai bot-protection redirect on its search POST, see end). Cache: `expand/cache/screen_4/` (index.tsv maps hash->URL). Scratch scripts are outside the repo (`/home/frost/la_s4/`). Counts in the CSV `n_current_spls_estimate` are `spls.json?drug_name=` totals, so they cover all forms and combinations and are upper bounds.

---
## 159 Ciprofloxacin: ciprofloxacin-1 (boxed, 2016-07-26)
RLD Cipro NDA019537, setid 888dc7f9-ad9c-4c00-8d50-8ddfd9bd27c0. Supplement S-086 approved 2016-07-26 (FDA fluoroquinolone safety labeling, DSC 2016-07-26).
- PRE (v15, 2015-09-14): "WARNING: TENDON EFFECTS and MYASTHENIA GRAVIS Fluoroquinolones, including CIPRO ® , are associated with an increased risk of tendinitis and tendon rupture in all ages. This risk is further increased in older patients usually over 60 years of age..."
- POST (v16, 2016-08-04): "WARNING: SERIOUS ADVERSE REACTIONS INCLUDING TENDINITIS, TENDON RUPTURE, PERIPHERAL NEUROPATHY, CENTRAL NERVOUS SYSTEM EFFECTS AND EXACERBATION OF MYASTHENIA GRAVIS • Fluoroquinolones, including CIPRO ® , have been associated with disabling and potentially irreversible serious adverse reactions that have occurred together..."
- The old sentence also disappears from W&P 5.1, so SUPERSEDED is clean (0 hits in v16..current).
- Validation: v1-v15 SUP=1/CUR=0; v16-v30 and current v32 CUR=7/SUP=0. Scope: oral tablets (and oral suspension) only.

## 160 Sildenafil: sildenafil-1 (Revatio, CI, 2015-04-27), sildenafil-2 (Viagra, CI, 2015-09-16)
- Revatio NDA021845 setid f158fe10-d5dc-4432-b2c9-fc665401291b. S-016 approved 2015-04-27. POST (v33, 2015-05-08) CONTRAINDICATIONS: "Concomitant use of riociguat, a guanylate cyclase stimulator. PDE5 inhibitors, including sildenafil, may potentiate the hypotensive effects of riociguat." v1-v32 (to 2014-10-16): no "riociguat".
- Viagra NDA020895 setid 0b0be196-0c62-461c-94f4-9a35339b4501. S-045 approved 2015-09-16. POST (v16, 2015-10-01): "4.3 Concomitant Guanylate Cyclase (GC) Stimulators Do not use VIAGRA in patients who are using a GC stimulator, such as riociguat." v4-v15 (to 2015-04-02): none.
- Addition only, so classification is CURRENT-absent. ED generics launched after Dec 2017, so the PAH 20 mg generics (from 2012) are where stale labels are most likely.

## 166 Diazepam / 181 Temazepam: benzodiazepine boxed warnings
- Valium NDA013263 setid 554baee5-b171-4452-a50a-41a0946f956c; Restoril NDA018163 setid bc56f7fd-1aaf-48ff-8aa7-d467e59e1015.
- Change 1 (opioid BW): S-094 / S-064, both approved 2016-12-16. CURRENT "Concomitant use of benzodiazepines and opioids may result in profound sedation". Valium: absent v2-v8 (to 2015-08-19), present v9 (2017-01-05) onward. Restoril: absent v1-v10 (to 2016-06-06), present v11 (2016-12-22) onward. Addition only.
- Change 2 (abuse/dependence BW, DSC 2020-09-23): S-096 / S-067, both approved 2021-02-05.
  - PRE Valium v14 (2020-11-05): "Withdrawal symptoms, similar in character to those noted with barbiturates and alcohol have occurred following abrupt discontinuance of diazepam."
  - PRE Restoril v17 (2020-02-21): "Abuse and Dependence Withdrawal symptoms, similar in character to those noted with barbiturates and alcohol (convulsions, tremor, ...)".
  - POST Restoril v20 (2021-02-16): "The use of benzodiazepines, including Restoril, exposes users to risks of abuse, misuse, and addiction, which can lead to overdose or death." Valium v15 (2021-02-17) is the same.
  - The superseded sentence is absent from every post-change version of both RLDs, so this pair has a removed-text marker (strongest type).

## 177 Lovastatin: lovastatin-1 (interaction/CI, 2012-02-28)
Mevacor NDA019643 (discontinued; RS ANDA075991), setid 520428f1-2cd5-447f-8782-c8505ce65b72 (archived only). S-085 approved 2012-02-28 (statin DSC same day).
- PRE (v8, 2010-07-09): "Amiodarone or verapamil: The dose of lovastatin should not exceed 40 mg daily in patients receiving concomitant medication with amiodarone or verapamil." The table reads "...Nefazodone Avoid lovastatin ... Amiodarone Verapamil Do not exceed 40 mg lovastatin daily".
- POST (v10, 2012-03-13): CONTRAINDICATIONS "Concomitant administration with strong CYP3A4 inhibitors (e.g., itraconazole, ketoconazole, posaconazole, voriconazole, HIV protease inhibitors, boceprevir, telaprevir, erythromycin, clarithromycin, telithromycin and nefazodone)". "Danazol, diltiazem or verapamil ... should not exceed 20 mg daily". Table: "Nefazodone Contraindicated with lovastatin ... Danazol Diltiazem Verapamil Do not exceed 20 mg lovastatin daily Amiodarone Do not exceed 40 mg".
- Validation: v3, v4, v8 SUP=3/CUR=0; v10, v13, v16, v18 CUR=3/SUP=0.
- Caveat: the RS's own archive has not been checked yet. Generic wording may say "lovastatin tablets", and the CURRENT alternation includes the table phrase.

## 182 Benazepril / 190 Amlodipine+Benazepril / 196 Enalapril: ACE-inhibitor contraindications
- -1 aliskiren in diabetes (DSC 2012-04-20):
  - Vasotec S-077 approved 2012-09-13. Vasotec v2 (2012-09-28): "Do not coadminister aliskiren with VASOTEC in patients with diabetes". v1 (2012-03-02) has none.
  - Lotensin S-044 approved 2012-09-21. The legacy Novartis setid 4d954024 v2-v7 (2008-2013) has none. The Validus setid 2abb091b v1 (2012-10-23) has it.
  - Lotrel S-056/057 approved 2012-10-05. v14 (2012-02-09) has none; v15 (2013-01-04) has it.
- -2 neprilysin inhibitor (Entresto approved 2015-07):
  - Vasotec S-082 approved 2017-07-21. v7 (2017-07-31): "VASOTEC is contraindicated in combination with a neprilysin inhibitor (e.g., sacubitril). Do not administer VASOTEC within 36 hours of switching to or from sacubitril/valsartan".
  - Lotensin S-052 approved 2017-08-03; first present in v5 (2017-08-30).
  - Lotrel S-065 approved 2017-07-21; first present in v19 (2017-08-11).
- Both changes are additions only. CURRENT for -2 is broad (`neprilysin|sacubitril`).

## 152 Phentermine: phentermine-1 (renal, 2017)
Adipex-P (Teva; tablets ANDA085128 and capsules ANDA088023 are the RLDs, the capsules now discontinued), setid f5b2f9d8-2226-476e-9caf-9d41e6891c46.
- v10 (2015-08-19) has no renal dosing and no "eGFR".
- v11 (2017-04-17, PLR conversion), §2.2: "The recommended maximum dosage of ADIPEX-P ® is 15 mg daily for patients with severe renal impairment (eGFR 15 to 29 mL/min/1.73 m 2 ). Avoid use of ADIPEX-P ® in patients with eGFR less than 15 mL/min/1.73 m 2 or end-stage renal disease requiring dialysis".
- Drugs@FDA lists labeling supplements S-71 / S-43 approved 2017-05-31, with no letters online. The DailyMed posting predates that, so the date is ambiguous (Apr–May 2017). Either way the change is more than 7 years old.
- Addition only. Expect many old-format generic tablet/capsule labels without §2.2.

## 155 Verapamil: verapamil-1 (interaction dose limit, 2011-11-02)
Calan NDA018817 setid 55d5f933-42ff-4c80-a102-0ccb7f76b082. S-027 approved 2011-11-02.
- POST (v13, 2011-11-22): "Co-administration of multiple doses of 10 mg of verapamil with 80 mg simvastatin resulted in exposure to simvastatin 2.5-fold ... Limit the dose of simvastatin in patients on verapamil to 10 mg daily. Limit the daily dose of lovastatin to 40 mg."
- v1-v12 have no such text.
- This is a borderline qualifier because it limits the co-drug's dose, not verapamil's. Ivabradine text (2016) is not a contraindication. The ER RLDs were not screened.

## 157 Metronidazole: metronidazole-1 (hepatic) and -2 (CI), both S-065 approved 2013-08-16
Flagyl tablets NDA012623 setid b39cc0e4-57ad-4d70-a105-44ebccf201f8 (archived). RS for tablets is ANDA203974.
- PRE (v6, 2011-04-04): "Patients with severe hepatic disease metabolize metronidazole slowly, with resultant accumulation of metronidazole and its metabolites in the plasma. Accordingly, for such patients, doses below those usually recommended should be admini[stered cautiously]". CONTRAINDICATIONS listed only hypersensitivity and first-trimester trichomoniasis.
- POST (v8, 2013-09-13):
  - Dosage: "Patients with Severe Hepatic Impairment For patients with severe hepatic impairment (Child-Pugh C), the dose of FLAGYL should be reduced by 50%".
  - CONTRAINDICATIONS: "Psychotic Reaction with Disulfiram ... Do not administer metronidazole to patients who have taken disulfiram within the last two weeks ... Interaction with Alcohol Use of oral metronidazole is associated with a disulfiram-like reaction to alcohol" (propylene glycol, 3 days).
- Validation: -1 removed-text marker PASS. -2 PASS with a CI-specific regex. The generic phrase "disulfiram within the last two weeks" also appears in the pre-change Drug Interactions section, so it must NOT be used.
