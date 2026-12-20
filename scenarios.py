import coach
from lessons import question
from storage import Store, state


def seed(db):
    assert not coach.live()
    q = question("과거")
    for i in range(4):
        e = db.add("영작", q=q, topic="과거", response="go", ok=False)
        coach.process(db, e)
        coach.process(db, e)
    db.add("응답", accept=False, ref="run-" + e["id"], plan=["현재", "과거"])
    db.add("설정", profile={"level": "A2"})
    coach.process(
        db, db.add("재풀이", ref=e["id"], topic="과거", q=q, response="went", ok=True)
    )
    body = "I go home yesterday."
    import hashlib

    story = db.add(
        "스토리",
        story="example",
        digest=hashlib.sha256(body.encode()).hexdigest(),
        title="어제",
        body=body,
        source="예문 데모",
        report=coach.analyze(body, {}),
    )
    coach.process(db, story)
    db.add(
        "코치",
        source="중복 검사 예시",
        action="보류",
        reason="동일 스토리 · 기존 분석 재사용",
        ref=story["id"],
        plan=[],
        exercise=None,
    )
    for _ in range(2):
        coach.process(
            db,
            db.add(
                "영작", q=question("현재"), topic="현재", response="walks", ok=False
            ),
        )


if __name__ == "__main__":
    db = Store("test", path=":memory:")
    seed(db)
    events = db.read()
    logs = [v for v in events if v["kind"] == "코치"]
    assert len(logs) == 9 and not state(events)[1]
    assert [v["action"] for v in logs] == [
        "보류",
        "복습",
        "설명",
        "계획",
        "보류",
        "쉐도잉",
        "보류",
        "보류",
        "복습",
    ]
    assert (
        logs[1]["exercise"]["mode"] == "배열" and logs[-1]["exercise"]["mode"] == "번역"
    )
    for v in logs:
        print(v["action"], v["reason"], (v["exercise"] or {}).get("mode", ""))
