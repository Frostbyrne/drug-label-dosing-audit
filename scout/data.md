DATA-ACCESS SCOUT REPORT (role: data access). All checks were run live on 2026-12-07 without an API key. I posted nothing anywhere. Scratch is /tmp/label-scout-data/ (cleaned, about 4 KB left). One script is kept: /tmp/label-scout-data/bin/stream_labels.py.

## 1. openFDA drug/label API (https://api.fda.gov/drug/label.json)

**Status and size**
- The endpoint reports last_updated 2026-12-04, with 265,420 docs in total.
- 37,300 of them carry openfda.product_type "HUMAN PRESCRIPTION DRUG".
- The docs page says "Frequency of API updates: Weekly" (https://open.fda.gov/apis/drug/label/).
- Live status for druglabel, drugsfda and ndc is at https://api.fda.gov/status.

**Rate limits** (verified at https://open.fda.gov/apis/authentication/)
- Without a key: 240 requests/min and 1,000 requests/day per IP.
- With a free key: 240 requests/min and 120,000 requests/day per key.
- Responses carry no X-RateLimit headers, so you cannot read your remaining quota.
- **Risk:** GitHub Actions runners share IPs, so a keyless CI job can hit the 1,000/day cap. Use a key stored as a repo secret, or the bulk files.

**Paging** (verified live)
- `limit` max is 1000. At 1001 you get 400 "Limit cannot exceed 1000 results ... Use the skip or search_after param".
- `skip` max is 25000. At 25001 you get 400 "Skip value must 25000 or less."
- `search_after` works. Each response has a `Link: <...&search_after=0%3D<set_id>>; rel="next"` header; follow it until the header is absent. I tested this with metformin: pages of 100, 100 and 64 (total 264), then no Link header. Do not combine with `skip` (https://open.fda.gov/apis/paging/).
- `sort=effective_time:desc` works.

**Top-level fields per label record**
- Text fields are arrays of one string with the whole section flattened. Subsection headings stay inline as text, e.g. "8.6 Renal Impairment ...".
- Dosing-relevant fields: dosage_and_administration, dosage_and_administration_table, dosage_forms_and_strengths, use_in_specific_populations, pediatric_use, geriatric_use, boxed_warning, warnings_and_cautions, pharmacokinetics, overdosage, how_supplied, spl_product_data_elements, effective_time, version, set_id, id (= SPL document id).
- **There is no renal_impairment or hepatic_impairment field.** The full list (https://open.fda.gov/fields/druglabel.yaml) contains no "renal" or "hepat" field. You must split the 8.6/8.7 text out of use_in_specific_populations, and the renal/hepatic subsections out of dosage_and_administration, with regex on the inline headings.
- `*_table` fields hold the original SPL tables as HTML. For example, gabapentin's dosage_and_administration_table[0] is "TABLE 1. Gabapentin Dosage Based on Renal Function" with CrCl rows. These are the best machine-readable source for renal dosing.

**openfda (harmonized) sub-fields**
- application_number (e.g. "ANDA206943", "NDA020235"), brand_name, generic_name, manufacturer_name, is_original_packager, product_ndc, package_ndc, original_packager_product_ndc, product_type, route, rxcui (list), spl_id, spl_set_id, substance_name, unii, nui, pharm_class_epc/moa/pe/cs, upc.
- **There is no dosage_form in the label openfda block.** A search on `_exists_:openfda.dosage_form` returns 404. Get the form from RxNorm (via rxcui) or from the NDC endpoint. Example: `https://api.fda.gov/drug/ndc.json?search=product_ndc:"71335-1093"` returns dosage_form "CAPSULE", route, active_ingredients [{name, strength "300 mg/1"}], application_number and spl_id.

**Search syntax that works**
- `search=openfda.substance_name.exact:"GABAPENTIN"` → 408 hits. Exact single-ingredient match; combination products are excluded.
- `openfda.generic_name.exact:"GABAPENTIN"` → 409.
- `.exact` is case-sensitive: "gabapentin" in lowercase returns 404.
- Tokenized `openfda.generic_name:gabapentin` → 410, which catches extra products.
- `openfda.unii:"6CW7F3G59X"` → 408.
- `openfda.rxcui:"310431"` (gabapentin 300 mg oral capsule SCD) → 133.
- `openfda.application_number:NDA*` works; e.g. metformin HCl returns only 2 NDA labels.
- `openfda.is_original_packager:true` cuts gabapentin from 409 to 80. **Repackagers dominate** (Bryant Ranch 76, Proficient Rx 36, RemedyRepack 27, ...).
- `count=openfda.application_number.exact` and `count=openfda.manufacturer_name.exact` work for grouping.
- `effective_time:[20260101 TO 20261231]` works.
- `use_in_specific_populations:"renal impairment"` phrase search works.
- `_missing_:` and `_exists_:` work.
- Example combined query: `https://api.fda.gov/drug/label.json?search=openfda.substance_name.exact:%22GABAPENTIN%22+AND+openfda.product_type:%22HUMAN+PRESCRIPTION+DRUG%22+AND+openfda.is_original_packager:true&limit=100` → total 79.

**Response shape**
```
{"meta":{"disclaimer","terms","license","last_updated","results":{"skip","limit","total"}},"results":[{...label...,"openfda":{...}}]}
```
Errors look like `{"error":{"code":"NOT_FOUND"|"BAD_REQUEST","message":...}}` and return HTTP 404/400.

**Caveat 1: harmonization gaps.** Many labels have an empty `openfda` block. openFDA itself says "Not all records have harmonized fields ... requires an exact match" (https://open.fda.gov/apis/openfda-fields/).
- 178,577 of 265,420 labels lack openfda.product_type.
- 1,203 Rx labels lack rxcui (e.g. Entresto).
- For gabapentin, `_missing_:openfda.generic_name AND spl_product_data_elements:gabapentin AND _exists_:dosage_and_administration` → 614 un-harmonized labels, versus 409 harmonized ones.
- Spot checks of those 614: some are current on DailyMed (NuCare 2023 setids 0100d63a-b906-110c-e063-6294a90a541b and 0169d4b9-cb08-1ffe-e063-6294a90a6a8d), and some are NOT on DailyMed at all (00a438df-614a-4b80-af36-aa2a8fe2dc73).
- The current Neurontin label (Viatris Specialty, setid 97935fd9-1d4a-43b6-a5d9-de994591187b) has `openfda={}` in openFDA. **So `brand_name.exact:"Neurontin"` returns only the older Pfizer setid ee9ad9ed-6d9f-4ee1-9d7f-cfad438df388.**
- Consequence: an ingredient search on openfda.* fields alone silently misses the RLD and many generics. Build the product universe from DailyMed's rxnorm_mappings (section 3) and Orange Book/Drugs@FDA, not from openfda.* alone.

**Caveat 2: freshness.** openFDA has the Viatris Neurontin label at version 48 (effective_time 20260512). DailyMed shows version 49, published Nov 23, 2026. Always re-verify the current version on DailyMed before reporting.
- effective_time is the SPL effectiveTime, not the publication date. The Pfizer Neurontin label (setid ee9ad9ed-6d9f-4ee1-9d7f-cfad438df388) shows effective_time 20220712 at version 47, which DailyMed lists as published Apr 10, 2026.

## 2. openFDA bulk download

**Manifest** (https://api.fda.gov/download.json, results.drug.label)
- export_date 2026-12-04, 265,420 records.
- 14 parts, https://download.open.fda.gov/drug/label/drug-label-00NN-of-0014.json.zip.
- 20,000 records per part (part 14 has 5,420). Parts are 126–143 MB compressed each (part 14 is 42 MB), **1,792 MB compressed in total**.
- Part 14 is 222 MB uncompressed, about 5x; I estimate the full set at roughly 9–10 GB uncompressed.
- Updated weekly alongside the API (Last-Modified Fri, 04 Dec 2026).
- Servers send `accept-ranges: bytes`.

**Format** (verified with a 64 KB range request)
- Each zip holds one deflate entry (method 8, flag 0, so sizes are in the local header and there is no data descriptor). Example: drug-label-0014-of-0014.json, csize 44,393,977, usize 222,267,025.
- The content is one pretty-printed JSON object `{"meta":...,"results":[...]}`.
- This means it can be inflated straight from a pipe without seeking.

**Streaming tested**
- Command: `curl -sS https://download.open.fda.gov/drug/label/drug-label-0014-of-0014.json.zip | nice -n 19 taskset -c 6,7 python3 -I /tmp/label-scout-data/bin/stream_labels.py > out.jsonl`
- The script is stdlib only: zlib raw inflate, an incremental UTF-8 decoder, then `json.JSONDecoder.raw_decode` on each array element.
- Result: 5,420 records parsed in 9.6 s wall time, peak RSS 46 MB, **zero bytes of the zip on disk**.
- It kept 2,997 records (Rx plus empty-openfda), which made 29.6 MB of JSONL.
- **Projection:** all 14 parts take about 2–3 minutes plus download time.
- For GitHub Actions: run one step per part (or a matrix), and gzip the output or filter it to the target ingredient list inside the stream. The unfiltered kept-subset would be about 400 MB of JSONL.
- The NDC bulk file is a single 26.9 MB zip (drug-ndc-0001-of-0001.json.zip), useful for joining dosage_form.

## 3. DailyMed (verification and source of truth)

Base URL: https://dailymed.nlm.nih.gov/dailymed/services/v2. All of these were tested and work without a key:
- `/spls.json?setid=<setid>` → `{"data":[{"spl_version","published_date","title","setid"}],"metadata":{...pagination...}}`.
- `/spls/<setid>/history.json` → `{"data":{"spl":{title,setid},"history":[{"spl_version":11,"published_date":"Apr 10, 2024"},...]}}`.
- `/spls/<setid>.xml` → the current full SPL XML (about 214 KB for gabapentin).
- `/spls/<setid>/ndcs.json` returns a list of NDCs.
- `/spls.json?application_number=NDA020235` lists all setids for an application. It is how I found the newer Viatris Neurontin setid.
- `/spls.json?rxcui=310431&pagesize=3` works (returns the gabapentin SPL list).
- `/rxcuis.json?rxcui=` returned empty data. **Use `/spls.json?rxcui=` instead.**

**PDF of the current version:** `https://dailymed.nlm.nih.gov/dailymed/downloadpdffile.cfm?setId=<setid>` → application/pdf, filename `<YYYYMMDD>_<setid>.pdf`. Adding `&version=9` was IGNORED and still returned the current 20240410 PDF.

**Older versions:** `https://dailymed.nlm.nih.gov/dailymed/getFile.cfm?setid=<setid>&type=zip&version=N` DOES return a specific version. version=10 gives 20231118_..., version=9 gives 20230331_.... Use this for version-history diffs (zip of XML plus images, about 225–330 KB).

**SPL section codes (LOINC)** seen in the gabapentin SPL:
- D&A 34068-7 (its subsections, including "2.3 Dosage Adjustment in Patients with Renal Impairment", reuse 34068-7)
- Dosage forms & strengths 43678-2
- Use in specific populations 43684-0
- Pediatric use 34081-0
- Geriatric use 34082-8
- Boxed warning: not present in that SPL, so its code is not confirmed here.
- **"8.6 Renal Impairment" was coded 42229-5 (SPL UNCLASSIFIED SECTION) in this generic.** Section codes for renal/hepatic subsections are therefore not reliable; match on title text plus nesting. The XML parse used namespace urn:hl7-org:v3, with versionNumber and effectiveTime available.

**DailyMed bulk/mapping files** (https://dailymed.nlm.nih.gov/dailymed/spl-resources-all-mapping-files.cfm)
- https://dailymed-data.nlm.nih.gov/public-release-files/rxnorm_mappings.zip: 7.2 MB zip, 46 MB txt, `SETID|SPL_VERSION|RXCUI|RXSTRING|RXTTY`, updated 2026-12-05. **This is the best universe and grouping key, and it covers labels openFDA failed to harmonize.**
- dm_spl_zip_files_meta_data.zip: 7.7 MB, `SETID|ZIP_FILE_NAME|UPLOAD_DATE|SPL_VERSION|TITLE`.
- **The full Rx SPL release is too big for our disk:** dm_spl_release_human_rx_part1..6 are 2.0–3.2 GB each. Daily updates are about 124 MB; weekly and monthly update zips also exist (https://dailymed.nlm.nih.gov/dailymed/spl-resources-all-drug-labels.cfm).

## 4. RxNorm / RxNav (https://rxnav.nlm.nih.gov/REST)

**Limit:** 20 requests/second per IP, or 100/s with a UMLS UTS API key (https://lhncbc.nlm.nih.gov/RxNav/TermsofService.html).

Tested calls:
- `/rxcui/310431/properties.json` → `{"properties":{"rxcui":"310431","name":"gabapentin 300 MG Oral Capsule","tty":"SCD",...}}`.
- `/rxcui/310431/related.json?tty=IN+DF+DFG+SCDC+SBD` → IN 25480 gabapentin; DF 316965 Oral Capsule; SCDC 345818 "gabapentin 300 MG"; SBD 105029 "[Neurontin]" and 2740839 "[Relgaabi]".
- `/rxcui/<scd>/related.json?tty=SCDF` → SCDF 378100 "gabapentin Oral Capsule". For 860975 (24 HR metformin 500 MG ER tablet) it gives SCDF 372804 "metformin Extended Release Oral Tablet".
- **SCDF is the right grouping key for ingredient + dose form + route without strength.** Group by SCDC or SCD when strength matters. This also separates IR from ER, which openFDA generic_name does not: "METFORMIN HYDROCHLORIDE" covers both.
- `/ndcstatus.json?ndc=71335109308` → ACTIVE, rxcui 310431, ndcHistory.
- `/rxcui.json?idtype=NDC&id=71335-1093-8` → `{"idGroup":{"rxnormId":["310431"]}}`.
- `/drugs.json?name=metformin` → conceptGroups by tty (SCD 76, SBD 58, including combinations).

## 5. Reference listed drug identification

**Orange Book data files** (https://www.fda.gov/media/76860/download)
- EOBZIP_2026_10.zip, 1.1 MB, Last-Modified 2026-11-13, updated monthly. Contains products.txt (7.5 MB), patent.txt and exclusivity.txt.
- products.txt is tilde-delimited: `Ingredient~DF;Route~Trade_Name~Applicant~Strength~Appl_Type~Appl_No~Product_No~TE_Code~Approval_Date~RLD~RS~Type~Applicant_Full_Name`. Type is RX, OTC or DISCN.
- **Join to openFDA:** Appl_Type "N" + Appl_No 020235 = openfda.application_number "NDA020235"; "A" maps to "ANDA".
- Gabapentin RLDs found:
  - NEURONTIN capsule N020235, TE AB (400 MG is also the RS)
  - NEURONTIN tablet N020882, TE AB1
  - NEURONTIN solution N021129, TE AA
  - GRALISE N022544, TE AB/AB2
  - The oral-solution RS is a generic, ACELLA A076403.
- **Pitfall:** the RLD can be discontinued. For metformin HCl tablet, GLUCOPHAGE N020357 is RLD=Yes but DISCN, and the RS is a generic (GRANULES INDIA A090564). Decide up front how to pick the comparator: the current NDA label, else the RS.
- **Pitfall:** one SPL can cover several NDAs and forms. The Neurontin SPL covers capsule, tablet and solution (openfda.application_number ["NDA020235","NDA021129"]).

**Same data via API, no file needed:**
- `https://api.fda.gov/drug/drugsfda.json?search=products.active_ingredients.name:"GABAPENTIN"+AND+products.reference_drug:"Yes"` → 5 applications, each products[] entry carrying brand_name, dosage_form, reference_drug, reference_standard, te_code and marketing_status.
- Some drugsfda records also lack an openfda block (e.g. Neurontin tablets).

## Recommended pipeline
1. Build the universe from DailyMed rxnorm_mappings (setid → SCD/SBD rxcui), then RxNav to get SCDF/SCDC groups.
2. Find the RLD/RS through Orange Book products.txt or drugsfda (Appl_No → NDA label setid via DailyMed `spls.json?application_number=`).
3. Pull text and tables from openFDA by set_id (`search=set_id:"<id>"`), or from the streamed bulk JSONL. Where openFDA lags or lacks the label, use DailyMed `/spls/<setid>.xml`.
4. Restrict to is_original_packager labels or dedupe repackagers, because repackagers dominate the counts.
5. Hand-verify every headline case against the current DailyMed PDF (downloadpdffile.cfm?setId=) and history.json, and cite the setid, version and published_date.