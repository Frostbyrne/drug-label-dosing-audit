from f import *
from subs import subs
import subprocess, tempfile, re, sys, html, json, time
T2="/home/frost/label-audit/expand/cache/screen_2/txt2"; os.makedirs(T2,exist_ok=True)
def rawtext(url):
    h=hashlib.sha1(url.encode()).hexdigest(); p=os.path.join(T2,h+'.txt')
    if os.path.exists(p): return open(p).read()
    time.sleep(1.0)
    r=S.get(url,timeout=120)
    if r.status_code!=200: return None
    d=tempfile.mkdtemp(dir='/tmp'); f=os.path.join(d,'x.pdf'); open(f,'wb').write(r.content)
    subprocess.run(['pdftotext',f,f+'.txt'])
    t=open(f+'.txt',errors='replace').read()
    os.remove(f); os.remove(f+'.txt'); os.rmdir(d)
    t=html.unescape(t).replace(' ',' ')
    t=re.sub(r'-\n(?=[a-z])','',t); t=re.sub(r'\s+',' ',t)
    open(p,'w').write(t); return t
def sents(t):
    t=re.sub(r'Reference ID: \d+|This label may not be the latest approved by FDA\. For current labeling information, please visit https?://www\.fda\.gov/drugsatfda','',t)
    ss=re.split(r'(?<=[.;:])\s+(?=[A-Z•])|\s*•\s*',t)
    return {re.sub(r'[^a-z0-9<>≥≤%/ .]','',s.lower()).strip() for s in ss if len(s)>25}
KW=re.compile(r'contraindicat|creatinine|crcl|egfr|renal|hepatic|maximum|not exceed|should not exceed|do not exceed|warning:|boxed|avoid use|not recommended|reduce the dose|dose reduction|mg/day|dialysis')
def run(appl):
    L=[r for r in subs(appl) if r[5]]
    pre=[r for r in L if r[0]<'20120101']; win=[r for r in L if '20120101'<=r[0]<='20151231']; post=[r for r in L if r[0]>'20151231']
    seq=(pre[-1:] + win + post[:1])
    urls=[];seq2=[]
    for r in seq:
        if r[5][0] in urls: continue
        urls.append(r[5][0]); seq2.append(r)
    out={'appl':appl,'seq':[(r[0],r[2]) for r in seq2],'pairs':[]}
    prev=None
    for r in seq2:
        t=rawtext(r[5][0])
        if not t or len(t)<3000: out['pairs'].append((r[0],r[2],'UNREADABLE')); continue
        s=sents(t)
        if prev:
            add=[x for x in s-prev[1] if KW.search(x)]
            rem=[x for x in prev[1]-s if KW.search(x)]
            out['pairs'].append((prev[0],r[0]+' S'+r[2],len(add),len(rem),sorted(add,key=len)[:40],sorted(rem,key=len)[:40]))
        prev=(r[0]+' S'+r[2],s)
    return out
if __name__=="__main__":
    res=[run(a) for a in sys.argv[1:]]
    json.dump(res,open('/tmp/s2tools/diff_'+sys.argv[1]+'.json','w'))
    for o in res:
        print('####',o['appl'],o['seq'])
        for p in o['pairs']:
            if len(p)==3: print('   ',p); continue
            print(f"   {p[0]} -> {p[1]}: +{p[2]} -{p[3]}")
