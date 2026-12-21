import hashlib
import html
import json
import os
import uuid
from pathlib import Path

import plotly.graph_objects as go
import streamlit as st

import coach
from lessons import TOP, L, norm, question, sample
from storage import Store, state

st.set_page_config(page_title="ENGBnB · 영어 연습실", layout="wide", page_icon="🪴")
st.html(Path("theme.css"))
s = st.session_state


def uid():
    return uuid.uuid4().hex


def safe(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except Exception as ex:
        st.error(
            "데모에서는 아래 예문만 분석할 수 있어요."
            if str(ex) == "demo"
            else f"요청을 완료하지 못했어요. 설정과 연결을 확인해 주세요. ({type(ex).__name__})"
        )
        st.stop()


url, key = os.getenv("SUPABASE_URL"), os.getenv("SUPABASE_ANON_KEY")
if url or key:
    if not (url and key):
        st.error("Supabase 설정 두 항목을 모두 입력하세요.")
        st.stop()
    from supabase import create_client

    if "client" not in s:
        st.title("ENGBnB")
        with st.form("login"):
            email = st.text_input("이메일")
            password = st.text_input("비밀번호", type="password")
            login = st.form_submit_button("로그인", type="primary")
            signup = st.form_submit_button("회원가입")
        if login or signup:
            client = safe(create_client, url, key)
            auth = safe(
                client.auth.sign_up if signup else client.auth.sign_in_with_password,
                {"email": email, "password": password},
            )
            if auth.session:
                s.client = client
                st.rerun()
            st.info("이메일 인증 후 로그인하세요.")
        st.stop()
    db = Store(None, s.client)
else:
    db = Store(s.setdefault("owner", uid()))
E = safe(db.read)
P, plan, scores, errors, stories, choices = state(E)
logs = [e for e in E if e["kind"] == "코치"]
tries = [e for e in E if "ok" in e]
opened = [k for k, v in errors.items() if not v[-1]["ok"]]


def save(*a, **kw):
    saved = safe(db.add, *a, **kw)
    if saved and saved["kind"] in ("문법", "재풀이", "따라 읽기"):
        safe(w.on_event, db, saved)
    return saved


def pct(t):
    a = scores.get(t, [])[-5:]
    return round(100 * sum(a) / len(a)) if a else 0


road = list(dict.fromkeys(plan + TOP))
next_t = next((t for t in road if pct(t) < 80), TOP[0])
pages = [
    "홈 대시보드",
    "수준 진단",
    "문법 학습",
    "문법 지식 트리",
    "문장 분석",
    "한 문장 영작",
    "스토리 영작",
    "쉐도잉",
    "오답노트",
    "AI 학습 코치",
    "학습 리포트",
    "설정",
]
icons = [
    "home",
    "tune",
    "menu_book",
    "account_tree",
    "search",
    "edit",
    "auto_stories",
    "headphones",
    "bookmark",
    "psychology",
    "bar_chart",
    "settings",
]
import writing_ui as wu
import writing as w
import dashboard3 as dash

if safe(w.daily, db, E):
    E = safe(db.read)
import vocab_ui
import grammar_ui as gui
import grammar as grammar

pages.extend(vocab_ui.PAGES)
icons.extend(vocab_ui.ICONS)
pages[0] = "홈"
pages[8] = "영작 오답노트"
pages[9] = "오늘의 추천 학습"
i = s.setdefault("page", 0)


def go_to(j, **kw):
    for hint in ("story_hint", "word_hint"):
        if hint not in kw:
            s.pop(hint, None)
    s.update(kw)
    s.page = j
    st.rerun()


def button(label, key=None, primary=False):
    return st.button(
        label, key=key, type="primary" if primary else "secondary", width="stretch"
    )


with st.sidebar:
    st.html('<div class="brand">◒ ENGBnB</div>')
    for j in [0, 4, 5, 6, 7, 9, 2, 3, 8, 12, 16, 17, 18, 10, 11]:
        name = pages[j]
        if j in (4, 9, 12, 10):
            st.divider()
            if j != 10:
                st.caption({4: "영작 학습", 9: "AI 맞춤 학습", 12: "단어 학습"}[j])
        if st.button(
            name,
            icon=f":material/{icons[j]}:",
            type="primary" if i == j else "tertiary",
            width="stretch",
        ):
            if j == 14:
                s.pop("category_choice", None)
            go_to(j)
    st.caption(
        ("Supabase" if url else "SQLite · 세션 데모") + "  /  " + vocab_ui.llm.label()
    )
st.caption(
    f"ENGBnB 3.0   /   설정 {P['level']}   /   "
    + (
        vocab_ui.llm.label()
        if vocab_ui.llm.enabled()
        else "예문 데모 · 실제 AI 분석 없음"
    )
)
st.title(pages[i] if i else f"{P['name']}님, 오늘도 한 문장씩!")
if logs and logs[-1]["action"] == "오류":
    st.warning("최근 코치 실행 실패 · 설정과 API 연결을 확인하세요.")
if "notice" in s:
    st.success(s.pop("notice"))


def coach_event(e):
    if e:
        with st.spinner("학습 기록 확인 중"):
            safe(coach.process, db, e)


def show_words(x):
    colors = {
        "S": "#dbeaff",
        "V": "#ffdce2",
        "O": "#d2f4e4",
        "C": "#eee2ff",
        "M": "#fff0c9",
    }
    labels = {"S": "주어", "V": "동사", "O": "목적어", "C": "보어", "M": "수식어"}
    st.html(
        "".join(
            f"""<span class="token" style="background:{colors[w["role"]]}"><b>{html.escape(w["word"])}</b><small>{labels[w["role"]]} · {html.escape(w["pos"])}</small></span>"""
            for w in x["words"]
        )
    )


def display(x):
    st.write(x["original"])
    if x["original"] != x["corrected"]:
        st.success("교정 · " + x["corrected"])
    show_words(x)
    st.caption(" · ".join([x["form"], x["tense"], x["translation"]]))
    st.write(x["topic"], " · ", x["reason"])
    if x["suggestion"]:
        st.info("선택 개선 · " + x["suggestion"])


def report(r):
    for x in r["sentences"]:
        with st.container(border=True):
            display(x)
    for k, label in zip(
        ["flow", "consistency", "vocabulary", "links", "repeated"],
        ["흐름", "시제", "어휘", "연결", "반복 오류"],
    ):
        if k in r:
            st.write(label, " · ", r[k])


def inputs():
    if not coach.live():
        with st.expander("분석 가능한 예문"):
            st.text("I go home yesterday.\n" + "\n".join(l["en"] for l in L.values()))


def practice(q, kind, ref="", token=""):
    code = kind + ref + token + q["prompt"]
    st.write(q["prompt"])
    a = st.text_input("내 답변", key="a" + code)
    if button("채점하기", "b" + code, True) and a.strip():
        ok = norm(a) == norm(q["answer"])
        r = None
        if kind == "영작" and q["mode"] in ["번역", "배열"] and vocab_ui.llm.enabled():
            if not ok and q["mode"] == "번역":
                ok, _ = safe(grammar.grade, dict(q, mode="영작"), a)
            if not any(
                e.get("q") == q and w.norm(e["response"]) == w.norm(a) for e in tries
            ):
                safe(w.submit, db, a, "문제 영작")
            else:
                st.info("이미 제출한 답변이에요.")
                return
        elif q["mode"] == "자유" or (coach.live() and q["mode"] == "번역" and not ok):
            r = safe(coach.analyze, a, P, q)
            ok = r["correct"]
            if q["mode"] == "자유":
                x = r["sentences"][0]
                q = dict(
                    q,
                    free=True,
                    en=x["corrected"],
                    answer=x["corrected"],
                    topic=x["topic"] if x["topic"] in L else q["topic"],
                    why=x["reason"],
                    prompt=x["translation"],
                    mode="번역",
                )
        e = save(kind, ref=ref, q=q, topic=q["topic"], response=a, ok=ok, report=r)
        s.result = (code, e)
        coach_event(e)
        st.rerun()
    if s.get("result", [None])[0] == code:
        e = s.result[1]
        q = e["q"]
        (st.success if e["ok"] else st.warning)(
            "정답이에요!" if e["ok"] else "오답노트에 기록했어요."
        )
        st.write("모범 답안 · " + q["answer"])
        st.write(q["why"])
        if e["report"]:
            report(e["report"])
        if kind == "영작" and e["response"] and q["mode"] in ("번역", "배열"):
            entry = next(
                (
                    x
                    for x in w.writings(E)
                    if x["id"] == "writing-" + w.fingerprint(e["response"])
                ),
                None,
            )
            if entry:
                st.write("내 문장 교정 · " + entry["corrected"])
                st.write(entry["reason"])
                if button("스토리로 확장"):
                    go_to(6, story_seed=entry["corrected"])
        x = sample(q["en"])
        if x:
            display(x)
        elif button("모범 문장 분석"):
            report(safe(coach.analyze, q["en"], P))
        return True


if i in [0, 10]:
    if i == 0:
        st.html(
            '<div class="hero"><small>ENGBnB　/　WRITING LAB</small><h2>내가 쓴 영어가 나의 교재가 된다</h2>오늘 있었던 일을 한 문장으로 시작해 보세요.</div>'
        )
        left, right = st.columns(2)
        if left.button("내 문장 분석하기", type="primary", width="stretch"):
            go_to(4)
        if right.button("학습 자료 가져오기", width="stretch"):
            go_to(15)
        st.subheader("오늘의 추천 학습")
        safe(wu.recommendations, db, E, go_to, True)
        dash.snapshot(db, E, go_to)
        st.caption("내 영작 수준 · " + w.level(E))
    else:
        wu.report(E)
        dash.report(db, E)
    st.subheader("연습 문제 기록")
    for c, (label, value) in zip(
        st.columns(3),
        [
            ("학습한 개념", f"{len(scores)} / {len(grammar.UNITS)}"),
            (
                "정답률",
                f"{sum(e['ok'] for e in tries) / len(tries):.0%}" if tries else "—",
            ),
            ("남은 복습", len(opened)),
        ],
    ):
        c.metric(label, value)
    st.progress(min(1.0, len(scores) / len(grammar.UNITS)))
    if not scores and button("선택 진단 풀기"):
        go_to(1)
    if logs:
        st.subheader("기존 연습 코치 · " + logs[-1].get("source", "기록"))
        st.write(logs[-1]["reason"])
        if button("제안 및 실행 기록 보기"):
            go_to(9)
    st.subheader("개념별 이해도")
    if scores:
        st.plotly_chart(
            go.Figure(
                go.Bar(
                    x=list(scores), y=[pct(t) for t in scores], marker_color="#fa6871"
                )
            ).update_layout(height=270, yaxis_range=[0, 105], margin={"t": 10, "b": 20})
        )
        st.caption(
            "최근 5회 기준 · 강점 "
            + ", ".join(t for t in scores if pct(t) >= 80)
            + " / 복습 "
            + ", ".join(t for t in scores if pct(t) < 80)
        )
    else:
        st.info("문제를 풀면 단원별 정답률이 표시돼요.")
    st.write("추천 순서  ·  " + " → ".join(road[:6]))
    st.subheader("최근 활동")
    for e in [
        v
        for v in E
        if v["kind"] not in ["코치", "접수", "판단 접수", "첫 접속", "개인 코치"]
    ][-8:][::-1]:
        st.write(
            e["time"][:10],
            e["kind"],
            e.get("topic", e.get("title", "")),
            ("✓" if e["ok"] else "복습") if "ok" in e else "",
        )
    if i == 0:
        vocab_ui.render(db, i, P)
    if i == 10:
        st.write("쉐도잉 연습 완료", sum(e["kind"] == "듣기" for e in E))
        attempts = [e for e in E if e["kind"] == "따라 읽기"]
        if attempts:
            st.write(
                f"따라 읽기 통과 {sum(e['passed'] for e in attempts)} / {len(attempts)}회"
            )
        st.write(
            "누적 오답", {t: v.count(False) for t, v in scores.items() if False in v}
        )
elif i == 1:
    with st.form("test"):
        qs = [
            question(t)
            for t in ["8품사", "2형식", "일반동사", "과거", "전치사", "동명사"]
        ]
        answers = [st.text_input(q["prompt"]) for q in qs]
        if st.form_submit_button("진단하고 로드맵 만들기"):
            if all(a.strip() for a in answers):
                weak = []
                for q, a in zip(qs, answers):
                    ok = norm(a) == norm(q["answer"])
                    save("진단", topic=q["topic"], q=q, response=a, ok=ok)
                    if not ok:
                        weak.extend([L[q["topic"]]["parent"], q["topic"]])
                save("로드맵", plan=list(dict.fromkeys(filter(bool, weak))))
                go_to(
                    10, notice="진단 완료 · 취약한 개념과 선행 개념을 먼저 배치했어요."
                )
            else:
                st.warning("모든 칸에 답해 주세요.")
elif i == 2:
    gui.render(save, coach_event, scores)
elif i == 3:
    wu.tree(E, scores, go_to)
    st.subheader("기초 개념 연결도")
    fig = go.Figure()
    coords = {}
    for n, t in enumerate(TOP):
        parent = L[t]["parent"]
        x = coords[parent][0] + 1 if parent else 0
        y = -n
        coords[t] = (x, y)
        if parent:
            a, b = coords[parent]
            fig.add_scatter(
                x=[a, a, x],
                y=[b, y, y],
                mode="lines",
                line={"color": "#dedfe5"},
                hoverinfo="skip",
            )
    fig.add_scatter(
        x=[x for x, y in coords.values()],
        y=[y for x, y in coords.values()],
        mode="markers+text",
        text=[t + (" " + str(pct(t)) + "%" if t in scores else "") for t in TOP],
        textposition="middle right",
        marker={
            "size": 12,
            "color": [
                "#ccc" if t not in scores else "#36af92" if pct(t) >= 80 else "#fa6871"
                for t in TOP
            ],
        },
    )
    st.caption("회색 미학습 · 코랄 복습 · 초록 80% 이상")
    st.plotly_chart(
        fig.update_layout(
            height=790,
            showlegend=False,
            xaxis={"visible": False, "range": [-0.3, 10]},
            yaxis_visible=False,
            margin={"l": 5, "r": 5, "t": 0, "b": 0},
        )
    )
elif i == 4:
    if vocab_ui.llm.enabled():
        safe(wu.form, db, E, go_to, show_words)
        if button("선택 진단 풀기"):
            go_to(1)
    else:
        inputs()
        text = st.text_input("영어 문장", "I go home yesterday.")
        if button("구조 분석", primary=True) and text.strip():
            report(safe(coach.analyze, text, P))
elif i == 5:
    if s.get("word_hint"):
        st.info("다음 단어로 문장을 만들어 보세요 · " + s.word_hint)
    if not vocab_ui.llm.enabled():
        inputs()
    if "writing_topic" in s:
        t = s.pop("writing_topic")
        if t in TOP:
            s["exercise_topic"] = t
            s["exercise_mode"] = "번역"
        else:
            s["exercise_mode"] = "자유"
    t = st.selectbox("연습 개념", TOP, index=TOP.index(next_t), key="exercise_topic")
    mode = st.radio(
        "유형", ["번역", "배열", "빈칸", "자유"], horizontal=True, key="exercise_mode"
    )
    if not vocab_ui.llm.enabled():
        st.caption(
            "데모는 예문 일치로 채점해요. 다른 올바른 표현도 오답이 될 수 있어요."
        )
    if s.get("pair") != (t, mode):
        s.pair = (t, mode)
        s.q = question(t, mode)
        if mode == "자유":
            s.q["prompt"] = "자유롭게 영어 한 문장을 써 보세요."
    if coach.live() and mode == "번역" and button("내 수준에 맞는 새 문제"):
        s.q = safe(coach.generate, t, P)
    if mode == "자유" and vocab_ui.llm.enabled():
        safe(wu.form, db, E, go_to, show_words, True)
    else:
        practice(s.q, "영작")
elif i == 6:
    if s.get("story_hint"):
        st.info("이 상황에서 시작해 보세요 · " + s.story_hint)
    if not vocab_ui.llm.enabled():
        inputs()
    if "story_seed" in s:
        s.pending_story = ""
        s["body"] = s.pop("story_seed")
    if "pending_story" in s:
        s.editor = s.pop("pending_story")
    sid = st.selectbox(
        "내 글",
        [""] + list(stories),
        format_func=lambda k: (
            stories[k]["title"] + " · " + stories[k]["kind"] if k else "새 글"
        ),
        key="editor",
    )
    old = stories.get(sid, {})
    if coach.live() and button("AI 주제 추천"):
        s["title" + sid] = safe(
            lambda: (
                coach.model()
                .invoke(
                    "초보자 영어 일기 주제 하나만 한국어 20자 이내로 추천 " + P["goal"]
                )
                .text
            )
        )
    title = st.text_input("주제", old.get("title", "나의 하루"), key="title" + sid)
    body = st.text_area(
        "영어 이야기",
        old.get(
            "body", "" if vocab_ui.llm.enabled() else "I go home yesterday. I am tired."
        ),
        height=170,
        key="body" + sid,
    )
    draft = button("임시 저장")
    submit = button("저장하고 첨삭하기", primary=True)
    if (submit or draft) and body.strip():
        digest = hashlib.sha256(" ".join(body.split()).encode()).hexdigest()
        prev = next(
            (
                e
                for e in reversed(E)
                if e.get("digest") == digest and e["kind"] == "스토리"
            ),
            None,
        )
        k = sid or uid()
        args = {"title": title, "body": body, "story": k, "digest": digest}
        if draft:
            save("초안", **args)
        elif prev:
            save("스토리", report=prev["report"], source=prev["source"], **args)
            save(
                "코치",
                source="중복 검사",
                action="보류",
                reason="동일 스토리 · 기존 분석 재사용",
                ref=prev["id"],
                plan=[],
                exercise=None,
            )
        else:
            if vocab_ui.llm.enabled():
                with st.spinner("문장별로 교정하고 학습 이력을 검토하고 있어요."):
                    r = safe(w.story, db, body)
                if coach.live():
                    summary = safe(coach.analyze, body, P)
                    r.update({k: v for k, v in summary.items() if k != "sentences"})
            else:
                r = safe(coach.analyze, body, P)
            coach_event(
                save(
                    "스토리",
                    report=r,
                    source=vocab_ui.llm.label()
                    if vocab_ui.llm.enabled()
                    else "예문 데모",
                    **args,
                )
            )
        go_to(6, pending_story=k, notice="저장했어요.")
    if old.get("report"):
        st.caption("저장된 버전 · " + old["source"])
        report(old["report"])
        if button("교정본 따라 말하기"):
            go_to(7, track=sid + "+")
elif i == 7:
    tracks = {"기본 예문": [sample(x["en"]) for x in L.values()]}
    names = {"기본 예문": "기본 예문"}
    for k, v in stories.items():
        tracks[k] = [
            {"corrected": z, "translation": ""}
            for z in coach.re.split(r"(?<=[.!?])\s+", v["body"])
        ]
        names[k] = v["title"] + " · 원문"
        if v.get("report"):
            tracks[k + "+"] = v["report"]["sentences"]
            names[k + "+"] = v["title"] + " · 교정본"
            for z, translation_row in zip(tracks[k], tracks[k + "+"]):
                z["translation"] = translation_row["translation"]
    for e in reversed(w.writings(E)):
        tracks[e["id"]] = [e]
        names[e["id"]] = "교정문 · " + e["corrected"][:45]
    if s.get("track") not in tracks:
        s.track = "기본 예문"
    k = st.selectbox("자료", list(tracks), format_func=names.get, key="track")
    rows = tracks[k]
    n = st.selectbox(
        "재생 범위",
        range(len(rows) + 1),
        index=1 if rows else 0,
        format_func=lambda n: f"{n}번째 문장" if n else "전체 연속 재생",
    )
    if n:
        rows = rows[n - 1 : n]
    show = st.toggle("영어 원문", True)
    trans = st.toggle("한국어 해석")
    for row in rows:
        if show:
            st.write(row["corrected"])
        if trans:
            st.caption(row["translation"] or "첨삭 후 해석 제공")

    data = json.dumps([x["corrected"] for x in rows]).replace("<", "\\u003c")
    st.iframe(
        """<style>body{font:15px system-ui;margin:0}button,select{padding:9px;border:0;border-radius:20px}button{background:#df4052;color:white;padding:10px 20px}</style>
    <button id="play">▶ 듣기</button> <button id="stopBtn">정지</button>
    <select id="rate"><option>0.6</option><option selected>0.85</option><option>1</option><option>1.2</option></select> 배속
    <label><input type="checkbox" id="repeat">반복</label><div id="msg"></div>
    <script>const lines="""
        + data
        + """;let seq=0;
    function speak(i,id){if(id!==seq)return;if(i===lines.length){if(!repeat.checked){msg.textContent='완료';return}i=0}
    let u=new SpeechSynthesisUtterance(lines[i]);u.lang="en-US";u.rate=+rate.value;
    u.onend=()=>speak(i+1,id);u.onerror=()=>{if(id===seq)msg.textContent='영어 음성 설정을 확인하세요'};msg.textContent=(i+1)+' / '+lines.length;speechSynthesis.speak(u)}
    stopBtn.onclick=()=>{seq++;speechSynthesis.cancel();msg.textContent=''};play.onclick=()=>{if(!window.speechSynthesis){msg.textContent='미지원 브라우저';return}stopBtn.click();speak(0,seq)};window.onpagehide=()=>stopBtn.click()</script>""",
        height=95,
    )
    import shadowing

    shadowing.render(
        " ".join(row["corrected"] for row in rows), k, names[k], n, E, save, show
    )
elif i == 8:
    for e in reversed(w.writings(E)):
        if e["assess"] and e["errors"]:
            with st.expander(" · ".join(e["errors"]) + " / " + e["original"][:55]):
                safe(wu.retry, db, E, e, "review" + e["id"] + e["errors"][0])
    st.subheader("연습 문제 오답")
    category = st.selectbox("개념", ["전체"] + list(grammar.UNITS))
    typ = st.selectbox(
        "오답 유형", ["전체", "빈칸", "번역", "배열", "자유"] + grammar.MODES
    )
    status = st.radio("복습 상태", ["전체", "미완료", "완료"], horizontal=True)
    if (
        status == "미완료"
        and s.get("result")
        and s.result[1]["kind"] == "재풀이"
        and s.result[1]["ok"]
    ):
        last = s.result[1]
        st.success(
            "복습 완료 · "
            + errors[last["ref"]][0]["response"]
            + " → "
            + last["response"]
        )
        st.write(last["q"]["why"])
    keys = [
        k
        for k, v in errors.items()
        if category in ["전체", v[0]["topic"]]
        and typ in ["전체", "자유" if v[0]["q"].get("free") else v[0]["q"]["mode"]]
        and status in ["전체", "미완료" if k in opened else "완료"]
    ]
    if not keys:
        st.info("해당하는 오답이 없어요.")
    else:
        k = st.selectbox(
            "문제", keys, format_func=lambda k: errors[k][0]["topic"] + " · " + k[:6]
        )
        seq = errors[k]
        first = seq[0]
        t = first["topic"]
        st.caption(
            f"재풀이 {len(seq) - 1}회 · " + ("미완료" if k in opened else "완료")
        )
        if first["q"].get("grammar"):
            gui.solve(first["q"], save, coach_event, k)
        else:
            practice(first["q"], "재풀이", k)
        if len(seq) > 1:
            st.write("처음", first["response"], " → 최근", seq[-1]["response"])
            st.write(first["q"]["answer"], first["q"]["why"])
            if first.get("report"):
                report(first["report"])
            if button("관련 문법 공부하기"):
                go_to(2, topic=t)
            if first["q"].get("grammar"):
                if st.button(
                    "AI 유사 문제 만들기", disabled=not vocab_ui.llm.enabled()
                ):
                    s["similar" + k] = gui.ask(
                        grammar.create,
                        t,
                        grammar.UNITS[t]["level"],
                        first["q"]["mode"],
                        [first["q"]["en"]],
                    )
                if "similar" + k in s:
                    gui.solve(s["similar" + k], save, coach_event)
            elif button("유사 문제 만들기"):
                s.related = (
                    k,
                    safe(coach.generate, t, P, first["q"])
                    if coach.live()
                    else question(
                        t, "배열" if first["q"]["mode"] != "배열" else "빈칸"
                    ),
                )
            if s.get("related", [None])[0] == k:
                practice(s.related[1], "유사 문제", token=k)
elif i == 9:
    safe(wu.recommendations, db, E, go_to)
    st.subheader("기존 학습 코치 기록")
    if not logs:
        st.info(
            "영작을 제출하면 코치 기록이 쌓여요. 설정에서 예시를 불러올 수도 있어요."
        )
    for e in reversed(logs):
        k = e["id"]
        with st.container(border=True):
            st.caption(e["source"] + " · " + e["time"][:16])
            st.subheader(e["action"])
            st.write(e["reason"])
            st.caption(e.get("evidence", ""))
            if e.get("material"):
                st.write(e["material"])
            if e["plan"]:
                st.write(" → ".join(e["plan"]))
            if e["action"] == "오류":
                st.warning("코치 실행 실패 · 학습 기록은 저장됐어요.")
            if e["action"] not in ["보류", "오류"]:
                if k not in choices:
                    a, b = st.columns(2)
                    yes = a.button("승인", key=k + "yes")
                    no = b.button("거절", key=k + "no")
                    if yes or no:
                        save("응답", "decision-" + k, ref=k, accept=yes, plan=e["plan"])
                        st.rerun()
                elif choices[k]:
                    st.success("승인됨")
                    if e.get("topic") in grammar.UNITS and st.button(
                        "추천 문법 열기", key="unit" + k
                    ):
                        go_to(2, topic=e["topic"])
                    if e["exercise"]:
                        q = {"topic": e["topic"], "mode": "번역", **e["exercise"]}
                        practice(q, "코치 연습", token=k)
                    if e["action"] == "쉐도잉":
                        src = next((v for v in E if v["id"] == e["ref"]), {})
                        if src.get("story") in stories and button(
                            "따라 말하기", k + "play"
                        ):
                            go_to(7, track=src["story"] + "+")
                else:
                    st.caption("거절 · 기존 계획 유지")
            with st.expander("판단 및 도구 기록"):
                st.json({a: b for a, b in e.items() if a != "exercise"})
elif i == 11:
    if button("선택 진단 풀기"):
        go_to(1)
    with st.form("profile"):
        name = st.text_input("이름", P["name"])
        goal = st.text_input("학습 목표", P["goal"])
        levels = ["A1", "A2", "B1"]
        level = st.selectbox("수준", levels, index=levels.index(P["level"]))
        style = st.text_input("선호 학습 방식", P["style"])
        preferences = dash.preferences(P)
        if st.form_submit_button("프로필 저장"):
            setting = save(
                "설정",
                profile={
                    **preferences,
                    "name": name,
                    "goal": goal,
                    "level": level,
                    "style": style,
                },
            )
            if vocab_ui.llm.enabled() and (
                any(P.get(k) != v for k, v in preferences.items())
                or goal != P["goal"]
                or style != P["style"]
                or level != P["level"]
            ):
                safe(w.refresh, db, setting)
            go_to(11, notice="저장했어요.")
    safe(dash.manage, db, E)
    if not url:
        st.caption("새 세션에서는 별도 학습 공간이 생성됩니다.")
        if not E and not coach.live() and button("해커톤 예시 불러오기"):
            from scenarios import seed

            safe(seed, db)
            go_to(9)
    if button("로그아웃" if url else "새 데모 세션 시작"):
        if url:
            safe(s.client.auth.sign_out)
        s.clear()
        st.rerun()

elif i >= 12:
    vocab_ui.render(db, i, P)
