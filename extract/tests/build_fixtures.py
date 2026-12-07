"""Rebuild tests/fixtures/spl_sections.json from live DailyMed / openFDA.

Run:  python3 -I extract/tests/build_fixtures.py
Network-polite: sequential requests with >= 0.4 s spacing (DailyMed limit we
observe: <= 5 req/s).  Nothing is written except the fixture JSON; SPL XML is
held in memory only.  The fixture records setid, SPL version, effective time
and DailyMed published_date for every label so each test sentence is citable:
https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=<setid>

NOTE: labels change.  The tests are written against the versions recorded in
the committed fixture; rebuilding may pull newer versions and some tests may
then need their quoted sentences updated.
"""
import json
import os
import sys
import time

import requests

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from spl_text import dosing_sections  # noqa: E402

DM = "https://dailymed.nlm.nih.gov/dailymed/services/v2"
LABELS = {
    # key: (setid, why it is in the fixture)
    "neurontin": ("97935fd9-1d4a-43b6-a5d9-de994591187b", "RLD NDA020235; CrCl table, hemodialysis, pediatric mg/kg"),
    "keppra": ("3ca9df05-a506-4ec8-a4fe-320f1219ab21", "RLD NDA021035; CrCl mL/min/1.73m2 table, pediatric mg/kg"),
    "xarelto": ("10db92f9-2300-4a80-836b-673e1ae91610", "RLD NDA022406; CrCl, Child-Pugh, pediatric weight bands"),
    "januvia": ("f85a48d0-0407-4c50-b0fa-7673a160bf01", "RLD NDA021995; eGFR mL/min/1.73m2 bands, dialysis"),
    "valtrex": ("f8e0d8f8-cb73-4206-a484-88f5c4fbd719", "RLD NDA020487; CrCl table, pediatric mg/kg, salt name"),
    "lanoxin": ("d91e3646-4c63-4512-ab22-db39c085c4dc", "RLD NDA020405; mcg and mcg/kg dosing"),
    "tamiflu": ("ee3c9555-60f2-4f82-a760-11983c86e97b", "RLD NDA021087; CrCl bands, pediatric weight bands, ESRD/dialysis"),
    "lyrica": ("60185c88-ecfd-46f9-adb9-b97c6b00a553", "RLD NDA021446; CrCl table, max dose"),
    "lovenox": ("5017a927-2a24-4f27-89f9-27c805bf7d59", "RLD NDA020164; mg/kg, CrCl <30"),
    "synthroid": ("1e11ad30-1041-4520-10b0-8f9d30d30fcc", "RLD NDA021402; mcg/kg/day pediatric age bands"),
    "eliquis": ("e9481622-7cc6-418a-acb6-c5450daae9b0", "RLD NDA202155; hepatic Child-Pugh, ESRD dialysis"),
    "toprol_xl": ("496ddfaa-7c9c-4888-b747-a210249b367a", "RLD NDA019962; succinate vs tartrate equivalence"),
    "allopurinol": ("30ad5ba2-1cef-4933-b104-0597f6a2aaa2", "NDA016084 (old non-PLR format); CrCl prose, max 800 mg"),
    "metformin_brp": ("88af3365-1145-45a1-ab0f-1c794f0c13db", "generic (repackager) metformin IR; eGFR prose, max 2550 mg"),
    "ibuprofen_aurobindo": ("00872852-680a-41b3-901b-b991b12a176d", "ANDA213794 Rx ibuprofen; 'Do not exceed 3200 mg total daily dose'"),
    "nesina": ("a3768c7e-aa4c-44d3-bc53-43bb7346c0b0", "RLD NDA022271; CrCl/eGFR bands, ESRD"),
}
# openFDA flattened (run-on) text, to test parsing of tables flattened by openFDA.
OPENFDA = {
    "neurontin_pfizer_openfda": "ee9ad9ed-6d9f-4ee1-9d7f-cfad438df388",
}


def main():
    s = requests.Session()
    s.headers["User-Agent"] = "label-audit-fixture-builder/0.1"
    out = {"_about": __doc__.strip().splitlines()[0], "labels": {}}
    for key, (setid, why) in LABELS.items():
        meta_r = s.get(f"{DM}/spls.json", params={"setid": setid}, timeout=60)
        meta_r.raise_for_status()
        d = meta_r.json()["data"][0]
        time.sleep(0.4)
        x = s.get(f"{DM}/spls/{setid}.xml", timeout=120)
        x.raise_for_status()
        time.sleep(0.4)
        meta, secs = dosing_sections(x.content)
        assert meta["setid"] == setid, (meta, setid)
        out["labels"][key] = {
            "source": "dailymed_spl_xml",
            "setid": setid,
            "version": meta["version"],
            "effective_time": meta["effective_time"],
            "published_date": d.get("published_date"),
            "dailymed_title": d.get("title"),
            "why": why,
            "url": f"https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid={setid}",
            "sections": secs,
        }
        print(key, meta["version"], len(secs), sum(len(z["text"]) for z in secs), file=sys.stderr)
    for key, setid in OPENFDA.items():
        r = s.get("https://api.fda.gov/drug/label.json",
                  params={"search": f'set_id:"{setid}"', "limit": 1}, timeout=60)
        r.raise_for_status()
        rec = r.json()["results"][0]
        secs = []
        for fld in ("dosage_and_administration", "use_in_specific_populations", "pediatric_use"):
            for txt in rec.get(fld, []):
                secs.append({"code": None, "section": fld, "title": fld, "parent_title": "", "text": txt})
        out["labels"][key] = {
            "source": "openfda_drug_label",
            "setid": setid,
            "version": int(rec.get("version")),
            "effective_time": rec.get("effective_time"),
            "published_date": None,
            "why": "openFDA run-on flattening of RLD renal table (no row delimiters)",
            "url": f"https://api.fda.gov/drug/label.json?search=set_id:%22{setid}%22",
            "sections": secs,
        }
        time.sleep(0.5)
    path = os.path.join(HERE, "fixtures", "spl_sections.json")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1)
    print("wrote", path, os.path.getsize(path), file=sys.stderr)


if __name__ == "__main__":
    main()
