import csv, io, re, zipfile
from collections import Counter
from vocab import uid, norm

FIELDS = {
    "en": "영단어",
    "ko": "한국어 뜻",
    "group": "그룹",
    "en_alt": "허용 영어",
    "ko_alt": "허용 한국어",
}


def row(en="", ko="", group="", **extra):
    return (
        dict(
            id=uid(),
            en=en.strip(),
            ko=ko.strip(),
            group=group.strip(),
            en_alt="",
            ko_alt="",
        )
        | extra
    )


def clean(records):
    words = []
    for r in records:
        w = {k: str(r.get(k) or "").strip() for k in FIELDS}
        if not any(w.values()):
            continue
        if not w["en"] or not w["ko"]:
            raise ValueError(
                "영단어와 한국어 뜻이 모두 필요해요. 빈 행은 삭제해 주세요."
            )
        words.append(dict(w, id=r.get("id") or uid()))
    if not words:
        raise ValueError("단어를 한 개 이상 입력하세요.")
    return words


def duplicates(words):
    return [
        w
        for w, n in Counter(norm(x.get("en") or "") for x in words).items()
        if n > 1 and w
    ]


def export(words):
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(FIELDS.values())
    for w in words:
        writer.writerow(
            [
                ("'" + v if v.lstrip().startswith(("=", "+", "-", "@")) else v)
                for v in (w.get(k, "") for k in FIELDS)
            ]
        )
    return buf.getvalue().encode("utf-8-sig")


def decode(data):
    for enc in ["utf-8-sig", "cp949", "utf-16"]:
        try:
            text = data.decode(enc)
            if "\x00" not in text:
                return text
        except UnicodeError:
            pass
    raise ValueError("문자 인코딩을 인식하지 못했어요. UTF-8로 저장해 주세요.")


def tables(data, ext):
    if ext == "csv":
        text = decode(data)
        try:
            sep = csv.Sniffer().sniff(text[:5000], delimiters=",;\t|").delimiter
        except csv.Error:
            sep = ","
        return {"CSV": list(csv.reader(io.StringIO(text), delimiter=sep))}
    from openpyxl import load_workbook

    with zipfile.ZipFile(io.BytesIO(data)) as z:
        if sum(f.file_size for f in z.infolist()) > 50000000:
            raise ValueError("압축 해제 후 50MB 이하만 지원해요.")
    wb = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    out = {}
    try:
        for ws in wb:
            if (ws.max_row or 0) * (ws.max_column or 0) > 500000:
                raise ValueError("시트 크기를 줄여 주세요.")
            out[ws.title] = [
                [str(x).strip() if x is not None else "" for x in line]
                for line in ws.values
            ]
    finally:
        wb.close()
    return out


def group_line(line):
    return re.fullmatch(
        r"(?:day|unit|chapter|lesson|group|part)\s*(?:\d+|[a-z])(?:\s*[:·-]\s*.+)?|(?:단원|그룹|파트)\s*[\w-]+|(?:제\s*)?\d+\s*(?:일차|단원|과|강)|\[.+\]",
        line,
        re.I,
    )


def from_columns(rows, eng, kor, group=None, default="", aliases=None):
    words = []
    miss = []
    for line in rows:

        def get(i):
            return line[i].strip() if i is not None and i < len(line) else ""

        values = [s.strip() for s in line if s.strip()]
        if not values:
            continue
        if len(values) == 1 and group_line(values[0]):
            default = values[0]
            continue
        if get(group):
            default = get(group)
        if not get(eng) or not get(kor):
            miss.append(" | ".join(values))
            continue
        words.append(
            row(
                get(eng),
                get(kor),
                default,
                **{k: get(i) for k, i in (aliases or {}).items()},
            )
        )
    return words, miss


def parse(text, group=""):
    words = []
    miss = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if group_line(line):
            group = line.strip("[]")
            continue
        line = re.sub(r"^\d+[.)]?\s+", "", line)
        m = re.match(r"^((?:day|unit|chapter|lesson)\s*\d+)[,|\t ]+(.+)$", line, re.I)
        if m:
            group, line = m.groups()
        parts = re.split(
            r"\s*(?:\t+|,|:|=|\||;|\s+[-–—]\s+)\s*|\s+(?=[가-힣])|(?<=[a-zA-Z])(?=[가-힣])",
            line,
            maxsplit=1,
        )
        bilingual = re.split(r"\s+(?=\(?[가-힣]|\d+\+\d+ )", line, maxsplit=1)
        if (
            len(bilingual) == 2
            and not re.search("[가-힣]", bilingual[0])
            and not bilingual[0].endswith((",", ":", ";", "|", "-", "="))
        ):
            parts = bilingual
        if (
            len(parts) != 2
            or not re.search("[a-zA-Z]", parts[0])
            or not re.search("[가-힣]", parts[1])
        ):
            miss.append(raw)
            continue
        words.append(row(*parts, group))
    return words, miss


def pdf_text(data, ocr=False, progress=None):
    from pypdf import PdfReader
    from contextlib import ExitStack

    reader = PdfReader(io.BytesIO(data))
    if len(reader.pages) > 100:
        raise ValueError("PDF는 100쪽씩 나눠 주세요.")
    lines = []
    miss = []
    with ExitStack() as stack:
        ready = False
        for i, page in enumerate(reader.pages):
            if progress:
                progress(i + 1, len(reader.pages))
            text = page.extract_text() or ""
            if not re.search("[가-힣]", text) and ocr:
                import vocab_ocr

                if not ready:
                    try:
                        api = stack.enter_context(vocab_ocr.engine())
                    except Exception:
                        miss.append(
                            "OCR 엔진 또는 한·영 언어 데이터가 없어요. 설치를 확인해 주세요."
                        )
                        ocr = False
                    ready = True
                if ocr:
                    try:
                        text, checks = vocab_ocr.scan(
                            vocab_ocr.page_image(data, page, i), api
                        )
                        miss.extend(f"{i + 1}쪽 · {note}" for note in checks)
                    except Exception:
                        miss.append(
                            f"{i + 1}쪽 OCR 처리 실패 · 해당 페이지를 확인하세요."
                        )
                        continue
            if not re.search("[가-힣]", text):
                miss.append(
                    f"{i + 1}쪽 · 한글 단어 행 없음"
                    + ("" if ocr else " · 이미지 PDF라면 OCR을 켜세요.")
                )
            lines.append(text)
    return "\n".join(lines), miss
