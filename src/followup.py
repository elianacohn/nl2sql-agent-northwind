"""Follow-up questions: carry the data behind earlier answers, not only their text.

The chat used to send the model only the text of earlier turns. A question such as
"how many orders did each of those customers make?" could then be answered with a
brand-new ranking instead of the same customers. Two things fix this:

1. history_messages() replays each remembered turn with its real query and rows
   (as a normal tool call + tool result), so the model sees the exact entities.
2. drifted_entities() checks in code that a question which points back to earlier
   results was answered about the same entities. The agent asks for one
   correction when it was not.

Nothing here runs for a question without history, so the evaluation (which starts
a new conversation for every question) is not affected.
"""
from __future__ import annotations

import json
import re

MAX_TURNS = 4   # remembered turns sent to the model
MAX_ROWS = 20   # rows per remembered result (the free tier allows 8K tokens per minute)

FOLLOWUP_NOTE = (
    "This is a follow-up in an ongoing conversation. The earlier queries and their results appear below. "
    "If the user refers to an earlier result (for example 'those customers', 'each of them', "
    "'מאותם לקוחות', 'שלהם'), keep exactly the same entities: filter the new query with WHERE ... IN "
    "to the ids or names in that result. Do not build a new ranking and do not replace any of them. "
    "If the question starts a new topic, ignore the earlier results."
)

# Hebrew words that point back to an earlier result ("those", "of them", "theirs").
_BACK_REFERENCE = re.compile(
    r"(?<![א-ת])(?:[ולבמשהכ]{0,2}(?:אותם|אותן)|מהם|מהן|מתוכם|מתוכן|שלהם|שלהן|להם|להן|"
    r"ה?אלה|ה?אלו|הללו|הנ\"ל)(?![א-ת])"
)


def refers_back(question: str) -> bool:
    return bool(_BACK_REFERENCE.search(question or ""))


def last_query(steps: list[dict]) -> dict | None:
    """The last successful run_select_query step, or None."""
    for step in reversed(steps or []):
        if step["tool"] == "run_select_query" and "error" not in step["result"]:
            return step
    return None


def make_turn(question: str, answer: str, steps: list[dict]) -> dict:
    """What is remembered from one answered question."""
    turn = {"question": question, "answer": answer, "sql": None, "result": None}
    step = last_query(steps)
    if step:
        result = step["result"]
        rows = result["rows"][:MAX_ROWS]
        turn["sql"] = step["args"].get("sql", "")
        turn["result"] = {
            "columns": result["columns"],
            "rows": rows,
            "truncated": bool(result.get("truncated")) or len(rows) < len(result["rows"]),
        }
    return turn


def history_messages(turns: list[dict]) -> list[dict]:
    """Remembered turns as chat messages, with each query and its rows as a tool call."""
    messages: list[dict] = []
    for i, turn in enumerate((turns or [])[-MAX_TURNS:]):
        messages.append({"role": "user", "content": turn["question"]})
        if turn.get("result"):
            call_id = f"history_{i}"
            messages.append({
                "role": "assistant",
                "content": "",
                "tool_calls": [{
                    "id": call_id,
                    "type": "function",
                    "function": {"name": "run_select_query",
                                 "arguments": json.dumps({"sql": turn["sql"]}, ensure_ascii=False)},
                }],
            })
            messages.append({
                "role": "tool",
                "tool_call_id": call_id,
                "content": json.dumps(turn["result"], ensure_ascii=False, default=str),
            })
        messages.append({"role": "assistant", "content": turn["answer"]})
    return messages


def last_result(history: list[dict] | None) -> dict | None:
    """The most recent query result inside history messages."""
    for message in reversed(history or []):
        if message.get("role") != "tool":
            continue
        try:
            data = json.loads(message.get("content") or "")
        except json.JSONDecodeError:
            continue
        if isinstance(data, dict) and data.get("rows") and data.get("columns"):
            return data
    return None


def _text_columns(result: dict) -> dict[str, set[str]]:
    """Column name (lower case) -> its values, for columns that hold only text."""
    out: dict[str, set[str]] = {}
    for i, name in enumerate(result["columns"]):
        values = [row[i] for row in result["rows"]]
        if values and all(isinstance(v, str) for v in values):
            out[str(name).lower()] = set(values)
    return out


def drifted_entities(question: str, previous: dict | None, steps: list[dict]) -> list[str]:
    """Entities in the new result that were not in the result the question points back to.

    Compares only a column that appears in both results, so a question about something
    else ("which products did they buy?") is not flagged. An empty list means no drift.
    """
    if not previous or previous.get("truncated") or not refers_back(question):
        return []
    step = last_query(steps)
    if not step:
        return []
    before, after = _text_columns(previous), _text_columns(step["result"])
    for name in before:
        if name in after:
            return sorted(after[name] - before[name])
    return []


def correction(previous: dict, new_entities: list[str]) -> str:
    """The message that asks the model to answer again about the same entities."""
    columns = _text_columns(previous)
    name = next(iter(columns))
    return (
        f"The user asked about the entities of the previous result, but your query returned others "
        f"({', '.join(new_entities[:5])}). Run the query again only for these {name} values: "
        f"{', '.join(sorted(columns[name]))}. Use WHERE ... IN, without a new ranking or LIMIT, "
        "then answer again in Hebrew."
    )
