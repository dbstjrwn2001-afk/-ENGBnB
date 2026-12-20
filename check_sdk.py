from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage

from coach import run_agent


class Scripted(GenericFakeChatModel):
    def bind_tools(self, tools, **kwargs):
        return self


def call(name, args, i):
    return AIMessage(
        content="", tool_calls=[{"name": name, "args": args, "id": str(i)}]
    )


m = Scripted(
    messages=iter(
        [
            call("lookup", {"section": "mastery"}, 1),
            call(
                "Decision",
                {
                    "action": "보류",
                    "evidence": "test",
                    "reason": "test",
                    "plan": [],
                    "exercise": None,
                    "material": "",
                },
                2,
            ),
        ]
    )
)
trace = []
e = {"id": "test", "kind": "영작", "topic": "현재", "ok": True}
result = run_agent([e], e, trace, m)
assert result["action"] == "보류" and any(t[0] == "lookup" for t in trace)
print(trace)
