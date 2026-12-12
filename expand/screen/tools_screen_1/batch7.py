import sys; sys.path.insert(0,'/tmp/screen1'); from pval import pval
print('== losartan-2'); pval('NDA020386','2014-01-17',r'WARNING:\s*FETAL\s+TOXICITY',r'USE\s+IN\s+PREGNANCY',snip=True)
print('== lisinopril-3'); pval('NDA019777','2012-03-29',r'WARNING:\s*FETAL\s+TOXICITY',r'USE\s+IN\s+PREGNANCY',snip=True)
print('== atorvastatin-2'); pval('NDA020702','2012-10-31',r'boceprevir',None)
