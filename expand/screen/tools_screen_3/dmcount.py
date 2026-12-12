import sys,json,urllib.parse
sys.path.insert(0,'/home/frost/ls3tools')
from fetch import get
for name in sys.argv[1:]:
    b=get('https://dailymed.nlm.nih.gov/dailymed/services/v2/spls.json?drug_name='+urllib.parse.quote(name)+'&pagesize=100')
    d=json.loads(b); m=d['metadata']
    print(name, 'total', m.get('total_elements'), 'pages', m.get('total_pages'))
    if '-v' in name or len(sys.argv)==2:
        for x in d['data']: print('  ',x['setid'],x['spl_version'],x['published_date'],x['title'][:110])
