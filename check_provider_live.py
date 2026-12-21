"""Opt-in synthetic smoke test. Uses real free quota, writes no learner records."""

import os, time, uuid
from dotenv import load_dotenv

load_dotenv()
os.environ["ENGBNB_ENV"] = "cloud"
import cloud_runtime as rt

if rt.provider() != "cloudflare" or not rt.ready():
    raise SystemExit("SKIP: Cloudflare Free credentials required")
import accounts
from getpass import getpass
from supabase import create_client
from storage import Store
import grammar, vocab_ai, writing, memory3, vocab
from langsmith import Client, traceable

email = input("Test account email: ").strip()
if not accounts.permitted(email):
    raise SystemExit("Use an allowed test account")
c = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_ANON_KEY"])
c.auth.sign_in_with_password({"email": email, "password": getpass()})
status = {}
rt.bind(c, status)
rid = uuid.uuid4()


@traceable(name="ENGBnB synthetic integration")
def run():
    db = Store("synthetic", path=":memory:")
    db.add("설정", profile={"goal": "여행 영어 · 공항"})
    v = memory3.vocabulary(db)
    word = dict(id="x", en="experience", ko="경험")
    b = v.add("book", book="b", name="demo", category="여행", words=[word])
    for i in range(2):
        test = vocab.exam(b, [word], "영한 주관식", "즉시", False)
        item = test["items"][0]
        item["response"] = "예시"
        vocab.mark(item, test)
        v.add("test", key=test.pop("id"), **test)
    for s in ["I go to school yesterday.", "I eat pizza last night."]:
        e = writing.submit(db, s, "직접 영작")
        assert "과거" in e["errors"] and e["translation"]
        print(e["corrected"], e["translation"], e["reason"])
    r = memory3.facts(db.read(), "과거")[-1]
    assert (
        r["tools"][:2] == ["learning_history", "get_wrong_vocabulary"]
        and "experience" in r["answer"].lower()
    )
    print(r["tools"], r["reason"], r["tokens"], r["duration_ms"])
    assert grammar.create("과거", "초급", "빈칸 채우기", [])["verified"]
    deck = vocab_ai.generate(dict(count=2, category="여행 영어", topic="공항"), [])
    assert len(deck) == 2
    assert (
        vocab_ai.judge("begin", ["시작하다"], "시작하다라는 뜻", "영한 주관식")[
            "status"
        ]
        == "정답"
    )
    assert (
        len(
            writing.story(db, "I visit Paris yesterday. I liked the food.")["sentences"]
        )
        == 2
    )
    print("PASS synthetic AI, manual quality review required")


start = time.monotonic()
try:
    run(langsmith_extra={"run_id": rid})
    if os.getenv("LANGSMITH_TRACING") == "true":
        client = Client()
        for _ in range(10):
            time.sleep(2)
            try:
                tree = client.read_run(rid, load_child_runs=True)
                types = {r.run_type for r in tree.child_runs or []}
                if tree.end_time and {"tool", "llm"} <= types:
                    print("Verified LangSmith", rid)
                    break
            except Exception:
                continue
        else:
            raise RuntimeError("Trace not verified")
finally:
    print(round(time.monotonic() - start, 2), "seconds", status)
    c.auth.sign_out({"scope": "local"})
