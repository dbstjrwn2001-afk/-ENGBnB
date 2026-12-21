import streamlit as st
from streamlit import session_state as s
import writing as w
import grammar as g
import sentence_ai
from lessons import norm
import memory3 as mem
from datetime import timedelta


def submit(db, text, source):
    with st.spinner("문장을 교정하고 이전 영작과 비교하고 있어요."):
        e = w.submit(db, text, source)
    s.last_writing = e["id"]


def form(db, events, go, show_words, free=False):
    source = (
        "한 문장 영작"
        if free
        else st.radio("문장 출처", ["직접 영작", "외부 자료"], horizontal=True)
    )
    st.caption("내가 쓴 문장만 수준 분석에 사용해요. 같은 문장은 한 번만 평가합니다.")
    key = "free" if free else "analysis"
    text = st.text_area(
        "내가 쓴 영어" if free or source == "직접 영작" else "분석할 자료",
        value=s.get("draft_" + key, ""),
        max_chars=500,
        placeholder="오늘 있었던 일을 한 문장으로 써 보세요.",
        key="input_" + key,
    )
    s["draft_" + key] = text
    if st.button("교정하고 분석하기", type="primary", width="stretch"):
        submit(db, text, source)
        st.rerun()
    e = next(
        (
            x
            for x in w.writings(events)
            if x["id"] == s.get("last_writing")
            and (x["source"] == "외부 자료") == (source == "외부 자료")
            and w.norm(text) == w.norm(x["original"])
        ),
        None,
    )
    if e:
        feedback(e, events, go, show_words)
    history(events, go, show_words)


def feedback(e, events, go, show_words):
    with st.container(border=True):
        st.caption(
            e["source"]
            + " · "
            + e["model"]
            + " · "
            + ("평가 반영" if e["assess"] else "평가 제외")
        )
        st.text(e["original"])
        st.success(e["corrected"])
        st.write(e["translation"])
        st.write(e["reason"])
        if e["suggestion"]:
            st.info("선택 개선 · " + e["suggestion"])
        if e["errors"]:
            st.write("복습할 개념 · " + ", ".join(e["errors"]))
        if e["successes"]:
            st.caption("바르게 사용 · " + ", ".join(e["successes"]))
        for row in sentence_ai.structures(e["corrected"]):
            show_words(row)
            st.caption(row["form"] + " · " + row["tense"])
        st.caption("영작 기반 추정 수준 · " + w.level(events))
        if e["errors"] and st.button("관련 문법 보기"):
            go(2, topic=e["errors"][0])
        a, b, c = st.columns(3)
        if a.button("한 문장 연습"):
            go(5, writing_topic=(e["errors"] or [""])[0])
        if b.button("스토리로 확장"):
            go(6, story_seed=e["corrected"])
        if c.button("쉐도잉"):
            go(7, track=e["id"])


def history(events, go, show_words):
    rows = w.writings(events)
    if not rows:
        return
    with st.expander("내 분석 이력 · " + str(len(rows))):
        search = st.text_input("원문 검색")
        for x in reversed(rows):
            if search.casefold() in x["original"].casefold():
                st.caption(x["time"][:10] + " · " + x["source"])
                st.text(x["original"] + " → " + x["corrected"])
                st.write(x["reason"])
                if st.button("교정본 따라 읽기", key="read" + x["id"]):
                    go(7, track=x["id"])


def retry(db, events, e, key, question=None, topic=None):
    target = topic or (question["topic"] if question else e["errors"][0])
    answer = question["answer"] if question else e["corrected"]
    prompt = question["prompt"] if question else e["original"]
    st.text(prompt)
    a = st.text_input("영어 답변", key="answer" + key)
    if st.button("답변 확인", key="retry" + key, disabled=not a.strip()):
        ok = norm(a) == norm(answer)
        reason = "모범 답안과 일치해요."
        if not ok:
            if not g.llm.enabled():
                st.info("대체 답안은 AI 연결 후 확인할 수 있어요.")
                return
            with st.spinner("의미와 문법 확인 중"):
                ok, reason = g.grade(
                    dict(
                        mode="문장 고쳐 쓰기" if not question else "영작",
                        prompt=prompt,
                        topic=target,
                        answer=answer,
                    ),
                    a,
                )
        if question and question.get("word") and ok:
            import re

            if not re.search(
                r"(?<![a-z])" + re.escape(question["word"]["en"]) + r"(?![a-z])",
                a,
                re.I,
            ):
                ok = False
                reason = "지정된 단어를 포함해서 다시 써 보세요."
        active = next((d for d in w.latest(events) if d["topic"] == target), None)
        if active:
            accept(db, active)
        record = db.add(
            "맞춤 복습",
            strategy=active.get("strategy", "기본") if active else "기본",
            recommendation=active["id"] if active else None,
            ref=e["id"],
            exercise=key,
            response=a,
            passed=ok,
            answer=answer,
            reason=reason,
            topic=target,
        )
        w.on_event(db, record)
        if not ok:
            st.session_state.review_feedback = reason
        st.rerun()
    last = next(
        (
            v
            for v in reversed(events)
            if v.get("exercise") == key and v["kind"] == "맞춤 복습"
        ),
        None,
    )
    if last:
        (st.success if last["passed"] else st.warning)(
            "정답" if last["passed"] else "다시 연습해 보세요."
        )
        if last["passed"]:
            st.caption(
                "복습 성공을 기록했어요. 다음 두 번의 새 영작에서 이 문법을 정확히 사용하면 개선으로 표시해요."
            )
        st.text(last["response"] + " → " + last["answer"])
        st.write(last["reason"])


def accept(db, d):
    db.add(
        "추천 수락",
        key="accepted-" + d["id"],
        ref=d["id"],
        topic=d["topic"],
        goal=d["goal"],
    )


def recommendations(db, events, go, home=False):
    if "review_feedback" in st.session_state:
        st.warning(st.session_state.pop("review_feedback"))
    cards = list(w.latest(events))
    if cards and any(d.get("word") for d in cards):
        active = {v["id"] for v in mem.candidates(mem.library(db))}
        cards = [d for d in cards if not d.get("word") or d["word"]["id"] in active]
    cards.sort(
        key=lambda d: (bool(d.get("word")), len(d["mistakes"]), d["time"]), reverse=True
    )
    entries = {e["id"]: e for e in w.writings(events)}
    states = {v["topic"]: v for v in events if v["kind"] == "개인 코치"}
    failed = [t for t, v in states.items() if v["action"] == "error"]
    if w.state(events)[0].get("intervention") == "끄기":
        st.caption("설정에서 영작 코치 추천을 켤 수 있어요.")
        failed = []
    if failed:
        st.warning("추천을 생성하지 못했어요 · " + ", ".join(failed))
        if st.button("추천 다시 분석"):
            event = db.add("추천 재요청")
            w.evaluate(db, dict(event, errors=failed, successes=[]), True)
            st.rerun()
    if not cards and not failed:
        st.info(
            "직접 쓴 문장이 쌓이면 반복되는 실수를 찾아 알려드려요."
            if not entries
            else "지금은 새로 추천할 복습이 없어요."
        )
    for d in cards[:1] if home else cards:
        t = d["topic"]
        k = d["id"]
        with st.container(border=True):
            st.caption(d["source"] + "  /  " + d["goal"])
            st.subheader(t + " 연습")
            st.write(f"최근 사용 {len(d['refs'])}회 중 {len(d['mistakes'])}회 오류")
            if t == "과거" and "분사" in d["reason"]:
                st.write("과거의 일을 표현할 때 동사의 과거형을 다시 연습해 보세요.")
            else:
                st.write(d["reason"])
            e = entries[d["mistakes"][-1]]
            st.text(e["original"] + " → " + e["corrected"])
            if d.get("word"):
                word = d["word"]
                st.info(
                    f"단어 오답 {word['count']}회 · {word['en']} ({word['ko']})도 함께 써 보세요."
                )
            if home:
                if st.button("내 문장으로 복습", type="primary"):
                    accept(db, d)
                    go(9)
            else:
                unit = g.UNITS[t]
                st.write(unit["rule"])
                st.write(unit["use"])
                st.caption("이번 학습 방식 · " + d.get("strategy", "기본"))
                if d.get("strategy") == "빈칸":
                    st.text(
                        "빈칸 연습 · "
                        + unit["examples"][0][0].split("[")[0]
                        + "___"
                        + unit["examples"][0][0].split("]")[-1]
                    )
                    if st.button("빈칸 문제 풀기", key="cloze" + k):
                        accept(db, d)
                        go(2, topic=t)
                    with st.expander("힌트 확인"):
                        st.write(unit["examples"][0][0])
                if d["action"] == "explain" or d.get("strategy") == "비교":
                    st.table(
                        [
                            {
                                "내 표현": entries[r]["original"],
                                "교정": entries[r]["corrected"],
                            }
                            for r in d["mistakes"]
                        ]
                    )
                    if t == "과거":
                        st.code("과거 ● ──────── 현재 ○ ──────── 미래 ○")
                    st.text(e["original"] + " → " + e["corrected"])
                    st.write(unit["compare"])
                    st.info(unit["tip"])
                else:
                    example, meaning = unit["examples"][0]
                    st.text(example.replace("[", "").replace("]", "") + " · " + meaning)
                with st.expander("수정 이유와 이전 문장 보기"):
                    for ref in d["mistakes"]:
                        x = entries[ref]
                        st.text(x["original"] + " → " + x["corrected"])
                        st.write(x["reason"])
                if st.button("개념 학습", key="concept" + k):
                    go(2, topic=t)
                with st.expander("내 문장 다시 쓰기"):
                    retry(db, events, e, "review" + e["id"] + t, topic=t)
                with st.expander("새로운 상황으로 연습", expanded=True):
                    retry(db, events, e, k, d)
                a, b = st.columns(2)
                if a.button("교정문으로 쉐도잉", key="shadow" + k):
                    accept(db, d)
                    go(7, track=e["id"])
                if b.button("스토리로 이어 쓰기", key="story" + k):
                    accept(db, d)
                    go(
                        6,
                        story_seed="",
                        title=d["goal"] + " · " + t + "로 쓰는 이야기",
                        story_hint=d["prompt"],
                    )
                if st.button("새 영작으로 개선 확인", key="new" + k):
                    go(4)
            if st.button("나중에 하기", key="later" + k):
                db.add(
                    "나중에",
                    ref=k,
                    goal=d["goal"],
                    topic=t,
                    until=str(mem.day() + timedelta(days=mem.RULE["later_days"])),
                )
                st.rerun()
            if st.button("이 목표에서 추천 숨기기", key="hide" + k):
                db.add("추천 거절", ref=k, topic=t, goal=d["goal"])
                st.rerun()
    if not home:
        with st.expander("추천 및 보류 내역"):
            for r in reversed(events):
                if r["kind"] in (
                    "개인 코치",
                    "분석 보류",
                    "추천 거절",
                    "나중에",
                    "추천 수락",
                ):
                    st.caption(
                        r["time"][:10]
                        + " · "
                        + r["kind"]
                        + " · "
                        + r.get("topic", "")
                        + " "
                        + r.get("reason", "")
                    )


def report(events):
    by = w.evidence(events)
    st.subheader("내 영작으로 본 문법")
    st.write("학습용 추정 · " + w.level(events))
    st.caption(
        "직접 쓴 문장 기준입니다. 정식 어학 등급이 아니며, 복습 답변은 별도로 계산해요."
    )
    rows = []
    for t in g.UNITS:
        uses = by.get(t, [])
        hits = sum(ok for _, ok in uses)
        reviews = [e for e in events if e["kind"] == "맞춤 복습" and e["topic"] == t]
        rows.append(
            {
                "개념": t,
                "사용": len(uses),
                "오류": len(uses) - hits,
                "이해도": f"{hits / len(uses):.0%}" if uses else "분석 자료 부족",
                "최근 개선": "개선"
                if len(uses) >= 3
                and hits < len(uses)
                and all(ok for _, ok in uses[-2:])
                else "—",
                "복습 성공": f"{sum(x['passed'] for x in reviews)}/{len(reviews)}",
            }
        )
    st.dataframe(sorted(rows, key=lambda r: -r["사용"]), hide_index=True)


def tree(events, scores, go):
    by = w.evidence(events)
    st.caption("분류별 추천 순서예요. 어떤 단원이든 바로 열 수 있어요.")
    for group, topics in g.GROUPS.items():
        with st.expander(f"{group} · {len(topics)}개 단원"):
            for j, t in enumerate(topics):
                uses = by.get(t, [])
                mark = "분석 자료 부족"
                if uses:
                    mark = f"영작 {sum(ok for _, ok in uses)}/{len(uses)}회 성공"
                    if not uses[-1][1]:
                        mark += " · 복습 필요"
                if scores.get(t):
                    mark += f" · 문제 {sum(scores[t])}/{len(scores[t])}회 성공"
                if st.button(f"{j + 1}. {t}　{mark}", key="tree" + t):
                    go(2, topic=t)
