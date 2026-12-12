# usage: tm.py APP CUR_REGEX SUP_REGEX [fromdate] [todate]
import sys,re
sys.path.insert(0,'/home/frost/ls3tools')
from pdftxt import pdftext,norm
app,cur,sup=sys.argv[1:4]
fr=sys.argv[4] if len(sys.argv)>4 else '0'; to=sys.argv[5] if len(sys.argv)>5 else '9'
seen=set()
for l in open('/home/frost/ls3tools/labeldocs.txt'):
    p=l.rstrip('\n').split(' ',5)
    if p[0]!=app or not (fr<=p[3]<=to): continue
    url=p[5]
    if url in seen: continue
    seen.add(url)
    t=norm(pdftext(url))
    c=re.search(cur,t,re.I) if cur else None; s=re.search(sup,t,re.I) if sup and sup!='-' else None
    print(p[3],'S'+p[2],'len',len(t),'CUR' if c else '---','SUP' if s else '---', url.split('/')[-1][:60])
    if '-v' in sys.argv:
        for m in (c,s):
            if m: print('    ',t[max(0,m.start()-150):m.end()+150])
