from pathlib import Path
import random, re, uuid
from pydantic import BaseModel, Field
import learning_ai as llm
from lessons import norm

LEVEL = ["초급", "중급", "고급"]
MODES = [
    "객관식",
    "빈칸 채우기",
    "문장 오류 찾기",
    "문장 고쳐 쓰기",
    "문장 변환",
    "단어 배열",
    "영작",
]
UNITS = {}
GROUPS = {}
for line in (
    Path(__file__).with_name("grammar.psv").read_text(encoding="utf-8-sig").splitlines()
):
    if line.startswith("#"):
        group = line[1:]
        GROUPS[group] = []
        continue
    if not line.strip():
        continue
    level, t, rule, use, compare, tip, ex, bad, ko, other, meaning = line.split("|")
    assert t not in UNITS
    GROUPS[group].append(t)
    UNITS[t] = dict(
        group=group,
        level=LEVEL[int(level) - 1],
        rule=rule,
        use=use,
        compare=compare,
        tip=tip,
        examples=[(ex, ko), (other, meaning)],
        bad=bad.strip(),
    )


def split(text):
    answer = re.search(r"\[(.+?)\]", text)[1]
    return (
        text.replace("[", "").replace("]", ""),
        answer,
        text.replace("[" + answer + "]", "____"),
    )


def wrong(u):
    en, key, blank = split(u["examples"][0][0])
    return " ".join(blank.replace("____", u["bad"]).split())


class Example(BaseModel):
    sentence: str = Field(min_length=4)
    korean: str = Field(min_length=2)
    target: str = Field(min_length=1)
    incorrect: str = Field(min_length=1)
    explanation: str = Field(min_length=3)


class Check(BaseModel):
    valid: bool
    reason: str


class Extra(BaseModel):
    explanation: str
    sentence: str
    korean: str


def extra(t, request):
    return llm.ask(
        Extra,
        "Explain the grammar point in simple Korean. Give one new natural English example and its Korean translation.",
        [t, UNITS[t], request],
    )


class Review(Check):
    korean: str
    explanation: str


def verify(data):
    return llm.ask(
        Review,
        "Independently review this English teaching exercise. Check that the correct English sentence is natural and demonstrates the topic, Korean translation and explanation are accurate, and the replacement makes a genuine grammar error. Reject ambiguous distractors. In korean, supply a polished natural Korean translation of the CORRECT English sentence; fix any awkward Korean. In explanation, give a precise short Korean explanation naming the rule and relevant form. Use a single Korean phrase under 12 words for reason.",
        data,
        0.05,
    )


class Transformation(BaseModel):
    source: str
    instruction: str
    answer: str
    explanation: str


def transform(t, level, previous):
    passive = "수동태" in t
    for _ in range(3):
        task = (
            "능동문을 수동문으로 바꾸세요. 원문의 행위자와 목적어를 모두 유지하고 by를 쓰세요."
            if passive
            else f"{t} 구문을 사용하도록 변환하세요."
        )
        data = llm.ask(
            Transformation,
            "영문법 변환 문제 1개를 만드세요. source는 변환 전의 올바른 영어 문장, answer는 원문의 인물, 대상, 동작을 모두 그대로 유지한 변환 후 영어 문장입니다. instruction은 한 줄 한국어 지시문, explanation은 한 줄 한국어 해설입니다. 단어를 다른 예로 바꾸지 마세요. "
            + (
                "source는 반드시 주어 + 타동사 + 목적어 순서의 영어 능동문이어야 합니다. answer는 목적어로 시작하고 by와 행위자로 끝나는 영어 수동문입니다."
                if passive
                else "원문과 정답의 문장 구조가 달라야 합니다."
            ),
            [task, t, UNITS[t]["rule"], level, previous[-8:]],
            0.45,
        )
        source, answer = data["source"], data["answer"]
        if norm(source) == norm(answer) or answer in previous:
            continue
        if not all(
            re.search("[가-힣]", data[k]) for k in ("instruction", "explanation")
        ):
            continue

        def terms(text):
            return set(re.findall("[a-z]+", text.lower())) - set(
                "a an the is are was were be been has have had would could can should will do did does by to of at".split()
            )

        if not terms(source) & terms(answer):
            continue
        if passive:
            if " by " in source.lower() or " by " not in answer.lower():
                continue
            obj, subject = answer.lower().rsplit(" by ", 1)
            if not (terms(obj) & terms(source) and terms(subject) & terms(source)):
                continue
            if not re.search(r"\b(?:is|are|was|were|been|be)\b", obj):
                continue
            data["instruction"] = task
        review = llm.ask(
            Check,
            "두 영어 문장에서 주체, 대상, 동작이 유지되고 지시한 문법 변환이 정확할 때만 valid를 true로 설정하세요. 한국어 한 줄 근거를 쓰세요.",
            [t, data],
            0.05,
        )
        if review["valid"]:
            return dict(
                grammar=True,
                topic=t,
                mode="문장 변환",
                answer=data["answer"],
                prompt=data["instruction"] + "  /  " + data["source"],
                en=data["answer"],
                why=data["explanation"],
                options=[],
                verified=review["reason"],
                uid=uuid.uuid4().hex,
            )
    raise ValueError("문장 변환 검증 실패 · 다시 시도하세요.")


def create(t, level, mode, previous):
    if mode == "문장 변환":
        return transform(t, level, previous)
    u = UNITS[t]
    for _ in range(3):
        d = llm.ask(
            Example,
            "Create ONE NEW English grammar exercise seed. sentence: a natural complete correct English sentence demonstrating the requested rule. korean: exact Korean translation. target: exact unique substring in sentence that tests the rule (one or two words). incorrect: a grammatically WRONG replacement of target in this specific sentence, not a synonym. explanation: one accurate Korean sentence under 15 words about the correct form. Use different vocabulary from excluded examples. No brackets.",
            dict(
                topic=t,
                rule=u["rule"],
                difficulty=level,
                mode=mode,
                excluded=previous[-10:] + [split(x)[0] for x, _ in u["examples"]],
                context=random.choice(
                    [
                        "travel",
                        "friends",
                        "city",
                        "food",
                        "music",
                        "school",
                        "weekend",
                        "nature",
                        "shopping",
                        "work",
                    ]
                ),
            ),
            0.65,
        )
        en = d["sentence"].strip()
        target = d["target"].strip()
        bad = d["incorrect"].strip()
        if (
            not target
            or not bad
            or norm(target) == norm(bad)
            or not re.search("[가-힣]", d["korean"])
            or not re.search("[가-힣]", d["explanation"])
        ):
            continue
        if any(
            norm(en) == norm(x)
            for x in previous + [split(x)[0] for x, _ in u["examples"]]
        ):
            continue
        matches = list(re.finditer(r"(?<!\w)" + re.escape(target) + r"(?!\w)", en))
        if len(matches) != 1:
            continue
        a, b = matches[0].span()
        blank = en[:a] + "____" + en[b:]
        incorrect = en[:a] + bad + en[b:]
        review = verify(
            dict(
                topic=t,
                correct=en,
                wrong=incorrect,
                meaning=d["korean"],
                explanation=d["explanation"],
            )
        )
        if review["valid"] and all(
            re.search("[가-힣]", review[k]) for k in ["korean", "explanation"]
        ):
            return build(
                t,
                mode,
                en,
                review["korean"],
                blank,
                target,
                bad,
                review["explanation"],
                review["reason"],
            )
    raise ValueError(f"{t} 검증을 통과한 문제가 없어요. 다시 시도하세요.")


def build(t, mode, en, ko, blank, target, bad, why, verified=""):
    opts = []
    answer = en
    if mode in MODES[:2]:
        prompt = ko + "  /  " + blank
        answer = target
        if mode == "객관식":
            opts = [target, bad]
            random.shuffle(opts)
    elif mode == "문장 오류 찾기":
        prompt = "잘못된 부분만 그대로 입력하세요.  /  " + blank.replace("____", bad)
        answer = bad
    elif mode == "문장 고쳐 쓰기":
        prompt = "바르게 고쳐 문장 전체를 쓰세요.  /  " + blank.replace("____", bad)
    elif mode == "단어 배열":
        words = en.rstrip(".?!").split()
        n = random.randrange(1, len(words))
        prompt = ko + "  /  " + " · ".join(words[n:] + words[:n])
    else:
        prompt = ko + "  /  " + t + " 사용"
    return dict(
        grammar=True,
        topic=t,
        mode=mode,
        answer=answer,
        prompt=prompt,
        en=en,
        why=why,
        options=opts,
        verified=verified,
        uid=uuid.uuid4().hex,
    )


def practice(t, mode="빈칸 채우기", index=1):
    u = UNITS[t]
    if mode in ["객관식", "문장 오류 찾기", "문장 고쳐 쓰기"]:
        index = 0
    ex, ko = u["examples"][index]
    en, answer, blank = split(ex)
    return build(
        t, mode, en, ko, blank, answer, u["bad"], u["tip"] + " " + u["compare"]
    )


def grade(q, a):
    if norm(a) == norm(q["answer"]):
        return True, "모범 답안과 일치해요."
    if q["mode"] == "객관식":
        return False, q["why"]
    if q["mode"] == "단어 배열" and sorted(norm(a)) != sorted(norm(q["answer"])):
        return False, "주어진 단어를 빠짐없이 사용하세요."
    if not llm.enabled():
        return None, "다른 답도 가능해요. 모범 답안과 비교해 직접 확인하세요."
    result = llm.ask(
        Check,
        "Grade the submitted answer for this task. Accept alternative answers if grammatically correct, meet the requested form and preserve the meaning. A blank needs only missing words, error identification needs the erroneous part. Reject misspellings. Explain briefly in Korean.",
        dict(
            task=q["prompt"],
            mode=q["mode"],
            topic=q["topic"],
            reference=q["answer"],
            submission=a,
        ),
        0.05,
    )
    return result["valid"], result["reason"]
