from f import *
import csv, urllib.parse, collections
rows=[r for r in csv.DictReader(open('/home/frost/label-audit/expand/universe_top300_2024.csv')) if 51<=int(r['rank'])<=100]
ING={'Insulin Lispro':'INSULIN LISPRO','Insulin Aspart':'INSULIN ASPART'}
out={}
for r in rows:
    name=r['drug']
    ings=[x.strip().upper() for x in name.split(';')]
    # search by first ingredient in active_ingredients
    q='products.active_ingredients.name:"%s"'%ings[0]
    res=[];skip=0
    while True:
        u='https://api.fda.gov/drug/drugsfda.json?search='+urllib.parse.quote(q)+'&limit=100&skip=%d'%skip
        j=jget(u)
        if not j: break
        res+=j['results']; skip+=100
        if skip>=j['meta']['results']['total']: break
    apps=[]
    for a in res:
        for p in a.get('products',[]):
            ai=sorted(x['name'].upper() for x in p.get('active_ingredients',[]))
            # match ingredient set: each ingredient name startswith one of ings
            if len(ai)!=len(ings): continue
            if not all(any(x.startswith(i) or i in x for x in ai) for i in ings): continue
            apps.append(dict(appl=a['application_number'],sponsor=a.get('sponsor_name'),brand=p.get('brand_name'),form=p.get('dosage_form'),route=p.get('route'),status=p.get('marketing_status'),rld=p.get('reference_drug'),rs=p.get('reference_standard'),ai=';'.join(x['name']+' '+x.get('strength','') for x in p['active_ingredients'])))
    out[name]=apps
    n_anda=len({x['appl'] for x in apps if x['appl'].startswith('ANDA')})
    print(f"\n### {r['rank']} {name}: apps={len({x['appl'] for x in apps})} ANDA={n_anda}")
    seen=set()
    for x in apps:
        if (x['rld']=='Yes' or x['rs']=='Yes'):
            k=(x['appl'],x['form'],x['route'],x['rld'],x['rs'],x['status'])
            if k in seen: continue
            seen.add(k); print('  ',x['appl'],x['brand'],x['form'],x['route'],x['status'],'RLD='+str(x['rld']),'RS='+str(x['rs']),x['sponsor'])
    fc=collections.Counter((x['form'],x['route']) for x in apps if x['appl'].startswith('ANDA'))
    print('   ANDA forms:',dict(fc.most_common(6)))
json.dump(out,open('/tmp/s2tools/elig.json','w'))
