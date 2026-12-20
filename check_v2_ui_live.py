"""Local Qwen3 and real Deep Agents, isolated test storage."""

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

with TemporaryDirectory() as folder:
    path = folder + "/test.db"
    import sqlite3

    memory = Store("test", path=path)
    memory.db.close()
    memory.db = sqlite3.connect(path, check_same_thread=False)
    with patch("storage.Store", return_value=memory):
        at = AppTest.from_file("app.py", default_timeout=350).run()

        def click(label):
            next(b for b in at.button if b.label == label).click().run()
            assert not at.exception and not at.error, (at.exception, at.error)

        click("내 문장 분석하기")
        for s in ("I go home yesterday.", "I eat pizza last night."):
            at.text_area[0].input(s).run()
            click("교정하고 분석하기")
        card = next(w.latest(memory.read()))
        assert card["tools"] == ["learning_history"]
        print(card["lesson"], card["prompt"], card["answer"], flush=True)
        at.sidebar.button[0].click().run()
        click("내 문장으로 복습")
        for i, answer in enumerate(
            [w.writings(memory.read())[-1]["corrected"], card["answer"]]
        ):
            at.text_input[i].input(answer).run()
            [b for b in at.button if b.label == "답변 확인"][i].click().run()
            assert not at.error and not at.exception
        assert sum(e.get("passed", False) for e in memory.read()) == 2
        click("새 영작으로 개선 확인")
        for text in ["I watched a movie yesterday.", "We played tennis last Sunday."]:
            at.text_area[0].input(text).run()
            click("교정하고 분석하기")
        assert not list(w.latest(memory.read()))
        at.sidebar.button[13].click().run()
        assert not at.error and not at.exception
        assert "개선" in at.dataframe[0].value["최근 개선"].values
        memory.db.close()
        print("PASS: real model through UI and improvement report")
