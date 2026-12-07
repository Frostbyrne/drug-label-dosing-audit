# extract/: deterministic dosing-fact extraction

This module reads the dosing-related text of a US drug label (SPL). It returns normalised dosing facts, and every fact carries its provenance. The parsing uses only regex and a small grammar. No LLMs are involved, the code is stdlib-only Python 3.10+, and the design favours precision. A parse that relied on a heuristic is marked `confidence: "low"`, and the machine-readable reasons are listed.

| file | purpose |
|---|---|
| `facts.py` | Extractor. `extract_facts(text, section=None, base_offset=0, types=None)`, `extract_label(sections)`, `parse_quantities(text)`, `parse_band(text)`. CLI: `python3 -I facts.py FILE` (plain text, or the JSON from `spl_text.py`) prints JSONL. |
| `spl_text.py` | Flattens SPL XML into dosing-relevant section texts. Tables are written one row per line with cells joined by ` \| `, and grid markers keep the columns aligned (see below). CLI: `python3 -I spl_text.py label.xml`. |
| `tests/test_facts.py` | 72 unit tests built on real label text. |
| `tests/build_fixtures.py` | Rebuilds `tests/fixtures/spl_sections.json` from DailyMed and openFDA with sequential, polite requests. It holds the XML in memory only. |
| `tests/fixtures/spl_sections.json` | About 250 KB: the dosing sections of 16 SPLs plus one openFDA record. Each entry has its setid, version, effective time and published date. |

Run the tests with `nice -n 19 python3 -m unittest discover -s extract/tests -v`. You can add `taskset -c 6,7` but it is not required. The tests need no network.

## Input text conventions

`facts.py` accepts two kinds of input:

1. **Row-wise flattened SPL** from `spl_text.py`. This is preferred because it gives high-confidence table parses.
   - A table row is one line, and its cells are separated by ` | `.
   - `<` marks a cell covered by a colspan from the left.
   - `^` marks a cell covered by a rowspan from above. The extractor uses it to carry a row label down, e.g. the Xarelto indication.
   - A table footnote becomes `*` in the cell, and its text follows the table as a `* ...` line.
   - Headings sit on their own lines. Numbered headings (`2.5 ...`) and short unnumbered title lines form a heading path.
   - A raw newline inside an XML text node is turned into a space. This matters because SPL often encodes `1.73 m<sup>2</sup>` across a line break, and the flattened text then reads `1.73 m 2`. The renal-unit grammar accepts `1.73 m2`, `1.73m 2`, `1.73 m 2` and `1.73 m²`.
2. **openFDA run-on text**, where a table is flattened with no row delimiters (see `scout/method.md`). Run-on renal tables are parsed only when a renal metric, a `(mg...)` header fragment and at least two comparator-prefixed bands are present. Only ranges such as `900 to 3600` and regimen tokens such as `300 TID` are read. These facts are **always low confidence** (`runon_table`). Prefer SPL XML, or the HTML in openFDA's `*_table` fields.

## Fact schema (schema version `1.0`)

### Common fields (every fact)

| field | meaning |
|---|---|
| `schema` | `"1.0"` |
| `fact_type` | One of `max_dose`, `renal_adjustment`, `dialysis`, `hepatic_adjustment`, `pediatric_dose`, `dose_quantity`. |
| `section` | The section name passed in. `extract_label` uses `"<section>: <title>"`. |
| `headings` | Heading path above the sentence, e.g. `["2 DOSAGE AND ADMINISTRATION", "2.2 Patients with Renal Impairment"]`. |
| `sentence` | The exact source sentence, or the table row line, **verbatim**: `text[sentence_span[0]:sentence_span[1]] == sentence`. |
| `sentence_span` | `[start, end)` character offsets into the input text, plus `base_offset`. |
| `span` | Offsets of the core match, which always lies inside `sentence_span`. Examples: the band expression, the trigger and quantity, the first-to-last dose. |
| `source_kind` | `prose`, `table_row` or `runon_table`. |
| `confidence` | `high` or `low`. It is `low` if and only if `low_confidence_reasons` is non-empty. |
| `low_confidence_reasons` | See the codes below. |
| `notes` | Informational notes that do not lower confidence: `unit_from_header`, `no_numeric_band`, `severity_unspecified`. |
| `mode` | (Most types) `recommendation` or `descriptive`. Trial or PK narration is `descriptive` and always low confidence. Strong cues are trial, study, subjects, placebo, received, "were administered", "mean", "postmarketing reports" and similar. Weak cues are exposure, AUC, concentrations and similar; they count only when the sentence has no recommendation verb. |
| `table` | (Table rows) `{caption, header}`. |

### Quantity object (inside `doses`, `quantity`)

`{value, value_hi, unit, unit_raw, dimension, per, per_kg, per_m2, per_day, kind, value_mg, value_hi_mg, flags, style_flags, moiety, span, text, frequency_per_day?, frequency_text?, unit_from_header?, column?}`

- `unit` is canonical: `mg`, `mcg` (µg, μg and ug map here), `g`, `ng`, `mL`, `IU`, `units`, `mEq` or `mmol`. `dimension` is `mass`, `volume` or `amount`. `value_mg` is given for mass units only. `units`, `mEq` and `mmol` are never converted to mass.
- `per` lists the denominators in order, e.g. `["kg","day"]` for `mg/kg/day`.
- `kind` is one of:
  - `dose`
  - `strength`: a product strength, e.g. `20 mg whole tablets` or `capsules (30 mg)`.
  - `concentration`: `/mL`, `/L`.
  - `lab`: `/dL`, e.g. serum creatinine.
  - `rate`: `/min`, `/hour`.
  - `vehicle`: e.g. `5 to 10 mL of water`.
- Excluded on purpose: `mL/min` (renal clearance), `1.73 m2` (BSA), `kg` (body weight), percentages, and any number joined to a unit on the next line or row.
- `flags` hold error-prone notation for unit-anomaly detection (FDA 2022 container and carton guidance; ISMP):
  - `naked_decimal`: `.5 mg`
  - `trailing_zero`: `1.0 mcg/kg/day`
  - `microgram_symbol`: µg or ug
  - `cc_abbreviation`
  - `unit_switch_in_range`: e.g. `5 mg to 10 mcg`
- `style_flags` hold harmless notation: `hyphenated` (`500-mg`) and `thousands_separator` (`1,500 mg`).
- `moiety` gives salt-versus-base hints. It is `null` or one of:
  - `{form: "salt", term, equivalent_to?, equivalent_of?}`, e.g. `556.2 mg of valacyclovir hydrochloride equivalent to 500 mg of the free base`
  - `{form: "base"}`
  - `{form: "equivalence", ...}`
- `frequency_per_day` is parsed from the text after the quantity: QD/BID/TID/QID, "once/twice/three times daily", "every N hours", "every other day" = 0.5, "once weekly" = 1/7, "twice weekly" = 2/7. In tables it can come from a frequency-only cell in the same row (`frequency_from_row`).

### Band object (renal `band`, `age_bands`, `weight_bands`)

`{lo, lo_inclusive, hi, hi_inclusive, unit, text, notes}`. An open side is `null`. Inclusivity follows the comparator:

| expression | lo / lo_inclusive | hi / hi_inclusive |
|---|---|---|
| `≥ 60`, `at least 60`, `greater than or equal to 60`, `60 or greater` | 60 / true | null / null |
| `>30 to 59` (Neurontin) | 30 / **false** | 59 / true |
| `≥15 to <30`, `greater than or equal to 30 ... to less than 45` | 15 / true | 30 / **false** |
| `30 to 50`, `30 – 50`, `30-49`, `between 10 and 60` | 30 / true | 50 / true, with note `inclusive_assumed` |
| `50 to ≤ 80` | 50 / true | 80 / true, with no assumption note |
| `<30`, `less than 30`, `below 30` | null | 30 / false |
| `≤ 10 mL/minute`, `less than or equal to 60 mL per minute` | null | 10 / true |
| `15*` (bare number in a renal table row) | 15 / true | 15 / true, note `bare_number_band`, low confidence |

The extractor never repairs gaps or overlaps between bands. For example, Neurontin's `>30 to 59` and `≥ 60` leave 59–60 undefined, and Lyrica's `30–60` and `15–30` share the value 30. Compare bands as intervals downstream.

### `renal_adjustment`

One fact per band. A sentence with several bands yields several facts.

| field | meaning |
|---|---|
| `band` | A band object, or `null` with `band_absent: true` for categorical statements, e.g. "Dosage reduction is recommended ... renal impairment". |
| `metric` | `CrCl` (creatinine clearance, CrCl, CLcr, Ccr), `eGFR` (eGFR, GFR, estimated glomerular filtration rate) or `null`. It comes from the nearest preceding mention in the sentence, then the table cell, then the table header, then the heading. |
| `metric_source` | `sentence`, `table_cell`, `table_header`, `heading` or `runon_header`. |
| `unit` | `mL/min` or `mL/min/1.73m2`. It is taken from the band, then the rest of the sentence, then the table header. `unit_indexed_bsa` is `true` for `/1.73 m2`. The extractor **does not convert between the two**: an eGFR stated in absolute mL/min (allopurinol) stays as stated. This keeps D4d metric mismatches visible. |
| `equation` | Equations named anywhere in the same section text: `cockcroft-gault`, `mdrd`, `ckd-epi`, `schwartz`. |
| `severity` | Descriptors near the band, e.g. `["moderate"]`. |
| `esrd` | Boolean. |
| `dialysis` | Modalities in the band's local context: `HD`, `PD`, `CRRT`, `unspecified`. |
| `actions` | Any of `contraindicated`, `not_recommended`, `avoid`, `discontinue`, `no_adjustment`, `reduce`, `adjust`, `not_studied`, `limited_data`, `use_caution`, `dose`. `dose` means doses are assigned to the band. |
| `doses` | Quantity list for the band. |
| `initiation_only` | `true` for "Initiation ... is not recommended" (metformin eGFR 30–45). |
| `band_source` | (Tables) `row`, `caption` (Lovenox: the band is in the caption and the indications are rows) or `column_header` (Valtrex: the bands are columns and the indications are rows). |
| `row_label` | (Tables) Indication or severity label, carried down through `^` rowspans. |

**Assigning doses to bands in prose.**

- If a sentence has several bands, each band owns the text up to the next band.
- If no band owns any dose, every band inherits the doses that come before the first band. Example: "The dose of NESINA is 6.25 mg once daily for ... (CrCl ≥15 to <30 mL/min) or ... (CrCl <15 mL/min ...)".
- Actions are inherited the same way. Example: "no dose adjustment is recommended ... 30 to <50 mL/min and ... 50 to 80 mL/min".
- If doses fall between bands, the assignment is ambiguous and the fact is marked `ambiguous_band_dose_assignment`.

**Prose with severities but no numbers.** For a sentence such as "12.5 mg ... moderate renal impairment and 6.25 mg ... severe", the extractor pairs doses with severity mentions by position and marks the result `severity_dose_pairing_heuristic`, which is low confidence.

### `dialysis`

| field | meaning |
|---|---|
| `modalities` | Any of `HD`, `PD`, `CRRT`, `unspecified`. Negated mentions such as "ESRD not on dialysis" are removed, so such rows produce a `renal_adjustment` with `esrd: true` instead of a dialysis fact. |
| `actions` | Any of `supplemental_dose`, `no_supplemental_dose` ("supplemental doses ... should not be required"), `dose_after_dialysis`, `timing_independent` ("without regard to the timing of dialysis"), plus the generic actions above. |
| `doses`, `esrd`, `mode` | As above. |

Sentences about overdose management, "may benefit from hemodialysis", and removal of the drug by dialysis are skipped.

### `hepatic_adjustment`

| field | meaning |
|---|---|
| `system` | `child_pugh` if any Child-Pugh class is present, `nci` if NCI is mentioned, otherwise `descriptive`. |
| `child_pugh_classes` | e.g. `["B","C"]`. "Child-Pugh A, B", "class A or B", "Grade A and B" and "score 7-9" (mapped to B) are all accepted. |
| `severity` | `mild`, `moderate` and/or `severe` near the hepatic mention. "mild to moderate" expands to both. |
| `severity_to_child_pugh` | **Only filled when the label itself pairs them**, e.g. `moderate (Child-Pugh B)` or `mild to moderate ... (Child-Pugh Grade A and B)`. The extractor never assumes that mild means A. |
| `actions`, `doses`, `mode` | As above. |

Notes and reasons: `severity_unspecified` (a note), and `renal_and_hepatic_in_sentence` (low confidence). "Hepatic failure" is treated as an adverse event, not an impairment class.

### `max_dose`

Triggers are "maximum/maximal", "not to exceed", "should/must/do not exceed", "not exceeding", "no more than" and "do not take more than". Tables also count: any dose in a column whose header contains "Maximum" becomes a max fact.

| field | meaning |
|---|---|
| `value`, `value_hi`, `unit`, `dimension`, `per_kg`, `per_m2` | The capped quantity. |
| `basis` | `per_day` (`/day`, "daily", "total daily dose", "in 24 hours"), `per_dose` (a frequency follows, "for the first two doses", "single dose") or `unspecified`. `unspecified` is low confidence. |
| `frequency_per_day` | For per-dose caps. |
| `daily_value`, `daily_value_source` | `explicit`; `explicit_parenthetical` ("100 mg three times a day (300 mg/day)"); `derived_from_frequency` ("1 gram 3 times daily" gives 3 g/day); or `null`. |
| `qualifiers` | Any of `initial`, `starting`, `single`, `loading`, `maintenance`, `first two doses`. |
| `population` | `{group: pediatric \| adult \| geriatric \| adolescent_and_adult \| adult_and_pediatric \| null, age_bands, weight_bands, renal_band?, hepatic?}`. Lyrica's maximum carries `renal_band` CrCl ≥ 60. |
| `indication_context` | The table row label, or the nearest "Dosage for ..." heading. |
| `trigger` | The matched phrase, or `column:<header>` for table columns. |
| `quantity` | The full quantity object. |

Count units ("6 tablets in 24 hours") produce `dimension: "count"` and the reason `count_units_need_strength`; converting them to mg needs the strength.

These are **not** max doses, and each has a test: "maximum time between doses should not exceed 12 hours"; "Dosages up to 2400 mg/day have been administered"; "maximum effect of any given dosage level"; "Do not exceed 1 day of treatment"; animal-study sentences.

### `pediatric_dose`

A fact is emitted when the sentence or table row is in pediatric context and contains at least one dose. Pediatric context means one of:

- a pediatric word in the sentence;
- a pediatric word in the heading, unless the sentence says "adult";
- an age band whose upper bound is 18 years or less;
- in tables, a weight or age band in the row, or a pediatric row label.

| field | meaning |
|---|---|
| `age_bands` | Age bands with `lo_unit`/`hi_unit` (years, months, weeks, days) and `lo_years`/`hi_years`. Examples: "3 to 4 years of age", "1 Month to < 6 Months", "from birth to less than 18 years", "10 years of age and older", "over 10 years". |
| `weight_bands` | Weight bands in kg. Examples: "weighing 20 to 40 kg", "≥50 kg", "30 kg or more". A unitless table cell under a "Body Weight (kg)" header gets `unit_from_header`. |
| `doses` | Quantities (kind `dose`, or a mass rate). |
| `per_kg`, `per_m2` | Booleans. |
| `max` | Max facts found in the same sentence or row. |
| `indication_context`, `row_label`, `mode` | As above. |

Open-ended bands of 12 years or older (e.g. "Patients 12 Years of Age and Above") and "adults and adolescents" are classified as `adolescent_and_adult`, and **no** `pediatric_dose` is emitted for them. "Every 2 weeks to 4 weeks" is a titration interval, not an age band. Sentences stating that a dose "has not been studied" are low confidence (`not_studied_statement`).

### `dose_quantity`

One fact per quantity in the text, with `quantity` (the object above) and `anomaly_flags` (= `quantity.flags`). Downstream unit-anomaly checks use these: mg vs mcg vs g, mg vs mL, salt vs base, 10x/1000x ratios.

### Low-confidence reason codes

| code | meaning |
|---|---|
| `descriptive_statement` | Trial, PK or postmarketing narration. |
| `runon_table` | openFDA run-on table parse. |
| `bare_number_band` | Band row label is a bare number such as `15*`. |
| `ambiguous_band_dose_assignment` | Doses fall between several bands in one sentence. |
| `severity_dose_pairing_heuristic` | Severities and doses were paired by position. |
| `metric_unspecified` | Band found but no CrCl/eGFR metric. |
| `unit_missing` | Band has no mL/min unit in the band, sentence or header. |
| `basis_unspecified` | Max dose is neither per-day nor per-dose. |
| `count_units_need_strength` | Max dose is stated in tablets or capsules. |
| `renal_and_hepatic_in_sentence` | Hepatic fact from a sentence that also mentions renal function. |
| `not_studied_statement` | Pediatric dose quoted in a "not studied" statement. |
| `row_shorter_than_header` | Table row has fewer cells than the header; column mapping is uncertain. |
| `no_action_found` | Categorical renal statement with no action. |

## Fixtures (real labels; all fetched 2026-12-07)

| key | setid | SPL version | why |
|---|---|---|---|
| neurontin | 97935fd9-1d4a-43b6-a5d9-de994591187b | 49 | RLD NDA020235. CrCl table, hemodialysis row, pediatric mg/kg. |
| keppra | 3ca9df05-a506-4ec8-a4fe-320f1219ab21 | 37 | RLD NDA021035. CrCl mL/min/1.73m2 table, pediatric mg/kg and weight bands. |
| xarelto | 10db92f9-2300-4a80-836b-673e1ae91610 | 65 | RLD NDA022406. CrCl in cells with rowspans, Child-Pugh, pediatric weight table. |
| januvia | f85a48d0-0407-4c50-b0fa-7673a160bf01 | 71 | RLD NDA021995. eGFR bands in words, dialysis. |
| valtrex | f8e0d8f8-cb73-4206-a484-88f5c4fbd719 | 32 | RLD NDA020487. Bands as table columns, salt/base. |
| lanoxin | d91e3646-4c63-4512-ab22-db39c085c4dc | 12 | RLD NDA020405. mcg/kg from table headers. |
| tamiflu | ee3c9555-60f2-4f82-a760-11983c86e97b | 45 | RLD NDA021087. Severity(band) rows, ESRD/HD/CAPD, weight bands. |
| lyrica | 60185c88-ecfd-46f9-adb9-b97c6b00a553 | 59 | RLD NDA021446. Word comparators, pediatric max with cap. |
| lovenox | 5017a927-2a24-4f27-89f9-27c805bf7d59 | 33 | RLD NDA020164. Band in caption, first-two-doses max. |
| synthroid | 1e11ad30-1041-4520-10b0-8f9d30d30fcc | 1537 | RLD NDA021402. mcg/kg/day age bands, trailing zero. |
| eliquis | e9481622-7cc6-418a-acb6-c5450daae9b0 | 39 | RLD NDA202155. Child-Pugh A/B/C, unitless weight bands. |
| toprol_xl | 496ddfaa-7c9c-4888-b747-a210249b367a | 7 | RLD NDA019962. Pediatric initial max. |
| allopurinol | 30ad5ba2-1cef-4933-b104-0597f6a2aaa2 | 5 | NDA016084. eGFR stated in absolute mL/min, dialysis. |
| metformin_brp | 88af3365-1145-45a1-ab0f-1c794f0c13db | 103 | Metformin IR, repackager (Bryant Ranch) copy. eGFR contraindicated / not recommended, `m 2` superscript. |
| ibuprofen_aurobindo | 00872852-680a-41b3-901b-b991b12a176d | 6 | ANDA213794. "Do not exceed 3200 mg total daily dose". |
| nesina | a3768c7e-aa4c-44d3-bc53-43bb7346c0b0 | 23 | RLD NDA022271. `≥30 to <60`, two bands with one dose, Child-Pugh grade. |
| neurontin_pfizer_openfda | ee9ad9ed-6d9f-4ee1-9d7f-cfad438df388 | 47 (openFDA) | openFDA run-on renal table. |

Each fixture entry also stores `effective_time`, `published_date` and the DailyMed URL. Rebuilding the fixtures may pull newer label versions, and `test_fixture_cites` will then fail on purpose so that the quoted sentences get re-checked.

## Known limitations

These are deliberate, in favour of precision.

- Inline openFDA headings (e.g. `2.3 Dosage Adjustment ...` in the middle of a string) are not split out, so run-on facts have long `sentence` values.
- Doses written as words ("one-half the daily dose") and formulas or equations (images in SPL) are not parsed.
- Indication context is taken from headings or row labels. It is not linked to section 1 Indications.
- Pediatric facts are recall-oriented within pediatric context. Use `mode`, `confidence` and the quantity `kind` to filter. `strength`, `vehicle` and descriptive sentences are already separated out.
- Multi-row table headers are concatenated per column. When a row is shorter than its header, column names may be off, and the reason `row_shorter_than_header` is recorded.
- On fixture text the extractor gives about 1,060 facts. Of the non-quantity facts, about 15% are low confidence. Nothing here is a measured precision or recall. A hand-labelled evaluation set is the next step.
