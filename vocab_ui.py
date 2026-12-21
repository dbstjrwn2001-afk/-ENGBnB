import streamlit as st
import pandas as pd
from pathlib import Path
from streamlit import session_state as s
import coach
import learning_ai as llm
import vocab as v
import vocab_files as files
import vocab_ai as ai

PAGES = [
    "내 단어장",
    "새 단어장 만들기",
    "단어 학습",
    "파일 가져오기",
    "단어 시험",
    "시험 결과",
    "단어 오답노트",
]
ICONS = [
    "library_books",
    "add_box",
    "auto_awesome",
    "upload_file",
    "quiz",
    "fact_check",
    "history_edu",
]


def nav(page, **kwargs):
    s.update(kwargs)
    s.page = 12 + page
    st.rerun()


def btn(label, key=None, primary=False):
    return st.button(
        label, key=key, type="primary" if primary else "secondary", width="stretch"
    )


def call(fn, *a, **kw):
    try:
        return fn(*a, **kw)
    except ValueError as ex:
        st.warning(
            str(ex)
            if not coach.rt.cloud() and not coach.live() and len(str(ex)) < 200
            else "입력값이나 파일 형식을 확인하세요."
        )
    except Exception:
        st.error(
            s.get("api_status", {}).get(
                "error", "파일, AI 설정 또는 저장 연결을 확인하세요."
            )
        )
    st.stop()


def launch_editor(page, words, category, name, miss=None, exclude=None):
    s["draft" + str(page)] = dict(
        words=words,
        category=category,
        name=name,
        miss=miss or [],
        token=v.uid(),
        exclude=exclude or set(),
    )
    st.rerun()


def grid(words, token):
    st.caption(
        "영단어와 뜻만 필수예요. 그룹에 새 이름을 입력해 묶고, 허용 답안은 | 로 구분하세요. 왼쪽에서 행을 선택해 삭제할 수 있어요."
    )
    df = pd.DataFrame(words, columns=["id", *files.FIELDS]).fillna("").astype(str)
    out = st.data_editor(
        df,
        key="grid" + token,
        num_rows="dynamic",
        disabled=["id"],
        hide_index=True,
        width="stretch",
        column_config={
            "id": None,
            **{
                k: st.column_config.TextColumn(label)
                for k, label in files.FIELDS.items()
            },
        },
    )
    records = out.fillna("").to_dict("records")
    dup = files.duplicates(records)
    if dup:
        st.warning("중복 단어 · " + ", ".join(dup))
    return records


def review(db, page, lib):
    draft = s.get("draft" + str(page))
    if not draft:
        return
    st.divider()
    st.subheader("미리보기 · 저장 전 검토")
    if draft["miss"]:
        with st.expander(
            f"인식 확인 및 누락 후보 {len(draft['miss'])}건", expanded=False
        ):
            st.text("\n".join(draft["miss"]))
    token = draft["token"]
    name = st.text_input("단어장 이름", draft["name"], key="name" + token)
    cat = st.text_input("카테고리", draft["category"], key="cat" + token)
    rows = grid(draft["words"], token)
    existing = {v.norm(w["en"]) for b in lib.books.values() for w in b["words"]}
    overlap = {v.norm(w.get("en") or "") for w in rows} & existing
    if overlap:
        st.warning("내 단어장과 중복 · " + ", ".join(sorted(overlap)))
    st.caption(f"검토할 행 {len(rows)}개 · 저장하면 새 단어장이 만들어져요.")
    start = False
    if page == 2:
        st.caption(
            "바로 시험을 시작하면 검토한 단어장이 함께 저장됩니다. 기본 시험은 전체 단어 · 한영 주관식 · 즉시 채점입니다."
        )
        start = st.button(
            "저장하고 바로 시험 시작", type="primary", disabled=bool(s.get("exam"))
        )
        if s.get("exam"):
            st.info("진행 중인 시험이 있어요. 단어장은 지금도 저장할 수 있어요.")
    if btn("검토한 단어장 저장", primary=page != 2) or start:
        if not name.strip():
            st.warning("단어장 이름을 입력하세요.")
            return
        words = call(files.clean, rows)
        if any(v.norm(w["en"]) in draft["exclude"] for w in words):
            st.warning("기존 단어 제외 설정을 확인하세요.")
            return
        saved = call(
            db.add,
            "book",
            book=v.uid(),
            name=name.strip(),
            category=cat.strip() or "기타",
            words=words,
        )
        del s["draft" + str(page)]
        if start:
            s.exam = v.exam(saved, words, "한영 주관식", "즉시 채점", False)
            nav(4, notice="단어장을 저장했어요.")
        nav(0, view=saved["book"], notice="단어장을 저장했어요.")


def manual(db, lib):
    group = st.text_input("기본 그룹 (선택)")
    raw = st.text_area(
        "한 줄에 한 쌍씩 입력하거나 빈 표로 시작하세요.",
        placeholder="Day 1\napple 사과\ntake off, 이륙하다",
    )
    if btn("입력 표 열기", primary=True):
        words, miss = files.parse(raw, group)
        launch_editor(1, words or [files.row(group=group)], "개인", "", miss)
    review(db, 1, lib)


def import_file(db, lib):
    upload = st.file_uploader(
        "단어 자료 · 최대 15MB", type=["csv", "txt", "xlsx", "pdf"]
    )
    if upload:
        if upload.size > 15 * 1024 * 1024:
            st.warning("15MB 이하로 나눠 주세요.")
            return
        data = upload.getvalue()
        ext = upload.name.split(".")[-1].lower()
        name = Path(upload.name).stem
        if ext in ["xlsx", "csv"]:
            tables = call(files.tables, data, ext)
            sheet = st.selectbox("시트", list(tables))
            rows = [r for r in tables[sheet] if any(x.strip() for x in r)]
            width = max(map(len, rows), default=0)
            if width < 2:
                st.warning("두 열 이상 필요해요. 한 열 자료는 TXT로 가져오세요.")
                return
            st.dataframe(pd.DataFrame(rows[:6]), hide_index=True)
            first = st.number_input("시작 행 (빈 행 제외)", 1, len(rows), 1)
            rows = rows[first - 1 :]
            header = st.checkbox(
                "첫 줄은 열 이름",
                any(
                    x.lower().strip()
                    in [
                        "word",
                        "english",
                        "뜻",
                        "단어",
                        "영단어",
                        "문제",
                        "정답",
                        "meaning",
                        "한국어 뜻",
                    ]
                    for x in rows[0]
                ),
            )
            names = (rows[0] + [""] * width)[:width] if header else [""] * width
            if header:
                rows = rows[1:]

            def guess(labels, default):
                return next(
                    (j for j, x in enumerate(names) if x.strip().lower() in labels),
                    default,
                )

            def label(j):
                return "없음" if j is None else f"{j + 1} · {names[j]}"

            en = st.selectbox(
                "문제 열 · 영어",
                range(width),
                index=guess(["영단어", "영어", "word", "english", "단어", "문제"], 0),
                format_func=label,
            )
            ko = st.selectbox(
                "정답 열 · 한국어",
                range(width),
                index=guess(
                    ["뜻", "의미", "한국어 뜻", "meaning", "korean", "정답"], 1
                ),
                format_func=label,
            )
            g = st.selectbox(
                "그룹 열",
                [None, *range(width)],
                index=1 + guess(["day", "unit", "그룹", "단원", "group"], -1),
                format_func=label,
            )
            if btn("선택 열 추출"):
                if en == ko or g in (en, ko):
                    st.warning("서로 다른 열을 선택하세요.")
                    return
                words, miss = files.from_columns(
                    rows,
                    en,
                    ko,
                    g,
                    sheet if ext == "xlsx" else "",
                    {k: guess([files.FIELDS[k]], None) for k in ["en_alt", "ko_alt"]},
                )
                launch_editor(3, words, "파일", name, miss)
        else:
            ocr = ext == "pdf" and st.checkbox(
                "이미지 페이지 자동 인식 (한글·영어 OCR)", value=True
            )
            if btn("텍스트 추출"):
                bar = st.empty()
                text, issues = (
                    call(
                        files.pdf_text,
                        data,
                        ocr,
                        lambda i, n: bar.progress(
                            i / n, text=f"PDF 읽는 중 · {i}/{n}쪽"
                        ),
                    )
                    if ext == "pdf"
                    else (call(files.decode, data), [])
                )
                bar.empty()
                words, miss = files.parse(text)
                launch_editor(3, words, "파일", name, issues + miss)
    review(db, 3, lib)


from concurrent.futures import ThreadPoolExecutor, wait
from time import monotonic
import httpx


@st.cache_resource
def generation_pool():
    return ThreadPoolExecutor(max_workers=2, thread_name_prefix="wordbook")


def start_generation(settings, known):
    job = dict(
        settings=settings, known=known, started=monotonic(), state=("생성 대기 중", [])
    )

    def update(stage, words):
        job["state"] = (stage, words.copy())

    from contextvars import copy_context

    job["task"] = generation_pool().submit(
        copy_context().run, ai.generate, settings, known, update
    )
    s.deck_job = job
    st.rerun()


def show_generation():
    job = s.deck_job
    settings = job["settings"]
    task = job["task"]
    count = settings["count"]
    st.subheader(settings["topic"] + " · AI 단어장")
    st.caption(
        "이 탭에서 다른 메뉴를 이용해도 생성은 계속돼요. 단어 학습으로 돌아오면 결과를 볼 수 있어요."
    )
    bar = st.empty()
    partial = st.empty()
    displayed = 0
    while not task.done():
        stage, words = job["state"]
        elapsed = int(monotonic() - job["started"])
        bar.progress(
            len(words) / count, text=f"{stage} · {len(words)}/{count}개 · {elapsed}초"
        )
        if len(words) > displayed:
            partial.table([{"영단어": w["en"], "한국어 뜻": w["ko"]} for w in words])
            displayed = len(words)
        wait([task], timeout=1)
    issue = ""
    try:
        words = task.result()
    except Exception as ex:
        words = job["state"][1]
        if isinstance(ex, httpx.TimeoutException):
            issue = "AI 응답 시간이 초과됐어요. 잠시 후 다시 시도하세요."
        elif isinstance(ex, httpx.ConnectError):
            issue = "AI 서버에 연결되지 않아요. 서버 실행 상태를 확인하세요."
        else:
            issue = "생성 결과를 확인할 수 없어요. 단어 수를 줄이거나 중복 단어 허용을 선택해 다시 시도하세요."
    s.pop("deck_job", None)
    s.category_choice = settings["category"]
    if not words:
        s.deck_error = (
            issue or "조건에 맞는 단어를 얻지 못했어요. 설정을 바꿔 다시 시도하세요."
        )
        s.retry_deck = job["settings"], job["known"]
        st.rerun()
    s.pop("retry_deck", None)
    s.pop("deck_error", None)
    s.deck_summary = (len(words), count, issue)
    launch_editor(
        2, words, settings["category"], settings["topic"], exclude=job["known"]
    )


def generate(db, lib):
    if "deck_job" in s:
        show_generation()
        return
    if "draft2" in s:
        actual, count, issue = s.get(
            "deck_summary", (len(s.draft2["words"]), len(s.draft2["words"]), "")
        )
        if actual < count:
            st.warning(f"{count}개 중 {actual}개 검토 완료. " + issue)
        else:
            st.success(f"{s.draft2['name']} · 단어 {actual}개를 준비했어요.")
        review(db, 2, lib)
        if btn("미리보기 닫고 새로 만들기"):
            s.pop("draft2", None)
            s.pop("category_choice", None)
            st.rerun()
        return
    if "deck_error" in s:
        st.error(s.deck_error)
        if btn("같은 조건으로 다시 시도"):
            start_generation(*s.retry_deck)
    if "category_choice" not in s:
        st.subheader("어떤 영어를 배우고 싶으세요?")
        st.caption("목적에 맞춰 AI가 단어와 한국어 뜻을 준비해요.")
        icons = [
            "sunny",
            "school",
            "work",
            "mic",
            "flight",
            "badge",
            "assignment",
            "tune",
        ]
        for j, (cat, topics) in enumerate(ai.CATEGORIES.items()):
            if j % 2 == 0:
                cols = st.columns(2)
            with cols[j % 2].container(border=True):
                st.markdown(f":red[:material/{icons[j]}:]")
                st.write("**" + cat + "**")
                st.caption(
                    topics.replace(" ", " · ").replace("_", " ")
                    or "나만의 주제와 학습 자료"
                )
                if btn(cat + " 선택", "category" + str(j)):
                    s.category_choice = cat
                    s.pop("draft2", None)
                    s.pop("suggested", None)
                    st.rerun()
        if btn("저장한 단어장 보기"):
            nav(0)
        return
    cat = s.category_choice
    if btn("← 카테고리 다시 선택"):
        s.pop("category_choice")
        st.rerun()
    st.subheader(cat)
    if cat == "사용자 지정":
        mode = st.radio(
            "학습 자료",
            ["자유 주제 AI 생성", "직접 입력", "파일 업로드"],
            horizontal=True,
        )
        if mode == "직접 입력":
            manual(db, lib)
            return
        if mode == "파일 업로드":
            import_file(db, lib)
            return
    suggested = s.get("suggested", "")
    st.caption(llm.label())
    if not llm.enabled():
        st.info("로컬 모델을 실행하거나 클라우드 AI 연결를 설정해 주세요.")
    topics = ai.CATEGORIES[cat]
    topic = (
        st.selectbox("세부 학습 주제", [x.replace("_", " ") for x in topics.split()])
        if topics
        else st.text_input("자유 주제", suggested)
    )
    a, b, c = st.columns(3)
    level = a.selectbox("난이도", ["초급", "중급", "고급", "혼합"])
    count = b.number_input("단어 개수", 1, 100, 10)
    kind = c.selectbox("단어 유형", ["전체", "명사", "동사", "형용사", "부사", "숙어"])
    request = st.text_input("추가 요청사항")
    exclude = st.radio(
        "기존 단어", ["기존 학습 단어 제외", "중복 단어 허용"], horizontal=True
    )
    if st.button("AI 단어장 생성", disabled=not llm.enabled(), type="primary"):
        if not topic.strip():
            st.warning("주제를 입력하세요.")
            return
        known = (
            {v.norm(w["en"]) for book in lib.books.values() for w in book["words"]}
            if exclude.startswith("기존")
            else set()
        )
        start_generation(
            dict(
                category=cat,
                topic=topic,
                level=level,
                count=count,
                kind=kind,
                request=request,
            ),
            known,
        )


def choose(lib, key):
    if not lib.books:
        st.info("저장된 단어장이 없어요.")
        if btn("내 단어장 열기"):
            nav(0)
        st.stop()
    if "pick" in s:
        selected = s.pop("pick")
        if selected in lib.books:
            s[key] = selected
    bid = st.selectbox(
        "단어장",
        list(lib.books),
        format_func=lambda x: lib.books[x]["name"] + " · " + x[:4],
        key=key,
    )
    return lib.books[bid]


def shelf(db, lib, profile, events):
    a, b, c = st.columns(3)
    if a.button("파일로 단어장 만들기", type="primary", width="stretch"):
        nav(3)
    if b.button("직접 단어장 만들기", width="stretch"):
        nav(1)
    if c.button("AI 단어장 생성", width="stretch"):
        s.pop("category_choice", None)
        nav(2)
    cat = st.selectbox(
        "분류", ["전체", *sorted({b["category"] for b in lib.books.values()})]
    )
    for bid, b in reversed(list(lib.books.items())):
        if cat not in ("전체", b["category"]):
            continue
        with st.container(border=True):
            total, studied, wrong = lib.stats(b)
            tests = [t for t in lib.tests.values() if t["book"] == bid]
            st.caption(b["category"] + "  /  " + bid[:4])
            st.subheader(b["name"])
            st.write(
                f"전체 {total}  ·  응답 {studied}  ·  미학습 {total - studied}  ·  오답 {wrong}  ·  시험 {len(tests)}회"
            )
            if tests:
                st.caption(
                    f"최근 시험 {v.summary(tests[-1])['점수']}점 · {tests[-1]['time'][:10]}"
                )
            st.progress(studied / total)
            a, c, d = st.columns(3)
            if a.button("단어 보기", key="view" + bid):
                s.view = bid
            if c.button("시험 시작", key="start" + bid, type="primary"):
                nav(4, pick=bid)
            if d.button("오답 보기", key="wrong" + bid):
                nav(6, pick=bid)
            if s.get("view") != bid:
                continue
            search = st.text_input("단어·뜻 검색", key="search" + bid)
            order = st.selectbox(
                "정렬", ["등록순", "영단어", "한국어 뜻", "그룹"], key="sort" + bid
            )
            rows = [
                dict(
                    영단어=w["en"],
                    **{"한국어 뜻": w["ko"]},
                    그룹=w["group"],
                    상태="학습" if w["id"] in lib.history else "미학습",
                )
                for w in b["words"]
                if v.norm(search) in v.norm(w["en"] + " " + w["ko"])
            ]
            if order != "등록순":
                rows.sort(key=lambda r: r[order].casefold())
            st.dataframe(rows, hide_index=True)
            st.download_button(
                "CSV 내보내기",
                files.export(b["words"]),
                file_name=b["name"] + ".csv",
                mime="text/csv",
                key="csv" + bid,
            )
            with st.expander("이름 변경 · 단어 추가 및 수정 · 복제 · 삭제"):
                name = st.text_input("이름", b["name"], key="rename" + b["id"])
                category = st.text_input(
                    "카테고리", b["category"], key="class" + b["id"]
                )
                edited = grid(b["words"], b["id"])
                confirm = st.checkbox("단어 삭제 확인", key="drop" + b["id"])
                if btn("변경 저장", "save" + bid):
                    words = call(files.clean, edited)
                    removed = {w["id"] for w in b["words"]} - {w["id"] for w in words}
                    if removed and not confirm:
                        st.warning("단어 삭제를 확인해 주세요.")
                        return
                    if not name.strip():
                        st.warning("이름을 입력하세요.")
                        return
                    call(
                        db.add,
                        "book",
                        book=bid,
                        name=name.strip(),
                        category=category.strip() or "기타",
                        words=words,
                    )
                    st.rerun()
                if btn("저장본 복제", "copy" + bid):
                    call(
                        db.add,
                        "book",
                        book=v.uid(),
                        name=b["name"] + " 복사본",
                        category=b["category"],
                        words=[dict(w, id=v.uid()) for w in b["words"]],
                    )
                    st.rerun()
                if st.checkbox(
                    "단어장 삭제 확인 · 기존 시험 이력은 보존", key="del" + bid
                ) and btn("단어장 삭제", "remove" + bid):
                    call(db.add, "delete", book=bid)
                    st.rerun()
            for t in reversed(tests):
                if btn(
                    t["time"][:16]
                    + " · "
                    + t["mode"]
                    + " · "
                    + str(v.summary(t)["점수"])
                    + "점",
                    "test" + t["id"],
                ):
                    nav(5, show_test=t["id"])
            advice(db, lib, b, profile, events)


def advice(db, lib, b, profile, events):
    bid = b["book"]
    with st.expander("Deep Agents · 개인 복습 추천"):
        if not coach.live():
            st.caption(
                "추천에는 클라우드 AI 연결가 필요해요. 일반 시험은 키 없이 이용할 수 있어요."
            )
        if st.button(
            "학습 이력 분석 요청", key="agent" + bid, disabled=not coach.live()
        ):
            call(ai.recommend, db, lib, b, profile)
            st.rerun()
        for e in reversed(events):
            if e.get("book") != bid or e["kind"] not in ["agent", "skip", "failure"]:
                continue
            st.write(
                e.get("action", "오류" if e["kind"] == "failure" else "보류"),
                e["reason"],
            )
            if e["kind"] != "agent":
                continue
            key = e["id"]
            st.caption(
                "참조 시험 "
                + str(len(e["refs"]))
                + "회 · 조회 "
                + ", ".join(e["trace"])
            )
            if e["action"] == "보류":
                continue
            if e["action"] == "복습":
                st.write(", ".join(w["en"] for w in b["words"] if w["id"] in e["ids"]))
            else:
                st.write(e["topic"])
            if key not in lib.answers:
                yes = btn("추천 수락", "yes" + key)
                if yes or btn("추천 거절", "no" + key):
                    call(db.add, "decision", key="vote" + key, ref=key, accept=yes)
                    st.rerun()
            elif lib.answers[key]:
                if e["action"] == "복습":
                    st.success("단어 시험에서 AI 추천 복습 단어 범위를 선택하세요.")
                elif btn("주제 설정 열기", "topic" + key):
                    nav(2, suggested=e["topic"], category_choice="사용자 지정")
            else:
                st.caption("거절함")


def configure(lib):
    if s.get("exam"):
        play(s.exam)
        return
    b = choose(lib, "testbook")
    bid = b["book"]
    mode = st.radio(
        "시험 유형",
        ["한영 주관식", "영한 주관식", "한영 객관식", "영한 객관식"],
        horizontal=True,
    )
    words = b["words"]
    scope = st.selectbox(
        "시험 범위",
        [
            "전체 단어",
            "특정 단원 및 그룹",
            "직접 선택",
            "오답 단어",
            "미학습 단어",
            "AI 추천 복습 단어",
        ],
        key="scope" + bid,
    )
    if scope == "특정 단원 및 그룹":
        groups = st.multiselect(
            "그룹",
            sorted({w["group"] for w in words}),
            format_func=lambda g: g or "미분류",
        )
        words = [w for w in words if w["group"] in groups]
    if scope == "직접 선택":
        mapping = {w["id"]: w["en"] + " · " + w["ko"] for w in words}
        selected = st.multiselect("단어 선택", list(mapping), format_func=mapping.get)
        words = [w for w in words if w["id"] in selected]
    if scope == "오답 단어":
        words = [w for w in words if w["id"] in lib.wrong]
    if scope == "미학습 단어":
        words = [w for w in words if w["id"] not in lib.history]
    if scope == "AI 추천 복습 단어":
        rec = lib.recommended(bid)
        words = [
            w
            for w in words
            if w["id"] in rec and w["id"] in lib.wrong and w["id"] not in lib.done
        ]
    if not words:
        st.info(
            "출제 가능한 단어가 없어요. 범위를 조정하거나 내 단어장에서 추천을 수락하세요."
        )
        return
    n = st.number_input(
        f"문제 수 · 최대 {len(words)}개", min_value=1, value=min(10, len(words))
    )
    if n > len(words):
        st.warning(f"{len(words)}개 이하로 조정하세요.")
        return
    order = st.radio("출제 순서", ["순차", "랜덤"], horizontal=True)
    timing = st.radio("채점 시점", ["즉시 채점", "일괄 채점"], horizontal=True)
    use_ai = False
    if "주관" in mode:
        choices = ["엄격 채점"] + (["AI 채점"] if llm.enabled() else [])
        use_ai = st.radio("주관식 채점 방식", choices, horizontal=True) == "AI 채점"
        st.caption(
            "등록 답안 불일치만 AI가 검토해요."
            if use_ai
            else "허용 답안과 앞뒤 공백·대소문자만 정규화해요. AI 채점은 로컬 또는 클라우드 AI 연결이 필요해요."
        )
    else:
        st.caption(
            "단어장에 등록된 뜻과 허용 답안의 중복을 제외합니다. 미등록 동의어는 구별되지 않을 수 있어요."
        )
    if btn("시험 시작하기", primary=True):
        s.exam = call(v.exam, b, random_words(words, n, order), mode, timing, use_ai)
        st.rerun()


def random_words(words, n, order):
    import random

    return random.sample(words, n) if order == "랜덤" else words[:n]


def remember(idx, key):
    if s.get("exam"):
        s.exam["items"][idx]["response"] = s.get(key) or ""


def feedback(item, mode):
    st.write(item["status"], " · 정답", item["word"][v.faces(mode)[1]])
    st.caption(item["why"] + "  " + item.get("spelling", ""))


def play(t):
    idx = t["index"]
    items = t["items"]
    item = items[idx]
    total = len(items)
    instant = t["timing"] == "즉시 채점"
    st.caption(f"{t['name']}  /  {t['mode']}  /  {t['timing']}")
    st.progress((idx + 1) / total, text=f"{idx + 1} / {total}")
    st.subheader(item["word"][v.faces(t["mode"])[0]])
    key = t["id"] + str(idx)
    locked = "status" in item
    if key not in s:
        s[key] = item["response"] or (None if item["choices"] else "")
    args = dict(key=key, on_change=remember, args=(idx, key), disabled=locked)
    if item["choices"]:
        st.radio("선택지", item["choices"], index=None, **args)
    else:
        st.text_input("답변", **args)
    if not locked:
        item["response"] = s[key] or ""
    if instant:
        if locked:
            feedback(item, t["mode"])
        elif btn("답변 제출", primary=True):
            if not item["response"].strip():
                st.warning("답변을 입력하거나 다음 문제로 이동하세요.")
            else:
                v.mark(item, t)
                st.rerun()
    left, right = st.columns(2)
    if left.button("이전 문제", disabled=idx == 0):
        t["index"] -= 1
        st.rerun()
    if right.button("다음 문제", disabled=idx == total - 1):
        t["index"] += 1
        st.rerun()
    blanks = sum(not x["response"].strip() for x in items)
    st.caption(
        f"미응답 {blanks}개 · 최종 제출 시 현재 답변을 채점하고 시험을 종료합니다."
    )
    if btn("최종 제출 및 채점", primary=True):
        for x in items:
            v.mark(x, t)
        s.submit_test = True
        st.rerun()
    if st.checkbox("진행 내용 폐기 확인", key="drop" + t["id"]) and btn(
        "저장 없이 시험 종료"
    ):
        s.pop("exam")
        st.rerun()


def repeat(b, words, mode, timing, ai):
    if s.get("exam"):
        st.warning("진행 중인 단어 시험을 먼저 종료해 주세요.")
        return
    s.exam = call(v.exam, b, words, mode, timing, ai)
    nav(4)


def results(db, lib, store):
    if not lib.tests:
        st.info("아직 제출한 시험이 없어요.")
        return
    if "show_test" in s:
        s.resultpick = s.pop("show_test")
    labels = {
        k: f"{t['name']} · {t['mode']} · {t['time'][:16]} UTC · {k[:4]}"
        for k, t in lib.tests.items()
    }
    key = st.selectbox(
        "시험 이력", list(reversed(labels)), key="resultpick", format_func=labels.get
    )
    t = lib.tests[key]
    score = v.summary(t)
    st.subheader(f"{score['점수']}점  ·  정답률 {score['점수']}%")
    st.write("　".join(f"{k} {value}" for k, value in score.items() if k != "점수"))
    st.caption("전체 문항 기준 · 확인 필요 문항은 정정 전까지 득점에서 제외합니다.")
    b = lib.books.get(t["book"])
    if b:
        for wrong, label in [(True, "오답만 다시 시험"), (False, "전체 다시 시험")]:
            ids = [
                x["word"]["id"]
                for x in t["items"]
                if not wrong or x["status"] == "오답"
            ]
            present = {w["id"]: w for w in b["words"]}
            selected = [present[k] for k in ids if k in present]
            if selected and btn(label):
                repeat(b, selected, t["mode"], t["timing"], t["ai"])
            if len(selected) < len(ids):
                st.caption("삭제된 단어는 재시험에서 제외돼요.")
    for idx, x in enumerate(t["items"]):
        with st.container(border=True):
            st.write(
                f"{idx + 1}.",
                x["word"][v.faces(t["mode"])[0]],
                " → ",
                x["response"] or "미응답",
            )
            feedback(x, t["mode"])
            if "original_status" in x:
                st.caption("사용자 정정 · 최초 " + x["original_status"])
            if x["status"] != "미응답":
                with st.expander("채점 직접 정정"):
                    for status in ["정답", "오답"]:
                        if status != x["status"] and btn(
                            status + "으로 변경", key + str(idx) + status
                        ):
                            saved = call(
                                db.add, "correct", test=key, idx=idx, status=status
                            )
                            import writing

                            call(writing.on_event, store, saved)
                            st.rerun()


def notebook(db, lib, store):
    b = choose(lib, "notebook")
    bid = b["book"]
    state = st.radio("복습 상태", ["전체", "미완료", "완료"], horizontal=True)
    chosen = []
    for w in b["words"]:
        wid = w["id"]
        done = wid in lib.done
        if wid not in lib.wrong or state not in ["전체", "완료" if done else "미완료"]:
            continue
        errors = lib.wrong[wid]
        with st.container(border=True):
            if st.checkbox(w["en"] + "  ·  " + w["ko"], key="sel" + wid):
                chosen.append(w)
            st.caption(
                f"오답 {len(errors)}회 · 최근 응답 결과 {lib.history[wid][-1]['status']} · "
                + ("복습 완료" if done else "미완료")
            )
            for label, x in [("최초", errors[0]), ("최근", errors[-1])]:
                st.write(label, x["time"][:16], x["response"])
            if btn("미완료로 변경" if done else "복습 완료", "done" + wid):
                saved = call(
                    db.add, "flag", word=wid, value="미완료" if done else "완료"
                )
                import writing

                call(writing.on_event, store, saved)
                st.rerun()
            with st.expander("단어 수정 · 오답 삭제"):
                en = st.text_input("영단어", w["en"], key="en" + wid)
                ko = st.text_input("한국어 뜻", w["ko"], key="ko" + wid)
                if btn("단어장에도 수정 반영", "edit" + wid):
                    if not en.strip() or not ko.strip():
                        st.warning("두 항목 모두 필요해요.")
                        return
                    w.update(en=en.strip(), ko=ko.strip())
                    call(
                        db.add,
                        "book",
                        book=bid,
                        name=b["name"],
                        category=b["category"],
                        words=b["words"],
                    )
                    st.rerun()
                if btn("오답노트에서 삭제", "erase" + wid):
                    saved = call(db.add, "flag", word=wid, value="삭제")
                    import writing

                    call(writing.on_event, store, saved)
                    st.rerun()
    if chosen:
        mode = st.selectbox(
            "재시험 유형", ["한영 주관식", "영한 주관식", "한영 객관식", "영한 객관식"]
        )
        if btn("선택 오답 재시험", primary=True):
            repeat(b, chosen, mode, "일괄 채점", False)
    else:
        st.caption(
            "재시험을 볼 오답을 선택하세요. 응답 결과와 별도로 완료 상태를 직접 관리합니다."
        )


def render(store, page, profile):
    try:
        from memory3 import vocabulary

        db = vocabulary(store)
        events = db.read()
    except Exception:
        st.warning(
            "단어장 저장소에 연결하지 못했어요. 연결과 vocabulary.sql 적용 여부를 확인하세요."
        )
        return
    lib = v.Library(events)
    if page == 0:
        with st.container(border=True):
            st.subheader("단어 학습")
            stats = [lib.stats(b) for b in lib.books.values()]
            total, learned, wrong = (sum(a) for a in zip((0, 0, 0), *stats))
            st.write(
                f"단어장 {len(stats)}개  ·  학습 {learned} / {total}  ·  오답 {wrong}  ·  시험 {len(lib.tests)}회"
            )
            if btn(
                "단어 시험 이어가기"
                if s.get("exam")
                else "단어 시험 시작"
                if stats
                else "단어 학습 시작"
            ):
                nav(4 if stats or s.get("exam") else 0)
        return
    if s.get("submit_test"):
        t = s.exam
        saved = call(
            db.add, "test", key=t["id"], **{k: x for k, x in t.items() if k != "id"}
        )
        s.pop("submit_test")
        s.pop("exam")
        import writing

        call(writing.on_event, store, saved)
        nav(5, show_test=t["id"])
    if page == 12:
        shelf(db, lib, profile, events)
    elif page == 13:
        manual(db, lib)
    elif page == 14:
        generate(db, lib)
    elif page == 15:
        import_file(db, lib)
    elif page == 16:
        configure(lib)
    elif page == 17:
        results(db, lib, store)
    elif page == 18:
        notebook(db, lib, store)
