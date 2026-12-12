from diffw import rawtext, sents
from subs import subs
import re, sys, difflib, json
def ci(t):
    best=''
    for m in re.finditer(r'CONTRAINDICATIONS',t):
        seg=t[m.end():m.end()+900]
        seg=re.split(r'\b(?:5 )?WARNINGS(?: AND PRECAUTIONS)?\b|-{5,}',seg)[0]
        if len(seg)>len(best) and not re.match(r'\s*\d+\s+\d',seg): best=seg
    return re.sub(r'\s+',' ',best).strip()[:600]
def boxed(t):
    return sorted({re.sub(r'\s+',' ',m.group(0)).strip()[:160] for m in re.finditer(r'WARNING:\s*[A-Z][A-Z ,;/()\-–’\']{6,160}',t)})
RK=re.compile(r'(renal|hepatic|kidney|liver) (impairment|insufficiency|disease|failure)|creatinine clearance|crcl|egfr')
DK=re.compile(r'\bmg\b|not recommended|avoid|contraindicat|reduc|should not|do not|maximum')
def run(appl, start='20120101', end='20151231'):
    L=[r for r in subs(appl) if r[5]]
    pre=[r for r in L if r[0]<start]; win=[r for r in L if start<=r[0]<=end]; post=[r for r in L if r[0]>end]
    seq=[];seen=set()
    for r in pre[-1:]+win+post[:1]:
        if r[5][0] in seen: continue
        seen.add(r[5][0]); seq.append(r)
    print(f"#### {appl} seq={[(r[0],r[2]) for r in seq]}")
    prev=None
    for r in seq:
        t=rawtext(r[5][0])
        if not t or len(t)<3000: print('   UNREADABLE',r[0],r[2]); continue
        cur=dict(tag=f"{r[0]} S{r[2]}",ci=ci(t),bx=boxed(t),rs={s for s in sents(t) if RK.search(s) and DK.search(s)})
        if prev is None: print(f"   base {cur['tag']} CI: {cur['ci'][:300]} | BOX: {cur['bx'][:3]}")
        else:
            rr=difflib.SequenceMatcher(None,prev['ci'],cur['ci']).ratio()
            if rr<0.9: print(f"   {prev['tag']}->{cur['tag']} CI changed ({rr:.2f}):\n        OLD: {prev['ci'][:400]}\n        NEW: {cur['ci'][:400]}")
            if set(cur['bx'])!=set(prev['bx']): print(f"   {prev['tag']}->{cur['tag']} BOX: -{sorted(set(prev['bx'])-set(cur['bx']))[:3]} +{sorted(set(cur['bx'])-set(prev['bx']))[:3]}")
            new=[s for s in cur['rs']-prev['rs'] if max([difflib.SequenceMatcher(None,s,o).ratio() for o in prev['rs']] or [0])<0.75]
            for s in sorted(new,key=len)[:6]: print(f"   {prev['tag']}->{cur['tag']} +RENHEP: {s[:240]}")
        prev=cur
if __name__=="__main__":
    for a in sys.argv[1:]: run(a)
