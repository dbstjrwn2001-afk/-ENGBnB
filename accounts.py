import os
import re
import streamlit as st
from storage import Store
import cloud_runtime as rt


def permitted(email):
    allow = {
        x.strip().casefold()
        for x in os.getenv("ENGBNB_ALLOWED_EMAILS", "").split(",")
        if x.strip()
    }
    return bool(email and (email.casefold() in allow or (not allow and not rt.cloud())))


def logout():
    try:
        st.session_state.client.auth.sign_out({"scope": "local"})
    except Exception:
        st.session_state.clear()
        st.warning(
            "기기에서 로그아웃했지만 서버에서 세션 만료 여부를 확인하지 못했어요."
        )
        st.stop()
    st.session_state.clear()
    st.rerun()


def public_key(key):
    if not key:
        return False
    if key.startswith("sb_publishable_"):
        return True
    import json, base64

    try:
        payload = key.split(".")[1]
        return json.loads(base64.urlsafe_b64decode(payload + "==="))["role"] == "anon"
    except (ValueError, IndexError, TypeError, KeyError):
        return False


def connect(url, key):
    from supabase import create_client

    s = st.session_state
    if rt.cloud() and (
        not re.fullmatch(r"https://[a-z0-9-]+\.supabase\.co", url or "")
        or not os.getenv("ENGBNB_ALLOWED_EMAILS", "").strip()
    ):
        st.error(
            "팀 전용 서비스 설정이 필요합니다. Supabase 주소와 허용 이메일을 확인해 주세요."
        )
        st.stop()
    if not url or not public_key(key):
        st.error("Supabase 주소와 공개용 키가 필요합니다. 학습 기록 저장을 중단했어요.")
        st.stop()
    if "client" not in s:
        st.title("ENGBnB")
        st.caption("내가 쓴 영어가 나의 교재가 됩니다 · 팀 전용")
        action = st.radio(
            "계정", ["로그인", "회원가입", "비밀번호 재설정"], horizontal=True
        )
        with st.form("auth_" + action, clear_on_submit=True):
            email = st.text_input("이메일").strip().casefold()
            if action == "비밀번호 재설정":
                send = st.form_submit_button("인증번호 받기")
                token = st.text_input("이메일 인증번호")
            else:
                send = False
            password = st.text_input(
                "새 비밀번호" if action == "비밀번호 재설정" else "비밀번호",
                type="password",
            )
            submit = st.form_submit_button(action, type="primary")
        if send or submit:
            if not permitted(email):
                st.error("등록된 팀 이메일을 사용해 주세요.")
                st.stop()
            try:
                client = create_client(url, key)
                auth = client.auth
                creds = {"email": email, "password": password}
                if send:
                    auth.reset_password_for_email(email)
                    st.info(
                        "가입한 주소에서 인증번호를 확인하고 이메일과 함께 입력하세요."
                    )
                elif action == "회원가입":
                    auth.sign_up(creds)
                    st.success("이메일 인증 링크를 확인한 후 로그인해 주세요.")
                elif action == "비밀번호 재설정":
                    auth.verify_otp(
                        {"email": email, "token": token.strip(), "type": "recovery"}
                    )
                    auth.update_user({"password": password})
                    auth.sign_out()
                    st.success("비밀번호를 변경했어요. 다시 로그인하세요.")
                else:
                    result = auth.sign_in_with_password(creds)
                    if not result.session or not result.user.email_confirmed_at:
                        raise ValueError()
                    s.client = client
                    s.account_id = result.user.id
                    st.rerun()
            except Exception:
                st.error(
                    "처리하지 못했어요. 이메일 인증, 비밀번호, 인증번호 또는 잠시 후 다시 시도할 수 있는지 확인하세요."
                )
        st.stop()
    try:
        user = s.client.auth.get_user().user
        if (
            user.id != s.account_id
            or not user.email_confirmed_at
            or not permitted(user.email)
        ):
            raise ValueError()
    except Exception:
        s.clear()
        st.error("로그인 상태를 확인하지 못했어요. 연결을 확인하고 다시 로그인하세요.")
        st.button("로그인으로 돌아가기")
        st.stop()
    s.account = user
    return Store(user.id, s.client)


def account_info(url, key):
    from supabase import create_client

    user = st.session_state.account
    st.caption(
        f"{user.email} · 가입 {str(user.created_at)[:10]} · 최근 로그인 {str(user.last_sign_in_at)[:16]} UTC"
    )
    with st.expander("회원 탈퇴"):
        st.warning("탈퇴하면 이 계정의 모든 학습 기록과 단어장이 영구 삭제됩니다.")
        with st.form("erase", clear_on_submit=True):
            pwd = st.text_input("현재 비밀번호", type="password")
            check = st.text_input("확인하려면 ‘회원 탈퇴’를 입력하세요.")
            if st.form_submit_button("계정과 기록 영구 삭제") and check == "회원 탈퇴":
                try:
                    c = create_client(url, key)
                    result = c.auth.sign_in_with_password(
                        {"email": user.email, "password": pwd}
                    )
                    if (
                        result.user.id != user.id
                        or c.rpc("eng_remove_me", {}).execute().data is not True
                    ):
                        raise ValueError()
                except Exception:
                    st.error(
                        "탈퇴를 확인하지 못했어요. 비밀번호와 연결을 확인해 주세요."
                    )
                    return
                st.session_state.clear()
                st.rerun()
