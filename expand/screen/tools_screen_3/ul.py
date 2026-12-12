import re,sys,html
sys.path.insert(0,'/home/frost/ls3tools')
from fetch import get
did=sys.argv[1]; sups=sys.argv[2:]
raw=get(f"https://www.accessdata.fda.gov/scripts/cder/safetylabelingchanges/index.cfm?event=searchdetail.page&DrugNameID={did}").decode('utf-8','replace')
parts=re.split(r"(\d\d/\d\d/\d{4})(?:</a>)?\s*(?:<small>)?\s*\((SUPPL-\d+)\)",raw)
for i in range(1,len(parts),3):
    if sups and parts[i+1] not in sups: continue
    body=parts[i+2]
    print("====",parts[i],parts[i+1])
    for sec in re.split(r'<h4>',body)[1:]:
        hd=re.sub(r'\s+',' ',re.sub(r'<[^>]+>',' ',sec.split('</h4>')[0])).strip()
        b=re.sub(r'<u[^>]*>','«',sec); b=re.sub(r'</u>','»',b)
        b=re.sub(r'<(s|strike|del)\b[^>]*>','[DEL:',b,flags=re.I); b=re.sub(r'</(s|strike|del)>',']',b,flags=re.I)
        b=html.unescape(re.sub(r'<[^>]+>',' ',b)); b=re.sub(r'\s+',' ',b)
        b=re.sub(r'»\s*«',' ',b)
        adds=re.findall(r'«[^»]*»|\[DEL:[^\]]*\]',b)
        print(' #',hd, '| adds:', ' || '.join(a[:300] for a in adds if len(a)>3)[:1500])
