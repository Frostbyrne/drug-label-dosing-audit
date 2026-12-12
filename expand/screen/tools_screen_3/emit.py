import csv,os,json,sys
CSV='/home/frost/label-audit/expand/screen/ranks_101_150.csv'
NOTES='/home/frost/label-audit/expand/screen/ranks_101_150_NOTES.md'
COLS=['rank','drug','eligible','exclusion_reason','rld_appl','rld_setid','rs_appl','change_id','change_date','change_type','change_source_url','change_summary','current_regex','superseded_regex','marker_validation','n_current_spls_estimate','notes']
CNT=json.load(open('/home/frost/ls3tools/counts.json'))
def row(**k):
    new=not os.path.exists(CSV)
    k.setdefault('n_current_spls_estimate', f"{CNT[str(k['rank'])][1]} (DailyMed drug_name={CNT[str(k['rank'])][0]}; all forms/OTC/combos incl.)")
    with open(CSV,'a',newline='') as f:
        w=csv.DictWriter(f,fieldnames=COLS)
        if new: w.writeheader()
        w.writerow({c:k.get(c,'') for c in COLS})
def note(md):
    new=not os.path.exists(NOTES)
    with open(NOTES,'a') as f:
        if new: f.write('# Screening notes, ranks 101-150 (screen_3)\n\nScreened 2026-12-10/12. Sources: openFDA drugsfda (ANDA/RLD/RS), FDA SrLC database (searched by drug, detail pages parsed incl. underlined additions), Drugs@FDA label PDFs (pdftotext) and DailyMed history.json + getFile archived zips. Regexes are applied case-insensitively to whitespace-normalised text. Counts are the DailyMed `spls.json?drug_name=` total (upper bound: includes all forms, OTC, combinations).\n\n')
        f.write(md.rstrip()+'\n\n')
