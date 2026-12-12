from val import *
from subs import subs
import sys, json, re
CH=json.load(open(sys.argv[1]))
only=sys.argv[2:] 
for c in CH:
    if only and c['id'] not in only: continue
    print(f"\n#### {c['id']} CUR={c['cur']!r} SUP={c.get('sup')!r}")
    seen=set()
    for appl in c['appls']:
        for r in subs(appl):
            if r[0]<c.get('from','2000') or not r[5]: continue
            u=r[5][0]
            if u in seen: continue
            seen.add(u)
            t=pdftext(u)
            if t is None: print('  ',r[0],r[2],'NA'); continue
            cm=re.search(c['cur'],t,re.I); sm=re.search(c['sup'],t,re.I) if c.get('sup') else None
            print(f"   {r[0]} S{r[2]:<4} CUR={'Y' if cm else '-'} SUP={'Y' if sm else '-'}  {u.split('/')[-1][:45]}")
    for s in c.get('setids',[]):
        for v in [s]:
            t=spl(v) if ':' not in v else arch(*v.split(':'))
            if t is None: print('   DM',v,'NA'); continue
            cm=re.search(c['cur'],t,re.I); sm=re.search(c['sup'],t,re.I) if c.get('sup') else None
            print(f"   DM {v} CUR={'Y' if cm else '-'} SUP={'Y' if sm else '-'}")
