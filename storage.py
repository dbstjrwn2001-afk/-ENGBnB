import json
import sqlite3
import uuid
from datetime import UTC

from dotenv import load_dotenv

load_dotenv()
import os

for section in ("INPUTS", "OUTPUTS", "METADATA"):
    os.environ["LANGSMITH_HIDE_" + section] = "true"


class Store:
    remote_table = "eng_events"
    local_table = "events"

    def __init__(self, owner, client=None, path="practice.db", connection=None):
        self.owner, self.client, self.path = owner, client, path
        if client is None:
            self.db = connection if connection is not None else sqlite3.connect(path)
            self.db.execute(
                f"create table if not exists {self.local_table}(owner text,id text,data text,unique(owner,id))"
            )

    def read(self):
        if self.client:
            rows = []
            while True:
                page = (
                    self.client.table(self.remote_table)
                    .select("payload")
                    .order("created")
                    .order("id")
                    .range(len(rows), len(rows) + 199)
                    .execute()
                    .data
                )
                rows.extend(page)
                if not page:
                    break
            return [x["payload"] for x in rows]
        return [
            json.loads(r[0])
            for r in self.db.execute(
                f"select data from {self.local_table} where owner=? order by rowid",
                (self.owner,),
            )
        ]

    def forget(self, ref):
        """Delete one assessed memory and its derived coaching, scoped by owner/RLS."""
        events = self.read()
        if self.local_table != "events" or not any(
            e["kind"] == "영작 분석" and e["id"] == ref for e in events
        ):
            raise ValueError("Unknown memory")
        ids = {ref}
        for e in events:
            if e["kind"] == "개인 코치" and (
                ref in e["refs"] or e.get("event_id") == ref
            ):
                ids.update([e["id"], "claim-" + e["id"]])
            if e["kind"] in (
                "평가 제외",
                "평가 복원",
                "추천 수락",
                "맞춤 복습",
                "분석 보류",
                "추천 거절",
                "나중에",
            ) and (e.get("ref") in ids or e.get("recommendation") in ids):
                ids.add(e["id"])
        if self.client:
            self.client.rpc("forget_writing", {"writing_id": ref}).execute()
            if any(e["id"] == ref for e in self.read()):
                raise RuntimeError("Memory not removed")
        else:
            with self.db:
                self.db.executemany(
                    "delete from events where owner=? and id=?",
                    [(self.owner, k) for k in ids],
                )

    def add(self, kind, key=None, **fields):
        from datetime import datetime

        e = dict(
            kind=kind,
            id=key or uuid.uuid4().hex,
            time=datetime.now(UTC).isoformat(),
            **fields,
        )
        if self.client:
            from postgrest.exceptions import APIError

            try:
                self.client.table(self.remote_table).insert(
                    {"id": e["id"], "payload": e}
                ).execute()
            except APIError as ex:
                if ex.code == "23505":
                    return None
                raise
        else:
            with self.db:
                if not self.db.execute(
                    f"insert or ignore into {self.local_table} values(?,?,?)",
                    (self.owner, e["id"], json.dumps(e)),
                ).rowcount:
                    return None
        return e


def state(events):
    profile = {"name": "하늘", "goal": "일상 대화", "level": "A1", "style": "예문 중심"}
    plan = []
    scores = {}
    errors = {}
    stories = {}
    decisions = {}
    for e in events:
        k = e["kind"]
        if k == "설정":
            profile.update(e["profile"])
        if k == "로드맵":
            plan = e["plan"]
        if k == "응답":
            decisions[e["ref"]] = e["accept"]
            if e["accept"] and e.get("plan"):
                plan = e["plan"]
        if k in ("스토리", "초안"):
            stories[e["story"]] = e
        if "ok" in e:
            scores.setdefault(e["topic"], []).append(e["ok"])
            if k == "재풀이":
                errors.setdefault(e["ref"], []).append(e)
            elif not e["ok"]:
                errors[e["id"]] = [e]
    return profile, plan, scores, errors, stories, decisions
