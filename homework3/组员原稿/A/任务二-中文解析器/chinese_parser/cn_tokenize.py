# -*- coding: utf-8 -*-
"""中文分词、词性映射与词表（形式语言与自动机课程设计 · 任务二）。

本模块只负责三件事，不涉及脑区规则与投影：

1. 词表 LEXICON：词 -> 词类（N、VT、VI、VCOP、ADJ、ADV、DET）；
2. 词性映射：把 jieba 的词性标注映射到我们关心的四类用途——
   助词过滤、数词过滤、未收录词提示、未收录时的兜底分类；
3. 分词 tokenize()：jieba 分词 -> 去助词 -> 兼容“数量短语”与“数词+量词”
   两种切法 -> 输出带词类的 token。

与既有解析器（刘倪羽晗 chinese_parser.py）的接口保持一致：

    LEXICON        与原来的 WORD_CLASS 同构（词 -> 词类字符串）
    LEX_K          LEX 中每个词的集合大小
    setup_jieba()  注册用户词表与强制切分对
    segment(sentence) -> [词, ...]            （供 parse() 直接使用）
    tokenize(sentence) -> [Token, ...]        （带词类，供调试与测试）
    describe(sentence) -> 文本                 （逐步打印，供核对）

切分结论（第 7 类量词、形容词短语，实测见 任务二-廖敏佳-分词与词表说明.md）：

* 助词“的 / 地 / 得 / 了 / 着 / 过”不进入依赖结构，按 jieba 词性
  （uj / uv / ul / ud / ug / uz / u）过滤；词表里没有这些词，按字兜底。
* 数量短语“一颗 / 两个 / 这个 / 一些”作为一个 DET 词条：jieba 默认就会
  合并常见组合（一颗/m、两个/m、这个/r），词表再 add_word 固定下来。
  同时收录量词“颗 / 个 / 只 / 位 …”，以便 jieba 切成“数词+量词”时
  丢掉数词、保留量词，不至于报未收录。
* 形容词 / 副词后面的“的 / 地”必须切开（“硬邦邦的”默认会被 jieba 并成
  一个 z 类词），由 setup_jieba() 里对每个 ADJ/ADV 词条注册
  (“词”, “的”/“地”) 的强制切分对。
* jieba 词性不能直接当词类用：愤怒/v、并非/c、大度/n、无可奈何/i、
  硬邦邦/z，都与本词表的 ADV、VCOP、ADJ 不一致，因此**词表优先，
  jieba 词性只用于过滤与报错提示**。
"""

from collections import namedtuple
import warnings

warnings.filterwarnings("ignore")

import jieba
import jieba.posseg as pseg

jieba.setLogLevel(20)          # INFO 以上：把加载日志压掉

# ---------------------------------------------------------------------------
# 词类
# ---------------------------------------------------------------------------
N = "N"          # 名词 / 代词
VT = "VT"        # 及物动词
VI = "VI"        # 不及物动词
VCOP = "VCOP"    # 系动词 / 表语动词
ADJ = "ADJ"      # 形容词
ADV = "ADV"      # 副词
DET = "DET"      # 量词 / 数量短语

# ---------------------------------------------------------------------------
# 词表
# ---------------------------------------------------------------------------
LEXICON_SOURCE = {
    N: [
        "我", "你", "他", "她", "它", "我们", "你们", "他们",
        "人类", "人", "球", "猫", "狗", "苹果", "房子", "问题",
        "老师", "学生", "妈妈", "爸爸", "孩子", "天气",
        "饭", "书", "水", "花", "车", "门", "树", "鸟",
        "朋友", "家人", "东西", "事情",
    ],
    VT: [
        "踢", "打", "吃", "爱", "喜欢", "看", "买", "拿",
        "解决", "拥有", "看见", "知道", "学习", "帮助",
    ],
    VI: [
        "红温", "哭", "笑", "跑", "睡", "来", "走", "飞",
        "工作", "休息",
    ],
    VCOP: [
        "是", "并非", "不是", "成为", "变得",
    ],
    ADJ: [
        "善良", "愚蠢", "聪明", "硬邦邦", "温柔", "大度",
        "美丽", "快乐", "安静", "好吃", "可爱", "认真",
        "勇敢", "诚实",
    ],
    ADV: [
        "真", "很", "非常", "十分", "已经", "慢慢", "无可奈何",
        "愤怒", "高兴", "轻轻", "努力", "快速", "悄悄",
    ],
    DET: [
        # 数量短语（一个 token）
        "一颗", "一个", "一只", "一位", "两个", "两只", "三个",
        "几个", "每个", "一张", "这个", "那个", "一些",
        # 量词（数词|量词 切开时的兜底）
        "颗", "个", "只", "位", "张", "本", "条", "件", "些", "种",
    ],
}

LEXICON = {word: cls for cls, words in LEXICON_SOURCE.items()
           for word in words}

# LEX 中每个词对应 k 个神经元；与原 chinese_parser.py 保持一致
LEX_K = 20

# ---------------------------------------------------------------------------
# 词性映射（jieba posseg 标签 -> 用途 / 兜底词类）
# ---------------------------------------------------------------------------
# 1) 不参与依赖结构的助词：的、地、得、了、着、过
FILTER_POS = {
    "uj",   # 结构助词：的
    "uv",   # 结构助词：地
    "ud",   # 结构助词：得
    "ul",   # 时态助词：了
    "uz",   # 结构助词：着
    "ug",   # 时态助词：过
    "u",    # 其他助词
}
# 词表里没有这些词时，按字兜底过滤（防止 jieba 词性标错）
PARTICLES = {"的", "地", "得", "了", "着", "过"}

# 2) 数词：数量短语未收录时的兜底过滤
NUMERAL_POS = {"m", "mq"}
NUMERALS = set("一二三四五六七八九十两几每某这那哪")

# 3) 未收录时的兜底词类（仅用于给出提示，不自动采纳）
POS_TO_CLASS = {
    "n": N, "nr": N, "ns": N, "nt": N, "nz": N,
    "r": N, "rr": N, "rz": N,
    "a": ADJ, "ag": ADJ, "an": ADJ,
    "d": ADV, "ad": ADV,
    "v": VT, "vd": VT, "vn": VT,      # 及物性无法由词性判断，只作提示
    "q": DET,
    "m": DET, "mq": DET,
}

# 我们的词类 -> 注册给 jieba 的词性标签（让 posseg 输出与词表一致）
CLASS_TAG = {N: "n", VT: "v", VI: "v", VCOP: "v",
             ADJ: "a", ADV: "d", DET: "m"}

# 需要强制切开的组合（避免 jieba 把 动宾 并成一个词）
FORCED_SPLITS = [("踢", "球"), ("打", "球"), ("吃", "饭"), ("买", "书"),
                 ("看", "书"), ("拿", "球")]

_initialized = False

Token = namedtuple("Token", ["word", "cls", "pos"])


def setup_jieba():
    """把词表注册进 jieba，并固定几处必须切开的组合（幂等）。"""
    global _initialized
    if _initialized:
        return
    for word, cls in LEXICON.items():
        jieba.add_word(word, tag=CLASS_TAG[cls])
    # “形容词/副词 + 的/地”必须切开：
    #   默认 jieba 会把“硬邦邦的”并成一个 z 类词，
    #   也会把“愤怒地”切开，但并不保证；这里统一强制。
    for word, cls in LEXICON.items():
        if cls == ADJ:
            jieba.suggest_freq((word, "的"), True)
        elif cls == ADV:
            jieba.suggest_freq((word, "地"), True)
    for pair in FORCED_SPLITS:
        jieba.suggest_freq(pair, True)
    _initialized = True


def _is_particle(word, pos):
    return pos in FILTER_POS or (word in PARTICLES and word not in LEXICON)


def _is_numeral(word, pos):
    return (pos in NUMERAL_POS or word in NUMERALS) and word not in LEXICON


def tokenize(sentence, strict=True):
    """jieba 分词 -> Token(word, cls, pos)。

    规则顺序：
      1. 助词（的/地/得/了/着/过）丢掉；
      2. 词表里有的词，词类以词表为准；
      3. “数词 + 量词”被切开时：若合并后的数量短语在词表里，合成一个 DET；
         否则丢掉数词、保留量词（若量词在词表里）；再否则按未收录处理；
      4. 数词单独出现（非数量短语）丢掉；
      5. “X的 / X地 / X了”被并成一个词时，若 X 在词表里则拆出 X（兜底）；
      6. 剩下不在词表里的词：strict 时报错并给出 jieba 词性提示。
    """
    setup_jieba()
    raw = [(w.strip(), t) for w, t in pseg.cut(sentence, HMM=False)
           if w.strip()]
    tokens, unknown = [], []
    i = 0
    while i < len(raw):
        word, pos = raw[i]
        if _is_particle(word, pos):
            i += 1
            continue
        if word in LEXICON:
            tokens.append(Token(word, LEXICON[word], pos))
            i += 1
            continue
        # 数词 + 量词 被切开
        if (i + 1 < len(raw) and _is_numeral(word, pos)
                and raw[i + 1][0] in LEXICON
                and LEXICON[raw[i + 1][0]] == DET):
            combo = word + raw[i + 1][0]
            if combo in LEXICON:
                tokens.append(Token(combo, LEXICON[combo], pos))
            else:
                nxt_word, nxt_pos = raw[i + 1]
                tokens.append(Token(nxt_word, LEXICON[nxt_word], nxt_pos))
            i += 2
            continue
        # 未收录的“数词+量词”合成词（如“二颗”）：丢掉数词部分，只留量词
        if (pos in NUMERAL_POS and len(word) >= 2
                and word[-1] in LEXICON and LEXICON[word[-1]] == DET
                and all(ch in NUMERALS or ch == "零" for ch in word[:-1])):
            tokens.append(Token(word[-1], LEXICON[word[-1]], pos))
            i += 1
            continue
        if _is_numeral(word, pos):
            i += 1
            continue
        # “X的 / X地 / X了”被并成一个词时的兜底
        if len(word) >= 2 and word[-1] in "的地了" and word[:-1] in LEXICON:
            tokens.append(Token(word[:-1], LEXICON[word[:-1]], pos))
            i += 1
            continue
        unknown.append((word, pos))
        i += 1

    if unknown and strict:
        hints = []
        for word, pos in unknown:
            guess = POS_TO_CLASS.get(pos)
            hint = f"{word}（jieba 词性 {pos}"
            if guess:
                hint += f"，可先归入 {guess}"
            hint += "）"
            hints.append(hint)
        raise ValueError(
            "分词后存在词表未收录的词：%s。请在 cn_tokenize.LEXICON_SOURCE "
            "中补充词类。" % "、".join(hints))
    return tokens


def segment(sentence):
    """与 chinese_parser.parse() 对接：返回词列表。"""
    return [t.word for t in tokenize(sentence)]


def describe(sentence):
    """返回一段可读的切分说明，便于和组员核对切分结果。"""
    setup_jieba()
    raw = " / ".join(f"{w}/{t}" for w, t in pseg.cut(sentence, HMM=False)
                     if w.strip())
    toks = tokenize(sentence, strict=False)
    final = " / ".join(f"{t.word}/{t.cls}" for t in toks) or "（空）"
    return f"原文：{sentence}\n  jieba：{raw}\n  结果 ：{final}"
