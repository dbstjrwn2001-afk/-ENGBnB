"""Append-only writing evidence. External, duplicate and guided text are not new ability samples."""

import hashlib, re
from collections import defaultdict
from sentence_ai import Correction, structures
from grammar import UNITS
from storage import state
import learning_ai as llm
import tutor


class Analysis(Correction):
    errors: list[str]
    successes: list[str]


def norm(text):
    return " ".join(text.casefold().replace("’", "'").split()).rstrip(".!?")


def fingerprint(text):
    return hashlib.sha256(norm(text).encode()).hexdigest()


def analyze(text, p):
    r = llm.ask(
        Analysis,
        """You teach English. Correct only definite grammar or spelling errors. Preserve wording and meaning. Copy correct sentences unchanged. translation: Korean. reason: 간결한 한국어로 실제 수정 전후와 문법 이유만 설명. suggestion: optional style only or empty. errors: exact labels from units for incorrect grammar in the ORIGINAL. successes: exact labels for demonstrably correct grammar in the ORIGINAL. Never score unused or uncertain topics. Use 과거 for simple past errors. No more than 4 labels each.""",
        dict(english=text, level=p["level"], units=list(UNITS)),
        0.05,
    )
    en = r["corrected"].strip()
    if not re.search("[a-zA-Z]", en) or not re.search("[가-힣]", r["translation"]):
        raise ValueError("invalid analysis")
    changed = norm(text) != norm(en)
    bad = set(r["errors"]) & UNITS.keys() if changed else set()
    good = set(r["successes"]) & UNITS.keys()
    parsed = structures(en)
    forms = {f"{n}형식" for n in range(1, 6)}
    good -= forms | {"8품사", "문장 성분", "현재", "과거", "미래"}
    if not re.search(
        r"\b(in|on|at|since|for|during|by|until|from|before|after)\b", text, re.I
    ):
        good.discard("시간 전치사")
    bad -= {"8품사", "문장 성분"}
    if len(parsed) == 1:
        form = parsed[0]["form"].split()[0]
        if form in forms and not changed:
            good.add(form)
        tense = parsed[0]["tense"]
        if tense in ("과거", "현재", "미래"):
            if not changed:
                good.add(tense)
            elif (
                tense == "과거"
                and re.search(r"\b(yesterday|last|ago)\b", text, re.I)
                and any(
                    w["role"] == "V" and w["word"].lower() not in norm(text).split()
                    for w in parsed[0]["words"]
                )
            ):
                bad.add("과거")
    if not changed:
        r["reason"] = "문법상 고칠 부분이 없어요."
    return dict(
        r,
        original=text,
        errors=sorted(bad),
        successes=sorted(good - bad),
        model=llm.label(),
        version=2,
    )


def writings(events):
    return [e for e in events if e["kind"] == "영작 분석"]


def evidence(events):
    by = defaultdict(list)
    for e in writings(events):
        if not e["assess"]:
            continue
        for t in e["errors"] + e["successes"]:
            by[t].append((e, t not in e["errors"]))
    return by


def level(events):
    rows = [
        e for e in writings(events) if e["assess"] and (e["errors"] or e["successes"])
    ][-20:]
    if len(rows) < 3:
        return "분석 자료 부족"
    correct = {t for e in rows for t in e["successes"]}
    accuracy = sum(not e["errors"] for e in rows) / len(rows)
    advanced = sum(UNITS[t]["level"] != "초급" for t in correct)
    return (
        "B1 이상"
        if advanced >= 4 and accuracy >= 0.75
        else "A2"
        if len(correct) >= 3 and accuracy >= 0.5
        else "A1"
    )


def latest(events):
    dismissed = {e["ref"] for e in events if e["kind"] == "추천 거절"}
    seen = set()
    for e in reversed(events):
        if e["kind"] != "개인 코치" or e["topic"] in seen:
            continue
        seen.add(e["topic"])
        if e["action"] in ("practice", "explain") and e["id"] not in dismissed:
            yield e


def evaluate(db, event, force=False):
    events = db.read()
    p = state(events)[0]
    by = evidence(events)
    topics = event["errors"] + event["successes"]
    if not topics:
        topics = [""]
    for t in topics:
        samples = by[t][-5:]
        failures = [e for e, ok in samples if not ok]
        hits = [ok for _, ok in samples]
        past = [e for e in events if e["kind"] == "개인 코치" and e["topic"] == t]
        last = past[-1] if past else None
        reason = ""
        if not t:
            reason = "판단 가능한 문법 근거 부족"
        elif hits[-2:] == [True, True]:
            reason = "최근 두 번 연속 정확히 사용 · 복습 보류"
        elif len(failures) < 2:
            reason = "반복 오류 근거 부족"
        elif hits[-1] and not force:
            continue
        elif any(
            e["kind"] == "추천 거절" and e["topic"] == t and e["goal"] == p["goal"]
            for e in events
        ):
            reason = "같은 목표에서 사용자가 거절한 추천"
        key = "coach2-" + event["id"] + "-" + t
        trace = []
        context = dict(
            event=event["id"],
            topic=t,
            goal=p["goal"],
            style=p["style"],
            level=level(events),
            history=[(e["original"], e["corrected"], ok) for e, ok in samples],
            mastery={
                k: [sum(ok for _, ok in rows), len(rows)] for k, rows in by.items()
            },
            change_style=bool(
                last and last["action"] in ("practice", "explain") and not force
            ),
        )
        if context["change_style"]:
            context["previous"] = last["lesson"]
            context["avoid"] = last["answer"]
            context["style"] = "기존 설명과 다른 방식으로 오답과 정답을 대조"
        if not db.add("판단 접수", key="claim-" + key):
            continue
        if reason:
            d = dict(action="wait", reason=reason)
        else:
            try:
                d = tutor.decide(context, trace)
                if d["action"] != "wait":
                    if norm(d["answer"]) in {
                        norm(e["corrected"]) for e in writings(events)
                    }:
                        raise ValueError("duplicate")
                    if context["change_style"]:
                        example = failures[-1]
                        d.update(
                            action="explain",
                            lesson=example["original"]
                            + " → "
                            + example["corrected"]
                            + "\n\n"
                            + UNITS[t]["compare"]
                            + " "
                            + d["lesson"],
                        )
            except Exception as ex:
                d = dict(action="error", reason="추천 생성 실패 · " + type(ex).__name__)
        db.add(
            "개인 코치",
            key=key,
            topic=t,
            goal=p["goal"],
            style=context["style"],
            source="Deep Agents · " + llm.label() if not reason else "사전 검사",
            tools=trace,
            refs=[e["id"] for e, _ in samples],
            mistakes=[e["id"] for e in failures],
            **d,
        )


def submit(db, text, source):
    text = text.strip()
    if not re.search("[a-zA-Z]", text):
        raise ValueError("영어 문장을 입력하세요.")
    events = db.read()
    fp = fingerprint(text)
    external = source == "외부 자료"
    key = ("external-" if external else "writing-") + fp
    same = next((e for e in writings(events) if e["id"] == key), None)
    if same:
        db.add("분석 보류", ref=key, reason="중복 영작 · 이전 결과 재사용")
        return same
    r = analyze(text, state(events)[0])
    copied = any(
        norm(e["corrected"]) == norm(text) or e["fingerprint"] == fp
        for e in writings(events)
    ) or any(
        norm(e.get("answer", "")) == norm(text)
        for e in events
        if e["kind"] == "개인 코치"
    )
    e = db.add(
        "영작 분석",
        key=key,
        source=source,
        assess=not external and not copied,
        fingerprint=fp,
        **r,
    )
    if not e:
        return next(x for x in db.read() if x["id"] == key)
    if e["assess"]:
        evaluate(db, e)
    return e


def refresh(db, event):
    by = evidence(db.read())
    topics = [t for t, rows in by.items() if sum(not x[1] for x in rows[-5:]) >= 2]
    if topics:
        evaluate(db, dict(event, errors=topics, successes=[]), True)


def story(db, body):
    from sentence_ai import parser

    rows = []
    for sentence in parser()(body).sents:
        if not re.search("[a-zA-Z]", sentence.text):
            continue
        e = submit(db, sentence.text, "스토리 영작")
        analysis = structures(e["corrected"])
        if not analysis:
            raise ValueError("unparsed")
        topic = (e["errors"] or e["successes"] or ["분석 보류"])[0]
        rows.append(dict(e, **analysis[0], topic=topic))
    if not rows:
        raise ValueError("no English sentence")
    return dict(
        sentences=rows,
        correct=all(norm(x["original"]) == norm(x["corrected"]) for x in rows),
    )
