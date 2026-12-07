# -*- coding: utf-8 -*-
"""Build the Word version of the translation (Section 3 and Section 5)."""
import os
import re
from docx import Document
from docx.shared import Pt, Cm, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.dirname(HERE)
OUT = os.path.join(BASE, "第3节与第5节中文译文-刘倪羽晗.docx")

doc = Document()

# ---------- page setup ----------
sec = doc.sections[0]
sec.page_width = Cm(21.0)
sec.page_height = Cm(29.7)
sec.top_margin = Cm(2.4)
sec.bottom_margin = Cm(2.4)
sec.left_margin = Cm(2.6)
sec.right_margin = Cm(2.6)

# ---------- base style ----------
normal = doc.styles["Normal"]
normal.font.name = "Times New Roman"
normal.font.size = Pt(12)
normal._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), "宋体")
normal.paragraph_format.line_spacing = 1.5
normal.paragraph_format.space_before = Pt(0)
normal.paragraph_format.space_after = Pt(0)

TOKEN = re.compile(r"(\*\*.+?\*\*|_\{[^}]*\}|\^\{[^}]*\}|`[^`]*`)")


def style_run(run, name="Times New Roman", east="宋体", size=None, bold=None):
    run.font.name = name
    run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), east)
    if size is not None:
        run.font.size = Pt(size)
    if bold is not None:
        run.font.bold = bold


def add_inline(par, text, size=12, base_bold=False):
    """Add text with **bold**, _{sub}, ^{sup}, `code` markup."""
    for tok in TOKEN.split(text):
        if not tok:
            continue
        if tok.startswith("**") and tok.endswith("**") and len(tok) > 4:
            r = par.add_run(tok[2:-2])
            style_run(r, size=size, bold=True)
        elif tok.startswith("_{") and tok.endswith("}"):
            r = par.add_run(tok[2:-1])
            style_run(r, size=size, bold=base_bold)
            r.font.subscript = True
        elif tok.startswith("^{") and tok.endswith("}"):
            r = par.add_run(tok[2:-1])
            style_run(r, size=size, bold=base_bold)
            r.font.superscript = True
        elif tok.startswith("`") and tok.endswith("`") and len(tok) > 2:
            r = par.add_run(tok[1:-1])
            style_run(r, name="Consolas", east="宋体", size=size - 0.5, bold=base_bold)
        else:
            r = par.add_run(tok)
            style_run(r, size=size, bold=base_bold)


def body(text, indent=True, size=12, space_after=0, align=None):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.line_spacing = 1.5
    pf.space_after = Pt(space_after)
    if indent:
        pf.first_line_indent = Pt(size * 2)
    if align is not None:
        p.alignment = align
    add_inline(p, text, size=size)
    return p


def heading(text, level=1):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    if level == 1:
        pf.space_before = Pt(14)
        pf.space_after = Pt(7)
        size = 15
    else:
        pf.space_before = Pt(10)
        pf.space_after = Pt(5)
        size = 12.5
    pf.keep_with_next = True
    r = p.add_run(text)
    style_run(r, name="黑体", east="黑体", size=size, bold=True)
    return p


def continuation(text):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.left_indent = Cm(0.74)
    pf.line_spacing = 1.5
    add_inline(p, text)
    return p


def numbered(text, num):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.left_indent = Cm(0.74)
    pf.first_line_indent = Cm(-0.74)
    pf.line_spacing = 1.5
    r = p.add_run(f"{num}. ")
    style_run(r)
    add_inline(p, text)
    return p


def bullet(text):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.left_indent = Cm(0.74)
    pf.first_line_indent = Cm(-0.74)
    pf.line_spacing = 1.5
    pf.space_after = Pt(2)
    r = p.add_run("•  ")
    style_run(r)
    add_inline(p, text)
    return p


def formula(path, width_in):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(3)
    p.paragraph_format.space_after = Pt(3)
    p.add_run().add_picture(path, width=Inches(width_in))


def shade(cell, fill):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    tcPr.append(shd)


def row_cant_split(row):
    trPr = row._tr.get_or_add_trPr()
    trPr.append(OxmlElement("w:cantSplit"))


def row_repeat_header(row):
    trPr = row._tr.get_or_add_trPr()
    trPr.append(OxmlElement("w:tblHeader"))


def table(headers, rows, widths=None, font_size=10.5, center_cols=None):
    t = doc.add_table(rows=1, cols=len(headers))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    # small top/bottom cell margins
    tblPr = t._tbl.tblPr
    mar = OxmlElement("w:tblCellMar")
    for side, val in (("top", "20"), ("bottom", "20"), ("left", "80"), ("right", "80")):
        el = OxmlElement(f"w:{side}")
        el.set(qn("w:w"), val)
        el.set(qn("w:type"), "dxa")
        mar.append(el)
    tblPr.append(mar)
    row_repeat_header(t.rows[0])
    row_cant_split(t.rows[0])
    if widths:
        for i, w in enumerate(widths):
            t.columns[i].width = Cm(w)
    hdr = t.rows[0].cells
    for i, h in enumerate(headers):
        hdr[i].text = ""
        p = hdr[i].paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(1)
        add_inline(p, h, size=font_size, base_bold=True)
        shade(hdr[i], "E7E6E6")
    for row in rows:
        new_row = t.add_row()
        row_cant_split(new_row)
        cells = new_row.cells
        for i, val in enumerate(row):
            cells[i].text = ""
            p = cells[i].paragraphs[0]
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.0
            if center_cols and i in center_cols:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            add_inline(p, val, size=font_size)
            if widths:
                cells[i].width = Cm(widths[i])
    if widths:
        for i, w in enumerate(widths):
            t.columns[i].width = Cm(w)
    # spacing after table
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(2)
    return t


def algorithm_box(lines):
    t = doc.add_table(rows=1, cols=1)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    row_cant_split(t.rows[0])
    cell = t.rows[0].cells[0]
    cell.width = Cm(15.8)
    shade(cell, "F5F5F5")
    # borders
    tcPr = cell._tc.get_or_add_tcPr()
    borders = OxmlElement("w:tcBorders")
    for side in ("top", "left", "bottom", "right"):
        el = OxmlElement(f"w:{side}")
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), "6")
        el.set(qn("w:color"), "808080")
        borders.append(el)
    tcPr.append(borders)
    first = True
    for line in lines:
        p = cell.paragraphs[0] if first else cell.add_paragraph()
        first = False
        pf = p.paragraph_format
        pf.line_spacing = 1.0
        pf.space_before = Pt(0)
        pf.space_after = Pt(0)
        r = p.add_run(line if line else " ")
        style_run(r, name="Consolas", east="宋体", size=9)


def figure(path, width_in, caption):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(6)
    p.add_run().add_picture(path, width=Inches(width_in))
    cap = doc.add_paragraph()
    cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cap.paragraph_format.space_before = Pt(4)
    cap.paragraph_format.space_after = Pt(8)
    cap.paragraph_format.line_spacing = 1.15
    cap.paragraph_format.keep_together = True
    add_inline(cap, caption, size=10.5)


# ================= content =================

# title
p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_before = Pt(6)
p.paragraph_format.space_after = Pt(4)
r = p.add_run("《A Biologically Plausible Parser》")
style_run(r, name="黑体", east="黑体", size=18, bold=True)
p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_after = Pt(12)
r = p.add_run("第 3 节、第 5 节中文译文")
style_run(r, name="黑体", east="黑体", size=18, bold=True)

for line in [
    "译者：刘倪羽晗",
    "对应原文：第 3 节 The Assembly Calculus（PDF 第 4–6 页）、第 5 节 Experiments（PDF 第 8–10 页）",
    "用途：形式语言与自动机课程设计·任务一（论文翻译）",
]:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(2)
    add_inline(p, line, size=10.5)

doc.add_paragraph()

# ---------- glossary ----------
heading("术语对照（供全组统一译名）")
glossary = [
    ("Assembly Calculus (AC)", "集合演算", "按小组分工文件的用法"),
    ("assembly", "集合", "指细胞集合；首次出现时括注英文"),
    ("strong Assembly Calculus (sAC)", "强集合演算", ""),
    ("brain area", "脑区", ""),
    ("fiber", "纤维", "脑区之间的突触连接束"),
    ("excitatory / inhibitory neuron", "兴奋性 / 抑制性神经元", ""),
    ("synapse / synaptic weight", "突触 / 突触权重", ""),
    ("fire", "放电", ""),
    ("cap", "顶集", "某脑区当前放电的 k 个神经元"),
    ("projection", "投影", ""),
    ("reciprocal projection", "互投影", ""),
    ("strong project / project*", "强投影", ""),
    ("merge", "合并", ""),
    ("association", "联想", ""),
    ("inhibit / disinhibit", "抑制 / 解除抑制", ""),
    ("active area", "活跃脑区", ""),
    ("readout", "读出", ""),
    ("parser", "解析器", ""),
    ("dependency (structure / tree)", "依存（结构 / 树）", ""),
    ("hyperparameter", "超参数", ""),
    ("firing epoch", "放电周期", ""),
    ("convergence", "收敛", ""),
    ("syntactic pattern / template", "句法模式 / 模板", "原文第 5 节与第 8 节用词不一致，见文末校对记录"),
]
table(["英文", "建议译名", "说明"], glossary, widths=[4.8, 3.4, 7.4], font_size=9.5)

# ---------- section 3 ----------
heading("3  集合演算")

body("本节介绍我们的模拟器和实验中所使用的集合演算（assembly calculus, AC）版本。该版本与 Papadimitriou 等人（2020）先前工作中的 AC 几乎相同，但包含此处描述的若干细微修改。")

body("AC 是一个计算系统，旨在以风格化但生物学上合理的方式对认知功能建模，并为一个由放电神经元构成的动力系统提供高层描述与控制。系统中有 a 个脑区（brain area）A、B、…，每个脑区包含 n 个兴奋性神经元。每个脑区内的 n 个神经元由一个随机加权有向 G_{n,p} 图连接，即每一对有序神经元都独立地以相同概率 p 相连。每个突触 (i,j) 具有突触权重 w_{ij} > 0，初始化为 1，并动态变化。对于某些无序脑区对 (A,B)（A ≠ B），存在一个随机有向二部图，将 A 中的神经元与 B 中的神经元双向连接，每条可能突触同样以概率 p 存在。脑区之间的这些连接称为纤维（fiber）。综上，该动力系统是一个大型的动态加权有向图 G = (N, E)，有 a×n 个结点和随机有向加权边。")

body("事件在离散时间步中发生（可将每一步视为 20 ms）。动力系统在每一时间步 t 的状态由以下两部分组成：（a）对每个神经元 i 的一个比特 f_{i}^{t} ∈ {0,1}，表示 i 在时刻 t 是否放电；（b）E 中所有突触的权重 w_{ij}^{t}。给定时刻 t 的这一状态，时刻 t+1 的状态按如下方式计算：")

numbered("对每个神经元 i 计算其突触输入", 1)
formula(os.path.join(HERE, "f1.png"), 1.50)
continuation("即所有在时刻 t 放电的突触前神经元到 i 的权重之和。")

numbered("对每个神经元，若 i 是其所在脑区中 SI_{i}^{t} 最高的 k 个神经元之一（并列时任意打破），则 f_{i}^{t+1} = 1，即 i 在时刻 t+1 放电。", 2)

numbered("对每个突触 (i,j) ∈ E，", 3)
formula(os.path.join(HERE, "f2.png"), 1.82)
continuation("也就是说，当且仅当突触后神经元在时刻 t+1 放电、且突触前神经元在时刻 t 曾放电时，突触权重增大为原来的 1+β 倍。")

body("我们称某脑区中在时刻 t 放电的 k 个神经元所构成的集合为该脑区的**顶集**（cap）。")
body("以上就是该动力系统的方程。AC 还提供用于对该系统进行高层**控制**的命令。一个脑区可以被**抑制**（inhibit，即阻止其中神经元放电），也可以被**解除抑制**（disinhibit，若抑制当前生效则取消之）。我们还假定纤维可以被抑制（即被阻止向其他脑区传递突触输入）。在大脑中，抑制由抑制性神经元群体完成，这些群体的放电阻止其他神经元放电。事实上，可能有多个群体共同抑制一个脑区或一条纤维。我们将该命令记为 `inhibit(A, i)`，它通过兴奋名为 i 的群体来抑制 A。类似地，解除抑制是指抑制一个当前正在抑制 A 的抑制性神经元群体（如上文的 i），该操作记为 `disinhibit(A, i)`。例如，若我们先执行 `inhibit(A, i)` 与 `inhibit(A, j)`，再执行 `disinhibit(A, j)`，A 仍处于被抑制状态（因为 i 的抑制仍在）。最后，我们假定纤维 (A,B) 也可同样被抑制或解除抑制，分别记为 `inhibit((A, B), i)` 与 `disinhibit((A, B), i)`。")

body("现在定义该动力系统在时刻 t 的状态。状态包含每个神经元的放电状态、边权 w_{ij} 以及抑制信息。若脑区 A 在时刻 t 被抑制、在时刻 t′ 被解除抑制，则假定对所有 i ∈ A 及 j ∈ (t+1)…t′，都有 f_{i}^{j} = f_{i}^{t}。也就是说，放电状态在整个抑制期间保持不变。")

body("该系统的一个关键涌现性质是**集合**（assembly）。集合是同一脑区中一类特殊的神经元群，由 k 个彼此**密集互联**的神经元组成——即这 k 个神经元之间的突触远多于随机情形，且这些突触权重很高——并且已知它们在大脑中表示物体、词语、观念等。")

body("假设在时刻 0，当没有其他神经元放电时，我们对脑区 A 中固定的 k 个神经元子集 x 执行 `fire(x)`（通常这 k 个神经元对应一个集合）；并假设存在一个相邻脑区 B（通过纤维与 A 相连），其中当前没有神经元放电。由于 A 中的集合 x 在时刻 0,1,2,… 放电（并忽略其他所有脑区），它将在时刻 1,2,… 促使 B 中一个不断演化的 k 元神经元集合放电——这是一系列顶集——称这些集合为 y^{1}, y^{2}, …。在时刻 1，y^{1} 就是 B 中恰好接收到来自 x 的最大突触输入的 k 个神经元。在时刻 2，y^{2} 是 B 中从 x 与 y^{1} 的合并输入中获得最高突触输入的神经元集合——注意 x 到 y^{1} 的突触权重已经增大。若这一过程持续，Papadimitriou 等人（2020）证明，以高概率（概率空间为系统的随机连接性），序列 {y^{t}} 最终收敛到 B 中一个稳定的集合 y，称为 x 在 B 中的**投影**（projection）。")

body("AC 中还有更多高层操作（互投影、合并、联想等），它们构成一个能够执行任意空间有界计算的计算框架。这里我们只关注投影，不过会按下文所述对其进行增强。")

body("假设脑区 A 中的集合 x 按上述方式投影到脑区 B，形成新集合 y；在此过程中，B 中的神经元会反向放电到 A。很直观的是，投影之后 y 彼此密集互联，并且与 x 中的神经元之间存在密集的突触连接，这是由它的构造方式决定的。因此，若 x 再次放电，y 也会随之放电。本文还假设（我们的实验验证了这一假设）：由于 A 与 B 之间的纤维是互反的，从 y 到 x 也存在强突触连接，因此若 y 放电，x 也会在下一步放电。")

body("接下来我们定义投影操作的一种增强——它相当于一串投影操作的组合——称为**强投影**（strong projection，见算法 1）。考虑动力系统中所有未被抑制的脑区，以及包含这些脑区的所有未被抑制的纤维。这定义了一个无向图（在我们的用法中它始终是一棵树）。若一个未被抑制的脑区包含一个集合（最近在其中被激活的那个），则称其为**活跃的**（active）。现在，假设所有这些集合同时放电，通过每条未被抑制的纤维进入每个其他未被抑制的相邻脑区；这些脑区再依次放电，可能创建新的集合，并沿树向更远处放电，直到过程稳定（即同样的神经元从一步到下一步持续放电）。我们将这一系统级操作称为**强投影**（strong project 或 project*）。注意 project* 几乎只是语法糖，因为它只是缩写了一串投影操作（这些操作本来就能在 AC 模型中完成）；不过我们使用的“活跃脑区”概念是对 AC 的一个小补充。这一修改虽然很小，却简化了解析器的实现；若去掉它，则需要更多 AC 脑区、或许还需要更多时间步作为代价。")

body("我们用解析器进行的实验表明，project* 操作确实如描述那样工作——即该过程总会稳定。我们引入术语**强集合演算**（strong Assembly Calculus, sAC），指称这样的计算系统：其操作为——对任意脑区或纤维施加抑制与解除抑制，以及强投影操作 project*。不难看出，在 Papadimitriou 等人（2020）证明 AC 图灵完备的同一意义下，sAC 也是图灵完备的；不过我们并不需要这一结论。")

# algorithm caption
p = doc.add_paragraph()
p.paragraph_format.space_before = Pt(8)
p.paragraph_format.space_after = Pt(3)
p.paragraph_format.keep_with_next = True
r = p.add_run("算法 1：project* 的 AC 代码")
style_run(r, name="黑体", east="黑体", size=11, bold=True)

algorithm_box([
    "对每个脑区 A：",
    "    如果 A 中存在活跃集合 x：",
    "        对每个 i ∈ x：",
    "            f_i^1 = 1",
    "",
    "对 i = 1, …, 20：",
    "    对所有 A、所有 i ∈ A：初始化 SI_i^t = 0",
    "    对每对未被抑制的脑区 A、B：",
    "        如果纤维 (A, B) 被抑制：跳过",
    "        x = { i ∈ A : f_i^t = 1 }",
    "        对每个 j ∈ B：",
    "            SI_j^t += Σ_{i∈x, (i,j)∈E} w_ij",
    "    对每个未被抑制的脑区 A：",
    "        对每个 i ∈ A：",
    "            如果 SI_i^t ∈ top-k_{j∈A}(SI_j^t)：",
    "                f_i^{t+1} = 1",
    "            否则：",
    "                f_i^{t+1} = 0",
    "    对每对未被抑制的脑区 A、B：",
    "        如果纤维 (A, B) 被抑制：跳过",
    "        对每个 (i, j) ∈ (A × B) ∩ E：",
    "            如果 f_i^t = 1 且 f_j^{t+1} = 1：",
    "                w_ij = w_ij × (1 + β)",
])

body("在上述伪代码中，“A 中的活跃集合 x”指的是 A 中最近放电的 k 个神经元（由系统动力学，这恰好是一个集合），或者被外部激活（设为在 t = 1 时放电）的 k 个神经元集合：我们在第 4 节中用它来激活对应某个固定词的集合。")

# ---------- section 5 ----------
heading("5  实验")

body("我们用 Python 提供了该解析器的一个实现^{5}。为此，我们大幅扩展了 Papadimitriou 等人（2020）已有的 AC 模拟库（例如加入抑制机制，并使得像 LEX 这样具有固定、预定义集合的脑区成为可能）。重要的是，整个算法在最底层是通过模拟**单个神经元和突触**运行的；任何更高层的概念或结构（例如解析树本身）都只是一种抽象，完全编码在一个表示大脑的巨大图与动力系统的单神经元放电和神经元间突触权重之中。")

p = doc.add_paragraph()
p.paragraph_format.line_spacing = 1.25
p.paragraph_format.space_before = Pt(2)
p.paragraph_format.space_after = Pt(4)
add_inline(p, "[5] 模拟代码可在线获取；为保持匿名，此处不给出链接。", size=9)

body("我们提供了 200 个不同的句子，解析器均能正确解析。对每个句子，我们都给定了一个正确的目标依存结构；我们验证读出（Readout）操作对每个句子都产生该依存结构。")

body("这些句子是手工设计的，用以展示我们的解析器（以及 AC）能够处理的各种句法现象；其中包括介词短语、及物与不及物（包括既可作及物也可作不及物的动词）、副词在动词前或动词后的可选位置，以及其他若干现象。第 8 节给出了这些示例句子及其代表的句法模式。我们提醒读者：据我们所知，这是第一个在单个神经元和突触层面实现的现实解析器。")

body("被解析的 200 个句子采样自该解析器设计要处理的 10 种句法模式，词汇量为 100 个词。由于底层动力系统原则上可能以低概率出现不稳定，失败仍有可能发生，但在我们的实验中并未发生。有些句法结构是解析器目前尚不处理的，但我们相信在我们的模型中有两种实现可能：第一，语法（词动作）可以扩展以处理这些结构；更重要的是，动力系统仍会以高概率正确解析它们。这类结构的一个典型例子是句子嵌套（“the man said that...”）。关于这类扩展的更多讨论见第 6 节。")

body("在我们的模拟中，解析速度与已知的神经语言处理界限相当。在每一步中，参与的集合必须放电足够多次，以使 project* 操作稳定；我们通过模拟发现，对于模型超参数的合理设置，即使涉及多个脑区，收敛也会在 10–20 个放电周期（firing epochs）内发生。假设每秒有 50–60 个神经元脉冲（即 AC 时间步），并考虑词动作中抑制/解除抑制操作的（并行）执行需要少量额外周期，我们得到 0.2–0.5 秒/词的频率范围。")

doc.add_page_break()
figure(os.path.join(BASE, "图2-原文截图.png"), 5.7,
       "**图 2：解析器处理句子“the man saw a woman”的过程轨迹。** 每个词的动作 α_{i} 给出在对应词的预备命令（Pre-commands）与 project* 执行后解析器状态图的下方。绿色脑区和纤维箭头表示已解除抑制；红色表示已抑制。所有在 project* 之后立即活跃的集合均已画出（LEX 中的那个记为 x_{w}）。紫色虚线箭头表示已建立连接的集合：其中一个放电可激活另一个。指向 LEX 的紫色箭头仅在其被创建的那个阶段画出。绿色（○）和红色（⊘）圆圈表示后置命令（Post-commands）将要解除抑制/抑制的脑区或纤维。")

# ---------- proofreading appendix ----------
heading("附：公式、算法 1 与图 2 校对记录")
body("以下记录只用于小组内部核对，不属于译文正文；合并最终稿时请勿并入。")

heading("1. 公式核对", level=2)
table(
    ["位置", "原文公式", "译文处理", "核对结论"],
    [
        ("第 3 节，状态转移第 1 条",
         "SI_{i}^{t} = Σ_{(j,i)∈E, f_{j}^{t}=1} w_{ji}^{t}",
         "原式照录",
         "与 PDF 第 5 页逐符号一致；求和下标限定“边属于 E 且突触前 j 在 t 放电”，权重写作 w_{ji}^{t}，方向指向 i"),
        ("第 3 节，状态转移第 3 条",
         "w_{ij}^{t+1} = w_{ij}^{t}(1 + f_{i}^{t} f_{j}^{t+1} β)",
         "原式照录",
         "与 PDF 第 5 页一致；与紧随其后的文字“突触后 t+1 放电、突触前 t 放电”相符（i 为突触前，j 为突触后）"),
        ("第 3 节，抑制期间状态",
         "f_{i}^{j} = f_{i}^{t}，i ∈ A，j ∈ (t+1)…t′",
         "保留 t′ 记号",
         "与 PDF 第 5 页一致；抑制期间放电状态冻结不变"),
    ],
    widths=[3.2, 4.6, 2.4, 5.4],
    font_size=9.5,
)
body("补充：PDF 第 5 页第 3 条公式中的乘号与括号层级清楚，原文无歧义；文本提取版（.txt）把上下标拆散，不能作为校对依据，实际核对以 PDF 渲染页为准。")

heading("2. 算法 1 核对", level=2)
bullet("缩进层级与 PDF 第 6 页一致：先对每个脑区检查是否存在活跃集合并置 f_{i}^{1} = 1；随后是 i = 1,…,20 的主循环，循环体内依次为“清零 SI、计算来自未抑制纤维的输入、按 top-k 更新放电、按 Hebb 规则更新权重”四段。")
bullet("原文伪代码中 `for i = 1, …, 20` 的循环变量 i 与神经元下标 i 重名，且循环体内的时间上标 t 没有显式递增；这是原文写法，译文照录，未作技术性改写。若小组实验报告需要解释该伪代码，建议按“每轮迭代对应一个时间步”来理解，避免与下标 i 混淆。")
bullet("`top-k_{j∈A}(SI_j^t)` 保留原文记号，表示在脑区 A 的神经元集合上取 SI 最大的 k 个。")
bullet("原文第一段只对活跃集合中的神经元置 f_{i}^{1} = 1，未显式清零其余神经元；这是 project* 的调用前提，译文未增补。")

heading("3. 图 2 核对", level=2)
bullet("五个阶段依次为 the → man → saw → a → woman；每个阶段下方给出该词的动作 α，与正文“每个词先应用预备命令、再执行 project*、最后应用后置命令”的流程对应。")
bullet("图例核对：绿色脑区/纤维箭头 = 未被抑制（活动通路）；红色 = 被抑制；紫色虚线箭头 = 已建立连接的集合；指向 LEX 的紫色箭头只在建立连接的阶段出现；绿色圆圈 = 后置命令将解除抑制，红色圆圈 = 后置命令将抑制。译文标题已逐项对应。")
bullet("原文图中纤维命令写作 `disinhibit(LEX, DET), 0`、`inhibit(LEX, VERB), 0` 等形式，按第 3 节定义应为 `disinhibit((LEX, DET), i)`、`inhibit((LEX, VERB), i)`，即纤维参数需要双层括号。疑为原文制图时漏掉一层括号；若小组重绘图 2，建议统一为双层括号写法，并在图注中说明。")
bullet("第 5 节正文称 200 句“采样自 10 种句法模式”，而第 8 节称“20 个模板、每个模板 10 句，共 200 句”。两处数字不一致（10 patterns 对 20 templates），属原文自身的前后不一致。译文按第 5 节原文保留“10 种句法模式”；建议由组长在实验报告或译注中说明，避免读者误以为译文漏译。")
bullet("速度换算复核：每个 AC 时间步按 20 ms 计，10–20 个放电周期约为 0.2–0.4 s；再加上抑制/解除抑制所需的少量周期，得到原文的 0.2–0.5 秒/词，数量级自洽。")

heading("4. 其他说明", level=2)
bullet("本译文只覆盖第 3 节与第 5 节。第 4 节的图 1、第 8 节的 20 个模板表分别属黄爱心、廖敏佳的翻译范围，本译文未改动其内容，只在必要时按原文交叉引用。")
bullet("原文第 3 节无小节编号，译文保持连续行文，未自行添加小节。")
bullet("译文中的术语首次出现均括注英文，后续统一使用术语表译名；若组长统一术语时调整译名，请同步替换全文。")

doc.save(OUT)
print("saved:", OUT)
