import hashlib, os, sys, time, json, requests, fcntl
CACHE="/home/frost/label-audit/expand/cache/screen_2"
GAP={"dailymed.nlm.nih.gov":2.1,"api.fda.gov":1.1}
S=requests.Session(); S.headers["User-Agent"]="Mozilla/5.0 (research label screening)"
def get(url, binary=False, refresh=False):
    h=hashlib.sha1(url.encode()).hexdigest()
    p=os.path.join(CACHE,h)
    if os.path.exists(p) and not refresh:
        b=open(p,"rb").read()
        return b if binary else b.decode("utf-8","replace")
    host=url.split("/")[2]
    gap=GAP.get(host,1.0)
    lock=f"/tmp/s2tools/{host}.lock"
    with open(lock,"a+") as lf:
        fcntl.flock(lf,fcntl.LOCK_EX)
        lf.seek(0); t=lf.read().strip(); last=float(t) if t else 0
        w=last+gap-time.time()
        if w>0: time.sleep(w)
        for i in range(3):
            try:
                r=S.get(url,timeout=90)
                break
            except Exception as e:
                time.sleep(5); r=None
        lf.seek(0); lf.truncate(); lf.write(str(time.time())); lf.flush()
    if r is None: raise RuntimeError("fail "+url)
    if r.status_code==200:
        open(p,"wb").write(r.content)
    else:
        sys.stderr.write(f"HTTP {r.status_code} {url}\n")
        return None
    return r.content if binary else r.text
def jget(url):
    t=get(url); return json.loads(t) if t else None
def post(url, data):
    key=url+"|"+json.dumps(data,sort_keys=True)
    h=hashlib.sha1(key.encode()).hexdigest(); p=os.path.join(CACHE,h)
    if os.path.exists(p): return open(p,encoding="utf-8",errors="replace").read()
    time.sleep(1.0)
    r=S.post(url,data=data,timeout=90)
    if r.status_code!=200:
        sys.stderr.write(f"HTTP {r.status_code} POST {url}\n"); return None
    open(p,"wb").write(r.content); return r.text
import re as _re
def strip(t):
    t=_re.sub(r'<script.*?</script>|<style.*?</style>','',t,flags=_re.S)
    t=_re.sub(r'<[^>]+>',' ',t); import html; t=html.unescape(t)
    return _re.sub(r'\s+',' ',t)
SRLC="https://www.accessdata.fda.gov/scripts/cder/safetylabelingchanges/index.cfm?event=searchResult.page"
