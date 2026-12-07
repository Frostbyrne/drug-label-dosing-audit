PRIOR ART AND CROWDING REPORT: cross-manufacturer dosing consistency in US drug labels (openFDA/DailyMed)
Done 2026-12-07 using web search and read-only `gh search`. Nothing was posted or downloaded. Each claim below has its URL. Where I write "not found", I searched and found nothing; it does not prove the thing doesn't exist.

1. Brand-vs-generic label discrepancy studies (closest prior art)
- Duke, Friedlin and Li, "Consistency in the safety labeling of bioequivalent medications", Pharmacoepidemiol Drug Saf (online Oct 2012). They ran an automated extractor (SPLICER) over 9,105 DailyMed SPLs. 68% (711/1,040) of drugs with more than one manufacturer showed adverse-reaction discrepancies. 77.9% of generic manufacturers' labels differed from the brand's. This covers adverse reactions only, not dosing. https://www.pubmed.ncbi.nlm.nih.gov/23042584/ ; https://medicine.iu.edu/news/2012/12/regenstrief-study-finds-that-generic-drugs-often-have-incorrect-safety-labeling
- Thoenes et al. 2020, Drugs - Real World Outcomes. A manual comparison of UK SmPCs for 31 drugs. 61.3% had critical or major originator-vs-generic differences, and none were fully aligned. UK only, all sections, not US SPL. https://pmc.ncbi.nlm.nih.gov/articles/PMC7221040/
- Studies outside the US that look at dosing specifically:
  - Saudi Arabia 2006: dosage was the least conformant section (57% ± 28%). https://pubmed.ncbi.nlm.nih.gov/16861873/
  - South Africa 2018. https://wiredspace.wits.ac.za/items/32cba203-3db2-4915-97be-d0f505f05d7f
  - East Africa 2018. https://journals.plos.org/plosone/article?id=10.1371%2Fjournal.pone.0197490
  - Germany 2025, on adverse reactions. https://link.springer.com/article/10.1007/s00210-025-04845-x
- Juncture (QueryNow, Inc.), blog post dated 30 Nov 2026. They searched DailyMed for one generic blood-pressure ingredient: 260 labels from 69 firms, and 52 current versions were dated 2016 or earlier. The post says no published study has measured how many days generics take to follow a brand change. It is a commercial vendor, the method is not described, and it links no code. This is the nearest recent "living staleness" competitor. https://www.juncture.health/blog/generic-and-biosimilar-labels-after-brand-label-change
- praveenprk/fid PR #6, merged 19 Oct 2026. It measures a ~3.2-year half-life of warnings text from DailyMed version history (400 labels). It compares each label with its own earlier versions, not across manufacturers, and does not cover dosing. https://github.com/praveenprk/fid/pull/6
- Not found: any US study, recent or old, that quantifies cross-manufacturer discrepancies in DOSING text (renal or hepatic adjustment, maximum daily dose, pediatric dose, units) in SPL.

2. Regulatory context (this also defines which differences are legitimate)
- FDA's 2013 proposed rule would have let ANDA holders update safety labeling on their own (78 FR 67985). https://www.federalregister.gov/documents/2013/11/13/2013-26799/supplemental-applications-proposing-labeling-changes-for-approved-drugs-and-biological-products
  - It was withdrawn on 14 Dec 2018. https://www.govinfo.gov/content/pkg/FR-2018-12-14/html/2018-27098.htm
- ANDA labeling must match the RLD except for permitted differences, which include omissions for patents or exclusivity. ANDA holders must update "promptly" after an RLD change, with no fixed deadline.
  - https://www.fda.gov/drugs/fdas-labeling-resources-human-prescription-drugs/generic-drugs-specific-labeling-resources
  - https://www.hhs.gov/guidance/sites/default/files/hhs-guidance-documents/FDA/52916396fnl_revisingandalabelingfollowingrevisiontorldlabeling_1_0.pdf
- Pediatric carve-outs under section 505A(o) ("Anti-Glucophage" provision) let generics legitimately omit protected pediatric information. FDA can still require pediatric safety statements, and there is no basis for a carve-out once the patent expires. https://www.thefdalawblog.com/2009/06/bpca-section-11-and-pediatric-labeling-revised-labeling-carveout-citizen-petition-scorecard/ ; https://www.fda.gov/media/194083/download
- FDA's Safety-related Labeling Changes (SrLC) database excludes ANDA labels. https://fda.gov/drugs/drug-safety-and-availability/drug-safety-related-labeling-changes-srlc-database-overview-updates-safety-information-fda-approved
- FDA's Project Renewal updates old oncology RLD labels; fludarabine was the 3rd approval, in Nov 2024. Generics depend on the RLD holder to update. https://www.fda.gov/about-fda/oncology-center-excellence/project-renewal ; https://www.fda.gov/drugs/cancer-approvals/fda-approves-updated-drug-labeling-fludarabine-phosphate-under-project-renewal
- Duke-Margolis 2019 white paper on evaluating postmarket safety labeling changes. It is not about generics; nothing generic-specific was found. https://healthpolicy.duke.edu/sites/default/files/2019-11/white_paper_postmarket_safety_labeling_changes_july2019_to_publish.pdf
- FDA and DailyMed caution that the SPL shown "may not be identical to the most recent FDA-approved labeling", so hand verification should also check Drugs@FDA. https://www.fda.gov/science-research/bioinformatics-tools/fdalabel-full-text-search-drug-product-labeling

3. Tools and NLP for extracting information from labels (crowded, but none built for this purpose)
- FDALabel (NCTR) offers full-text and section search over more than 130k SPLs. https://www.fda.gov/science-research/bioinformatics-tools/fdalabel-full-text-search-drug-product-labeling
  - "LabelComp": not found. No public FDA side-by-side tool comparing generic and RLD labels was found.
- AskFDALabel (NCTR, LLM with retrieval over FDALabel). Tested on drug-induced liver injury, cardiotoxicity and adverse-event terms, not dosing consistency. https://link.springer.com/article/10.1007/s40264-025-01520-1 ; repo https://github.com/seldas/askFDALabel-v5
- FDA OGD and Stanford (Altman) built a benchmark of LLM extraction from labels; webcast 12 Mar 2026. It does not mention comparing generics with the RLD. https://www.fda.gov/science-research/advancing-regulatory-science/large-language-models-interrogating-drug-labels-03122026
- FDA's own text-mining project on differences in the OVERDOSAGE section across labels (Linguamatics, by UNII). This is the closest FDA analogue, but it covers a different section. https://www.fda.gov/science-research/fda-science-forum/use-natural-language-processing-text-mining-identify-differences-overdosage-section-drug-labeling
- Other extraction work:
  - Indications from SPL (Fung et al. 2013). https://pmc.ncbi.nlm.nih.gov/articles/PMC3628062
  - Product-specific guidance and food-effect NLP (Shi et al. 2021). https://pmc.ncbi.nlm.nih.gov/articles/PMC8222600
  - GPT-4 extraction of safety information from SPL (Drug Safety 2025). https://link.springer.com/article/10.1007/s40264-025-01594-x
  - OnSIDES (adverse effects from SPL). https://github.com/tatonetti-lab/onsides
  - GSK pvlens. https://github.com/GSK-Global-Safety/pvlens
- DoseBench (arXiv 2606.04262) builds OTC dosing rules from DailyMed SPL. Its extraction step often failed, mostly on timing. https://arxiv.org/pdf/2606.04262
- arXiv 2611.29127 does dose triples from openFDA prose; I have not verified it. https://arxiv.org/pdf/2611.29127
- MedEx and CLAMP target clinical notes, not labels. CLAMP: https://clamp.uth.edu. MedEx details: not found in my searches.
- GitHub as of Dec 2026: many openFDA/DailyMed Q&A, MCP and renal-calculator repos.
  - Examples: dose-whisperer https://github.com/100rabh9s9/dose-whisperer ; LabelLens-AI (diffs between versions of the same label) https://github.com/sovitbhandari/LabelLens-AI ; openfda-label-extraction-notes (PLR vs non-PLR gotchas, useful) https://github.com/dvlop/openfda-label-extraction-notes
  - Searches for "openfda generic label discrepancy", "dailymed label comparison generic brand", "openfda dosing renal", "spl label diff manufacturers" and similar returned 0 repos. No cross-manufacturer dosing-consistency repo was found.

4. Audits of renal, hepatic and pediatric content
- Renal:
  - Cockcroft-Gault vs MDRD reclassified 12% of renally adjusted doses across 36 FDA drugs. https://pubmed.ncbi.nlm.nih.gov/22932303/
  - Five drug-information sources disagree on renal adjustment. https://figshare.utas.edu.au/articles/journal_contribution/Dose_adjustment_guidelines_for_medications_in_patients_with_renal_impairment_How_consistent_are_drug_information_sources_/22905269
  - In German labels, 15/26 had no renal recommendation, and label-to-PK dose ratios ranged 0.4-2. https://dx.doi.org/10.1007/s00228-004-0852-y
  - Only 15% of labels (19/126) gave pediatric renal dosing. https://pmc.ncbi.nlm.nih.gov/articles/PMC8670561
  - These compare labels with guidelines or PK. None compare manufacturers of the same drug.
- Hepatic: in new molecular entities approved 2004-2011, 90% of labels lacked specific hepatic-metabolism information, terminology was inconsistent, and 27% said "use with caution". https://www.pubmed.gov/23832278/
- Pediatric:
  - 15.8% of approvals had pediatric information at approval, rising to 41.2% at follow-up. https://pmc.ncbi.nlm.nih.gov/articles/PMC6583440
  - Health Affairs 2020 on new indications. https://www.healthaffairs.org/doi/pdf/10.1377/hlthaff.2020.00198
  - FDA's list of pediatric labeling changes. https://www.fda.gov/science-research/pediatrics/pediatric-labeling-changes
  - These measure whether pediatric information exists, not whether it is consistent across manufacturers.

5. Crowding assessment
- Crowded:
  - Generic-vs-brand adverse-reaction discrepancy rates (Duke 2012/13 is the canonical paper).
  - LLM or NLP extraction from SPL (FDA NCTR, OGD/Stanford, many hobby repos).
  - Label-vs-guideline renal audits.
  - Pediatric-information prevalence.
- Thin or empty:
  - (a) Cross-manufacturer consistency of the DOSING sections specifically, in the US (only small non-US studies from 2006-2018).
  - (b) Normalizing numeric dose content (mg vs mcg, per-kg, maximum per day, CrCl/eGFR cut-offs and the equation used, Child-Pugh classes) so that differences are machine-detectable.
  - (c) Hand-verified headline cases with SPL setid/version URLs.
  - (d) A reproducible, living (weekly re-run) public audit with an open dataset of discrepancies.
  - (e) Measuring how many days generics lag after an RLD dosing change, using DailyMed version history. Juncture says no published study does this; their own work is a vendor blog without code.
- The new contribution would be an open, reproducible, re-run cross-manufacturer audit of renal, hepatic, maximum-dose, pediatric and unit statements, grouped by ingredient + dosage form + route. Each case would be anchored to the RLD (via Drugs@FDA or the Orange Book), sort legitimate differences from suspect ones, and be hand-verified against DailyMed and Drugs@FDA. Two possible extras: a release-to-release "lag" metric, and fixing the 2012 adverse-reaction baseline at the dosing level.

6. Main false-positive risks to design for
- Legitimate carve-outs (505A(o) pediatric; patent or exclusivity "skinny labels").
- 505(b)(2) NDAs and different strengths or formulations, which are not ANDAs of that RLD.
- OTC monograph labels (no RLD) and repackager or relabeler SPLs (duplicates).
- Old non-PLR format vs PLR format (fields missing in openFDA).
- RLD changes that are pending or recent (expected lag).
- DailyMed SPL not identical to the approved labeling.
- Discontinued RLDs, where FDA designates a reference standard instead.

One further angle for the team (not yet searched): ISMP reports of medication errors tied to discrepancies between labels.