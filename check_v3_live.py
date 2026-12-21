"""Real local Qwen3 + SDK, no remote credentials, synthetic learner only."""

import os

os.environ.update(OPENAI_API_KEY="", ENGBNB_LOCAL="1", LANGSMITH_TRACING="false")
import writing as w
import memory3 as m
import vocab
from storage import Store

db = Store("live", path=":memory:")
db.add("설정", profile={"goal": "여행 영어 · 공항"})
v = m.vocabulary(db)
word = dict(id="x", en="experience", ko="경험")
b = v.add("book", book="b", name="OPIc", category="여행", words=[word])
for i in range(2):
    test = vocab.exam(b, [word], "영한 주관식", "즉시", False)
    a = test["items"][0]
    a["response"] = "예시"
    vocab.mark(a, test)
    v.add("test", key=test.pop("id"), **test)
for s in ("I go to school yesterday.", "I eat pizza last night."):
    e = w.submit(db, s, "직접 영작")
    print(e["corrected"], e["errors"], flush=True)
r = m.facts(db.read(), "과거")[-1]
print(r, flush=True)
assert r["tools"][0] == "learning_history" and len(r["tools"]) >= 2
assert "experience" in r["answer"].lower() and len(r["word"]["tests"]) == 2
for s in ("I watched a movie yesterday.", "We played tennis last Sunday."):
    w.submit(db, s, "직접 영작")
assert not list(w.latest(db.read()))
print("PASS combined and recovery")
