import sys,re; sys.path.insert(0,'/tmp/screen1'); import h; from val import validate, h_date
J=[('ibuprofen-1','24731405-219c-79b4-ecf0-7d5fbfda94ba',r'may\s+occur\s+early\s+in\s+treatment',r'may\s+cause\s+an\s+increased\s+risk\s+of\s+serious\s+cardiovascular','2016-05-09'),
('hydrocodone-1','73c1059b-0c7d-42ef-9827-f018858fc447',r'concomitant\s+use\s+of\s+opioids\s+with\s+benzodiazepines',None,'2016-12-16'),
('hydrocodone-2','73c1059b-0c7d-42ef-9827-f018858fc447',r'WARNING:\s*SERIOUS\s+AND\s+LIFE-THREATENING\s+RISKS\s+FROM\s+USE\s+OF',r'WARNING:\s*ADDICTION,\s*ABUSE,\s*AND\s+MISUSE;','2023-12-01'),
('trazodone-1','71961ab1-951d-1493-f76c-2ff25cca2a85',r'methylene\s+blue',None,'2014-01-01'),
('trazodone-1b','9c4da6ad-d4d1-4e8c-918d-8ac48512a93f',r'methylene\s+blue',None,'2014-01-01'),
]
for j in J:
    print('==',j[0],j[1],flush=True)
    try:
        hist,out=validate(j[1],j[2],j[3],around=j[4])
        print('  history:',[(x['spl_version'],h_date(x)) for x in hist][:80],flush=True)
    except Exception as e: print('ERR',e)
for q in ['empagliflozin','apixaban','semaglutide']:
    j=h.spls(drug_name=q)
    print(q,[(d['title'][:80]) for d in (j or {}).get('data',[])])
