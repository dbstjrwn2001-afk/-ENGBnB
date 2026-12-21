"""Views for the current learner only. Never accepts an owner from the browser."""

import os, hmac, re
from collections import Counter, defaultdict
from datetime import timedelta
import streamlit as st
import memory3 as m
import writing as w
from storage import state
from grammar import UNITS


def preferences(p):
    a, b = st.columns(2)
    target = a.text_input(
        "목표 수준", p.get("target", ""), placeholder="예: 오픽 IH", max_chars=40
    )
    interest = b.text_input("관심 주제", p.get("interest", ""), max_chars=60)
    minutes = a.number_input(
        "하루 학습 가능 시간 (분)", 0, 1440, p.get("minutes", 0), help="0은 미설정"
    )
    deadline = b.date_input("시험일 또는 목표일", value=p.get("deadline") or None)
    freq = ["필요할 때", "하루 한 번"]
    modes = ["맞춤 추천", "끄기"]
    return dict(
        target=target,
        interest=interest,
        minutes=minutes,
        deadline=str(deadline) if deadline else "",
        frequency=a.selectbox(
            "자동 추천 빈도", freq, index=freq.index(p.get("frequency", freq[0]))
        ),
        intervention=b.selectbox(
            "영작 코치 개입", modes, index=modes.index(p.get("intervention", modes[0]))
        ),
    )


def snapshot(db, events, go):
    stats = m.progress(events, w.evidence(events))
    better = [t for t, r in stats.items() if r["improved"]]
    if better:
        st.success("새 영작에서 개선된 문법 · " + ", ".join(better[:5]))
    p = state(events)[0]
    if p.get("intervention") == "끄기":
        return
    lib = m.library(db)
    words = m.candidates(lib)
    if (
        words
        and not list(w.latest(events))
        and not any(m.blocked(events, t, p) for t in stats if stats[t]["weak"])
    ):
        word = words[0]
        with st.container(border=True):
            st.caption("단어 시험 기록 기반 제안")
            st.write(f"{word['en']} · {word['ko']} · 오답 {word['count']}회")
            if st.button("이 단어로 한 문장 쓰기"):
                go(5, writing_topic="", word_hint=word["en"])
    t = m.quiz_hint(events)
    if t and not stats.get(t, {}).get("improved") and not m.blocked(events, t, p):
        if st.button("문제에서 반복한 오류 복습 · " + t):
            go(2, topic=t)
    counts, texts = m.terms(events)
    if len(texts) >= m.RULE["min_samples"]:
        common = [
            a
            for a, n in counts.most_common()
            if n >= m.RULE["repeat"] and sum(a in text.split() for text in texts) >= 3
        ]
        if common:
            st.caption(
                "표현 연습 · 최근 자주 쓴 단어 "
                + common[0]
                + " 대신 다른 표현을 써 보세요."
            )
        recent = [
            not x["errors"]
            for x in w.writings(events)
            if x["assess"] and (x["errors"] or x["successes"])
        ][-m.RULE["window"] :]
        if len(recent) >= m.RULE["window"]:
            rate = sum(recent) / len(recent)
            if rate >= m.RULE["high"]:
                st.caption(
                    "최근 영작이 안정적이에요. 접속사를 넣어 더 긴 문장에 도전해 보세요."
                )
            elif rate <= m.RULE["low"]:
                st.caption("이번에는 주어와 동사만으로 짧게 시작해 보세요.")


def pct(a, b):
    return f"{a / b:.0%}" if b else "자료 부족"


def report(db, events):
    p = state(events)[0]
    st.subheader("학습 목표와 변화")
    st.write(p["goal"] + " · 목표 " + (p.get("target") or "미설정"))
    if p.get("deadline"):
        st.caption("목표일 " + p["deadline"])
    lib = m.library(db)
    if lib is None:
        st.warning("단어 기록을 불러오지 못했어요.")
    stats = m.progress(events, w.evidence(events))
    period = st.radio("모아 보기", ["일별", "주별", "월별"], horizontal=True)

    def bucket(e):
        day = m.day(e["time"])
        return (
            str(day - timedelta(days=day.weekday()))
            if period == "주별"
            else str(day)[:7]
            if period == "월별"
            else str(day)
        )

    rows = defaultdict(Counter)
    for e in events:
        k = e["kind"]
        if k == "영작 분석" and e["assess"]:
            row = rows[bucket(e)]
            row["영작"] += 1
            row["오류"] += len(e["errors"])
            row["사용"] += len(e["errors"]) + len(e["successes"])
        elif k in ("따라 읽기", "맞춤 복습"):
            rows[bucket(e)][k] += 1
            rows[bucket(e)][k + " 성공"] += int(e["passed"])
        elif "ok" in e:
            rows[bucket(e)]["문제"] += 1
    if lib:
        for exam in lib.tests.values():
            for item in exam["items"]:
                if item["status"] in ("정답", "오답"):
                    rows[bucket(exam)]["단어"] += 1
                    rows[bucket(exam)]["단어 정답"] += item["status"] == "정답"
    if rows:
        data = []
        for d, x in sorted(rows.items()):
            data.append(
                {
                    "기간": d,
                    "영작": x["영작"],
                    "문제": x["문제"],
                    "단어": x["단어"],
                    "문법 오류율": pct(x["오류"], x["사용"]),
                    "단어 정답률": pct(x["단어 정답"], x["단어"]),
                    "복습 성공": pct(x["맞춤 복습 성공"], x["맞춤 복습"]),
                    "쉐도잉 통과": pct(x["따라 읽기 성공"], x["따라 읽기"]),
                }
            )
        import pandas as pd

        st.bar_chart(
            pd.DataFrame(data).set_index("기간")[["영작", "문제", "단어"]],
            color=["#df475b", "#5078ae", "#efb971"],
        )
        st.dataframe(data, hide_index=True)
        if len(data) >= 2:
            prev, current = (rows[key] for key in sorted(rows)[-2:])
            if min(prev["사용"], current["사용"]) >= m.RULE["min_samples"]:
                change = current["오류"] / current["사용"] - prev["오류"] / prev["사용"]
                st.write(f"최근 두 관찰 기간의 문법 오류율 변화 {change * 100:+.1f}%p")
            else:
                st.caption("기간별 개선을 판단할 표본이 부족해요.")
        st.caption(
            "주별은 월요일 시작 · 단어는 채점 확정 답변 기준 · 적은 표본은 비교에 주의하세요."
        )
    offers = {
        e["id"]
        for e in events
        if e["kind"] == "개인 코치" and e["action"] in ("practice", "explain")
    }
    accepted = {e["ref"] for e in events if e["kind"] == "추천 수락"}
    st.write("추천 수락률 · " + pct(len(accepted & offers), len(offers)))
    if stats:
        weak = [t for t, r in stats.items() if r["weak"]]
        if weak:
            st.write("다시 연습할 단원 · " + ", ".join(weak))
        after = {}
        for t, uses in w.evidence(events).items():
            practice = [
                e for e in events if e["kind"] == "맞춤 복습" and e["topic"] == t
            ]
            if not practice:
                continue
            cut = practice[-1]["time"]
            prior = [ok for e, ok in uses if e["time"] < cut][-m.RULE["window"] :]
            later = [ok for e, ok in uses if e["time"] > cut][: m.RULE["window"]]
            after[t] = {
                "단원": t,
                "복습 전 성공": f"{sum(prior)}/{len(prior)}",
                "복습 후 새 영작": f"{sum(later)}/{len(later)}"
                if later
                else "자료 부족",
                "변화": f"{100 * (sum(later) / len(later) - sum(prior) / len(prior)):+.1f}%p"
                if min(len(later), len(prior)) >= m.RULE["min_samples"]
                else "표본 부족",
            }
        if after:
            st.write("마지막 복습 전후의 독립 영작")
            st.dataframe(list(after.values()), hide_index=True)
    with st.expander("학습 방식별 복습과 세부 문법 기록"):
        for k, (a, b) in m.strategies(events).items():
            st.write(f"{k} · 복습 성공 {a}/{b}")
        if stats:
            st.dataframe(
                [
                    {
                        "단원": t,
                        "최근 정확도": pct(r["recent"], 1),
                        "연속 성공(+) / 실패(-)": r["streak"],
                        "최근 오류": (r["last_error"] or "")[:10],
                        "최근 복습": (r["review"] or "")[:10],
                        "복습 후보일": r["due"],
                        "표본": r["confidence"],
                    }
                    for t, r in stats.items()
                ],
                hide_index=True,
            )
        counts, texts = m.terms(events)
        if counts:
            st.caption(
                f"네 글자 이상 영어 단어 {sum(counts.values())}개 중 서로 다른 단어 {len(counts)}개"
            )
        if counts:
            st.write(
                "자주 쓴 단어 · "
                + ", ".join(f"{a} {n}회" for a, n in counts.most_common(8))
            )
        if lib:
            words = [wrd for b in lib.books.values() for wrd in b["words"]]
            if words:
                st.dataframe(
                    [
                        {
                            "단어": v["en"],
                            "영작 사용": sum(
                                bool(
                                    re.search(
                                        r"\b" + re.escape(v["en"]) + r"\b", s, re.I
                                    )
                                )
                                for s in texts
                            ),
                            "오답": len(lib.wrong[v["id"]]),
                            "복습 완료": v["id"] in lib.done,
                        }
                        for v in words
                    ],
                    hide_index=True,
                )


def activity(events):
    secret = os.getenv("ENGBNB_ACTIVITY_PASSWORD", "")
    if not secret:
        return
    with st.expander("Agent Activity · 시연용"):
        value = st.text_input("실행 기록 암호", type="password")
        if not hmac.compare_digest(value.encode(), secret.encode()):
            return
        import cloud_runtime

        cloud_runtime.diagnostics()
        for d in reversed(events):
            if d["kind"] != "개인 코치":
                continue
            st.write(d["time"][:16], d["topic"], d["action"])
            path = [d.get("trigger", "기존 판단"), *d.get("tools", [])]
            if d.get("answer"):
                path.append("문제 생성")
            path.append(
                {
                    "wait": "보류",
                    "explain": "설명 변경",
                    "practice": "연습 제안",
                    "error": "실패",
                }.get(d["action"], d["action"])
            )
            st.caption(" → ".join(path))
            if d.get("word"):
                st.caption("단어 시험 근거 · " + ", ".join(d["word"]["tests"]))
            if d.get("tokens"):
                st.caption(
                    "에이전트 판단 호출의 토큰만 포함합니다. 문장 교정과 후속 생성은 제외됩니다."
                )
            st.json(
                {
                    k: d[k]
                    for k in (
                        "trigger",
                        "event_id",
                        "source",
                        "refs",
                        "tools",
                        "reason",
                        "strategy",
                        "duration_ms",
                        "tokens",
                    )
                    if k in d
                }
            )
            for v in events:
                if (
                    v.get("ref") == d["id"]
                    or v.get("exercise") == d["id"]
                    or v.get("recommendation") == d["id"]
                ):
                    st.caption(
                        v["kind"]
                        + " · "
                        + v["time"][:10]
                        + (
                            " · 성공"
                            if v.get("passed")
                            else " · 재도전"
                            if "passed" in v
                            else ""
                        )
                    )


def manage(db, events):
    activity(events)
    with st.expander("내 영작 기억 관리"):
        p = state(events)[0]
        for t in UNITS:
            if m.blocked(events, t, p) in (
                "같은 목표에서 사용자가 거절한 추천",
                "나중에 다시 보기",
            ):
                if st.button(t + " 추천 다시 허용", key="resume" + t):
                    db.add("추천 복원", topic=t, goal=p["goal"])
                    st.rerun()
        entries = w.writings(events)
        if not entries:
            st.caption("아직 분석한 문장이 없어요.")
            return
        e = st.selectbox(
            "기억할 문장",
            entries[::-1],
            format_func=lambda v: v["original"][:70] + " · " + v["time"][:10],
        )
        e = next(x for x in entries if x["id"] == e["id"])
        st.text(e["corrected"])
        if e["assess"] and w.llm.enabled():
            updated = st.text_area(
                "원문 수정",
                value=e["original"],
                key="revision" + e["id"],
                max_chars=500,
            )
            st.caption(
                "수정본을 새로 분석하면 이전 문장은 이력에 남고 실력 평가에서 제외돼요."
            )
            if st.button(
                "수정본으로 다시 분석",
                disabled=not updated.strip()
                or w.norm(updated) == w.norm(e["original"]),
            ):
                if any(
                    w.norm(updated) == w.norm(x[k])
                    for x in entries
                    for k in ("original", "corrected")
                ):
                    st.warning(
                        "이미 분석한 문장이나 교정문은 수정본으로 평가할 수 없어요."
                    )
                else:
                    db.add("평가 제외", ref=e["id"])
                    try:
                        w.submit(db, updated, "직접 영작")
                    except Exception:
                        db.add("평가 복원", ref=e["id"])
                        raise
                    st.rerun()
        if e["assess"]:
            if st.button("실력 평가에서 제외", key="omit" + e["id"]):
                db.add("평가 제외", ref=e["id"])
                st.rerun()
        elif e.get("excluded"):
            if st.button("평가 복원"):
                db.add("평가 복원", ref=e["id"])
                st.rerun()
        st.caption(
            "선택한 영작 분석과 연결된 맞춤 추천·복습 기록을 삭제합니다. 별도로 저장한 스토리와 시험 기록은 유지됩니다."
        )
        confirm = st.checkbox(
            "선택한 영작 기억 삭제에 동의합니다", key="confirm" + e["id"]
        )
        if st.button("영작 기억 삭제", disabled=not confirm):
            db.forget(e["id"])
            st.rerun()
