import logging
import warnings

warnings.filterwarnings("ignore")

import jieba

jieba.setLogLevel(logging.ERROR)

import brain
import cn_tokenize

from collections import namedtuple, defaultdict
from enum import Enum


LEX = "LEX"
SUBJ = "SUBJ"
OBJ = "OBJ"
VERB = "VERB"
ADJ = "ADJ"
ADJ2 = "ADJ2"
ADJ3 = "ADJ3"
ADVERB = "ADVERB"
DET = "DET"

AREAS = [LEX, SUBJ, OBJ, VERB, ADJ, ADJ2, ADJ3, ADVERB, DET]
RECURRENT_AREAS = [SUBJ, OBJ, VERB, ADJ, ADJ2, ADJ3, ADVERB, DET]
EXPLICIT_AREAS = [LEX]


DISINHIBIT = "DISINHIBIT"
INHIBIT = "INHIBIT"

AreaRule = namedtuple("AreaRule", ["action", "area", "index"])
FiberRule = namedtuple("FiberRule", ["action", "area1", "area2", "index"])
FiringRule = namedtuple("FiringRule", ["action"])


from cn_tokenize import LEXICON as WORD_CLASS, LEX_K

WORD_INDEX = {w: i for i, w in enumerate(WORD_CLASS)}
LEX_SIZE = len(WORD_INDEX)

cn_tokenize.setup_jieba()


def noun_rules():

    return {
        "PRE_RULES": [
            FiberRule(DISINHIBIT, LEX, SUBJ, 0),
            FiberRule(DISINHIBIT, LEX, OBJ, 0),
            FiberRule(DISINHIBIT, ADJ, SUBJ, 0),
            FiberRule(DISINHIBIT, ADJ, OBJ, 0),
            FiberRule(DISINHIBIT, ADJ2, SUBJ, 0),
            FiberRule(DISINHIBIT, ADJ2, OBJ, 0),
            FiberRule(DISINHIBIT, ADJ3, SUBJ, 0),
            FiberRule(DISINHIBIT, ADJ3, OBJ, 0),
            FiberRule(DISINHIBIT, DET, SUBJ, 0),
            FiberRule(DISINHIBIT, DET, OBJ, 0),
            FiberRule(DISINHIBIT, VERB, OBJ, 0),
        ],
        "POST_RULES": [
            AreaRule(INHIBIT, ADJ, 0),
            AreaRule(INHIBIT, ADJ2, 0),
            AreaRule(INHIBIT, ADJ3, 0),
            AreaRule(INHIBIT, DET, 0),
            FiberRule(INHIBIT, LEX, SUBJ, 0),
            FiberRule(INHIBIT, LEX, OBJ, 0),
            FiberRule(INHIBIT, ADJ, SUBJ, 0),
            FiberRule(INHIBIT, ADJ, OBJ, 0),
            FiberRule(INHIBIT, ADJ2, SUBJ, 0),
            FiberRule(INHIBIT, ADJ2, OBJ, 0),
            FiberRule(INHIBIT, ADJ3, SUBJ, 0),
            FiberRule(INHIBIT, ADJ3, OBJ, 0),
            FiberRule(INHIBIT, DET, SUBJ, 0),
            FiberRule(INHIBIT, DET, OBJ, 0),
            FiberRule(INHIBIT, VERB, OBJ, 0),
        ],
    }


def trans_verb_rules():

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


def attributive_adjective_rules(target=ADJ):


    return {
        "PRE_RULES": [
            AreaRule(DISINHIBIT, target, 0),
            FiberRule(DISINHIBIT, LEX, target, 0),
        ],
        "POST_RULES": [
            FiberRule(INHIBIT, LEX, target, 0),
        ],
    }


def predicate_adjective_rules():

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


    return {
        "PRE_RULES": [
            AreaRule(DISINHIBIT, target, 0),
            FiberRule(DISINHIBIT, LEX, target, 0),
            FiberRule(DISINHIBIT, target, ADVERB, 0),
            FiberRule(DISINHIBIT, link, target, 0),
            AreaRule(DISINHIBIT, link, 0),
            AreaRule(DISINHIBIT, ADVERB, 0),
            AreaRule(DISINHIBIT, ADVERB, 1),
        ],
        "POST_RULES": [
            FiberRule(INHIBIT, LEX, target, 0),
            FiberRule(INHIBIT, link, target, 0),
            FiberRule(INHIBIT, target, ADVERB, 0),
            AreaRule(INHIBIT, ADVERB, 0),
            AreaRule(INHIBIT, ADVERB, 1),
        ],
    }


def adverb_rules():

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


CHINESE_READOUT_RULES = {
    VERB: [LEX, SUBJ, OBJ, ADJ, ADVERB, DET],
    SUBJ: [LEX, ADJ, ADJ2, ADJ3, DET],
    OBJ: [LEX, ADJ, ADJ2, ADJ3, DET],
    ADJ: [LEX],
    ADJ2: [LEX],
    ADJ3: [LEX],
    ADVERB: [LEX],
    DET: [LEX],
    LEX: [],
}


PRED_ADJ_READOUT_RULES = {
    ADJ: [LEX, SUBJ, ADVERB, DET, ADJ2, ADJ3],
    ADJ2: [LEX],
    ADJ3: [LEX],
    SUBJ: [LEX, ADJ, ADJ2, ADJ3, DET],
    OBJ: [LEX, ADJ, ADJ2, ADJ3, DET],
    ADVERB: [LEX],
    DET: [LEX],
    VERB: [LEX, SUBJ, OBJ, ADJ, ADVERB, DET],
    LEX: [],
}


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
        area = self.area_by_name[area_name]
        winners = set(area.winners)
        best = None
        score = 0
        for word, info in self.lexeme_dict.items():
            start = info["index"] * area.k
            count = len(winners.intersection(range(start, start + area.k)))
            if count > score:
                best = word
                score = count
        if score >= area.k * min_overlap:
            return best
        return None

    def getActivatedFibers(self, rules):
        pruned = defaultdict(set)
        for from_area, to_areas in self.activated_fibers.items():
            for to_area in to_areas:
                if to_area in rules.get(from_area, []):
                    pruned[from_area].add(to_area)
        return pruned


segment = cn_tokenize.segment


def parse(sentence, p=0.1, project_rounds=20, verbose=False, return_brain=False):
    b = ChineseParserBrain(p=p)
    tokens = segment(sentence)

    has_verb_word = False
    pred_chain = 0
    attr_chain = 0
    for pos, word in enumerate(tokens):
        lexeme = b.lexeme_dict[word]
        cls = lexeme["class"]
        if cls in ("VT", "VI", "VCOP"):
            has_verb_word = True


        if cls == "ADJ":
            j = pos + 1
            while j < len(tokens) and WORD_CLASS.get(tokens[j]) == "ADJ":
                j += 1
            nxt_cls = WORD_CLASS.get(tokens[j]) if j < len(tokens) else None
            if nxt_cls in ("N", "DET"):
                target = (ADJ, ADJ2, ADJ3)[min(attr_chain, 2)]
                rules = attributive_adjective_rules(target)
                attr_chain += 1
                pred_chain = 0
            else:
                if pred_chain == 0:
                    rules = predicate_adjective_rules()
                else:
                    target = (ADJ, ADJ2, ADJ3)[min(pred_chain, 2)]
                    rules = chain_adjective_rules(target, ADJ)
                pred_chain += 1
                attr_chain = 0
        else:
            rules = lexeme
            pred_chain = 0
            attr_chain = 0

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
    result = []

    def read_out(area, path):
        path = path | {area}
        targets = []
        for dest in rules[area]:
            if dest in activated[area] and dest not in path:
                targets.append(dest)
        if LEX not in targets:
            return
        b.project({}, {area: targets})
        head = b.getWord()
        if not head:
            return
        targets.remove(LEX)
        for dest in targets:
            b.project({}, {dest: [LEX]})
            word = b.getWord()
            label = dest
            if dest in (ADJ2, ADJ3):
                label = ADJ
            edge = [head, word, label]
            if word and edge not in result:
                result.append(edge)
        for dest in targets:
            read_out(dest, path)

    read_out(root, set())
    if return_brain:
        return tokens, result, b
    return tokens, result
