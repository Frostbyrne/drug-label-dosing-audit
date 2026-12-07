METHODOLOGY REPORT: Cross-manufacturer dosing discrepancies in US drug labels (openFDA / DailyMed SPL)
Role: methodology. Nothing was posted anywhere. Scratch space is /tmp/label-scout-methodology/ (about 200 KB of extracted guidance text, no bulk downloads). Each item below is marked [V] if I checked it this session against a primary document or the live API, or [S] if it rests on secondary or search-summary sources and should be re-checked before anyone cites it.

======================================================================
0. KEY FACTS FOUND THIS SESSION (live API, 2026-12-07)
======================================================================
- [V] openFDA /drug/label had 265,420 labels at last_updated 2026-12-04. 178,577 of them (_missing_:openfda) have no harmonized `openfda` block, so there is no application_number, generic_name or route to group on. That set is mostly OTC, unapproved and other non-application labels. They need grouping by SPL product data or by text, or they should be excluded.
- [V] Example: gabapentin + ORAL gives 409 labels from 91 "manufacturer_name" values. The top labelers are all repackagers or relabelers: Bryant Ranch Prepack has 76, Proficient Rx 36, RemedyRepack 27, Aphena 24, A-S Medication 23. Collapse labels to the underlying application (ANDA/NDA number) before comparing. Otherwise one stale ANDA text is counted dozens of times, and repackager lag gets mistaken for manufacturer discrepancy.
- [V] The RLD flag is available without bulk downloads. openFDA /drug/drugsfda products[] has `reference_drug` (Yes/No), `reference_standard`, `te_code`, `marketing_status`, `active_ingredients[].strength`. Example: NDA020235 (Neurontin) capsule 100/300/400 mg are reference_drug=Yes, and RS=Yes for 400 mg only.
- [V] openFDA `effective_time` is not the publication date. Neurontin set_id ee9ad9ed-6d9f-4ee1-9d7f-cfad438df388 shows version 47 with effective_time 20220712. DailyMed history shows v47 published Apr 10, 2026. Use DailyMed history (https://dailymed.nlm.nih.gov/dailymed/services/v2/spls/{setid}/history.json) for timing and lag analysis.
- [V] Flattened text loses table structure. In the openFDA `dosage_and_administration` text for Neurontin, Table 1 reads "Creatinine Clearance (mL/min) ... ≥ 60 900 to 3600 ... >30 to 59 400 to 1400 ... >15 to 29 200 to 700 ... 15 ... 100 to 300". The row label "15" is detached from its cells. Always parse `dosage_and_administration_table` (HTML, present in openFDA) or the SPL XML <table>, never the flattened string.
- [V] The RLD table itself has boundary gaps: ">30 to 59", ">15 to 29" and "≥60" leave CrCl = 30 and 59 < CrCl < 60 undefined. A generic that copies this is not discrepant. A generic that rewrites it as "30-59" is a difference in notation only. Treat bands as intervals and compare overlaps, not strings.
- [V] OTC example of a legitimate, manufacturer-specific max-dose difference: Tylenol Extra Strength (Kenvue, set_id 015a6179-bacb-452d-b594-4de628ddc11d) says "do not take more than 6 tablets in 24 hours" (500 mg each, so 3 g/day). Other acetaminophen 500 mg labels (Haleon 9d384e88-5c11-4600-ac6c-a38371570138; Melaleuca 7faf76b4-7f25-377d-e053-2a91aa0a19d4) say "8 caplets in 24 hours" (4 g/day). openFDA warns that OTC monograph labels are "not checked for conformance to the monograph" (https://open.fda.gov/apis/drug/label/). Note also that the query "8 caplets" matched only 4 single-ingredient labels, so wording ("caplets/tablets/gelcaps", "in 24 hours") varies and keyword search under-recalls.
- [V] Rx vs OTC example: an Rx ibuprofen ANDA (Aurobindo ANDA213794, set_id 00872852-680a-41b3-901b-b991b12a176d) says "Do not exceed 3200 mg total daily dose". OTC ibuprofen labels use lower Drug Facts limits. These are different products and must never be paired.
- [V] Combination-product pitfall: searching generic_name "acetaminophen" also returns multi-ingredient products, e.g. Lil' Drug Store 325 mg APAP + DXM + guaifenesin + phenylephrine, "8 caplets in 24 hours". Group on the full active-ingredient set plus strength, not on one ingredient.

======================================================================
1. LEGAL FRAMEWORK: WHAT DIFFERENCES ARE PERMITTED
======================================================================
1.1 Sameness rule and permitted differences [V]
- 21 CFR 314.94(a)(8)(iv): ANDA labeling "must be the same as the labeling approved for the reference listed drug". The exceptions are differences approved under a suitability petition (314.93) and differences arising "because the drug product and the reference listed drug are produced or distributed by different manufacturers". The rule gives examples: differences in expiration date, formulation, bioavailability or pharmacokinetics; labeling revisions made to comply with current FDA labeling guidelines or other guidance; and omission of an indication or other aspect of labeling protected by patent or by exclusivity under 505(j)(5)(F). https://www.law.cornell.edu/cfr/text/21/314.94
- 21 CFR 314.127(a)(7): FDA may refuse approval unless the differences "do not render the proposed drug product less safe or effective than the listed drug for all remaining, nonprotected conditions of use." https://www.law.cornell.edu/cfr/text/21/314.127
  For the audit, this sets the test. A carve-out may remove an indication and its dosing. It may not remove safety-critical dosing (renal or hepatic adjustment, max dose, contraindications) for the indications that remain.
- 21 CFR 314.150(b)(10): FDA may withdraw an ANDA whose labeling "is no longer consistent with that for the listed drug". The exceptions are differences approved in the ANDA and later patent or exclusivity-driven differences that don't make the drug less safe or effective. https://www.law.cornell.edu/cfr/text/21/314.150
- Section viii (method-of-use) statement: 314.94(a)(12)(iii). The ANDA states that a method-of-use patent "does not claim a proposed indication or other condition of use" and carves that use out of the label (a "skinny label"). [V] https://www.law.cornell.edu/cfr/text/21/314.94
  Background [S]: CRS, "Skinny Labels" for Generic Drugs Under Hatch-Waxman (IF12700), https://www.everycrsreport.com/reports/IF12700.html. Carve-outs can reach several sections (D&A, Clinical Studies, Medication Guide).
- Pediatric carve-outs: FDCA 505A(o), 21 U.S.C. 355a(o) [V]. A (b)(2) or (j) drug is not ineligible or misbranded because its labeling "omits a pediatric indication or any other aspect of labeling pertaining to pediatric use" protected by patent or exclusivity. FDA may require (a) a statement that, because of marketing exclusivity, the drug is not labeled for that pediatric use, and (b) any pediatric contraindications, warnings or precautions it considers necessary. https://www.law.cornell.edu/uscode/text/21/355a
  Consequence for the audit: pediatric dosing missing from a generic is often legitimate. A generic that omits pediatric dosing but still carries pediatric warnings or contraindications is the expected pattern. A generic that omits both is suspicious.

1.2 Timing lag [V]
- FDA guidance "Revising ANDA Labeling Following Revision of the RLD Labeling" (final, Jan 2024; FDA-2022-D-0092), https://www.fda.gov/media/175654/download. It says an ANDA holder "is expected to update its labeling after FDA has approved relevant changes to the labeling for the corresponding RLD". FDA "recommends that ANDA holders and applicants submit revised ANDA labeling at the earliest time possible". Holders should monitor Drugs@FDA. When updating one section (e.g. W&P), they should consider conforming changes to D&A.
  The same guidance (fn 17) also says an ANDA adds back a carved-out indication when the patent or exclusivity expires. Carve-outs are therefore time-bounded, so a carve-out that persists past expiry is itself a (low-severity) lag finding.
- No fixed statutory deadline was found in this guidance. A "30 days" figure appears only in press coverage of Duke et al. [S]. Treat lag as a continuous variable (days since the RLD change) rather than a pass/fail test.
- Withdrawn or discontinued RLD: generics then follow a different reference (FDA draft guidance "Updating ANDA Labeling After the Marketing Application for the RLD Has Been Withdrawn"; listed at https://www.fda.gov/drugs/fdas-labeling-resources-human-prescription-drugs/generic-drugs-specific-labeling-resources) [S]. Use drugsfda `reference_standard` to find the current comparator.

1.3 Legitimate differences outside the ANDA-vs-RLD frame
- OTC vs Rx: these are different applications or monographs with different populations and ceilings (e.g. ibuprofen OTC vs Rx 3200 mg/day [V]). Never pair them. OTC labels use Drug Facts format (21 CFR 201.66) and limits are written as units per 24 h, so normalising needs the strength.
- OTC monograph products: no RLD exists. Manufacturers may label conservatively within the monograph ceiling (Tylenol ES 3 g/day vs others 4 g/day [V]). Classify this as "manufacturer-variant within ceiling" and report it as low severity unless it exceeds the monograph limit.
- Salt vs base: under the FDA guidance "Naming of Drug Products Containing Salt Drug Substances" (June 2015), names and strengths for new products are expressed as the active moiety, e.g. "100 mg drug-x" rather than "123.7 mg drug-x hydrochloride". Exempt products state strength as the salt plus an equivalency statement. Older legacy products may still state the salt. https://www.fda.gov/regulatory-information/search-fda-guidance-documents/naming-drug-products-containing-salt-drug-substances ; https://fda.gov/media/87247/download [S-summary]
  Normalise every dose to active-moiety mg using MW ratios before comparing. Classic cases to handle explicitly (these are standard pharmacology, not verified this session; check the label text):
  - phenytoin sodium (capsules, IV) vs phenytoin acid (chewable, suspension): about 8% difference, narrow therapeutic index
  - metoprolol succinate ER: strength expressed as tartrate-equivalent
  - doxycycline hyclate vs monohydrate: strength as doxycycline base
  - levothyroxine: mcg
  - digoxin: mg vs mcg in different labels
- IR vs ER/DR: these are separate RLDs with different frequency and max-dose regimens (e.g. Neurontin vs Gralise or Horizant for gabapentin [S]). Group by RLD application, not by ingredient, and treat dosage form strings like "TABLET, EXTENDED RELEASE" as hard partition keys.
- Different routes or dosage forms (oral vs IV, solution vs tablet): partition on these. Cross-form differences (e.g. mg/kg IV vs fixed oral) are expected.
- Different strengths of one RLD: per-unit counts ("take 2 tablets") differ by strength. Compare mg, never unit counts.
- 505(b)(2) NDAs (e.g. a new salt, a ready-to-use injectable, or a "branded generic" referencing a listed drug): not held to ANDA sameness and may legitimately differ. Flag them by application type (NDA but reference_drug=No) and analyse them as a separate stratum.
- Repackagers and relabelers: their text is copied from the source ANDA at a point in time. A difference there is a lag or relabeling issue owned by the repackager. Map each one to its source NDC/application and de-duplicate.
- Labeling-guideline modernisation: PLR-format conversion of the RLD vs old-format generics (permitted under 314.94(a)(8)(iv) "current FDA labeling guidelines") can rename sections, e.g. "PRECAUTIONS" becomes "W&P" and "Use in Specific Populations". Map section codes (LOINC codes in SPL) rather than headings.

======================================================================
2. DECISION PROCEDURE: GENUINE DISCREPANCY OR LEGITIMATE DIFFERENCE?
======================================================================
Apply these steps in order. Stop at the first step that explains the difference and record the reason code.
Step 1. Comparability. Same active-moiety set, same dosage form family (IR/ER/DR), same route, same Rx/OTC status, and an ANDA or RLD pair from drugsfda (generic's te_code group, reference_drug=Yes). If not, mark NOT-COMPARABLE (reason: OTC_RX, FORM, ROUTE, COMBO, 505B2).
Step 2. De-duplication. Collapse repackager or relabeler labels to their source application. If only a repackager copy differs from its source ANDA, mark REPACKAGER-LAG.
Step 3. Unit and salt normalisation (Section 3). If the values agree after normalising, mark EXPRESSION-ONLY. Record it if the expression itself is error-prone (Section 4, D7).
Step 4. Carve-out test. Is the missing or different content attached only to an indication absent from the generic's Indications section? Check Orange Book patent use codes and exclusivities for the RLD (Orange Book web or drugsfda; no bulk files). For pediatric content, look for the 505A(o)-style "not labeled for pediatric use" statement. If yes, and the safety-critical dosing for the remaining indications is intact, mark CARVE-OUT (legitimate). If the carve-out also removed a renal, hepatic or max-dose statement that applies to a remaining indication, it is GENUINE (this violates the 314.127(a)(7) standard).
Step 5. Timing test. Use DailyMed history to find when the RLD's dosing text changed and compare that with the generic's last published version. If the generic matches an earlier RLD version, mark LAG and record the lag in days. A lag is a genuine discrepancy for the patient but has a distinct cause. Severity comes from the content (Section 5) with a lag modifier.
Step 6. Residual. Anything not explained by steps 1-5 is GENUINE-UNEXPLAINED. Top-priority cases go to hand verification against the DailyMed SPL or PDF (Section 6).

======================================================================
3. EXTRACTION AND NORMALISATION
======================================================================
3.1 Sources and fields
- openFDA label fields observed [V]: dosage_and_administration(+_table), dosage_forms_and_strengths, use_in_specific_populations, pediatric_use, geriatric_use, pharmacokinetics, clinical_pharmacology, contraindications, warnings_and_cautions, overdosage, recent_major_changes, spl_product_data_elements, set_id, version, effective_time, openfda{application_number, manufacturer_name, product_type, route, substance_name}. In PLR labels, renal and hepatic statements often appear in D&A 2.x, in 8.6 and 8.7 (both under use_in_specific_populations, not separate fields), and in 12.3. Old-format labels put them in PRECAUTIONS or D&A. Extract from all of these and record which section each statement came from.
- For hand verification and table fidelity, fetch the single SPL via DailyMed web services (/services/v2/spls/{setid}.xml, a small per-label request). Superscripts and subscripts are lost when flattened, e.g. "1.73 m<sup>2</sup>" becomes "1.73 m2" and "x10<sup>3</sup>" becomes "x103". Decimal points and "≥/>" also need care. Prefer the XML.
- openFDA caveats [V]: content is "neither altered nor verified by FDA". It "may not be the labeling on currently distributed products". "Do not rely on openFDA to make decisions regarding medical care." https://open.fda.gov/apis/drug/label/

3.2 Canonical dosing-statement schema (one row per atomic statement)
{set_id, version, application_no, rld_flag, section_code, population{age_min, age_max, weight_band, indication}, condition{renal: {metric: CLcr|eGFR_abs|eGFR_indexed|unspecified, unit, lo, lo_incl, hi, hi_incl, dialysis: HD|PD|CRRT|none}, hepatic: {system: ChildPugh|NCI|qualitative, class: A|B|C|mild|moderate|severe}}, dose{amount, unit, basis: per_dose|per_day|per_kg|per_m2, moiety: base|salt(name), route, form}, frequency{n_per_day, interval_h, prn}, max{amount, unit, per: dose|24h|day|week|course}, action: no_adjust|reduce_to|reduce_by_pct|extend_interval|avoid|contraindicated|not_studied|use_caution, source_text_span}

3.3 Normalisation rules
- Units: convert to SI base mg (g, mcg, ng), keeping the original. Keep "units", "mEq" and "mmol" as their own dimension and never cross-convert without a product-specific factor. Never convert "mcg" to "mg" without logging, because that is exactly where 1000x errors hide.
- Daily max: mg/day = per-dose × doses/day if no explicit max is given, but store explicit and derived values separately. Weight-based: store mg/kg/day together with any absolute cap ("not to exceed X mg/day"). A pediatric mg/kg value without the adult cap is a recurring discrepancy type.
- Frequency: map q6h, "every 6 hours", "four times daily", QID, "TID" to n/day, and interval with PRN status. Per ISMP, flag abbreviations like "QD" (often mistaken for QID) as an error-prone expression, not as a discrepancy in dose.
- Renal thresholds: represent bands as half-open intervals with explicit inclusivity. Label the metric:
  - CLcr (Cockcroft-Gault, mL/min)
  - eGFR in mL/min/1.73 m² (indexed)
  - absolute eGFR (mL/min)
  FDA's March 2024 final renal guidance [V] says that "when providing a recommended dosage in adult patients with renal impairment, use the eGFR expressed as mL/minute rather than the eGFR referenced to a BSA value of 1.73 m2". To convert, multiply by individual BSA/1.73. Its Table 1 categories are ≥90, 60-<90, 30-<60 and <30 mL/min, "strictly for the purposes of conducting a dedicated renal impairment study and is not intended to be used for the purposes of classifying kidney disease". C-G in obese patients: consider IBW or ABW. https://www.fda.gov/media/78573/download (page: https://www.fda.gov/regulatory-information/search-fda-guidance-documents/pharmacokinetics-patients-impaired-renal-function-study-design-data-analysis-and-impact-dosing)
  Audit rule: a generic stating "mL/min/1.73 m²" where the RLD states CLcr mL/min (or the reverse) is a metric mismatch (D4). Note that mL/min and mL/min/1.73 m² are not interchangeable for patients far from 1.73 m² BSA. Do not "correct" the metric. Compare interval endpoints only within the same metric, and report cross-metric pairs separately.
- Hepatic: map "mild/moderate/severe hepatic impairment" to Child-Pugh A/B/C only if the label defines it that way. Otherwise keep it qualitative. The 2003 hepatic guidance recommended Child-Pugh [S] (https://www.fda.gov/regulatory-information/search-fda-guidance-documents/pharmacokinetics-patients-impaired-hepatic-function-study-design-data-analysis-and-impact-dosing-and). The 2026 draft snapshot [V] says hepatic function "is assessed using Child-Pugh (CP) criteria ... and National Cancer Institute (NCI) Criteria for cancer, except hepatobiliary cancers, where CP is recommended". FDA "does not recommend NCI Criteria for non-cancer patients". https://www.fda.gov/media/196860/download
  The search result said the 2003 guidance is being withdrawn. Confirm its status before citing it as current.
- Comparisons: compare normalised tuples within a group. For numeric fields, report the ratio (generic/RLD). Flag ratios of exactly 10, 100 or 1000 (or their inverses) as possible decimal or unit errors, regardless of the clinical plausibility of either value.

======================================================================
4. DISCREPANCY TYPES (D-codes), ROUGHLY ORDERED BY PATIENT-SAFETY RELEVANCE
======================================================================
D1 Unit error. mg vs mcg (or g, ng, units, mEq) for the same quantity, giving a 1000x (or 10^n) ratio. FDA's container/carton guidance (May 2022) says µg "should not be used because it has been mistaken as mg", that "mcg is an appropriate" abbreviation, and that the same unit should be used across products with the same ingredient ("use mg ... for all nitroglycerin products, rather than using mg for one ... and mcg for another"). [V] https://fda.gov/media/158522/download . ISMP lists µg as error-prone [S] (https://online.ecri.org/hubfs/ISMP/Resources/ISMP_ErrorProneAbbreviation_List.pdf).
D2 Decimal or tenfold error. A 10x ratio, a trailing zero ("4.0 mg") or a naked decimal (".4 mg"). The FDA guidance says "4.0 mg is seen as 40 mg or .4 mg is read as 4 mg" and asks for whole numbers without trailing zeros and a leading 0 for values under 1. [V] same URL. Tenfold errors are a known pediatric hazard [S]: PubMed 22473367 (https://pubmed.ncbi.nlm.nih.gov/22473367); Wong et al. systematic review (https://researchprofiles.herts.ac.uk/en/publications/incidence-and-nature-of-dosing-errors-in-paediatric-medications-a/).
D3 Max daily dose discrepancy. A different mg/day ceiling, or a missing cap, for the same population and indication. Subtypes: higher in generic (D3+) or lower (D3-); missing absolute cap on a mg/kg regimen (D3c).
D4 Renal adjustment discrepancy. Subtypes:
  - D4a: adjustment present in RLD but absent in generic
  - D4b: different cutoff(s), e.g. adjustment starts at CLcr <50 vs <30
  - D4c: different adjusted dose or interval within the same band
  - D4d: metric mismatch (CLcr vs eGFR indexed vs absolute)
  - D4e: dialysis instructions differ or are missing
  - D4f: "contraindicated" vs "use with caution" in severe impairment
D5 Hepatic adjustment discrepancy. D5a absent, D5b different class threshold, D5c different dose, D5d contraindicated vs caution.
D6 Pediatric dosing discrepancy, after excluding 505A(o) carve-outs. D6a different mg/kg, D6b different age or weight band, D6c pediatric dosing present without the RLD's pediatric warnings or contraindications, D6d missing pediatric cap.
D7 Error-prone expression without a numeric difference. Ambiguous frequency (QD), salt/base ambiguity with no equivalency statement, percent vs mg mismatch between label and D&A (flagged in FDA's 2022 guidance [V]), "mL/min" vs "mL/min/1.73m2" unlabeled.
D8 Frequency or interval discrepancy. Different n/day at the same per-dose amount (changes daily exposure), or a different PRN minimum interval.
D9 Stale or lagging label. Content matches a superseded RLD version.
D10 Structural or extraction artefact. Missing table, garbled table, wrong-drug content (reported in Duke et al. [S]). These are worth reporting even when the cause is clerical.

Literature context [S]:
- Duke J, Friedlin J, Li X, "Consistency in the safety labeling of bioequivalent medications", Pharmacoepidemiol Drug Saf 2013. 9,105 labels and 1,540 drugs from DailyMed. 68% of multi-manufacturer drugs had ADR-section discrepancies, and 9% differed by more than 10 ADRs. Causes included missing tables, outdated post-marketing information, formatting, and one wrong-drug label. https://read.qxmd.com/read/23042584/consistency-in-the-safety-labeling-of-bioequivalent-medications ; https://sciencedaily.com/releases/2012/12/121213132704.htm . This study was about ADRs, not dosing. I found no published systematic cross-manufacturer audit of dosing sections ("not found" after two searches), which is the project's gap.
- Renal dosing inconsistency across reference sources: Vidal et al., BMJ 2005 (https://www.bmj.com/content/331/7511/263.full.pdf); Internal Medicine Journal 2013 (https://pubmed.ncbi.nlm.nih.gov/24112311/); IJERPH 2015 (https://pmc.ncbi.nlm.nih.gov/articles/PMC4586671/). Pediatric handbook vs FDA labels: https://pmc.ncbi.nlm.nih.gov/articles/PMC8670561
- Public Citizen on generic labeling lag (53 boxed warnings added after generic entry): https://www.citizen.org/article/public-citizen-report-highlights-crucial-generic-drug-labeling-concerns/

======================================================================
5. SEVERITY SCHEME
======================================================================
Score = base severity from type and direction, adjusted by modifiers, then capped. Outcome language is anchored to the NCC MERP harm index. That index has categories A-I. A-D are no harm, E-H are temporary to life-sustaining-intervention harm, and I is death. https://www.nccmerp.org/sites/default/files/2022ncc-merp-categorizing-medication-errors-index.pdf [S]. The audit grades potential harm only. It does not claim that any error has occurred.

S1 CRITICAL (credible path to NCC MERP G-I): a dose or limit in the generic that, if followed, exceeds the RLD's maximum or its renal/hepatic-adjusted dose. Examples:
  - D1 or D2 producing an overdose direction (generic number ≥10x RLD)
  - D3+ above the RLD max for a narrow therapeutic index or high-alert drug
  - D4a or D4f where the RLD contraindicates or requires reduction in severe renal impairment and the generic is silent or permissive
  - D6c or D6d for a pediatric weight-based drug
S2 HIGH (path to E-F): D4b or D4c with a more permissive generic (a lower renal cutoff for starting adjustment, or a higher adjusted dose); D5a or D5c more permissive; D3+ for a non-NTI drug; D4d where the mismatch would raise the dose for patients with small BSA.
S3 MODERATE (underdosing or confusion; path to C-E): the same types in the conservative direction (generic more restrictive, which risks underdosing, e.g. antimicrobials or antiepileptics); D8; D7 that could plausibly cause a 10x or 1000x misread; D9 lag over 180 days on dosing content.
S4 LOW (informational): EXPRESSION-ONLY differences that are not error-prone; OTC manufacturer-variant within ceiling (e.g. 3 g vs 4 g acetaminophen); D10 without numeric impact; carve-out persisting after expiry with no safety content lost.
S0 LEGITIMATE: explained at decision steps 1-4 (NOT-COMPARABLE, REPACKAGER-LAG of an otherwise-current source, CARVE-OUT, EXPRESSION-ONLY). Logged, not reported as findings.

Modifiers (raise one level, at most to S1):
- ISMP high-alert medication (list: https://www.ismp.org/recommendations/high-alert-medications-community-ambulatory-list) [S]
- narrow therapeutic index
- predominantly renally cleared drug, or pediatric population
- the discrepant label belongs to a high-market-share or many-repackager source (high exposure)
Modifiers (lower one level):
- the discrepancy exists only in a repackager copy and the source is correct
- the label is not currently marketed (check DailyMed or drugsfda marketing_status)
Direction always matters. Permissive (higher exposure) is more severe than restrictive, except where underdosing is itself dangerous (anti-infectives, anticoagulant reversal, antiepileptics). For those, keep the restrictive case at S2.

======================================================================
6. HAND-VERIFICATION PROTOCOL (for each headline case)
======================================================================
1. Pull both SPLs (generic and current RLD) from DailyMed by set_id and record version and published date (history.json). Record the URL https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=<set_id>.
2. Quote the exact sentence or table row from each label, with section number. Render tables from the XML, not from flattened text.
3. Check whether the generic matches an earlier RLD version (DailyMed history, or the RLD letters and labels on Drugs@FDA: https://www.accessdata.fda.gov/scripts/cder/daf/).
4. Check the carve-out: compare Indications sections, look up Orange Book patents, use codes and exclusivities for the RLD (https://www.accessdata.fda.gov/scripts/cder/ob/), and check for a pediatric exclusivity statement.
5. Confirm comparability via drugsfda (te_code, reference_drug, dosage form, route, strength).
6. Have a second reviewer independently re-derive the normalised values. Report verbatim quotes, URLs and the reason code. Say "not found" when a source cannot be located.
7. Present findings as label inconsistencies, not as proven harm. Do not contact manufacturers or file MedWatch reports from this project. If you choose to, FDA's medication error route is the CDER DMEPA page (https://www.fda.gov/drugs/drug-safety-and-availability/medication-errors-related-cder-regulated-drug-products), which links to MedWatch.

======================================================================
7. PRACTICAL PIPELINE NOTES (fits the tight disk budget)
======================================================================
- Build groups with openFDA count queries: count=openfda.application_number.exact filtered by generic_name, route and form. Then fetch labels per application with limit ≤100. No bulk zip files are needed.
- Choose candidate ingredients first: renally cleared, NTI or high-alert, many ANDAs, pediatric weight-based dosing. Gabapentin, with an RLD renal table and 91 labelers, is a good pilot.
- Parse with nice -n 19 taskset -c 6,7. Cache only the extracted statement rows (JSONL), not whole labels.
- False-positive controls:
  (a) run the pipeline RLD vs RLD across two adjacent RLD versions to measure lag noise;
  (b) run it on known legitimate pairs (IR vs ER, OTC vs Rx) to confirm the step-1 filter;
  (c) seed synthetic mg to mcg and 10x mutations to measure D1/D2 recall.

======================================================================
8. OPEN ITEMS / NOT FOUND
======================================================================
- Not found: any published systematic cross-manufacturer audit of dosing sections in US labels (only ADR-section audits, e.g. Duke 2013).
- Not verified: the exact current ISMP list wording (2024 edition); the NCC MERP category wording (secondary summary only); whether the January 2023 D&A labeling draft guidance (https://www.fda.gov/regulatory-information/search-fda-guidance-documents/dosage-and-administration-section-labeling-human-prescription-drug-and-biological-products-content) has been finalized; the withdrawal status of the 2003 hepatic guidance; the "30 days" generic-update figure (press only, not found in FDA's 2024 guidance).
- The salt, ER/IR and phenytoin examples in Section 1.3 are standard knowledge. They were not checked against labels this session.