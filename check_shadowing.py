import io, os, wave
from pathlib import Path
from shadowing import compare
from streamlit.testing.v1 import AppTest
from storage import Store

for k in ("SUPABASE_URL", "SUPABASE_ANON_KEY", "OPENAI_API_KEY"):
    os.environ[k] = ""
assert compare("I can't go.", "i cannot go")["passed"]
assert compare("I want to go home", "I want go home")["score"] == 80
assert compare("I like books", "I like tea")["changed"] == [("books", "tea")]
assert not compare("I like books", "books like I")["passed"]
assert not compare("I like books", "I like books books books")["passed"]
at = AppTest.from_file("app.py", default_timeout=40).run()
at.sidebar.button[7].click().run()
db = Store(at.session_state.owner)


def attempts():
    return [e for e in db.read() if e["kind"] == "따라 읽기"]


def upload(data):
    at.get("audio_input")[0].upload("record.wav", data).run()
    assert not at.exception and not at.error, (at.exception, at.error)


buf = io.BytesIO()
with wave.open(buf, "wb") as f:
    f.setparams((1, 2, 16000, 0, "NONE", "NONE"))
    f.writeframes(bytes(32000))
upload(buf.getvalue())
assert at.warning and not attempts()
data = Path(".local-llm")
if (data / "test3.wav").exists():
    upload((data / "test3.wav").read_bytes())
    assert attempts()[0]["passed"] and attempts()[0]["score"] == 100
    at.run()
    assert len(attempts()) == 1
    upload((data / "test1.wav").read_bytes())
    assert len(attempts()) == 2 and not attempts()[1]["passed"]
    assert not any("heard" in e for e in attempts())
    print("Live audio match, mismatch and rerun OK")
print("Silence and alignment OK")
