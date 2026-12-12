from val import *
import sys,re
pat=sys.argv[1]
for u in sys.argv[2:]:
    t=pdftext(u) if u.startswith('http') else (spl(u) if not ':' in u else arch(*u.split(':')))
    ms=list(re.finditer(pat,t or '',re.I))
    print(f"== {u[-55:]} len={len(t or '')} hits={len(ms)}")
    for m in ms[:4]: print('    ',t[max(0,m.start()-120):m.end()+120])
