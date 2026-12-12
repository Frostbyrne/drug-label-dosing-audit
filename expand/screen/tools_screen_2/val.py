from f import *
import subprocess, tempfile, re, io, zipfile, hashlib, html
import xml.etree.ElementTree as ET
TXT="/home/frost/label-audit/expand/cache/screen_2/txt"; os.makedirs(TXT,exist_ok=True)
def norm(t):
    t=html.unescape(t); t=t.replace(' ',' ').replace(' ',' ').replace(' ',' ')
    t=re.sub(r'[‐-–]','-',t)
    return re.sub(r'\s+',' ',t)
def pdftext(url):
    h=hashlib.sha1(url.encode()).hexdigest(); p=os.path.join(TXT,h+'.txt')
    if os.path.exists(p): return open(p).read()
    b=get(url,binary=True)
    if not b: return None
    d=tempfile.mkdtemp(dir='/tmp'); f=os.path.join(d,'x.pdf'); open(f,'wb').write(b)
    subprocess.run(['pdftotext','-layout',f,f+'.txt'],check=False)
    t=norm(open(f+'.txt',errors='replace').read()); open(p,'w').write(t)
    os.remove(f); os.remove(f+'.txt'); os.rmdir(d)
    return t
def xmltext(b):
    try:
        root=ET.fromstring(b); return norm(' '.join(root.itertext()))
    except Exception: return norm(re.sub(r'<[^>]+>',' ',b.decode('utf-8','replace')))
DM="https://dailymed.nlm.nih.gov/dailymed"
def spl(setid):
    b=get(f"{DM}/services/v2/spls/{setid}.xml",binary=True); return xmltext(b) if b else None
def hist(setid):
    j=jget(f"{DM}/services/v2/spls/{setid}/history.json?pagesize=100"); return j['data']['history'] if j else None
def arch(setid,ver):
    b=get(f"{DM}/getFile.cfm?setid={setid}&type=zip&version={ver}",binary=True)
    if not b or b[:2]!=b'PK': return None
    z=zipfile.ZipFile(io.BytesIO(b))
    for n in z.namelist():
        if n.endswith('.xml'): return xmltext(z.read(n))
def chk(t,cur,sup=None):
    if t is None: return 'NA'
    c=re.search(cur,t,re.I|re.S) if cur else None; s=re.search(sup,t,re.I|re.S) if sup else None
    def sn(m): return t[max(0,m.start()-60):m.end()+60] if m else ''
    return f"CUR={'Y' if c else 'N'} SUP={'Y' if s else 'N'} | c:{sn(c)[:200]} | s:{sn(s)[:200]}"
def setids(appl):
    j=jget(f'https://api.fda.gov/drug/label.json?search=openfda.application_number:"{appl}"&limit=20')
    return [(r['set_id'],r.get('version'),r.get('effective_time'),r['openfda'].get('manufacturer_name'),r['openfda'].get('brand_name')) for r in (j or {}).get('results',[])]
