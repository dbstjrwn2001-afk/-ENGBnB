import os

os.environ["ENGBNB_LOCAL"] = "0"
import os, io, tempfile
from unittest.mock import patch
from pathlib import Path

os.environ["LANGSMITH_TRACING"] = "false"
os.environ["OPENAI_API_KEY"] = ""
from openpyxl import Workbook
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, NameObject
import vocab as v
import vocab_ai as ai
import vocab_files as f
from storage import Store
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage

words, bad = f.parse(
    f.decode(
        "Day 1\n1. Apple 사과\ntake off - 이륙하다\nUnit 2\npear,배\n???".encode(
            "cp949"
        )
    )
)
assert len(words) == 3 and bad == ["???"] and words[-1]["group"] == "Unit 2"
words[0]["en_alt"] = "fruit | pome"
csv = f.tables(f.export(words), "csv")["CSV"]
rows, bad = f.from_columns(csv[1:], 0, 1, 2, aliases={"en_alt": 3})
assert rows[0]["en_alt"] == "fruit | pome" and not bad
wb = Workbook()
wb.active.append(["Day 2", "사과", "apple"])
wb.active.append([None, "배", "pear"])
buf = io.BytesIO()
wb.save(buf)
rows, bad = f.from_columns(f.tables(buf.getvalue(), "xlsx")["Sheet"], 2, 1, 0)
assert rows[-1]["group"] == "Day 2" and rows[0]["en"] == "apple"
pdf = PdfWriter()
page = pdf.add_blank_page(200, 200)
from pypdf.generic import DictionaryObject

page[NameObject("/Resources")] = DictionaryObject(
    {
        NameObject("/Font"): DictionaryObject(
            {
                NameObject("/F1"): DictionaryObject(
                    {
                        NameObject("/Type"): NameObject("/Font"),
                        NameObject("/Subtype"): NameObject("/Type1"),
                        NameObject("/BaseFont"): NameObject("/Helvetica"),
                    }
                )
            }
        )
    }
)
stream = DecodedStreamObject()
stream.set_data(b"BT /F1 12 Tf 10 100 Td (apple) Tj ET")
page[NameObject("/Contents")] = pdf._add_object(stream)
buf = io.BytesIO()
pdf.write(buf)
text, miss = f.pdf_text(buf.getvalue())
assert "apple" in text and miss and not f.parse(text)[0]
for typ in ["한영", "영한"]:
    for mode in ["주관식", "객관식"]:
        question = typ + " " + mode
        opts = v.options(words[0], words, question)
        assert len(opts) == len(set(opts)) == 3
        assert (
            v.grade(words[0], question, words[0][v.faces(question)[1]])["status"]
            == "정답"
        )
assert v.grade(words[0], "한영 주관식", " POME ")["status"] == "정답"
assert v.grade(words[0], "한영 주관식", "appl")["status"] == "오답"
assert v.grade(words[0], "한영 주관식", "appl", True)["status"] == "확인 필요"
assert v.grade(words[0], "영한 주관식", " ")["status"] == "미응답"
with (
    patch("coach.live", return_value=True),
    patch(
        "coach.ask",
        return_value={"status": "정답", "why": "typo", "spelling": "철자 오류"},
    ) as ask,
):
    assert (
        v.grade(words[0], "한영 주관식", "apple", True)["status"] == "정답"
        and not ask.called
    )
    assert v.grade(words[0], "한영 주관식", "appl", True)["status"] == "오답"
with patch(
    "coach.ask",
    return_value={"words": [{"en": "APPLE", "ko": "사과"}, {"en": "sun", "ko": "해"}]},
):
    assert len(ai.generate({"count": 2}, {"apple"})) == 1
try:
    v.options(words[0], [words[0], f.row("apple", "다른 뜻")], "영한 객관식")
except ValueError:
    pass
else:
    raise AssertionError


class Scripted(GenericFakeChatModel):
    def bind_tools(self, tools, **kwargs):
        return self


def call(name, args, i):
    return AIMessage(content="", tool_calls=[dict(name=name, args=args, id=str(i))])


with tempfile.TemporaryDirectory() as tmp:
    path = str(Path(tmp) / "check.db")
    old = Store("A", path=path)
    old.add("설정", profile={"name": "test"})
    db = v.VocabularyStore("A", path=path)
    other = v.VocabularyStore("B", path=path)
    b = db.add("book", book="one", name="과일", category="일상", words=words)
    t = v.exam(b, words, "한영 주관식", "일괄 채점", False)
    t["items"][0]["response"] = "wrong"
    for x in t["items"]:
        v.mark(x, t)
    db.add("test", key=t.pop("id"), **t)
    assert not other.read() and len(old.read()) == 1
    lib = v.Library(db.read())
    assert lib.stats(b) == (3, 1, 1)
    wid = words[0]["id"]
    chat = Scripted(
        messages=iter(
            [
                call("lookup", {"section": "history"}, 1),
                call("lookup", {"section": "words"}, 2),
                call(
                    "Advice",
                    dict(action="복습", ids=[wid, "bad"], topic="", reason="test"),
                    3,
                ),
            ]
        )
    )
    ai.recommend(db, lib, b, {}, chat)
    run = db.read()[-1]
    assert (
        run["kind"] == "agent"
        and run["ids"] == [wid]
        and run["trace"] == ["history", "words"]
    ), run
    ai.recommend(db, lib, b, {}, chat)
    assert db.read()[-1]["kind"] == "skip"
    db.add("decision", ref=run["id"], accept=False)
    assert not v.Library(db.read()).recommended("one")
    db.add("delete", book="one")
    assert not v.Library(db.read()).books and len(old.read()) == 1
    for store in [old, db, other]:
        store.db.close()
print("Vocabulary files, grading, storage, SDK OK")
