import json, sys, csv, urllib.parse
sys.path.insert(0, "/home/frost/ls3tools")
from fetch import get

rows = list(csv.DictReader(open("/home/frost/label-audit/expand/universe_top300_2024.csv")))
rows = [r for r in rows if 101 <= int(r["rank"]) <= 150]
out = {}
for r in rows:
    drug = r["drug"].upper()
    ings = [x.strip() for x in drug.split(";")]
    q = "+AND+".join('products.active_ingredients.name:"%s"' % urllib.parse.quote(i) for i in ings)
    apps = []
    skip = 0
    while True:
        url = f"https://api.fda.gov/drug/drugsfda.json?search={q}&limit=100&skip={skip}"
        b = get(url)
        if b == b"__404__":
            break
        d = json.loads(b)
        apps += d["results"]
        tot = d["meta"]["results"]["total"]
        skip += 100
        if skip >= tot or skip >= 1000:
            break
    out[r["rank"]] = {"drug": r["drug"], "apps": apps}
    nanda = sum(1 for a in apps if a["application_number"].startswith("ANDA"))
    print(r["rank"], r["drug"], "apps", len(apps), "ANDA", nanda, file=sys.stderr)
json.dump(out, open("/home/frost/ls3tools/fda_apps.json", "w"))
