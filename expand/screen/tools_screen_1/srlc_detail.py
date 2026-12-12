import sys, glob, re, os
sys.path.insert(0,'/tmp/screen1'); import h
stem={'atorvastatin':'ATORVASTATIN','levothyroxine':'LEVOTHYROXINE','amlodipine':'AMLODIPINE','lisinopril':'LISINOPRIL','albuterol':'ALBUTEROL','losartan':'LOSARTAN','metoprolol':'METOPROLOL','rosuvastatin':'ROSUVASTATIN','omeprazole':'OMEPRAZOLE','gabapentin':'GABAPENTIN','sertraline':'SERTRALINE','escitalopram':'ESCITALOPRAM','semaglutide':'SEMAGLUTIDE','amphetamine_aspartate':'AMPHETAMINE ASPARTATE','pantoprazole':'PANTOPRAZOLE','bupropion':'BUPROPION','hydrochlorothiazide':'HYDROCHLOROTHIAZIDE','fluoxetine':'FLUOXETINE','trazodone':'TRAZODONE','montelukast':'MONTELUKAST','amoxicillin':'AMOXICILLIN','fluticasone':'FLUTICASONE PROPIONATE','tamsulosin':'TAMSULOSIN','apixaban':'APIXABAN','simvastatin':'SIMVASTATIN','empagliflozin':'EMPAGLIFLOZIN','furosemide':'FUROSEMIDE','meloxicam':'MELOXICAM','hydrocodone':'HYDROCODONE','methylphenidate':'METHYLPHENIDATE','duloxetine':'DULOXETINE','prednisone':'PREDNISONE','carvedilol':'CARVEDILOL','ibuprofen':'IBUPROFEN','venlafaxine':'VENLAFAXINE HYDROCHLORIDE','tramadol':'TRAMADOL','potassium_chloride':'POTASSIUM CHLORIDE','hydroxyzine':'HYDROXYZINE','clopidogrel':'CLOPIDOGREL','ondansetron':'ONDANSETRON','cyclobenzaprine':'CYCLOBENZAPRINE','spironolactone':'SPIRONOLACTONE','ergocalciferol':'ERGOCALCIFEROL','cetirizine':'CETIRIZINE','tirzepatide':'TIRZEPATIDE','insulin_glargine':'INSULIN GLARGINE'}
for f in sorted(glob.glob('srlc/*.idx')):
    q=os.path.basename(f)[:-4]
    if q not in stem: continue
    for line in open(f):
        c=line.rstrip('\n').split('\t'); brand, ing, appl, typ, date, upd, did = c[0].strip(),c[1].strip(),c[2].strip(),c[3].strip(),c[4].strip(),c[5].strip(),c[-1]
        single = ';' not in ing
        if q=='amphetamine_aspartate': ok = 'ADDERALL' in brand
        elif q=='hydrocodone': ok = 'ACETAMINOPHEN' in ing and 'BENZ' not in ing
        elif q=='ibuprofen': ok = single and typ!='NDA' or brand in ('MOTRIN',) or (single and 'ADVIL' not in brand)
        else: ok = single and stem[q] in ing
        if not ok: continue
        t=h.get(f'https://www.accessdata.fda.gov/scripts/cder/safetylabelingchanges/index.cfm?event=searchdetail.page&DrugNameID={did}')
        if not t: print('FAIL',q,brand); continue
        t=re.sub(r'<script.*?</script>','',t,flags=re.S); t=re.sub(r'<style.*?</style>','',t,flags=re.S)
        n=h.norm(t); i=n.find('Safety-related Labeling Changes Approved'); 
        n=n[max(0,i-200):]
        n=re.sub(r'(\d\d/\d\d/\d{4} \(SUPPL-\d+\))', r'\n\n### \1', n)
        n=re.sub(r' (\d{1,2}(?:\.\d+)? (?:Boxed Warning|Contraindications|Warnings and Precautions|Drug Interactions|Use in Specific Populations|Adverse Reactions|Dosage and Administration|PCI/PI/MG)|BOXED WARNING|CONTRAINDICATIONS|WARNINGS|PRECAUTIONS)', r'\n  [\1]', n)
        open(f'srlc/{q}__{brand.replace(" ","_").replace("/","_")}_{appl}_{did}.txt','w').write(n)
        print(q,brand,appl,typ,date,len(n)); sys.stdout.flush()
