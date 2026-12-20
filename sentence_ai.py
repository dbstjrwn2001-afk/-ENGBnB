"""Real sentence correction and optional structure analysis."""

import re
from functools import lru_cache
from pydantic import BaseModel, Field
import learning_ai as llm


class Correction(BaseModel):
    corrected: str = Field(min_length=1)
    translation: str = Field(min_length=1)
    reason: str = Field(min_length=1)
    suggestion: str


def correct(text, level):
    result = llm.ask(
        Correction,
        """Correct only grammatical errors, spelling and punctuation in the learner's English sentence. Preserve intended meaning, tense, names, vocabulary and voice. If already grammatical copy verbatim. corrected must be the complete English sentence, with no commentary. translation: natural Korean translation of corrected English. reason: 한국어로 원문의 실제 오류와 고친 부분을 짧고 정확히 설명하세요. 오류가 없으면 '문법적으로 자연스러워요.'라고 하세요. suggestion: optional stylistic improvement only; empty string if unnecessary. Do not invent errors or answer the sentence.""",
        dict(level=level, sentence=text),
        0.1,
    )
    if not re.search("[a-zA-Z]", result["corrected"]) or not re.search(
        "[가-힣]", result["translation"]
    ):
        raise ValueError("invalid correction")
    result["original"] = text
    if result["corrected"].strip() == text.strip():
        result["reason"] = "문법적으로 자연스러워요."
    return result


@lru_cache(maxsize=1)
def parser():
    import en_core_web_sm

    return en_core_web_sm.load(disable=["ner"])


POS = {
    "ADJ": "형용사",
    "ADP": "전치사",
    "ADV": "부사",
    "AUX": "조동사",
    "CCONJ": "접속사",
    "DET": "한정사",
    "INTJ": "감탄사",
    "NOUN": "명사",
    "NUM": "수사",
    "PART": "불변화사",
    "PRON": "대명사",
    "PROPN": "고유명사",
    "SCONJ": "접속사",
    "VERB": "동사",
}


def tense(root):
    aux = sorted(
        [t for t in root.children if t.dep_ in ("aux", "auxpass")], key=lambda t: t.i
    )
    finite = (aux + [root])[0]
    if finite.lower_ in ("will", "shall", "'ll"):
        label = "미래"
    elif finite.tag_ == "MD":
        label = "조동사 구문"
    elif finite.tag_ == "VBD":
        label = "과거"
    elif finite.tag_ in ("VBP", "VBZ"):
        label = "현재"
    else:
        label = "기본형"
    if any(t.lemma_ == "have" for t in aux):
        label += "완료"
    if any(t.tag_ == "VBG" for t in aux + [root]) and any(
        t.lemma_ == "be" for t in aux
    ):
        label += "진행"
    if any(t.dep_ == "auxpass" for t in aux):
        label += " · 수동태"
    return label


def structure(sentence):
    root = sentence.root
    roles = {root.i: "V"}
    for t in root.children:
        if t.dep_ in ("nsubj", "nsubjpass", "csubj", "expl"):
            role = "S"
        elif t.dep_ in ("aux", "auxpass", "prt"):
            role = "V"
        elif t.dep_ in ("dobj", "obj", "iobj", "dative") and t.pos_ != "ADP":
            role = "O"
        elif t.dep_ in ("attr", "acomp", "oprd"):
            role = "C"
        elif t.dep_ in ("ccomp", "xcomp"):
            subjects = [x for x in t.children if x.dep_ == "nsubj"]
            if subjects and (
                t.pos_ in ("ADJ", "NOUN")
                or root.lemma_ in ("make", "let", "see", "hear", "watch", "want", "ask")
            ):
                roles[subjects[0].i] = "O"
                role = "C"
            elif any(x.dep_ == "dobj" for x in root.children):
                role = "C"
            else:
                role = "O"
        else:
            role = "M"
        roles[t.i] = role
    count = list(roles.values()).count("O")
    comp = "C" in roles.values()
    form = (
        "5형식 SVOC"
        if count and comp
        else "4형식 SVOO"
        if count >= 2
        else "3형식 SVO"
        if count
        else "2형식 SVC"
        if comp
        else "1형식 SV"
    )
    if root.pos_ not in ("VERB", "AUX"):
        form = "형식 판단 보류"
    words = []
    for t in sentence:
        if t.is_space or t.is_punct:
            continue
        role = next((roles[x.i] for x in [t, *t.ancestors] if x.i in roles), "M")
        pos = POS.get(t.pos_, "기타")
        if t.tag_ == "PRP$":
            pos = "소유한정사"
        elif t.lemma_ == "be":
            pos = "be동사"
        elif t.lower_ in ("an", "a", "the") and t.pos_ == "DET":
            pos = "관사"
        elif t.tag_ == "TO":
            pos = "부정사 표지"
        words.append(dict(word=t.text, pos=pos, role=role))
    return dict(words=words, form=form, tense=tense(root), sentence=sentence.text)


def structures(text):
    return [structure(s) for s in parser()(text).sents if any(t.is_alpha for t in s)]


def render(level, show_words):
    import streamlit as st

    s = st.session_state
    st.caption("직접 쓴 영어 문장을 입력하세요. 원래 뜻을 살려 문법과 철자를 교정해요.")
    text = st.text_area(
        "내가 쓴 영어",
        value=s.get("last_english", ""),
        placeholder="영어로 한 문장을 작성해 보세요.",
        max_chars=500,
        height=108,
    ).strip()
    if st.button("교정하고 분석하기", type="primary", width="stretch"):
        if not re.search("[A-Za-z]", text):
            st.warning("영어 문장을 입력해 주세요.")
            return
        s.last_english = text
        s.pop("english_feedback", None)
        try:
            with st.spinner("AI가 문법과 철자를 확인하고 있어요."):
                s.english_feedback = correct(text, level)
        except Exception:
            st.error(
                "교정 결과를 받지 못했어요. AI 연결 상태를 확인하거나 짧은 문장으로 다시 시도하세요."
            )
            return
    result = s.get("english_feedback")
    if not result or result["original"] != text:
        return
    with st.container(border=True):
        st.caption("내 문장")
        st.text(text)
        changed = result["corrected"].strip() != text
        st.caption("교정 문장" if changed else "문법상 수정할 부분이 없어요")
        st.text(result["corrected"])
        st.write(result["translation"])
        st.info(result["reason"])
        if result["suggestion"].strip():
            st.write("선택 개선 · " + result["suggestion"])
    st.subheader("교정문 구조")
    st.caption(
        "색은 주절 기준 문장 성분, 아래 표시는 각 단어의 품사예요. 복잡한 문장은 분석이 부정확할 수 있어요."
    )
    try:
        rows = structures(result["corrected"])
    except Exception:
        st.warning("교정은 완료했지만 영어 구조 분석기를 불러오지 못했어요.")
        return
    for row in rows:
        if len(rows) > 1:
            st.text(row["sentence"])
        show_words(row)
        st.write(row["form"], " · ", row["tense"])
