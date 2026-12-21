"""Combined recommendation UI regression with offline model fixtures."""

from unittest.mock import patch
from tempfile import TemporaryDirectory
import sqlite3, os

os.environ.update(
    ENGBNB_LOCAL="1",
    OPENAI_API_KEY="",
    SUPABASE_URL="",
    SUPABASE_ANON_KEY="",
    LANGSMITH_TRACING="false",
    ENGBNB_ACTIVITY_PASSWORD="local-test",
)
from streamlit.testing.v1 import AppTest
import writing as w
from storage import Store
import memory3 as m

with TemporaryDirectory() as folder:
    path = folder + "/test.db"
    con = sqlite3.connect(path, check_same_thread=False)
    db = Store("fixture", path=path, connection=con)
    v = m.vocabulary(db)
    word = dict(id="w", en="experience", ko="경험")
    v.add("book", book="b", words=[word], name="test", category="travel")
    for i in range(2):
        v.add("test", book="b", items=[dict(word=word, status="오답")])

    def decision(ctx, trace):
        trace.extend(["learning_history", "get_wrong_vocabulary"])
        return dict(
            action="practice",
            answer="I had a good experience.",
            prompt="좋은 경험을 했어요.",
            reason="테스트",
            lesson="예문",
        )

    with (
        patch.object(w.tutor, "decide", side_effect=decision) as agent,
        patch("storage.Store", return_value=db),
    ):
        for s in ["I go home yesterday.", "We go home yesterday."]:
            e = db.add(
                "영작 분석",
                original=s,
                corrected=s.replace(" go ", " went "),
                source="직접 영작",
                assess=True,
                errors=["과거"],
                successes=[],
                reason="예문",
                model="fixture",
            )
            w.evaluate(db, e)
        at = AppTest.from_file("app.py", default_timeout=45).run()

        def check():
            assert not at.exception and not at.error, (
                [e.value for e in at.error],
                at.exception,
            )

        def click(label):
            next(x for x in at.button if x.label == label).click().run()
            check()

        check()
        assert any("experience" in x.value for x in at.info)
        click("내 문장으로 복습")
        click("나중에 하기")
        assert not list(w.latest(db.read()))
        at.sidebar.button[-1].click().run()
        check()
        assert not at.json
        next(x for x in at.text_input if x.label == "실행 기록 암호").input(
            "local-test"
        ).run()
        check()
        assert at.json
        click("과거 추천 다시 허용")
        assert list(w.latest(db.read()))
        click("실력 평가에서 제외")
        assert not list(w.latest(db.read()))
        click("평가 복원")
        assert list(w.latest(db.read()))
        at.sidebar.button[13].click().run()
        check()
        assert agent.call_count == 1
        db.add(
            "개인 코치",
            action="error",
            topic="현재",
            reason="fixture",
            goal="일상 대화",
            refs=[],
        )
        at.sidebar.button[0].click().run()
        check()
        assert any("다시 분석" in b.label for b in at.button)
    con.close()
print("PASS combined UI, postpone, restore, memory controls, report")
