"""Compare a recording with a transcript without sending audio to an external API."""

import hashlib
import io
import re
import wave
from pathlib import Path
from functools import lru_cache
from threading import Lock

import numpy as np
import streamlit as st

MODEL = Path(__file__).resolve().parent / ".local-llm" / "speech"
THRESHOLD = 80
LOCK = Lock()


def tokens(text):
    words = re.findall(r"[a-z0-9]+(?:'[a-z]+)?", text.lower().replace("’", "'"))
    aliases = {
        "can't": "can not",
        "cannot": "can not",
        "won't": "will not",
        "i'm": "i am",
        "let's": "let us",
        "it's": "it is",
        "he's": "he is",
        "she's": "she is",
        "that's": "that is",
    }
    result = []
    for w in words:
        w = aliases.get(w, w)
        for suffix, expanded in [
            ("n't", " not"),
            ("'re", " are"),
            ("'ve", " have"),
            ("'ll", " will"),
        ]:
            if w.endswith(suffix):
                w = w[: -len(suffix)] + expanded
        result.extend(w.split())
    return result


def compare(expected, heard):
    a, b = tokens(expected), tokens(heard)
    if not a or not b:
        raise ValueError("인식된 영어가 없어요. 다시 녹음해 주세요.")
    if max(len(a), len(b)) > 800:
        raise ValueError("긴 글은 문장별로 나눠 연습하세요.")
    # Levenshtein alignment counts substitutions, omissions and insertions.
    dist = [list(range(len(b) + 1))]
    for i, x in enumerate(a, 1):
        r = [i]
        for j, y in enumerate(b, 1):
            r.append(min(dist[-1][j] + 1, r[-1] + 1, dist[-1][j - 1] + (x != y)))
        dist.append(r)
    i, j = len(a), len(b)
    missing = []
    changed = []
    extra = []
    while i or j:
        if i and j and a[i - 1] == b[j - 1]:
            i -= 1
            j -= 1
        elif i and j and dist[i][j] == dist[i - 1][j - 1] + 1:
            changed.append((a[i - 1], b[j - 1]))
            i -= 1
            j -= 1
        elif i and dist[i][j] == dist[i - 1][j] + 1:
            missing.append(a[i - 1])
            i -= 1
        else:
            extra.append(b[j - 1])
            j -= 1
    score = max(0, 100 * (len(a) - dist[-1][-1]) // len(a))
    return dict(
        score=score,
        passed=score >= THRESHOLD,
        missing=missing[::-1],
        changed=changed[::-1],
        extra=extra[::-1],
        heard=heard,
    )


import os
import cloud_runtime as rt


def available():
    return (
        os.getenv("WHISPER_MODEL") == "tiny.en"
        if rt.cloud()
        else (MODEL / "model.bin").exists()
    )


@lru_cache(maxsize=1)
def recognizer():
    from faster_whisper import WhisperModel

    return WhisperModel(
        "tiny.en" if rt.cloud() else str(MODEL),
        device="cpu",
        compute_type="int8",
        cpu_threads=2 if rt.cloud() else 4,
        local_files_only=not rt.cloud(),
    )


def recognize(raw):
    with wave.open(io.BytesIO(raw), "rb") as wav:
        if (wav.getframerate(), wav.getsampwidth(), wav.getnchannels()) != (
            16000,
            2,
            1,
        ):
            raise ValueError(
                "녹음 형식을 확인할 수 없어요. 다른 브라우저에서 시도해 주세요."
            )
        if wav.getnframes() > 16000 * 180:
            raise ValueError("한 번에 3분 이내로 녹음해 주세요.")
        audio = (
            np.frombuffer(wav.readframes(wav.getnframes()), dtype="<i2").astype(
                "float32"
            )
            / 32768
        )
    if len(audio) < 4000 or np.sqrt(np.mean(audio**2)) < 0.001:
        raise ValueError(
            "소리가 너무 작거나 짧아요. 마이크를 확인하고 다시 읽어 주세요."
        )
    with LOCK:
        segments, _ = recognizer().transcribe(
            audio,
            language="en",
            beam_size=3,
            temperature=0,
            condition_on_previous_text=False,
            vad_filter=True,
            vad_parameters=dict(min_silence_duration_ms=550),
        )
        heard = " ".join(
            x.text.strip()
            for x in segments
            if x.no_speech_prob < 0.65 and x.avg_logprob > -1.2
        ).strip()
    if not tokens(heard):
        raise ValueError("영어 음성이 선명하게 들리지 않았어요. 다시 녹음해 주세요.")
    return heard


def render(target, track, title, part, events, save, show):
    state = st.session_state
    ref = hashlib.sha256(f"{track}:{part}:{target}".encode()).hexdigest()
    can_check = available()
    enabled = can_check and st.toggle("따라 읽기 자동 확인", True)
    if enabled:
        st.caption(
            "녹음을 멈추면 서버에서 영어를 인식해요. 단어 일치율 80% 이상이면 통과합니다. 발음 점수는 아니에요."
        )
        st.caption(
            "듣기를 멈춘 뒤 선택한 범위를 읽어 주세요. 녹음과 인식 문장은 학습 기록에 저장하지 않아요."
        )
    elif not can_check:
        st.caption(
            "녹음과 다시 듣기를 사용할 수 있어요. 현재 자동 확인용 모델이 설정되지 않았어요."
        )
    audio = st.audio_input("따라 말하기", sample_rate=16000, key="mic" + ref)
    if audio:
        st.audio(audio)
    attempts = [e for e in events if e["kind"] == "따라 읽기" and e.get("ref") == ref]
    if enabled and audio:
        raw = audio.getvalue()
        key = hashlib.sha256((ref + audio.file_id).encode() + raw).hexdigest()
        if state.get("speech_last", {}).get("key") != key:
            with st.spinner("녹음한 문장과 원문을 비교하고 있어요."):
                try:
                    result = compare(target, recognize(raw))
                except ValueError as ex:
                    st.warning(str(ex))
                    return
                except Exception:
                    st.error("음성을 처리하지 못했어요. 녹음은 다시 들을 수 있습니다.")
                    return
            event = save(
                "따라 읽기",
                key="speech-" + key,
                ref=ref,
                track=track,
                title=title,
                part=part,
                target=target,
                score=result["score"],
                passed=result["passed"],
            )
            if event:
                attempts.append(event)
            state.speech_last = dict(key=key, result=result)
        r = state.speech_last["result"]
        with st.container(border=True):
            if r["passed"]:
                st.success(f"통과!  ·  단어 일치율 {r['score']}%")
            else:
                st.warning(f"한 번 더 읽어 봐요  ·  단어 일치율 {r['score']}%")
            st.progress(r["score"] / 100)
            st.caption("인식한 문장")
            st.text(r["heard"])
            if not show and st.checkbox("원문과 비교", key="reveal" + key):
                st.text(target)
                show = True
            if show:
                if r["missing"]:
                    st.write("빠진 단어 · " + ", ".join(r["missing"]))
                for expected, heard in r["changed"]:
                    st.write(f"다르게 들린 단어 · {heard} → {expected}")
                if r["extra"]:
                    st.write("추가로 들린 단어 · " + ", ".join(r["extra"]))
            st.caption("다시 도전하려면 녹음기에서 기존 녹음을 지우고 읽어 주세요.")
    if attempts:
        st.caption(
            f"이 범위 · {len(attempts)}회 도전 · 최고 {max(e['score'] for e in attempts)}% · 통과 {sum(e['passed'] for e in attempts)}회"
        )
    if st.button("연습 완료 기록", type="primary", width="stretch"):
        save(
            "듣기",
            title=title,
            track=track,
            part=part,
            target=target,
            recorded=bool(audio),
        )
        st.success("연습 이력을 저장했어요. 녹음은 세션에서만 재생됩니다.")
