import sys; sys.path.insert(0,'/tmp/screen1'); from scanall import scan; from pval import pval
SUPM=r'(?:patients\s+)?(?:taking|receiving)\s+(?:a\s+)?monoamine\s+oxidase\s+inhibitors?\s*\(MAOIs?\)\s+is\s+contraindicated'
print('== venlafaxine scan'); scan('NDA020699',{'sup':SUPM,'lz':r'linezolid'},since='2016',until='2024')
AL=r'(?:co-?administer|coadminister)\s+aliskiren'
print('== lisinopril-2'); pval('NDA019777','2012-08-13',AL,None,snip=True)
print('== losartan-1'); pval('NDA020386','2012-09-28',AL,None,snip=True)
print('== bupropion-1'); pval('NDA021515','2017-05-04','ZZZ',r'SUICIDAL\s+THOUGHTS\s+AND\s+BEHAVIORS;?\s+AND\s+(?:WELLBUTRIN\s+XL\s+)?NEUROPSYCHIATRIC|Serious\s+neuropsychiatric\s+reactions\s+have\s+occurred\s+in\s+patients\s+taking',snip=True)
print('== tamsulosin early'); scan('NDA020579',{'cyp':r'strong\s+inhibitors\s+of\s+CYP3A4'},since='1990',until='2009-12-31')
print('== ondansetron'); scan('NDA020103',{'apoCI':r'apomorphine\s+is\s+contraindicated|contraindicated[^.]{0,80}apomorphine|concomitant\s+use\s+of\s+apomorphine'},since='2008',until='2018')
print('== meloxicam renal'); 
