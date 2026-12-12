import sys, re, json
sys.path.insert(0,'/tmp/screen1'); import h
def validate(setid, cur, sup=None, versions=None, around=None, show=True, snip=False):
    hist = h.history(setid) or []
    hist = sorted(hist, key=lambda x: int(x['spl_version']))
    vs = hist
    if around:
        pre=[x for x in hist if h_date(x)<around]; post=[x for x in hist if h_date(x)>=around]
        vs = pre[-3:] + post[:3] + hist[-1:]
    if versions: vs=[x for x in hist if int(x['spl_version']) in versions]
    seen=set(); out=[]
    for x in vs:
        v=int(x['spl_version'])
        if v in seen: continue
        seen.add(v)
        t = h.version_text(setid, v)
        if t is None:
            out.append((v, h_date(x), 'NA', 'NA')); print(f'  v{v} {h_date(x)} not archived'); continue
        c = bool(re.search(cur, t, re.I)); s = bool(re.search(sup, t, re.I)) if sup else None
        out.append((v, h_date(x), c, s))
        if show: print(f'  v{v} {h_date(x)} CUR={c} SUP={s} len={len(t)}')
        if snip:
            for p in [cur]+([sup] if sup else []):
                for q in h.ctx(t,p,120,1): print('      ~',q)
    return hist, out
import datetime
def h_date(x):
    return datetime.datetime.strptime(x['published_date'], '%b %d, %Y').strftime('%Y-%m-%d')
if __name__=='__main__':
    setid, cur, sup, around = sys.argv[1], sys.argv[2], (sys.argv[3] or None), (sys.argv[4] if len(sys.argv)>4 else None)
    hist,_=validate(setid, cur, sup, around=around, snip='-s' in sys.argv)
    print('  history:', [(x['spl_version'], h_date(x)) for x in sorted(hist,key=lambda x:int(x['spl_version']))])
