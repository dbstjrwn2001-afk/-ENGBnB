"""Bounded Deep Agents workflow for one learner. No cross-user lookup."""

import json
from pathlib import Path
from typing import Literal
from pydantic import BaseModel
import learning_ai as llm


class Pair(BaseModel):
    english: str
    korean: str


class Advice(BaseModel):
    action: Literal["practice", "explain", "wait"]
    reason: str
    lesson: str


def decide(context, trace):
    from deepagents import create_deep_agent
    from langchain.agents.middleware import wrap_model_call
    from langchain_core.messages import SystemMessage, ToolMessage
    from langchain_openai import ChatOpenAI

    def learning_history() -> str:
        """Read this learner's evidence, goal, preferences and prior interventions."""
        trace.append("learning_history")
        return json.dumps(
            {
                k: v
                for k, v in context.items()
                if k not in ("wrong_word", "previous", "strategy")
                and (v or k == "change_style")
            },
            ensure_ascii=False,
        )

    def get_wrong_vocabulary() -> str:
        """Retrieve the repeated wrong word to use in the new exercise."""
        trace.append("get_wrong_vocabulary")
        return json.dumps(context.get("wrong_word"), ensure_ascii=False)

    def get_grammar_lesson() -> str:
        """Read the course rule and a comparison for a changed teaching method."""
        from grammar import UNITS

        trace.append("get_grammar_lesson")
        u = UNITS[context["topic"]]
        return u["rule"] + " " + u["compare"]

    def get_grammar_mastery() -> str:
        """Read success counts and attempts for related skills."""
        trace.append("get_grammar_mastery")
        return json.dumps(context["mastery"], ensure_ascii=False)

    extra = (
        [get_wrong_vocabulary, get_grammar_lesson, get_grammar_mastery]
        if context.get("wrong_word")
        else []
    )
    instruction = Path(__file__).with_name("agent_prompt.txt").read_text("utf8")
    usage = {"input": 0, "output": 0}

    @wrap_model_call
    def limited(request, handler):
        steps = sum(isinstance(m, ToolMessage) for m in request.messages)
        options = [learning_history] if not steps else extra if steps == 1 else []
        if steps == 1 and options:
            prompt = "Call exactly one available tool now. For combined_practice call get_wrong_vocabulary once. Stop after that single tool call."
        else:
            prompt = instruction
        result = handler(
            request.override(
                system_message=SystemMessage(content=prompt),
                tools=options,
                tool_choice="required" if options else None,
                model=(
                    model.model_copy(update={"max_tokens": 90}) if options else final
                ),
            )
        )
        for message in result.result:
            meta = getattr(message, "usage_metadata", None) or {}
            for k in usage:
                usage[k] += meta.get(k + "_tokens", 0)
        return result

    model = (
        ChatOpenAI(
            base_url=llm.URL + "/v1",
            model="engbnb-local",
            api_key="local",
            temperature=0,
            max_tokens=350,
            timeout=120,
            max_retries=0,
        )
        if llm.local()
        else llm.coach.model()
    )
    final = model.model_copy(
        update={
            "model_kwargs": {
                "response_format": {
                    "type": "json_schema",
                    "json_schema": {
                        "name": "Advice",
                        "schema": Advice.model_json_schema(),
                        "strict": True,
                    },
                }
            }
        }
    )
    agent = create_deep_agent(
        model=model,
        tools=[learning_history, *extra],
        middleware=[limited],
        system_prompt=instruction,
    )
    out = agent.invoke(
        {"messages": [("user", "Review the latest writing evidence and decide.")]},
        config={"recursion_limit": 12, "metadata": {"event_id": context["event"]}},
    )
    if "learning_history" not in trace or (extra and len(trace) < 2):
        raise ValueError("No history tool call")
    d = Advice.model_validate_json(out["messages"][-1].text).model_dump()
    d["tokens"] = usage if any(usage.values()) else None
    import re

    if d["action"] != "wait":
        from grammar import UNITS

        data = dict(
            goal=context["goal"],
            level=context["level"],
            style=context["style"],
            grammar=context["topic"],
            rule=UNITS[context["topic"]]["rule"],
        )
        word = context.get("wrong_word")
        if word:
            data["required_word"] = word
        if context.get("preferences"):
            data["preferences"] = context["preferences"]
        if context.get("avoid"):
            data["avoid_repeating"] = context["avoid"]
        task = "Write one short NEW English sentence for this goal, using this grammar. Use only a situation directly related to the specified goal. Translate exactly into Korean. Preserve subject and tense."
        if word:
            task = "Your sentence MUST include the literal target word, unchanged. Use it naturally with the supplied meaning in a short, concrete sentence for this goal. Write the English first, then a faithful Korean translation."
            data["target"] = word["en"]
            if re.fullmatch("[가-힣]+", word["ko"]) and not word["ko"].endswith("다"):
                task += " The target denotes a noun. Use the target as a singular NOUN after an article or adjective. Choose a DIFFERENT verb for the action."
            data["exact_spelling"] = word["en"]
        if context["topic"] == "과거":
            task += " Use simple past with a past tense main verb and a finished time expression."
        for temp in (0.15, 0.5, 0.75):
            pair = llm.ask(
                Pair,
                task,
                data,
                temp,
            )
            if word and not re.search(
                r"(?<![a-z])" + re.escape(word["en"]) + r"(?![a-z])",
                pair["english"],
                re.I,
            ):
                data["must_include_exactly"] = word["en"]
                task += " Last attempt changed the target. Keep the exact target form as a separate word."
                continue
            if context["topic"] == "과거":
                from sentence_ai import structures

                parsed = structures(pair["english"])
                if not parsed or not parsed[0]["tense"].startswith("과거"):
                    continue
            if (
                pair["english"] != context.get("avoid")
                and re.search("[가-힣]", pair["korean"])
                and re.search("[A-Za-z]", pair["english"])
                and not re.search("[가-힣]", pair["english"])
                and pair["english"].lower().strip(". ")
                not in {
                    s.lower().strip(". ") for row in context["history"] for s in row[:2]
                }
            ):
                d.update(prompt=pair["korean"], answer=pair["english"])
                break
        else:
            raise ValueError("invalid exercise")
    return d
