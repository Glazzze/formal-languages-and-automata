# -*- coding: utf-8 -*-
"""Pre-merge QA for the translation .docx files.

Checks the whole set of section drafts before they are merged:

  1. which numbered section headings are present, and in which order;
  2. terminology that the group agreed on (see 术语对照表), split into
     blocking conflicts (Chinese term used inconsistently) and informational
     hits (English words inside 括号, which are intentional);
  3. appendix ("附：") paragraphs, which must NOT be merged;
  4. numbered cross references (图 n / 算法 n / 第 n 节);
  5. counts of the agreed terms per file, to spot a section that never uses
     a term the others do.

Usage:
    python qa_terms.py A.docx B.docx C.docx ...

Exit code 0 = no blocking conflict, 1 = at least one blocking conflict.
"""

import re
import sys

from docx import Document

# (label, regex, fix, why, blocking?)
RULES = [
    ("预备命令", r"预备命令", "前置命令",
     "术语表决策 7：与 post-command 的“后置命令”对称", True),
    ("装配体", r"装配体|细胞集合", "集合",
     "术语表决策 1：assembly 译“集合”", True),
    ("帽集", r"帽集|顶端集合", "顶集", "术语表：cap 译“顶集”", True),
    ("Lex 小写", r"(?<![A-Za-z])Lex(?![A-Za-z])", "LEX",
     "术语表决策 2：脑区名统一大写（括注原文拼写属允许情形）", False),
    ("readout 英文", r"(?<![A-Za-z])[Rr]eadout(?![A-Za-z(])", "读出",
     "术语表决策 3：正文用“读出”，代码函数保留 read_out()", False),
]

COUNT_TERMS = ["集合演算", "强投影", "顶集", "读出", "投影", "合并", "联想",
               "模式补全", "抑制", "解除抑制", "纤维", "脑区", "依存",
               "模板", "句法模式", "句法分析", "解析", "词库", "词表征"]

HEADING = re.compile(r"^\s*(\d+(?:\.\d+)?)\s+(\S.*)$")
XREF = re.compile(r"(图|算法|第)\s*(\d+)\s*(节|章|页)?")
PAREN = re.compile(r"（[^）]*）|\([^)]*\)")


def walk(doc):
    """Yield (text, in_table) for every non-empty paragraph."""
    for p in doc.paragraphs:
        t = p.text.strip()
        if t:
            yield t, False
    for tbl in doc.tables:
        for row in tbl.rows:
            for cell in row.cells:
                for p in cell.paragraphs:
                    t = p.text.strip()
                    if t:
                        yield t, True


def main(paths):
    texts = {}
    for path in paths:
        try:
            doc = Document(path)
        except Exception as exc:                       # noqa: BLE001
            print(f"!! 无法打开 {path}: {exc}")
            continue
        texts[path] = list(walk(doc))

    print("=" * 74)
    print("1) 小节清单（按文件出现顺序）")
    for path, items in texts.items():
        print(f"\n{path}")
        for t, in_table in items:
            if in_table:
                continue
            m = HEADING.match(t)
            if m and len(t) < 40:
                print("    ", t)
        if not any(HEADING.match(t) and len(t) < 40 for t, tb in items if not tb):
            print("     (无编号小节标题)")

    print("\n" + "=" * 74)
    print("2) 术语冲突（阻断项需在合并前改）")
    blocking = 0
    for label, pattern, fix, why, is_blocking in RULES:
        rx = re.compile(pattern)
        hits = []
        for path, items in texts.items():
            for t, in_table in items:
                probe = t if in_table else PAREN.sub("", t)
                if rx.search(probe):
                    hits.append((path, t, in_table))
        if not hits:
            continue
        tag = "阻断" if is_blocking else "提示"
        print(f"\n[{tag}] {label} -> 应作“{fix}”；{why}")
        for path, t, in_table in hits[:6]:
            where = "（表格内）" if in_table else ""
            print(f"   {path.split(chr(92))[-1]}{where}: {t[:88]}")
        if len(hits) > 6:
            print(f"   ... 共 {len(hits)} 处")
        if is_blocking:
            blocking += len(hits)

    print("\n" + "=" * 74)
    print("3) “附：”校对记录（合并时必须剔除）")
    for path, items in texts.items():
        apps = [t for t, _ in items if t.startswith("附：")]
        print(f"   {path.split(chr(92))[-1]}: {len(apps)} 处 {apps if apps else ''}")

    print("\n" + "=" * 74)
    print("4) 交叉引用（图/算法/节/页）")
    for path, items in texts.items():
        refs = {}
        for t, _ in items:
            for kind, num, unit in XREF.findall(t):
                key = f"{kind}{num}{unit}" if unit else f"{kind}{num}"
                refs[key] = refs.get(key, 0) + 1
        print(f"   {path.split(chr(92))[-1]}: "
              + ", ".join(f"{k}×{v}" for k, v in sorted(refs.items())))

    print("\n" + "=" * 74)
    print("5) 术语出现次数")
    header = ["文件"] + COUNT_TERMS
    rows = []
    for path, items in texts.items():
        blob = "\n".join(t for t, _ in items)
        rows.append([path.split("\\")[-1][:20]]
                    + [str(blob.count(term)) for term in COUNT_TERMS])
    widths = [max(len(str(r[i])) for r in [header] + rows)
              for i in range(len(header))]
    for r in [header] + rows:
        print("  ".join(str(c).ljust(w) for c, w in zip(r, widths)))

    print("\n" + "=" * 74)
    print(f"阻断性术语冲突：{blocking} 处")
    return 1 if blocking else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
