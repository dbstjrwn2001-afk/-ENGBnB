"""Session-local image recognition for English / Korean vocabulary pages."""

import os
import re
from pathlib import Path
from contextlib import contextmanager
import numpy as np
from PIL import Image, ImageOps

DATA = Path(__file__).resolve().parent / ".local-llm" / "tessdata"


@contextmanager
def engine():
    if all((DATA / f"{lang}.traineddata").is_file() for lang in ("eng", "kor")):
        import tesserocr

        with tesserocr.PyTessBaseAPI(
            path=os.path.relpath(DATA) + os.sep, lang="kor+eng", psm=7
        ) as api:
            yield api
    else:
        import pytesseract

        if not {"eng", "kor"} <= set(pytesseract.get_languages()):
            raise RuntimeError("missing language packs")
        yield None


def scan(im, api):
    if api is None:
        import pytesseract

        return pytesseract.image_to_string(im, lang="kor+eng", timeout=25), []
    a = np.asarray(im.convert("L"))
    y = np.where((a < 150).sum(1) > 2)[0]
    result = []
    issues = []
    spans = np.split(y, np.where(np.diff(y) > 3)[0] + 1)
    if len(spans) > 150:
        raise ValueError("too many rows")
    for idx in spans:
        if len(idx) < 6:
            continue
        b = a[idx[0] : idx[-1] + 1, :]
        h, w = b.shape
        if h > w * 0.4:
            continue
        box = (b < 150).sum(1).max() > w * 0.55
        if box:
            if h < 20:
                continue
            y0 = int(h * 0.12)
            b = b[y0:-y0, :].copy()
            b[:, (b < 150).sum(0) > len(b) * 0.95] = 255
        crop = Image.fromarray(b)
        bounds = crop.point(lambda value: 255 if value < 160 else 0).getbbox()
        if not bounds:
            continue
        crop = ImageOps.expand(crop.crop(bounds), 9, 255)
        if crop.height < 60:
            crop = crop.resize((crop.width * 2, crop.height * 2))
        api.SetImage(crop)
        text = api.GetUTF8Text().strip()
        if not text or re.match(r"^Part\s*\d+\.?\s*Unit\s*\d", text, re.I):
            continue
        if box and re.search("[A-Za-z]", text) and re.search("[가-힣]", text):
            api.SetImage(crop.resize((crop.width // 2, crop.height // 2)))
            alt = api.GetUTF8Text().strip()
            if re.fullmatch("[가-힣 /·&]+", alt):
                text = alt
        if not box and (
            not re.match(r"[A-Za-z(]", text) or not re.search("[가-힣]", text)
        ):
            for scale in (1.25, 0.75, 0.5):
                api.SetImage(
                    crop.resize((int(crop.width * scale), int(crop.height * scale)))
                )
                alt = api.GetUTF8Text().strip()
                if re.match(r"^[A-Za-z(][A-Za-z'() /-]* [가-힣]", alt):
                    text = alt
                    issues.append("재인식 · " + text)
                    break
        if box and re.search("[가-힣]", text):
            result.append("[" + text + "]")
        else:
            result.append(text)
        if api.MeanTextConf() < 80 or re.search(
            r"[가-힣].*[A-Za-z]|[A-Za-z] [A-Z]{2,} [가-힣]|[a-z]\d\d|[가-힣] [+=]", text
        ):
            issues.append("인식 확인 · " + text)
    if not result and len(spans) <= 2:
        api.SetPageSegMode(3)
        try:
            api.SetImage(im)
            result = api.GetUTF8Text().strip().splitlines()
        finally:
            api.SetPageSegMode(7)
    return "\n".join(result), issues


def page_image(data, page, i):
    # Prefer embedded full-page scans over resampling small print.
    if len(page.images) == 1:
        im = page.images[0].image
        if (
            im.width * im.height <= 12000000
            and abs(
                im.width / im.height - float(page.mediabox.width / page.mediabox.height)
            )
            < 0.02
        ):
            return im.copy()
    import pypdfium2 as pdfium

    with pdfium.PdfDocument(data) as doc:
        pg = doc[i]
        return pg.render(scale=min(2.5, 2600 / max(pg.get_size()))).to_pil().copy()
