import sys,re; sys.path.insert(0,'/tmp/screen1'); import h
P={'dnx':r'(?:do|should)\s+not\s+exceed','ci':r'contraindicated','mlmin':r'mL/min','box':r'WARNING:','egfr':r'eGFR'}
A=[('levothyroxine','NDA021402'),('gabapentin','NDA020235'),('hctz','NDA020504'),('amoxicillin','NDA050754'),('carvedilol','NDA020297'),('furosemide','NDA016273'),('cyclobenzaprine','NDA017821'),('buspirone','NDA018731'),('albuterol','NDA020983'),('fluticasone','NDA021433'),('ergocalciferol','NDA003444'),('metoprolol_tart','NDA017963'),('atorvastatin','NDA020702'),('rosuvastatin','NDA021366'),('amlodipine','NDA019787'),('losartan','NDA020386'),('montelukast','NDA020829'),('omeprazole','NDA019810'),('pantoprazole','NDA020987'),('clopidogrel','NDA020839'),('apixaban','NDA202155'),('empagliflozin','NDA204629'),('tramadol','NDA020281'),('meloxicam','NDA020938'),('tamsulosin','NDA020579'),('ondansetron','NDA020103'),('trazodone','NDA018207'),('hydroxyzine','NDA011459'),('kcl','NDA018279'),('toprol','NDA019962'),('spironolactone','NDA012151'),('adderall','NDA011522'),('ritalin','NDA010187'),('bupropionXL','NDA021515')]
for n,a in A:
    docs=[d for d in h.fda_docs(a) if d[4]=='Label' and '2011'<=d[0]<'2016-12']
    seen=set(); print('==',n,a,flush=True)
    for d in docs:
        u=d[5].replace('http://','https://')
        if u in seen: continue
        seen.add(u); t=h.pdftext(u)
        if not t: print('   ',d[0],'NOPDF'); continue
        print('   ',d[0],'S-'+d[2],' '.join(f'{k}={len(re.findall(p,t,re.I))}' for k,p in P.items()),flush=True)
    subs=[s for s in h.fda_subs(a) if '2012'<=s[0]<'2016' and s[3] in ('LABELING','EFFICACY')]
    print('    subs2012-15:',[(s[0],s[2],s[3]) for s in subs],flush=True)
