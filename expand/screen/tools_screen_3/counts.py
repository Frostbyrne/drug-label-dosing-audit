import sys,json,urllib.parse,csv
sys.path.insert(0,'/home/frost/ls3tools')
from fetch import get
names={'Ethinyl Estradiol; Norgestimate':'norgestimate','Budesonide; Formoterol':'formoterol','Fluticasone; Umeclidinium; Vilanterol':'umeclidinium','Sulfamethoxazole; Trimethoprim':'sulfamethoxazole','Hydrochlorothiazide; Triamterene':'triamterene','Fluticasone; Vilanterol':'vilanterol','Thyroid':'thyroid','Isosorbide':'isosorbide'}
out={}
for r in csv.DictReader(open('/home/frost/label-audit/expand/universe_top300_2024.csv')):
    if not 101<=int(r['rank'])<=150: continue
    n=names.get(r['drug'],r['drug'].lower())
    d=json.loads(get('https://dailymed.nlm.nih.gov/dailymed/services/v2/spls.json?drug_name='+urllib.parse.quote(n)+'&pagesize=100'))
    out[r['rank']]=(n,d['metadata']['total_elements'],d['metadata']['total_pages'])
    print(r['rank'],n,out[r['rank']][1:],flush=True)
json.dump(out,open('/home/frost/ls3tools/counts.json','w'))
