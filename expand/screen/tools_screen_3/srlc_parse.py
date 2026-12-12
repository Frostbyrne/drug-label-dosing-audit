import re, glob, os
SEC = ["Boxed Warning","Contraindications","Dosage and Administration","Warnings and Precautions","Warnings","Precautions","Drug Interactions","Use in Specific Populations","Adverse Reactions","Patient Counseling Information","Medication Guide","Patient Package Insert"]
for f in sorted(glob.glob("srlc/*.txt")):
    t = open(f).read()
    parts = re.split(r"\n\s*(\d\d/\d\d/\d{4}) \((SUPPL-\d+)\)", t)
    print("##", os.path.basename(f))
    for i in range(1, len(parts), 3):
        date, sup, body = parts[i], parts[i+1], parts[i+2]
        lines = [l.strip() for l in body.split("\n")]
        secs = [l for l in lines if l in SEC]
        flag = any(s in ("Boxed Warning","Contraindications","Dosage and Administration") for s in secs)
        kw = [k for k in ["renal","hepatic","maximum","not exceed","contraindicated","eGFR","creatinine clearance"] if re.search(k, body, re.I)]
        print(("  * " if flag else "    ")+date, sup, sorted(set(secs)), kw)
