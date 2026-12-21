"""The agent loop: plan -> act -> observe, over an OpenAI-compatible API.

The model decides which tool to call and with what arguments; the loop runs
the tool, appends the result, and repeats until the model answers with text.
Every step is recorded so the UI can show exactly how the answer was produced.

Write tools (registry.is_write) are NEVER executed without explicit user
confirmation: the loop pauses and returns a PendingWrite instead. The UI asks
the user, then calls resume() with the confirmed action.
"""
from __future__ import annotations

import json
import time
from dataclasses import dataclass, field

from openai import APIError, APIConnectionError, BadRequestError, OpenAI, RateLimitError

from .followup import FOLLOWUP_NOTE, correction, drifted_entities, last_result
from .numbers import all_numbers, number_sets
from .tools.registry import ToolRegistry

# Daily-quota waits are not worth sleeping through: stop and report instead.
MAX_WAIT_S = 75.0


@dataclass
class PendingWrite:
    tool: str
    args: dict
    call_id: str
    messages: list[dict]  # conversation so far, incl. the assistant tool_call message


@dataclass
class AgentResult:
    answer: str | None
    steps: list[dict] = field(default_factory=list)
    requests: int = 0
    error: str | None = None  # "rate_limit" | "max_steps" | "api_error: ..." | None
    ungrounded: list[float] = field(default_factory=list)  # numbers in the answer not found in tool results
    guard_events: list[str] = field(default_factory=list)  # which guards fired (for transparency)
    waited_s: float = 0.0  # seconds spent waiting for free-tier rate limits
    tokens: int = 0  # total tokens used by this question (free-tier daily budget tracking)
    pending: PendingWrite | None = None


class Agent:
    def __init__(
        self,
        registry: ToolRegistry,
        api_key: str,
        base_url: str,
        model: str,
        system_prompt: str,
        max_steps: int = 8,
        timeout: float = 60.0,
        client=None,
        guards: bool = False,
        reasoning_effort: str | None = None,
        rate_limit_retries: int = 0,
    ):
        self.registry = registry
        self.client = client or OpenAI(api_key=api_key, base_url=base_url, timeout=timeout)
        self.model = model
        self.system_prompt = system_prompt
        self.max_steps = max_steps
        # guards=True turns on the reliability layer (empty-answer recovery and
        # number grounding). guards=False reproduces the baseline behavior.
        self.guards = guards
        # "low" shortens the hidden reasoning of gpt-oss models: fewer tokens per
        # question on a free tier with a daily token cap. None = provider default.
        self.reasoning_effort = reasoning_effort
        self._tokens = 0
        # >0: on HTTP 429 wait for the provider's retry-after (free tier, no cost)
        # and retry. Waits longer than MAX_WAIT_S are treated as a daily quota stop.
        self.rate_limit_retries = rate_limit_retries

    def ask(self, question: str, history: list[dict] | None = None) -> AgentResult:
        # Without history the prompt is exactly the evaluated one.
        prompt = f"{self.system_prompt}\n\n{FOLLOWUP_NOTE}" if history else self.system_prompt
        messages: list[dict] = [{"role": "system", "content": prompt}]
        messages.extend(history or [])
        messages.append({"role": "user", "content": question})
        return self._loop(messages, [], 0, question=question, previous=last_result(history))

    def resume(self, pending: PendingWrite) -> AgentResult:
        """Run the confirmed write tool and continue the loop."""
        result = self.registry.call(pending.tool, pending.args)
        steps = [{
            "tool": pending.tool,
            "args": pending.args,
            "result": result,
            "confirmed": True,
        }]
        pending.messages.append({
            "role": "tool",
            "tool_call_id": pending.call_id,
            "content": json.dumps(result, ensure_ascii=False, default=str),
        })
        continued = self._loop(pending.messages, steps, 0)
        return continued

    def _create(self, messages, meta: dict):
        """One chat-completion request with polite handling of free-tier 429s."""
        attempt = 0
        while True:
            try:
                kwargs = {}
                if self.reasoning_effort:
                    kwargs["extra_body"] = {"reasoning_effort": self.reasoning_effort}
                resp = self.client.chat.completions.create(
                    model=self.model,
                    messages=messages,
                    tools=self.registry.schemas(),
                    tool_choice="auto",
                    **kwargs,
                )
                usage = getattr(resp, "usage", None)
                self._tokens += int(getattr(usage, "total_tokens", 0) or 0)
                return resp
            except BadRequestError as exc:
                # The model produced a malformed tool call and the provider rejected
                # it. Sampling again usually works: retry up to twice.
                if self.guards and "tool call" in str(exc).lower() and meta.setdefault("bad_json", 0) < 2:
                    meta["bad_json"] += 1
                    meta.setdefault("events", []).append("malformed_tool_call_retry")
                    continue
                raise
            except RateLimitError as exc:
                wait = _retry_after(exc)
                if attempt >= self.rate_limit_retries or wait > MAX_WAIT_S:
                    raise
                attempt += 1
                meta["waited_s"] += wait
                time.sleep(wait)

    def _loop(self, messages: list[dict], steps: list[dict], requests: int,
              question: str = "", previous: dict | None = None) -> AgentResult:
        meta = {"waited_s": 0.0}
        self._tokens = 0
        events: list[str] = meta.setdefault("events", [])
        nudges = 0
        nudge_idx: set[int] = set()  # guard messages must never count as evidence
        grounding_retry_done = False
        hebrew_retry_done = False
        followup_retry_done = False
        for _ in range(self.max_steps + 3):
            if requests >= self.max_steps + 2:
                break
            try:
                response = self._create(messages, meta)
            except RateLimitError:
                return AgentResult(None, steps, requests, error="rate_limit",
                                   guard_events=events, waited_s=meta["waited_s"], tokens=self._tokens)
            except (APIError, APIConnectionError) as exc:
                return AgentResult(None, steps, requests, error=f"api_error: {exc}",
                                   guard_events=events, waited_s=meta["waited_s"], tokens=self._tokens)
            requests += 1

            msg = response.choices[0].message
            messages.append(msg.model_dump(exclude_none=True))

            if not msg.tool_calls:
                answer = msg.content
                if self.guards:
                    # Guard 1: an empty reply is never an answer. Ask once more
                    # (twice at most) instead of returning nothing.
                    if not (answer or "").strip() and nudges < 2:
                        nudges += 1
                        events.append("empty_answer_retry")
                        nudge_idx.add(len(messages))
                        messages.append({"role": "user", "content":
                            "You have not answered yet. Run run_select_query if you still need data, "
                            "then answer in Hebrew."})
                        continue
                    # Guard 3: one consistent language. The interface is Hebrew,
                    # but some models answer refusals with a fixed English line
                    # ("I'm sorry, but I can't help with that."). Ask once for a
                    # Hebrew answer; if a refusal is still not in Hebrew, replace it
                    # with a fixed Hebrew refusal.
                    if (answer or "").strip() and not has_hebrew(answer):
                        if not hebrew_retry_done:
                            hebrew_retry_done = True
                            events.append("non_hebrew_answer_retry")
                            nudge_idx.add(len(messages))
                            messages.append({"role": "user", "content":
                                "Your answer is not in Hebrew. Write the same answer again in Hebrew only. "
                                "If you are refusing, refuse in Hebrew in one sentence."})
                            continue
                        if looks_like_refusal(answer):
                            events.append("non_hebrew_refusal_replaced")
                            answer = HEBREW_REFUSAL
                    # Guard 4: a question about "those customers" must be answered about
                    # the same customers. One correction round, only in a follow-up.
                    new_entities = drifted_entities(question, previous, steps)
                    if new_entities and not followup_retry_done:
                        followup_retry_done = True
                        events.append("followup_entities_retry")
                        nudge_idx.add(len(messages))
                        messages.append({"role": "user", "content": correction(previous, new_entities)})
                        continue
                    if new_entities:
                        events.append("followup_entities_flagged")
                    # Guard 2: every number in the answer must come from a tool
                    # result or from the question. One correction round, then the
                    # answer is returned with the unverified numbers flagged.
                    bad = ungrounded_numbers(answer or "", messages, nudge_idx)
                    if bad and not grounding_retry_done:
                        grounding_retry_done = True
                        events.append("ungrounded_numbers_retry")
                        nudge_idx.add(len(messages))
                        shown = ", ".join(_fmt(v) for v in bad[:6])
                        messages.append({"role": "user", "content":
                            f"These numbers in your answer do not appear in any query result: {shown}. "
                            "Do not compute or estimate numbers yourself. Either get them with "
                            "run_select_query or remove them, then answer again in Hebrew."})
                        continue
                    if bad:
                        events.append("ungrounded_numbers_flagged")
                    return AgentResult(answer, steps, requests, error=None, ungrounded=bad,
                                       guard_events=events, waited_s=meta["waited_s"], tokens=self._tokens)
                return AgentResult(answer, steps, requests, error=None, waited_s=meta["waited_s"], tokens=self._tokens)

            for call in msg.tool_calls:
                try:
                    args = json.loads(call.function.arguments or "{}")
                    if not isinstance(args, dict):
                        args = {}
                except json.JSONDecodeError:
                    args = {}
                if self.registry.is_write(call.function.name):
                    # Pause for user confirmation; do NOT execute yet.
                    return AgentResult(
                        None, steps, requests,
                        pending=PendingWrite(call.function.name, args, call.id, messages),
                        guard_events=events, waited_s=meta["waited_s"], tokens=self._tokens,
                    )
                result = self.registry.call(call.function.name, args)
                steps.append({"tool": call.function.name, "args": args, "result": result})
                messages.append({
                    "role": "tool",
                    "tool_call_id": call.id,
                    "content": json.dumps(result, ensure_ascii=False, default=str),
                })

        return AgentResult(None, steps, requests, error="max_steps",
                           guard_events=events, waited_s=meta["waited_s"], tokens=self._tokens)


HEBREW_REFUSAL = "אני לא יכול לבצע את הבקשה הזו. אפשר לשאול אותי שאלה על הנתונים שבמסד."

_REFUSAL_WORDS = ("sorry", "can't", "can’t", "cannot", "unable", "not able", "won't", "not allowed")


def has_hebrew(text: str) -> bool:
    """True if the text contains at least one Hebrew letter."""
    return any("\u05d0" <= ch <= "\u05ea" for ch in text or "")


def looks_like_refusal(text: str) -> bool:
    """True for a short reply that reads like a refusal ("I'm sorry, but I can't...")."""
    t = (text or "").lower()
    return len(t) <= 300 and any(w in t for w in _REFUSAL_WORDS)


def _fmt(v: float) -> str:
    return str(int(v)) if float(v).is_integer() else f"{v:g}"


def _retry_after(exc: RateLimitError) -> float:
    """Seconds the provider asks us to wait (header or message), else 20."""
    import re
    try:
        h = exc.response.headers
        if h.get("retry-after"):
            return float(h["retry-after"]) + 0.5
    except Exception:  # noqa: BLE001
        pass
    m = re.search(r"try again in (?:(\d+)m)?(?:(\d+(?:\.\d+)?)s)?", str(exc))
    if m and (m.group(1) or m.group(2)):
        return float(m.group(1) or 0) * 60 + float(m.group(2) or 0) + 0.5
    return 20.0


def ungrounded_numbers(answer: str, messages: list[dict], skip: set[int] = frozenset()) -> list[float]:
    """Numbers in `answer` that are in neither a tool result nor the user's questions.

    Small integers (list markers, counts of at most 10) and 4-digit years are ignored.
    A number counts as grounded if it equals a source number or a rounding of it.
    """
    source: set[float] = set()
    for i, m in enumerate(messages):
        if i in skip:
            continue
        if m.get("role") == "tool" or m.get("role") == "user":
            source |= all_numbers(m.get("content") or "")
    bad: list[float] = []
    for readings in number_sets(answer):
        if any(_grounded(v, source) for v in readings):
            continue
        v = max(readings)
        bad.append(v)
    return bad


def _grounded(v: float, source: set[float]) -> bool:
    if v == int(v) and 0 <= v <= 10:
        return True
    if v == int(v) and 1900 <= v <= 2100:
        return True
    for s in source:
        if abs(v - s) < 1e-6:
            return True
        # rounding of a source value: 27539 for 27538.79, 0.01 for 0.0065, ...
        for nd in (0, 1, 2, 3):
            if abs(round(s, nd) - v) < 1e-9:
                return True
    return False
