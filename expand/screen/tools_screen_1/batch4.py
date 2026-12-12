import sys; sys.path.insert(0,'/tmp/screen1'); from pval import pval
MB=r'methylene\s+blue'
SUPM=r'(?:patients\s+)?(?:taking|receiving)\s+(?:a\s+)?monoamine\s+oxidase\s+inhibitors?\s*\(MAOIs?\)\s+is\s+contraindicated|in\s+combination\s+with\s+(?:an?\s+)?(?:monoamine\s+oxidase\s+inhibitor|MAOI)'
J=[('sertraline-1','NDA019839','2012-12-18',MB,SUPM),
('escitalopram-1','NDA021323','2012-12-03',MB,SUPM),
('fluoxetine-1','NDA018936','2013-01-03',MB,SUPM),
('duloxetine-1','NDA021427','2012-10-18',MB,SUPM),
('venlafaxine-1','NDA020699','2012-05-03',MB,SUPM),
('bupropion-2','NDA021515','2014-12-30',MB,SUPM),
('bupropion-1','NDA021515','2017-05-04','ZZZ',r'NEUROPSYCHIATRIC|SMOKING CESSATION TREATMENT'),
('spironolactone-1','NDA012151','2018-03-06',r'eGFR',r'acute\s+renal\s+insufficiency'),
('simvastatin-2','NDA019766','2011-06-08',r'80\s*mg.{0,80}(?:12\s+months|chronically)',r'5\s*(?:to|-)\s*80\s*mg/day'),
('amlodipine-1','NDA019787','2011-10-31',r'simvastatin[^.]{0,150}20\s*mg',''),
('losartan-1','NDA020386','2012-09-28',r'aliskiren',''),
('lisinopril-2','NDA019777','2012-08-13',r'aliskiren',''),
]
for j in J:
    print('==',j[0],flush=True); pval(j[1],j[2],j[3],j[4] or None, snip=True)
