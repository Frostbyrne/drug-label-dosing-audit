# ingest/: build the product universe and extract the dosing sections

`fetch.py` takes a list of target products (ingredient + RxNorm dose form). For each target it:

1. builds the universe of DailyMed SPL setids for that product,
2. joins each label to the Orange Book (RLD/RS flags, ANDA vs NDA),
3. streams the current SPL XML from DailyMed,
4. keeps only the dosing-relevant content: compact gzip JSONL, one line per setid, plus a manifest.

Requirements: Python 3.9+ with the stdlib and `requests`. No API keys. Nothing large touches disk: zips and XML are inflated and parsed straight from the socket. The only files written are the two outputs.

```
ingest/run.sh targets.csv OUTDIR [options]      # nice -n 19; pins to CPUs 6,7 only if nproc >= 8 (override: LABEL_CPUS)
python3 -I ingest/fetch.py targets.csv OUTDIR [options]   # same, unpinned (CI)

  --rate 4            max requests/s, shared by all hosts (DailyMed/RxNav limit we respect: <= 5)
  --workers 4         concurrent SPL downloads (still bounded by --rate)
  --reuse PREV.jsonl.gz   weekly mode: setids whose current DailyMed version equals the previous record's are not refetched
  --universe-only     stop after the universe (RxNav + mappings + Orange Book); for sizing and cost estimates
  --no-dailymed-list  skip the spls.json?rxcui listing (fewer requests, but no published_date and no version pre-check)
  --keep-pregnancy    also keep the 8.1-8.3 pregnancy/lactation/reproduction subsections (dropped by default)
  --limit N           at most N setids per target (smoke tests)
```

## targets.csv

The file needs a header row. Lines starting with `#` are ignored.

| column | required | example | notes |
|---|---|---|---|
| ingredient | yes | `metformin` | RxNorm IN name; a combination uses its MIN name, e.g. `sulfamethoxazole / trimethoprim` |
| dose_form | yes | `Oral Tablet`, `Extended Release Oral Tablet`, `Oral Capsule` | RxNorm DF name. IR and ER are different targets. |
| ob_ingredient | no | `METFORMIN HYDROCHLORIDE` | Orange Book `Ingredient`, `\|`-separated. If omitted, the script uses the ingredient, or the ingredient plus salt words, and matches single-ingredient products only. |
| ob_df_route | no | `TABLET;ORAL` | Orange Book `DF;Route`, `\|`-separated. If omitted, it is mapped from dose_form (table `DF_TO_OB` in fetch.py). |

Set `ob_ingredient` and/or `ob_df_route` explicitly in these cases (the 40-target sizing run showed each one; the script logs a WARNING and stores it in `manifest.targets[].warnings`):
- **Combinations:** SMX/TMP is `SULFAMETHOXAZOLE; TRIMETHOPRIM` in the Orange Book.
- **Comma-named ingredients:** e.g. `NITROFURANTOIN, MACROCRYSTALLINE`.
- **Injectables:** enoxaparin is not `INJECTABLE;INJECTION`.

`targets_test.csv` holds the 2-ingredient test.

## Pipeline (what is requested, from where)

| step | source | requests |
|---|---|---|
| RxNorm: IN → SCDF named exactly `<ingredient> <dose_form>` → SCD+SBD (plus SBDs of each SCD) | RxNav REST | about 3 + n_SCD per target |
| Universe: stream `rxnorm_mappings.zip` (7 MB, 472k rows). Keep a row if its RXCUI is a target SCD/SBD, or if its RXSTRING matches `^(N HR )?<ingredient>[ salt] <num> <UNIT> <dose form>( [Brand])?$` (catches retired rxcuis; still single-ingredient only) | dailymed-data.nlm.nih.gov | 1 total |
| RLD/RS, ANDA/NDA, TE code, applicant: stream Orange Book `EOBZIP_*.zip` → `products.txt`, filtered to the target's ingredient + DF;Route | fda.gov/media/76860 | 1 total |
| Current version + published date for each setid, and new setids not yet in the mappings file | DailyMed `/spls.json?rxcui=` (100 per page) | about 1-3 per SCD/SBD |
| Label content | DailyMed `/services/v2/spls/<setid>.xml`, streamed into `XMLPullParser`. Each top-level section is processed and freed as soon as it closes. **Fallback:** `/dailymed/getFile.cfm?setid=&type=zip`, streaming only the first (XML) member. This was needed for setid 8ae4a0c1-…, whose `.xml` endpoint returns HTTP 200 with a 4-byte body. | 1 per setid |

There is one rate limiter for all hosts, with exponential backoff on 429 and 5xx.

## Output

### `OUTDIR/labels.jsonl.gz`: one line per setid (sorted)

```
setid, version, effective_date (SPL effectiveTime, YYYYMMDD), published_date (DailyMed list; null if not listed),
document_id, title, document_type{code,name}, product_type ("RX"|"OTC"|"OTHER", from the document type code 34391-3/34390-5),
labeler{name,duns}, targets[...], role{target: RLD|RS|NDA_AUTHORIZED_GENERIC|ANDA|NDA_non_RLD|OTHER:..|no_application_in_spl},
applications[{id:"ANDA075350", category:"ANDA"|"NDA"|"NDA AUTHORIZED GENERIC"|..,
              ob{target:{appl_type,appl_no,applicant,trade_name,df_route,rld,rs,marketed,te_codes,strengths,rs_strengths}}}],
products[{ndc, name, form, generic, routes[], approval{id,category}, marketing_status, source_ndcs[],
          target_match{target: bool},
          active[{class_code, substance, substance_unii, moiety, moiety_unii,
                  strength_expressed_as: "salt"|"base"|"reference", reference_substance,
                  numerator, numerator_unit, denominator, denominator_unit}]}],
format: "PLR"|"non-PLR", has_dosing_text, target_form_match{target: bool}, labeler_matches_ob_applicant (heuristic; null if no OB match),
sections[{kind, tags[], code, title, depth, parent (index into sections or null), text, highlights?, within?}],
repackager{is_repackager, signals[], establishment_operations[], source_ndcs[], source_setids[], identical_text_original_setid},
content_sha1 (normalised dosing text, how_supplied excluded), dedup_key ("<app ids>|<sha1[:12]>"),
rxnorm{target:{mapping_version, rxcuis{rxcui:{str,tty[],how:"rxnav"|"rxstring"}}}}, universe_source[], xml_bytes, xml_source, version_note?
```

**Section kinds.** The kind comes from the LOINC code where one exists. Otherwise it comes from the title, because generics often code real sections as 42229-5 "UNCLASSIFIED". A subsection inherits its parent's kind.
- `dosage_and_administration` (34068-7) and all its subsections.
- `dosage_forms_and_strengths` (43678-2).
- `use_in_specific_populations` (43684-0). This covers 8.6 Renal and 8.7 Hepatic, which are usually coded 42229-5. Pregnancy, lactation and reproduction subsections are dropped by default.
- `pediatric_use` (34081-0) and `geriatric_use` (34082-8). These are found anywhere, which covers non-PLR PRECAUTIONS.
- `other_renal_hepatic`: any other section whose title names renal/hepatic impairment or insufficiency. Examples: non-PLR "PRECAUTIONS > Impaired hepatic function" and "CLINICAL PHARMACOLOGY > Renal Insufficiency"; also 12.3 PK subsections. `within` = top-level section title.
- `how_supplied` (34069-5). Included only for non-PLR labels, or PLR labels with no DF&S section, as the strengths equivalent.

`tags` ⊆ {renal, hepatic, pediatric, geriatric} comes from the section title, e.g. "2.3 Dosage Adjustment in Patients with Renal Impairment" gets `renal`.

To rebuild a full section, concatenate entries in order. `text` is the section's own narrative only; child sections are separate entries linked by `parent`. Highlights (`<excerpt>`) are kept apart in `highlights`, so they do not duplicate the FPI text.

**Text flattening.**
- Paragraphs, list items (`- ` or `1. `) and `<br/>` become newlines. All other source whitespace collapses to one space.
- Tables become a `[TABLE] … [/TABLE]` block. It has a `Caption:` line, then one line per `<tr>` with cells joined by ` | `. A `rowspan` cell is repeated in each row it covers, and a `colspan` cell is padded with empty cells. So the renal table rows keep their CrCl band label, which openFDA's flattened text loses.
- `<sup>`/`<sub>` become `^x` / `_x`, e.g. `mL/min/1.73 m^2`, `x10^3`, footnote markers `15 ^a`. Images become `[image]`; for example, the Cockcroft-Gault equation is often an image.

**Salt vs base.** Taken from the SPL ingredient class:
- `ACTIM` means the strength is stated as the moiety → `base`.
- `ACTIB` with substance UNII ≠ moiety UNII → `salt` (e.g. metformin hydrochloride 500 mg).
- `ACTIB` with the substance being the moiety itself → `base`.
- `ACTIR` → `reference`.
- Pre-2009 SPLs (`manufacturedMedicine`/`activeIngredient`, class_code `LEGACY_ACTIVE`) are classified by UNII comparison.

### `OUTDIR/manifest.json`

- **Source dates:** `rxnorm_mappings` (Last-Modified, ETag, zip member mtime, row count); `orange_book` (EOBZIP filename, Last-Modified, products.txt mtime); DailyMed `db_published_date`; RxNav data version.
- **Per target:** the resolved rxcuis, the matching Orange Book applications with all product rows (strength, TE, RLD, RS, RX/OTC/DISCN), warnings, and counts.
- **`spls`:** `{setid: {version, effective_date, published_date, xml_bytes, labeler}}`.
- **Run data:** request counts by kind, bytes downloaded, runtime and errors.

## Repackager / relabeler flags and deduplication

`repackager.is_repackager` is true when either:
- some product has `asEquivalentEntity` (SPL code C64637, "same as" a source NDC; this is how repackager SPLs point back to the source product), or
- the establishment operations include REPACK/RELABEL and not MANUFACTURE.

The weak signal `labeler_name_list` (a regex of known repackagers and distributors) is recorded in `signals` but does not decide the flag.
- `source_ndcs` → `source_setids` resolves the source label inside the fetched universe.
- `identical_text_original_setid` is set when a repackager's dosing text is byte-identical (after normalisation) to an original-packager label of the same application.
- `dedup_key` collapses identical texts per application.

`labeler_matches_ob_applicant = false` on a non-repackager usually means a private-label distributor (Solco for Prinston, Camber for Ascent, NorthStar for Aurobindo, Epic for Rising, …). These are not flagged as repackagers. The analysis should treat them as copies of the applicant's text unless their text differs.

`role` is application-level. A repackager of the RS ANDA has role `RS`, so combine `role` with `repackager.is_repackager` to pick the comparator label.

## End-to-end test (2026-12-07, `targets_test.csv`; output copied to `sample_out/`)

| | gabapentin, Oral Capsule | metformin, Oral Tablet (IR) |
|---|---|---|
| setids in universe (mappings ∪ DailyMed list) | 368 (368 / 367) | 274 (274 / 270) |
| records written | 368 | 274 |
| repackager / original | 319 / 49 | 231 / 43 |
| distinct applications in SPLs | 28 | 24 |
| distinct dosing texts (sha1) | 201 | 125 |
| PLR / non-PLR | 317 / 51 | 180 / 94 |
| has D&A text | 354 (the rest are repackager "HOW SUPPLIED only" SPLs and kits) | 273 |
| repackager text identical to an original's | 51 | 55 |
| Orange Book RLD / RS | NDA020235 (Neurontin) / NDA020235 | NDA020357 (Glucophage, **DISCN**) / ANDA090564 (Granules) |
| roles | RLD 3, ANDA 361, no application in SPL 4 | RS 90, ANDA 177, no application in SPL 7 |

Notes on the table:
- The gabapentin RLD labels are Viatris v49 (97935fd9-…, published Nov 23 2026) and Pfizer v47 (ee9ad9ed-…).
- The metformin RS labels are 90 SPLs, including Granules' own labels and distributors and repackagers of ANDA090564.

Run cost:
- **Totals:** 684 requests (642 SPL XML, 1 zip fallback, 23 DailyMed list, 16 RxNav, 2 bulk files), 137 MB streamed, 0 errors, **177 s wall** at `--rate 4`, peak RSS 87 MB, user CPU about 14 s.
- **Output:** `labels.jsonl.gz` 0.81 MB (about 1.3 KB/record gz, 11 KB/record raw JSON), `manifest.json` 0.2 MB. Median SPL XML is 207 KB.
- **Weekly re-run** with `--reuse`: 46 requests, 14 s. Only the 5 setids absent from the DailyMed list were refetched.

## Cost estimate for 40 targets

`--universe-only` on a realistic 40-target list took 303 requests (RxNav) and 96 s. The list: gabapentin, metformin IR/ER, lisinopril, amlodipine, atorvastatin, levetiracetam, pregabalin, famotidine, cipro- and levofloxacin, amoxicillin, (val)acyclovir, allopurinol, the DOACs, enoxaparin, digoxin, lithium, topiramate, lamotrigine, memantine, ranitidine, cetirizine, the opioids, methotrexate, warfarin, spironolactone, the sulfonylureas, baclofen, sotalol, nitrofurantoin, SMX/TMP. It found **5,549 setids**, ranging from 10 (enoxaparin) to 388 (atorvastatin); 139 per target on average.

| | first full run | weekly re-run (`--reuse`) |
|---|---|---|
| requests | about 5,550 SPL + about 400 DailyMed list + about 300 RxNav + 2 ≈ **6,300** | about 700 + changed SPLs (typically 1-5%, i.e. 50-300) ≈ **800-1,000** |
| wall time @ 4 req/s | **≈ 27 min** (≈ 22 min at the 5 req/s cap) | ≈ 4-5 min |
| network in (streamed, not stored) | ≈ 1.2 GB (5,550 × 0.21 MB) + 8 MB | ≈ 20-70 MB |
| disk out | ≈ 7-8 MB `labels.jsonl.gz` + ≈ 2 MB manifest | same |
| /tmp | 0 | 0 |
| RAM / CPU | < 100 MB RSS, about 2 CPU-min | negligible |

No openFDA requests are made, so the keyless 1,000/day cap does not apply.

## Known limitations / pitfalls seen live

- **One SPL can cover several forms.** Neurontin covers capsule, tablet and solution, and an Ascend SPL covers metformin IR and ER. D&A text is shared across them. `products[].target_match` and `target_form_match` tell you which products are the target. Text is not split per form.
- **No application number in pre-2009 SPLs.** These use `manufacturedMedicine` with no `<approval>`, so `applications` is empty and `role = no_application_in_spl`. 4 gabapentin and 7 metformin labels are like this, including old Mutual/Caraco/Watson/Actavis labels and "Physician Therapeutics" kits. Join them by NDC (openFDA NDC or RxNav) if they matter.
- **Kits.** Some kits (Cyclo/Gaba packs, medical-food kits) are in the universe because the mappings file maps them to the SCD. They show `target_form_match = false` and usually `has_dosing_text = false`.
- **Renal/hepatic detection depends on titles.** Section codes for 8.6/8.7 are unreliable (42229-5), so detection uses title text plus nesting. Renal statements inside untitled D&A paragraphs are in the D&A text but are not tagged.
- **`effective_date` is not the publication date.** It is the SPL effectiveTime. `published_date` comes from DailyMed's list. Use `/spls/<setid>/history.json` for lag analysis (not fetched here).
- **`labeler_matches_ob_applicant` is a token-overlap heuristic.** Corporate renames (Parke-Davis vs Viatris, Teva vs Actavis) show as false.
- **XML parsing uses stdlib `xml.etree` (expat).** It does not fetch external entities, and expat ≥ 2.4 limits entity expansion.
