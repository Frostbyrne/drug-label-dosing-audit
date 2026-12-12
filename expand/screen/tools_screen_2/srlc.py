from f import *
import re, sys, json
BASE="https://www.accessdata.fda.gov"
def search(name):
    t=post(SRLC,{'drug_name':name,'TextSearch':''})
    s=strip(t)
    rows=re.findall(r'href="(/scripts/cder/safetylabelingchanges/index.cfm\?event=searchdetail.page&DrugNameID=\d+)"',t)
    # pair with row text
    tbl=re.findall(r'<tr.*?</tr>',t,re.S)
    out=[]
    for tr in tbl:
        m=re.search(r'DrugNameID=(\d+)',tr)
        if m: out.append((m.group(1),strip(tr).strip()))
    return out
def detail(did):
    d=get(BASE+"/scripts/cder/safetylabelingchanges/index.cfm?event=searchdetail.page&DrugNameID="+did)
    parts=re.split(r'<h3 class="background_text accordion-header[^>]*>',d)[1:]
    ents=[]
    for p in parts:
        m=re.match(r'\s*([\d/]+)</a>\s*<small>\(([^)]*)\)</small>',p)
        if not m: continue
        lbl=re.search(r'href="([^"]*drugsatfda_docs/label[^"]*)"',p)
        secs=re.split(r'<h4>',p)[1:]
        ss=[]
        for s in secs:
            head,_,body=s.partition('</h4>')
            ss.append((strip(head).strip(),strip(body).strip()))
        ents.append(dict(date=m.group(1),suppl=m.group(2),label=lbl.group(1) if lbl else '',secs=ss))
    return ents
KEY=re.compile(r'(renal|hepatic|kidney|liver) (impairment|disease|function)|creatinine|eGFR|CrCl|maximum|not exceed|contraindicat|dose|dosage',re.I)
if __name__=="__main__":
    name=sys.argv[1]; apps=sys.argv[2].split(',') if len(sys.argv)>2 else None
    for did,row in search(name):
        print("##",did,row[:150])
        if apps and not any(a in row for a in apps): continue
        for e in detail(did):
            y=int(e['date'][-4:])
            heads=[h for h,_ in e['secs']]
            flag=[h for h,b in e['secs'] if re.search(r'Boxed|Contraindic|Dosage',h)]
            kw=[ (h,b) for h,b in e['secs'] if KEY.search(b) and re.search(r'Specific|Interactions|Warnings',h)]
            if flag or kw:
                print(f"  {e['date']} {e['suppl']} {e['label']}")
                for h,b in e['secs']:
                    if re.search(r'Boxed|Contraindic|Dosage',h) or (KEY.search(b) and re.search(r'Specific|Interactions|Warnings',h)):
                        print(f"     [{h}] {b[:int(sys.argv[3]) if len(sys.argv)>3 else 400]}")
