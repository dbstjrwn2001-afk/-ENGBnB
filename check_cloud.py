"""Offline Streamlit and real SDK clients with mock network boundaries."""

import os
from types import SimpleNamespace as NS
from unittest.mock import MagicMock, patch
import httpx
from streamlit.testing.v1 import AppTest

os.environ.update(
    ENGBNB_ENV="cloud",
    ENGBNB_LOCAL="1",
    AI_PROVIDER="local",
    SUPABASE_URL="",
    SUPABASE_ANON_KEY="",
    LANGSMITH_TRACING="false",
    ENGBNB_ALLOWED_EMAILS="a@example.org",
)
import cloud_runtime as rt, learning_ai, coach

assert not learning_ai.enabled()


def render():
    a = AppTest.from_file("cloud_app.py", default_timeout=60).run()
    assert not a.exception
    return a


a = render()
assert a.error and "owner" not in a.session_state
os.environ.update(
    SUPABASE_URL="https://example.supabase.co", SUPABASE_ANON_KEY="sb_publishable_test"
)
c = MagicMock()
u = NS(
    id="a",
    email="a@example.org",
    email_confirmed_at=True,
    created_at="2026",
    last_sign_in_at="2026",
)
c.auth.sign_in_with_password.return_value = NS(user=u, session=True)
c.auth.get_user.return_value = NS(user=u)


def fill(a):
    a.text_input[0].set_value(u.email)
    a.text_input[-1].set_value("fake-test-password")
    a.button[-1].click().run()
    assert not a.exception


with (
    patch("supabase.create_client", return_value=c),
    patch("storage.Store.read", return_value=[]),
):
    a = render()
    a.radio[0].set_value("회원가입").run()
    fill(a)
    c.auth.sign_up.assert_called_once()
    a.radio[0].set_value("비밀번호 재설정").run()
    a.text_input[1].set_value("000000")
    fill(a)
    c.auth.verify_otp.assert_called_once()
    c.auth.update_user.assert_called_once()
    a.radio[0].set_value("로그인").run()
    fill(a)
    assert a.session_state.account_id == "a" and not a.error
    b = render()
    assert "client" not in b.session_state
    with patch("storage.Store.read", side_effect=RuntimeError("private")):
        a.run()
        assert (
            a.error
            and "private" not in a.error[0].value
            and "owner" not in a.session_state
        )
        next(x for x in a.button if x.label == "로그아웃").click().run()
        assert "account_id" not in a.session_state
    fill(a)
    c.auth.get_user.return_value = NS(user=NS(id="b"))
    a.run()
    assert a.error and "client" not in a.session_state
print("PASS mock Auth, reset, rerun, logout, identity mismatch, DB failure")
os.environ.update(
    AI_PROVIDER="cloudflare",
    CLOUDFLARE_ACCOUNT_ID="a" * 32,
    CLOUDFLARE_API_TOKEN="mock",
    CLOUDFLARE_FREE_CONFIRMED="true",
)
status = {}
rt.bind(c, status)
c.rpc.return_value.execute.return_value.data = 1


def fake(req):
    import json

    assert req.url.host == "api.cloudflare.com" and req.url.path.endswith(
        "/ai/v1/chat/completions"
    )
    assert json.loads(req.content)["response_format"]["type"] == "json_schema"
    return httpx.Response(
        200,
        json={
            "id": "mock",
            "object": "chat.completion",
            "model": rt.CF_MODEL,
            "created": 1,
            "choices": [
                {
                    "index": 0,
                    "finish_reason": "stop",
                    "message": {
                        "role": "assistant",
                        "content": json.dumps(
                            dict(en="Hi", answer="Hi", why="인사", prompt="안녕")
                        ),
                    },
                }
            ],
        },
    )


original = rt.transport
with patch.object(
    rt, "transport", lambda c, s: original(c, s, httpx.MockTransport(fake))
):
    assert coach.ask(coach.Exercise, "test", [])["answer"] == "Hi"
assert status["http"]
with original(c, status, httpx.MockTransport(lambda req: httpx.Response(429))) as h:
    h.get("https://example.org")
    assert "한도" in status["error"]
    c.rpc.return_value.execute.return_value.data = 0
    try:
        h.get("https://example.org")
        assert False
    except RuntimeError:
        assert status["exhausted"]
print("PASS mock Cloudflare JSON, HTTP 429, quota")

import tutor, json

steps = []


def agent_mock(req):
    data = json.loads(req.content)
    steps.append(data)
    msg = {"role": "assistant", "content": ""}
    if len(steps) < 3:
        name = ["learning_history", "get_wrong_vocabulary"][len(steps) - 1]
        assert name in {x["function"]["name"] for x in data["tools"]}
        msg["tool_calls"] = [
            {
                "type": "function",
                "id": f"id{len(steps)}",
                "function": {"name": name, "arguments": "{}"},
            }
        ]
    else:
        msg["content"] = json.dumps(dict(action="wait", reason="테스트", lesson="보류"))
    return httpx.Response(
        200,
        json={
            "id": "mock",
            "object": "chat.completion",
            "model": rt.CF_MODEL,
            "created": 1,
            "choices": [
                {
                    "index": 0,
                    "finish_reason": "tool_calls" if len(steps) < 3 else "stop",
                    "message": msg,
                }
            ],
        },
    )


trace = []
status.clear()
c.rpc.return_value.execute.return_value.data = 1
with patch.object(
    rt, "transport", lambda c, s: original(c, s, httpx.MockTransport(agent_mock))
):
    result = tutor.decide(
        {"event": "test", "wrong_word": {"en": "apple", "ko": "사과"}}, trace
    )
assert (
    result["action"] == "wait"
    and trace == ["learning_history", "get_wrong_vocabulary"]
    and len(steps) == 3
)
print("PASS real Deep Agents, mock Cloudflare tool responses")
