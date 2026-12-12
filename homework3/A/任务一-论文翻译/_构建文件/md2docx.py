# -*- coding: utf-8 -*-
"""Minimal Markdown -> docx converter for the course-design translation.

Supported subset (deliberately small, enough for this project's .md files):
  * headings  #, ##, ###
  * paragraphs with **bold**, *italic*, `code`, [^n] footnote references
  * footnote definitions  [^n]: text   (rendered as real Word footnotes)
  * pipe tables (second row = separator)
  * ordered lists  1. ...
  * bullet lists   - ...
  * horizontal rule  ---
  * blockquote  > ...

Footnotes are emitted as real Word footnotes: the references in the body and a
`/word/footnotes.xml` part are written directly into the package, so no Word
automation (which can block on hidden dialogs) is needed.  Only LibreOffice is
used afterwards, to export the PDF.
"""

import os
import re
import sys
from xml.sax.saxutils import escape

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.opc.packuri import PackURI
from docx.opc.part import Part
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

CN_FONT = "宋体"
EN_FONT = "Times New Roman"
HEI = "黑体"
MONO = "Consolas"

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
FOOTNOTES_CT = ("application/vnd.openxmlformats-officedocument"
                ".wordprocessingml.footnotes+xml")

FOOTNOTE_REF = re.compile(r"\[\^(\d+)\]")
FOOTNOTE_DEF = re.compile(r"^\[\^(\d+)\]:\s*(.*)$")
INLINE = re.compile(r"(\*\*.+?\*\*|(?<!\*)\*[^*]+?\*|`[^`]*`|\[\^\d+\])")
HR = re.compile(r"^-{3,}\s*$")
ORDERED = re.compile(r"^(\d+)\.\s+(.*)$")
BULLET = re.compile(r"^[-*]\s+(.*)$")
HEADING = re.compile(r"^(#{1,4})\s+(.*)$")
TABLE_ROW = re.compile(r"^\|.*\|\s*$")
TABLE_SEP = re.compile(r"^\|[\s:|-]+\|\s*$")
DIRECTIVE = re.compile(r"^<!--\s*widths:\s*([\d.,\s]+?)\s*-->\s*$")


# ---------------------------------------------------------------- low level
def set_run_font(run, name=EN_FONT, east=CN_FONT, size=None, bold=None,
                 italic=None):
    run.font.name = name
    rpr = run._element.get_or_add_rPr()
    rpr.rFonts.set(qn("w:eastAsia"), east)
    if size is not None:
        run.font.size = Pt(size)
    if bold is not None:
        run.font.bold = bold
    if italic is not None:
        run.font.italic = italic


def add_page_number_footer(section, size=9):
    footer = section.footer
    p = footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run()
    set_run_font(run, size=size)
    fld = OxmlElement("w:fldSimple")
    fld.set(qn("w:instr"), "PAGE")
    inner = OxmlElement("w:r")
    t = OxmlElement("w:t")
    t.text = "1"
    inner.append(t)
    fld.append(inner)
    run._element.addnext(fld)


def shade(cell, fill):
    tcpr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    tcpr.append(shd)


def cell_borders(cell, color="9E9E9E", sz="4"):
    tcpr = cell._tc.get_or_add_tcPr()
    borders = OxmlElement("w:tcBorders")
    for side in ("top", "left", "bottom", "right"):
        el = OxmlElement(f"w:{side}")
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), sz)
        el.set(qn("w:color"), color)
        borders.append(el)
    tcpr.append(borders)


def no_split(row):
    trpr = row._tr.get_or_add_trPr()
    trpr.append(OxmlElement("w:cantSplit"))


def repeat_header(row):
    trpr = row._tr.get_or_add_trPr()
    trpr.append(OxmlElement("w:tblHeader"))


class Builder:
    def __init__(self, footnote_mode="sentinel", base_size=12):
        self.doc = Document()
        self.base = base_size
        self.footnote_mode = footnote_mode
        self.footnotes = {}
        self.footnote_order = []
        self._setup()

    # -------------------------------------------------------------- layout
    def _setup(self):
        sec = self.doc.sections[0]
        sec.page_width = Cm(21.0)
        sec.page_height = Cm(29.7)
        sec.top_margin = Cm(2.4)
        sec.bottom_margin = Cm(2.4)
        sec.left_margin = Cm(2.6)
        sec.right_margin = Cm(2.6)
        add_page_number_footer(sec)

        normal = self.doc.styles["Normal"]
        normal.font.name = EN_FONT
        normal.font.size = Pt(self.base)
        normal._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), CN_FONT)
        pf = normal.paragraph_format
        pf.line_spacing = 1.5
        pf.space_before = Pt(0)
        pf.space_after = Pt(0)

    # -------------------------------------------------------------- inline
    def _inline(self, par, text, size=None, bold=False, italic=False):
        size = self.base if size is None else size
        # protect escaped asterisks (project\*) from the *italic* rule
        text = text.replace("\\*", "\uF8FF")
        for tok in INLINE.split(text):
            if not tok:
                continue
            tok = tok.replace("\uF8FF", "*")
            if tok.startswith("**") and tok.endswith("**") and len(tok) > 4:
                r = par.add_run(tok[2:-2])
                set_run_font(r, size=size, bold=True, italic=italic)
            elif tok.startswith("`") and tok.endswith("`") and len(tok) > 2:
                r = par.add_run(tok[1:-1])
                set_run_font(r, name=MONO, east=CN_FONT, size=size - 1,
                             bold=bold, italic=italic)
            elif tok.startswith("[^") and tok.endswith("]"):
                num = tok[2:-1]
                if self.footnote_mode == "real":
                    r = par.add_run()
                    r.font.superscript = True
                    r.font.size = Pt(size - 2)
                    ref = OxmlElement("w:footnoteReference")
                    ref.set(qn("w:id"), num)
                    r._r.append(ref)
                else:
                    r = par.add_run(f"[{num}]")
                    set_run_font(r, size=size, bold=bold)
                    r.font.superscript = True
            elif (tok.startswith("*") and tok.endswith("*")
                  and len(tok) > 2):
                r = par.add_run(tok[1:-1])
                set_run_font(r, size=size, bold=bold, italic=True)
            else:
                r = par.add_run(tok)
                set_run_font(r, size=size, bold=bold, italic=italic)

    # -------------------------------------------------------------- blocks
    def title(self, text):
        p = self.doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(10)
        p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.line_spacing = 1.35
        r = p.add_run(text)
        set_run_font(r, name=HEI, east=HEI, size=17, bold=True)

    def subtitle(self, text):
        p = self.doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(6)
        p.paragraph_format.space_after = Pt(10)
        p.paragraph_format.line_spacing = 1.35
        r = p.add_run(text)
        set_run_font(r, name=HEI, east=HEI, size=15, bold=True)

    def heading(self, level, text):
        p = self.doc.add_paragraph()
        pf = p.paragraph_format
        pf.keep_with_next = True
        if level == 1:
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            pf.space_before = Pt(10)
            pf.space_after = Pt(8)
            size = 16
        elif level == 2:
            pf.space_before = Pt(14)
            pf.space_after = Pt(6)
            size = 14
        elif level == 3:
            pf.space_before = Pt(10)
            pf.space_after = Pt(4)
            size = 12.5
        else:
            pf.space_before = Pt(8)
            pf.space_after = Pt(3)
            size = 12
        r = p.add_run(text)
        set_run_font(r, name=HEI, east=HEI, size=size, bold=True)

    def para(self, text, indent=True, size=None, align=None, space_after=0,
             line_spacing=1.5):
        p = self.doc.add_paragraph()
        pf = p.paragraph_format
        pf.line_spacing = line_spacing
        pf.space_after = Pt(space_after)
        size = self.base if size is None else size
        if indent:
            # numbered reference entries get a hanging indent
            if re.match(r"^\[\d+\]\s", text):
                pf.left_indent = Cm(0.95)
                pf.first_line_indent = Cm(-0.95)
            else:
                pf.first_line_indent = Pt(size * 2)
        if align is not None:
            p.alignment = align
        self._inline(p, text, size=size)
        return p

    def meta(self, text):
        p = self.doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(2)
        self._inline(p, text, size=10.5)

    def rule(self):
        p = self.doc.add_paragraph()
        p.paragraph_format.space_before = Pt(6)
        p.paragraph_format.space_after = Pt(6)
        ppr = p._p.get_or_add_pPr()
        bdr = OxmlElement("w:pBdr")
        bottom = OxmlElement("w:bottom")
        bottom.set(qn("w:val"), "single")
        bottom.set(qn("w:sz"), "6")
        bottom.set(qn("w:space"), "1")
        bottom.set(qn("w:color"), "BFBFBF")
        bdr.append(bottom)
        ppr.append(bdr)

    def item(self, text, marker, size=None, level=0):
        p = self.doc.add_paragraph()
        pf = p.paragraph_format
        pf.line_spacing = 1.5
        pf.left_indent = Cm(0.74 + 0.74 * level)
        pf.first_line_indent = Cm(-0.74)
        pf.space_after = Pt(2)
        size = self.base if size is None else size
        r = p.add_run(marker)
        set_run_font(r, size=size)
        self._inline(p, text, size=size)
        return p

    def table(self, rows, size=9.5, widths=None):
        ncol = len(rows[0])
        doc = self.doc
        t = doc.add_table(rows=0, cols=ncol)
        t.style = "Table Grid"
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        t.autofit = False

        if widths and len(widths) == ncol:
            avail = 15.8
            scale = avail / sum(widths)
            widths = [w * scale for w in widths]
        else:
            # column widths from content length, normalised to text width
            widths = [0.0] * ncol
            for row in rows:
                for i, cell in enumerate(row):
                    widths[i] = max(widths[i], min(len(cell), 60))
            widths = [max(w, 8) for w in widths]
            total = sum(widths)
            avail = 15.8
            widths = [avail * w / total for w in widths]
            widths = [max(w, 1.4) for w in widths]
            scale = avail / sum(widths)
            widths = [w * scale for w in widths]

        for ri, row in enumerate(rows):
            tr = t.add_row()
            no_split(tr)
            if ri == 0:
                repeat_header(tr)
            for ci, text in enumerate(row):
                cell = tr.cells[ci]
                cell.width = Cm(widths[ci])
                p = cell.paragraphs[0]
                p.paragraph_format.space_before = Pt(1)
                p.paragraph_format.space_after = Pt(1)
                p.paragraph_format.line_spacing = 1.05
                if ri == 0:
                    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                self._inline(p, text, size=size, bold=(ri == 0))
                if ri == 0:
                    shade(cell, "EDEDED")
                cell_borders(cell)
        for ci, w in enumerate(widths):
            t.columns[ci].width = Cm(w)
        # small gap after table
        gap = doc.add_paragraph()
        gap.paragraph_format.space_after = Pt(0)
        gap.paragraph_format.line_spacing = 1.0
        r = gap.add_run("")
        set_run_font(r, size=6)

    def hrule_gap(self):
        p = self.doc.add_paragraph()
        p.paragraph_format.space_after = Pt(3)
        p.paragraph_format.line_spacing = 1.0
        r = p.add_run("")
        set_run_font(r, size=4)


# ---------------------------------------------------------------- md parse
def parse(md_text, builder):
    lines = md_text.splitlines()
    i = 0
    buf = []
    table_buf = []
    pending_widths = [None]

    def flush_para():
        nonlocal buf
        if buf:
            text = join_lines(buf)
            # metadata lines such as "**译者：** 廖敏佳" read better flush left
            flush = re.match(r"^\*\*[^*\n]{1,15}：\*\*", text)
            builder.para(text, indent=not bool(flush))
            buf = []

    def flush_table():
        nonlocal table_buf
        if table_buf:
            builder.table(table_buf, widths=pending_widths[0])
            table_buf = []
            pending_widths[0] = None

    while i < len(lines):
        raw = lines[i]
        line = raw.rstrip()
        stripped = line.strip()

        m = DIRECTIVE.match(stripped)
        if m:
            flush_para()
            flush_table()
            pending_widths[0] = [float(x) for x in
                                 re.split(r"[,\s]+", m.group(1).strip()) if x]
            i += 1
            continue

        # table block
        if TABLE_ROW.match(stripped):
            flush_para()
            if not TABLE_SEP.match(stripped):
                cells = [c.strip() for c in stripped.strip("|").split("|")]
                table_buf.append(cells)
            i += 1
            continue
        elif table_buf:
            flush_table()

        if not stripped:
            flush_para()
            i += 1
            continue

        m = FOOTNOTE_DEF.match(stripped)
        if m:
            flush_para()
            num = m.group(1)
            text = m.group(2)
            j = i + 1
            # continuation lines of a footnote definition
            while j < len(lines) and lines[j].startswith("    "):
                text += join_lines([lines[j].strip()])
                j += 1
            builder.footnotes[int(num)] = text
            builder.footnote_order.append(int(num))
            i = j
            continue

        if HR.match(stripped):
            flush_para()
            builder.rule()
            i += 1
            continue

        m = HEADING.match(stripped)
        if m:
            flush_para()
            level = len(m.group(1))
            text = m.group(2).strip()
            if level == 1 and not builder.doc.paragraphs:
                builder.title(text)
                builder._just_titled = True
            elif level == 2 and getattr(builder, "_just_titled", False):
                builder.subtitle(text)
                builder._just_titled = False
            elif level == 1:
                builder.heading(1, text)
            else:
                builder._just_titled = False
                builder.heading(level, text)
            i += 1
            continue

        m = ORDERED.match(stripped)
        if m:
            flush_para()
            builder.item(m.group(2), f"{m.group(1)}. ")
            i += 1
            continue

        m = BULLET.match(stripped)
        if m:
            flush_para()
            indent = len(line) - len(line.lstrip())
            level = 1 if indent >= 2 else 0
            builder.item(m.group(1), "·  " if level else "•  ", level=level)
            i += 1
            continue

        if stripped.startswith(">"):
            flush_para()
            builder.para(stripped.lstrip("> ").strip(), indent=False)
            i += 1
            continue

        # plain paragraph text; a line ending in two spaces is a hard break
        buf.append(line)
        i += 1

    flush_para()
    flush_table()


def join_lines(lines):
    out = ""
    for chunk in lines:
        chunk = chunk.rstrip()
        if not out:
            out = chunk
            continue
        if chunk.endswith("  "):
            out += "\n" + chunk[:-2]
        elif is_cjk(out[-1]) or is_cjk(chunk[0]):
            out += chunk
        else:
            out += " " + chunk
    return out


def is_cjk(ch):
    return "\u3000" <= ch <= "\u9fff" or "\uff00" <= ch <= "\uffef"


def _footnotes_part_xml(footnotes):
    """Build the /word/footnotes.xml body for the given {num: text} mapping."""
    run_rpr = (
        '<w:rPr><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman"'
        ' w:eastAsia="宋体" w:cs="Times New Roman"/><w:sz w:val="18"/>'
        '<w:szCs w:val="18"/></w:rPr>'
    )
    head = (
        f'<w:footnotes xmlns:w="{W_NS}">'
        '<w:footnote w:type="separator" w:id="-1"><w:p><w:pPr>'
        '<w:spacing w:after="0" w:line="240" w:lineRule="auto"/></w:pPr>'
        '<w:r><w:separator/></w:r></w:p></w:footnote>'
        '<w:footnote w:type="continuationSeparator" w:id="0"><w:p><w:pPr>'
        '<w:spacing w:after="0" w:line="240" w:lineRule="auto"/></w:pPr>'
        '<w:r><w:continuationSeparator/></w:r></w:p></w:footnote>'
    )
    body = []
    for num in sorted(footnotes):
        text = escape(footnotes[num])
        body.append(
            f'<w:footnote w:id="{num}"><w:p><w:pPr>'
            '<w:spacing w:after="0" w:line="240" w:lineRule="auto"/>'
            '<w:ind w:firstLine="0"/><w:jc w:val="left"/></w:pPr>'
            f'<w:r>{run_rpr}<w:footnoteRef/></w:r>'
            f'<w:r>{run_rpr}<w:t xml:space="preserve"> {text}</w:t></w:r>'
            '</w:p></w:footnote>'
        )
    return head + "".join(body) + "</w:footnotes>"


def attach_footnotes(doc, footnotes):
    """Add a footnotes part to the package and relate it to the document."""
    blob = _footnotes_part_xml(footnotes).encode("utf-8")
    part = Part(PackURI("/word/footnotes.xml"), FOOTNOTES_CT, blob,
                doc.part.package)
    doc.part.relate_to(part, RT.FOOTNOTES)


def build(md_path, docx_path, footnote_mode="real", base_size=12):
    with open(md_path, encoding="utf-8") as f:
        text = f.read()
    b = Builder(footnote_mode=footnote_mode, base_size=base_size)
    parse(text, b)

    if footnote_mode == "endnote" and b.footnotes:
        b.hrule_gap()
        p = b.doc.add_paragraph()
        p.paragraph_format.space_before = Pt(10)
        r = p.add_run("注释")
        set_run_font(r, name=HEI, east=HEI, size=12, bold=True)
        for num in sorted(b.footnotes):
            b.para(f"[{num}] {b.footnotes[num]}", indent=False, size=9,
                   space_after=2, line_spacing=1.2)
    elif b.footnotes:
        attach_footnotes(b.doc, b.footnotes)

    b.doc.save(docx_path)
    return b.footnotes


def main():
    if len(sys.argv) < 3:
        print("usage: md2docx.py INPUT.md OUTPUT.docx [--endnote]")
        raise SystemExit(2)
    mode = "endnote" if "--endnote" in sys.argv else "real"
    build(sys.argv[1], sys.argv[2], footnote_mode=mode)
    print("saved:", sys.argv[2])


if __name__ == "__main__":
    main()
