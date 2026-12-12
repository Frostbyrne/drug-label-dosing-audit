import csv, os
F='/home/frost/label-audit/expand/screen/ranks_001_050.csv'
N='/home/frost/label-audit/expand/screen/ranks_001_050_NOTES.md'
COLS='rank,drug,eligible,exclusion_reason,rld_appl,rld_setid,rs_appl,change_id,change_date,change_type,tier,tier_reason,change_source_url,change_summary,current_regex,superseded_regex,marker_validation,n_current_spls_estimate,notes'.split(',')
def row(**k):
    new=not os.path.exists(F)
    rows=[] if new else list(csv.DictReader(open(F)))
    key=(str(k['rank']),k.get('change_id',''))
    rows=[r for r in rows if (r['rank'],r['change_id'])!=key]
    rows.append({c:str(k.get(c,'')) for c in COLS})
    rows.sort(key=lambda r:(int(r['rank']),r['change_id']))
    w=csv.DictWriter(open(F,'w',newline=''),fieldnames=COLS); w.writeheader(); w.writerows(rows)
def note(text):
    new=not os.path.exists(N)
    with open(N,'a') as f:
        if new: f.write('# Screening notes: ranks 1–50 (screen_1)\n\nScreened 2026-12-10/12 under expand/PROTOCOL.md. Sources: FDA SrLC database (accessed directly, 2016+ entries), Drugs@FDA label PDFs/approval letters via openFDA drugsfda application_docs, DailyMed history.json + archived version zips. Regexes are Python `re`, applied case-insensitive to whitespace-normalized text (HTML entities unescaped). Nothing committed, nothing sent.\n\n')
        f.write(text.rstrip()+'\n\n')
