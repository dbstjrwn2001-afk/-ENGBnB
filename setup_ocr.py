"""Install Korean and English OCR language files in the local project."""

from pathlib import Path
import httpx
import hashlib


def install():
    folder = Path(__file__).resolve().parent / ".local-llm" / "tessdata"
    folder.mkdir(parents=True, exist_ok=True)
    with httpx.Client(follow_redirects=True, timeout=90) as client:
        for lang in ["kor", "eng"]:
            name = lang + ".traineddata"
            url = (
                "https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/main/"
                + name
            )
            response = client.get(url)
            response.raise_for_status()
            raw = response.content
            if len(raw) < 500000:
                raise ValueError("Incomplete language data")
            print(lang, len(raw), hashlib.sha256(raw).hexdigest())
            (folder / name).write_bytes(raw)


if __name__ == "__main__":
    install()
