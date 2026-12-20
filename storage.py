import json
import sqlite3
import uuid
from datetime import UTC

from dotenv import load_dotenv

load_dotenv()


class Store:
    remote_table = "eng_events"
    local_table = "events"

    def __init__(self, owner, client=None, path="practice.db"):
        self.owner, self.client = owner, client
        if client is None:
            self.db = sqlite3.connect(path)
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
                errors[e["ref"]].append(e)
            elif not e["ok"]:
                errors[e["id"]] = [e]
    return profile, plan, scores, errors, stories, decisions
