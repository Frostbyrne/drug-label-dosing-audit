import json, collections
d = json.load(open("fda_apps.json"))
for rk, v in d.items():
    drug = v["drug"].upper(); ings = sorted(x.strip() for x in drug.split(";"))
    forms = collections.Counter(); refs = []; nanda_rx = collections.Counter()
    for a in v["apps"]:
        an = a["application_number"]
        for p in a.get("products", []):
            names = sorted(i["name"].upper() for i in p.get("active_ingredients", []))
            # match exact ingredient set (allow salt names)
            if len(names) != len(ings) or not all(any(ing in n for n in names) for ing in ings):
                continue
            key = (p.get("dosage_form"), p.get("route"))
            ms = p.get("marketing_status")
            if an.startswith("ANDA") and ms in ("Prescription",):
                nanda_rx[key] += 1
            forms[key, ms] += 1
            if p.get("reference_drug") == "Yes" or p.get("reference_standard") == "Yes":
                refs.append((an, p.get("brand_name"), p.get("dosage_form"), p.get("route"), p.get("strength") if "strength" in p else [i.get("strength") for i in p["active_ingredients"]], ms, "RLD" if p.get("reference_drug")=="Yes" else "", "RS" if p.get("reference_standard")=="Yes" else "", a.get("sponsor_name")))
    print("==", rk, v["drug"])
    print("  ANDA Rx by form:", dict(nanda_rx.most_common(6)))
    seen=set()
    for r in refs:
        k=(r[0],r[2],r[6],r[7])
        if k in seen: continue
        seen.add(k); print("   ", r)
