import sys, re
sys.path.insert(0,'/tmp/screen1'); import h
def scan(appl, pats, since='0', until='9', snip=None):
    docs=[d for d in h.fda_docs(appl) if d[4]=='Label' and since<=d[0]<=until]
    seen=set()
    for d in docs:
        url=d[5].replace('http://','https://')
        if url in seen: continue
        seen.add(url)
        t=h.pdftext(url)
        if not t: print('  ',d[0],'NOPDF',url); continue
        print('  ',d[0],'S-'+str(d[2]),' '.join(f'{k}={bool(re.search(p,t,re.I))}' for k,p in pats.items()), url.split('/')[-1])
        if snip:
            for q in h.ctx(t,snip,150,1): print('      ~',q)
if __name__=='__main__':
    pass
