"""Deterministic regression tests. Model responses are fixtures only."""

import os
from tempfile import TemporaryDirectory
from unittest.mock import patch

os.environ.update(
    OPENAI_API_KEY="",
    SUPABASE_URL="",
    SUPABASE_ANON_KEY="",
    ENGBNB_LOCAL="1",
    LANGSMITH_TRACING="false",
)
from streamlit.testing.v1 import AppTest
from storage import Store
import writing as w


def analyze(text, p):
    fixed = text.replace(" go ", " went ")
    return dict(
        original=text,
        corrected=fixed,
        translation="테스트",
        reason="회귀 테스트",
        suggestion="",
        model="fixture",
        errors=["과거"] if fixed != text else [],
        successes=["과거"] if fixed == text else [],
    )


def decide(ctx, trace):
    return dict(
        action="practice",
        lesson="과거",
        reason="회귀 테스트",
        answer="We traveled.",
        prompt="우리는 여행했다.",
    )


with (
    TemporaryDirectory() as folder,
    patch.object(w, "analyze", side_effect=analyze) as calls,
    patch.object(w.tutor, "decide", side_effect=decide) as agent,
):
    path = folder + "/test.db"
    db = Store("one", path=path)
    for s in ["I walked.", "She walked.", "They went home."]:
        w.submit(db, s, "직접 영작")
    assert not agent.called and not list(w.latest(db.read()))
    w.submit(db, "I go out yesterday.", "외부 자료")
    assert not w.submit(db, "I go out yesterday.", "직접 영작")["assess"]
    assert len(w.evidence(db.read())["과거"]) == 3
    before = calls.call_count
    w.submit(db, "  I   WALKED!", "스토리 영작")
    assert calls.call_count == before
    db.db.close()
    other = Store("other", path=path)
    assert not other.read()
    other.db.close()
    db = Store("one", path=path)
    assert len(w.writings(db.read())) == 5
    db.db.close()
    import sqlite3

    memory = Store("test", path=path)
    memory.db.close()
    memory.db = sqlite3.connect(path, check_same_thread=False)
    with patch("storage.Store", return_value=memory):
        at = AppTest.from_file("app.py", default_timeout=45).run()

        def click(label):
            next(b for b in at.button if b.label == label).click().run()
            assert not at.exception and not at.error, (at.exception, at.error)

        click("내 문장 분석하기")
        for s in ("I go home yesterday.", "We go home yesterday."):
            at.text_area[0].input(s).run()
            click("교정하고 분석하기")
        assert agent.call_count == 1
        at.sidebar.button[0].click().run()
        click("내 문장으로 복습")
        for i, answer in enumerate(["We went home yesterday.", "We traveled."]):
            at.text_input[i].input(answer).run()
            [b for b in at.button if b.label == "답변 확인"][i].click().run()
            assert not at.error and not at.exception
        assert sum(e.get("passed", False) for e in memory.read()) == 2
        click("이 목표에서 추천 숨기기")
        assert not list(w.latest(memory.read()))
        w.submit(memory, "They go home yesterday.", "직접 영작")
        assert agent.call_count == 1
        memory.db.close()
        print(
            "PASS: isolation, persistence, exclusions, no unnecessary intervention, UI, review, refusal"
        )
