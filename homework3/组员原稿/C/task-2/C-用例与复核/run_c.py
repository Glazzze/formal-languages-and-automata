# -*- coding: utf-8 -*-
"""C 的比对运行器：跑 test_cases_c.py 里的第 4–7 类「出现/省略」用例。

用法：
    python C-用例与复核/run_c.py            # 跑全部
    python C-用例与复核/run_c.py -v         # 同时打印激活/投影日志（很长）
    python C-用例与复核/run_c.py c-1100     # 只跑指定 id（可写多个）

比对方式：按集合比 (head, dependent, label)，顺序无关。
退出码：全部通过为 0，否则为 1。
"""
import os
import sys
import time

sys.stdout.reconfigure(encoding="utf-8")

HERE = os.path.dirname(os.path.abspath(__file__))
PARSER_DIR = os.path.join(HERE, "..", "A-中文解析器", "chinese_parser")
sys.path.insert(0, PARSER_DIR)
sys.path.insert(0, HERE)

import chinese_parser as cp  # noqa: E402
from test_cases_c import TEST_CASES_C  # noqa: E402


def fmt(deps):
    if not deps:
        return "（无）"
    return "；".join("%s —%s→ %s" % (h, lab, d) for h, d, lab in deps)


def main():
    args = sys.argv[1:]
    verbose = "-v" in args or "--verbose" in args
    only = {a for a in args if not a.startswith("-")}

    cases = [c for c in TEST_CASES_C if not only or c["id"] in only]
    if not cases:
        print("没有匹配的用例 id：%s" % ", ".join(sorted(only)))
        return 1

    passed = 0
    failed = []
    t0 = time.time()

    print("=" * 72)
    print("C · 第 4–7 类可选成分出现/省略 · 测试结果")
    print("=" * 72)

    for case in cases:
        tokens, deps = cp.parse(case["sentence"], verbose=verbose)
        actual = {(h, d, lab) for h, d, lab in deps}
        expected = {(h, d, lab) for h, d, lab in case["deps"]}
        ok = actual == expected

        print()
        print("[%s] %s" % (case["id"], case["pattern"]))
        print("  可选成分：%s" % case.get("opt", "-"))
        print("  句子：%s" % case["sentence"])
        print("  分词：%s" % " / ".join(tokens))
        print("  预期：%s" % fmt(case["deps"]))
        print("  实际：%s" % fmt(deps))
        print("  结果：%s" % ("通过" if ok else "未通过"))
        if ok:
            passed += 1
        else:
            failed.append(case["id"])
            missing = expected - actual
            extra = actual - expected
            if missing:
                print("  缺少：%s" % fmt(sorted(missing)))
            if extra:
                print("  多余：%s" % fmt(sorted(extra)))

    print()
    print("=" * 72)
    print("汇总：%d / %d 通过（用时 %.0f 秒）" % (passed, len(cases), time.time() - t0))
    if failed:
        print("未通过用例：%s" % "、".join(failed))
        return 1
    print("全部用例通过。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
