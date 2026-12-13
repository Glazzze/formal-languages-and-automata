# -*- coding: utf-8 -*-
"""一键运行入口：解析全部测试句子并打印预期/实际依赖。

用法：
    python main.py            # 运行全部用例并自检
    python main.py -v         # 同时打印每个词的激活与投影过程
"""

import sys
import warnings

warnings.filterwarnings("ignore")

import chinese_parser as cp
from test_cases import TEST_CASES


def fmt_deps(deps):
    if not deps:
        return "（无）"
    return "；".join("%s —%s→ %s" % (head, label, dep) for head, dep, label in deps)


def main():
    verbose = "-v" in sys.argv or "--verbose" in sys.argv
    passed = 0
    failed = []

    print("=" * 72)
    print("中文依赖解析器 · 测试结果")
    print("=" * 72)

    for case in TEST_CASES:
        tokens, deps = cp.parse(case["sentence"], verbose=verbose)
        actual = {(h, d, lab) for h, d, lab in deps}
        expected = {(h, d, lab) for h, d, lab in case["deps"]}
        ok = actual == expected

        print()
        print("[%s] %s" % (case["id"], case["pattern"]))
        print("  句子：%s" % case["sentence"])
        print("  分词：%s" % " / ".join(tokens))
        print("  预期：%s" % fmt_deps(case["deps"]))
        print("  实际：%s" % fmt_deps(deps))
        print("  结果：%s" % ("通过" if ok else "未通过"))
        if ok:
            passed += 1
        else:
            failed.append(case["id"])
            missing = expected - actual
            extra = actual - expected
            if missing:
                print("  缺少：%s" % fmt_deps(sorted(missing)))
            if extra:
                print("  多余：%s" % fmt_deps(sorted(extra)))

    print()
    print("=" * 72)
    print("汇总：%d / %d 通过" % (passed, len(TEST_CASES)))
    if failed:
        print("未通过用例：%s" % "、".join(failed))
        return 1
    print("全部用例通过。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
