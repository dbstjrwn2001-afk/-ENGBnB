"""Session-specific transport. No provider failover or global learner cache."""

from contextvars import ContextVar
from datetime import datetime, UTC
import os, re
import httpx

current = ContextVar("learning_request", default=None)
CF_MODEL = "@cf/qwen/qwen3.8-27b"


def cloud():
    return os.getenv("ENGBNB_ENV") == "cloud"


def provider():
    return os.getenv("AI_PROVIDER", "").lower().strip() or (
        "cloudflare" if cloud() else "local"
    )


def bind(client, status):
    current.set((client, status))


def ready():
    if provider() == "cloudflare":
        return bool(
            re.fullmatch("[a-fA-F0-9]{32}", os.getenv("CLOUDFLARE_ACCOUNT_ID", ""))
            and os.getenv("CLOUDFLARE_API_TOKEN")
            and os.getenv("CLOUDFLARE_FREE_CONFIRMED") == "true"
        )
    return provider() == "openai" and bool(os.getenv("OPENAI_API_KEY"))


def name():
    if provider() == "cloudflare":
        return "Cloudflare · " + CF_MODEL
    if provider() == "openai":
        return "OpenAI · " + (os.getenv("OPENAI_MODEL") or "gpt-4.1-mini")
    return (
        "로컬 AI · Qwen3" if provider() == "local" and not cloud() else "AI 사용 안 함"
    )


def today():
    return datetime.now(UTC).date().isoformat()


def count(client):
    rows = client.table("eng_usage").select("calls").eq("day", today()).execute().data
    return rows[0]["calls"] if rows else 0


def transport(client, status, network=None):
    def reserve(request):
        if status.get("date") != today():
            status.clear()
            status["date"] = today()
        if status.get("exhausted"):
            raise RuntimeError("AI daily limit")
        if client is None and cloud():
            raise RuntimeError("Authentication required")
        try:
            n = (
                client.rpc("eng_reserve_call", {}).execute().data
                if client is not None
                else status.get("calls", 0) + 1
            )
        except Exception:
            status["error"] = "AI 사용량 저장 실패 · 호출 중단"
            raise
        if type(n) != int or not 1 <= n <= 50:
            status.update(
                exhausted=True,
                error="오늘의 AI 요청 50회를 모두 사용했어요. UTC 자정에 초기화됩니다.",
            )
            raise RuntimeError("AI daily limit")
        status["calls"] = n
        status["error"] = "AI 응답을 받지 못했어요. 연결을 확인하세요."

    def record(response):
        if response.is_success:
            status["http"] = True
            if provider() == "cloudflare":
                try:
                    response.read()
                    usage = response.json().get("usage", {})
                    for k in ("prompt_tokens", "completion_tokens"):
                        status[k] = status.get(k, 0) + int(usage.get(k, 0))
                except (ValueError, TypeError, AttributeError):
                    pass
            status.pop("error", None)
        elif response.status_code in (429, 402):
            status["error"] = (
                "AI 무료 한도 또는 요청 속도 제한에 도달했어요. 사용량을 확인하세요."
            )
        else:
            status["error"] = "AI 호출 실패 · HTTP " + str(response.status_code)

    return httpx.Client(
        transport=network,
        trust_env=False,
        follow_redirects=False,
        event_hooks={"request": [reserve], "response": [record]},
    )


def model():
    from langchain_openai import ChatOpenAI

    if not ready() or (cloud() and current.get() is None):
        raise RuntimeError("AI disabled")
    client, status = current.get() or (None, {})
    cf = provider() == "cloudflare"
    base = (
        "https://api.cloudflare.com/client/v4/accounts/"
        + os.getenv("CLOUDFLARE_ACCOUNT_ID", "")
        + "/ai/v1"
        if cf
        else "https://api.openai.com/v1"
    )
    return ChatOpenAI(
        model=CF_MODEL if cf else os.getenv("OPENAI_MODEL") or "gpt-4.1-mini",
        api_key=os.environ["CLOUDFLARE_API_TOKEN" if cf else "OPENAI_API_KEY"],
        base_url=base,
        timeout=90,
        max_retries=0,
        http_client=transport(client, status),
        use_responses_api=False,
    )


def diagnostics():
    import streamlit as st
    import vocab_ocr, shadowing

    client, status = current.get() or (None, {})
    st.write("Supabase · 로그인 및 학습 기록 읽기 성공" if client else "SQLite · 로컬")
    st.write(name(), "설정됨" if ready() else "외부 API 미설정")
    st.caption(
        "현재 세션 API 응답 성공" if status.get("http") else "외부 모델 응답 미확인"
    )
    if status.get("prompt_tokens"):
        st.caption(
            f"현재 세션 입력 {status['prompt_tokens']} · 출력 {status['completion_tokens']} 토큰 (API 보고분)"
        )
    if client:
        try:
            st.write(
                f"오늘 AI 요청 {count(client)} / 50 · UTC · 계정 전체 Neurons는 Cloudflare에서 확인"
            )
        except Exception:
            st.warning("AI 사용량 조회 실패 · DB 설정 확인")
    st.write(
        "LangSmith ·",
        "설정됨 · 원격 기록 확인 필요"
        if os.getenv("LANGSMITH_API_KEY") and os.getenv("LANGSMITH_TRACING") == "true"
        else "미설정",
    )
    st.write(
        "Whisper ·",
        "모델 로드됨"
        if shadowing.recognizer.cache_info().currsize
        else "실행 전"
        if shadowing.available()
        else "녹음 전용",
    )
    if st.button("한영 OCR 설치 확인"):
        try:
            with vocab_ocr.engine():
                st.success("한영 엔진 준비됨")
        except Exception:
            st.warning("한영 엔진 확인 실패")
    st.caption(status.get("error", "최근 API 오류 없음"))
