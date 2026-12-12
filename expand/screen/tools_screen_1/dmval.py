import sys; sys.path.insert(0,'/tmp/screen1'); from val import validate, h_date
J=[('atorvastatin-1','a60cc18b-0631-4cf0-b021-9f52224ece65','decompensated cirrhosis','active liver disease','2022-12-07'),
('rosuvastatin-1','325a5d0e-9a72-4015-9fcd-1655fb504cee','decompensated cirrhosis','active liver disease','2023-01-13'),
('simvastatin-1','8f55d5de-5a4f-4a39-8c84-c53976dd6af9','decompensated cirrhosis','active liver disease','2022-03-07'),
('lisinopril-1','838c2d78-d2d8-4981-9ec9-e50ef9e1a5d8',r'neprilysin',None,'2017-07-21'),
('omeprazole-1','b6761f84-53ac-4745-a8c8-1e5427d7e179',r'rilpivirine',None,'2016-10-24'),
('pantoprazole-1','08098cb2-c048-4640-f387-6beec4a38936',r'rilpivirine',None,'2017-07-06'),
('montelukast-1','482dcc92-b47f-4ea6-854a-f5ac2aea7842',r'WARNING:\s*SERIOUS\s+NEUROPSYCHIATRIC\s+EVENTS',None,'2020-04-29'),
('amphetamine-1','f22635fe-821d-4cde-aa12-419f8b53db81',r'abuse\s+and\s+misuse,\s+which\s+can\s+lead',r'MISUSE\s+OF\s+AMPHETAMINES?\s+MAY\s+CAUSE\s+SUDDEN\s+DEATH','2023-10-13'),
('methylphenidate-1','d6fb2750-cdab-4749-ba0d-7534840a5892',r'abuse\s+and\s+misuse,\s+which\s+can\s+lead',r'WARNING:\s*ABUSE\s+AND\s+DEPENDENCE','2023-10-13'),
('clopidogrel-1','de8b0b67-eb25-4684-83b5-7ad785314227',r'another\s+platelet\s+P2Y12\s+inhibitor',r'DIMINISHED\s+EFFECTIVENESS\s+IN\s+POOR\s+METABOLIZERS','2016-09-16'),
('metoprolol-1','496ddfaa-7c9c-4888-b747-a210249b367a',r'ZZZNOPE',r'WARNING:\s*ISCHEMIC\s+HEART\s+DISEASE','2022-01-12'),
]
for j in J:
    print('==',j[0],j[1],flush=True)
    hist,out=validate(j[1],j[2],j[3],around=j[4])
    print('  history:',[(x['spl_version'],h_date(x)) for x in hist],flush=True)
