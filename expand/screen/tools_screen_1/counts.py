import sys,csv,json; sys.path.insert(0,'/tmp/screen1'); import h
names={'Dextroamphetamine; Dextroamphetamine Saccharate; Amphetamine; Amphetamine Aspartate':'dextroamphetamine saccharate','Acetaminophen; Hydrocodone':'hydrocodone bitartrate and acetaminophen'}
rows=list(csv.DictReader(open('/home/frost/label-audit/expand/universe_top300_2024.csv')))[:50]
out={}
for r in rows:
    q=names.get(r['drug'],r['drug'].lower())
    j=h.spls(drug_name=q)
    tot=j['metadata']['total_elements'] if j else None
    # count titles that are single ingredient-ish (first page only sample)
    out[r['drug']]=tot; print(r['rank'],r['drug'],tot); sys.stdout.flush()
json.dump(out,open('counts.json','w'))
