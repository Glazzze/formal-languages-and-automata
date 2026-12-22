# 形式语言与自动机课程设计 · 中文依赖解析器

## 文件结构

```text
任务二/
├── README.md
├── 中文依赖解析器实验报告.md
├── 中文依赖解析器实验报告.pdf
├── 个人实验心得汇总.md
├── 个人实验心得汇总.pdf
├── 运行结果.txt
└── chinese_parser/
    ├── main.py
    ├── cn_tokenize.py
    ├── chinese_parser.py
    ├── brain.py
    ├── test_cases.py
    ├── test_cases_c.py
    ├── requirements.txt
    └── LICENSE
```

## 安装与运行

在本说明所在目录打开终端，使用同一 Python 环境执行以下命令。首次运行需安装依赖。若系统使用 `python3`，将两条命令中的 `python` 都替换为 `python3`。

```bash
cd chinese_parser
python -m pip install -r requirements.txt
python main.py
```

以后在 `chinese_parser` 目录执行 `python main.py` 即可。程序自动依次处理全部 29 句，逐词进行 20 轮投影，无需输入。首次启动时 jieba 需要初始化词典。

## 如何核对结果

每句依次打印用例编号、句式、原句、预期依赖、分词、实际依赖和判定结果。例如用例 2b 的输出如下。

```text
[2b] 第 2 类  我踢球
预期 踢 --SUBJ--> 我，踢 --OBJ--> 球
分词 我 / 踢 / 球
实际 踢 --SUBJ--> 我，踢 --OBJ--> 球
通过
```

箭头从支配词指向从属词。SUBJ、OBJ、ADVERB、ADJ、DET 分别表示主语、宾语、副词、形容词和量词或数量短语。程序逐句比较三元组集合，顺序不影响判定。全部通过时末行显示 `通过 29/29`，退出码为 0。若有差异，程序列出缺少或多余的依赖。遇到解析异常会继续处理后续句子，最后汇总失败编号并以非零状态退出。

## 源码与测试范围

| 文件 | 用途 |
| --- | --- |
| `main.py` | 统一入口和逐句验证 |
| `cn_tokenize.py` | 中文分词、词表、助词过滤和数量短语处理 |
| `chinese_parser.py` | 词性规则、脑区控制、投影和依赖读出 |
| `brain.py` | 神经集与突触可塑性模拟 |
| `test_cases.py`、`test_cases_c.py` | 分别提供 18 条和 11 条用例，覆盖七类指定句式、连续谓语形容词及可选成分组合 |
| `requirements.txt`、`LICENSE` | 依赖清单与 MIT 许可证 |

测试使用项目词表中的词项。若自行扩充用例，需在 `cn_tokenize.py` 的 `LEXICON_SOURCE` 中登记新增词及词类。
