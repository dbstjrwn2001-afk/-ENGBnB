import os

os.environ.update(OPENAI_API_KEY="", ENGBNB_LOCAL="1", LANGSMITH_TRACING="false")
import writing as w
from storage import Store

db = Store("fixture", path=":memory:")


def goal(g):
    e = db.add("설정", profile={"goal": g})
    w.refresh(db, e)


def send(text):
    e = w.submit(db, text, "직접 영작")
    print(text, e["corrected"], e["errors"], e["successes"], flush=True)
    for d in db.read():
        if d["kind"] == "개인 코치" and d["topic"] == "과거" and d["id"] not in seen:
            print(d["action"], d["reason"], d.get("answer"), d.get("tools"), flush=True)
            seen.add(d["id"])
    return e


seen = set()
goal("여행 영어 · 공항")
a = send("I go to school yesterday.")
assert w.level(db.read()) == "분석 자료 부족"
assert send(a["original"]) == a
send("I eat pizza last night.")
send("I meet my friend yesterday.")
goal("취업 면접 영어")
runs = list(w.latest(db.read()))
print("Goal", [r["answer"] for r in runs], flush=True)
if runs:
    db.add("추천 거절", ref=runs[0]["id"], topic="과거", goal="취업 면접 영어")
send("I buy a book yesterday.")
send("I watched a movie yesterday.")
send("We played tennis last Sunday.")
print("active", list(w.latest(db.read())))
assert not list(w.latest(db.read()))
cards = [x for x in db.read() if x.get("tools") and x["topic"] == "과거"]
assert cards[0]["action"] == "practice" and cards[1]["action"] == "explain"
assert (
    runs
    and runs[0]["goal"] == "취업 면접 영어"
    and runs[0]["answer"] != cards[0]["answer"]
)
assert any("거절한" in x.get("reason", "") for x in db.read())
assert [ok for _, ok in w.evidence(db.read())["과거"]][-2:] == [True, True]
assert len(w.writings(db.read())) == 6
db = Store("correct", path=":memory:")
rows = [
    w.submit(db, s, "직접 영작")
    for s in (
        "He worked yesterday.",
        "I watched a movie yesterday.",
        "We played tennis last Sunday.",
    )
]
print([(s["errors"], s["successes"]) for s in rows])
assert not any(s["errors"] for s in rows)
assert not any(e.get("tools") for e in db.read())
assert not list(w.latest(db.read()))
print("PASS")
