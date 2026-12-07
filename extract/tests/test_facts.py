"""Unit tests for extract/facts.py built from REAL label text.

Every fixture sentence comes from tests/fixtures/spl_sections.json, which was
fetched from DailyMed web services (SPL XML, flattened by spl_text.py) or from
openFDA (run-on text).  Each label entry records setid + SPL version +
published date; FIXTURE_CITES below repeats them so each test is citable:
    https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=<setid>

Every test first asserts that its quoted sentence really occurs in the
fixture (so tests cannot silently drift to invented text).  The two
"seeded mutation" tests at the end alter a real sentence on purpose (as the
methodology recommends for measuring unit-anomaly recall); they say so.

Run:  python3 -m unittest discover -s extract/tests -v
"""
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import facts as F  # noqa: E402

with open(os.path.join(HERE, "fixtures", "spl_sections.json"), encoding="utf-8") as fh:
    FIX = json.load(fh)["labels"]

# label key -> (setid, SPL version) as recorded in the fixture (checked in test_fixture_cites)
FIXTURE_CITES = {
    "neurontin": ("97935fd9-1d4a-43b6-a5d9-de994591187b", 49),
    "keppra": ("3ca9df05-a506-4ec8-a4fe-320f1219ab21", 37),
    "xarelto": ("10db92f9-2300-4a80-836b-673e1ae91610", 65),
    "januvia": ("f85a48d0-0407-4c50-b0fa-7673a160bf01", 71),
    "valtrex": ("f8e0d8f8-cb73-4206-a484-88f5c4fbd719", 32),
    "lanoxin": ("d91e3646-4c63-4512-ab22-db39c085c4dc", 12),
    "tamiflu": ("ee3c9555-60f2-4f82-a760-11983c86e97b", 45),
    "lyrica": ("60185c88-ecfd-46f9-adb9-b97c6b00a553", 59),
    "lovenox": ("5017a927-2a24-4f27-89f9-27c805bf7d59", 33),
    "synthroid": ("1e11ad30-1041-4520-10b0-8f9d30d30fcc", 1537),
    "eliquis": ("e9481622-7cc6-418a-acb6-c5450daae9b0", 39),
    "toprol_xl": ("496ddfaa-7c9c-4888-b747-a210249b367a", 7),
    "allopurinol": ("30ad5ba2-1cef-4933-b104-0597f6a2aaa2", 5),
    "metformin_brp": ("88af3365-1145-45a1-ab0f-1c794f0c13db", 103),
    "ibuprofen_aurobindo": ("00872852-680a-41b3-901b-b991b12a176d", 6),
    "nesina": ("a3768c7e-aa4c-44d3-bc53-43bb7346c0b0", 23),
    "neurontin_pfizer_openfda": ("ee9ad9ed-6d9f-4ee1-9d7f-cfad438df388", 47),
}

_CACHE = {}


def section_with(label, needle):
    """Return the fixture section text of `label` that contains `needle`."""
    for s in FIX[label]["sections"]:
        if needle in s["text"]:
            return s["text"]
    raise AssertionError(f"needle not found in fixture {label!r}: {needle!r}")


def facts_in(label, needle, ftype=None):
    """Facts (optionally of one type) whose source sentence contains `needle`."""
    text = section_with(label, needle)
    key = (label, id(text))
    if key not in _CACHE:
        _CACHE[key] = F.extract_facts(text, section=label)
    out = [f for f in _CACHE[key] if needle in f["sentence"]]
    if ftype:
        out = [f for f in out if f["fact_type"] == ftype]
    return out


def one(label, needle, ftype, **match):
    fs = facts_in(label, needle, ftype)
    for k, v in match.items():
        fs = [f for f in fs if _get(f, k) == v]
    assert len(fs) == 1, f"expected exactly one {ftype} for {needle!r} with {match}, got {len(fs)}: " + \
        json.dumps([(f.get('band'), f.get('actions'), f.get('value')) for f in fs])[:600]
    return fs[0]


def _get(f, dotted):
    cur = f
    for part in dotted.split("."):
        cur = cur.get(part) if isinstance(cur, dict) else None
    return cur


def band_tuple(f):
    b = f["band"]
    return (b["lo"], b["lo_inclusive"], b["hi"], b["hi_inclusive"])


def dose_tuples(f):
    return [(q["value"], q["value_hi"], q["unit"]) for q in f["doses"]]


class TestFixture(unittest.TestCase):
    def test_fixture_cites(self):
        for k, (setid, ver) in FIXTURE_CITES.items():
            self.assertEqual(FIX[k]["setid"], setid)
            self.assertEqual(FIX[k]["version"], ver)

    def test_provenance_invariants_all_fixtures(self):
        """sentence == text[sentence_span]; span inside sentence; offsets shift with base_offset."""
        n = 0
        for k, lab in FIX.items():
            for s in lab["sections"]:
                text = s["text"]
                for f in F.extract_facts(text, section=k):
                    a, b = f["sentence_span"]
                    self.assertEqual(text[a:b], f["sentence"])
                    self.assertTrue(a <= f["span"][0] <= f["span"][1] <= b, (k, f["fact_type"], f["sentence"][:80]))
                    self.assertIn(f["confidence"], ("high", "low"))
                    self.assertEqual(f["confidence"] == "low", bool(f["low_confidence_reasons"]))
                    n += 1
        self.assertGreater(n, 300)
        text = section_with("nesina", "CrCl ≥30 to <60 mL/min")
        base = F.extract_facts(text)
        shifted = F.extract_facts(text, base_offset=1000)
        self.assertEqual([f["span"][0] + 1000 for f in base], [f["span"][0] for f in shifted])
        self.assertEqual([[q["span"][0] + 1000 for q in f.get("doses", [])] for f in base],
                         [[q["span"][0] for q in f.get("doses", [])] for f in shifted])


# ---------------------------------------------------------------- renal: tables
class TestRenalTables(unittest.TestCase):
    def test_neurontin_ge60_row_units_from_header(self):
        f = one("neurontin", "≥ 60 | 900 to 3600 | 300 TID", "renal_adjustment")
        self.assertEqual(band_tuple(f), (60.0, True, None, None))
        self.assertEqual((f["metric"], f["unit"], f["unit_indexed_bsa"]), ("CrCl", "mL/min", False))
        self.assertIn((900.0, 3600.0, "mg"), dose_tuples(f))
        tid = [q for q in f["doses"] if q["value"] == 300.0][0]
        self.assertEqual(tid["frequency_per_day"], 3.0)
        self.assertIn("unit_from_header", f["notes"])
        self.assertEqual(f["confidence"], "high")

    def test_neurontin_exclusive_lower_bound(self):
        f = one("neurontin", ">30 to 59 | 400 to 1400", "renal_adjustment")
        self.assertEqual(band_tuple(f), (30.0, False, 59.0, True))
        self.assertTrue(all(q["frequency_per_day"] == 2.0 for q in f["doses"] if q["value_hi"] is None))

    def test_neurontin_bare_number_row_is_low_confidence(self):
        f = one("neurontin", "15* | 100 to 300 | 100 QD", "renal_adjustment")
        self.assertEqual(band_tuple(f), (15.0, True, 15.0, True))
        self.assertEqual(f["confidence"], "low")
        self.assertIn("bare_number_band", f["low_confidence_reasons"])

    def test_neurontin_hemodialysis_supplement_row(self):
        f = one("neurontin", "Hemodialysis | | 125* | 150*", "dialysis")
        self.assertEqual(f["modalities"], ["HD"])
        self.assertIn("supplemental_dose", f["actions"])
        self.assertEqual([q["value"] for q in f["doses"]], [125.0, 150.0, 200.0, 250.0, 350.0])

    def test_neurontin_footnote_below_15_reduce_and_equation(self):
        f = one("neurontin", "For patients with creatinine clearance <15 mL/min, reduce daily dose", "renal_adjustment",
                **{"band.hi": 15.0})
        self.assertEqual(band_tuple(f), (None, None, 15.0, False))
        self.assertIn("reduce", f["actions"])
        self.assertEqual(f["equation"], ["cockcroft-gault"])

    def test_keppra_bsa_indexed_header_with_detached_superscript(self):
        # header reads "Creatinine Clearance (mL/min/1.73m 2)"; row uses an en dash
        f = one("keppra", "Mild | 50 – 80 | 500 to 1,000 | Every 12 hours", "renal_adjustment")
        self.assertEqual(band_tuple(f), (50.0, True, 80.0, True))
        self.assertIn("inclusive_assumed", f["band"]["notes"])
        self.assertEqual((f["metric"], f["unit"], f["unit_indexed_bsa"]), ("CrCl", "mL/min/1.73m2", True))
        self.assertEqual(f["severity"], ["mild"])
        self.assertEqual(dose_tuples(f), [(500.0, 1000.0, "mg")])
        self.assertEqual(f["doses"][0]["frequency_per_day"], 2.0)   # from the "Every 12 hours" cell

    def test_keppra_lt30_row(self):
        f = one("keppra", "Severe | < 30 | 250 to 500", "renal_adjustment")
        self.assertEqual(band_tuple(f), (None, None, 30.0, False))
        self.assertEqual(f["severity"], ["severe"])

    def test_keppra_esrd_dialysis_row(self):
        f = one("keppra", "ESRD patients using dialysis | ---- | 500 to 1,000", "dialysis")
        self.assertEqual(dose_tuples(f), [(500.0, 1000.0, "mg")])
        self.assertEqual(f["doses"][0]["frequency_per_day"], 1.0)
        self.assertTrue(f["esrd"])

    def test_xarelto_metric_in_cell_and_rowspan_indication(self):
        f = one("xarelto", "^ | CrCl ≤50 mL/min* | 15 mg once daily", "renal_adjustment")
        self.assertEqual(band_tuple(f), (None, None, 50.0, True))
        self.assertEqual(f["metric"], "CrCl")
        self.assertEqual(f["row_label"], "Reduction in Risk of Stroke in Nonvalvular Atrial Fibrillation")
        self.assertEqual(dose_tuples(f), [(15.0, None, "mg")])

    def test_xarelto_avoid_use_row(self):
        fs = facts_in("xarelto", "^ | CrCl <15 mL/min | Avoid Use", "renal_adjustment")
        self.assertTrue(fs)
        for f in fs:
            self.assertEqual(band_tuple(f), (None, None, 15.0, False))
            self.assertEqual(f["actions"], ["avoid"])

    def test_tamiflu_severity_label_with_band_in_parentheses(self):
        f = one("tamiflu", "Mild (>60-90 mL/minute) | 75 mg twice daily", "renal_adjustment")
        self.assertEqual(band_tuple(f), (60.0, False, 90.0, True))
        self.assertEqual([q["frequency_per_day"] for q in f["doses"]], [2.0, 1.0])

    def test_tamiflu_esrd_not_on_dialysis_is_not_dialysis_guidance(self):
        needle = "ESRD Patients not on Dialysis | TAMIFLU is not recommended"
        self.assertEqual(facts_in("tamiflu", needle, "dialysis"), [])
        f = one("tamiflu", needle, "renal_adjustment")
        self.assertTrue(f["esrd"])
        self.assertEqual(f["actions"], ["not_recommended"])

    def test_tamiflu_capd_row(self):
        f = one("tamiflu", "ESRD Patients on Continuous Ambulatory Peritoneal Dialysis", "dialysis")
        self.assertEqual(f["modalities"], ["PD"])
        r = one("tamiflu", "ESRD Patients on Continuous Ambulatory Peritoneal Dialysis", "renal_adjustment")
        self.assertEqual(band_tuple(r), (None, None, 10.0, True))

    def test_lyrica_word_comparators(self):
        f = one("lyrica", "Greater than or equal to 60 | 150 | 300", "renal_adjustment")
        self.assertEqual(band_tuple(f), (60.0, True, None, None))
        self.assertTrue(all(q["per_day"] for q in f["doses"]))          # header "(mg/day)"
        g = one("lyrica", "Less than 15 | 25 | 25–50", "renal_adjustment")
        self.assertEqual(band_tuple(g), (None, None, 15.0, False))
        self.assertIn((25.0, 50.0, "mg"), dose_tuples(g))

    def test_valtrex_bands_as_columns(self):
        fs = facts_in("valtrex", "Herpes zoster | 1 gram every 8 hours", "renal_adjustment")
        by_band = {band_tuple(f): f for f in fs}
        self.assertEqual(set(by_band), {(50.0, True, None, None), (30.0, True, 49.0, True),
                                        (10.0, True, 29.0, True), (None, None, 10.0, False)})
        f = by_band[(30.0, True, 49.0, True)]
        self.assertEqual(f["band_source"], "column_header")
        self.assertEqual(f["row_label"], "Herpes zoster")
        self.assertEqual(dose_tuples(f), [(1.0, None, "g")])
        self.assertEqual(f["doses"][0]["value_mg"], 1000.0)
        self.assertEqual(f["doses"][0]["frequency_per_day"], 2.0)

    def test_valtrex_no_reduction_cell(self):
        fs = facts_in("valtrex", "Genital herpes: Initial episode | 1 gram every 12 hours | no reduction", "renal_adjustment")
        f = [x for x in fs if band_tuple(x) == (30.0, True, 49.0, True)][0]
        self.assertEqual(f["actions"], ["no_adjustment"])
        self.assertEqual(f["doses"], [])

    def test_valtrex_recurrence_count_is_not_a_renal_band(self):
        fs = facts_in("valtrex", "less than or equal to 9 recurrences/year", "renal_adjustment")
        self.assertTrue(fs)
        self.assertFalse(any(f["band"] and f["band"]["hi"] == 9.0 for f in fs))

    def test_allopurinol_egfr_absolute_ml_min(self):
        f = one("allopurinol", "> 15 to 30 mL/minute | 50 mg every other day", "renal_adjustment")
        self.assertEqual((f["metric"], f["unit"], f["unit_indexed_bsa"]), ("eGFR", "mL/min", False))
        self.assertEqual(band_tuple(f), (15.0, False, 30.0, True))
        self.assertEqual(f["doses"][0]["frequency_per_day"], 0.5)

    def test_allopurinol_on_dialysis_row(self):
        f = one("allopurinol", "On dialysis | 50 mg every 12 hours, or 100 mg every 24 hours", "dialysis")
        self.assertEqual([(q["value"], q["frequency_per_day"]) for q in f["doses"]], [(50.0, 2.0), (100.0, 1.0)])

    def test_lovenox_band_from_caption(self):
        f = one("lovenox", "Prophylaxis in abdominal surgery | 30 mg administered subcutaneously once daily",
                "renal_adjustment")
        self.assertEqual(band_tuple(f), (None, None, 30.0, False))
        self.assertEqual(f["band_source"], "caption")
        self.assertEqual(f["doses"][0]["frequency_per_day"], 1.0)


# ---------------------------------------------------------------- renal: prose
class TestRenalProse(unittest.TestCase):
    def test_januvia_words_ge_to_lt_indexed(self):
        f = one("januvia", "greater than or equal to 45 mL/min/1.73 m2 to less than 90 mL/min/1.73 m2", "renal_adjustment")
        self.assertEqual(band_tuple(f), (45.0, True, 90.0, False))
        self.assertEqual((f["metric"], f["unit"]), ("eGFR", "mL/min/1.73m2"))
        self.assertEqual(f["actions"], ["no_adjustment"])

    def test_januvia_severe_band_dose_and_dialysis(self):
        needle = "For patients with severe renal impairment (eGFR less than 30 mL/min/1.73 m2)"
        f = one("januvia", needle, "renal_adjustment")
        self.assertEqual(band_tuple(f), (None, None, 30.0, False))
        self.assertEqual(dose_tuples(f), [(25.0, None, "mg")])
        self.assertEqual(f["severity"], ["severe"])
        d = one("januvia", needle, "dialysis")
        self.assertEqual(d["modalities"], ["HD", "PD"])

    def test_nesina_two_bands_share_preceding_dose(self):
        fs = facts_in("nesina", "The dose of NESINA is 6.25 mg once daily for patients with severe renal impairment",
                      "renal_adjustment")
        self.assertEqual([band_tuple(f) for f in fs], [(15.0, True, 30.0, False), (None, None, 15.0, False)])
        self.assertTrue(all(dose_tuples(f) == [(6.25, None, "mg")] for f in fs))
        self.assertEqual([f["esrd"] for f in fs], [False, True])
        self.assertEqual(fs[0]["severity"], ["severe"])

    def test_metformin_detached_superscript_contraindicated(self):
        # SPL has "1.73 m<sup>2</sup>" -> flattened "1.73 m 2"
        f = one("metformin_brp", "are contraindicated in patients with an estimated glomerular filtration rate (eGFR) below 30",
                "renal_adjustment")
        self.assertEqual(band_tuple(f), (None, None, 30.0, False))
        self.assertEqual(f["unit"], "mL/min/1.73m2")
        self.assertEqual(f["actions"], ["contraindicated"])

    def test_metformin_initiation_not_recommended(self):
        f = one("metformin_brp", "Initiation of Metformin Hydrochloride Tablets in patients with an eGFR between 30 – 45",
                "renal_adjustment")
        self.assertEqual(band_tuple(f), (30.0, True, 45.0, True))
        self.assertEqual(f["actions"], ["not_recommended"])
        self.assertTrue(f["initiation_only"])

    def test_lovenox_two_bands_inherit_no_adjustment(self):
        fs = facts_in("lovenox", "No dosage adjustment is recommended in patients with creatinine clearance 30 to <50 mL/min",
                      "renal_adjustment")
        self.assertEqual([band_tuple(f) for f in fs], [(30.0, True, 50.0, False), (50.0, True, 80.0, True)])
        self.assertTrue(all(f["actions"] == ["no_adjustment"] for f in fs))

    def test_xarelto_pediatric_upper_inclusive(self):
        f = one("xarelto", "Mild renal impairment (eGFR: 50 to ≤ 80 mL/min/1.73 m2): No dose adjustment is required.",
                "renal_adjustment")
        self.assertEqual(band_tuple(f), (50.0, True, 80.0, True))
        self.assertNotIn("inclusive_assumed", f["band"]["notes"])

    def test_pk_narrative_is_descriptive_low_confidence(self):
        f = one("neurontin", "mean creatinine clearance ranging from 13-114 mL/min", "renal_adjustment")
        self.assertEqual(f["mode"], "descriptive")
        self.assertEqual(f["confidence"], "low")

    def test_exposure_sentence_without_action_gives_no_fact(self):
        fs = facts_in("xarelto", "In patients with CrCl <30 mL/min, rivaroxaban exposure and pharmacodynamic effects are increased")
        self.assertEqual([f for f in fs if f["fact_type"] in ("renal_adjustment", "dialysis")], [])

    def test_overdose_hemodialysis_is_not_dosing(self):
        fs = facts_in("keppra", "should be considered in cases of overdose")
        self.assertEqual([f for f in fs if f["fact_type"] == "dialysis"], [])

    def test_valtrex_negated_supplemental_dose(self):
        f = one("valtrex", "supplemental doses of VALTREX should not be required following CAPD or CAVHD", "dialysis")
        self.assertIn("no_supplemental_dose", f["actions"])
        self.assertNotIn("supplemental_dose", f["actions"])

    def test_eliquis_no_adjustment_including_dialysis(self):
        needle = "No dose adjustment is recommended for patients with renal impairment, including those with ESRD on dialysis"
        r = one("eliquis", needle, "renal_adjustment")
        self.assertIsNone(r["band"])
        self.assertEqual(r["actions"], ["no_adjustment"])
        self.assertEqual(one("eliquis", needle, "dialysis")["actions"], ["no_adjustment"])

    def test_severity_dose_pairing_without_numbers(self):
        fs = facts_in("nesina", "The recommended dose is 12.5 mg once daily in patients with moderate renal impairment",
                      "renal_adjustment")
        self.assertEqual([(f["severity"], dose_tuples(f)) for f in fs],
                         [(["moderate"], [(12.5, None, "mg")]), (["severe"], [(6.25, None, "mg")])])
        self.assertTrue(all(f["confidence"] == "low" for f in fs))

    def test_openfda_runon_table_low_confidence(self):
        fs = facts_in("neurontin_pfizer_openfda", "TABLE 1. NEURONTIN Dosage Based on Renal Function", "renal_adjustment")
        runon = [f for f in fs if f["source_kind"] == "runon_table"]
        self.assertEqual([band_tuple(f) for f in runon],
                         [(60.0, True, None, None), (30.0, False, 59.0, True), (15.0, False, 29.0, True)])
        self.assertTrue(all(f["confidence"] == "low" and "runon_table" in f["low_confidence_reasons"] for f in runon))
        self.assertIn((900.0, 3600.0, "mg"), dose_tuples(runon[0]))
        self.assertNotIn(15.0, [q["value"] for q in runon[2]["doses"]])   # detached row label "15" is not a dose


# ---------------------------------------------------------------- hepatic
class TestHepatic(unittest.TestCase):
    def test_eliquis_child_pugh_a_no_adjustment(self):
        f = one("eliquis", "No dose adjustment is required in patients with mild hepatic impairment (Child-Pugh class A).",
                "hepatic_adjustment")
        self.assertEqual((f["system"], f["child_pugh_classes"], f["severity"]), ("child_pugh", ["A"], ["mild"]))
        self.assertEqual(f["severity_to_child_pugh"], {"mild": "A"})
        self.assertEqual(f["actions"], ["no_adjustment"])

    def test_eliquis_child_pugh_c_not_recommended(self):
        f = one("eliquis", "ELIQUIS is not recommended in patients with severe hepatic impairment (Child-Pugh class C)",
                "hepatic_adjustment")
        self.assertEqual(f["child_pugh_classes"], ["C"])
        self.assertEqual(f["actions"], ["not_recommended"])

    def test_xarelto_two_classes_avoid(self):
        f = one("xarelto", "Avoid the use of XARELTO in patients with moderate (Child-Pugh B) and severe (Child-Pugh C)",
                "hepatic_adjustment")
        self.assertEqual(f["child_pugh_classes"], ["B", "C"])
        self.assertEqual(f["severity_to_child_pugh"], {"moderate": "B", "severe": "C"})
        self.assertIn("avoid", f["actions"])

    def test_nesina_range_mapping(self):
        f = one("nesina", "mild to moderate hepatic impairment (Child-Pugh Grade A and B)", "hepatic_adjustment")
        self.assertEqual(f["severity_to_child_pugh"], {"mild": "A", "moderate": "B"})
        self.assertEqual(f["actions"], ["no_adjustment"])

    def test_tamiflu_descriptive_severity_only(self):
        f = one("tamiflu", "No dosage adjustment is required in patients with mild to moderate hepatic impairment.",
                "hepatic_adjustment")
        self.assertEqual((f["system"], f["severity"], f["child_pugh_classes"]), ("descriptive", ["mild", "moderate"], []))

    def test_metformin_unqualified_hepatic_impairment(self):
        f = one("metformin_brp", "Metformin Hydrochloride is not recommended in patients with hepatic impairment.",
                "hepatic_adjustment")
        self.assertEqual(f["severity"], [])
        self.assertIn("severity_unspecified", f["notes"])
        self.assertEqual(f["confidence"], "high")

    def test_postmarketing_hepatic_failure_is_not_an_adjustment(self):
        fs = facts_in("nesina", "There have been postmarketing reports of fatal and nonfatal hepatic failure")
        self.assertFalse([f for f in fs if f["fact_type"] == "hepatic_adjustment" and f["confidence"] == "high"])


# ---------------------------------------------------------------- max dose
class TestMaxDose(unittest.TestCase):
    def test_ibuprofen_total_daily(self):
        f = one("ibuprofen_aurobindo", "Do not exceed 3200 mg total daily dose.", "max_dose")
        self.assertEqual((f["value"], f["unit"], f["basis"], f["daily_value"]), (3200.0, "mg", "per_day", 3200.0))

    def test_lyrica_per_dose_with_parenthetical_daily(self):
        f = one("lyrica", "The maximum recommended dose of LYRICA is 100 mg three times a day (300 mg/day)", "max_dose")
        self.assertEqual((f["value"], f["basis"], f["frequency_per_day"]), (100.0, "per_dose", 3.0))
        self.assertEqual((f["daily_value"], f["daily_value_source"]), (300.0, "explicit_parenthetical"))
        self.assertEqual(f["population"]["renal_band"]["lo"], 60.0)

    def test_valtrex_gram_per_dose_derived_daily(self):
        f = one("valtrex", "The total dose should not exceed 1 gram 3 times daily.", "max_dose")
        self.assertEqual((f["value"], f["unit"], f["quantity"]["value_mg"]), (1.0, "g", 1000.0))
        self.assertEqual((f["basis"], f["daily_value"], f["daily_value_source"]), ("per_dose", 3.0, "derived_from_frequency"))
        self.assertEqual(f["population"]["group"], "pediatric")

    def test_lovenox_first_two_doses_cap(self):
        f = one("lovenox", "maximum 100 mg for the first two doses only", "max_dose")
        self.assertEqual((f["value"], f["basis"]), (100.0, "per_dose"))
        self.assertIn("first two doses", f["qualifiers"])

    def test_lyrica_table_per_kg_max_and_absolute_cap(self):
        fs = facts_in("lyrica", "Pediatric patients weighing 30 kg or more | 2.5 mg/kg/day | 10 mg/kg/day (not to exceed 600 mg/day)",
                      "max_dose")
        got = sorted((f["value"], f["per_kg"], f["basis"]) for f in fs)
        self.assertEqual(got, [(10.0, True, "per_day"), (600.0, False, "per_day")])

    def test_allopurinol_pediatric_parenthetical_max(self):
        f = one("allopurinol", "(10 mg/kg/day, maximum 800 mg/day)", "max_dose")
        self.assertEqual((f["value"], f["basis"], f["population"]["group"]), (800.0, "per_day", "pediatric"))

    def test_toprol_initial_max_deduplicated(self):
        f = one("toprol_xl", "the maximum initial dose should not exceed 50 mg once daily", "max_dose")
        self.assertIn("initial", f["qualifiers"])
        self.assertEqual((f["value"], f["daily_value"]), (50.0, 50.0))

    def test_negative_time_between_doses(self):
        self.assertEqual(facts_in("neurontin", "The maximum time between doses should not exceed 12 hours.", "max_dose"), [])

    def test_negative_doses_administered_in_studies(self):
        self.assertEqual(facts_in("neurontin", "Dosages up to 2400 mg/day have been administered", "max_dose"), [])

    def test_negative_animal_study(self):
        self.assertEqual(facts_in("keppra", "juvenile rats", "max_dose"), [])

    def test_negative_maximum_effect(self):
        self.assertEqual(facts_in("toprol_xl", "the maximum effect of any given dosage level", "max_dose"), [])

    def test_negative_treatment_duration(self):
        fs = facts_in("valtrex", "Do not exceed 1 day of treatment.", "max_dose")
        self.assertEqual(fs, [])


# ---------------------------------------------------------------- pediatric
class TestPediatric(unittest.TestCase):
    def test_neurontin_mg_per_kg_range_with_age_band(self):
        f = one("neurontin", "patients 5 to 11 years of age is 25 mg/kg/day to 35 mg/kg/day", "pediatric_dose")
        q = f["doses"][0]
        self.assertEqual((q["value"], q["value_hi"], q["unit"], q["per"]), (25.0, 35.0, "mg", ["kg", "day"]))
        a = f["age_bands"][0]
        self.assertEqual((a["lo"], a["hi"], a["hi_unit"], a["hi_inclusive"]), (5.0, 11.0, "years", True))

    def test_keppra_weight_band(self):
        f = one("keppra", "For KEPPRA tablet dosing in pediatric patients weighing 20 to 40 kg", "pediatric_dose")
        w = f["weight_bands"][0]
        self.assertEqual((w["lo"], w["hi"], w["unit"]), (20.0, 40.0, "kg"))
        self.assertEqual(dose_tuples(f)[0], (500.0, None, "mg"))

    def test_xarelto_weight_table_row(self):
        f = one("xarelto", "Oral Suspension Only | 2.6 kg to 2.9 kg | | | 0.8 mg | 2.4 mg", "pediatric_dose")
        self.assertEqual((f["weight_bands"][0]["lo"], f["weight_bands"][0]["hi"]), (2.6, 2.9))
        self.assertEqual([q["value"] for q in f["doses"]], [0.8, 2.4])

    def test_eliquis_unitless_weight_band_from_header(self):
        f = one("eliquis", "| 2.6 to less than 4 | 0.3 mg twice daily", "pediatric_dose")
        w = f["weight_bands"][0]
        self.assertEqual((w["lo"], w["hi"], w["hi_inclusive"], w["unit"]), (2.6, 4.0, False, "kg"))
        self.assertNotIn(0.15, [q["value"] for q in f["doses"] if q.get("column", "").startswith("Dosage Form")])

    def test_synthroid_months_mcg_per_kg_per_day(self):
        f = one("synthroid", "0-3 months | 10-15 mcg/kg/day", "pediatric_dose")
        self.assertEqual((f["age_bands"][0]["hi"], f["age_bands"][0]["hi_unit"]), (3.0, "months"))
        q = f["doses"][0]
        self.assertEqual((q["value"], q["value_hi"], q["unit"], q["per_kg"], q["per_day"]), (10.0, 15.0, "mcg", True, True))

    def test_lanoxin_unit_from_header(self):
        f = one("lanoxin", "5 to 10 years | 20-45", "pediatric_dose")
        q = f["doses"][0]
        self.assertEqual((q["value"], q["value_hi"], q["unit"], q["per"]), (20.0, 45.0, "mcg", ["kg"]))
        self.assertTrue(q.get("unit_from_header"))

    def test_adults_and_adolescents_not_pediatric(self):
        self.assertEqual(facts_in("tamiflu", "in adults and adolescents 13 years and older is 75 mg twice daily",
                                  "pediatric_dose"), [])

    def test_titration_interval_not_age(self):
        fs = facts_in("allopurinol", "in 50 mg/day increments every 2 weeks to 4 weeks", "pediatric_dose")
        self.assertEqual(fs, [])

    def test_product_strength_not_pediatric_dose(self):
        needle = "For children unable to swallow 10, 15, or 20 mg whole tablets"
        self.assertEqual(facts_in("xarelto", needle, "pediatric_dose"), [])
        kinds = {f["quantity"]["kind"] for f in facts_in("xarelto", needle, "dose_quantity")}
        self.assertEqual(kinds, {"strength"})


# ---------------------------------------------------------------- quantities / units
class TestQuantities(unittest.TestCase):
    def test_trailing_zero_flag(self):
        f = one("synthroid", "| 1.0 mcg/kg/day", "dose_quantity")
        self.assertEqual(f["anomaly_flags"], ["trailing_zero"])

    def test_salt_and_base_equivalence(self):
        needle = "contains 556.2 mg of valacyclovir hydrochloride equivalent to 500 mg of the free base"
        fs = {f["quantity"]["text"]: f["quantity"] for f in facts_in("valtrex", needle, "dose_quantity")}
        salt = fs["556.2 mg"]["moiety"]
        self.assertEqual((salt["form"], salt["term"], salt["equivalent_to"]), ("salt", "hydrochloride", "500 mg"))
        self.assertEqual(fs["500 mg"]["moiety"]["form"], "base")

    def test_free_base_equivalent_of_phosphate(self):
        fs = facts_in("tamiflu", "30-mg (30 mg free base equivalent of the phosphate salt)", "dose_quantity")
        base = [f for f in fs if f["quantity"]["text"] == "30 mg"][0]
        self.assertEqual(base["quantity"]["moiety"]["form"], "base")

    def test_renal_units_and_bsa_are_not_doses(self):
        text = section_with("januvia", "greater than or equal to 45 mL/min/1.73 m2")
        qs = F.parse_quantities(text)
        self.assertFalse([q for q in qs if q["unit"] == "mL" and "min" in q["text"]])
        self.assertFalse([q for q in qs if "1.73" in q["text"]])

    def test_concentration_kind(self):
        fs = facts_in("valtrex", "Valacyclovir oral suspension (25 mg/mL or 50 mg/mL)", "dose_quantity")
        self.assertEqual({f["quantity"]["kind"] for f in fs if "/mL" in f["quantity"]["text"]}, {"concentration"})

    def test_seeded_mutation_microgram_symbol(self):
        # SEEDED MUTATION of a real Synthroid sentence ("mcg" -> "µg"), to exercise the µg flag.
        real = "Full replacement dose is 1.6 mcg/kg/day."
        section_with("synthroid", real)
        q = F.parse_quantities(real.replace("mcg", "µg"))[0]
        self.assertEqual((q["unit"], q["value_mg"]), ("mcg", 0.0016))
        self.assertIn("microgram_symbol", q["flags"])

    def test_seeded_mutation_naked_decimal_and_unit_switch(self):
        # SEEDED MUTATIONS of the real Synthroid sentence: ".6 mg" (naked decimal, mg for mcg).
        real = "Full replacement dose is 1.6 mcg/kg/day."
        section_with("synthroid", real)
        q = F.parse_quantities("Full replacement dose is .6 mg/kg/day.")[0]
        self.assertIn("naked_decimal", q["flags"])
        self.assertEqual((q["unit"], q["value_mg"]), ("mg", 0.6))


class TestBandParser(unittest.TestCase):
    def test_parse_band_forms(self):
        # each string is a verbatim cell/phrase from the fixtures
        cases = {
            ("neurontin", "≥ 60"): (60.0, True, None, None),
            ("keppra", "< 30"): (None, None, 30.0, False),
            ("lovenox", "30 to 50 mL/min"): (30.0, True, 50.0, True),
            ("lyrica", "Less than 15"): (None, None, 15.0, False),
            ("allopurinol", "> 20 mL/min to 60 mL/min"): (20.0, False, 60.0, True),
            ("nesina", "≥15 to <30"): (15.0, True, 30.0, False),
            ("nesina", "≥30 and <60 mL/min/1.73 m2"): (30.0, True, 60.0, False),
        }
        for (lab, s), exp in cases.items():
            section_with(lab, s)
            b = F.parse_band(s)
            self.assertEqual((b["lo"], b["lo_inclusive"], b["hi"], b["hi_inclusive"]), exp, s)
        self.assertEqual(F.parse_band("≥30 and <60 mL/min/1.73 m2")["unit"], "mL/min/1.73m2")
        self.assertIsNone(F.parse_band("Every 12 hours"))


if __name__ == "__main__":
    unittest.main()
