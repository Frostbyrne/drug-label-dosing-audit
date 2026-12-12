import json,sys
sys.path.insert(0,'/home/frost/ls3tools')
from fetch import get
apps=sys.argv[1:]
for a in apps:
    b=get(f'https://api.fda.gov/drug/label.json?search=openfda.application_number:"{a}"&limit=20')
    if b==b'__404__': print(a,'none'); continue
    for r in json.loads(b)['results']:
        o=r.get('openfda',{})
        print(a, r['set_id'], r.get('version'), r.get('effective_time'), o.get('manufacturer_name'), o.get('brand_name'), o.get('product_type'))
