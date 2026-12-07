#!/usr/bin/env python3
"""
label-audit ingest: build the per-target SPL universe and extract dosing sections.

Usage:
    python3 -I fetch.py targets.csv OUTDIR [--rate 4] [--workers 4] [--limit N]
                        [--reuse PREV_labels.jsonl.gz] [--no-dailymed-list]

targets.csv columns (header required; '#' lines ignored):
    ingredient      RxNorm ingredient name (IN), e.g. "metformin"
    dose_form       RxNorm dose form (DF) name, e.g. "Oral Tablet",
                    "Extended Release Oral Tablet", "Oral Capsule"
    ob_ingredient   optional, Orange Book Ingredient value(s), '|'-separated
                    (default: the ingredient or ingredient + salt word(s), single-ingredient only)
    ob_df_route     optional, Orange Book "DF;Route" value(s), '|'-separated
                    (default: derived from dose_form, e.g. Oral Tablet -> TABLET;ORAL)

Outputs in OUTDIR:
    labels.jsonl.gz   one JSON object per SPL setid (see README.md for the schema)
    manifest.json     source-file dates, RxNav/DailyMed versions, per-target rxcuis
                      and Orange Book applications, per-setid version/date/bytes,
                      request counts, runtime, errors

Network politeness: one shared rate limiter for all hosts (default 4 req/s),
retries with exponential backoff on 429/5xx. Nothing is written to disk except
the two output files (zips and XML are inflated/parsed from the socket).
Dependencies: Python >= 3.9 stdlib + requests.
"""
import argparse
import csv
import datetime as dt
import gzip
import hashlib
import io
import json
import os
import re
import struct
import sys
import threading
import time
import zlib
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed

import requests

TOOL_VERSION = "0.1.0"
UA = "label-audit-ingest/0.1 (independent research; python-requests)"
DM = "https://dailymed.nlm.nih.gov/dailymed/services/v2"
RXNAV = "https://rxnav.nlm.nih.gov/REST"
MAPPINGS_URL = "https://dailymed-data.nlm.nih.gov/public-release-files/rxnorm_mappings.zip"
OB_URL = "https://www.fda.gov/media/76860/download"
V = "{urn:hl7-org:v3}"

# ---------------------------------------------------------------- HTTP layer


class Http:
    """requests.Session + global rate limiter + retry + accounting."""

    def __init__(self, rate):
        self.s = requests.Session()
        self.s.headers["User-Agent"] = UA
        adapter = requests.adapters.HTTPAdapter(pool_connections=8, pool_maxsize=16)
        self.s.mount("https://", adapter)
        self.min_interval = 1.0 / rate
        self.lock = threading.Lock()
        self.next_t = 0.0
        self.n_requests = 0
        self.n_bytes = 0
        self.by_kind = {}

    def _wait(self):
        with self.lock:
            now = time.monotonic()
            t = max(now, self.next_t)
            self.next_t = t + self.min_interval
            self.n_requests += 1
        if t > now:
            time.sleep(t - now)

    def get(self, url, kind, stream=False, params=None, tries=5, ok404=False):
        delay = 2.0
        for attempt in range(tries):
            self._wait()
            with self.lock:
                self.by_kind[kind] = self.by_kind.get(kind, 0) + 1
            try:
                r = self.s.get(url, params=params, stream=stream, timeout=(15, 120))
            except requests.RequestException as e:
                err = repr(e)
            else:
                if r.status_code == 200:
                    return r
                if r.status_code == 404 and ok404:
                    r.close()
                    return None
                err = f"HTTP {r.status_code}"
                r.close()
                if r.status_code not in (429, 500, 502, 503, 504):
                    raise RuntimeError(f"{url}: {err}")
            if attempt < tries - 1:
                time.sleep(delay)
                delay *= 2
        raise RuntimeError(f"{url}: giving up after {tries} tries ({err})")

    def get_json(self, url, kind, params=None, ok404=False):
        r = self.get(url, kind, params=params, ok404=ok404)
        if r is None:
            return None
        self.add_bytes(len(r.content))
        return r.json()

    def add_bytes(self, n):
        with self.lock:
            self.n_bytes += n


# ------------------------------------------------------ streaming zip reader


def iter_zip_members(resp, want):
    """Stream a zip from an HTTP response, yielding (name, info, text_line_iter)
    for members in `want`. No seeking, nothing on disk. Supports deflate (8)
    and stored (0, only when sizes are in the local header); handles data
    descriptors (flag bit 3) for deflate members."""
    src = resp.iter_content(1 << 16)
    buf = bytearray()
    state = {"done": False, "consumed": 0}

    def fill(n):
        while len(buf) < n and not state["done"]:
            try:
                chunk = next(src)
            except StopIteration:
                state["done"] = True
                break
            buf.extend(chunk)
            state["consumed"] += len(chunk)
        return len(buf) >= n

    while True:
        if not fill(30) or bytes(buf[:4]) != b"PK\x03\x04":
            return  # central directory or EOF
        (_, _, flag, method, mtime, mdate, _crc, csize, usize, nlen, xlen) = struct.unpack(
            "<IHHHHHIIIHH", bytes(buf[:30]))
        fill(30 + nlen + xlen)
        name = bytes(buf[30:30 + nlen]).decode("utf-8", "replace")
        del buf[:30 + nlen + xlen]
        dos_dt = "%04d-%02d-%02dT%02d:%02d:%02d" % (
            1980 + (mdate >> 9), (mdate >> 5) & 15, mdate & 31,
            mtime >> 11, (mtime >> 5) & 63, (mtime & 31) * 2)
        info = {"name": name, "zip_mtime": dos_dt, "usize_header": usize if not flag & 8 else None}

        def member_chunks():
            if method == 8:
                z = zlib.decompressobj(-15)
                while True:
                    if not buf and not fill(1):
                        raise IOError("truncated zip member " + name)
                    data = bytes(buf)
                    buf.clear()
                    out = z.decompress(data)
                    if out:
                        yield out
                    if z.eof:
                        buf.extend(z.unused_data)
                        break
                tail = z.flush()
                if tail:
                    yield tail
                if flag & 8:
                    fill(16)
                    if bytes(buf[:4]) == b"PK\x07\x08":
                        del buf[:16]
                    else:
                        del buf[:12]
            elif method == 0 and not flag & 8:
                left = csize
                while left:
                    if not buf and not fill(1):
                        raise IOError("truncated zip member " + name)
                    take = min(left, len(buf))
                    yield bytes(buf[:take])
                    del buf[:take]
                    left -= take
            else:
                raise IOError(f"unsupported zip member {name} method={method} flag={flag}")

        chunks = member_chunks()
        if callable(want):
            if want(name):
                yield name, info, chunks  # raw bytes
        elif name in want:
            yield name, info, _lines(chunks, want[name])
        for _ in chunks:  # drain remainder (or skip unwanted member)
            pass


def _lines(chunks, encoding):
    dec = __import__("codecs").getincrementaldecoder(encoding)("replace")
    rest = ""
    for c in chunks:
        rest += dec.decode(c)
        *lines, rest = rest.split("\n")
        for ln in lines:
            yield ln.rstrip("\r")
    rest += dec.decode(b"", final=True)
    if rest:
        yield rest


# ----------------------------------------------------------------- targets

DF_TO_OB = {
    "oral capsule": ["CAPSULE;ORAL"],
    "oral tablet": ["TABLET;ORAL", "TABLET, FILM COATED;ORAL"],
    "chewable tablet": ["TABLET, CHEWABLE;ORAL"],
    "disintegrating oral tablet": ["TABLET, ORALLY DISINTEGRATING;ORAL"],
    "extended release oral tablet": ["TABLET, EXTENDED RELEASE;ORAL", "TABLET, FILM COATED, EXTENDED RELEASE;ORAL"],
    "extended release oral capsule": ["CAPSULE, EXTENDED RELEASE;ORAL"],
    "delayed release oral tablet": ["TABLET, DELAYED RELEASE;ORAL"],
    "delayed release oral capsule": ["CAPSULE, DELAYED RELEASE;ORAL"],
    "oral solution": ["SOLUTION;ORAL"],
    "oral suspension": ["SUSPENSION;ORAL", "FOR SUSPENSION;ORAL"],
    "injectable solution": ["INJECTABLE;INJECTION", "SOLUTION;INTRAVENOUS"],
}


def read_targets(path):
    rows = []
    with open(path, newline="") as f:
        lines = [ln for ln in f if ln.strip() and not ln.lstrip().startswith("#")]
    for r in csv.DictReader(lines):
        r = {k.strip(): (v or "").strip() for k, v in r.items() if k}
        ing, df = r["ingredient"], r["dose_form"]
        ob_df = r.get("ob_df_route") or ""
        ob_df = [x.strip().upper() for x in ob_df.split("|") if x.strip()] or DF_TO_OB.get(df.lower())
        if not ob_df:
            raise SystemExit(f"targets: no default Orange Book DF;Route for '{df}', give ob_df_route")
        ob_ing = [x.strip().upper() for x in (r.get("ob_ingredient") or "").split("|") if x.strip()]
        rows.append({"key": f"{ing}|{df}", "ingredient": ing, "dose_form": df,
                     "ob_df_route": ob_df, "ob_ingredient": ob_ing})
    return rows


def rxstring_regex(ingredient, dose_form):
    # SCD/SBD strings: "[24 HR ]<ingredient>[ salt words] <num> <UNIT>[/<UNIT>] <Dose Form>[ [Brand]]"
    ing = re.escape(ingredient.lower())
    df = re.escape(dose_form.lower())
    return re.compile(
        rf"^(?:\d+ hr )?{ing}(?: [a-z][a-z\-]*)* [\d.,]+ [a-z]+(?:/[a-z0-9.]+)? {df}(?: \[[^\]]+\])?$")


def resolve_rxnorm(http, t):
    """ingredient + dose form -> IN, SCDF, SCD and SBD rxcuis via RxNav."""
    d = http.get_json(f"{RXNAV}/rxcui.json", "rxnav", params={"name": t["ingredient"], "search": 0})
    ins = (d.get("idGroup") or {}).get("rxnormId") or []
    if not ins:
        raise RuntimeError(f"RxNav: no IN for {t['ingredient']}")
    in_rx = ins[0]
    want_scdf = f"{t['ingredient']} {t['dose_form']}".lower()
    d = http.get_json(f"{RXNAV}/rxcui/{in_rx}/related.json", "rxnav", params={"tty": "SCDF"})
    scdf = [p for g in d["relatedGroup"].get("conceptGroup", []) for p in g.get("conceptProperties", [])
            if p["name"].lower() == want_scdf]
    out = {"in_rxcui": in_rx, "scdf": None, "concepts": {}}
    if not scdf:
        return out  # fall back to RXSTRING regex only
    out["scdf"] = {"rxcui": scdf[0]["rxcui"], "name": scdf[0]["name"]}
    d = http.get_json(f"{RXNAV}/rxcui/{scdf[0]['rxcui']}/related.json", "rxnav", params={"tty": "SCD SBD"})
    for g in d["relatedGroup"].get("conceptGroup", []):
        for p in g.get("conceptProperties", []):
            out["concepts"][p["rxcui"]] = {"tty": p["tty"], "name": p["name"]}
    for rx, c in list(out["concepts"].items()):
        if c["tty"] != "SCD":
            continue
        d = http.get_json(f"{RXNAV}/rxcui/{rx}/related.json", "rxnav", params={"tty": "SBD"})
        for g in d["relatedGroup"].get("conceptGroup", []):
            for p in g.get("conceptProperties", []):
                out["concepts"].setdefault(p["rxcui"], {"tty": p["tty"], "name": p["name"]})
    return out


# ------------------------------------------------------------ source files


def load_mappings(http, targets):
    """Stream rxnorm_mappings.zip; keep rows whose RXCUI is a target concept or
    whose RXSTRING matches a target regex. Returns {target_key: {setid: info}}."""
    rx_to_t, rgx = {}, []
    for t in targets:
        for rx in t["rx"]["concepts"]:
            rx_to_t.setdefault(rx, set()).add(t["key"])
        rgx.append((t["key"], rxstring_regex(t["ingredient"], t["dose_form"])))
    r = http.get(MAPPINGS_URL, "mappings", stream=True)
    meta = {"url": MAPPINGS_URL, "last_modified": r.headers.get("Last-Modified"),
            "etag": r.headers.get("ETag"), "content_length": int(r.headers.get("Content-Length") or 0)}
    out = {t["key"]: {} for t in targets}
    n = 0
    for name, info, lines in iter_zip_members(r, {"rxnorm_mappings.txt": "utf-8"}):
        meta.update(info)
        header = next(lines)
        assert header.startswith("SETID|SPL_VERSION|RXCUI"), header
        for ln in lines:
            n += 1
            p = ln.split("|")
            if len(p) < 5:
                continue
            setid, ver, rx, s, tty = p[:5]
            hits = set(rx_to_t.get(rx, ()))
            low = s.lower()
            for k, rg in rgx:
                if rg.match(low):
                    hits.add(k)
            for k in hits:
                e = out[k].setdefault(setid, {"mapping_version": int(ver), "rxcuis": {}})
                how = "rxnav" if k in rx_to_t.get(rx, ()) else "rxstring"
                e["rxcuis"].setdefault(rx, {"str": s, "tty": [], "how": how})
                if tty not in e["rxcuis"][rx]["tty"]:
                    e["rxcuis"][rx]["tty"].append(tty)
    r.close()
    http.add_bytes(meta["content_length"])
    meta["rows"] = n
    return out, meta


def load_orange_book(http, targets):
    r = http.get(OB_URL, "orange_book", stream=True)
    cd = r.headers.get("Content-Disposition", "")
    m = re.search(r'filename="?([^";]+)', cd)
    meta = {"url": OB_URL, "filename": m.group(1) if m else None,
            "last_modified": r.headers.get("Last-Modified"),
            "content_length": int(r.headers.get("Content-Length") or 0)}
    out = {t["key"]: {} for t in targets}
    for name, info, lines in iter_zip_members(r, {"products.txt": "latin-1"}):
        meta["products_txt"] = info
        hdr = next(lines).split("~")
        for ln in lines:
            p = ln.split("~")
            if len(p) != len(hdr):
                continue
            row = dict(zip(hdr, p))
            ing = row["Ingredient"].upper()
            for t in targets:
                if row["DF;Route"].upper() not in t["ob_df_route"]:
                    continue
                if t["ob_ingredient"]:
                    ok = ing in t["ob_ingredient"]
                else:
                    base = t["ingredient"].upper()
                    ok = ";" not in ing and (ing == base or ing.startswith(base + " "))
                if not ok:
                    continue
                key = ("NDA" if row["Appl_Type"] == "N" else "ANDA") + row["Appl_No"]
                a = out[t["key"]].setdefault(key, {
                    "appl_type": row["Appl_Type"], "appl_no": row["Appl_No"],
                    "ob_ingredient": row["Ingredient"], "df_route": row["DF;Route"],
                    "trade_name": row["Trade_Name"], "applicant": row["Applicant_Full_Name"],
                    "products": []})
                a["products"].append({"strength": row["Strength"], "product_no": row["Product_No"],
                                      "te_code": row["TE_Code"], "approval_date": row["Approval_Date"],
                                      "rld": row["RLD"] == "Yes", "rs": row["RS"] == "Yes",
                                      "type": row["Type"]})
    r.close()
    http.add_bytes(meta["content_length"])
    for apps in out.values():
        for a in apps.values():
            ps = a["products"]
            a["rld"] = any(p["rld"] for p in ps)
            a["rs"] = any(p["rs"] for p in ps)
            a["marketed"] = any(p["type"] in ("RX", "OTC") for p in ps)
            a["te_codes"] = sorted({p["te_code"] for p in ps if p["te_code"]})
    return out, meta


def dailymed_list(http, rxcuis):
    """setid -> {spl_version, published_date, title} for setids linked to rxcuis."""
    res, db_date = {}, None
    for rx in sorted(rxcuis):
        page = 1
        while True:
            d = http.get_json(f"{DM}/spls.json", "dailymed_list",
                              params={"rxcui": rx, "pagesize": 100, "page": page})
            md = d.get("metadata", {})
            db_date = md.get("db_published_date", db_date)
            for x in d.get("data", []):
                e = res.setdefault(x["setid"], {"spl_version": x["spl_version"],
                                                "published_date": x["published_date"],
                                                "title": x["title"], "rxcuis": []})
                e["rxcuis"].append(rx)
            if str(md.get("next_page")) in ("null", "None", "") or page >= int(md.get("total_pages") or 1):
                break
            page += 1
    return res, db_date


# ---------------------------------------------------------------- SPL XML

SECTION_KINDS = {
    "34068-7": "dosage_and_administration",
    "43678-2": "dosage_forms_and_strengths",
    "43684-0": "use_in_specific_populations",
    "34081-0": "pediatric_use",
    "34082-8": "geriatric_use",
}
TITLE_KINDS = [  # used when the LOINC code is missing/unclassified (common in generics, non-PLR)
    (re.compile(r"^\W*(\d+(\.\d+)*\W*)?dosage\s+(and|&)\s+administration\b", re.I), "dosage_and_administration"),
    (re.compile(r"^\W*(\d+(\.\d+)*\W*)?dosage\s+forms?\s+(and|&)\s+strengths?\b", re.I), "dosage_forms_and_strengths"),
    (re.compile(r"^\W*(\d+(\.\d+)*\W*)?use\s+in\s+specific\s+populations\b", re.I), "use_in_specific_populations"),
    (re.compile(r"^\W*(\d+(\.\d+)*\W*)?pediatric\s+use\b", re.I), "pediatric_use"),
    (re.compile(r"^\W*(\d+(\.\d+)*\W*)?geriatric\s+use\b", re.I), "geriatric_use"),
]
RENAL_T = re.compile(r"\b(renal|kidney|creatinine|dialysis|hemodialysis)\b", re.I)
HEPAT_T = re.compile(r"\b(hepatic|liver)\b", re.I)
PED_T = re.compile(r"\b(pediatric\w*|paediatric\w*|children|child|infants?|neonat\w*|adolescents?)\b", re.I)
GER_T = re.compile(r"\b(geriatric\w*|elderly|older)\b", re.I)
IMPAIR_T = re.compile(r"\b(impair\w*|insufficien\w*|failure|disease|dysfunction|function|patients)\b", re.I)
HOW_SUPPLIED = "34069-5"
# Use-in-specific-populations subsections that carry no dosing content; skipped
# unless --keep-pregnancy (pregnancy, teratogenic effects, nonteratogenic effects,
# labor & delivery, nursing mothers, lactation, females & males of reproductive potential)
NON_DOSING_USP = {"42228-7", "34077-8", "34078-6", "34079-0", "34080-2", "77290-5", "77291-3"}
NON_DOSING_TITLE = re.compile(r"^\W*(\d+(\.\d+)*\W*)?(pregnancy|lactation|nursing mothers|labor and delivery|"
                              r"females and males|teratogenic|nonteratogenic|risk summary)\b", re.I)
KEEP_PREGNANCY = False
PLR_MARKERS = {"43678-2", "43684-0", "43685-7"}  # DF&S, Use in Specific Populations, W&P exist only in PLR
BLOCK_TAGS = {"paragraph", "list", "table", "item", "caption", "footnote"}


WS = re.compile(r"\s+")


def _local(tag):
    return tag.rsplit("}", 1)[-1]


def _txt(e):
    return re.sub(r"\s+", " ", "".join(e.itertext())).strip() if e is not None else ""


class Flattener:
    """SPL narrative (<text>) -> plain text; tables row-wise with ' | ',
    rowspans repeated, <sup>/<sub> kept as ^x / _x, highlights excerpts dropped."""

    def __call__(self, e):
        out = []
        self._block(e, out)
        s = "".join(out)
        s = re.sub(r"[ \t ]+", " ", s)
        s = re.sub(r" *\n *", "\n", s)
        s = re.sub(r"(\S) ([\^_][(\w])", r"\1\2", s)  # "m ^2" -> "m^2" (whitespace before <sup>/<sub>)
        return re.sub(r"\n{3,}", "\n\n", s).strip()

    def _inline(self, e, out):
        tag = _local(e.tag)
        if tag == "br":
            out.append("\n")
        elif tag == "sup":
            t = _txt(e)
            if t:
                out.append("^" + t if re.fullmatch(r"[\w\-+.,*†‡§]{1,6}", t) else "^(" + t + ")")
        elif tag == "sub":
            t = _txt(e)
            if t:
                out.append("_" + t if re.fullmatch(r"[\w\-+.]{1,6}", t) else "_(" + t + ")")
        elif tag in ("renderMultiMedia", "observationMedia"):
            out.append(" [image] ")
        elif tag in BLOCK_TAGS:
            self._block(e, out)
        else:
            self._children(e, out)

    def _children(self, e, out):
        # source whitespace (incl. XML newlines) collapses to one space; only
        # structural breaks (paragraph, list item, table row, <br/>) become "\n"
        if e.text:
            out.append(WS.sub(" ", e.text))
        for c in e:
            self._inline(c, out)
            if c.tail:
                out.append(WS.sub(" ", c.tail))

    def _block(self, e, out):
        tag = _local(e.tag)
        if tag == "excerpt":
            return
        if tag == "table":
            self._table(e, out)
        elif tag == "list":
            out.append("\n")
            ordered = e.get("listType") == "ordered"
            i = 0
            for c in e:
                ct = _local(c.tag)
                if ct == "item":
                    i += 1
                    out.append(f"{i}. " if ordered else "- ")
                    self._children(c, out)
                    out.append("\n")
                elif ct == "caption":
                    self._children(c, out)
                    out.append("\n")
            out.append("\n")
        elif tag == "footnote":
            out.append(" [footnote: ")
            self._children(e, out)
            out.append("] ")
        else:
            if tag in ("paragraph", "caption"):
                out.append("\n")
            self._children(e, out)
            if tag in ("paragraph", "caption"):
                out.append("\n")

    def _cell(self, c):
        o = []
        self._children(c, o)
        return re.sub(r"\s+", " ", "".join(o)).strip()

    def _table(self, t, out):
        out.append("\n[TABLE]\n")
        cap = t.find(V + "caption")
        if cap is not None:
            out.append("Caption: " + self._cell(cap) + "\n")
        pending = {}  # col index -> [remaining rows, text]
        foot = []
        for part in t:
            pt = _local(part.tag)
            if pt == "tfoot":
                for tr in part.iter(V + "tr"):
                    foot.append(" | ".join(self._cell(c) for c in tr if _local(c.tag) in ("td", "th")))
                continue
            rows = part.findall(V + "tr") if pt in ("thead", "tbody") else ([part] if pt == "tr" else [])
            for tr in rows:
                cells, col = [], 0
                for c in tr:
                    if _local(c.tag) not in ("td", "th"):
                        continue
                    while col in pending:
                        cells.append(pending[col][1])
                        pending[col][0] -= 1
                        if pending[col][0] <= 0:
                            del pending[col]
                        col += 1
                    txt = self._cell(c)
                    rs = int(c.get("rowspan") or 1) if (c.get("rowspan") or "1").isdigit() else 1
                    cs = int(c.get("colspan") or 1) if (c.get("colspan") or "1").isdigit() else 1
                    for k in range(cs):
                        cells.append(txt if k == 0 else "")
                        if rs > 1:
                            pending[col] = [rs - 1, txt]
                        col += 1
                while col in pending:
                    cells.append(pending[col][1])
                    pending[col][0] -= 1
                    if pending[col][0] <= 0:
                        del pending[col]
                    col += 1
                out.append(" | ".join(cells) + "\n")
        for f in foot:
            if f.strip(" |"):
                out.append("Footer: " + f + "\n")
        out.append("[/TABLE]\n")


FLAT = Flattener()


def _title_tags(title):
    tags = []
    if RENAL_T.search(title):
        tags.append("renal")
    if HEPAT_T.search(title):
        tags.append("hepatic")
    if PED_T.search(title):
        tags.append("pediatric")
    if GER_T.search(title):
        tags.append("geriatric")
    return tags


def extract_sections(top, out, how_supplied, codes_seen):
    """Walk one top-level <section> subtree, append target sections to `out`."""

    def walk(sec, depth, inherited, parent_idx, top_title):
        code_e = sec.find(V + "code")
        code = code_e.get("code") if code_e is not None else None
        codes_seen.add(code)
        title = _txt(sec.find(V + "title"))
        kind = SECTION_KINDS.get(code)
        if kind is None and code in (None, "42229-5", "42228-7", ""):
            for rg, k in TITLE_KINDS:
                if rg.search(title):
                    kind = k
                    break
        tags = _title_tags(title)
        if kind is None:
            kind = inherited
        if (kind == "use_in_specific_populations" and not KEEP_PREGNANCY
                and (code in NON_DOSING_USP or NON_DOSING_TITLE.search(title))):
            codes_seen.add(code)
            return
        idx = parent_idx
        is_extra = False
        if kind is None and (("renal" in tags or "hepatic" in tags) and IMPAIR_T.search(title)):
            is_extra = True  # renal/hepatic subsection outside the target sections (non-PLR Precautions, 12.3 PK)
        if kind or is_extra:
            txt_e = sec.find(V + "text")
            hl = [FLAT(x) for x in sec.findall(V + "excerpt")]
            entry = {"kind": kind or "other_renal_hepatic", "tags": tags, "code": code,
                     "title": title, "depth": depth, "parent": parent_idx,
                     "text": FLAT(txt_e) if txt_e is not None else ""}
            if kind is None:
                entry["within"] = top_title
            hl = [h for h in hl if h]
            if hl:
                entry["highlights"] = "\n".join(hl)
            out.append(entry)
            idx = len(out) - 1
        if code == HOW_SUPPLIED:
            txt_e = sec.find(V + "text")
            how_supplied.append({"kind": "how_supplied", "tags": [], "code": code, "title": title,
                                 "depth": depth, "parent": None,
                                 "text": FLAT(txt_e) if txt_e is not None else ""})
        for comp in sec.findall(V + "component"):
            sub = comp.find(V + "section")
            if sub is not None:
                walk(sub, depth + 1, kind, idx if (kind or is_extra) else parent_idx, top_title)

    walk(top, 0, None, None, _txt(top.find(V + "title")))


def extract_products(sec):
    prods = []
    for subj in sec.findall(V + "subject"):
        for mp in subj.findall(V + "manufacturedProduct"):
            inner = None
            for nm in ("manufacturedProduct", "manufacturedMedicine", "manufacturedMaterial"):
                inner = mp.find(V + nm)  # manufacturedMedicine = pre-2009 SPL schema
                if inner is not None:
                    break
            if inner is None:
                continue
            p = {"ndc": (inner.find(V + "code").get("code") if inner.find(V + "code") is not None else None),
                 "name": _txt(inner.find(V + "name")),
                 "form": (inner.find(V + "formCode").get("displayName")
                          if inner.find(V + "formCode") is not None else None),
                 "generic": _txt(inner.find(f"{V}asEntityWithGeneric/{V}genericMedicine/{V}name")),
                 "active": [], "source_ndcs": [], "routes": [], "approval": None,
                 "marketing_status": None}
            for eq in inner.findall(V + "asEquivalentEntity"):
                c = eq.find(f"{V}definingMaterialKind/{V}code")
                if c is not None and c.get("code"):
                    p["source_ndcs"].append(c.get("code"))
            ings = [(i, i.get("classCode"), i.find(V + "ingredientSubstance")) for i in inner.iter(V + "ingredient")]
            ings += [(i, "LEGACY_ACTIVE", i.find(V + "activeIngredientSubstance"))
                     for i in inner.iter(V + "activeIngredient")]
            for ing, cc, sub in ings:
                if cc not in ("ACTIB", "ACTIM", "ACTIR", "LEGACY_ACTIVE"):
                    continue
                num = ing.find(f"{V}quantity/{V}numerator")
                den = ing.find(f"{V}quantity/{V}denominator")
                sname = _txt(sub.find(V + "name")) if sub is not None else ""
                sunii = sub.find(V + "code").get("code") if sub is not None and sub.find(V + "code") is not None else None
                mo = sub.find(f"{V}activeMoiety/{V}activeMoiety") if sub is not None else None
                mname = _txt(mo.find(V + "name")) if mo is not None else ""
                munii = mo.find(V + "code").get("code") if mo is not None and mo.find(V + "code") is not None else None
                ref = sub.find(f"{V}asEquivalentSubstance/{V}definingSubstance/{V}name") if sub is not None else None
                if cc == "ACTIM":
                    basis = "base"            # strength stated as active moiety
                elif cc == "ACTIR":
                    basis = "reference"       # strength stated as a reference substance
                elif munii and sunii and munii != sunii:
                    basis = "salt"            # strength stated as the salt/ester
                else:
                    basis = "base"            # substance is the moiety itself
                p["active"].append({
                    "class_code": cc, "substance": sname, "substance_unii": sunii,
                    "moiety": mname, "moiety_unii": munii, "strength_expressed_as": basis,
                    "reference_substance": _txt(ref) or None,
                    "numerator": num.get("value") if num is not None else None,
                    "numerator_unit": num.get("unit") if num is not None else None,
                    "denominator": den.get("value") if den is not None else None,
                    "denominator_unit": den.get("unit") if den is not None else None})
            for so in mp.findall(V + "subjectOf"):
                ap = so.find(V + "approval")
                if ap is not None and p["approval"] is None:
                    i, c = ap.find(V + "id"), ap.find(V + "code")
                    p["approval"] = {"id": i.get("extension") if i is not None else None,
                                     "category": c.get("displayName") if c is not None else None,
                                     "category_code": c.get("code") if c is not None else None}
                ma = so.find(V + "marketingAct")
                if ma is not None and p["marketing_status"] is None:
                    st = ma.find(V + "statusCode")
                    p["marketing_status"] = st.get("code") if st is not None else None
            for rc in mp.iter(V + "routeCode"):
                dn = rc.get("displayName")
                if dn and dn not in p["routes"]:
                    p["routes"].append(dn)
            prods.append(p)
    return prods


def parse_spl_stream(chunks):
    """Incrementally parse an SPL XML byte stream. Header elements are kept;
    each top-level body section is processed when it closes and then cleared,
    so memory is bounded by the largest top-level section."""
    parser = ET.XMLPullParser(events=("start", "end"))
    stack = []
    root = None
    doc = {"sections": [], "products": [], "how_supplied": [], "codes": set(), "performance": set()}
    nbytes = 0
    for chunk in chunks:
        nbytes += len(chunk)
        parser.feed(chunk)
        for ev, el in parser.read_events():
            if ev == "start":
                if root is None:
                    root = el
                stack.append(el)
                continue
            stack.pop()
            tag = _local(el.tag)
            # top-level body section: document/component/structuredBody/component/section
            if tag == "section" and len(stack) == 4 and _local(stack[2].tag) == "structuredBody":
                if el.find(V + "subject") is not None:
                    doc["products"].extend(extract_products(el))
                extract_sections(el, doc["sections"], doc["how_supplied"], doc["codes"])
                el.clear()
            elif tag == "code" and len(stack) >= 2 and _local(stack[-1].tag) == "actDefinition":
                if el.get("displayName"):
                    doc["performance"].add(el.get("displayName").strip().upper())
    parser.close()
    if root is None:
        raise ValueError("empty XML")
    g = lambda p: root.find(p)  # noqa: E731
    code = g(V + "code")
    org = g(f"{V}author/{V}assignedEntity/{V}representedOrganization")
    doc.update({
        "document_type": {"code": code.get("code") if code is not None else None,
                          "name": code.get("displayName") if code is not None else None},
        "document_id": g(V + "id").get("root") if g(V + "id") is not None else None,
        "setid": g(V + "setId").get("root") if g(V + "setId") is not None else None,
        "version": int(g(V + "versionNumber").get("value")) if g(V + "versionNumber") is not None else None,
        "effective_date": g(V + "effectiveTime").get("value") if g(V + "effectiveTime") is not None else None,
        "title": _txt(g(V + "title")),
        "labeler": {"name": _txt(org.find(V + "name")) if org is not None else None,
                    "duns": (org.find(V + "id").get("extension")
                             if org is not None and org.find(V + "id") is not None else None)},
        "xml_bytes": nbytes,
    })
    return doc


# ------------------------------------------------------------ per-SPL record

DOC_TYPES = {"34391-3": "RX", "34390-5": "OTC"}
KNOWN_REPACKAGERS = re.compile(
    r"bryant ranch|proficient rx|remedyrepack|a-s medication|aphena|nucare|preferred pharmaceuticals|"
    r"quality care|pd-rx|direct[_ ]?rx|northwind|henry schein|medsource|lake erie medical|"
    r"st\.? mary'?s medical|asclemed|enovachem|coupler|unit dose services|american health packaging|"
    r"major pharmaceuticals|cardinal health|mckesson|rebel distributors|denton pharma|dispensing solutions|"
    r"blenheim|altura|liberty pharmaceuticals|aidarex|clinical solutions wholesale|contract pharmacy services|"
    r"readymeds|advanced rx|golden state medical supply|physicians total care|stat rx|safecor|"
    r"medvantx|nucare|quallent|marlex|avkare|avpak|precision dose|chartwell rx", re.I)


def form_matches(spl_form, routes, dose_form):
    if not spl_form:
        return None
    f, d = spl_form.upper(), dose_form.upper()
    base_ok = any(w in f for w in ("TABLET", "CAPSULE", "SOLUTION", "SUSPENSION", "INJECTION", "CREAM",
                                   "OINTMENT", "PATCH", "SPRAY", "POWDER", "SYRUP", "ELIXIR")
                  if w in d)
    er = ("EXTENDED" in f) == ("EXTENDED RELEASE" in d)
    dr = ("DELAYED" in f) == ("DELAYED RELEASE" in d)
    chew = ("CHEWABLE" in f) == ("CHEWABLE" in d)
    odt = ("DISINTEGRATING" in f) == ("DISINTEGRATING" in d)
    route_ok = True
    if "ORAL" in d and routes:
        route_ok = "ORAL" in routes
    return bool(base_ok and er and dr and chew and odt and route_ok)


def build_record(doc, setid, tinfos, ob_by_target, dm_info):
    is_plr = bool(doc["codes"] & PLR_MARKERS)
    sections = doc["sections"]
    if not is_plr or not any(s["kind"] == "dosage_forms_and_strengths" for s in sections):
        sections = sections + doc["how_supplied"]
    apps = {}
    for p in doc["products"]:
        for t in tinfos:
            p.setdefault("target_match", {})[t["key"]] = form_matches(p["form"], p["routes"], t["dose_form"])
        ap = p.get("approval") or {}
        if ap.get("id"):
            a = apps.setdefault(ap["id"], {"id": ap["id"], "category": ap.get("category"), "ob": {}})
            for t in tinfos:
                ob = ob_by_target[t["key"]].get(ap["id"].replace(" ", "").upper())
                if ob:
                    a["ob"][t["key"]] = {k: ob[k] for k in ("appl_type", "appl_no", "applicant", "trade_name",
                                                           "df_route", "rld", "rs", "marketed", "te_codes")}
                    a["ob"][t["key"]]["strengths"] = sorted({x["strength"] for x in ob["products"]})
                    a["ob"][t["key"]]["rs_strengths"] = sorted({x["strength"] for x in ob["products"] if x["rs"]})
    roles = {}
    for t in tinfos:
        r = "no_application_in_spl"
        cats = {a["category"] for a in apps.values()}
        obs = [a["ob"].get(t["key"]) for a in apps.values() if a["ob"].get(t["key"])]
        if any(o["rld"] for o in obs):
            r = "RLD"
        elif any(o["rs"] for o in obs):
            r = "RS"
        elif "NDA AUTHORIZED GENERIC" in cats:
            r = "NDA_AUTHORIZED_GENERIC"
        elif "ANDA" in cats:
            r = "ANDA"
        elif "NDA" in cats:
            r = "NDA_non_RLD"
        elif cats:
            r = "OTHER:" + "/".join(sorted(c or "?" for c in cats))
        roles[t["key"]] = r
    perf = sorted(doc["performance"])
    src_ndcs = sorted({s for p in doc["products"] for s in p["source_ndcs"]})
    signals = []
    if src_ndcs:
        signals.append("asEquivalentEntity_source_ndc")
    if {"REPACK", "RELABEL"} & set(perf):
        signals.append("establishment_" + "_".join(sorted({"REPACK", "RELABEL"} & set(perf))).lower())
    if doc["labeler"]["name"] and KNOWN_REPACKAGERS.search(doc["labeler"]["name"]):
        signals.append("labeler_name_list")
    applicants = [o["applicant"] for a in apps.values() for o in a["ob"].values()]
    lab = re.sub(r"[^A-Z0-9 ]", " ", (doc["labeler"]["name"] or "").upper())
    stop = {"PHARMACEUTICALS", "PHARMACEUTICAL", "PHARMA", "LABORATORIES", "LABS", "INC", "LLC", "LTD",
            "LIMITED", "CO", "CORP", "USA", "US", "THE", "OF", "AND", "HOLDINGS", "GLOBAL", "PTE", "DIV"}
    lab_toks = set(lab.split()) - stop
    match = None
    if applicants:
        match = any(set(re.sub(r"[^A-Z0-9 ]", " ", ap.upper()).split()) - stop & lab_toks for ap in applicants)
    dosing_text = "\n".join(f"{s['kind']}|{s['title']}|{s['text']}" for s in sections
                            if s["kind"] != "how_supplied")
    norm = re.sub(r"\s+", " ", dosing_text).lower()
    return {
        "setid": setid,
        "version": doc["version"],
        "effective_date": doc["effective_date"],
        "published_date": (dm_info or {}).get("published_date"),
        "document_id": doc["document_id"],
        "title": doc["title"],
        "document_type": doc["document_type"],
        "product_type": DOC_TYPES.get(doc["document_type"]["code"], "OTHER"),
        "labeler": doc["labeler"],
        "targets": [t["key"] for t in tinfos],
        "role": roles,
        "applications": sorted(apps.values(), key=lambda a: a["id"]),
        "products": doc["products"],
        "format": "PLR" if is_plr else "non-PLR",
        "has_dosing_text": any(s["kind"] == "dosage_and_administration" and s["text"].strip()
                               for s in sections),
        "target_form_match": {t["key"]: any(p.get("target_match", {}).get(t["key"]) for p in doc["products"])
                              for t in tinfos},
        "labeler_matches_ob_applicant": match,
        "repackager": {"is_repackager": bool(src_ndcs) or bool({"REPACK", "RELABEL"} & set(perf)
                                                               and "MANUFACTURE" not in perf),
                       "signals": signals, "establishment_operations": perf,
                       "source_ndcs": src_ndcs, "source_setids": []},
        "sections": sections,
        "content_sha1": hashlib.sha1(norm.encode()).hexdigest(),
        "xml_bytes": doc["xml_bytes"],
        "xml_source": doc.get("source"),
    }


def _parse_from_xml(http, setid):
    r = http.get(f"{DM}/spls/{setid}.xml", "spl_xml", stream=True, ok404=True)
    if r is None:
        return None
    try:
        return parse_spl_stream(r.iter_content(1 << 16))
    finally:
        r.close()


def _parse_from_zip(http, setid):
    """Fallback: the DailyMed download zip (XML is the first member; the
    response is closed right after it, so the images are never downloaded in full)."""
    r = http.get("https://dailymed.nlm.nih.gov/dailymed/getFile.cfm", "spl_zip_fallback", stream=True,
                 params={"setid": setid, "type": "zip"}, ok404=True)
    if r is None:
        return None
    try:
        for name, info, chunks in iter_zip_members(r, lambda n: n.lower().endswith(".xml")):
            doc = parse_spl_stream(chunks)
            doc["source"] = "getFile_zip"
            return doc
        raise ValueError("no XML member in zip")
    finally:
        r.close()


def fetch_spl(http, setid, tries=3):
    """Current SPL from /services/v2/spls/<setid>.xml; on an empty/invalid body
    (seen live: HTTP 200 with a 4-byte body) fall back to the download zip."""
    last = None
    for attempt in range(tries):
        for fn in (_parse_from_xml, _parse_from_zip):
            try:
                doc = fn(http, setid)
            except (ET.ParseError, ValueError, IOError, requests.RequestException) as e:
                last = e
                continue
            if doc is None and fn is _parse_from_xml:
                return None  # 404: not on DailyMed
            if doc is not None:
                doc.setdefault("source", "services_v2_xml")
                http.add_bytes(doc["xml_bytes"])
                return doc
        time.sleep(3 * (attempt + 1))
    raise RuntimeError(f"{setid}: {last!r}")


# --------------------------------------------------------------------- main


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("targets")
    ap.add_argument("outdir")
    ap.add_argument("--rate", type=float, default=4.0, help="max requests/s across all hosts (default 4)")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--limit", type=int, default=0, help="max setids per target (testing)")
    ap.add_argument("--reuse", help="previous labels.jsonl.gz; records with unchanged version are not refetched")
    ap.add_argument("--universe-only", action="store_true",
                    help="stop after building the universe (RxNav + mappings + Orange Book [+ DailyMed list]); "
                         "no SPL XML is fetched; useful for cost estimates")
    ap.add_argument("--keep-pregnancy", action="store_true",
                    help="also keep pregnancy/lactation/reproductive subsections of section 8")
    ap.add_argument("--no-dailymed-list", action="store_true",
                    help="skip spls.json?rxcui listing (fewer requests; no published_date)")
    args = ap.parse_args()
    global KEEP_PREGNANCY
    KEEP_PREGNANCY = args.keep_pregnancy
    t0 = time.time()
    started = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    os.makedirs(args.outdir, exist_ok=True)
    http = Http(args.rate)
    log = lambda *a: print(f"[{time.time() - t0:7.1f}s]", *a, file=sys.stderr, flush=True)  # noqa: E731

    targets = read_targets(args.targets)
    rxnav_version = http.get_json(f"{RXNAV}/version.json", "rxnav")
    for t in targets:
        t["rx"] = resolve_rxnorm(http, t)
        log(f"{t['key']}: SCDF={t['rx']['scdf']} concepts={len(t['rx']['concepts'])}")

    mappings, mmeta = load_mappings(http, targets)
    log(f"rxnorm_mappings: {mmeta['rows']} rows streamed; " +
        ", ".join(f"{k}={len(v)} setids" for k, v in mappings.items()))
    ob, obmeta = load_orange_book(http, targets)
    log("orange book: " + ", ".join(f"{k}={len(v)} applications" for k, v in ob.items()))
    for t in targets:
        w = t["warnings"] = []
        if not t["rx"]["scdf"]:
            w.append("no RxNorm SCDF '<ingredient> <dose_form>' found; universe from RXSTRING regex only")
        if not ob[t["key"]]:
            w.append("no Orange Book applications matched: set ob_ingredient / ob_df_route explicitly "
                     "(combinations, comma-named ingredients, injectables)")
        elif not any(a["rld"] for a in ob[t["key"]].values()):
            w.append("Orange Book applications matched but none is RLD")
        if not mappings[t["key"]]:
            w.append("no rxnorm_mappings rows matched")
        for x in w:
            log(f"WARNING {t['key']}: {x}")

    dm, dm_db_date = {}, None
    if not args.no_dailymed_list:
        allrx = {rx for t in targets for rx in t["rx"]["concepts"]}
        dm, dm_db_date = dailymed_list(http, allrx)
        log(f"dailymed spls.json: {len(dm)} setids for {len(allrx)} rxcuis")

    # universe: setid -> targets
    universe = {}
    for t in targets:
        tset = set(mappings[t["key"]])
        tconc = set(t["rx"]["concepts"])
        tset |= {s for s, e in dm.items() if tconc & set(e["rxcuis"])}
        ids = sorted(tset)
        if args.limit:
            ids = ids[:args.limit]
        for s in ids:
            universe.setdefault(s, []).append(t)

    prev = {}
    if args.reuse and os.path.exists(args.reuse):
        with gzip.open(args.reuse, "rt") as f:
            for ln in f:
                rec = json.loads(ln)
                prev[rec["setid"]] = rec

    records, errors, reused = {}, [], 0
    todo = []
    for s, tl in universe.items():
        cur = dm.get(s, {}).get("spl_version")
        if s in prev and cur is not None and prev[s]["version"] == cur:
            records[s] = prev[s]
            reused += 1
        else:
            todo.append(s)
    if args.universe_only:
        todo = []
    log(f"universe: {len(universe)} setids; fetching {len(todo)} SPL XML (reused {reused})")

    def work(s):
        try:
            doc = fetch_spl(http, s)
        except Exception as e:  # noqa: BLE001
            raise RuntimeError(f"{s}: {e!r}") from e
        if doc is None:
            return s, None
        return s, build_record(doc, s, universe[s], ob, dm.get(s))

    done = 0
    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        futs = [ex.submit(work, s) for s in todo]
        for fu in as_completed(futs):
            done += 1
            try:
                s, rec = fu.result()
            except Exception as e:  # noqa: BLE001
                errors.append({"setid": str(e)[:36], "error": str(e)[:500]})
                continue
            if rec is None:
                errors.append({"setid": s, "error": "404 (not on DailyMed)"})
            else:
                records[s] = rec
            if done % 50 == 0:
                log(f"  {done}/{len(todo)} fetched, {http.n_requests} requests, {http.n_bytes / 1e6:.1f} MB")

    # annotate universe provenance, rxcuis, repackager source setids, duplicates
    ndc_to_setid = {}
    for s, rec in records.items():
        for p in rec["products"]:
            if p.get("ndc"):
                ndc_to_setid.setdefault(p["ndc"], set()).add(s)
    for s, rec in records.items():
        rec["rxnorm"] = {k: {"mapping_version": mappings[k][s]["mapping_version"],
                             "rxcuis": mappings[k][s]["rxcuis"]}
                         for k in rec["targets"] if s in mappings[k]}
        rec["universe_source"] = (["rxnorm_mappings"] if rec["rxnorm"] else []) + \
            (["dailymed_spls_rxcui"] if s in dm else [])
        rec["repackager"]["source_setids"] = sorted(
            {x for n in rec["repackager"]["source_ndcs"] for x in ndc_to_setid.get(n, ()) if x != s})
        if dm.get(s) and rec.get("version") != dm[s]["spl_version"]:
            rec["version_note"] = f"dailymed list says v{dm[s]['spl_version']}, xml says v{rec['version']}"
    # duplicate_of: identical dosing text and same application as an original-packager label
    orig = {}
    for s, rec in sorted(records.items()):
        if not rec["repackager"]["is_repackager"]:
            for a in rec["applications"]:
                orig.setdefault((a["id"], rec["content_sha1"]), s)
    for s, rec in records.items():
        dup = None
        if rec["repackager"]["is_repackager"]:
            for a in rec["applications"]:
                dup = dup or orig.get((a["id"], rec["content_sha1"]))
        rec["repackager"]["identical_text_original_setid"] = dup
        rec["dedup_key"] = "|".join(sorted(a["id"] for a in rec["applications"])) + "|" + rec["content_sha1"][:12]

    out_path = os.path.join(args.outdir, "labels.jsonl.gz")
    tmp = out_path + ".tmp"
    with gzip.open(tmp, "wt", compresslevel=9) as f:
        for s in sorted(records):
            f.write(json.dumps(records[s], ensure_ascii=False, separators=(",", ":")) + "\n")
    os.replace(tmp, out_path)

    tsum = []
    for t in targets:
        recs = [r for r in records.values() if t["key"] in r["targets"]]
        tsum.append({
            "key": t["key"], "ingredient": t["ingredient"], "dose_form": t["dose_form"],
            "ob_df_route": t["ob_df_route"], "ob_ingredient": t["ob_ingredient"], "rxnorm": t["rx"],
            "warnings": t["warnings"],
            "orange_book_applications": ob[t["key"]],
            "counts": {
                "setids_universe": sum(1 for s in universe if t in universe[s]),
                "setids_from_mappings": len(mappings[t["key"]]),
                "setids_from_dailymed_list": sum(1 for s, e in dm.items()
                                                 if set(t["rx"]["concepts"]) & set(e["rxcuis"])),
                "records": len(recs),
                "repackager": sum(r["repackager"]["is_repackager"] for r in recs),
                "original": sum(not r["repackager"]["is_repackager"] for r in recs),
                "distinct_applications": len({a["id"] for r in recs for a in r["applications"]}),
                "distinct_dosing_texts": len({r["content_sha1"] for r in recs}),
                "plr": sum(r["format"] == "PLR" for r in recs),
                "roles": {k: sum(1 for r in recs if r["role"].get(t["key"]) == k)
                          for k in sorted({r["role"].get(t["key"]) for r in recs})},
                "ob_rld_applications": sorted(k for k, a in ob[t["key"]].items() if a["rld"]),
                "ob_rs_applications": sorted(k for k, a in ob[t["key"]].items() if a["rs"]),
            }})
    manifest = {
        "tool": "label-audit/ingest/fetch.py", "tool_version": TOOL_VERSION,
        "started_utc": started, "runtime_s": round(time.time() - t0, 1),
        "args": {k: v for k, v in vars(args).items()},
        "sources": {"rxnorm_mappings": mmeta, "orange_book": obmeta,
                    "dailymed_db_published_date": dm_db_date, "rxnav_version": rxnav_version},
        "requests": {"total": http.n_requests, "by_kind": http.by_kind,
                     "bytes_downloaded": http.n_bytes},
        "targets": tsum,
        "spls": {s: {"version": r["version"], "effective_date": r["effective_date"],
                     "published_date": r["published_date"], "xml_bytes": r["xml_bytes"],
                     "labeler": r["labeler"]["name"]} for s, r in sorted(records.items())},
        "reused": reused, "errors": errors,
        "output": {"labels_jsonl_gz_bytes": os.path.getsize(out_path), "records": len(records)},
    }
    with open(os.path.join(args.outdir, "manifest.json"), "w") as f:
        json.dump(manifest, f, indent=1, ensure_ascii=False)
    log(f"done: {len(records)} records, {len(errors)} errors, {http.n_requests} requests, "
        f"{http.n_bytes / 1e6:.1f} MB in, {os.path.getsize(out_path) / 1e6:.2f} MB out")


if __name__ == "__main__":
    main()
