import sys,re; sys.path.insert(0,'/tmp/screen1'); import h; from val import validate, h_date
MB=r'methylene\s+blue'
SUPM=r'(?:patients\s+)?(?:taking|receiving)\s+(?:a\s+)?monoamine\s+oxidase\s+inhibitors?\s*\(MAOIs?\)\s+is\s+contraindicated'
J=[('clopidogrel-1','de8b0b67-eb25-4684-83b5-7ad785314227',r'another\s+platelet\s+P2Y\s*12\s+inhibitor|TWO\s+LOSS-OF-FUNCTION\s+ALLELES\s+OF\s+THE\s+CYP2C19',r'DIMINISHED\s+EFFECTIVENESS\s+IN\s+POOR\s+METABOLIZERS|alternative\s+treatment\s+or\s+treatment\s+strategies','2016-09-16'),
('bupropion-1','a435da9d-f6e8-4ddc-897d-8cd2bf777b21','ZZZ',r'NEUROPSYCHIATRIC\s+REACTIONS\s+IN\s+PATIENTS\s+TAKING\s+BUPROPION\s+FOR\s+SMOKING|SUICIDAL\s+THOUGHTS\s+AND\s+BEHAVIORS;?\s+and\s+NEUROPSYCHIATRIC','2017-05-04'),
('bupropion-2','a435da9d-f6e8-4ddc-897d-8cd2bf777b21',MB,SUPM,'2014-12-30'),
]
for j in J:
    print('==',j[0],j[1],flush=True)
    hist,out=validate(j[1],j[2],j[3],around=j[4],snip=(j[0]=='clopidogrel-1'))
    print('  history:',[(x['spl_version'],h_date(x)) for x in hist][:60],flush=True)
C=[('sertraline-1','fda754f6-d0f3-4dce-a17a-927d64f912f7',MB,SUPM),
('escitalopram-1','13bb8267-1cab-43e5-acae-55a4d957630a',MB,SUPM),
('fluoxetine-1','c88f33ed-6dfb-4c5e-bc01-d8e36dd97299',MB,SUPM),
('venlafaxine-1','c848a5d8-ba94-4c84-80e3-0bf35fb8e32e',r'linezolid',SUPM),
('spironolactone-1','0fed2822-3a03-4b64-9857-c682fcd462bc',r'eGFR',r'acute\s+renal\s+insufficiency'),
('amlodipine-1','7367289c-b0b0-466a-83e2-558e2985c29f',r'simvastatin[^.]{0,150}20\s*mg',None),
('losartan-1','9949448f-c3b9-44ee-94ed-c1aca8c90f39',r'(?:co-?administer|coadminister)\s+aliskiren',None),
('lisinopril-2','838c2d78-d2d8-4981-9ec9-e50ef9e1a5d8',r'(?:co-?administer|coadminister)\s+aliskiren',None),
('simvastatin-2','8f55d5de-5a4f-4a39-8c84-c53976dd6af9',r'80\s*mg.{0,80}(?:12\s+months|chronically)',r'5\s*(?:to|-)\s*80\s*mg/day'),
('methylphenidate-1b CONCERTA','1a88218c-5b18-4220-8f56-526de1a276cd',r'abuse\s+and\s+misuse,\s+which\s+can\s+lead',r'ABUSE\s+AND\s+DEPENDENCE'),
]
for n,s,c,sp in C:
    t=h.current_text(s)
    if not t: print('==',n,s,'NO CURRENT'); continue
    print('==',n,s,'CURRENT label CUR=',bool(re.search(c,t,re.I)),'SUP=',bool(re.search(sp,t,re.I)) if sp else None, flush=True)
    for q in h.ctx(t,c,120,1): print('     ~',q)
