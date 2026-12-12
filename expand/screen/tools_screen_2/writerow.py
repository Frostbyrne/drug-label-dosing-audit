import csv, sys, os, json
P="/home/frost/label-audit/expand/screen/ranks_051_100.csv"
COLS="rank,drug,eligible,exclusion_reason,rld_appl,rld_setid,rs_appl,change_id,change_date,change_type,change_source_url,change_summary,current_regex,superseded_regex,marker_validation,n_current_spls_estimate,notes".split(',')
def add(rows):
    new=not os.path.exists(P)
    with open(P,'a',newline='') as f:
        w=csv.DictWriter(f,fieldnames=COLS)
        if new: w.writeheader()
        for r in rows: w.writerow({k:r.get(k,'') for k in COLS})
if __name__=="__main__":
    add(json.load(sys.stdin))
