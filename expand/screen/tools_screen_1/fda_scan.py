import sys, csv, json, re
sys.path.insert(0,'/tmp/screen1'); import h
rows=list(csv.DictReader(open('/home/frost/label-audit/expand/universe_top300_2024.csv')))[:50]
Q={'Dextroamphetamine; Dextroamphetamine Saccharate; Amphetamine; Amphetamine Aspartate':'"DEXTROAMPHETAMINE SACCHARATE"',
   'Acetaminophen; Hydrocodone':'"HYDROCODONE BITARTRATE"+AND+"ACETAMINOPHEN"','Potassium Chloride':'"POTASSIUM CHLORIDE"','Insulin Glargine':'"INSULIN GLARGINE"'}
out={}
for r in rows:
    d=r['drug']; q=Q.get(d,'"%s"'%d.upper())
    res=[]; skip=0
    while True:
        j=h.jget(f'https://api.fda.gov/drug/drugsfda.json?search=openfda.generic_name:{q}+products.active_ingredients.name:{q}&limit=100&skip={skip}') or h.jget(f'https://api.fda.gov/drug/drugsfda.json?search=products.active_ingredients.name:{q}&limit=100&skip={skip}')
        if not j: break
        res+=j['results']; 
        if len(res)>=j['meta']['results']['total'] or skip>800: break
        skip+=100
    s={'n_appl':len(res),'anda':0,'rld':[],'rs':[]}
    for a in res:
        an=a['application_number']
        ings=set()
        for p in a.get('products',[]):
            ing='+'.join(sorted(x['name'] for x in p.get('active_ingredients',[])))
            ings.add(ing)
            tag=f"{an}|{p.get('brand_name')}|{ing}|{p.get('dosage_form')}|{p.get('route')}|{p.get('marketing_status')}|{p.get('strength') if 'strength' in p else [x.get('strength') for x in p.get('active_ingredients',[])]}"
            if p.get('reference_drug')=='Yes': s['rld'].append(tag)
            if p.get('reference_standard')=='Yes': s['rs'].append(tag)
        if an.startswith('ANDA'): s['anda']+=1
    out[d]=s
    print(r['rank'],d,len(res),s['anda']); sys.stdout.flush()
json.dump(out,open('/tmp/screen1/fda_scan.json','w'),indent=1)
