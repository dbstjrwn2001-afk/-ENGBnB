import streamlit as st
from streamlit import session_state as s
import grammar as g
import learning_ai as llm
from lessons import TOP


def ask(fn, *args):
    try:
        with st.spinner("AI가 자료를 준비하고 있어요."):
            return fn(*args)
    except Exception as ex:
        st.error(
            str(ex)
            if type(ex) is ValueError and "검증" in str(ex)
            else s.get("api_status", {}).get(
                "error", "AI 요청 실패 · 모델 연결을 확인하세요."
            )
        )
        st.stop()


def solve(q, save, coach_event, ref=""):
    key = "g" + q["uid"] + ref
    st.write(q["prompt"])
    if q["options"]:
        a = st.radio("답 선택", q["options"], index=None, key=key)
    else:
        a = st.text_input("내 답변", key=key)
    result = s.get("graded", {}).get(key)
    if st.button(
        "채점하기", key="submit" + key, disabled=not (a or "").strip(), type="primary"
    ):
        ok, reason = ask(g.grade, q, a)
        if ok is None:
            s["pending" + key] = (a, reason)
        else:
            s["pending" + key] = (a, reason, ok)
    if "pending" + key in s:
        pending = s["pending" + key]
        if len(pending) == 2:
            st.write(pending[1], q["answer"])
            yes = st.button("정답으로 기록", key="yes" + key)
            if yes or st.button("오답으로 기록", key="no" + key):
                s["pending" + key] = (pending[0], "직접 확인", yes)
        if len(s["pending" + key]) == 3:
            response, why, ok = s.pop("pending" + key)
            e = save(
                "재풀이" if ref else "문법",
                ref=ref,
                q=q,
                topic=q["topic"],
                response=response,
                ok=ok,
                report=None,
                feedback=why,
            )
            s.setdefault("graded", {})[key] = e
            if q["topic"] in TOP or llm.coach.live():
                coach_event(e)
            st.rerun()
    if result:
        (st.success if result["ok"] else st.warning)(
            "정답이에요." if result["ok"] else "오답노트에 기록했어요."
        )
        st.write("제출 답변", result["response"], " · 모범 답안", q["answer"])
        st.write(q["en"])
        st.write(q["why"])
        if result["feedback"] != q["why"]:
            st.caption(result["feedback"])
        if q["verified"]:
            st.caption("AI 검토 · " + q["verified"])


def learn(t, save, coach_event):
    u = g.UNITS[t]
    st.caption(u["group"] + "  /  " + u["level"])
    st.subheader(t)
    st.write(u["use"])
    st.info(u["rule"])
    if u["group"] == "시제":
        st.table(
            {
                "기준": ["과거", "현재", "미래"],
                "단순": ["worked", "work(s)", "will work"],
                "진행": ["was/were working", "am/is/are working", "will be working"],
                "완료": ["had worked", "have/has worked", "will have worked"],
                "완료진행": [
                    "had been working",
                    "have/has been working",
                    "will have been working",
                ],
            }
        )
    st.markdown("**예문으로 익히기**")
    for en, ko in u["examples"]:
        with st.container(border=True):
            st.markdown(en.replace("[", "**").replace("]", "**"))
            st.caption(ko)
    st.markdown("**비슷한 표현과 비교하기**")
    st.write(u["compare"])
    st.table(
        {
            "자주 하는 실수": [g.wrong(u)],
            "바르게 쓰기": [g.split(u["examples"][0][0])[0]],
        }
    )
    st.write(u["tip"])
    with st.expander("AI 추가 설명 및 새 예문"):
        request = st.text_input("궁금한 점 (선택)", key="ask" + t)
        if st.button("새 설명 받기", disabled=not llm.enabled()):
            s["extra" + t] = ask(g.extra, t, request)
        if "extra" + t in s:
            d = s["extra" + t]
            st.write(d["explanation"])
            st.write(d["sentence"])
            st.caption(d["korean"])
    st.subheader("바로 연습")
    mode = st.radio("연습 방식", ["빈칸 채우기", "단어 배열", "영작"], horizontal=True)
    k = "practice" + t + mode
    if k not in s:
        s[k] = g.practice(t, mode)
    solve(s[k], save, coach_event)
    if st.button("이 단원으로 시험 설정"):
        s.goto_exam = t
        st.rerun()


def exam(save, coach_event):
    chosen = st.multiselect("출제 단원 · 복수 선택", list(g.UNITS), key="exam_units")
    a, b = st.columns(2)
    level = a.selectbox("시험 난이도", g.LEVEL)
    n = b.number_input("문제 개수", 1, 30, min(30, max(1, len(chosen))))
    modes = st.multiselect("문제 유형", g.MODES, default=["빈칸 채우기"])
    if not llm.enabled():
        st.info("새 문제 생성에는 로컬 모델 또는 클라우드 AI 연결이 필요해요.")
    if st.button("새 AI 문법 시험 생성", type="primary", disabled=not llm.enabled()):
        if not chosen or not modes or n < max(len(chosen), len(modes)):
            st.warning(
                "단원과 유형을 선택하고 각 항목이 최소 한 번씩 나오도록 문제 수를 늘려 주세요."
            )
            return
        bar = st.progress(0)
        questions = []
        seen = s.setdefault("seen_sentences", [])
        for j in range(n):
            t = chosen[j % len(chosen)]
            bar.progress(j / n, text=f"{j + 1} / {n} · {t} 생성 및 검토")
            q = ask(g.create, t, level, modes[j % len(modes)], seen)
            questions.append(q)
            seen.append(q["en"])
        s.gtest = questions
        bar.empty()
    if s.get("gtest"):
        qs = s.gtest
        st.divider()
        results = [s.get("graded", {}).get("g" + q["uid"]) for q in qs]
        st.caption(
            f"제출 {sum(bool(e) for e in results)} / {len(qs)} · 정답 {sum(e['ok'] for e in results if e)}"
        )
        for j, q in enumerate(qs):
            with st.container(border=True):
                st.caption(f"{j + 1} · " + q["topic"] + " / " + q["mode"])
                solve(q, save, coach_event)


def render(save, coach_event, scores):
    if "topic" in s:
        s.grammar_focus = s.pop("topic")
        s.grammar_tab = "개념 학습"
        for k in ["gsearch", "glevel", "ggroup"]:
            s.pop(k, None)
    if "goto_exam" in s:
        s.exam_units = [s.pop("goto_exam")]
        s.grammar_tab = "맞춤 시험"
    tab = st.radio(
        "학습 방식", ["개념 학습", "맞춤 시험"], horizontal=True, key="grammar_tab"
    )
    if tab == "맞춤 시험":
        exam(save, coach_event)
        return
    st.caption(f"{len(g.GROUPS)}개 분류 · {len(g.UNITS)}개 단원")
    search = (
        st.text_input(
            "개념 검색", placeholder="예: 완료진행, 관계사, have", key="gsearch"
        )
        .strip()
        .casefold()
    )
    a, b = st.columns(2)
    group = a.selectbox("문법 분류", ["전체", *g.GROUPS], key="ggroup")
    level = b.selectbox("난이도", ["전체", *g.LEVEL], key="glevel")
    options = [
        t
        for t, u in g.UNITS.items()
        if group in ["전체", u["group"]]
        and level in ["전체", u["level"]]
        and search in (t + u["group"] + u["rule"]).casefold()
    ]
    if not options:
        st.info("일치하는 단원이 없어요.")
        return
    if s.get("grammar_focus") not in options:
        s.grammar_focus = options[0]
    t = st.selectbox("학습 단원", options, key="grammar_focus")
    if t in scores:
        st.caption(f"누적 풀이 {len(scores[t])}회")
    learn(t, save, coach_event)
