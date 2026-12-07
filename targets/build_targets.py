#!/usr/bin/env python3
"""Build targets/targets.csv: the audit's ~40 (ingredient, dosage form, route) groups.

Inputs (all small; nothing bulk is stored under /home):
  --ob DIR        unzipped Orange Book data files (products.txt, patent.txt,
                  exclusivity.txt) from https://www.fda.gov/media/76860/download
                  (1.1 MB zip; put it in /tmp/label-<role>/ and delete afterwards)
  --rxnav FILE    cache/rxnav_lookup_YYYYMMDD.json (RxNav exact-name lookups;
                  regenerate with --refresh-rxnav)
  --dailymed FILE cache/dailymed_spls_by_application_YYYYMMDD.json (DailyMed
                  /spls.json?application_number=... per RLD/RS application;
                  regenerate with --refresh-dailymed)
  --asof DATE     date used to decide whether a patent/exclusivity is still active

Output columns (targets.csv) -- see rules/RULES.md section 2 for how they are used:
  target_id               stable id, T01..
  ob_ingredient           Orange Book Ingredient string (salt form as listed)
  ob_df_route             Orange Book "DF;Route" string (hard partition key)
  dosage_form, route      split of ob_df_route
  rxnorm_in_rxcui/name    RxNorm ingredient (IN) for the active moiety (';' for combos)
  rxnorm_pin_rxcui/name   RxNorm precise ingredient (salt) where the product is a salt
  rxnorm_scdf_rxcui/name  RxNorm SCDF (ingredient + dose form) used as the SPL grouping key
  rxcui_verified          how/when the RxCUIs were verified (blank => UNVERIFIED)
  rld_appl                expected RLD application(s) per Orange Book (N/A + number)
  rld_trade_name, rld_applicant, rld_strengths
  rld_marketing_status    RX / DISCN (per Orange Book Type column; MIXED if both)
  rs_appl                 reference standard(s) for the same DF;Route (RS=Yes)
  comparator_rule         RLD_MARKETED | RLD_DISCN_USE_RS | NO_RLD_USE_RS | MULTI_RLD_PARTITION
  comparator_appl         the application whose label is the primary comparator
  comparator_spl_setid    DailyMed setid candidate for the comparator label
  comparator_spl_version, comparator_spl_published, comparator_spl_labeler
  comparator_spl_status   AUTO_MATCH_APPLICANT (labeler matches OB applicant) |
                          AUTO_CHECK (non-repackager, labeler != OB applicant: distributor,
                          authorized generic or successor; hand-check) | NONE_FOUND
  n_rx_anda_products      RX products in Orange Book with Appl_Type A for this group
  n_rx_anda_applicants    distinct ANDA applicants (RX) for this group
  active_patent_use_codes unexpired (as of --asof) method-of-use codes on the RLD, with text
                          (expiry includes any *PED 6-month pediatric extension)
  active_exclusivities    unexpired exclusivities on the RLD (code@date: text)
  carveout_grounds        YES/NO: whether a section viii / 505A(o) carve-out could be legitimate now
  rld_verified            how the RLD/RS entry was verified (MISMATCH => expected RLD not found)
  categories              renal | hepatic | NTI | ISMP_HA | pediatric | ...
  why_included            short rationale
  citations               citation keys (see CITATIONS below); [V]=verified this session,
                          [S]=secondary/knowledge, re-check before quoting
  dosing_focus            which dosing facts to extract and compare first
  pitfalls                known false-positive traps for this group
"""
import argparse, csv, datetime, json, os, re, sys, time, urllib.parse, urllib.request
from collections import defaultdict

CITATIONS = {
    "ISMP-COMM-2021": "[V] ISMP List of High-Alert Medications in Community/Ambulatory Care Settings, 2021 (copy fetched from https://scchc.org/wp-content/uploads/2023/01/HighAlertMedications_Community-2021.pdf; ismp.org page itself now redirects to ECRI and did not render)",
    "FDA-RENAL-2024": "[V] FDA guidance, Pharmacokinetics in Patients with Impaired Renal Function (final, Mar 2024) https://www.fda.gov/media/78573/download",
    "FDA-HEPATIC": "[V/S] FDA hepatic impairment guidance (2003 final; 2026 draft) https://www.fda.gov/media/196860/download",
    "CFR-314.94": "[V] 21 CFR 314.94(a)(8)(iv) ANDA labeling sameness and permitted differences",
    "FDA-NTI-PSG": "[S] FDA product-specific guidances designate this drug narrow therapeutic index (tightened BE limits); check the PSG for the ingredient",
    "RLD-LABEL": "[S] RLD label contains explicit renal/hepatic/pediatric dosing (section 2 and/or 8.6/8.7); confirm on the comparator SPL",
    "FDA-DSC-METFORMIN-2016": "[S] FDA Drug Safety Communication, Apr 2016: metformin renal labeling revised to eGFR (contraindicated <30; initiation not recommended 30-45)",
    "FDA-DSC-GABAPENTINOID-2019": "[S] FDA Drug Safety Communication, Dec 2019: serious breathing problems with gabapentin/pregabalin in patients with respiratory risk factors incl. renal impairment/elderly",
    "FDA-DSC-CEFEPIME-2012": "[S] FDA Drug Safety Communication, Jun 2012: cefepime non-convulsive status epilepticus when dose not adjusted for renal impairment",
    "FDA-DSC-TRAMADOL-2017": "[S] FDA Drug Safety Communication, Apr 2017: tramadol/codeine contraindicated <12 y and post-tonsillectomy <18 y",
    "FDA-OPIOID-LABEL-2023": "[S] FDA Apr 2023 required opioid analgesic labeling updates (dosing/initiation language) -- RLD-change/lag test case",
    "FDA-DSC-ENOXAPARIN-2013": "[S] FDA Drug Safety Communication, Nov 2013: enoxaparin spinal/epidural hematoma, timing and renal-impairment dosing",
    "FDA-DSC-LAMOTRIGINE-NAME": "[S] FDA safety communications on Lamictal/lamotrigine dispensing errors (name confusion) and dose-escalation-linked rash; boxed warning",
    "BOXED-WARNING": "[S] RLD boxed warning bears on dosing (initiation, renal-based interval, hepatotoxicity or dosing-error risk); confirm on SPL",
    "OB-PATENT-USE": "[V] Orange Book patent/exclusivity data, EOBZIP (Last-Modified 2026-11-13) + OB web patent_info pages fetched 2026-12-07",
}

# Use-code / exclusivity texts captured from accessdata.fda.gov/scripts/cder/ob/patent_info.cfm on 2026-12-07.
USE_CODE_TEXT = {
    "U-1007": "METHOD OF TREATING GOUT FLARES",
    "U-1020": "METHOD OF USING COLCHICINE FOR THE PROPHYLAXIS OF GOUT FLARES",
    "U-1116": "METHOD OF ADMINISTERING COLCHICINE TO FAMILIAL MEDITERRANEAN FEVER PATIENTS",
    "U-1161": "TREATMENT AND PROPHYLAXIS OF GOUT FLARES & TREATMENT OF FMF",
    "U-1166": "A METHOD FOR TREATMENT OF GOUT FLARES DURING PROPHYLAXIS",
    "U-1953": "REDUCE RISK OF STROKE IN NONVALVULAR AF, ONCE DAILY RAPID-RELEASE TABLET >=5 DAYS",
    "U-1954": "TREATMENT OF DVT, ONCE DAILY RAPID-RELEASE TABLET",
    "U-1955": "TREATMENT OF PE, ONCE DAILY RAPID-RELEASE TABLET",
    "U-1957": "DVT PROPHYLAXIS AFTER KNEE/HIP REPLACEMENT, ONCE DAILY",
    "U-2143": "REDUCE RISK OF RECURRENT DVT/PE AFTER >=6 MONTHS INITIAL TREATMENT",
    "U-2641": "VTE PROPHYLAXIS IN ACUTELY ILL MEDICAL PATIENTS",
    "U-3285": "PEDIATRIC (>=50 KG) DVT/PE TREATMENT AND RECURRENCE RISK REDUCTION",
    "U-3288": "PEDIATRIC (>=50 KG, >=2 Y) CONGENITAL HEART DISEASE AFTER FONTAN PROPHYLAXIS",
    "U-3289": "PEDIATRIC (30-49.9 KG) DVT/PE TREATMENT AND RECURRENCE RISK REDUCTION",
    "U-2261": "MODIFIED DOSING REGIMEN: MILD-MODERATE PAIN / MODERATE-SEVERE PAIN ADJUNCT TO OPIOIDS",
    "U-2262": "MODIFIED DOSING REGIMEN FOR REDUCTION OF FEVER",
    "U-2263": "MODIFIED DOSING REGIMEN: MODERATE-SEVERE PAIN WITH ADJUNCTIVE OPIOIDS",
    "U-2621": "MODIFIED DOSING REGIMEN FOR MILD TO MODERATE PAIN",
    "U-1759": "METHOD OF REVERSING ANTICOAGULANT EFFECT OF DABIGATRAN USING IDARUCIZUMAB",
    "U-1200": "REDUCING THE RISK OF STROKE AND SYSTEMIC EMBOLISM",
    "U-1301": "TREATMENT OF DVT",
    "U-1302": "TREATMENT OF PE",
    "U-1323": "REDUCING THE RISK OF STROKE",
    "U-4178": "PEDIATRIC VTE TREATMENT/RECURRENCE (>=35 KG)",
    "ODE-360": "ORPHAN: PROPHYLAXIS OF ORGAN REJECTION IN ADULT AND PEDIATRIC ALLOGENEIC LUNG TRANSPLANT",
    "NPP": "NEW PATIENT POPULATION",
    "NS": "NEW STRENGTH",
    "PED": "PEDIATRIC EXCLUSIVITY (6-month extension; 505A)",
    "U-802": "METHOD OF TREATING TYPE 2 DIABETES MELLITUS BY ADMINISTERING A DPP-4 INHIBITOR",
    "U-1730": "REDUCE THE RISK OF RECURRENT PULMONARY EMBOLISM",
    "U-1729": "REDUCE THE RISK OF RECURRENT DEEP VEIN THROMBOSIS (DVT)",
    "U-1501": "PROPHYLAXIS OF DEEP VEIN THROMBOSIS AND PULMONARY EMBOLISM",
    "U-1167": "PROPHYLAXIS OF DEEP VEIN THROMBOSIS (DVT)",
    "U-1502": "PROPHYLAXIS OF PULMONARY EMBOLISM",
}

# Curated target list. rld = expected RLD application(s) for this DF;Route (verified against OB at build time).
# strength_re: optional regex restricting OB rows (e.g. colchicine 0.6 mg vs LODOCO 0.5 mg).
T = [
 dict(ing="GABAPENTIN", dfr="CAPSULE;ORAL", inn=["gabapentin"], pin=None, scdf="378100", rld=["N020235"],
      cat="renal", why="Renally cleared; RLD has CrCl-banded dose table incl. hemodialysis supplement; CNS/respiratory depression on overdose; ~90 labelers (pilot group).",
      cit="RLD-LABEL;FDA-RENAL-2024;FDA-DSC-GABAPENTINOID-2019", focus="CrCl bands (>=60, >30-59, >15-29, <15) and mg/day ranges; post-HD supplemental dose; max 3600 mg/day; pediatric 3-12 y mg/kg.",
      pit="RLD table has boundary gaps (>30 to 59, >15 to 29); single SPL covers capsule+tablet+solution; Gralise/Horizant are separate RLDs (not comparable)."),
 dict(ing="PREGABALIN", dfr="CAPSULE;ORAL", inn=["pregabalin"], pin=None, scdf="483437", rld=["N021446"],
      cat="renal", why="Renally cleared; CrCl-banded total daily dose table with HD supplement; Schedule V; many ANDAs.",
      cit="RLD-LABEL;FDA-RENAL-2024;FDA-DSC-GABAPENTINOID-2019", focus="CrCl bands (>=60, 30-60, 15-30, <15) x daily dose; post-HD supplement; indication-specific max (e.g. 600 mg/day).",
      pit="Lyrica CR is a separate RLD (ER) -- exclude; indication carve-outs historically (fibromyalgia/pediatric seizures) -- check Indications."),
 dict(ing="LEVETIRACETAM", dfr="TABLET;ORAL", inn=["levetiracetam"], pin=None, scdf="374617", rld=["N021035"],
      cat="renal;pediatric", why="Renal dose table by CrCl; pediatric weight-based dosing; very many ANDAs.",
      cit="RLD-LABEL;FDA-RENAL-2024", focus="CrCl bands (mL/min/1.73 m2 in RLD) and mg q12h; ESRD/dialysis supplement; pediatric mg/kg by age.",
      pit="RLD expresses CrCl as mL/min/1.73 m2 -- metric mismatch (D4d) only if generic changes the unit; active patents (no use code, product/formulation) => no carve-out basis."),
 dict(ing="METFORMIN HYDROCHLORIDE", dfr="TABLET;ORAL", inn=["metformin"], pin="metformin hydrochloride", scdf="372803", rld=["N020357"],
      cat="renal", why="Lactic acidosis risk; 2016 FDA switch from SCr to eGFR thresholds -- canonical RLD-change/lag test.",
      cit="FDA-DSC-METFORMIN-2016;RLD-LABEL;FDA-RENAL-2024", focus="eGFR <30 contraindicated; 30-45 initiation not recommended; reassess; iodinated contrast hold; max 2550 mg/day; pediatric 10-16 y max 2000 mg/day.",
      pit="GLUCOPHAGE RLD discontinued => RS ANDA090564 (Granules) comparator; ER is a separate group; pre-2016 SCr cutoffs (1.5/1.4 mg/dL) indicate LAG."),
 dict(ing="ENOXAPARIN SODIUM", dfr="INJECTABLE;SUBCUTANEOUS", inn=["enoxaparin"], pin="enoxaparin sodium", scdf="727722", rld=["N020164"],
      cat="renal;ISMP_HA", why="LMWH (ISMP high-alert antithrombotic); CrCl<30 dose reduction table; weight-based mg/kg dosing; mg vs units expression.",
      cit="ISMP-COMM-2021;RLD-LABEL;FDA-DSC-ENOXAPARIN-2013", focus="CrCl <30 regimens per indication (30 mg daily / 1 mg/kg daily); 1 mg/kg q12h vs 1.5 mg/kg daily; neuraxial timing; mg vs anti-Xa IU.",
      pit="Multi-dose vial (INTRAVENOUS, SUBCUTANEOUS DF;Route) is a different OB group; 100 vs 150 mg/mL concentrations; Lovenox labels mg and IU -- unit-expression differences may be EXPRESSION-ONLY."),
 dict(ing="FAMOTIDINE", dfr="TABLET;ORAL", inn=["famotidine"], pin=None, scdf="372140", rld=["N019462"],
      cat="renal", why="CNS adverse reactions with accumulation in renal impairment; RLD renal threshold and max dose revised in PLR conversion (lag candidate).",
      cit="RLD-LABEL;FDA-RENAL-2024", focus="CrCl bands (30-60 / <30) and reduced dose/frequency per indication; pediatric weight >=40 kg.",
      pit="PEPCID Rx RLD discontinued => RS ANDA206530; OTC Pepcid AC (N020325) is a different product -- never pair Rx with OTC."),
 dict(ing="ACYCLOVIR", dfr="TABLET;ORAL", inn=["acyclovir"], pin=None, scdf="370537", rld=["N020089"],
      cat="renal", why="Renal dose table by CrCl per indication; nephro/neurotoxicity on overdose in elderly/renal impairment.",
      cit="RLD-LABEL;FDA-RENAL-2024", focus="CrCl bands (>25, 10-25, 0-10) x indication regimen; HD supplement; pediatric mg/kg (varicella) with max.",
      pit="ZOVIRAX RLD discontinued => RS ANDA203834; capsule/suspension are separate OB groups but share the old Zovirax combined label."),
 dict(ing="VALACYCLOVIR HYDROCHLORIDE", dfr="TABLET;ORAL", inn=["valacyclovir"], pin="valacyclovir hydrochloride", scdf="374272", rld=["N020487"],
      cat="renal;pediatric", why="Renal dose table (CrCl 30-49, 10-29, <10) per indication; neurotoxicity in renal impairment; pediatric dosing.",
      cit="RLD-LABEL;FDA-RENAL-2024", focus="CrCl bands x indication; HD; pediatric herpes labialis/chickenpox mg/kg and caps.",
      pit="Strength 'EQ 500MG BASE' -- salt vs base expression is EXPRESSION-ONLY."),
 dict(ing="CIPROFLOXACIN HYDROCHLORIDE", dfr="TABLET;ORAL", inn=["ciprofloxacin"], pin="ciprofloxacin hydrochloride", scdf="371525", rld=["N019537"],
      cat="renal;pediatric", why="Renal dose adjustment by CrCl; pediatric complicated UTI/anthrax/plague mg/kg with max.",
      cit="RLD-LABEL;FDA-RENAL-2024", focus="CrCl 30-50 / 5-29 regimens; HD/PD; pediatric mg/kg with absolute caps (e.g. 750 mg/dose).",
      pit="ER tablets (Cipro XR) separate; strengths expressed as base."),
 dict(ing="LEVOFLOXACIN", dfr="TABLET;ORAL", inn=["levofloxacin"], pin=None, scdf="372588", rld=["N020634"],
      cat="renal;pediatric", why="Renal dose table by CrCl per regimen (750/500/250 mg); pediatric anthrax/plague mg/kg.",
      cit="RLD-LABEL;FDA-RENAL-2024", focus="CrCl 20-49 / 10-19 / HD-CAPD initial + subsequent doses and intervals; pediatric mg/kg q12h/q24h caps.",
      pit="LEVAQUIN discontinued => RS ANDA201043 (Aurobindo); DailyMed copies under NDA020634 are old repackager SPLs."),
 dict(ing="ALLOPURINOL", dfr="TABLET;ORAL", inn=["allopurinol"], pin=None, scdf="370547", rld=["N016084"],
      cat="renal", why="Renal adjustment by CrCl (old-format label); severe cutaneous reactions dose-related in renal impairment.",
      cit="RLD-LABEL;FDA-RENAL-2024", focus="CrCl 10-20 => 200 mg/day, <10 => <=100 mg/day, <3 extend interval; max 800 mg/day; pediatric 6-10 y 300 mg/day.",
      pit="Non-PLR label (no openFDA section 8.6) -- extract from DOSAGE AND ADMINISTRATION / PRECAUTIONS."),
 dict(ing="TRAMADOL HYDROCHLORIDE", dfr="TABLET;ORAL", inn=["tramadol"], pin="tramadol hydrochloride", scdf="374173", rld=["N020281"],
      cat="renal;hepatic;ISMP_HA;pediatric", why="Opioid (ISMP high-alert); CrCl<30 q12h max 200 mg/day; cirrhosis 50 mg q12h; pediatric contraindications added 2017.",
      cit="ISMP-COMM-2021;FDA-DSC-TRAMADOL-2017;FDA-OPIOID-LABEL-2023;RLD-LABEL", focus="CrCl<30 interval/max; hepatic (cirrhosis) dose; max 400 mg/day; <12 y and post-tonsillectomy contraindication.",
      pit="ULTRAM discontinued => RS ANDA208708; ER tablets/capsules are separate RLDs; 2023 opioid labeling update creates lag."),
 dict(ing="DIGOXIN", dfr="TABLET;ORAL", inn=["digoxin"], pin=None, scdf="371834", rld=["N020405"],
      cat="renal;NTI;pediatric", why="Narrow therapeutic index; renally cleared; mcg/kg pediatric loading/maintenance tables; mg vs mcg unit hazard.",
      cit="FDA-NTI-PSG;RLD-LABEL;FDA-RENAL-2024", focus="maintenance dose by CrCl/lean body weight; pediatric mcg/kg/day by age; mg vs mcg expression (D1).",
      pit="Strengths 0.0625/0.125/0.25 MG -- decimal/trailing-zero expression checks; RLD 0.1875 mg discontinued."),
 dict(ing="LITHIUM CARBONATE", dfr="CAPSULE;ORAL", inn=["lithium carbonate"], pin=None, scdf="372616", rld=["N017812"],
      cat="renal;NTI", why="Narrow therapeutic index; renally cleared; boxed toxicity warning; serum-level-guided dosing; renal impairment guidance in PLR label.",
      cit="FDA-NTI-PSG;BOXED-WARNING;RLD-LABEL", focus="starting dose/titration, target serum levels (mEq/L), renal impairment statement (CrCl 30-89 / <30), pediatric >=7 y weight bands.",
      pit="RxNorm has two INs (42351 lithium carbonate; 6448 lithium) -- lithium citrate solution is a different group; mEq vs mg expression."),
 dict(ing="VANCOMYCIN HYDROCHLORIDE", dfr="INJECTABLE;INJECTION", inn=["vancomycin"], pin="vancomycin hydrochloride", scdf="1807507", rld=[],
      cat="renal;pediatric", why="Renal dose adjustment and TDM; nephro/ototoxicity; pediatric/neonatal mg/kg. INCLUDED WITH CAVEAT: Orange Book lists NO RLD for this DF;Route (old antibiotic), only RS ANDAs -> consensus-based comparison.",
      cit="RLD-LABEL;FDA-RENAL-2024", focus="renal impairment initial dose and interval/TDM statement; mg/kg (15 mg/kg) vs fixed 2 g/day; neonatal/pediatric mg/kg; infusion rate (<=10 mg/min).",
      pit="No RLD: compare against group consensus (rule C3); many premixed/505(b)(2) NDAs (Tyzavan, ready-to-use) are separate OB groups; oral capsules are a different product."),
 dict(ing="CEFEPIME HYDROCHLORIDE", dfr="INJECTABLE;INJECTION", inn=["cefepime"], pin="cefepime hydrochloride", scdf="1665087", rld=["N050679"],
      cat="renal;pediatric", why="Neurotoxicity/non-convulsive status epilepticus when not renally adjusted (FDA 2012); CrCl-banded table; pediatric mg/kg.",
      cit="FDA-DSC-CEFEPIME-2012;RLD-LABEL;FDA-RENAL-2024", focus="CrCl 30-60 / 11-29 / <11 maintenance by regimen; HD/CAPD; pediatric 50 mg/kg q8-12h max adult dose.",
      pit="MAXIPIME (vial) discontinued => RS ANDA203704; Baxter/B. Braun premix NDAs (N050817/N050821) are also RLD=Yes in this DF;Route but a different presentation (505(b)(2)) -- partition by presentation."),
 dict(ing="MEROPENEM", dfr="INJECTABLE;INJECTION", inn=["meropenem"], pin=None, scdf="1722933", rld=["N050706"],
      cat="renal;pediatric", why="CrCl-banded dose/interval table; seizure risk; pediatric mg/kg incl. neonates.",
      cit="RLD-LABEL;FDA-RENAL-2024", focus="CrCl 26-50 / 10-25 / <10 dose and interval; pediatric mg/kg q8h with caps; neonatal by GA/PNA.",
      pit="MERREM IV discontinued => RS ANDA091404; duplex/NaCl premix (N202106, N215212) are separate POWDER;INTRAVENOUS group."),
 dict(ing="COLCHICINE", dfr="TABLET;ORAL", strength_re=r"^0\.6MG", inn=["colchicine"], pin=None, scdf="371624", rld=["N022352"],
      cat="renal;hepatic;NTI", why="Narrow margin; fatal toxicity with CYP3A4/P-gp inhibitors and renal/hepatic impairment; RLD dose-adjustment tables -- and those adjustments are the subject of Colcrys method-of-use patents (carve-out test case).",
      cit="RLD-LABEL;OB-PATENT-USE;FDA-RENAL-2024", focus="renal (CrCl 30-80 / <30 / dialysis) gout flare & prophylaxis doses; hepatic; DDI dose-reduction table; FMF dosing; max 1.2 mg (flare).",
      pit="COLCRYS discontinued => RS ANDA203976 (Par/PH Health); LODOCO 0.5 mg (N215727, CV indication) is a different RLD -- restrict to 0.6 mg; Mitigare capsules are a 505(b)(2) RLD (different group). Active Colcrys use-code patents (to 2029) => gout/FMF section viii carve-outs may be legitimate, but removing renal/DDI safety dosing for retained indications is NOT."),
 dict(ing="DABIGATRAN ETEXILATE MESYLATE", dfr="CAPSULE;ORAL", inn=["dabigatran etexilate"], pin="dabigatran etexilate mesylate", scdf="1037044", rld=["N022512"],
      cat="renal;ISMP_HA", why="DOAC (ISMP high-alert); dose depends on CrCl (75 mg bid at CrCl 15-30 for AF); renally cleared.",
      cit="ISMP-COMM-2021;RLD-LABEL;FDA-RENAL-2024", focus="CrCl bands per indication (AF vs VTE), P-gp inhibitor + renal combinations, conversion/peri-procedural hold times by CrCl.",
      pit="Active use-code patent U-1759 (idarucizumab reversal, to 2031) => a carve-out of that reversal text is legitimate; pellets (pediatric) are a separate RLD; RxNorm has a second IN 'dabigatran' (1546356)."),
 dict(ing="RIVAROXABAN", dfr="TABLET;ORAL", inn=["rivaroxaban"], pin=None, scdf="1114197", rld=["N022406"],
      cat="renal;hepatic;ISMP_HA;pediatric", why="DOAC (ISMP high-alert); CrCl-based dosing (AF 15 mg if CrCl<=50); avoid in Child-Pugh B/C; pediatric weight bands.",
      cit="ISMP-COMM-2021;RLD-LABEL;OB-PATENT-USE", focus="CrCl thresholds per indication; hepatic avoid; pediatric kg bands; with-food requirement for 15/20 mg.",
      pit="Extensive active once-daily method-of-use patents on 10/15/20 mg (to 2034) incl. pediatric use codes => skinny labels expected; 2.5 mg has no listed patents. Suspension (Yulzety, N221033) separate."),
 dict(ing="APIXABAN", dfr="TABLET;ORAL", inn=["apixaban"], pin=None, scdf="1364434", rld=["N202155"],
      cat="renal;ISMP_HA;pediatric", why="DOAC (ISMP high-alert); dose-reduction criteria (age/weight/SCr) and ESRD dosing; pediatric VTE now on label.",
      cit="ISMP-COMM-2021;RLD-LABEL;OB-PATENT-USE", focus="2-of-3 criteria (age>=80, wt<=60 kg, SCr>=1.5) for 2.5 mg bid; ESRD on dialysis; pediatric weight-based.",
      pit="Few ANDAs (2 applicants) and generic marketing status uncertain; NPP + PED exclusivity (to 2028) => pediatric 505A(o) carve-out legitimate; sprinkle/suspension forms separate."),
 dict(ing="SITAGLIPTIN PHOSPHATE", dfr="TABLET;ORAL", inn=["sitagliptin"], pin="sitagliptin phosphate", scdf="665032", rld=["N021995"],
      cat="renal", why="eGFR-banded dose (100/50/25 mg); RLD changed renal metric over time (lag test).",
      cit="RLD-LABEL;FDA-RENAL-2024", focus="eGFR >=45 / 30-45 / <30 incl. dialysis dose; metric (eGFR vs CrCl).",
      pit="Generics: compound patent expired Nov 2026 but PED to May 2027 -- ANDA SPLs may be sparse; ZITUVIO (sitagliptin free base, N211566) is a separate 505(b)(2) RLD."),
 dict(ing="SPIRONOLACTONE", dfr="TABLET;ORAL", inn=["spironolactone"], pin=None, scdf="373946", rld=["N012151"],
      cat="renal", why="Hyperkalemia; eGFR-based dosing in heart failure and contraindication thresholds in PLR RLD (lag test vs old-format generics).",
      cit="RLD-LABEL;FDA-RENAL-2024", focus="HF dose by eGFR (>50 / 30-50), not recommended <30, K+ thresholds; hepatic cirrhosis initiation in hospital.",
      pit="CaroSpir suspension (N209478) not bioequivalent mg-for-mg -- separate group."),
 dict(ing="ATENOLOL", dfr="TABLET;ORAL", inn=["atenolol"], pin=None, scdf="370619", rld=["N018240"],
      cat="renal", why="Renally cleared beta-blocker with explicit CrCl max-dose table (50 mg/day at 15-35, 25 mg/day <15).",
      cit="RLD-LABEL;FDA-RENAL-2024", focus="CrCl 15-35 / <15 max daily dose; HD post-dialysis 25-50 mg.",
      pit="Old-format label; atenolol/chlorthalidone combo excluded."),
 dict(ing="BACLOFEN", dfr="TABLET;ORAL", inn=["baclofen"], pin=None, scdf="370985", rld=["N017851"],
      cat="renal", why="Renal excretion; encephalopathy/toxicity in CKD; RLD-family labels updated with renal guidance.",
      cit="RLD-LABEL;FDA-RENAL-2024", focus="renal impairment statement (reduce dose / caution) ; max 80 mg/day; titration.",
      pit="LIORESAL tablets discontinued => RS ANDA072235 (Teva); several 505(b)(2) oral liquids/granules (Ozobax, Fleqsuvy, Lyvispah) are separate RLDs with newer renal language -- do not use as comparator."),
 dict(ing="DOFETILIDE", dfr="CAPSULE;ORAL", inn=["dofetilide"], pin=None, scdf="374623", rld=["N020931"],
      cat="renal;NTI", why="Boxed warning: CrCl-based dose (500/250/125 mcg bid, contraindicated <20) and QTc-guided adjustment; torsade risk.",
      cit="BOXED-WARNING;RLD-LABEL;FDA-RENAL-2024", focus="CrCl >60 / 40-60 / 20-<40 / <20 doses; QTc steps; mcg vs mg expression.",
      pit="Strengths in OB as 0.125/0.25/0.5 MG but labels state mcg -- unit expression check (D1) must normalise."),
 dict(ing="SOTALOL HYDROCHLORIDE", dfr="TABLET;ORAL", inn=["sotalol"], pin="sotalol hydrochloride", scdf="373937", rld=["N019865", "N021151"],
      cat="renal;NTI", why="Boxed warning: CrCl-based dosing interval and in-hospital initiation; QT-related proarrhythmia.",
      cit="BOXED-WARNING;RLD-LABEL;FDA-RENAL-2024", focus="CrCl >60 / 40-60 / <40 interval (AF: contraindicated <40); initiation/QT criteria; IV loading conversion.",
      pit="Two RLDs (BETAPACE ventricular vs BETAPACE AF) with different renal rules -- partition by each ANDA's reference (TE/approval letter); current Legacy SPL combines both."),
 dict(ing="OSELTAMIVIR PHOSPHATE", dfr="CAPSULE;ORAL", inn=["oseltamivir"], pin="oseltamivir phosphate", scdf="374615", rld=["N021087"],
      cat="renal;pediatric", why="CrCl-banded dose for treatment/prophylaxis incl. ESRD/HD; pediatric weight bands; mg vs mL errors.",
      cit="RLD-LABEL;FDA-RENAL-2024", focus="CrCl >30-60 / >10-30 / ESRD HD/CAPD; pediatric kg bands (<=15, 15-23, 23-40, >40) and infant mg/kg.",
      pit="Only 75 mg RLD strength marketed (30/45 mg discontinued); suspension is a separate group (concentration change 12 -> 6 mg/mL historic)."),
 dict(ing="METHOTREXATE SODIUM", dfr="TABLET;ORAL", inn=["methotrexate"], pin="methotrexate sodium", scdf="372836", rld=["N008085"],
      cat="renal;ISMP_HA;pediatric", why="ISMP special-emphasis high-alert (daily-instead-of-weekly fatal errors); renal elimination; pJIA dosing.",
      cit="ISMP-COMM-2021;BOXED-WARNING;RLD-LABEL", focus="weekly dosing statements; renal impairment dose reduction/avoid; max weekly dose per indication; pediatric mg/m2.",
      pit="RLD N008085 discontinued => RS ANDA040054 (Hikma); TREXALL (A040385) is an RS with different strengths; Xatmep/Jylamvo oral solutions are 505(b)(2) RLDs."),
 dict(ing="WARFARIN SODIUM", dfr="TABLET;ORAL", inn=["warfarin"], pin="warfarin sodium", scdf="374319", rld=["N009218"],
      cat="NTI;ISMP_HA", why="NTI and ISMP high-alert antithrombotic; INR-guided dosing; color-coded strengths.",
      cit="FDA-NTI-PSG;ISMP-COMM-2021;BOXED-WARNING", focus="initial dose statements (2-5 mg), elderly/Asian/CYP2C9-VKORC1 table, hepatic impairment caution, conversion from heparin.",
      pit="COUMADIN discontinued (no originator SPL on DailyMed) => RS ANDA040616 (Pliva/Teva); pharmacogenomic dosing table is legitimately present in all."),
 dict(ing="OXYCODONE HYDROCHLORIDE", dfr="TABLET;ORAL", inn=["oxycodone"], pin="oxycodone hydrochloride", scdf="373198", rld=["N021011"],
      cat="hepatic;renal;ISMP_HA", why="Opioid (ISMP high-alert); hepatic impairment start 1/3-1/2 dose; renal caution; 2023 opioid label update.",
      cit="ISMP-COMM-2021;FDA-OPIOID-LABEL-2023;RLD-LABEL", focus="initial dose, hepatic/renal initiation, opioid-tolerant-only strengths, conversion statements.",
      pit="OXAYDO (abuse-deterrent, N202080, DISCN) is a separate RLD; ER (OxyContin) separate group; lag after 2023 update."),
 dict(ing="MORPHINE SULFATE", dfr="TABLET, EXTENDED RELEASE;ORAL", inn=["morphine"], pin="morphine sulfate", scdf="372960", rld=["N019516"],
      cat="hepatic;renal;ISMP_HA", why="ER opioid (ISMP high-alert); 100/200 mg opioid-tolerant only; hepatic/renal initiation; conversion tables.",
      cit="ISMP-COMM-2021;FDA-OPIOID-LABEL-2023;BOXED-WARNING;RLD-LABEL", focus="q12h vs q8h; opioid-tolerant definitions; hepatic/renal low start; conversion factors.",
      pit="ARYMO ER and MORPHABOND ER are discontinued separate RLDs (abuse-deterrent) -- not comparators; MS CONTIN 100/200 mg discontinued."),
 dict(ing="HYDROMORPHONE HYDROCHLORIDE", dfr="TABLET;ORAL", inn=["hydromorphone"], pin="hydromorphone hydrochloride", scdf="370654", rld=["N019892"],
      cat="hepatic;renal;ISMP_HA", why="High-potency opioid (ISMP high-alert); start at 25% (hepatic moderate / renal) or 50% of usual dose per RLD.",
      cit="ISMP-COMM-2021;FDA-OPIOID-LABEL-2023;RLD-LABEL", focus="hepatic/renal initiation fractions; initial 2-4 mg q4-6h; conversion.",
      pit="Few ANDA applicants (3); liquid (Dilaudid oral solution) separate."),
 dict(ing="METHADONE HYDROCHLORIDE", dfr="TABLET;ORAL", inn=["methadone"], pin="methadone hydrochloride", scdf="372808", rld=["N006134"],
      cat="ISMP_HA;hepatic;renal", why="Opioid (ISMP high-alert); QT prolongation; complex conversion; OUD vs pain dosing.",
      cit="ISMP-COMM-2021;BOXED-WARNING;FDA-OPIOID-LABEL-2023", focus="initial 2.5 mg q8-12h; conversion table caps; OUD initial 20-30 mg max 40 mg day 1; hepatic/renal caution.",
      pit="DOLOPHINE discontinued (only repackager copies on DailyMed under N006134) => RS ANDA040517 (SpecGx); dispersible tablets (Diskets) separate group."),
 dict(ing="PHENYTOIN SODIUM", dfr="CAPSULE;ORAL", inn=["phenytoin"], pin="phenytoin sodium", scdf="373435", rld=["A084349"],
      cat="NTI;ISMP_HA;hepatic;pediatric", why="NTI, ISMP high-alert; salt (sodium, 92% phenytoin) vs acid formulations -- 8% dose difference; extended vs prompt; pediatric mg/kg.",
      cit="FDA-NTI-PSG;ISMP-COMM-2021;RLD-LABEL", focus="loading/maintenance mg and mg/kg, salt-vs-acid equivalence statement, once-daily only for extended, hepatic/hypoalbuminemia guidance.",
      pit="RLD is itself an old ANDA (A084349 DILANTIN, RLD=Yes); PHENYTEK 300 mg is an RS; chewable/suspension (acid) are separate groups -- cross-group comparisons invalid."),
 dict(ing="TACROLIMUS", dfr="CAPSULE;ORAL", inn=["tacrolimus"], pin=None, scdf="374015", rld=["N050708"],
      cat="NTI;ISMP_HA;hepatic;pediatric", why="NTI immunosuppressant (ISMP high-alert); trough-guided; hepatic impairment lower dose; IR vs ER substitution errors.",
      cit="FDA-NTI-PSG;ISMP-COMM-2021;BOXED-WARNING;RLD-LABEL", focus="initial mg/kg/day by transplant type; hepatic/renal impairment; target trough ranges; pediatric mg/kg.",
      pit="Active orphan exclusivity ODE-360 (lung transplant, to 2028-07-16) => carve-out of lung-transplant dosing legitimate; Astagraf XL / Envarsus XR are separate RLDs."),
 dict(ing="GLYBURIDE", dfr="TABLET;ORAL", strength_re=r"^(1\.25|2\.5|5)MG", inn=["glyburide"], pin=None, scdf="372333", rld=["N017532", "N017498"],
      cat="renal;ISMP_HA", why="Sulfonylurea (ISMP high-alert); prolonged hypoglycemia in renal impairment/elderly.",
      cit="ISMP-COMM-2021;RLD-LABEL", focus="initial 2.5-5 mg (1.25 mg in renal/hepatic/elderly), max 20 mg/day; renal/hepatic conservative dosing.",
      pit="Conventional (DIABETA AB2 / MICRONASE AB1) vs micronized (GLYNASE, 1.5/3/6 mg) are NOT bioequivalent -- RxNorm SCDF merges them; partition by strength/TE code."),
 dict(ing="DIVALPROEX SODIUM", dfr="TABLET, DELAYED RELEASE;ORAL", inn=["valproate"], pin="divalproex sodium", scdf="808542", rld=["N018723"],
      cat="hepatic;ISMP_HA;pediatric", why="Boxed hepatotoxicity (contraindicated in hepatic disease; children <2 y highest risk); ISMP lists valproic acid; mg/kg dosing.",
      cit="ISMP-COMM-2021;BOXED-WARNING;RLD-LABEL", focus="mg/kg/day start and max (60 mg/kg/day); hepatic contraindication; elderly reduced start; DR vs ER conversion.",
      pit="Depakote ER (N021168) and sprinkle capsules (N019680) are separate RLDs; RxNorm IN is 'valproate'."),
 dict(ing="LAMOTRIGINE", dfr="TABLET;ORAL", inn=["lamotrigine"], pin=None, scdf="372567", rld=["N020241"],
      cat="hepatic;ISMP_HA;pediatric", why="ISMP high-alert; escalation-dependent serious rash; dose differs with valproate/enzyme inducers; hepatic impairment reductions; pediatric mg/kg.",
      cit="ISMP-COMM-2021;BOXED-WARNING;FDA-DSC-LAMOTRIGINE-NAME;RLD-LABEL", focus="escalation tables (with/without valproate, inducers), hepatic moderate/severe -25%/-50%, pediatric mg/kg weight bands.",
      pit="ODT/XR/CD are separate RLDs; Lamictal SPL covers multiple forms (kit/starter packs)."),
 dict(ing="ACETAMINOPHEN", dfr="SOLUTION;INTRAVENOUS", inn=["acetaminophen"], pin=None, scdf="1803956", rld=["N022450", "N204957", "N206968"],
      cat="hepatic;pediatric", why="Weight-based pediatric dosing with 10-fold/mg-vs-mL error history; hepatic impairment max; 4 g/day adult cap.",
      cit="BOXED-WARNING;RLD-LABEL;OB-PATENT-USE", focus="mg/kg (12.5 mg/kg q4h / 15 mg/kg q6h) and per-day caps by weight/age; neonate dosing; hepatic impairment/alcohol caution; minimum interval.",
      pit="OFIRMEV discontinued but its 'modified dosing regimen' use-code patents remain listed (to 2032) => regimen carve-outs may be legitimate; B. Braun/Hikma 505(b)(2) NDAs are also RLD=Yes -- determine each ANDA's reference (TE AP1/AP2); OTC oral acetaminophen never paired."),
 dict(ing="AMOXICILLIN", dfr="FOR SUSPENSION;ORAL", inn=["amoxicillin"], pin=None, scdf="370576", rld=["N050760", "N050460"],
      cat="pediatric;renal", why="Pediatric mg/kg dosing in mL of suspension (pediatric liquid requiring measurement = ISMP high-alert class); renal adjustment.",
      cit="ISMP-COMM-2021;RLD-LABEL", focus="mg/kg/day q8h vs q12h by infection severity; <3 months max 30 mg/kg/day; GFR <30 avoid 875 mg; HD.",
      pit="Only AMOXIL 400 mg/5 mL (N050760) RLD marketed; 125/200/250 strengths discontinued; capsules/tablets share label."),
 dict(ing="AMOXICILLIN; CLAVULANATE POTASSIUM", dfr="FOR SUSPENSION;ORAL", inn=["amoxicillin", "clavulanate"], pin="clavulanate potassium", scdf="617301", rld=["N050575", "N050725", "N050755"],
      cat="pediatric;renal", why="Pediatric mg/kg; amoxicillin:clavulanate ratio-specific products (4:1, 7:1, 14:1 ES-600) not interchangeable; renal restrictions.",
      cit="ISMP-COMM-2021;RLD-LABEL", focus="mg/kg/day amoxicillin component by ratio, ES-600 90 mg/kg/day, <12 weeks 30 mg/kg/day, GFR<30 restriction.",
      pit="Three RLD applications in one DF;Route (Augmentin 125/250 N050575, 200/400 N050725 DISCN, ES-600 N050755) -- partition by strength/ratio."),
 dict(ing="CEFDINIR", dfr="FOR SUSPENSION;ORAL", inn=["cefdinir"], pin=None, scdf="371326", rld=["N050749"],
      cat="pediatric;renal", why="Pediatric mg/kg (14 mg/kg/day, max 600 mg/day); renal adjustment CrCl<30.",
      cit="ISMP-COMM-2021;RLD-LABEL;FDA-RENAL-2024", focus="7 mg/kg q12h or 14 mg/kg q24h; 600 mg/day cap; CrCl<30 => 7 mg/kg (max 300 mg) daily; HD.",
      pit="OMNICEF discontinued => RS ANDA065473; 125 vs 250 mg/5 mL concentrations."),
 dict(ing="ONDANSETRON HYDROCHLORIDE", dfr="TABLET;ORAL", inn=["ondansetron"], pin="ondansetron hydrochloride", scdf="373148", rld=["N020103"],
      cat="hepatic;pediatric", why="Severe hepatic impairment max 8 mg/day; pediatric 4-11 y dosing; QT.",
      cit="RLD-LABEL;FDA-HEPATIC", focus="Child-Pugh C max 8 mg/day; pediatric age bands; 24 mg single-dose HEC regimen.",
      pit="ZOFRAN discontinued => RS ANDA077303; ODT (ondansetron base) separate group; strengths 'EQ x MG BASE'."),
]


def read_tilde(path):
    with open(path, encoding="latin-1") as f:
        hdr = f.readline().rstrip("\n").split("~")
        for ln in f:
            v = ln.rstrip("\n").split("~")
            yield dict(zip(hdr, v))


def pdate(s):
    try:
        return datetime.datetime.strptime(s.strip(), "%b %d, %Y").date()
    except Exception:
        return None


def clean_strength(s):
    return s.split("**")[0].strip()


REPACK = re.compile(r"REMEDYREPACK|BRYANT RANCH|PROFICIENT RX|A-S MEDICATION|APHENA|PD-RX|DIRECT[ _]?RX|QPHARMA|UNIT DOSE|NORTHWIND|CARDINAL HEALTH|PHYSICIANS TOTAL CARE|REBEL DISTRIB|STAT RX|NUCARE|PREFERRED PHARMA|LAKE ERIE|QUALITY CARE|AIDAREX|AMERICAN HEALTH PACKAGING|AVERA MCKENNAN|CARILION|CLINICAL SOLUTIONS|MEDSOURCE|H\.?J\.? HARKINS|DENTON|ALLEGIS|COUPLER|ASCLEMED|HENRY SCHEIN|REPACK|RXCHANGE|NCS HEALTHCARE|SAFECOR|ATLANTIC BIOLOGICALS|GOLDEN STATE MEDICAL|BLENHEIM|LIBERTY PHARM|MEDVANTX|PRECISION DOSE|ADVANCED RX|READYMEDS|MED-HEALTH|REDPHARM|HEALTHFIRST|HF ACQUISITION|PROPHARMA DISTRIBUTION|MAJOR PHARMACEUTICALS|ST\.? MARY", re.I)


def norm_words(s):
    s = re.sub(r"[^A-Z0-9 ]", " ", s.upper())
    stop = {"INC", "LLC", "LTD", "CORP", "CO", "USA", "US", "PHARMA", "PHARMS", "PHARMACEUTICALS", "PHARMACEUTICAL", "LABS", "LABORATORIES", "THE", "OF", "DIV", "LIMITED", "HOLDINGS", "SUB", "AND"}
    return {w for w in s.split() if w not in stop and len(w) > 2}


def pick_spl(spls, applicant_names):
    if not isinstance(spls, list) or not spls:
        return None, "NONE_FOUND"
    lab = lambda x: (re.search(r"\[([^\]]*)\]?\s*$", x["title"]) or [None, ""])[1]
    key = lambda x: (pdate(x["published_date"]) or datetime.date.min, int(x["spl_version"]))
    want = set()
    for a in applicant_names:
        want |= norm_words(a)
    match = [x for x in spls if want & norm_words(lab(x)) and not REPACK.search(lab(x))]
    if match:
        return max(match, key=key), "AUTO_MATCH_APPLICANT"
    nonrep = [x for x in spls if not REPACK.search(lab(x))]
    if nonrep:
        return max(nonrep, key=key), "AUTO_CHECK"
    return None, "NONE_FOUND(only repackager SPLs)"


def http_json(url):
    time.sleep(0.25)  # <= 4 req/s
    req = urllib.request.Request(url, headers={"User-Agent": "label-audit/0.1 (research)"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ob", required=True)
    here = os.path.dirname(os.path.abspath(__file__))
    ap.add_argument("--rxnav", default=os.path.join(here, "cache", "rxnav_lookup_20261207.json"))
    ap.add_argument("--dailymed", default=os.path.join(here, "cache", "dailymed_spls_by_application_20261207.json"))
    ap.add_argument("--asof", default="2026-12-07")
    ap.add_argument("--out", default=os.path.join(here, "targets.csv"))
    ap.add_argument("--carveouts-out", default=os.path.join(here, "ob_carveout_grounds.json"))
    ap.add_argument("--refresh-dailymed", action="store_true")
    args = ap.parse_args()
    asof = datetime.date.fromisoformat(args.asof)

    prods = list(read_tilde(os.path.join(args.ob, "products.txt")))
    pats = list(read_tilde(os.path.join(args.ob, "patent.txt")))
    excl = list(read_tilde(os.path.join(args.ob, "exclusivity.txt")))
    rx = json.load(open(args.rxnav))
    dm = json.load(open(args.dailymed)) if os.path.exists(args.dailymed) else {}

    def rx_lookup(name, want_tty):
        r = rx.get(name)
        if not r:
            return None
        for x in r["ids"]:
            if x["tty"] == want_tty or (want_tty == "IN" and x["tty"] == "IN"):
                return x
        return None

    def scdf_name(scdf):
        for r in rx.values():
            for x in r["ids"]:
                for a, b, t in x.get("scdf", []):
                    if a == scdf:
                        return b
        return None

    rows, carve = [], {}
    for i, t in enumerate(T, 1):
        grp = [p for p in prods if p["Ingredient"] == t["ing"] and p["DF;Route"] == t["dfr"]]
        if t.get("strength_re"):
            grp = [p for p in grp if re.match(t["strength_re"], clean_strength(p["Strength"]))]
        rld_rows = [p for p in grp if p["RLD"] == "Yes"]
        rs_rows = [p for p in grp if p["RS"] == "Yes" and p["Type"] == "RX"]
        rld_apps = sorted({p["Appl_Type"] + p["Appl_No"] for p in rld_rows})
        expected = sorted(t["rld"])
        if not expected and not rld_apps:
            rld_ver = "OK: Orange Book lists NO RLD for this DF;Route (RS only)"
        elif expected and set(expected) <= set(rld_apps):
            rld_ver = f"OK: Orange Book products.txt RLD=Yes for {','.join(rld_apps)}"
            if set(rld_apps) - set(expected):
                rld_ver += f" (also RLD=Yes in this DF;Route, other presentation/505(b)(2): {','.join(sorted(set(rld_apps)-set(expected)))})"
        else:
            rld_ver = f"MISMATCH/UNVERIFIED: expected {expected}, OB RLD=Yes {rld_apps}"
        exp_rows = [p for p in rld_rows if p["Appl_Type"] + p["Appl_No"] in expected]
        types = {p["Type"] for p in exp_rows}
        status = "RX" if types == {"RX"} else "DISCN" if types == {"DISCN"} else ("MIXED(" + "/".join(sorted(types)) + ")" if types else "NONE")
        rs_apps = sorted({p["Appl_Type"] + p["Appl_No"] + ":" + p["Applicant"] for p in rs_rows})
        if len(expected) > 1:
            rule = "MULTI_RLD_PARTITION"
        elif not expected:
            rule = "NO_RLD_USE_RS"
        elif "RX" in types:
            rule = "RLD_MARKETED"
        else:
            rule = "RLD_DISCN_USE_RS"
        if rule == "RLD_MARKETED" or (rule == "MULTI_RLD_PARTITION" and "RX" in types):
            comp_rows = [p for p in exp_rows if p["Type"] == "RX"]
        else:
            comp_rows = [p for p in rs_rows if p["Appl_Type"] == "A"] or rs_rows
        comp_apps = []
        for p in comp_rows:
            a = p["Appl_Type"] + p["Appl_No"]
            if a not in comp_apps:
                comp_apps.append(a)
        comp_app = comp_apps[0] if comp_apps else ""
        dmkey = ("NDA" if comp_app.startswith("N") else "ANDA") + comp_app[1:] if comp_app else ""
        if args.refresh_dailymed and dmkey:
            d = http_json("https://dailymed.nlm.nih.gov/dailymed/services/v2/spls.json?pagesize=100&application_number=" + dmkey)
            dm[dmkey] = [{"setid": x["setid"], "title": x["title"], "spl_version": x["spl_version"], "published_date": x["published_date"]} for x in d.get("data", [])]
        applicants = {p["Applicant"] for p in comp_rows} | {p.get("Applicant_Full_Name", "") for p in comp_rows}
        spl, spl_status = pick_spl(dm.get(dmkey), applicants)
        andas = [p for p in grp if p["Appl_Type"] == "A" and p["Type"] == "RX"]
        # patents / exclusivity on expected RLD applications
        uc, ex = set(), set()
        for a in expected:
            ty, no = a[0], a[1:]
            mine = [p for p in pats if p["Appl_Type"] == ty and p["Appl_No"] == no]
            # "<patent>*PED" rows carry the 6-month pediatric extension and no use code:
            # the extension applies to the base patent's use codes (product-specific).
            ped = {(p["Patent_No"].split("*")[0], p["Product_No"]): pdate(p["Patent_Expire_Date_Text"])
                   for p in mine if p["Patent_No"].endswith("*PED")}
            for p in mine:
                d = pdate(p["Patent_Expire_Date_Text"])
                d = max(filter(None, [d, ped.get((p["Patent_No"], p["Product_No"]))]), default=None)
                if d and d >= asof and p["Patent_Use_Code"]:
                    uc.add((p["Patent_Use_Code"], d.isoformat()))
            for e in excl:
                if e["Appl_Type"] == ty and e["Appl_No"] == no:
                    d = pdate(e["Exclusivity_Date"])
                    if d and d >= asof:
                        ex.add((e["Exclusivity_Code"], d.isoformat()))
        ucs = {}
        for c, d in uc:
            ucs[c] = max(ucs.get(c, d), d)
        uc_txt = "; ".join(f"{c}(to {d}): {USE_CODE_TEXT.get(c, '(text not captured; check OB use-code list)')}" for c, d in sorted(ucs.items()))
        ex_txt = "; ".join(f"{c}@{d}: {USE_CODE_TEXT.get(c.split('*')[0], '(text not captured)')}" for c, d in sorted(ex))
        has_carve = bool(ucs) or bool(ex)
        carve[f"T{i:02d}"] = {"ingredient": t["ing"], "df_route": t["dfr"], "rld": expected,
                              "use_codes": {c: {"latest_expiry": d, "text": USE_CODE_TEXT.get(c)} for c, d in ucs.items()},
                              "exclusivities": [{"code": c, "expires": d} for c, d in sorted(ex)]}
        # RxNorm
        ins = [rx_lookup(n, "IN") for n in t["inn"]]
        pin = rx_lookup(t["pin"], "PIN") if t.get("pin") else None
        rx_ok = all(ins) and (pin is not None or not t.get("pin")) and scdf_name(t["scdf"])
        rows.append({
            "target_id": f"T{i:02d}",
            "ob_ingredient": t["ing"], "ob_df_route": t["dfr"],
            "dosage_form": t["dfr"].split(";")[0], "route": t["dfr"].split(";")[1],
            "rxnorm_in_rxcui": ";".join(x["rxcui"] if x else "?" for x in ins),
            "rxnorm_in_name": ";".join(x["name"] if x else "?" for x in ins),
            "rxnorm_pin_rxcui": pin["rxcui"] if pin else "", "rxnorm_pin_name": pin["name"] if pin else "",
            "rxnorm_scdf_rxcui": t["scdf"], "rxnorm_scdf_name": scdf_name(t["scdf"]) or "?",
            "rxcui_verified": "RxNav 2026-12-07 exact-name lookup (tty IN/PIN confirmed; SCDF via /related)" if rx_ok else "UNVERIFIED",
            "rld_appl": ";".join(expected) if expected else "NONE",
            "rld_trade_name": ";".join(sorted({p["Trade_Name"] for p in exp_rows})),
            "rld_applicant": ";".join(sorted({p["Applicant"] for p in exp_rows})),
            "rld_strengths": ";".join(f'{clean_strength(p["Strength"])}[{p["Type"]}]' for p in exp_rows),
            "rld_marketing_status": status,
            "rs_appl": ";".join(rs_apps),
            "comparator_rule": rule,
            "comparator_appl": comp_app,
            "comparator_spl_setid": spl["setid"] if spl else "",
            "comparator_spl_version": spl["spl_version"] if spl else "",
            "comparator_spl_published": spl["published_date"] if spl else "",
            "comparator_spl_labeler": ((re.search(r"\[([^\]]*)\]?\s*$", spl["title"]) or [None, ""])[1] if spl else ""),
            "comparator_spl_status": spl_status,
            "n_rx_anda_products": len(andas),
            "n_rx_anda_applicants": len({p["Applicant"] for p in andas}),
            "active_patent_use_codes": uc_txt, "active_exclusivities": ex_txt,
            "carveout_grounds": "YES" if has_carve else "NO",
            "rld_verified": rld_ver + f" [EOBZIP, asof {args.asof}]",
            "categories": t["cat"], "why_included": t["why"], "citations": t["cit"],
            "dosing_focus": t["focus"], "pitfalls": t["pit"],
        })
    with open(args.out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    json.dump(carve, open(args.carveouts_out, "w"), indent=1)
    if args.refresh_dailymed:
        json.dump(dm, open(args.dailymed, "w"), indent=1)
    bad = [r["target_id"] for r in rows if r["rxcui_verified"] == "UNVERIFIED" or r["rld_verified"].startswith("MISMATCH")]
    print(f"wrote {len(rows)} targets to {args.out}; unverified/mismatch: {bad or 'none'}", file=sys.stderr)


if __name__ == "__main__":
    main()
