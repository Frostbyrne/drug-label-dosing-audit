import hashlib, json, os, re, time, io, zipfile, subprocess, html
import requests
C = "/home/frost/label-audit/expand/cache/screen_1"
S = requests.Session(); S.headers["User-Agent"] = "label-research-client/1.0"
_last = {}
GAP = {"dailymed.nlm.nih.gov": 2.05, "api.fda.gov": 1.05}
def get(url, binary=False, gap=None):
    k = hashlib.sha1(url.encode()).hexdigest()
    p = os.path.join(C, k)
    if os.path.exists(p):
        b = open(p, "rb").read()
        return b if binary else b.decode("utf-8", "replace")
    host = url.split("/")[2]
    g = gap or GAP.get(host, 1.5)
    dt = time.time() - _last.get(host, 0)
    if dt < g: time.sleep(g - dt)
    for i in range(3):
        try:
            r = S.get(url, timeout=90)
            break
        except Exception as e:
            time.sleep(5); r = None
    _last[host] = time.time()
    if r is None: return None
    if r.status_code != 200:
        return None if not binary else None
    open(p, "wb").write(r.content)
    return r.content if binary else r.text
def jget(url):
    t = get(url); 
    try: return json.loads(t) if t else None
    except Exception: return None
def fda(q, limit=100):
    return jget("https://api.fda.gov/drug/drugsfda.json?search=" + q + f"&limit={limit}")
def norm(t):
    t = html.unescape(t)
    t = re.sub(r"<[^>]+>", " ", t)
    t = t.replace(" ", " ")
    return re.sub(r"\s+", " ", t)
def xmltext(b):
    if isinstance(b, bytes): b = b.decode("utf-8", "replace")
    return norm(b)
def history(setid):
    j = jget(f"https://dailymed.nlm.nih.gov/dailymed/services/v2/spls/{setid}/history.json?pagesize=100")
    return j["data"]["history"] if j else None
def version_text(setid, v):
    b = get(f"https://dailymed.nlm.nih.gov/dailymed/getFile.cfm?setid={setid}&type=zip&version={v}", binary=True)
    if not b or b[:2] != b"PK": return None
    z = zipfile.ZipFile(io.BytesIO(b))
    for n in z.namelist():
        if n.endswith(".xml"): return xmltext(z.read(n))
    return None
def current_text(setid):
    b = get(f"https://dailymed.nlm.nih.gov/dailymed/services/v2/spls/{setid}.xml", binary=True)
    return xmltext(b) if b else None
def pdftext(url):
    b = get(url, binary=True)
    if not b or b[:4] != b"%PDF": return None
    r = subprocess.run(["pdftotext", "-layout", "-", "-"], input=b, capture_output=True)
    return re.sub(r"\s+", " ", r.stdout.decode("utf-8", "replace"))
def spls(**kw):
    q = "&".join(f"{k}={requests.utils.quote(str(v))}" for k, v in kw.items())
    return jget(f"https://dailymed.nlm.nih.gov/dailymed/services/v2/spls.json?pagesize=100&{q}")
def ctx(t, pat, w=200, n=3):
    out=[]
    for m in re.finditer(pat, t, re.I):
        out.append(t[max(0,m.start()-w):m.end()+w]); 
        if len(out)>=n: break
    return out
def srlc(name):
    k = hashlib.sha1(("SRLC:"+name).encode()).hexdigest(); p=os.path.join(C,k)
    if os.path.exists(p): return open(p).read()
    time.sleep(1.5)
    r = S.post("https://www.accessdata.fda.gov/scripts/cder/safetylabelingchanges/index.cfm?event=searchResult.page", data={"drug_name": name, "TextSearch": ""}, timeout=90)
    if r.status_code!=200: return None
    open(p,"w").write(r.text); return r.text
def raw(url):
    host = url.split("/")[2]; g = GAP.get(host, 1.5)
    dt = time.time() - _last.get(host, 0)
    if dt < g: time.sleep(g - dt)
    try: r = S.get(url, timeout=120)
    except Exception: r=None
    _last[host] = time.time()
    return r.content if r is not None and r.status_code==200 else None
def version_text(setid, v):
    p=os.path.join(C, f"vt_{setid}_{v}.txt")
    if os.path.exists(p): return open(p).read() or None
    b = raw(f"https://dailymed.nlm.nih.gov/dailymed/getFile.cfm?setid={setid}&type=zip&version={v}")
    t=None
    if b and b[:2]==b"PK":
        z = zipfile.ZipFile(io.BytesIO(b))
        for n in z.namelist():
            if n.endswith(".xml"): t = xmltext(z.read(n)); break
    open(p,"w").write(t or ""); return t
def current_text(setid):
    p=os.path.join(C, f"cur_{setid}.txt")
    if os.path.exists(p): return open(p).read() or None
    b = raw(f"https://dailymed.nlm.nih.gov/dailymed/services/v2/spls/{setid}.xml")
    t = xmltext(b) if b else None
    open(p,"w").write(t or ""); return t
def pdftext(url):
    p=os.path.join(C, "pdf_"+hashlib.sha1(url.encode()).hexdigest()+".txt")
    if os.path.exists(p): return open(p).read() or None
    b = raw(url); t=None
    if b and b[:4]==b"%PDF":
        r = subprocess.run(["pdftotext", "-layout", "-", "-"], input=b, capture_output=True)
        t = re.sub(r"\s+", " ", r.stdout.decode("utf-8", "replace"))
    open(p,"w").write(t or ""); return t
def label_setids(appl):
    j = jget(f"https://api.fda.gov/drug/label.json?search=openfda.application_number:{appl}&limit=20")
    return [(r.get("set_id"), r.get("openfda",{}).get("brand_name"), r.get("openfda",{}).get("manufacturer_name"), r.get("effective_time")) for r in (j or {}).get("results",[])]

def fda_docs(appl):
    j=jget(f"https://api.fda.gov/drug/drugsfda.json?search=application_number:{appl}&limit=1")
    out=[]
    for sub in (j or {"results":[{}]})["results"][0].get("submissions",[]):
        for d in sub.get("application_docs",[]) or []:
            out.append((sub.get("submission_status_date"), sub.get("submission_type"), sub.get("submission_number"), sub.get("submission_class_code"), d.get("type"), d.get("url")))
    return sorted(out)
def fda_subs(appl):
    j=jget(f"https://api.fda.gov/drug/drugsfda.json?search=application_number:{appl}&limit=1")
    return sorted((s.get("submission_status_date"), s.get("submission_type"), s.get("submission_number"), s.get("submission_class_code"), s.get("submission_status")) for s in (j or {"results":[{}]})["results"][0].get("submissions",[]))
