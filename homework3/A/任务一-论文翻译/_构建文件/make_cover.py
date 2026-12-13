# -*- coding: utf-8 -*-
"""Generate the cover page of the merged translation.

    python make_cover.py 封面.docx

The cover is a standalone .docx; merge_docx.py inserts it at the top of the
merged document.  Edit the constants below (group members, student ids,
date) before the final build.
"""

import sys

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

TITLE_CN = "一个生物学上合理的解析器"
TITLE_EN = "A Biologically Plausible Parser"
SUBTITLE = "中 文 译 文"

AUTHORS = "Daniel Mitropolsky　Michael J. Collins　Christos H. Papadimitriou"
SOURCE = "arXiv:2108.02189v1 [cs.CL], 4 Aug 2021"

COURSE = "形式语言与自动机课程设计"
TASK = "任务一 · 论文翻译"
MEMBERS = "廖敏佳　刘倪羽晗　黄爱心　刘嘉瑜　刘雅静"   # 学号待组长补
MEMBERS2 = ""
DATE = "2026 年 12 月"


def run(p, text, size, bold=False, east="宋体", latin="Times New Roman"):
    r = p.add_run(text)
    r.font.name = latin
    r.font.size = Pt(size)
    r.font.bold = bold
    r._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), east)
    return r


def line(doc, text, size, bold=False, east="宋体", before=0, after=0,
         spacing=1.3):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pf = p.paragraph_format
    pf.space_before = Pt(before)
    pf.space_after = Pt(after)
    pf.line_spacing = spacing
    run(p, text, size, bold=bold, east=east)
    return p


def rule(doc, width_pct=60):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    ppr = p._p.get_or_add_pPr()
    bdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), "8")
    bottom.set(qn("w:space"), "1")
    bottom.set(qn("w:color"), "404040")
    bdr.append(bottom)
    ppr.append(bdr)
    p.paragraph_format.space_before = Pt(18)
    p.paragraph_format.space_after = Pt(18)


def main(out):
    doc = Document()
    sec = doc.sections[0]
    sec.page_width = Cm(21.0)
    sec.page_height = Cm(29.7)
    sec.top_margin = Cm(2.6)
    sec.bottom_margin = Cm(2.4)
    sec.left_margin = Cm(2.6)
    sec.right_margin = Cm(2.6)

    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(12)
    normal._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), "宋体")

    line(doc, "", 12, before=60)
    line(doc, TITLE_CN, 24, bold=True, east="黑体", before=0, after=10,
         spacing=1.25)
    line(doc, TITLE_EN, 16, bold=True, after=6, spacing=1.25)
    line(doc, SUBTITLE, 14, bold=True, east="黑体", before=10, after=8)

    rule(doc)

    line(doc, AUTHORS, 11, after=4)
    line(doc, SOURCE, 10.5, after=4)

    line(doc, "", 12, before=90)
    line(doc, COURSE, 13, bold=True, east="黑体", after=6)
    line(doc, TASK, 12, after=8)
    line(doc, MEMBERS, 11, after=2)
    if MEMBERS2:
        line(doc, MEMBERS2, 11, after=2)
    line(doc, DATE, 11, before=10)

    doc.save(out)
    print("saved:", out)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "封面.docx")
