"""Two fresh Python processes and synthetic data only."""

from tempfile import TemporaryDirectory
import sys, subprocess
from storage import Store
from memory3 import vocabulary, library
import vocab

if __name__ == "__main__":
    if len(sys.argv) == 1:
        with TemporaryDirectory() as folder:
            for phase in ("write", "read"):
                subprocess.run(
                    [sys.executable, __file__, folder + "/demo.db", phase], check=True
                )
        print("PASS restart, isolation, refusal, writing and vocabulary")
    else:
        db = Store("A", path=sys.argv[1])
        if sys.argv[2] == "write":
            db.add(
                "영작 분석",
                original="I go yesterday.",
                corrected="I went yesterday.",
                errors=["과거"],
            )
            db.add("개인 코치", key="card", action="practice", topic="과거")
            db.add("추천 거절", ref="card", topic="과거")
            word = dict(id="x", en="apple", ko="사과")
            v = vocabulary(db)
            book = v.add("book", book="b", name="demo", words=[word], category="demo")
            test = vocab.exam(book, [word], "영한 주관식", "즉시", False)
            item = test["items"][0]
            item["response"] = "배"
            vocab.mark(item, test)
            v.add("test", key=test.pop("id"), **test)
        else:
            assert db.read()[0]["corrected"] == "I went yesterday."
            assert (
                db.read()[-1]["kind"] == "추천 거절"
                and db.read()[-1]["ref"] == db.read()[1]["id"]
            )
            lib = library(db)
            assert lib.books and lib.tests and lib.wrong
            b = Store("B", path=sys.argv[1])
            assert not b.read() and not library(b).books
