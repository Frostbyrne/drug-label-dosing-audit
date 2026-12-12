"""Cached, rate-limited fetcher for screening slice 3.
Usage as module: from fetch import get ; get(url, data=None) -> bytes
CLI: python3 fetch.py URL [postdata]
"""
import hashlib, os, sys, time, json, fcntl
import urllib.request, urllib.parse, urllib.error

CACHE = "/home/frost/label-audit/expand/cache/screen_3"
UA = "label-audit-screen/1.0 (research)"
MININT = {"dailymed.nlm.nih.gov": 2.05, "api.fda.gov": 1.05, "www.accessdata.fda.gov": 1.0,
          "web.archive.org": 1.5}
STAMP = "/home/frost/ls3tools/.stamp_"


def _wait(host):
    iv = MININT.get(host, 1.0)
    fn = STAMP + host
    with open(fn, "a+") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        f.seek(0)
        s = f.read().strip()
        last = float(s) if s else 0
        d = time.time() - last
        if d < iv:
            time.sleep(iv - d)
        f.seek(0); f.truncate(); f.write(str(time.time()))


def get(url, data=None, refresh=False):
    key = hashlib.sha1((url + "|" + (data or "")).encode()).hexdigest()
    p = os.path.join(CACHE, key)
    if os.path.exists(p) and not refresh:
        return open(p, "rb").read()
    host = urllib.parse.urlparse(url).netloc
    for attempt in range(4):
        _wait(host)
        req = urllib.request.Request(url, data=data.encode() if data else None,
                                     headers={"User-Agent": UA})
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                b = r.read()
            break
        except urllib.error.HTTPError as e:
            if e.code == 404:
                b = b"__404__"
                break
            if e.code in (429, 500, 502, 503, 504):
                time.sleep(5 * (attempt + 1)); continue
            raise
        except Exception:
            time.sleep(5 * (attempt + 1))
    else:
        raise RuntimeError("failed " + url)
    open(p, "wb").write(b)
    with open(os.path.join(CACHE, "index.tsv"), "a") as f:
        f.write(f"{key}\t{url}\t{data or ''}\n")
    return b


if __name__ == "__main__":
    sys.stdout.buffer.write(get(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None))
