# -*- coding: utf-8 -*-
"""Merge the per-section .docx files of the translation into one document.

Unlike a plain body-copy merge, this one keeps the parts that live in each
file's package:

  * pictures          - image parts are cloned into the target package and the
                        r:embed / r:id relationships are remapped;
  * footnotes         - footnote bodies are appended to the target footnotes
                        part and the w:footnoteReference ids are remapped;
  * external links    - hyperlink relationships are re-created as external rels.

A JSON plan describes what to take from each file, so a section can be cut out
of a file that also contains other sections (the group's files are not in
paper order: B holds §3+§5, C holds §4+§8).

    python merge_docx.py --plan merge_plan.json

Plan format:

    {
      "base":  "A.docx",          # page setup + footnotes host (required)
      "cover": "封面.docx",        # optional, inserted at the very top
      "parts": [
        {"file": "A.docx", "start": "Abstract",  "stop": "7 Conclusion"},
        {"file": "B.docx", "start": "3 ",        "stop": "5 "},
        ...
      ],
      "page_break": true            # page break before every part but the first
    }

`start` / `stop` are plain substrings of a heading paragraph; a value wrapped
in slashes is treated as a regular expression.  `stop` is exclusive and
optional.  A part whose file equals `base` is taken from the base document
(so its footnote references stay valid).
"""

import argparse
import copy
import glob
import json
import os
import re
import sys

from docx import Document
from docx.enum.text import WD_BREAK
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.opc.packuri import PackURI
from docx.opc.part import Part
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls, qn

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"


# --------------------------------------------------------------- helpers
def para_text(el):
    if el.tag != qn("w:p"):
        return ""
    return "".join(node.text or "" for node in el.iter(qn("w:t")))


def body_children(doc):
    return [el for el in doc.element.body.iterchildren()
            if el.tag in (qn("w:p"), qn("w:tbl"))]


def matcher(spec):
    if not spec:
        return None
    if len(spec) > 1 and spec.startswith("/") and spec.endswith("/"):
        rx = re.compile(spec[1:-1])
        return lambda text: bool(rx.search(text))
    return lambda text: spec in text


def find_start(els, match):
    for i, el in enumerate(els):
        if match(para_text(el).strip()):
            return i
    return None


def find_stop(els, match, start):
    for i in range(start + 1, len(els)):
        if match(para_text(els[i]).strip()):
            return i
    return len(els)


def normalize_heading(el):
    """'3  集合演算' -> '3 集合演算' (keep the first run's formatting)."""
    if el.tag != qn("w:p"):
        return
    runs = el.findall(qn("w:r"))
    if not runs:
        return
    text = "".join(t.text or "" for r in runs for t in r.findall(qn("w:t")))
    m = re.match(r"^(\d+(?:\.\d+)*)\s{2,}(\S.*)$", text.strip())
    if not m:
        return
    fixed = f"{m.group(1)} {m.group(2)}"
    first_t = runs[0].find(qn("w:t"))
    if first_t is None:
        return
    first_t.text = fixed
    for r in runs[1:]:
        el.remove(r)


def unique_partname(dst_doc, src_partname):
    used = {str(p.partname) for p in dst_doc.part.package.iter_parts()}
    if str(src_partname) not in used:
        return src_partname
    stem, ext = os.path.splitext(str(src_partname))
    n = 1
    while True:
        candidate = f"{stem}-m{n}{ext}"
        if candidate not in used:
            return PackURI(candidate)
        n += 1


def paragraph_style(el):
    ppr = el.find(qn("w:pPr"))
    if ppr is None:
        return None
    style = ppr.find(qn("w:pStyle"))
    return style.get(qn("w:val")) if style is not None else None


def _set_ppr(el, spacing=None, ind=None, keep_next=False):
    ppr = el.find(qn("w:pPr"))
    if ppr is None:
        ppr = el.makeelement(qn("w:pPr"), {})
        el.insert(0, ppr)
    for tag in ("w:pStyle", "w:spacing", "w:ind", "w:keepNext"):
        for old in ppr.findall(qn(tag)):
            ppr.remove(old)
    if keep_next:
        ppr.append(ppr.makeelement(qn("w:keepNext"), {}))
    if spacing:
        node = ppr.makeelement(qn("w:spacing"), {})
        for k, v in spacing.items():
            node.set(qn(f"w:{k}"), str(v))
        ppr.append(node)
    if ind:
        node = ppr.makeelement(qn("w:ind"), {})
        for k, v in ind.items():
            node.set(qn(f"w:{k}"), str(v))
        ppr.append(node)


def _restyle_runs(el, size_half_points, bold, east, latin):
    for r in el.iter(qn("w:r")):
        for old in r.findall(qn("w:rPr")):
            r.remove(old)
        rpr = r.makeelement(qn("w:rPr"), {})
        fonts = rpr.makeelement(qn("w:rFonts"), {})
        fonts.set(qn("w:ascii"), latin)
        fonts.set(qn("w:hAnsi"), latin)
        fonts.set(qn("w:eastAsia"), east)
        rpr.append(fonts)
        if bold:
            rpr.append(rpr.makeelement(qn("w:b"), {}))
            rpr.append(rpr.makeelement(qn("w:bCs"), {}))
        sz = rpr.makeelement(qn("w:sz"), {})
        sz.set(qn("w:val"), str(size_half_points))
        rpr.append(sz)
        szcs = rpr.makeelement(qn("w:szCs"), {})
        szcs.set(qn("w:val"), str(size_half_points))
        rpr.append(szcs)
        r.insert(0, rpr)


def normalize_paragraph(el):
    """Re-apply this document's own look to a paragraph taken from another
    template (headings -> 黑体, body -> 宋体 12 pt with 2-character indent)."""
    style = (paragraph_style(el) or "").lower()
    if style.startswith("heading"):
        level = 1 if style.endswith("1") else 2
        if level == 1:
            _set_ppr(el, {"before": 280, "after": 120, "line": 360,
                          "lineRule": "auto"}, {"firstLine": 0},
                     keep_next=True)
            _restyle_runs(el, 28, True, "\u9ed1\u4f53", "Times New Roman")
        else:
            _set_ppr(el, {"before": 200, "after": 80, "line": 360,
                          "lineRule": "auto"}, {"firstLine": 0},
                     keep_next=True)
            _restyle_runs(el, 25, True, "\u9ed1\u4f53", "Times New Roman")
    else:
        _set_ppr(el, {"before": 0, "after": 0, "line": 360,
                      "lineRule": "auto"}, {"firstLine": 480})
        _restyle_runs(el, 24, False, "\u5b8b\u4f53", "Times New Roman")


def base_style_ids(doc):
    """Style ids defined in the target document."""
    ids = set()
    for style in doc.styles.element.findall(qn("w:style")):
        sid = style.get(qn("w:styleId"))
        if sid:
            ids.add(sid)
    return ids


def drop_missing_styles(el, valid):
    """Remove pStyle/rStyle/tblStyle references the target does not define."""
    for tag in ("w:pStyle", "w:rStyle", "w:tblStyle"):
        for node in el.iter(qn(tag)):
            if node.get(qn("w:val")) not in valid:
                parent = node.getparent()
                if parent is not None:
                    parent.remove(node)


def normalize_footnote_style(node):
    """Rebuild a copied footnote's pPr/rPr so it matches our 9 pt footnotes.

    The source files carry style ids (FootnoteText and friends) that the target
    document does not define, and their rPr children may sit in a different
    order; rebuilding both property blocks is simpler and safer than patching.
    """
    for p in node.iter(qn("w:p")):
        for old in p.findall(qn("w:pPr")):
            p.remove(old)
        ppr = p.makeelement(qn("w:pPr"), {})
        spacing = ppr.makeelement(qn("w:spacing"), {})
        spacing.set(qn("w:after"), "0")
        spacing.set(qn("w:line"), "240")
        spacing.set(qn("w:lineRule"), "auto")
        ppr.append(spacing)
        ind = ppr.makeelement(qn("w:ind"), {})
        ind.set(qn("w:firstLine"), "0")
        ppr.append(ind)
        p.insert(0, ppr)

    for r in node.iter(qn("w:r")):
        for old in r.findall(qn("w:rPr")):
            r.remove(old)
        rpr = r.makeelement(qn("w:rPr"), {})
        fonts = rpr.makeelement(qn("w:rFonts"), {})
        fonts.set(qn("w:ascii"), "Times New Roman")
        fonts.set(qn("w:hAnsi"), "Times New Roman")
        fonts.set(qn("w:eastAsia"), "\u5b8b\u4f53")
        rpr.append(fonts)
        sz = rpr.makeelement(qn("w:sz"), {})
        sz.set(qn("w:val"), "18")
        rpr.append(sz)
        szcs = rpr.makeelement(qn("w:szCs"), {})
        szcs.set(qn("w:val"), "18")
        rpr.append(szcs)
        r.insert(0, rpr)


def copy_rels(src_doc, dst_doc, el, warnings):
    """Clone image parts and re-create external links for one element tree."""
    for node in el.iter():
        for attr in ("embed", "link", "id"):
            key = qn(f"r:{attr}")
            rid = node.get(key)
            if not rid:
                continue
            try:
                rel = src_doc.part.rels[rid]
            except KeyError:
                warnings.append(f"missing relationship {rid}")
                continue
            if rel.is_external:
                new_rid = dst_doc.part.relate_to(
                    rel.target_ref, rel.reltype, is_external=True)
            elif rel.reltype == RT.IMAGE:
                src_part = rel.target_part
                part = Part(unique_partname(dst_doc, src_part.partname),
                            src_part.content_type, src_part.blob,
                            dst_doc.part.package)
                new_rid = dst_doc.part.relate_to(part, RT.IMAGE)
            else:
                # styles/numbering/etc. are not portable; leave as is
                continue
            node.set(key, new_rid)


# ------------------------------------------------------------- footnotes
def footnote_part(doc):
    for part in doc.part.package.iter_parts():
        if str(part.partname) == "/word/footnotes.xml":
            return part
    return None


def footnote_root(part):
    return parse_xml(part.blob)


def copy_footnotes(src_doc, dst_doc, els, warnings):
    """Append the footnotes referenced by `els` to the target footnotes part."""
    refs = [node for el in els for node in el.iter(qn("w:footnoteReference"))]
    if not refs:
        return 0
    src_part = footnote_part(src_doc)
    dst_part = footnote_part(dst_doc)
    if src_part is None or dst_part is None:
        warnings.append(f"{len(refs)} footnote reference(s) cannot be merged "
                        f"(source or target footnotes part missing)")
        return 0

    src_root = footnote_root(src_part)
    dst_root = footnote_root(dst_part)
    existing = [int(n.get(qn("w:id"))) for n in dst_root
                if n.get(qn("w:id")) is not None]
    next_id = max(existing) + 1 if existing else 1

    by_id = {n.get(qn("w:id")): n for n in src_root
             if n.get(qn("w:id")) is not None}
    mapped = 0
    for ref in refs:
        old = ref.get(qn("w:id"))
        node = by_id.get(old)
        if node is None:
            warnings.append(f"footnote id {old} not found in source")
            continue
        new_id = str(next_id)
        next_id += 1
        clone = copy.deepcopy(node)
        clone.set(qn("w:id"), new_id)
        normalize_footnote_style(clone)
        dst_root.append(clone)
        ref.set(qn("w:id"), new_id)
        mapped += 1

    dst_part._blob = _serialize(dst_root)
    return mapped


def _serialize(root):
    from lxml import etree
    return etree.tostring(root, xml_declaration=True, encoding="UTF-8",
                          standalone=True)


# ----------------------------------------------------------------- merge
def load_part_elements(doc, start_spec, stop_spec, warnings, label):
    els = body_children(doc)
    start = 0
    if start_spec:
        hit = find_start(els, matcher(start_spec))
        if hit is None:
            warnings.append(f"{label}: start marker {start_spec!r} not found, "
                            f"keeping from the beginning")
        else:
            start = hit
    stop = len(els)
    if stop_spec:
        hit = find_stop(els, matcher(stop_spec), start)
        stop = hit
    return els[start:stop]


def replace_in_paragraph(el, mapping, warnings):
    """Apply simple text substitutions run by run (keeps run formatting)."""
    if not mapping:
        return
    for old, new in mapping.items():
        text = para_text(el)
        if old not in text:
            continue
        hit = False
        for node in el.iter(qn("w:t")):
            if node.text and old in node.text:
                node.text = node.text.replace(old, new)
                hit = True
        if not hit:
            warnings.append(f"术语替换跨 run 未生效：{old} -> {new}"
                            f"（段落：{text[:24]}…）")


def merge(plan_path):
    with open(plan_path, encoding="utf-8") as f:
        plan = json.load(f)

    base_dir = os.path.dirname(os.path.abspath(plan_path))

    def resolve(path):
        if not path:
            return path
        full = path if os.path.isabs(path) else os.path.normpath(
            os.path.join(base_dir, path))
        if any(ch in full for ch in "*?["):
            hits = sorted(glob.glob(full))
            if not hits:
                return full
            if len(hits) > 1:
                warnings_early.append(f"通配符匹配到多个文件，取第一个：{hits[0]}")
            return hits[0]
        return full

    warnings_early = []

    plan["base"] = resolve(plan["base"])
    if plan.get("cover"):
        plan["cover"] = resolve(plan["cover"])
    plan["out"] = resolve(plan["out"])
    for spec in plan["parts"]:
        spec["file"] = resolve(spec["file"])

    base_path = plan["base"]
    base = Document(base_path)
    warnings = list(warnings_early)

    body = base.element.body
    sectpr = body.find(qn("w:sectPr"))
    base_els = body_children(base)

    cover_els = []
    if plan.get("cover"):
        cover = Document(plan["cover"])
        cover_els = [copy.deepcopy(el) for el in body_children(cover)]

    collected = []          # (elements, image_count, footnote_count, name, spec)
    for spec in plan["parts"]:
        path = spec["file"]
        if not os.path.exists(path):
            warnings.append(f"part file missing, skipped: {path}")
            continue
        if os.path.abspath(path) == os.path.abspath(base_path):
            src = base
            els = load_part_elements(src, spec.get("start"), spec.get("stop"),
                                     warnings, os.path.basename(path))
            # detach from the base body, they will be re-appended in order
            for el in els:
                if el.getparent() is not None:
                    body.remove(el)
            collected.append((els, 0, 0, os.path.basename(path), spec))
        else:
            src = Document(path)
            els = [copy.deepcopy(el) for el in
                   load_part_elements(src, spec.get("start"), spec.get("stop"),
                                      warnings, os.path.basename(path))]
            pics = 0
            valid = base_style_ids(base)
            for el in els:
                copy_rels(src, base, el, warnings)
                if spec.get("normalize"):
                    for p_el in ([el] if el.tag == qn("w:p")
                                 else el.iter(qn("w:p"))):
                        normalize_paragraph(p_el)
                drop_missing_styles(el, valid)
                pics += sum(1 for _ in el.iter(qn("w:drawing")))
            notes = copy_footnotes(src, base, els, warnings)
            collected.append((els, pics, notes, os.path.basename(path), spec))

    for el in base_els:
        if el.getparent() is not None and el not in cover_els:
            body.remove(el)

    def append(el):
        if sectpr is not None:
            sectpr.addprevious(el)
        else:
            body.append(el)

    for el in cover_els:
        append(el)

    if cover_els:
        p = base.add_paragraph()
        p.add_run().add_break(WD_BREAK.PAGE)

    replace_map = plan.get("replace", {})

    for idx, (els, pics, notes, name, spec) in enumerate(collected):
        want_break = spec.get("page_break", plan.get("page_break", True))
        if idx and want_break:
            p = base.add_paragraph()
            p.add_run().add_break(WD_BREAK.PAGE)
        for el in els:
            if el.tag == qn("w:p"):
                normalize_heading(el)
                replace_in_paragraph(el, replace_map, warnings)
            elif replace_map:
                for node in el.iter(qn("w:p")):
                    replace_in_paragraph(node, replace_map, warnings)
            append(el)
        print(f"  + {name:<28} {len(els):>4} 元素  {pics:>2} 图  "
              f"{notes:>2} 脚注")

    out = plan["out"]
    base.save(out)
    print("saved:", out)
    if warnings:
        print("\n警告：")
        for w in dict.fromkeys(warnings):
            print("  -", w)
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", required=True, help="JSON merge plan")
    args = ap.parse_args()
    return merge(args.plan)


if __name__ == "__main__":
    sys.exit(main())
