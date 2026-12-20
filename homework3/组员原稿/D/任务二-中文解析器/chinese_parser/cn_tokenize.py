from collections import namedtuple
import warnings

warnings.filterwarnings("ignore")

import jieba
import jieba.posseg as pseg

jieba.setLogLevel(20)


N = "N"
VT = "VT"
VI = "VI"
VCOP = "VCOP"
ADJ = "ADJ"
ADV = "ADV"
DET = "DET"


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

        "一颗", "一个", "一只", "一位", "两个", "两只", "三个",
        "几个", "每个", "一张", "这个", "那个", "一些",

        "颗", "个", "只", "位", "张", "本", "条", "件", "些", "种",
    ],
}

LEXICON = {word: cls for cls, words in LEXICON_SOURCE.items()
           for word in words}


LEX_K = 20


FILTER_POS = {
    "uj",
    "uv",
    "ud",
    "ul",
    "uz",
    "ug",
    "u",
}

PARTICLES = {"的", "地", "得", "了", "着", "过"}


NUMERAL_POS = {"m", "mq"}
NUMERALS = set("一二三四五六七八九十两几每某这那哪")


POS_TO_CLASS = {
    "n": N, "nr": N, "ns": N, "nt": N, "nz": N,
    "r": N, "rr": N, "rz": N,
    "a": ADJ, "ag": ADJ, "an": ADJ,
    "d": ADV, "ad": ADV,
    "v": VT, "vd": VT, "vn": VT,
    "q": DET,
    "m": DET, "mq": DET,
}


CLASS_TAG = {N: "n", VT: "v", VI: "v", VCOP: "v",
             ADJ: "a", ADV: "d", DET: "m"}


FORCED_SPLITS = [("踢", "球"), ("打", "球"), ("吃", "饭"), ("买", "书"),
                 ("看", "书"), ("拿", "球")]

_initialized = False

Token = namedtuple("Token", ["word", "cls", "pos"])


def setup_jieba():

    global _initialized
    if _initialized:
        return
    for word, cls in LEXICON.items():
        jieba.add_word(word, tag=CLASS_TAG[cls])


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

        if (pos in NUMERAL_POS and len(word) >= 2
                and word[-1] in LEXICON and LEXICON[word[-1]] == DET
                and all(ch in NUMERALS or ch == "零" for ch in word[:-1])):
            tokens.append(Token(word[-1], LEXICON[word[-1]], pos))
            i += 1
            continue
        if _is_numeral(word, pos):
            i += 1
            continue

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

    return [t.word for t in tokenize(sentence)]


def describe(sentence):

    setup_jieba()
    raw = " / ".join(f"{w}/{t}" for w, t in pseg.cut(sentence, HMM=False)
                     if w.strip())
    toks = tokenize(sentence, strict=False)
    final = " / ".join(f"{t.word}/{t.cls}" for t in toks) or "（空）"
    return f"原文：{sentence}\n  jieba：{raw}\n  结果 ：{final}"
