import os

os.environ["OPENAI_API_KEY"] = ""
os.environ["ENGBNB_LOCAL"] = "0"
import grammar as g
from lessons import TOP
from unittest.mock import patch

assert len(g.GROUPS) == 19 and len(g.UNITS) == 60 and set(TOP) <= g.UNITS.keys()
for topic, u in g.UNITS.items():
    assert len(u["examples"]) == 2 and all(
        u[k] for k in ("use", "tip", "rule", "compare")
    )
    for text, ko in u["examples"]:
        en, answer, blank = g.split(text)
        assert (
            ko
            and en == blank.replace("____", answer)
            and "[" not in en
            and "]" not in en
        )
    assert g.wrong(u) != g.split(u["examples"][0][0])[0]
    for mode in ["빈칸 채우기", "단어 배열", "영작"]:
        q = g.practice(topic, mode)
        assert g.grade(q, q["answer"])[0]
sample = dict(
    sentence="I called a friend yesterday.",
    korean="나는 어제 친구에게 전화했다.",
    target="called",
    incorrect="call",
    explanation="과거형을 씁니다.",
)
check = dict(
    valid=True,
    korean=sample["korean"],
    explanation=sample["explanation"],
    reason="과거형",
)
for mode in g.MODES:
    data = (
        sample
        if mode != "문장 변환"
        else dict(
            source="I call a friend.",
            instruction="어제 한 일로 바꾸세요.",
            answer=sample["sentence"],
            explanation=sample["explanation"],
        )
    )
    with patch("learning_ai.ask", side_effect=[data, check]):
        q = g.create("과거", "초급", mode, [])
        assert (
            q["mode"] == mode
            and q["answer"]
            and q["verified"]
            and g.grade(q, q["answer"])[0]
        )
with patch("learning_ai.ask", side_effect=[sample, dict(check, valid=False)] * 3):
    try:
        g.create("과거", "초급", "객관식", [])
    except ValueError:
        pass
    else:
        raise AssertionError("Rejected exercise leaked")
print("60 units, 120 examples, 7 formats, rejection OK")
