import io, os
from PIL import Image, ImageDraw, ImageFont
import vocab_files as vf
from vocab import VocabularyStore

im = Image.new("RGB", (1100, 350), "white")
font = ImageFont.truetype(os.getenv("OCR_TEST_FONT", "C:/Windows/Fonts/malgun.ttf"), 64)
ImageDraw.Draw(im).text((55, 72), "apple     사과", font=font, fill="black")
buf = io.BytesIO()
im.save(buf, "PDF", quality=98)
text, notes = vf.pdf_text(buf.getvalue(), True)
rows, _ = vf.parse(text)
print(text, notes, rows)
assert (
    rows
    and rows[0]["en"].lower() == "apple"
    and rows[0]["ko"].replace(" ", "") == "사과"
)
db = VocabularyStore("test", path=":memory:")
db.add("book", book="ocr", name="scan", category="test", words=rows)
assert db.read()[0]["words"] == rows
print("PASS local image PDF to vocabulary")
