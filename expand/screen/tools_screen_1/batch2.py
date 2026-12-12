import sys; sys.path.insert(0,'/tmp/screen1'); from scanall import scan
print('meloxicam'); scan('NDA020938',{'cur':'may occur early in treatment','sup':r'may\s+cause\s+an\s+increased\s+risk\s+of\s+serious\s+cardiovascular','sup2':'Cardiovascular Risk'},since='2008',until='2017', snip='thrombotic events')
print('clopidogrel'); scan('NDA020839',{'cur':'another platelet P2Y12 inhibitor','sup':'DIMINISHED EFFECTIVENESS IN POOR METABOLIZERS','sup2':'alternative treatment or treatment strategies'},since='2015',until='2017')
print('kcl'); scan('NDA018279',{'cur':'triamterene or amiloride','old1':'arrest or delay in tablet passage','old2':'hyperkalemia since a further increase','old3':'esophageal compression'},since='2013',until='2019')
