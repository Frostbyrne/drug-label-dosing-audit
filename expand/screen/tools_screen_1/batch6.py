import sys; sys.path.insert(0,'/tmp/screen1'); from scanall import scan
SUPM=r'(?:patients\s+)?(?:taking|receiving)\s+(?:a\s+)?monoamine\s+oxidase\s+inhibitors?\s*\(MAOIs?\)\s+is\s+contraindicated'
print('== venlafaxine'); scan('NDA020699',{'sup':SUPM,'lz':r'linezolid'},since='2012',until='2016-03')
print('== tamsulosin'); scan('NDA020579',{'cyp':r'strong\s+inhibitors\s+of\s+CYP3A4'},since='2007-03',until='2009-12')
print('== ondansetron'); scan('NDA020103',{'apo':r'apomorphine'},since='1995',until='2010-12')
