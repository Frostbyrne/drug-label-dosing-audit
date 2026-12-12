import sys, csv, re, os
sys.path.insert(0,'/tmp/screen1'); import h
names={'Dextroamphetamine; Dextroamphetamine Saccharate; Amphetamine; Amphetamine Aspartate':'amphetamine aspartate','Acetaminophen; Hydrocodone':'hydrocodone'}
rows=list(csv.DictReader(open('/home/frost/label-audit/expand/universe_top300_2024.csv')))[:50]
for r in rows:
    d=r['drug']; q=names.get(d,d.lower())
    t=h.srlc(q)
    if not t: print('FAIL',d); continue
    t=re.sub(r'<script.*?</script>','',t,flags=re.S)
    ents=[]
    for m in re.finditer(r'<tr.*?</tr>', t, re.S):
        cells=[h.norm(c) for c in re.findall(r'<td.*?</td>', m.group(0), re.S)]
        link=re.search(r'DrugNameID=(\d+)', m.group(0))
        if len(cells)>=5 and link: ents.append((cells,link.group(1)))
    with open(f'srlc/{q.replace(" ","_")}.idx','w') as f:
        for c,l in ents: f.write('\t'.join(c[:6])+'\t'+l+'\n')
    print(r['rank'],d,len(ents),[ (c[0],c[1][:40]) for c,l in ents][:12]); sys.stdout.flush()
