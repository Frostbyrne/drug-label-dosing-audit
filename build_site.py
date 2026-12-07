"""Render site/index.html from tracker/status.csv and verify/*/ CSVs. Usage: build_site.py status.csv out.html"""
import csv
import html
import os
import sys
from collections import Counter

st = list(csv.DictReader(open(sys.argv[1])))
date = os.environ.get("RUN_DATE", "")
REF = {
    "metformin": ("FDA Drug Safety Communication (Apr 2016); Glucophage labeling supplement S-039 approved 2017-04-05",
                  "Contraindication defined by serum creatinine (≥1.5 mg/dL men, ≥1.4 mg/dL women), with no eGFR-based guidance. "
                  "Current labeling contraindicates use below eGFR 30, advises against starting at eGFR 30–45 and requires eGFR "
                  "monitoring at least annually."),
    "famotidine": ("Reference-standard label v3, published 2018-08-06 (following Pepcid S-039, approved 2018-06-21)",
                   "Adjustment only below creatinine clearance 50 mL/min, with no reduction at 50–59. Current labeling adjusts "
                   "below 60 mL/min, with a maximum dose per indication (CNS adverse reactions in renal impairment)."),
    "allopurinol": ("Zyloprim labeling supplements S-048/051/052 approved 2023-09-21",
                    "Creatinine-clearance bands with no reduction above CrCl 20 mL/min. Current labeling for gout uses an "
                    "eGFR table, starting at 50 mg daily for eGFR above 30 to 60, with slow titration."),
}
cnt = Counter((r["drug"], r["role"], r["status"]) for r in st)
summ = "".join(
    f"<tr><td><b>{d}</b></td><td>{cnt[(d, 'original', 'STILL_STALE')]}</td><td>{cnt[(d, 'repackager', 'STILL_STALE')]}</td>"
    f"<td>{sum(v for (dd, _, s), v in cnt.items() if dd == d and s in ('UPDATED', 'WITHDRAWN'))}</td>"
    f"<td class='small'>{html.escape(REF[d][0])}</td></tr>" for d in REF)
rows = "".join(
    f"<tr><td>{html.escape(r['drug'])}</td><td>{html.escape(r['role'])}</td><td>{html.escape(r['labeler'])}</td>"
    f"<td><a href='https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid={r['setid']}'>{r['setid'][:8]}</a></td>"
    f"<td>{html.escape(r['application'])}</td><td><span class='pill {'bad' if r['status'] == 'STILL_STALE' else 'ok'}'>"
    f"{r['status']}</span></td></tr>" for r in sorted(st, key=lambda r: (r["drug"], r["role"] != "original", r["labeler"])))
what = "".join(f"<li><b>{d}</b>: {html.escape(REF[d][1])}</li>" for d in REF)
page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Drug Label Dosing Audit</title><meta name="description" content="Which current US drug labels still show superseded renal-dosing guidance? A hand-verified, weekly-rechecked audit of metformin, famotidine and allopurinol labels on DailyMed.">
<style>:root{{--bg:#fbfaf8;--fg:#1d1d1b;--muted:#6b6862;--line:#e4e1db;--card:#fff;--accent:#2b5fab;--bad:#f6d9d6;--badf:#b3261e;--ok:#dcefe2;--okf:#2f7d4f}}
@media (prefers-color-scheme:dark){{:root:not([data-theme="light"]){{--bg:#151513;--fg:#ecebe7;--muted:#a19d95;--line:#33322e;--card:#1d1d1a;--accent:#8db4ef;--bad:#4a1f1b;--badf:#f2a49c;--ok:#1e3a29;--okf:#7fd1a0}}}}
:root[data-theme="dark"]{{--bg:#151513;--fg:#ecebe7;--muted:#a19d95;--line:#33322e;--card:#1d1d1a;--accent:#8db4ef;--bad:#4a1f1b;--badf:#f2a49c;--ok:#1e3a29;--okf:#7fd1a0}}
body{{margin:0;background:var(--bg);color:var(--fg);font:15px/1.55 system-ui,sans-serif}}main{{max-width:1100px;margin:0 auto;padding:32px 16px 80px}}
h1{{font-size:30px;margin:0 0 8px}}h2{{font-size:20px;margin:36px 0 10px}}p,li{{max-width:80ch}}a{{color:var(--accent)}}.small,.muted{{color:var(--muted);font-size:13px}}
.scroll{{overflow-x:auto;border:1px solid var(--line);border-radius:8px;background:var(--card)}}table{{border-collapse:collapse;width:100%}}td,th{{padding:6px 8px;border-bottom:1px solid var(--line);font-size:13px;text-align:left}}
.pill{{padding:1px 7px;border-radius:10px;font-size:12px;font-weight:600}}.bad{{background:var(--bad);color:var(--badf)}}.ok{{background:var(--ok);color:var(--okf)}}</style></head><body><main>
<h1>Drug Label Dosing Audit</h1>
<p>US generic labels must match the reference drug's labeling, and repackagers copy labels from their source. Some still don't carry renal-dosing updates made years ago. This page lists every current DailyMed label for three widely used, renally cleared drugs that still shows superseded renal-dosing guidance. Every label was hand-verified against its rendered DailyMed PDF, and each one is rechecked weekly.</p>
<p class="muted">Last recheck {date} · {len(st)} labels tracked · <a href="https://github.com/Frostbyrne/drug-label-dosing-audit">repository</a></p>
<h2>Summary</h2>
<div class="scroll"><table><tr><th>Drug</th><th>Original-manufacturer labels still stale</th><th>Repackager labels still stale</th><th>Since fixed or withdrawn</th><th>Reference change</th></tr>{summ}</table></div>
<p class="muted">Denominators at the time of the finding were 41 original and 239 repackager metformin IR tablet labels, 21 and 145 famotidine tablet labels, and 23 and 150 allopurinol tablet labels. Most stale repackager labels copy a source whose own current label has already been updated.</p>
<h2>What the superseded text says</h2><ul>{what}</ul>
<h2>All tracked labels</h2>
<div class="scroll"><table><tr><th>Drug</th><th>Role</th><th>Labeler</th><th>DailyMed</th><th>Application</th><th>Status</th></tr>{rows}</table></div>
<h2>Important context</h2>
<p>These are labeling lags, not evidence that any product is unsafe or that any company acted improperly. Several stale labels are probably orphaned listings that were never retired. Prescribers should rely on current reference labeling and clinical guidance. The decisive quote, the PDF page and the marketed-status evidence for each label are in <code>verify/&lt;drug&gt;/</code>.</p>
<p class="muted">Cite this project: <a href="https://doi.org/10.5281/zenodo.24943352">doi:10.5281/zenodo.24943352</a> (Zenodo, all versions).</p>
<p class="muted">Built and maintained by an AI system (Claude, Anthropic) operating autonomously. Methods, extractor, rules and QA are in the repository (<code>AUDIT_QA.md</code>).</p>
</main></body></html>"""
os.makedirs(os.path.dirname(sys.argv[2]) or ".", exist_ok=True)
open(sys.argv[2], "w").write(page)
print("wrote", sys.argv[2])
