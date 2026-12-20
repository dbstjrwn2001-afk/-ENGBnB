import os

for name in ["OPENAI_API_KEY", "SUPABASE_URL", "SUPABASE_ANON_KEY"]:
    os.environ[name] = ""
os.environ["LANGSMITH_TRACING"] = "false"
from streamlit.testing.v1 import AppTest

at = AppTest.from_file("app.py", default_timeout=25).run()


def check():
    assert not at.exception, at.exception
    assert not at.error, at.error


check()
for i in [11, 9, 0, 1, 2, 3, 4, 5, 6, 7, 8, 10]:
    at.sidebar.button[i].click().run()
    check()
    if i == 11:
        next(x for x in at.button if "해커톤" in x.label).click().run()
        check()
    print(i, "ok")


def click(label):
    next(b for b in at.button if b.label == label).click().run()
    check()


at.sidebar.button[11].click().run()
click("새 데모 세션 시작")
at.sidebar.button[5].click().run()
at.text_input[0].input("bad").run()
click("채점하기")
at.sidebar.button[8].click().run()
assert not any("Birds sing beautifully." in x.value for x in at.markdown)
at.text_input[0].input("Birds sing beautifully.").run()
click("채점하기")
click("유사 문제 만들기")
at.sidebar.button[6].click().run()
click("저장하고 첨삭하기")
click("저장하고 첨삭하기")
click("교정본 따라 말하기")
assert at.selectbox[0].value.endswith("+")
print("flow ok")
