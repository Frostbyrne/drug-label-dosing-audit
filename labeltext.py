"""Convert ingest/fetch.py section records into the text convention extract/facts.py expects.

ingest/ (labels.jsonl.gz) and extract/spl_text.py flatten SPL differently:

  ingest                                   spl_text.py / facts.py expectation
  ---------------------------------------  ----------------------------------------------
  one entry per (sub)section, title apart  one text per top-level section, headings inline
  "[TABLE]" ... "[/TABLE]" block markers    rows only (a non-row line closes the table)
  "Caption: X" line inside the block       caption is the prose line just before the rows
                                           ("Table N: ..." is recognised as a caption unit)
  cell "[footnote: text]" inline           "*" in the cell, "* text" line after the table
  "Footer: text" line                      "* text" line after the table
  rowspan repeated, colspan = empty cells  "^" / "<" markers (empty cells are equivalent)
  rows of only empty cells (spacer rows)   (none)
  sup/sub as "^x" / "_x" ("m^2", "CL_cr")  inline ("m2", "CLcr"); footnote marks as "*"

`label_sections(rec)` returns [{"section", "title", "text", "kind", "tags", "root"}] where
"text" is the converted text of one top-level section (with its subsections).  The
converted text is what facts.py offsets index into; prose is unchanged byte-for-byte
except for the sup/sub normalisation, table rows keep their " | " cell order.
"""
from __future__ import annotations

import re

_FN_RE = re.compile(r"\s*\[footnote:\s*(.*?)\]\s*(?=\||$)")
_SUP_M2 = re.compile(r"m\s?\^\s?2(?![0-9])")
_SUP_FOOT = re.compile(r"\^(?:[a-z](?:\s?,\s?[a-z])*|[*†‡§¶#]+|\d{1,2}(?=\s|$|[|,.;)]))(?![A-Za-z0-9])")
_SUB = re.compile(r"(?<=[A-Za-z])_(?=[A-Za-z0-9])")
_TABLE_CAP_RE = re.compile(r"(?i)^table\s+\d+[A-Za-z]?\s*[.:]?\s")

SKIP_KINDS = {"how_supplied", "dosage_forms_and_strengths"}


_DASHES = str.maketrans({"─": "–", "−": "–", "‐": "–", "‑": "–", "˗": "–", "‒": "–", "˂": "<", "˃": ">", "\u00ad": None})
_SUP_M2_GLUED = re.compile(r"m\s?\^\s?2(?=[A-Za-z])")
_SUP_FOOT_GLUED = re.compile(r"\^(?:[a-z]|\d{1,2}|\([^)\s]{1,2}\))(?=[A-Z])")
_SUP_PAREN = re.compile(r"\^\([^)\s]{1,2}\)")


def norm_inline(s: str) -> str:
    s = s.translate(_DASHES)
    s = _SUP_M2_GLUED.sub("m2 ", s)
    s = _SUP_FOOT_GLUED.sub("* ", s)
    s = _SUP_PAREN.sub("*", s)
    s = _SUP_M2.sub("m2", s)
    # "10^3" / "x10^9" etc. are kept; footnote letter/symbol marks become "*"
    s = _SUP_FOOT.sub("*", s)
    s = _SUB.sub("", s)
    return s


def _convert_table(lines: list[str]) -> list[str]:
    """lines: the content between [TABLE] and [/TABLE]."""
    cap, rows, notes = None, [], []
    for ln in lines:
        st = ln.strip()
        if st.startswith("Caption:"):
            cap = st[len("Caption:"):].strip()
            continue
        if st.startswith("Footer:"):
            notes.append(st[len("Footer:"):].strip())
            continue
        if "|" not in st:
            if st:
                notes.append(st)
            continue
        fns = []

        def _fn(m):
            fns.append(m.group(1).strip())
            return "*"
        st2 = _FN_RE.sub(_fn, st)
        notes += fns
        cells = [c.strip() for c in st2.strip().strip("|").split("|")]
        if not any(c for c in cells):
            continue        # spacer row
        rows.append(" | ".join(cells) if len(cells) > 1 else cells[0] + " |")
    out = []
    if cap:
        out.append(cap if _TABLE_CAP_RE.match(cap) else "Table 0: " + cap)
    out += [norm_inline(r) for r in rows]
    out += ["* " + norm_inline(n) for n in notes]
    out.append("")
    return out


_BULLET_ONLY = re.compile(r"^\s*(?:[-•●▪◦]\s*)+$")
_GLUED_SENT = re.compile(r"(?<=[a-z0-9\)\]]\.)(?=[A-Z][a-z])")


def convert_text(text: str, prev_line_is_caption: bool = False) -> str:
    out = []
    # list markers emitted on their own lines ("-", "•") are attached to the item they mark, so the
    # item is not mistaken for a heading ("Children 4 to 6 years: 0.3 mg to 1.8 mg daily")
    raw = text.split("\n")
    lines, pend = [], False
    for ln in raw:
        if _BULLET_ONLY.match(ln):
            pend = True
            continue
        if pend and ln.strip():
            ln = "- " + ln.lstrip()
            pend = False
        lines.append(ln)
    i = 0
    while i < len(lines):
        ln = lines[i]
        if ln.strip() == "[TABLE]":
            j = i + 1
            while j < len(lines) and lines[j].strip() != "[/TABLE]":
                j += 1
            tbl = _convert_table(lines[i + 1:j])
            if out and out[-1].strip() == "":
                out.pop()
            out += tbl
            i = j + 1
            continue
        ln = _GLUED_SENT.sub(" ", norm_inline(ln))   # "...(2.4)].Oseltamivir" -> "...(2.4)]. Oseltamivir"
        # a sentence broken across lines ("... 30 to 45 mL/minute/1.73 m2 is not" / "recommended."):
        # rejoin when the previous prose line does not end a sentence and this one starts lowercase
        if out and ln[:1].islower() and out[-1].strip() and " | " not in out[-1] and \
                not out[-1].rstrip().endswith((".", ":", ";", "!", "?")) and not out[-1].startswith("* "):
            out[-1] = out[-1].rstrip() + " " + ln.lstrip()
        else:
            out.append(ln)
        i += 1
    return "\n".join(out)


def label_sections(rec: dict, skip_kinds=SKIP_KINDS) -> list[dict]:
    """Group ingest section entries into top-level sections with inline headings."""
    secs = rec.get("sections") or []
    root_of = {}
    for i, s in enumerate(secs):
        p = s.get("parent")
        root_of[i] = i if p is None else root_of.get(p, p)
    groups: dict[int, list[int]] = {}
    for i in range(len(secs)):
        groups.setdefault(root_of[i], []).append(i)
    out = []
    for r, idxs in groups.items():
        top = secs[r]
        if top["kind"] in skip_kinds:
            continue
        parts, tags = [], set()
        for i in idxs:
            s = secs[i]
            tags |= set(s.get("tags") or [])
            if s.get("title"):
                parts.append(norm_inline(s["title"].strip()))
            if s.get("text"):
                parts.append(convert_text(s["text"]))
        txt = "\n".join(p for p in parts if p is not None)
        name = top["kind"]
        if top.get("within"):
            name = f"{name}<{top['within']}>"
        out.append({"section": name, "title": "", "text": txt, "kind": top["kind"], "tags": sorted(tags),
                    "root": r, "root_title": top.get("title") or ""})
    return out
