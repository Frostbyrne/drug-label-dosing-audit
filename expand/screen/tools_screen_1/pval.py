import sys, re
sys.path.insert(0,'/tmp/screen1'); import h
def pval(appl, date, cur, sup=None, npre=2, npost=2, snip=False, extra=()):
    docs=[d for d in h.fda_docs(appl) if d[4]=='Label']
    dd=date.replace('-','')
    pre=[d for d in docs if d[0]<dd][-npre:]; post=[d for d in docs if d[0]>=dd][:npost]
    res=[]
    for d in pre+post+[x for x in docs if x[0] in extra]:
        url=d[5].replace('http://','https://')
        t=h.pdftext(url)
        if not t: print('  ',d[0],d[2],'NO PDF',url); res.append((d[0],d[2],url,'NA','NA')); continue
        c=bool(re.search(cur,t,re.I)); s=bool(re.search(sup,t,re.I)) if sup else None
        print(f'   {"PRE " if d[0]<dd else "POST"} {d[0]} S-{d[2]} CUR={c} SUP={s} {url}')
        if snip:
            for p in [cur]+([sup] if sup else []):
                for q in h.ctx(t,p,150,1): print('      ~',q)
        res.append((d[0],d[2],url,c,s))
    return res
if __name__=='__main__':
    a=sys.argv
    pval(a[1],a[2],a[3],a[4] or None, snip='-s' in a)
