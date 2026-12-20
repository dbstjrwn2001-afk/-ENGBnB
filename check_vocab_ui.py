import os

for name in ["OPENAI_API_KEY", "SUPABASE_URL", "SUPABASE_ANON_KEY"]:
    os.environ[name] = ""
os.environ["ENGBNB_LOCAL"] = "0"
os.environ["LANGSMITH_TRACING"] = "false"
from streamlit.testing.v1 import AppTest
from vocab import VocabularyStore, Library

at = AppTest.from_file("app.py", default_timeout=30).run()


def check():
    assert not at.exception, at.exception
    assert not at.error, at.error


def click(name):
    next(b for b in at.button if b.label == name).click().run()
    check()


def page(n):
    at.sidebar.button[
        [0, 4, 5, 6, 7, 9, 2, 3, 8, 12, 16, 17, 18, 10, 11].index(12 if n == 14 else n)
    ].click().run()
    if n == 14:
        click("AI 단어장 생성")
    check()


def lib():
    return Library(VocabularyStore(at.session_state.owner).read())


for n in [14, 12, 16, 17, 18]:
    page(n)
page(14)
click("사용자 지정 선택")
at.radio[0].set_value("직접 입력").run()
at.text_area[0].input("Day 1\napple 사과\nbanana 바나나\npear 배").run()
click("입력 표 열기")
next(x for x in at.text_input if x.label == "단어장 이름").input("과일").run()
click("검토한 단어장 저장")

assert len(lib().books) == 1
click("단어 보기")
click("저장본 복제")
assert len(lib().books) == 2
click("시험 시작")
at.radio[2].set_value("일괄 채점").run()
click("시험 시작하기")
at.text_input[0].input("wrong").run()
click("다음 문제")
at.text_input[0].input("BANANA").run()
click("이전 문제")
assert at.text_input[0].value == "wrong"
page(0)
page(16)
assert at.text_input[0].value == "wrong"
assert "apple" not in str(at.markdown)
click("최종 제출 및 채점")
assert len(lib().wrong) == 1 and len(lib().tests) == 1
click("오답만 다시 시험")
at.text_input[0].input("apple").run()
click("최종 제출 및 채점")
assert len(lib().wrong) == 1 and not lib().done
page(18)
if not any(b.label == "복습 완료" for b in at.button):
    at.selectbox[0].select(list(lib().books)[1]).run()
click("복습 완료")
assert lib().done
click("미완료로 변경")
assert not lib().done
click("오답노트에서 삭제")
assert not lib().wrong
page(16)
at.radio[0].set_value("영한 객관식").run()
click("시험 시작하기")
at.radio[0].set_value("사과").run()
click("답변 제출")
assert at.session_state.exam["items"][0]["status"] == "정답"
click("최종 제출 및 채점")
click("오답으로 변경")
assert len(lib().wrong) == 1
print("Vocabulary UI OK")
