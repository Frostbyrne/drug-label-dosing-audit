"""Unit tests for labeltext.py (ingest text -> facts.py convention), adapter.py (facts.py schema ->
rules.py schema) and audit.compare (pairing + guards).

All label text below is copied verbatim from the 2026-12-07 ingest (/tmp/label-run/labels.jsonl.gz);
setid prefixes are given for each snippet.  No network, no data files needed.

Run:  nice -n 19 python3 -m unittest discover -s tests -v      (from the label-audit directory)
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for p in (ROOT, os.path.join(ROOT, "extract"), os.path.join(ROOT, "rules")):
    sys.path.insert(0, p)

import facts as X            # noqa: E402
import adapter as A          # noqa: E402
import labeltext as LT       # noqa: E402
import audit                 # noqa: E402

TYPES = [t for t in X.ALL_TYPES if t != "dose_quantity"]

# Neurontin (97935fd9, v49) section 2.5 as stored by ingest/fetch.py
NEURONTIN_25 = """Dosage adjustment in patients 12 years of age and older with renal impairment or undergoing hemodialysis is recommended, as follows (see dosing recommendations above for effective doses in each indication):

[TABLE]
Caption: TABLE 1. NEURONTIN Dosage Based on Renal Function
Renal Function Creatinine Clearance (mL/min) | Total Daily Dose Range (mg/day) | Dose Regimen (mg) | | | | |
≥ 60 | 900 to 3600 | 300 TID | 400 TID | 600 TID | 800 TID | 1200 TID |
>30 to 59 | 400 to 1400 | 200 BID | 300 BID | 400 BID | 500 BID | 700 BID |
>15 to 29 | 200 to 700 | 200 QD | 300 QD | 400 QD | 500 QD | 700 QD |
15 [footnote: For patients with creatinine clearance <15 mL/min, reduce daily dose in proportion to creatinine clearance (e.g., patients with a creatinine clearance of 7.5 mL/min should receive one-half the daily dose that patients with a creatinine clearance of 15 mL/min receive).] | 100 to 300 | 100 QD | 125 QD | 150 QD | 200 QD | 300 QD |
| | | | | | |
Hemodialysis | | 125 | 150 | 200 | 250 | | 350
Footer: TID = Three times a day; BID = Two times a day; QD = Single daily dose
[/TABLE]

Creatinine clearance (CLCr) is difficult to measure in outpatients. In patients with stable renal function, creatinine clearance can be reasonably well estimated using the equation of Cockcroft and Gault:
[image]
The use of NEURONTIN in patients less than 12 years of age with compromised renal function has not been studied."""


def rec(setid, sections, fmt="PLR"):
    """Minimal ingest-style record: sections = [(kind, title, text, parent_index_or_None)]."""
    return {"setid": setid, "format": fmt, "content_sha1": setid,
            "sections": [{"kind": k, "tags": [], "code": "", "title": t, "depth": 0 if p is None else 1,
                          "parent": p, "text": x} for k, t, x, p in sections]}


def adapted(text, section="dosage_and_administration"):
    fs = X.extract_facts(LT.convert_text(text), section=section, types=TYPES)
    return A.adapt(fs), fs


class TestLabelText(unittest.TestCase):
    def test_table_block_conversion(self):
        t = LT.convert_text(NEURONTIN_25)
        self.assertNotIn("[TABLE]", t)
        self.assertIn("\nTABLE 1. NEURONTIN Dosage Based on Renal Function\n", t)   # caption line before the rows
        self.assertEqual(LT._convert_table(["Caption: Dosage in Renal Impairment", "a | b"])[0],
                         "Table 0: Dosage in Renal Impairment")                # made recognisable as a caption
        self.assertIn("\n15* | 100 to 300 | 100 QD", t)                   # inline footnote -> "*"
        self.assertIn("\n* For patients with creatinine clearance <15 mL/min", t)  # ... and a note line
        self.assertNotIn("| | | |", t)                                       # spacer rows dropped

    def test_superscripts_and_dashes(self):
        # metformin ACI (e18b60f9): superscript glued to the next word
        self.assertEqual(LT.norm_inline("eGFR between 30– 45 mL/minute/1.73 m^2is not recommended."),
                         "eGFR between 30– 45 mL/minute/1.73 m2 is not recommended.")
        # levetiracetam Cranbury (b1e988f7): box-drawing dash inside a band
        self.assertEqual(LT.norm_inline("Mild | 50 ─ 80 | 500 to 1,000 | Every 12 hours"),
                         "Mild | 50 – 80 | 500 to 1,000 | Every 12 hours")
        self.assertEqual(LT.norm_inline("^1Following dialysis, a 250 to 500 mg supplemental dose is recommended."),
                         "* Following dialysis, a 250 to 500 mg supplemental dose is recommended.")
        self.assertEqual(LT.norm_inline("x10^9/L"), "x10^9/L")               # true exponents kept

    def test_bullets_and_broken_sentences(self):
        # colchicine Dr.Reddy's (2cd5298e): list markers on their own lines made items look like headings
        t = LT.convert_text("FMF\n-\n•\nChildren 4 to 6 years: 0.3 mg to 1.8 mg daily")
        self.assertIn("- Children 4 to 6 years: 0.3 mg to 1.8 mg daily", t)
        a, _ = adapted("FMF\nThe following daily doses may be given:\n-\n•\nChildren 4 to 6 years: 0.3 mg to 1.8 mg daily")
        self.assertTrue(any(x["kind"] == "pediatric" for x in a))
        # metformin Ascend (8c7835fa): sentence broken across lines
        t = LT.convert_text("• Initiation of metformin hydrochloride tablets in patients with an eGFR between 30 to 45 mL/minute/1.73 m2 is not\nrecommended.")
        self.assertIn("is not recommended.", t)
        # oseltamivir Shandong (61b673d9): no space after the period
        self.assertIn("(2.4)]. Oseltamivir", LT.convert_text("treatment [see Dosage and Administration (2.4)].Oseltamivir phosphate"))

    def test_label_sections_groups_children(self):
        r = rec("x", [("dosage_and_administration", "2 DOSAGE AND ADMINISTRATION", "", None),
                      ("dosage_and_administration", "2.5 Dosage Adjustment in Patients with Renal Impairment", NEURONTIN_25, 0),
                      ("dosage_forms_and_strengths", "3 DOSAGE FORMS AND STRENGTHS", "Capsules 100 mg", None)])
        secs = LT.label_sections(r)
        self.assertEqual(len(secs), 1)                                       # DF&S skipped
        self.assertTrue(secs[0]["text"].startswith("2 DOSAGE AND ADMINISTRATION\n2.5 Dosage Adjustment"))


class TestAdapter(unittest.TestCase):
    def test_neurontin_renal_table(self):
        a, _ = adapted(NEURONTIN_25)
        renal = {(f["condition"]["renal"]["lo"], f["condition"]["renal"]["hi"]): f for f in a if f["kind"] == "renal"}
        f = renal[(30.0, 59.0)]
        self.assertEqual(f["condition"]["renal"]["metric"], "CLcr")
        self.assertFalse(f["condition"]["renal"]["lo_incl"])                 # '>30'
        self.assertTrue(f["condition"]["renal"]["hi_incl"])
        self.assertEqual((f["amount"], f["unit"], f["basis"], f["action"]), (1400.0, "mg", "per_day", "reduce_to"))
        self.assertEqual(renal[(60.0, None)]["action"], "no_adjust")         # normal-function row
        self.assertEqual(renal[(None, 15.0)]["action"], "reduce_to")         # from the footnote
        self.assertTrue(A.is_firm(f))

    def test_metformin_egfr_contraindication_and_max(self):
        # metformin Granules RS (8cd5555c)
        a, _ = adapted("- Metformin hydrochloride tablets are contraindicated in patients with an estimated glomerular "
                       "filtration rate (eGFR) below 30 mL/minute/1.73 m2.\n"
                       "- Increase the dose in increments of 500 mg weekly or 850 mg every 2 weeks on the basis of glycemic "
                       "control and tolerability, up to a maximum dose of 2,550 mg per day, given in divided doses.")
        r = next(f for f in a if f["kind"] == "renal")
        self.assertEqual(r["condition"]["renal"]["metric"], "eGFR_indexed")
        self.assertEqual((r["condition"]["renal"]["lo"], r["condition"]["renal"]["hi"]), (None, 30.0))
        self.assertEqual(r["action"], "contraindicated")
        m = next(f for f in a if f["kind"] == "max_daily")
        self.assertEqual((m["amount"], m["unit"], m["basis"], m["population"]), (2550.0, "mg", "per_day", "adult"))

    def test_unparsed_row_frequency(self):
        # levetiracetam Hetero (b9acd365): 'Every 12 h' is not in the extractor's frequency grammar
        a, _ = adapted("Table 1: Dosing Adjustment Regimen for Adult Patients with Renal Impairment\n"
                       "Group | Creatinine Clearance (mL/min/1.73m2) | Dosage (mg) | Frequency\n"
                       "Normal | > 80 | 500 to 1,500 | Every 12 h\nModerate | 30 to 50 | 250 to 750 | Every 12 h")
        f = next(f for f in a if f["kind"] == "renal" and f["condition"]["renal"]["lo"] == 30.0)
        self.assertEqual((f["basis"], f["n_per_day"], f["amount"]), ("per_dose", 2.0, 750.0))

    def test_duration_column_is_not_a_renal_band(self):
        # levofloxacin Aurobindo RS (529ac72c): 'Duration (days) | 7 to 14' under a caption naming CrCl >= 50
        txt = ("Table 1: Dosage of Levofloxacin Tablets in Adult Patients with Creatinine Clearance greater than or equal to 50 mL/minute)\n"
               "Type of Infection* | Dosed Every 24 hours | Duration (days)*\n"
               "Nosocomial Pneumonia | 750 mg | 7 to 14")
        fs = X.extract_facts(LT.convert_text(txt), types=TYPES)
        out, dropped = A.adapt_with_log(fs)
        self.assertFalse(any(f["kind"] == "renal" and f["condition"]["renal"]["lo"] == 7.0 for f in out))

    def test_hepatic_adr_and_periprocedural_are_not_restrictions(self):
        a, _ = adapted("AUGMENTIN is contraindicated in patients with a previous history of cholestatic jaundice/hepatic "
                       "dysfunction associated with AUGMENTIN.", section="contraindications")
        self.assertFalse(any(f["kind"] == "hepatic" for f in a))
        # Pradaxa (ba74e3cd): stopping before surgery is not a renal contraindication
        a, _ = adapted("For pediatric patients, discontinue PRADAXA Capsules 24 hours before an elective surgery "
                       "(eGFR > 80 mL/min/1.73 m2) or 2 days before an elective surgery (eGFR 50-80 mL/min/1.73 m2).")
        self.assertFalse(any(f.get("action") in A.STRONG for f in a))
        self.assertTrue(all(f["population"] == "pediatric" for f in a if f["kind"] == "renal"))

    def test_hepatic_child_pugh_one_fact_per_class(self):
        a, _ = adapted("Avoid use of ELIQUIS in patients with severe hepatic impairment (Child-Pugh class C).")
        cls = {f["condition"]["hepatic"]["class"]: f for f in a if f["kind"] == "hepatic"}
        self.assertIn("C", cls)
        self.assertEqual(cls["C"]["action"], "avoid")
        self.assertEqual(cls["C"]["condition"]["hepatic"]["system"], "ChildPugh")

    def test_pediatric_per_kg(self):
        a, _ = adapted("The recommended maintenance dose of NEURONTIN in patients 3 to 4 years of age is 40 mg/kg/day, "
                       "given in three divided doses.")
        p = next(f for f in a if f["kind"] == "pediatric")
        self.assertEqual((p["amount"], p["basis"], p["population"]), (40.0, "per_kg_day", "pediatric"))
        self.assertEqual(p["condition"]["age"], {"lo": 3.0, "hi": 4.0, "unit": "y"})

    def test_dialysis_fact_is_not_an_indication(self):
        a, _ = adapted("Patients on hemodialysis should receive maintenance doses based on estimates of creatinine clearance "
                       "and a supplemental post-hemodialysis dose administered after each 4 hours of hemodialysis.")
        d = [f for f in a if f.get("_dialysis")]
        self.assertTrue(d and d[0]["_supplemental"])
        self.assertEqual(d[0]["indication"], "*")

    def test_indication_normalisation(self):
        self.assertEqual(A.norm_indication("2.3 Dosage for Postherpetic Neuralgia"), "neuralgia postherpetic")
        self.assertEqual(A.norm_indication("2 DOSAGE AND ADMINISTRATION"), "*")
        self.assertEqual(A.norm_indication("≥ 60"), "*")
        self.assertEqual(A.norm_indication("15* "), "*")
        self.assertEqual(A.row_indication("Moderate"), "*")
        self.assertEqual(A.row_indication("Prophylaxis of DVT and PE Following Hip Replacement Surgery"),
                         "dvt following hip prophylaxis replacement surgery")


class TestCompare(unittest.TestCase):
    def ext(self, setid, d_and_a, fmt="PLR"):
        return audit.Extracted(rec(setid, [("dosage_and_administration", "2 DOSAGE AND ADMINISTRATION", "", None),
                                           ("dosage_and_administration", "2.5 Dosage Adjustment in Patients with Renal Impairment", d_and_a, 0)],
                                   fmt), set())

    def test_identical_text_no_findings(self):
        c = self.ext("c", NEURONTIN_25)
        self.assertEqual([f for f in audit.compare(self.ext("g", NEURONTIN_25), c, "GABAPENTIN")
                          if not f["diff"]["dtype"].startswith("EXPR")], [])

    def test_seeded_2x_renal_dose_is_found(self):
        c = self.ext("c", NEURONTIN_25)
        g = self.ext("g", NEURONTIN_25.replace(">30 to 59 | 400 to 1400", ">30 to 59 | 400 to 2800"))
        fs = audit.compare(g, c, "GABAPENTIN")
        self.assertEqual([(f["diff"]["dtype"], f["diff"]["direction"], round(f["diff"]["ratio"], 2)) for f in fs],
                         [("D4c", "permissive", 2.0)])
        self.assertIsNone(fs[0]["guard"])

    def test_deleted_band_found_but_image_table_guarded(self):
        c = self.ext("c", NEURONTIN_25)
        g = self.ext("g", NEURONTIN_25.replace(">15 to 29 | 200 to 700 | 200 QD | 300 QD | 400 QD | 500 QD | 700 QD |\n", ""))
        fs = audit.compare(g, c, "GABAPENTIN")
        self.assertTrue(any(f["diff"]["dtype"] == "D4a" and not (f["guard"] and f["guard"][0]) for f in fs))
        # Cipla (9e4eca9c): the same table rendered as an image -> absence not verifiable
        img = NEURONTIN_25[:NEURONTIN_25.index("[TABLE]")] + "[image]\n" + NEURONTIN_25[NEURONTIN_25.index("[/TABLE]") + 9:]
        fs = audit.compare(self.ext("g2", img), c, "GABAPENTIN")
        absent = [f for f in fs if f["gen_fact"] is None]
        self.assertTrue(absent)
        self.assertTrue(all(f["guard"] and f["guard"][0] == "NEEDS_REVIEW" for f in absent))

    def test_band_written_but_not_extracted_is_guarded(self):
        c = self.ext("c", "Metformin hydrochloride tablets are contraindicated in patients with an eGFR below 30 mL/minute/1.73 m2.")
        # the band is written, but in a sentence the extractor does not turn into a band fact
        g = self.ext("g", "Renal function: eGFR below 30 mL/minute/1.73 m2 (see Contraindications).")
        fs = audit.compare(g, c, "METFORMIN HYDROCHLORIDE")
        self.assertTrue(fs and all(f["guard"] and f["guard"][0] == "NEEDS_REVIEW" for f in fs if f["gen_fact"] is None))


if __name__ == "__main__":
    unittest.main()
