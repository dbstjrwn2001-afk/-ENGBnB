"""Vocabulary domain. Only completed exams count towards study history."""

import random, uuid, re
from collections import defaultdict, Counter
from copy import deepcopy
from storage import Store


class VocabularyStore(Store):
    remote_table = "vocab_events"
    local_table = "vocab_events"


def uid():
    return uuid.uuid4().hex


def norm(value):
    return value.strip().casefold()


def accepted(w, field):
    return {norm(w[field])} | {
        norm(a) for a in w.get(field + "_alt", "").split("|") if a.strip()
    }


def faces(mode):
    return ("ko", "en") if mode.startswith("한영") else ("en", "ko")


def pieces(w, field):
    values = accepted(w, field)
    return values | {
        norm(p) for x in values for p in re.split("[,;/，]", x) if p.strip()
    }


def options(w, words, mode):
    prompt, answer = faces(mode)
    same = [x for x in words if pieces(w, prompt) & pieces(x, prompt)]
    forbidden = set().union(*(pieces(x, answer) for x in same))
    used = set().union(*(pieces(x, prompt) for x in same))
    opts = [w[answer]]
    for x in random.sample(words, len(words)):
        a, b = pieces(x, answer), pieces(x, prompt)
        if forbidden & a or used & b:
            continue
        opts.append(x[answer])
        forbidden.update(a)
        used.update(b)
        if len(opts) == 4:
            break
    if len(opts) < 2:
        raise ValueError(
            f"{w[prompt]} 문제에 겹치지 않는 선택지가 부족해요. 단어를 추가하거나 주관식을 선택하세요."
        )
    random.shuffle(opts)
    return opts


def grade(w, mode, response, ai=False):
    prompt, answer = faces(mode)
    if not response.strip():
        return {"status": "미응답", "why": "답변 없음"}
    if norm(response) in accepted(w, answer):
        return {"status": "정답", "why": "등록 정답 일치"}
    if not ai or "객관" in mode:
        return {"status": "오답", "why": "등록 정답 불일치"}
    try:
        from vocab_ai import judge

        result = judge(w[prompt], sorted(accepted(w, answer)), response, mode)
        return dict(result, why="AI · " + result["why"])
    except Exception:
        return {"status": "확인 필요", "why": "AI 판단 실패 · 직접 확인하세요."}


def exam(book, words, mode, timing, ai):
    return dict(
        id=uid(),
        book=book["book"],
        name=book["name"],
        category=book["category"],
        mode=mode,
        timing=timing,
        ai=ai,
        index=0,
        items=[
            dict(
                word=w,
                response="",
                choices=options(w, book["words"], mode) if "객관" in mode else [],
            )
            for w in words
        ],
    )


def mark(item, test):
    if "status" not in item:
        item.update(grade(item["word"], test["mode"], item["response"], test["ai"]))


def summary(test):
    counts = Counter(x["status"] for x in test["items"])
    return {
        "점수": round(100 * counts["정답"] / len(test["items"]), 1),
        **{k: counts[k] for k in ["정답", "오답", "미응답", "확인 필요"]},
    }


class Library:
    def __init__(self, events):
        self.books = {}
        self.tests = {}
        self.answers = {}
        self.runs = {}
        self.flags = {}
        self.history = defaultdict(list)
        self.wrong = defaultdict(list)
        self.done = set()
        for n, e in enumerate(events):
            k = e["kind"]
            if k == "book":
                self.books[e["book"]] = e
            elif k == "delete":
                self.books.pop(e["book"], None)
            elif k == "test":
                self.tests[e["id"]] = dict(deepcopy(e), seq=n)
            elif k == "correct":
                item = self.tests[e["test"]]["items"][e["idx"]]
                item.setdefault("original_status", item["status"])
                item.update(status=e["status"], changed=n)
            elif k == "flag":
                self.flags[e["word"]] = (n, e["value"])
            elif k == "agent":
                self.runs[e["id"]] = e
            elif k == "decision":
                self.answers[e["ref"]] = e["accept"]
        for test in self.tests.values():
            for x in test["items"]:
                wid = x["word"]["id"]
                record = dict(x, time=test["time"], test=test["id"])
                if x["status"] != "미응답":
                    self.history[wid].append(record)
                when, flag = self.flags.get(wid, (-1, ""))
                if x["status"] == "오답" and (
                    flag != "삭제" or x.get("changed", test["seq"]) > when
                ):
                    self.wrong[wid].append(record)
                    if flag == "완료":
                        self.done.add(wid)

    def stats(self, b):
        ids = {w["id"] for w in b["words"]}
        return len(ids), len(ids & self.history.keys()), len(ids & self.wrong.keys())

    def recommended(self, b):
        for run in reversed(list(self.runs.values())):
            if run["book"] == b and self.answers.get(run["id"]) and run.get("ids"):
                return set(run["ids"])
        return set()
