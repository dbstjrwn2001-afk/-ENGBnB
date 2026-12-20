"""Explicit local-only Streamlit smoke test with real model requests."""

import os

for name in ("OPENAI_API_KEY", "SUPABASE_URL", "SUPABASE_ANON_KEY"):
    os.environ[name] = ""
os.environ["ENGBNB_LOCAL"] = "1"
os.environ["LANGSMITH_TRACING"] = "false"
from streamlit.testing.v1 import AppTest
from vocab import VocabularyStore, Library
from storage import Store

at = AppTest.from_file("app.py", default_timeout=600).run()


def check():
    assert (
        not at.exception
        and not at.error
        and not [w for w in at.warning if "오답노트에 기록" not in w.value]
    ), (at.exception, [x.value for x in at.error], [x.value for x in at.warning])


def click(label):
    next(b for b in at.button if b.label == label).click().run()
    check()


def widget(kind, label):
    return next(x for x in getattr(at, kind) if x.label == label)


def pick(label, value):
    widget("selectbox", label).select(value).run()
    check()


click("내 단어장")
click("AI 단어장 생성")
click("여행 영어 선택")
pick("세부 학습 주제", "공항")
pick("단어 유형", "명사")
widget("number_input", "단어 개수").set_value(3).run()
click("AI 단어장 생성")
draft = at.session_state.draft2
words = draft["words"]
print("LIVE deck", [(w["en"], w["ko"]) for w in words], flush=True)
assert len(words) == 3
db = VocabularyStore(at.session_state.owner)
assert not db.read()
click("저장하고 바로 시험 시작")
for j, w in enumerate(words):
    widget("text_input", "답변").input(w["en"]).run()
    click("답변 제출")
    if j < 2:
        click("다음 문제")
click("최종 제출 및 채점")
lib = Library(db.read())
assert (
    len(lib.books) == 1
    and len(lib.tests) == 1
    and not lib.wrong
    and len(lib.history) == 3
)
print("LIVE exam submitted", flush=True)
click("문법 학습")
for group, t in [
    ("시제", "현재완료진행"),
    ("관계사", "관계부사"),
    ("조건문 및 가정법", "가정법 과거완료"),
]:
    pick("문법 분류", group)
    pick("학습 단원", t)
    assert t in [x.value for x in at.subheader]
widget("radio", "학습 방식").set_value("맞춤 시험").run()
at.multiselect[0].set_value(["과거", "주어와 동사의 수 일치"]).run()
pick("시험 난이도", "중급")
at.multiselect[1].set_value(["객관식", "빈칸 채우기"]).run()
widget("number_input", "문제 개수").set_value(2).run()
click("새 AI 문법 시험 생성")
qs = at.session_state.gtest
print("LIVE grammar", qs, flush=True)
assert len(qs) == 2 and [q["mode"] for q in qs] == ["객관식", "빈칸 채우기"]
assert all(q["verified"] for q in qs)
widget("radio", "답 선택").set_value(
    next(x for x in qs[0]["options"] if x != qs[0]["answer"])
).run()
click("채점하기")
widget("text_input", "내 답변").input(qs[1]["answer"]).run()
[b for b in at.button if b.label == "채점하기"][1].click().run()
check()
click("영작 오답노트")
widget("radio", "답 선택").set_value(qs[0]["answer"]).run()
click("채점하기")
events = Store(at.session_state.owner).read()
assert [e["ok"] for e in events if "ok" in e] == [False, True, True]
print("LIVE multi-unit test + retry OK")
