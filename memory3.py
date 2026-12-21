"""Owner-scoped projections from existing append-only event streams."""

import json, re
from pathlib import Path
from datetime import datetime, timedelta, timezone
from collections import Counter, defaultdict
from vocab import Library, VocabularyStore
from grammar import UNITS

RULE = json.loads(Path(__file__).with_name("agent_policy.json").read_text("utf8"))
KST = timezone(timedelta(hours=9))


def day(iso=None):
    return (
        (datetime.fromisoformat(iso) if iso else datetime.now(KST))
        .astimezone(KST)
        .date()
    )


def vocabulary(db):
    if not hasattr(db, "words"):
        db.words = VocabularyStore(
            db.owner, db.client, path=db.path, connection=getattr(db, "db", None)
        )
    return db.words


def library(db):
    try:
        return Library(vocabulary(db).read())
    except Exception:
        return None


def candidates(lib):
    if lib is None:
        return []
    out = []
    for book in lib.books.values():
        for w in book["words"]:
            wid = w["id"]
            past = lib.history.get(wid, [])
            wrong = lib.wrong.get(wid, [])
            if (
                wid in lib.done
                or len(wrong) < RULE["word_errors"]
                or not past
                or past[-1]["status"] != "오답"
            ):
                continue
            if not re.fullmatch(r"[a-zA-Z][a-zA-Z '-]{0,44}", w["en"]):
                continue
            out.append(
                dict(
                    en=w["en"],
                    ko=w["ko"][:45],
                    id=wid,
                    count=len(wrong),
                    tests=[x["test"] for x in wrong[-3:]],
                    time=wrong[-1]["time"],
                )
            )
    return sorted(out, key=lambda x: (x["time"], x["count"]), reverse=True)


def progress(events, by):
    out = {}
    for t, rows in by.items():
        hits = [ok for _, ok in rows]
        miss = [e for e, ok in rows if not ok]
        last = hits[-1]
        streak = next(
            (i for i, ok in enumerate(reversed(hits)) if ok != last), len(rows)
        )
        reviews = [v for v in events if v["kind"] == "맞춤 복습" and v["topic"] == t]
        recent = hits[-RULE["window"] :]
        improved = bool(miss and last and streak >= RULE["recovered"])
        weak = recent.count(False) >= RULE["errors"] and not improved
        when = max([rows[-1][0]["time"]] + [v["time"] for v in reviews])
        out[t] = dict(
            uses=len(rows),
            correct=sum(hits),
            errors=len(miss),
            last_error=miss[-1]["time"] if miss else None,
            streak=streak if last else -streak,
            recent=sum(recent) / len(recent),
            accuracy=sum(hits) / len(hits),
            review=reviews[-1]["time"] if reviews else None,
            improved=improved,
            weak=weak,
            due=str(day(when) + timedelta(days=RULE["review_days"])) if weak else None,
            confidence="표본 적음"
            if len(rows) < RULE["min_samples"]
            else "관찰 중"
            if len(rows) < 10
            else "10회 이상",
        )
    return out


def strategies(events, t=None):
    results = defaultdict(list)
    for e in events:
        if e["kind"] == "맞춤 복습" and (not t or e["topic"] == t):
            results[e.get("strategy", "기본")].append(e["passed"])
    return {k: [sum(v), len(v)] for k, v in results.items()}


def context_for(events, t, p):
    results = strategies(events, t)
    reviews = [e for e in events if e["kind"] == "맞춤 복습" and e["topic"] == t]
    scores = [e["ok"] for e in events if e.get("topic") == t and "ok" in e][-5:]
    speech = [e["passed"] for e in events if e["kind"] == "따라 읽기"][-5:]
    return dict(
        preferences={
            k: str(p[k])[:70]
            for k in ("target", "interest", "minutes", "deadline")
            if p.get(k)
        },
        method_results=results,
        review_hits=[r["passed"] for r in reviews[-3:]],
        quiz_hits=scores,
        shadowing_hits=speech,
    )


def blocked(events, t, p, now=None):
    if p.get("intervention") == "끄기":
        return "자동 추천 끄기"
    today = now or day()
    for e in reversed(events):
        if e.get("topic") != t or e.get("goal") != p["goal"]:
            continue
        if e["kind"] == "추천 거절":
            return "같은 목표에서 사용자가 거절한 추천"
        if e["kind"] == "나중에" and e["until"] > str(today):
            return "나중에 다시 보기"
        if e["kind"] == "추천 복원":
            break
    return ""


def terms(events):
    texts = [
        e["original"].lower()
        for e in events
        if e["kind"] == "영작 분석" and e["assess"]
    ]
    counts = Counter(w for s in texts for w in re.findall("[a-z]{4,}", s))
    return counts, texts


def stage(ctx):
    hits = ctx.get("review_hits", [])
    if hits[-2:] == [False, False]:
        return "빈칸"
    if ctx["change_style"] or hits[-1:] == [False]:
        return "비교"
    methods = ctx.get("method_results", {})
    valid = [k for k, (n, total) in methods.items() if total >= 2 and n / total >= 0.6]
    if valid:
        return max(valid, key=lambda k: methods[k][0] / methods[k][1])
    return "개념" if "개념" in ctx["style"] else "예문"


def facts(events, t):
    return [v for v in events if v["kind"] == "개인 코치" and v["topic"] == t]


def quiz_hint(events):
    scores = defaultdict(list)
    for e in events:
        if "ok" in e and e["topic"] in UNITS:
            scores[e["topic"]].append(e["ok"])
    for t, rows in reversed(list(scores.items())):
        if rows[-RULE["window"] :].count(False) >= RULE["errors"] and not rows[-1]:
            return t
