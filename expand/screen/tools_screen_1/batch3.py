import sys; sys.path.insert(0,'/tmp/screen1'); from scanall import scan
MB=r'methylene\s+blue'
J=[('sertraline','NDA019839',{'cur':MB,'sup':r'taking monoamine oxidase inhibitors'}),
('escitalopram','NDA021323',{'cur':MB}),
('fluoxetine','NDA018936',{'cur':MB}),
('trazodone','NDA018207',{'cur':MB,'maoi':'MAOI'}),
('duloxetine','NDA021427',{'cur':MB}),
('venlafaxine','NDA020699',{'cur':MB}),
('bupropionXL','NDA021515',{'cur':MB,'np':'NEUROPSYCHIATRIC REACTIONS IN PATIENTS TAKING BUPROPION FOR SMOKING','bw':'WARNING: SUICIDAL THOUGHTS AND BEHAVIORS;? ?AND NEUROPSYCHIATRIC'}),
('ondansetron','NDA020103',{'apo':'apomorphine'}),
('spironolactone','NDA012151',{'egfr':'eGFR','eod':'every other day','sup':'acute renal insufficiency'}),
('simvastatin','NDA019766',{'cur':r'Do not exceed 10 mg','sup':r'5\s*(?:to|-)\s*80\s*mg/day','r80':'80 mg.{0,80}(?:12 months|chronically)'}),
('amlodipine','NDA019787',{'simva':'simvastatin'}),
('losartan','NDA020386',{'alisk':'aliskiren'}),
('lisinopril','NDA019777',{'alisk':'aliskiren'}),
('tamsulosin','NDA020579',{'cyp':r'strong inhibitors of CYP3A4'}),
('apixaban','NDA202155',{'dial':'dialysis'}),
]
for n,a,p in J:
    print('==',n,a); scan(a,p,since='2008',until='2020')
