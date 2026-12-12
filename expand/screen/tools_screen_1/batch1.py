import sys; sys.path.insert(0,'/tmp/screen1'); from pval import pval
jobs=[
 ('rosuvastatin-1','NDA021366','2023-01-13','decompensated cirrhosis','active liver disease'),
 ('simvastatin-1','NDA019766','2022-03-07','decompensated cirrhosis','active liver disease'),
 ('lisinopril-1','NDA019777','2017-07-21','neprilysin','' ),
 ('omeprazole-1','NDA019810','2016-10-24','rilpivirine',''),
 ('pantoprazole-1','NDA020987','2017-07-06','rilpivirine',''),
 ('montelukast-1','NDA020829','2020-04-29','WARNING: SERIOUS NEUROPSYCHIATRIC EVENTS',''),
 ('amphetamine-1','NDA011522','2023-10-13','abuse and misuse, which can lead','MISUSE OF AMPHETAMINE MAY CAUSE SUDDEN DEATH'),
 ('methylphenidate-1','NDA010187','2023-10-13','abuse and misuse, which can lead','WARNING: ABUSE AND DEPENDENCE'),
 ('meloxicam-1','NDA020938','2016-05-09','may occur early in treatment','may cause an increased risk of serious cardiovascular thrombotic'),
 ('clopidogrel-1','NDA020839','2016-09-16','two loss-of-function alleles','DIMINISHED EFFECTIVENESS IN POOR METABOLIZERS'),
 ('tramadol-1','NDA020281','2017-08-29','children younger than 12',''),
 ('metoprolol-1','NDA019962','2022-01-12','ZZZZ','WARNING: ISCHEMIC HEART DISEASE'),
 ('hydroxyzine-1','NDA011459','2016-02-18','prolonged QT',''),
 ('kcl-1','NDA018279','2018-04-30','triamterene or amiloride',''),
]
for j in jobs:
    print('==',j[0]); pval(j[1],j[2],j[3],j[4] or None, snip=True)
