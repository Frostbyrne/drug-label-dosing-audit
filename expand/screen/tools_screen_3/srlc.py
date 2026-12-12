import re, html, sys, os, json
sys.path.insert(0, "/home/frost/ls3tools")
from fetch import get

BASE = "https://www.accessdata.fda.gov/scripts/cder/safetylabelingchanges/index.cfm"
# drug search term -> application numbers of interest (6-digit)
Q = {
 "warfarin": ["009218", "040616"], "valacyclovir": ["020487"], "symbicort": ["021929"],
 "norgestimate": ["019653", "019697", "021241", "075804", "200494"], "methocarbamol": ["011011", "011790"],
 "ofirmev": ["022450"], "acetaminophen": ["022450", "204957"], "diltiazem": ["018602", "020062", "020401", "021392"],
 "baclofen": ["017851", "020075"], "naproxen": ["017581", "018164", "020067", "020353"],
 "sumatriptan": ["020132"], "prednisolone": ["019157", "021959"], "esomeprazole": ["021153", "021957"],
 "mirtazapine": ["020415"], "levetiracetam": ["021035"], "norethindrone": ["017060", "016954", "018405"],
 "tadalafil": ["021368", "022332"], "nifedipine": ["019684", "020198"], "progesterone": ["019781"],
 "cyanocobalamin": [], "hydralazine": [], "azelastine": ["020114", "022203"], "sitagliptin": ["021995"],
 "glimepiride": ["020496"], "chlorthalidone": ["019574", "012283"], "oxybutynin": ["020897", "017577"],
 "pioglitazone": ["021073"], "ketoconazole": ["018533"], "irbesartan": ["020757"],
 "hydroxychloroquine": ["009768"], "bactrim": ["017377"], "sulfamethoxazole": ["017377"],
 "benzonatate": ["011210"], "nitrofurantoin": ["020064", "016620"], "isosorbide": ["020215", "020225", "012093", "019790"],
 "methylprednisolone": ["011153"], "triamterene": ["019129", "016042"], "levocetirizine": ["022064"],
 "clindamycin": ["050162"], "atomoxetine": ["021411"], "dexmethylphenidate": ["021278", "021802"],
 "methotrexate": ["008085", "011719", "208400"], "donepezil": ["020690"], "desvenlafaxine": ["021992"],
 "ropinirole": ["020658", "022008"], "clobetasol": ["019322"],
}

def text(b):
    t = b.decode("utf-8", "replace")
    t = re.sub(r"<script.*?</script>|<style.*?</style>", "", t, flags=re.S)
    t = re.sub(r"<br\s*/?>|</p>|</tr>|</h\d>|</li>|</div>", "\n", t)
    t = html.unescape(re.sub(r"<[^>]+>", " ", t))
    t = re.sub(r"[ \t\r]+", " ", t); t = re.sub(r"\n\s*\n+", "\n", t)
    return t

os.makedirs("/home/frost/ls3tools/srlc", exist_ok=True)
index = {}
for term, apps in Q.items():
    b = get(BASE + "?event=searchResult.page", f"drug_name={term}&TextSearch=Search")
    raw = b.decode("utf-8", "replace")
    rows = re.findall(r"<tr.*?</tr>", raw, flags=re.S)
    for r in rows:
        m = re.search(r"DrugNameID=(\d+)", r)
        if not m: continue
        cells = [html.unescape(re.sub(r"<[^>]+>", " ", c)).strip() for c in re.findall(r"<td.*?</td>", r, flags=re.S)]
        app = cells[2] if len(cells) > 2 else ""
        index.setdefault(term, []).append((cells[:5], m.group(1)))
        if app in apps:
            d = get(BASE + f"?event=searchdetail.page&DrugNameID={m.group(1)}")
            open(f"/home/frost/ls3tools/srlc/{term}_{app}_{m.group(1)}.txt", "w").write(text(d))
json.dump(index, open("/home/frost/ls3tools/srlc_index.json", "w"), indent=0)
for t, v in index.items():
    print(t, [(c[0], c[2]) for c, _ in v][:40])
