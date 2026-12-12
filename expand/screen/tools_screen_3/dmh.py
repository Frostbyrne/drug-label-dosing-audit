# dmh.py SETID [CUR SUP] [versions...|all]  -- DailyMed history + archived version marker test
import sys,json,re,io,zipfile,html
sys.path.insert(0,'/home/frost/ls3tools')
from fetch import get
sid=sys.argv[1]
h=json.loads(get(f'https://dailymed.nlm.nih.gov/dailymed/services/v2/spls/{sid}/history.json'))
hist=h['data']['history'] if 'history' in h.get('data',{}) else h['data']
print('title:',h['data'].get('title','')[:120] if isinstance(h['data'],dict) else '')
for x in hist: print('  v',x.get('spl_version'),x.get('published_date'))
if len(sys.argv)<4: sys.exit()
cur,sup=sys.argv[2],sys.argv[3]
vers=sys.argv[4:]
if vers==['all']: vers=[str(x['spl_version']) for x in hist]
def xmltext(b):
    z=zipfile.ZipFile(io.BytesIO(b))
    xs=[n for n in z.namelist() if n.lower().endswith('.xml')]
    t=z.read(xs[0]).decode('utf-8','replace')
    t=re.sub(r'<[^>]+>',' ',t); t=html.unescape(t)
    return re.sub(r'\s+',' ',t)
for v in vers:
    b=get(f'https://dailymed.nlm.nih.gov/dailymed/getFile.cfm?setid={sid}&type=zip&version={v}')
    try: t=xmltext(b)
    except Exception as e: print('  v',v,'no zip',len(b)); continue
    c=re.search(cur,t,re.I) if cur!='-' else None; s=re.search(sup,t,re.I) if sup!='-' else None
    eff=re.search(r'Revised:\s*\S+',t)
    print('  v',v,'len',len(t),'CUR' if c else '---','SUP' if s else '---', eff.group(0) if eff else '')
    if '-v' in sys.argv[2:3]: pass
