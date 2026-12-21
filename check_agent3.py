"""Policy and persistence tests with deterministic LLM fixtures, never for user-facing data."""

import os

os.environ.update(ENGBNB_LOCAL="1", OPENAI_API_KEY="", LANGSMITH_TRACING="false")
from unittest.mock import patch
from datetime import timedelta
import writing as w
import memory3 as m
import vocab
from storage import Store
from tempfile import TemporaryDirectory


def analysis(text, p):
    error = " go " in text
    return dict(
        original=text,
        corrected=text.replace(" go ", " went "),
        errors=["과거"] if error else [],
        successes=[] if error else ["과거"],
        reason="fixture",
        model="fixture",
    )


def decide(ctx, trace):
    trace.append("learning_history")
    word = ctx.get("wrong_word", {}).get("en", "holiday")
    return dict(
        action="practice",
        answer=f"My {word} was good.",
        prompt=ctx["goal"],
        lesson="fixture",
        reason="fixture",
    )


def send(db, text):
    return w.submit(db, text, "직접 영작")


def pair(db):
    send(db, "I go home yesterday.")
    send(db, "We go outside yesterday.")


def card(db):
    return next(w.latest(db.read()), None)


def test_words(db):
    v = m.vocabulary(db)
    word = dict(id="w", en="experience", ko="경험")
    b = v.add("book", book="a", name="test", category="여행", words=[word])
    for _ in range(2):
        t = vocab.exam(b, [word], "영한 주관식", "일괄", False)
        x = t["items"][0]
        x["response"] = "실험"
        vocab.mark(x, t)
        event = v.add("test", key=t.pop("id"), **t)
        w.on_event(db, event)
    return event


with (
    patch.object(w, "analyze", side_effect=analysis) as analyze,
    patch.object(w.tutor, "decide", side_effect=decide) as agent,
):
    db = Store("one", path=":memory:")
    first = send(db, "I go home yesterday.")
    assert w.level(db.read()) == "분석 자료 부족" and not card(db)
    assert send(db, "I  go home yesterday!") == first and analyze.call_count == 1
    w.submit(db, "He go home yesterday.", "외부 자료")
    assert len(w.evidence(db.read())["과거"]) == 1
    send(db, "We go outside yesterday.")
    assert card(db)["action"] == "practice"
    send(db, "They go out yesterday.")
    assert card(db)["strategy"] == "비교"
    old = card(db)
    db.add("추천 거절", topic="과거", ref=old["id"], goal=old["goal"])
    send(db, "They go home last night.")
    assert not card(db) and agent.call_count == 2
    setting = db.add("설정", profile={"goal": "면접", "style": "개념"})
    w.refresh(db, setting)
    assert card(db)["prompt"] == "면접" and card(db)["strategy"] == "개념"
    n = agent.call_count
    w.refresh(db, setting)
    assert agent.call_count == n
    evt = test_words(db)
    assert "experience" in card(db)["answer"] and len(card(db)["word"]["tests"]) == 2
    count = agent.call_count
    w.on_event(db, evt)
    assert agent.call_count == count
    send(db, "We studied yesterday.")
    send(db, "She ate soup yesterday.")
    assert (
        not card(db)
        and m.progress(db.read(), w.evidence(db.read()))["과거"]["improved"]
    )
    assert not w.daily(db, db.read()) or not w.daily(db, db.read())
    assert agent.call_count == count
    print("1-11 and 15 OK")
    other = Store("two", path=":memory:")
    pair(other)
    before = agent.call_count
    future = m.day() + timedelta(days=8)
    w.daily(other, other.read(), future)
    w.daily(other, other.read(), future)
    assert agent.call_count == before + 1
    with patch.object(w.tutor, "decide", side_effect=TimeoutError):
        send(other, "They go home yesterday.")
        assert m.facts(other.read(), "과거")[-1]["action"] == "error"
        assert len(w.writings(other.read())) == 3
    print("12,14 OK")
    with TemporaryDirectory() as d:
        path = d + "/test.db"
        a, b = [Store(owner, path=path) for owner in ("A", "B")]
        pair(a)
        pair(b)
        test_words(a)
        assert not m.candidates(m.library(b))
        a.add("평가 제외", ref=first["id"])
        assert not card(a) and card(b)
        a.add("평가 복원", ref=first["id"])
        assert card(a)
        a.forget(first["id"])
        assert not card(a) and card(b) and len(w.writings(a.read())) == 1
        a.db.close()
        b.db.close()
    print("13 OK plus edit, forget and isolation")
