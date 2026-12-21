"""Deterministic mock LLM client for UI demos without an API key.

Enabled with LLM_MOCK=1. Every "answer" is produced by this script, never by a
language model. The UI shows a visible banner saying so. Used to exercise the
chat, results table, agent-steps panel, error messages and the write-confirmation
flow in tests and screenshots.

Trigger phrases (in the user question):
- contains "מגבלת קצב" or "429"  -> simulated rate-limit error
- contains "החלטה"               -> mock asks to run the write tool log_decision
- anything else                  -> mock runs a fixed top-customers SELECT
"""
from __future__ import annotations

import json
from types import SimpleNamespace

import httpx
from openai import RateLimitError

TOP_CUSTOMERS_SQL = (
    "SELECT c.CompanyName, ROUND(SUM(od.UnitPrice*od.Quantity*(1-od.Discount)),2) AS rev "
    "FROM Customers c JOIN Orders o ON o.CustomerID=c.CustomerID "
    'JOIN "Order Details" od ON od.OrderID=o.OrderID '
    "GROUP BY c.CustomerID ORDER BY rev DESC LIMIT 5"
)


class _Message:
    def __init__(self, content=None, tool_calls=None):
        self.content = content
        self.tool_calls = tool_calls

    def model_dump(self, exclude_none=True):
        d = {"role": "assistant"}
        if self.content is not None or not exclude_none:
            d["content"] = self.content
        if self.tool_calls:
            d["tool_calls"] = [
                {
                    "id": tc.id,
                    "type": "function",
                    "function": {"name": tc.function.name, "arguments": tc.function.arguments},
                }
                for tc in self.tool_calls
            ]
        return d


def _tool_call(name: str, args: dict):
    return SimpleNamespace(
        id=f"mock-{name}-1",
        type="function",
        function=SimpleNamespace(name=name, arguments=json.dumps(args, ensure_ascii=False)),
    )


def _response(message: _Message):
    return SimpleNamespace(choices=[SimpleNamespace(message=message)])


class _Completions:
    def create(self, model, messages, tools=None, tool_choice=None, **kw):
        # Only results of the current question count, not results replayed from history.
        last_user_at = max((i for i, m in enumerate(messages) if m.get("role") == "user"), default=0)
        tool_results = [m for m in messages[last_user_at:] if m.get("role") == "tool"]

        if tool_results:
            payload = json.loads(tool_results[-1]["content"])
            if payload.get("logged"):
                return _response(_Message(content="ההחלטה נרשמה בקובץ היומן המקומי (decisions.log)."))
            rows = payload.get("rows") or []
            cols = payload.get("columns") or []
            lines = [f"מצאתי {len(rows)} שורות. מובילים:"]
            for r in rows[:5]:
                lines.append("- " + " | ".join(str(v) for v in r))
            lines.append("התוצאות המלאות מוצגות בטבלה מתחת לצ'אט. (תשובה מדומה - מצב הדגמה)")
            return _response(_Message(content="\n".join(lines)))

        last_user = next((m.get("content", "") for m in reversed(messages) if m.get("role") == "user"), "")
        if "מגבלת קצב" in last_user or "429" in last_user:
            raise RateLimitError(
                "mock rate limit",
                response=httpx.Response(429, request=httpx.Request("POST", "http://mock.local")),
                body=None,
            )
        if "החלטה" in last_user:
            return _response(_Message(tool_calls=[_tool_call("log_decision", {"text": f"החלטה לדוגמה: {last_user[:120]}"})]))
        return _response(_Message(tool_calls=[_tool_call("run_select_query", {"sql": TOP_CUSTOMERS_SQL})]))


class MockClient:
    """Drop-in replacement for openai.OpenAI in demo mode."""

    def __init__(self):
        self.chat = SimpleNamespace(completions=_Completions())
