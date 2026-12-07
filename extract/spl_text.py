"""Flatten SPL (HL7 v3) XML into dosing-relevant section texts.

Stdlib only.  Tables are flattened ROW-WISE: one table row per line, cells
joined with " | ".  This keeps band rows ("30 to 59 | 400 to 1400 | ...")
together, which is what facts.py's table parser relies on.  Column alignment
is preserved with grid markers: "<" = cell covered by a colspan from the left,
"^" = cell covered by a rowspan from above.  Table footnotes are replaced by
"*" in the cell and emitted after the table as "* <footnote text>" lines.
Headings are emitted on their own line.  <sup>/<sub> text is kept inline (so
"1.73 m<sup>2</sup>" becomes "1.73 m2"); raw newlines inside XML text nodes
are treated as spaces (some SPLs give "1.73 m 2").

Usage:
    python3 spl_text.py label.xml            # prints JSON list of sections
"""
from __future__ import annotations

import json
import re
import sys
import xml.etree.ElementTree as ET

NS = "{urn:hl7-org:v3}"

# LOINC section codes relevant to dosing.
DOSING_CODES = {
    "34068-7": "dosage_and_administration",
    "43678-2": "dosage_forms_and_strengths",
    "34070-3": "contraindications",
    "43684-0": "use_in_specific_populations",
    "34081-0": "pediatric_use",
    "34082-8": "geriatric_use",
    "34066-1": "boxed_warning",
    "43685-7": "warnings_and_cautions",
    "34084-4": "adverse_reactions",  # not dosing; not selected by default
    "42229-5": "spl_unclassified",
    "34090-1": "clinical_pharmacology",
    "43682-4": "pharmacokinetics",
}

_FOOTNOTES: list[str] = []
_ROWSPANS: list[dict] = []   # per open table: {column index: remaining rows}

# Grid markers written into flattened table rows so that columns stay aligned:
#   "<"  this cell is covered by a colspan of the cell to its LEFT
#   "^"  this cell is covered by a rowspan of the cell ABOVE
COLSPAN_MARK = "<"
ROWSPAN_MARK = "^"


def _row_cells(tr) -> list[str]:
    spans = _ROWSPANS[-1] if _ROWSPANS else {}
    cells: list[str] = []
    col = 0

    def fill_rowspans():
        nonlocal col
        while spans.get(col, 0) > 0:
            cells.append(ROWSPAN_MARK)
            spans[col] -= 1
            col += 1

    for c in tr:
        if _local(c.tag) not in ("td", "th"):
            continue
        fill_rowspans()
        buf: list[str] = []
        _render_children(c, buf, in_cell=True)
        cells.append(re.sub(r"\s+", " ", "".join(buf)).strip())
        try:
            cs = max(1, int(c.get("colspan", "1")))
        except ValueError:
            cs = 1
        try:
            rs = max(1, int(c.get("rowspan", "1")))
        except ValueError:
            rs = 1
        if rs > 1:
            for k in range(cs):
                spans[col + k] = rs - 1
        col += 1
        for _ in range(cs - 1):
            cells.append(COLSPAN_MARK)
            col += 1
    fill_rowspans()
    # strip trailing empties
    while cells and cells[-1] == "":
        cells.pop()
    if len(cells) == 1:
        cells.append("")   # keep single-cell rows recognisable as table rows ("text | ")
    return cells
_BLOCK = {"paragraph", "item", "caption", "tr", "title", "content_block"}
_WS = re.compile(r"[ \t   ]+")


def _local(tag: str) -> str:
    return tag.split("}", 1)[1] if "}" in tag else tag


def _render(el, out: list[str], in_cell: bool = False) -> None:
    """Append text of element `el` (not its tail) to `out`."""
    name = _local(el.tag)
    if name in ("section", "component") and el is not None and in_cell is False and name == "section":
        return  # nested sections handled by caller
    if name == "footnote":
        _FOOTNOTES.append(_WS.sub(" ", "".join(el.itertext())).strip())
        out.append("*")
        return
    if name == "footnoteRef":
        out.append("*")
        return
    if name == "br":
        out.append(" " if in_cell else "\n")
        return
    if name == "tr":
        cells = _row_cells(el)
        if any(c not in ("", COLSPAN_MARK, ROWSPAN_MARK) for c in cells):
            out.append("\n" + " | ".join(cells) + "\n")
        return
    if name == "table":
        saved = _FOOTNOTES[:]
        del _FOOTNOTES[:]
        _ROWSPANS.append({})
        out.append("\n")
        _render_children(el, out, in_cell)
        out.append("\n")
        _ROWSPANS.pop()
        for fn in _FOOTNOTES:
            out.append("\n* " + fn + "\n")
        _FOOTNOTES[:] = saved
        return
    block = name in _BLOCK and not in_cell
    if block:
        out.append("\n")
    if name == "item" and not in_cell:
        out.append("• ")
    _render_children(el, out, in_cell)
    if block:
        out.append("\n")


def _render_children(el, out, in_cell=False):
    # Raw newlines inside XML text nodes are layout only (e.g. "1.73 m\n<sup>2</sup>");
    # only block elements may start a new line.
    if el.text:
        out.append(el.text.replace("\n", " "))
    for ch in el:
        if _local(ch.tag) == "section":
            continue
        _render(ch, out, in_cell)
        if ch.tail:
            out.append(ch.tail.replace("\n", " "))


def _clean(s: str) -> str:
    lines = [_WS.sub(" ", ln).strip() for ln in s.split("\n")]
    out, blank = [], False
    for ln in lines:
        if not ln:
            continue
        out.append(ln)
    return "\n".join(out)


def _section_text(sec, depth=0) -> str:
    """Title + own text + descendant sections (titles on their own lines)."""
    parts = []
    title = sec.find(NS + "title")
    if title is not None:
        buf: list[str] = []
        _render_children(title, buf)
        t = _WS.sub(" ", "".join(buf)).strip()
        if t:
            parts.append(t)
    txt = sec.find(NS + "text")
    if txt is not None:
        buf = []
        _render_children(txt, buf)
        parts.append(_clean("".join(buf)))
    for comp in sec.findall(NS + "component"):
        sub = comp.find(NS + "section")
        if sub is not None:
            parts.append(_section_text(sub, depth + 1))
    return "\n".join(p for p in parts if p)


def spl_meta(root) -> dict:
    sid = root.find(NS + "setId")
    ver = root.find(NS + "versionNumber")
    eff = root.find(NS + "effectiveTime")
    did = root.find(NS + "id")
    title_el = root.find(NS + "title")
    title = ""
    if title_el is not None:
        title = _WS.sub(" ", "".join(title_el.itertext())).strip()
    return {
        "setid": sid.get("root") if sid is not None else None,
        "spl_id": did.get("root") if did is not None else None,
        "version": int(ver.get("value")) if ver is not None else None,
        "effective_time": eff.get("value") if eff is not None else None,
        "title": title,
    }


def iter_sections(root):
    """Yield (depth, code, title, element) for every section, document order."""
    def walk(el, depth):
        for comp in el.findall(NS + "component"):
            sec = comp.find(NS + "section")
            if sec is None:
                continue
            code_el = sec.find(NS + "code")
            code = code_el.get("code") if code_el is not None else None
            t = sec.find(NS + "title")
            title = _WS.sub(" ", "".join(t.itertext())).strip() if t is not None else ""
            yield depth, code, title, sec
            yield from walk(sec, depth + 1)
    body = root.find(f"{NS}component/{NS}structuredBody")
    if body is not None:
        yield from walk(body, 0)


_RENAL_HEP_TITLE = re.compile(r"\b(?:renal|kidney|hepatic|liver|pediatric|paediatric|geriatric|elderly|(?:hemo)?dialysis)\b", re.I)


def dosing_sections(xml_bytes: bytes, codes=None, split_codes=None) -> tuple[dict, list[dict]]:
    """Return (meta, sections) for the dosing-relevant parts of an SPL.

    A section is taken whole if its LOINC code is in `codes` (default: D&A,
    dosage forms/strengths, contraindications, pediatric use, geriatric use).
    Sections whose code is in `split_codes` (default: 8 Use in Specific
    Populations) are not taken whole; instead their subsections are visited.
    Any other section (any code - renal/hepatic subsections are often coded
    42229-5 "unclassified", and 8.6/8.7 have no dedicated code in many SPLs)
    is taken if its title mentions renal/hepatic/pediatric/geriatric/dialysis.
    Descendants of a taken section are not emitted separately.
    Each item: {code, section, title, parent_title, text}."""
    codes = codes or {"34068-7", "43678-2", "34070-3", "34081-0", "34082-8"}
    split_codes = split_codes or {"43684-0"}
    root = ET.fromstring(xml_bytes)
    meta = spl_meta(root)
    out = []

    def walk(el, parent_title):
        for comp in el.findall(NS + "component"):
            sec = comp.find(NS + "section")
            if sec is None:
                continue
            code_el = sec.find(NS + "code")
            code = code_el.get("code") if code_el is not None else None
            t = sec.find(NS + "title")
            title = _WS.sub(" ", "".join(t.itertext())).strip() if t is not None else ""
            if code in split_codes:
                walk(sec, title)
                continue
            if code in codes or _RENAL_HEP_TITLE.search(title or ""):
                out.append({
                    "code": code,
                    "section": DOSING_CODES.get(code, code),
                    "title": title,
                    "parent_title": parent_title,
                    "text": _section_text(sec),
                })
                continue
            walk(sec, title)

    body = root.find(f"{NS}component/{NS}structuredBody")
    if body is not None:
        walk(body, "")
    return meta, out


if __name__ == "__main__":
    with open(sys.argv[1], "rb") as fh:
        meta, secs = dosing_sections(fh.read())
    json.dump({"meta": meta, "sections": secs}, sys.stdout, ensure_ascii=False, indent=1)
