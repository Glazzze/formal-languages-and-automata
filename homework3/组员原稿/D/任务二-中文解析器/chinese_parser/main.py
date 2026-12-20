from chinese_parser import parse
from test_cases import TEST_CASES
from test_cases_c import TEST_CASES_C


def show(deps):
    words = []
    for head, word, label in deps:
        words.append(f"{head} --{label}--> {word}")
    return "，".join(words) or "无"


def main():
    cases = TEST_CASES + TEST_CASES_C
    failed = []
    for case in cases:
        num = case["id"]
        print(f"\n[{num}] {case['pattern']}  {case['sentence']}")
        print("预期", show(case["deps"]))
        try:
            tokens, deps = parse(case["sentence"])
        except Exception as err:
            print("解析失败", err)
            failed.append(num)
            continue
        print("分词", " / ".join(tokens))
        print("实际", show(deps))
        want = set(case["deps"])
        got = set()
        for edge in deps:
            got.add(tuple(edge))
        if got == want:
            print("通过")
        else:
            failed.append(num)
            print("缺少", show(sorted(want - got)))
            print("多余", show(sorted(got - want)))

    print(f"\n通过 {len(cases) - len(failed)}/{len(cases)}")
    if failed:
        print("未通过", " ".join(failed))
        raise SystemExit(1)


if __name__ == "__main__":
    main()
