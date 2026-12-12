import sys,re,glob
pats=sys.argv[2:] if len(sys.argv)>2 else None
for f in sorted(glob.glob(f'srlc/{sys.argv[1]}')):
    print('########', f)
    t=open(f).read(); t=re.sub(r' (Boxed Warning) ', r'\n  [\1] ', t)
    for blk in t.split('\n\n### ')[1:]:
        hdr=blk[:30].split(')')[0]+')'
        m=re.match(r'(\d\d)/(\d\d)/(\d{4})',hdr); d=f'{m.group(3)}-{m.group(1)}-{m.group(2)}'
        if d>'2024-12-10': continue
        secs=re.findall(r'\n  \[([^\]]+)\]', blk)
        print(' ',d,hdr[10:],'|',' / '.join(secs)[:300])
        for s in re.split(r'\n  \[', blk)[1:]:
            name=s.split(']')[0]
            if re.search(r'Boxed|BOXED|Contraindication|CONTRAINDICATION|Dosage', name) or (pats and any(re.search(p,s,re.I) for p in pats)):
                print('     >>',s[:900].replace('\n',' '))
