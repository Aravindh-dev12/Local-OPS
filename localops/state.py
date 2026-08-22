from __future__ import annotations

from dataclasses import dataclass, asdict
from datetime import datetime
from threading import RLock
from typing import Any
import re
import time
import uuid


@dataclass
class IncomingEvent:
    source_app: str
    title: str
    body: str
    timestamp: float
    event_id: str = ""


class WorkState:
    """Small in-memory state store. No database is used."""

    def __init__(self, max_events: int = 300):
        self.max_events = max_events
        self._lock = RLock()
        self._events: list[dict[str, Any]] = []
        self._work_items: list[dict[str, Any]] = []
        self._seen: set[str] = set()

    def fingerprint(self, event: IncomingEvent) -> str:
        raw = f"{event.source_app}|{event.title}|{event.body}".lower()
        raw = re.sub(r"\s+", " ", raw).strip()
        return raw[:500]

    def add_event(self, event: IncomingEvent) -> bool:
        fp = self.fingerprint(event)
        with self._lock:
            if fp in self._seen:
                return False
            self._seen.add(fp)
            data = asdict(event)
            if not data["event_id"]:
                data["event_id"] = str(uuid.uuid4())
            self._events.insert(0, data)
            self._events = self._events[: self.max_events]
            return True

    def recent_events(self, limit: int = 40) -> list[dict[str, Any]]:
        with self._lock:
            return list(self._events[:limit])

    def upsert_work_item(self, item: dict[str, Any]) -> dict[str, Any]:
        """
        Correlate events using a model-produced thread_key.
        This is intentionally conservative: an exact normalized thread key is
        required before two events are merged.
        """
        key = self._norm_key(item.get("thread_key", ""))
        if not key:
            key = f"event:{item.get('event_id', uuid.uuid4())}"

        with self._lock:
            for existing in self._work_items:
                if existing.get("_key") == key:
                    existing["summary"] = item.get("summary") or existing.get("summary")
                    existing["priority"] = self._max_priority(
                        existing.get("priority", "P3"),
                        item.get("priority", "P3"),
                    )
                    existing["category"] = item.get("category") or existing.get("category")
                    existing["owner"] = item.get("owner") or existing.get("owner")
                    existing["deadline"] = self._prefer(item.get("deadline"), existing.get("deadline"))
                    existing["amount"] = self._prefer(item.get("amount"), existing.get("amount"))
                    existing["next_action"] = item.get("next_action") or existing.get("next_action")
                    existing["reply_draft"] = item.get("reply_draft") or existing.get("reply_draft")
                    existing["updated_at"] = time.time()
                    existing.setdefault("sources", [])
                    src = item.get("source_app")
                    if src and src not in existing["sources"]:
                        existing["sources"].append(src)
                    existing.setdefault("event_ids", [])
                    eid = item.get("event_id")
                    if eid and eid not in existing["event_ids"]:
                        existing["event_ids"].append(eid)
                    return dict(existing)

            now = time.time()
            new_item = {
                **item,
                "_key": key,
                "id": str(uuid.uuid4()),
                "sources": [item.get("source_app")] if item.get("source_app") else [],
                "event_ids": [item.get("event_id")] if item.get("event_id") else [],
                "created_at": now,
                "updated_at": now,
            }
            self._work_items.insert(0, new_item)
            return dict(new_item)

    def work_items(self, limit: int = 100) -> list[dict[str, Any]]:
        with self._lock:
            items = sorted(
                self._work_items,
                key=lambda x: (self._priority_rank(x.get("priority", "P3")), -x.get("updated_at", 0)),
            )
            return [dict(x) for x in items[:limit]]

    @staticmethod
    def _prefer(new, old):
        if new and str(new).strip().lower() not in {"", "not stated", "unknown", "none"}:
            return new
        return old or "Not stated"

    @staticmethod
    def _norm_key(value: str) -> str:
        value = (value or "").lower()
        value = re.sub(r"[^a-z0-9]+", "-", value).strip("-")
        return value[:120]

    @staticmethod
    def _priority_rank(p: str) -> int:
        return {"P0": 0, "P1": 1, "P2": 2, "P3": 3}.get(p, 4)

    @classmethod
    def _max_priority(cls, a: str, b: str) -> str:
        return a if cls._priority_rank(a) <= cls._priority_rank(b) else b
