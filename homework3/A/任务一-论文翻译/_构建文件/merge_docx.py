# -*- coding: utf-8 -*-
"""Merge the section .docx files of the paper translation into one document.

The first file is the base: its page setup, cover page and front matter are
kept.  Every following file contributes only the body of its own section:

  * paragraphs before the first heading that matches --start-re
    (default: something like "3 集合演算") are dropped, so the title pages,
    translator notes and glossaries of the individual parts do not leak in;
  * everything from a paragraph starting with --stop-text (default "附：") is
    dropped, so the internal proof-reading appendices stay out;
  * a page break is inserted before each appended section.

Limitation: pictures (and real footnotes) of the appended files are *not*
carried over, because they live in per-file package relationships.  The script
reports how many drawings it skipped.  If a section contains figures (for
example 图 2 in 第 5 节), do the final merge in Word instead:
插入 > 对象 > 文件中的文字, which keeps pictures and footnotes.

Usage
-----
    python merge_docx.py merged.docx base.docx other1.docx other2.docx ...

Then export the merged .docx to PDF (Word: 文件 > 导出 > 创建 PDF).
"""

import argparse
import copy
import re
import sys

from docx import Document
from docx.enum.text import WD_BREAK
from docx.oxml.ns import qn


def para_text(el):
    if el.tag != qn("w:p"):
        return ""
    return "".join(node.text or "" for node in el.iter(qn("w:t")))


def is_heading(el):
    """A paragraph that looks like a section heading (outline level or bold)."""
    if el.tag != qn("w:p"):
        return False
    ppr = el.find(qn("w:pPr"))
    if ppr is not None:
        style = ppr.find(qn("w:pStyle"))
        if style is not None:
            val = (style.get(qn("w:val")) or "").lower()
            if "heading" in val or val in ("1", "2", "3"):
                return True
        if ppr.find(qn("w:outlineLvl")) is not None:
            return True
    return False


def body_elements(doc):
    body = doc.element.body
    return [el for el in body.iterchildren()
            if el.tag in (qn("w:p"), qn("w:tbl"))]


def trim_section(els, start_re, stop_text):
    """Drop the front matter and the internal appendix of one section."""
    start = None
    if start_re is not None:
        for i, el in enumerate(els):
            text = para_text(el).strip()
            if text and start_re.search(text) and is_heading(el):
                start = i
                break
        if start is None:
            for i, el in enumerate(els):
                text = para_text(el).strip()
                if text and start_re.search(text) and len(text) < 40:
                    start = i
                    break
    if start is None:
        start = 0

    out = []
    for el in els[start:]:
        text = para_text(el).strip()
        if el.tag == qn("w:p") and text.startswith(stop_text):
            break
        out.append(el)
    return out


def count_drawings(els):
    return sum(1 for el in els for _ in el.iter(qn("w:drawing")))


def merge(out_path, paths, start_re, stop_text):
    base = Document(paths[0])
    body = base.element.body
    sectpr = body.find(qn("w:sectPr"))

    def insert(el):
        if sectpr is not None:
            sectpr.addprevious(el)
        else:
            body.append(el)

    # drop trailing empty paragraphs of the base body
    for _ in range(2):
        tail = body[-2] if sectpr is not None else body[-1]
        if tail.tag == qn("w:p") and not para_text(tail).strip():
            body.remove(tail)

    print(f"{'base':<28} {paths[0]}  ({len(body_elements(base))} elements)")
    total_pics = count_drawings(body_elements(base))

    for path in paths[1:]:
        src = Document(path)
        els = body_elements(src)
        kept = trim_section(els, start_re, stop_text)
        pics = count_drawings(kept)
        total_pics += pics

        p = base.add_paragraph()
        p.add_run().add_break(WD_BREAK.PAGE)
        for el in kept:
            insert(copy.deepcopy(el))

        note = f"kept {len(kept)}/{len(els)} elements"
        if pics:
            note += f", {pics} picture(s) NOT copied"
        print(f"{'append':<28} {path}  ({note})")

    base.save(out_path)
    print("merged:", out_path)
    if total_pics:
        print(f"NOTE: {total_pics} picture(s) in the merged body; if any of "
              f"them belongs to an appended section, re-insert it in Word.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("parts", nargs="+")
    ap.add_argument("--start-re", default=r"^\s*\d+\s+\S",
                    help="regex of the heading that starts a section")
    ap.add_argument("--stop-text", default="附：",
                    help="paragraph prefix that ends a section")
    args = ap.parse_args()
    merge(args.out, args.parts, re.compile(args.start_re), args.stop_text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
