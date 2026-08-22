from __future__ import annotations

from pathlib import Path
import json
import re
from typing import Any


SYSTEM = """You are the local reasoning engine for Local-OPS Pulse.

You receive a single business notification. Convert it into one structured
work item.

Return ONLY valid JSON with these exact keys:
thread_key, summary, category, priority, owner, deadline, amount,
next_action, reply_draft, confidence.

Rules:
- thread_key: short stable project/customer/task identifier. Use a company,
  customer, project, invoice number, person, or clearly named task when one
  exists. If the notification does not contain enough information, use a
  concise subject-based key rather than inventing an entity.
- category: Sales, Support, Billing, Operations, Follow-up, Meeting, General
- priority: P0, P1, P2, or P3
- P0 only when there is an explicit outage/blocker/immediate critical issue
- owner: Sales, Support, Finance, Operations, Founder, Engineering, or Unassigned
- deadline: copy only a stated deadline/time, otherwise "Not stated"
- amount: copy only a stated monetary amount, otherwise "Not stated"
- next_action: one concrete next step, without pretending an action was performed
- reply_draft: short and human; never invent policy, price, approval, or promises
- confidence: number from 0 to 1
"""


class LocalEngine:
    def __init__(self, model_path: Path):
        self.model_path = Path(model_path)
        self._llm = None

    def model_ready(self) -> bool:
        return self.model_path.exists() and self.model_path.stat().st_size > 800_000_000

    def _load(self):
        if self._llm is not None:
            return
        if not self.model_ready():
            raise FileNotFoundError("Local GGUF model is not installed.")
        from llama_cpp import Llama
        self._llm = Llama(
            model_path=str(self.model_path),
            n_ctx=4096,
            n_gpu_layers=-1,
            verbose=False,
        )

    @staticmethod
    def _json(text: str) -> dict[str, Any]:
        text = text.strip()
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
        start = text.find("{")
        end = text.rfind("}")
        if start >= 0 and end > start:
            text = text[start:end + 1]
        return json.loads(text)

    def analyze(self, event: dict[str, Any]) -> dict[str, Any]:
        if not self.model_ready():
            return self._fallback(event)

        try:
            self._load()
            prompt = (
                f"Source app: {event.get('source_app', 'Unknown')}\n"
                f"Title: {event.get('title', '')}\n"
                f"Message: {event.get('body', '')}"
            )
            response = self._llm.create_chat_completion(
                messages=[
                    {"role": "system", "content": SYSTEM},
                    {"role": "user", "content": prompt},
                ],
                temperature=0.1,
                max_tokens=420,
            )
            content = response["choices"][0]["message"]["content"]
            data = self._json(content)
            data["mode"] = "local-qwen"
        except Exception:
            data = self._fallback(event)

        return self._sanitize(data, event)

    def _sanitize(self, data: dict[str, Any], event: dict[str, Any]) -> dict[str, Any]:
        priority = str(data.get("priority", "P2")).upper()
        if priority not in {"P0", "P1", "P2", "P3"}:
            priority = "P2"

        allowed_categories = {
            "Sales", "Support", "Billing", "Operations",
            "Follow-up", "Meeting", "General"
        }
        category = str(data.get("category", "General")).strip().title()
        if category not in allowed_categories:
            category = "General"

        try:
            confidence = float(data.get("confidence", 0.5))
        except Exception:
            confidence = 0.5
        confidence = max(0.0, min(1.0, confidence))

        return {
            "event_id": event.get("event_id", ""),
            "source_app": event.get("source_app", "Unknown"),
            "thread_key": str(data.get("thread_key", "")).strip()[:120],
            "summary": str(data.get("summary", "")).strip()[:300],
            "category": category,
            "priority": priority,
            "owner": str(data.get("owner", "Unassigned")).strip()[:50],
            "deadline": str(data.get("deadline", "Not stated")).strip()[:100],
            "amount": str(data.get("amount", "Not stated")).strip()[:100],
            "next_action": str(data.get("next_action", "")).strip()[:400],
            "reply_draft": str(data.get("reply_draft", "")).strip()[:800],
            "confidence": confidence,
            "mode": data.get("mode", "local-qwen"),
        }

    def _fallback(self, event: dict[str, Any]) -> dict[str, Any]:
        text = f"{event.get('title', '')} {event.get('body', '')}".strip()
        lower = text.lower()

        amount = "Not stated"
        m = re.search(
            r"(₹\s?[\d,]+(?:\.\d+)?|rs\.?\s?[\d,]+(?:\.\d+)?|"
            r"inr\s?[\d,]+(?:\.\d+)?)",
            text,
            re.I,
        )
        if m:
            amount = m.group(1)

        if any(x in lower for x in ["outage", "stopped", "blocked", "cannot", "critical", "urgent"]):
            priority = "P0"
        elif any(x in lower for x in ["deadline", "today", "tomorrow", "quote", "payment", "invoice"]):
            priority = "P1"
        else:
            priority = "P2"

        if any(x in lower for x in ["invoice", "payment", "gst", "refund"]):
            category, owner = "Billing", "Finance"
        elif any(x in lower for x in ["quote", "pricing", "proposal", "budget", "demo"]):
            category, owner = "Sales", "Sales"
        elif any(x in lower for x in ["bug", "error", "outage", "stopped", "cannot"]):
            category, owner = "Support", "Support"
        elif any(x in lower for x in ["meeting", "call", "calendar"]):
            category, owner = "Meeting", "Operations"
        else:
            category, owner = "General", "Unassigned"

        words = re.findall(r"[A-Za-z0-9₹._-]+", text)
        thread_key = "-".join(words[:5]).lower() or "unclassified-work"

        return self._sanitize({
            "thread_key": thread_key,
            "summary": " ".join(text.split())[:220],
            "category": category,
            "priority": priority,
            "owner": owner,
            "deadline": "Not stated",
            "amount": amount,
            "next_action": "Review this item and decide the next concrete action.",
            "reply_draft": "Thanks for the update. I’ve noted this and will follow up on the next step.",
            "confidence": 0.35,
            "mode": "rules-fallback",
        }, event)
