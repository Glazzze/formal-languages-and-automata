# -*- coding: utf-8 -*-
"""C 的探针脚本：先观察第 4-7 类现有实现（A+B 合并基线）的实际输出，再写预期。

用法：
    python C-用例与复核/probe_c.py
"""
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")

HERE = os.path.dirname(os.path.abspath(__file__))
PARSER_DIR = os.path.join(HERE, "..", "A-中文解析器", "chinese_parser")
sys.path.insert(0, PARSER_DIR)

import chinese_parser as cp  # noqa: E402

SENTENCES = [
    "愚蠢的我并非人类",                 # 第 4 类
    "我踢硬邦邦的球",                   # 第 5 类
    "愚蠢的我踢硬邦邦的球",             # 第 6 类
    "我愤怒地踢了一颗硬邦邦的球",       # 第 7 类（全，除主语形容词）
    "愚蠢的我愤怒地踢了一颗硬邦邦的球", # 第 7 类 full
    "我踢了一颗球",                     # 第 7 类：省副词 + 省宾语形容词
    "我踢了颗球",                       # 边界：量词不带"一"
    "愚蠢的我愤怒地踢了一颗球",         # 第 7 类：省宾语形容词
]


def main():
    for sentence in SENTENCES:
        tokens, deps = cp.parse(sentence)
        print("句子:", sentence)
        print("  分词:", " / ".join(tokens))
        print("  依赖:", deps)
        print()


if __name__ == "__main__":
    main()
