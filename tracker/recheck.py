"""Weekly recheck of labels found to carry superseded renal-dosing guidance.

Usage: recheck.py tracker/tracked.csv out.csv
For each tracked setid, fetch the current SPL from DailyMed and classify:
  STILL_STALE  superseded text present and current text absent
  UPDATED      current text present and superseded text absent
  MIXED        both present
  WITHDRAWN    DailyMed no longer serves the setid
  UNKNOWN      neither marker found (manual check needed)
Markers are deliberately narrow; see verify/<drug>/FINDING.md for the hand-verified decisive quotes.
"""
import csv
import re
import sys
import time
import xml.etree.ElementTree as ET

import requests

STALE = {
    "metformin": re.compile(r"serum creatinine levels?\s*(?:≥|>=|>|&gt;=)\s*1\.5", re.I),
    "famotidine": re.compile(r"creatinine clearance\s*(?:<|&lt;|less than)\s*50\s*mL/min", re.I),
    "allopurinol": re.compile(r"creatinine clearance of 10 to 20 mL/min", re.I),
}
CURRENT = {
    "metformin": re.compile(r"\beGFR\b"),
    "famotidine": re.compile(r"(?:less than|<|&lt;)\s*60\s*mL/min", re.I),
    "allopurinol": re.compile(r"\beGFR\b"),
}
API = "https://dailymed.nlm.nih.gov/dailymed/services/v2/spls/{}.xml"

rows = list(csv.DictReader(open(sys.argv[1])))
s = requests.Session()
s.headers["User-Agent"] = "label-dosing-audit/1.0 (research; weekly recheck)"
out = []
for r in rows:
    time.sleep(0.6)  # <= 2 requests/s
    try:
        resp = s.get(API.format(r["setid"]), timeout=60)
    except requests.RequestException as e:
        out.append({**r, "status": "UNKNOWN", "current_version": "", "note": str(e)[:100]})
        continue
    if resp.status_code == 404 or len(resp.content) < 200:
        out.append({**r, "status": "WITHDRAWN", "current_version": "", "note": f"HTTP {resp.status_code}"})
        continue
    try:
        root = ET.fromstring(resp.content)
        text = " ".join(t for t in root.itertext())
        ver = root.find("{urn:hl7-org:v3}versionNumber")
        ver = ver.get("value") if ver is not None else ""
    except ET.ParseError:
        text, ver = resp.text, ""
    text = re.sub(r"\s+", " ", text)
    st, cu = bool(STALE[r["drug"]].search(text)), bool(CURRENT[r["drug"]].search(text))
    status = "MIXED" if st and cu else "STILL_STALE" if st else "UPDATED" if cu else "UNKNOWN"
    out.append({**r, "status": status, "current_version": ver, "note": ""})
w = csv.DictWriter(open(sys.argv[2], "w", newline=""), fieldnames=list(out[0].keys()))
w.writeheader()
w.writerows(out)
from collections import Counter
print(Counter((o["drug"], o["role"], o["status"]) for o in out))
