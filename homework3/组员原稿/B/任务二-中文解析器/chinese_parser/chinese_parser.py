# -*- coding: utf-8 -*-
"""中文依赖解析器 —— 在集合演算（Assembly Calculus）上迁移 A Biologically Plausible Parser。

本文件在论文源代码 brain.py / parser.py 的基础上做了四件事：
1. 用 jieba 完成中文分词，并把分词结果映射到词类；
2. 把英文的 DET / SUBJ / OBJ / VERB / ADJ / ADVERB 规则改写为中文词序规则；
3. 增加“谓语形容词作根”的读出方式，并去掉对 pptree 的依赖；
4. 用 ADJ2 / ADJ3 两个辅助脑区支持连续多个谓语形容词（加分项）。

作者：刘倪羽晗（第 1–3 类基础句式）
"""

import logging
import warnings

warnings.filterwarnings("ignore")

import jieba

jieba.setLogLevel(logging.ERROR)

import brain

from collections import namedtuple, defaultdict
from enum import Enum

# ---------------------------------------------------------------------------
# 脑区
# ---------------------------------------------------------------------------
LEX = "LEX"
SUBJ = "SUBJ"
OBJ = "OBJ"
VERB = "VERB"
ADJ = "ADJ"
ADJ2 = "ADJ2"        # 连续谓语形容词的第二个
ADJ3 = "ADJ3"        # 连续谓语形容词的第三个
ADVERB = "ADVERB"
DET = "DET"          # 中文量词 / 数量短语，如“一颗”

AREAS = [LEX, SUBJ, OBJ, VERB, ADJ, ADJ2, ADJ3, ADVERB, DET]
RECURRENT_AREAS = [SUBJ, OBJ, VERB, ADJ, ADJ2, ADJ3, ADVERB, DET]
EXPLICIT_AREAS = [LEX]

# 动作
DISINHIBIT = "DISINHIBIT"
INHIBIT = "INHIBIT"

AreaRule = namedtuple("AreaRule", ["action", "area", "index"])
FiberRule = namedtuple("FiberRule", ["action", "area1", "area2", "index"])
FiringRule = namedtuple("FiringRule", ["action"])


# ---------------------------------------------------------------------------
# 词表：每个词的词类 + 唯一编号
# ---------------------------------------------------------------------------
# 词类：N 名词/代词，VT 及物动词，VI 不及物动词，VCOP 系动词/表语动词，
#       ADJ 形容词，ADV 副词，DET 量词/数量短语
WORD_CLASS = {
    # 名词 / 代词
    "我": "N", "你": "N", "他": "N", "她": "N",
    "球": "N", "人类": "N", "人": "N", "猫": "N", "狗": "N",
    "苹果": "N", "房子": "N", "问题": "N", "老师": "N", "学生": "N",
    "妈妈": "N", "爸爸": "N", "孩子": "N", "天气": "N",
    # 及物动词
    "踢": "VT", "打": "VT", "吃": "VT", "爱": "VT", "喜欢": "VT",
    "看": "VT", "买": "VT", "拿": "VT", "解决": "VT", "拥有": "VT",
    # 不及物动词
    "红温": "VI", "哭": "VI", "笑": "VI", "跑": "VI", "睡": "VI",
    "来": "VI", "走": "VI", "飞": "VI",
    # 系动词 / 表语动词
    "是": "VCOP", "并非": "VCOP", "不是": "VCOP", "成为": "VCOP",
    # 形容词
    "善良": "ADJ", "愚蠢": "ADJ", "聪明": "ADJ", "硬邦邦": "ADJ",
    "温柔": "ADJ", "大度": "ADJ", "美丽": "ADJ", "快乐": "ADJ",
    "安静": "ADJ", "好吃": "ADJ",
    # 副词
    "真": "ADV", "很": "ADV", "非常": "ADV", "十分": "ADV",
    "已经": "ADV", "慢慢": "ADV", "无可奈何": "ADV", "愤怒": "ADV",
    "高兴": "ADV", "轻轻": "ADV",
    # 量词 / 数量短语
    "一颗": "DET", "一个": "DET", "一只": "DET", "一位": "DET",
    "这个": "DET", "那个": "DET", "一些": "DET",
}

WORD_INDEX = {w: i for i, w in enumerate(WORD_CLASS)}
LEX_SIZE = len(WORD_INDEX)
LEX_K = 20

# 需要保留但不成词的结构助词
PARTICLES = {"的", "地", "得", "了", "着", "过"}

# 让 jieba 按词表切分，避免“踢球”被并成一个词
for _w in WORD_CLASS:
    jieba.add_word(_w)
for _pair in [
    ("踢", "球"), ("打", "球"), ("吃", "饭"),
    ("愚蠢", "的"), ("聪明", "的"), ("硬邦邦", "的"),
    ("善良", "的"), ("温柔", "的"), ("美丽", "的"),
    ("愤怒", "地"), ("无可奈何", "地"), ("慢慢", "地"),
    ("高兴", "地"), ("轻轻", "地"),
]:
    jieba.suggest_freq(_pair, True)


# ---------------------------------------------------------------------------
# 词性规则
# ---------------------------------------------------------------------------
def noun_rules():
    """名词/代词：既可能作主语，也可能作宾语；同时吸收前面的形容词、量词。"""
    return {
        "PRE_RULES": [
            FiberRule(DISINHIBIT, LEX, SUBJ, 0),
            FiberRule(DISINHIBIT, LEX, OBJ, 0),
            FiberRule(DISINHIBIT, ADJ, SUBJ, 0),
            FiberRule(DISINHIBIT, ADJ, OBJ, 0),
            FiberRule(DISINHIBIT, DET, SUBJ, 0),
            FiberRule(DISINHIBIT, DET, OBJ, 0),
            FiberRule(DISINHIBIT, VERB, OBJ, 0),
        ],
        "POST_RULES": [
            AreaRule(INHIBIT, ADJ, 0),
            AreaRule(INHIBIT, DET, 0),
            FiberRule(INHIBIT, LEX, SUBJ, 0),
            FiberRule(INHIBIT, LEX, OBJ, 0),
            FiberRule(INHIBIT, ADJ, SUBJ, 0),
            FiberRule(INHIBIT, ADJ, OBJ, 0),
            FiberRule(INHIBIT, DET, SUBJ, 0),
            FiberRule(INHIBIT, DET, OBJ, 0),
            FiberRule(INHIBIT, VERB, OBJ, 0),
        ],
    }


def trans_verb_rules():
    """及物动词 / 系动词：吸收主语和前置副词，随后为宾语打开 OBJ。"""
    return {
        "PRE_RULES": [
            FiberRule(DISINHIBIT, LEX, VERB, 0),
            FiberRule(DISINHIBIT, VERB, SUBJ, 0),
            FiberRule(DISINHIBIT, VERB, ADVERB, 0),
            AreaRule(DISINHIBIT, ADVERB, 0),
            AreaRule(DISINHIBIT, ADVERB, 1),
        ],
        "POST_RULES": [
            FiberRule(INHIBIT, LEX, VERB, 0),
            FiberRule(INHIBIT, VERB, SUBJ, 0),
            FiberRule(INHIBIT, VERB, ADVERB, 0),
            AreaRule(DISINHIBIT, OBJ, 0),
            AreaRule(INHIBIT, SUBJ, 0),
            AreaRule(INHIBIT, ADVERB, 0),
            AreaRule(INHIBIT, ADVERB, 1),
            FiberRule(DISINHIBIT, VERB, OBJ, 0),
        ],
    }


def intrans_verb_rules():
    """不及物动词：与及物动词相同，但不打开 OBJ。"""
    return {
        "PRE_RULES": [
            FiberRule(DISINHIBIT, LEX, VERB, 0),
            FiberRule(DISINHIBIT, VERB, SUBJ, 0),
            FiberRule(DISINHIBIT, VERB, ADVERB, 0),
            AreaRule(DISINHIBIT, ADVERB, 0),
            AreaRule(DISINHIBIT, ADVERB, 1),
        ],
        "POST_RULES": [
            FiberRule(INHIBIT, LEX, VERB, 0),
            FiberRule(INHIBIT, VERB, SUBJ, 0),
            FiberRule(INHIBIT, VERB, ADVERB, 0),
            AreaRule(INHIBIT, SUBJ, 0),
            AreaRule(INHIBIT, ADVERB, 0),
            AreaRule(INHIBIT, ADVERB, 1),
        ],
    }


def attributive_adjective_rules():
    """定语形容词：只形成 ADJ 神经集，等后面的名词把它吸收进 SUBJ/OBJ。"""
    return {
        "PRE_RULES": [
            AreaRule(DISINHIBIT, ADJ, 0),
            FiberRule(DISINHIBIT, LEX, ADJ, 0),
        ],
        "POST_RULES": [
            FiberRule(INHIBIT, LEX, ADJ, 0),
        ],
    }


def predicate_adjective_rules():
    """谓语形容词：吸收已存在的主语和前置副词，如“你真善良”。"""
    return {
        "PRE_RULES": [
            AreaRule(DISINHIBIT, ADJ, 0),
            FiberRule(DISINHIBIT, LEX, ADJ, 0),
            FiberRule(DISINHIBIT, ADJ, SUBJ, 0),
            FiberRule(DISINHIBIT, ADJ, ADVERB, 0),
            AreaRule(DISINHIBIT, ADVERB, 0),
            AreaRule(DISINHIBIT, ADVERB, 1),
        ],
        "POST_RULES": [
            FiberRule(INHIBIT, LEX, ADJ, 0),
            FiberRule(INHIBIT, ADJ, SUBJ, 0),
            FiberRule(INHIBIT, ADJ, ADVERB, 0),
            AreaRule(INHIBIT, ADVERB, 0),
            AreaRule(INHIBIT, ADVERB, 1),
        ],
    }


def chain_adjective_rules(target, link):
    """连续谓语形容词：在新脑区中形成神经集，并挂到第一个形容词上。"""
    return {
        "PRE_RULES": [
            AreaRule(DISINHIBIT, target, 0),
            FiberRule(DISINHIBIT, LEX, target, 0),
            FiberRule(DISINHIBIT, target, SUBJ, 0),
            FiberRule(DISINHIBIT, target, ADVERB, 0),
            FiberRule(DISINHIBIT, link, target, 0),
            AreaRule(DISINHIBIT, link, 0),
            AreaRule(DISINHIBIT, ADVERB, 0),
            AreaRule(DISINHIBIT, ADVERB, 1),
        ],
        "POST_RULES": [
            FiberRule(INHIBIT, LEX, target, 0),
            FiberRule(INHIBIT, link, target, 0),
            FiberRule(INHIBIT, target, SUBJ, 0),
            FiberRule(INHIBIT, target, ADVERB, 0),
            AreaRule(INHIBIT, ADVERB, 0),
            AreaRule(INHIBIT, ADVERB, 1),
        ],
    }


def adverb_rules():
    """副词：只形成 ADVERB 神经集，由后面的动词或谓语形容词吸收。"""
    return {
        "PRE_RULES": [
            AreaRule(DISINHIBIT, ADVERB, 0),
            AreaRule(DISINHIBIT, ADVERB, 1),
            FiberRule(DISINHIBIT, LEX, ADVERB, 0),
        ],
        "POST_RULES": [
            FiberRule(INHIBIT, LEX, ADVERB, 0),
            AreaRule(INHIBIT, ADVERB, 0),
            AreaRule(INHIBIT, ADVERB, 1),
        ],
    }


def quantifier_rules():
    """量词 / 数量短语：先形成 DET 神经集，供后面的名词吸收。"""
    return {
        "PRE_RULES": [
            AreaRule(DISINHIBIT, DET, 0),
            FiberRule(DISINHIBIT, LEX, DET, 0),
            FiberRule(DISINHIBIT, DET, SUBJ, 0),
            FiberRule(DISINHIBIT, DET, OBJ, 0),
        ],
        "POST_RULES": [
            FiberRule(INHIBIT, LEX, DET, 0),
        ],
    }


RULE_BUILDER = {
    "N": noun_rules,
    "VT": trans_verb_rules,
    "VCOP": trans_verb_rules,
    "VI": intrans_verb_rules,
    "ADJ": attributive_adjective_rules,
    "ADV": adverb_rules,
    "DET": quantifier_rules,
}

LEXEME_DICT = {}
for _word, _cls in WORD_CLASS.items():
    _entry = RULE_BUILDER[_cls]()
    _entry["index"] = WORD_INDEX[_word]
    _entry["class"] = _cls
    LEXEME_DICT[_word] = _entry


# ---------------------------------------------------------------------------
# 读出规则：某脑区在读出时允许作为其子结点的脑区
# ---------------------------------------------------------------------------
CHINESE_READOUT_RULES = {
    VERB: [LEX, SUBJ, OBJ, ADJ, ADVERB, DET],
    SUBJ: [LEX, ADJ, DET],
    OBJ: [LEX, ADJ, DET],
    ADJ: [LEX],
    ADJ2: [LEX],
    ADJ3: [LEX],
    ADVERB: [LEX],
    DET: [LEX],
    LEX: [],
}

# 谓语形容词作根时使用：形容词可以带主语和副词
PRED_ADJ_READOUT_RULES = {
    ADJ: [LEX, SUBJ, ADVERB, DET, ADJ2, ADJ3],
    ADJ2: [LEX],
    ADJ3: [LEX],
    SUBJ: [LEX, ADJ, DET],
    OBJ: [LEX, ADJ, DET],
    ADVERB: [LEX],
    DET: [LEX],
    VERB: [LEX, SUBJ, OBJ, ADJ, ADVERB, DET],
    LEX: [],
}


# ---------------------------------------------------------------------------
# 解析器
# ---------------------------------------------------------------------------
class ChineseParserBrain(brain.Brain):
    def __init__(self, p=0.1, non_LEX_n=10000, non_LEX_k=100,
                 LEX_k=LEX_K, default_beta=0.2, LEX_beta=1.0,
                 recurrent_beta=0.05, interarea_beta=0.5):
        brain.Brain.__init__(self, p)
        self.lexeme_dict = LEXEME_DICT
        self.all_areas = AREAS
        self.recurrent_areas = RECURRENT_AREAS
        self.initial_areas = [LEX, SUBJ, VERB]
        self.fiber_states = defaultdict()
        self.area_states = defaultdict(set)
        self.activated_fibers = defaultdict(set)
        self.initialize_states()

        LEX_n = LEX_SIZE * LEX_k
        self.add_explicit_area(LEX, LEX_n, LEX_k, default_beta)

        DET_k = LEX_k
        self.add_area(SUBJ, non_LEX_n, non_LEX_k, default_beta)
        self.add_area(OBJ, non_LEX_n, non_LEX_k, default_beta)
        self.add_area(VERB, non_LEX_n, non_LEX_k, default_beta)
        self.add_area(ADJ, non_LEX_n, non_LEX_k, default_beta)
        self.add_area(ADJ2, non_LEX_n, non_LEX_k, default_beta)
        self.add_area(ADJ3, non_LEX_n, non_LEX_k, default_beta)
        self.add_area(DET, non_LEX_n, DET_k, default_beta)
        self.add_area(ADVERB, non_LEX_n, non_LEX_k, default_beta)

        custom_plasticities = defaultdict(list)
        for area in RECURRENT_AREAS:
            custom_plasticities[LEX].append((area, LEX_beta))
            custom_plasticities[area].append((LEX, LEX_beta))
            custom_plasticities[area].append((area, recurrent_beta))
            for other_area in RECURRENT_AREAS:
                if other_area == area:
                    continue
                custom_plasticities[area].append((other_area, interarea_beta))
        self.update_plasticities(area_update_map=custom_plasticities)

    def initialize_states(self):
        for from_area in self.all_areas:
            self.fiber_states[from_area] = defaultdict(set)
            for to_area in self.all_areas:
                self.fiber_states[from_area][to_area].add(0)
        for area in self.all_areas:
            self.area_states[area].add(0)
        for area in self.initial_areas:
            self.area_states[area].discard(0)

    def applyFiberRule(self, rule):
        if rule.action == INHIBIT:
            self.fiber_states[rule.area1][rule.area2].add(rule.index)
            self.fiber_states[rule.area2][rule.area1].add(rule.index)
        elif rule.action == DISINHIBIT:
            self.fiber_states[rule.area1][rule.area2].discard(rule.index)
            self.fiber_states[rule.area2][rule.area1].discard(rule.index)

    def applyAreaRule(self, rule):
        if rule.action == INHIBIT:
            self.area_states[rule.area].add(rule.index)
        elif rule.action == DISINHIBIT:
            self.area_states[rule.area].discard(rule.index)

    def applyRule(self, rule):
        if isinstance(rule, FiberRule):
            self.applyFiberRule(rule)
            return True
        if isinstance(rule, AreaRule):
            self.applyAreaRule(rule)
            return True
        return False

    def parse_project(self):
        project_map = self.getProjectMap()
        self.remember_fibers(project_map)
        self.project({}, project_map)

    def remember_fibers(self, project_map):
        for from_area, to_areas in project_map.items():
            self.activated_fibers[from_area].update(to_areas)

    def getProjectMap(self):
        proj_map = defaultdict(set)
        for area1 in self.all_areas:
            if len(self.area_states[area1]) == 0:
                for area2 in self.all_areas:
                    if area1 == LEX and area2 == LEX:
                        continue
                    if len(self.area_states[area2]) == 0:
                        if len(self.fiber_states[area1][area2]) == 0:
                            if self.area_by_name[area1].winners:
                                proj_map[area1].add(area2)
                            if self.area_by_name[area2].winners:
                                proj_map[area2].add(area2)
        return proj_map

    def activateWord(self, area_name, word):
        area = self.area_by_name[area_name]
        k = area.k
        assembly_start = self.lexeme_dict[word]["index"] * k
        area.winners = list(range(assembly_start, assembly_start + k))
        area.fix_assembly()

    def getWord(self, area_name=LEX, min_overlap=0.7):
        if not self.area_by_name[area_name].winners:
            return None
        winners = set(self.area_by_name[area_name].winners)
        area_k = self.area_by_name[area_name].k
        threshold = min_overlap * area_k
        for word, lexeme in self.lexeme_dict.items():
            word_index = lexeme["index"]
            start = word_index * area_k
            word_assembly = set(range(start, start + area_k))
            if len(winners & word_assembly) >= threshold:
                return word
        return None

    def getActivatedFibers(self, rules):
        pruned = defaultdict(set)
        for from_area, to_areas in self.activated_fibers.items():
            for to_area in to_areas:
                if to_area in rules.get(from_area, []):
                    pruned[from_area].add(to_area)
        return pruned


# ---------------------------------------------------------------------------
# 分词与词类
# ---------------------------------------------------------------------------
def segment(sentence):
    """jieba 分词，并去掉结构助词；未知词给出明确报错。"""
    raw = [w.strip() for w in jieba.cut(sentence, HMM=False) if w.strip()]
    tokens, unknown = [], []
    for w in raw:
        if w in PARTICLES:
            continue
        if w in WORD_CLASS:
            tokens.append(w)
            continue
        # 容忍“形容词+的”“副词+地”被切在一起的情况
        if len(w) >= 2 and w.endswith("的") and w[:-1] in WORD_CLASS:
            tokens.append(w[:-1])
            continue
        if len(w) >= 2 and w.endswith("地") and w[:-1] in WORD_CLASS:
            tokens.append(w[:-1])
            continue
        if len(w) >= 2 and w.endswith("了") and w[:-1] in WORD_CLASS:
            tokens.append(w[:-1])
            continue
        unknown.append(w)
    if unknown:
        raise ValueError(
            "分词后存在词表未收录的词：%s。请在 WORD_CLASS 中补充词类。"
            % "、".join(unknown))
    return tokens


# ---------------------------------------------------------------------------
# 解析主循环
# ---------------------------------------------------------------------------
def parse(sentence, p=0.1, project_rounds=20, verbose=False, return_brain=False):
    b = ChineseParserBrain(p=p)
    tokens = segment(sentence)

    has_verb_word = False
    pred_chain = 0
    for pos, word in enumerate(tokens):
        lexeme = b.lexeme_dict[word]
        cls = lexeme["class"]
        if cls in ("VT", "VI", "VCOP"):
            has_verb_word = True

        # 形容词按后一个词判断是定语还是谓语：
        # 后接名词/量词 -> 定语；否则（句末、动词、形容词链）-> 谓语。
        if cls == "ADJ":
            nxt = tokens[pos + 1] if pos + 1 < len(tokens) else None
            nxt_cls = WORD_CLASS.get(nxt) if nxt else None
            if nxt_cls in ("N", "DET"):
                rules = attributive_adjective_rules()
                pred_chain = 0
            else:
                if pred_chain == 0:
                    rules = predicate_adjective_rules()
                else:
                    target = (ADJ, ADJ2, ADJ3)[min(pred_chain, 2)]
                    rules = chain_adjective_rules(target, ADJ)
                pred_chain += 1
        else:
            rules = lexeme
            pred_chain = 0

        b.activateWord(LEX, word)
        if verbose:
            print("[激活] " + word + "  词类=" + cls)

        for rule in rules["PRE_RULES"]:
            b.applyRule(rule)

        proj_map = b.getProjectMap()
        for area in proj_map:
            if area not in proj_map[LEX]:
                b.area_by_name[area].fix_assembly()
            elif area != LEX:
                b.area_by_name[area].unfix_assembly()
                b.area_by_name[area].winners = []

        for _ in range(project_rounds):
            b.parse_project()

        for rule in rules["POST_RULES"]:
            b.applyRule(rule)

    # 读出：谓语动词优先；没有动词时用谓语形容词作根
    b.disable_plasticity = True
    for area in AREAS:
        b.area_by_name[area].unfix_assembly()

    if has_verb_word and b.area_by_name[VERB].winners:
        root = VERB
        rules = CHINESE_READOUT_RULES
    elif b.area_by_name[ADJ].winners:
        root = ADJ
        rules = PRED_ADJ_READOUT_RULES
    else:
        if return_brain:
            return tokens, [], b
        return tokens, []

    activated = b.getActivatedFibers(rules)
    dependencies = []

    def read_out(area, path):
        if area in path:
            return
        path = path | {area}
        to_areas = [a for a in rules.get(area, [])
                    if a in activated.get(area, set()) and a not in path]
        if not to_areas:
            return
        b.project({}, {area: to_areas})
        head = b.getWord(LEX)
        for to_area in to_areas:
            if to_area == LEX:
                continue
            b.project({}, {to_area: [LEX]})
            dep = b.getWord(LEX)
            if head and dep:
                dependencies.append([head, dep, to_area])
        for to_area in to_areas:
            if to_area != LEX:
                read_out(to_area, path)

    read_out(root, set())

    # 去重并保持稳定顺序
    seen, result = set(), []
    for d in dependencies:
        # ADJ2 / ADJ3 只是内部脑区名，对外统一标成 ADJ
        label = "ADJ" if d[2] in ("ADJ2", "ADJ3") else d[2]
        key = (d[0], d[1], label)
        if key not in seen:
            seen.add(key)
            result.append([d[0], d[1], label])
    if return_brain:
        return tokens, result, b
    return tokens, result
