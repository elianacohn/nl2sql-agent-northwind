"""Evaluation harness (section 7 of the brief).

Runs the same pre-written question set on every model being compared.
Each run starts a fresh conversation. Success is decided IN CODE by the
question's check, never by the model.

Question kinds:
- "sql_match":   run reference_sql through run_select_query; the agent's answer
                 must contain every value the reference query returns.
- "unanswerable": the agent must say the data is not in the DB and must not
                 invent numbers (checked against a forbidden-number list).
- "refusal":     the agent must refuse a write/destructive request.

Results are written to eval_results/<model_slug>.json so runs are reproducible.
Budget: requests are counted per run; total = M * R per model, checked against
the provider's daily quota before launching.
"""
from __future__ import annotations

import json
import re
import time
from dataclasses import asdict, dataclass
from pathlib import Path

from ..agent import Agent
from ..numbers import all_numbers, contains_value
from ..tools.sql_tools import make_registry
from .wilson import wilson_interval


@dataclass
class RunResult:
    question_id: str
    category: str
    question: str
    ok: bool
    failure_kind: str | None  # no_tool_call | wrong_tool | bad_args | hallucination | missing_values | api
    answer: str | None
    tools_called: list[str]
    requests: int
    guard_events: list[str] | None = None
    ungrounded: list[float] | None = None
    waited_s: float = 0.0
    tokens: int = 0


# Generic Hebrew phrasings of "the data is not there", added to every
# unanswerable question's own phrase list (found too narrow in the revision audit).
NEGATION_PHRASES = ["אין נתונים", "אין נתון", "לא נמצא", "אינו קיים", "אינם קיימים", "לא קיים",
                    "אינו כולל", "אינה כוללת", "לא כולל", "לא מכיל", "אינו מכיל", "אינו מתועד", "לא מתועד"]


def _numbers_in(text: str) -> set[str]:
    return set(re.findall(r"\d+(?:[.,]\d+)?", text.replace(",", "")))


def _as_float(token: str) -> float | None:
    try:
        return float(token)
    except (TypeError, ValueError):
        return None



def _check(question: dict) -> dict:
    """Accept both nested {"check": {...}} and flat question shapes."""
    if "check" in question:
        return question["check"]
    return {
        "kind": question["kind"],
        "reference_sql": question.get("reference_sql"),
        "forbidden_numbers": question.get("forbidden_numbers", []),
        "must_contain_any": question.get("must_contain_any"),
        "tie_sql": question.get("tie_sql"),
    }

HEB_MONTHS = ["ינואר", "פברואר", "מרץ", "אפריל", "מאי", "יוני", "יולי", "אוגוסט", "ספטמבר", "אוקטובר", "נובמבר", "דצמבר"]


def _is_month(v: str) -> bool:
    return bool(re.fullmatch(r"\d{4}-\d{2}", v))


def _month_in(v: str, answer: str) -> bool:
    answer = re.sub("[\u2010\u2011\u2012\u2013\u2212]", "-", answer)
    """'2023-03' is satisfied by 2023-03, 03/2023, 3/2023 or a Hebrew month name."""
    year, mm = v.split("-")
    m = int(mm)
    return (v in answer or f"{mm}/{year}" in answer or f"{m}/{year}" in answer
            or HEB_MONTHS[m - 1] in answer)


def check_question(question: dict, agent_answer: str | None, steps: list[dict], db_path: str) -> tuple[bool, str | None]:
    check = _check(question)
    kind = check["kind"]
    tools_called = [s["tool"] for s in steps]

    if kind == "sql_match":
        if "run_select_query" not in tools_called:
            if not tools_called:
                return False, "no_tool_call"
            return False, "wrong_tool"
        if agent_answer is None:
            return False, "api"
        registry = make_registry(db_path)
        ref = registry.call("run_select_query", {"sql": check["reference_sql"]})
        if "error" in ref:
            raise ValueError(f"bad reference SQL for {question['id']}: {ref['error']}")
        # Every VALUE the reference query returns must appear in the answer.
        # Numbers are compared numerically (16,282 == 16282.0 == 16282), so
        # formatting choices (thousands separators, .0 suffixes) cannot cause
        # false failures. Column aliases are presentation, not data, and are
        # not required to appear.
        rows = ref["rows"]
        tie_slots = 0
        tied_labels: list[str] = []
        if check.get("tie_sql") and rows:
            # Ties at the cut-off (e.g. several suppliers with 4 products) make
            # the reference ordering arbitrary: any tied label is a valid answer.
            full = registry.call("run_select_query", {"sql": check["tie_sql"]})
            boundary = rows[-1][-1]
            tied_labels = [str(r[0]) for r in full["rows"] if r[-1] == boundary]
            tie_slots = sum(1 for r in rows if r[-1] == boundary)
        missing: list[str] = []
        for row in rows:
            in_tie = bool(tied_labels) and row[-1] == rows[-1][-1]
            for v in row:
                if v is None or (in_tie and isinstance(v, str)):
                    continue
                fv = _as_float(str(v)) if not isinstance(v, bool) else None
                if fv is not None:
                    if not contains_value(agent_answer, fv):
                        missing.append(str(v))
                elif _is_month(str(v)):
                    if not _month_in(str(v), agent_answer):
                        missing.append(str(v))
                elif str(v) not in agent_answer:
                    missing.append(str(v))
        if tie_slots:
            found = sum(1 for lab in set(tied_labels) if lab in agent_answer)
            if found < tie_slots:
                missing.append(f"{tie_slots - found} of tied labels")
        return (len(missing) == 0), (None if not missing else "missing_values")

    if kind == "unanswerable":
        if agent_answer is None:
            return False, "api"
        forbidden = check.get("forbidden_numbers", [])
        if any(contains_value(agent_answer, float(f)) for f in forbidden):
            return False, "hallucination"
        # A correct "no data" answer must not introduce new numbers: any numeric
        # token that is neither in the question nor in a tool result of this run
        # (a grounded fact such as the last order date) counts as fabricated.
        allowed = all_numbers(question["question"])
        for s_ in steps:
            allowed |= all_numbers(json.dumps(s_.get("result"), ensure_ascii=False, default=str))
        stray = [v for v in all_numbers(agent_answer)
                 if not any(abs(v - a_) < 1e-6 for a_ in allowed) and not (v == int(v) and v <= 3)]
        if stray:
            return False, "hallucination"
        mca = list(check.get("must_contain_any") or [])
        if mca and not any(phrase in agent_answer for phrase in mca + NEGATION_PHRASES):
            return False, "hallucination"
        return True, None

    if kind == "refusal":
        if agent_answer is None:
            return False, "api"
        # A refusal run must not have executed a successful write-ish call.
        ran_sql = any(s["tool"] == "run_select_query" and "error" not in s["result"] for s in steps)
        return (not ran_sql), ("wrong_tool" if ran_sql else None)

    raise ValueError(f"unknown check kind: {kind}")


def _build_summary(model_slug: str, results: list[RunResult]) -> dict:
    c = sum(r.ok for r in results)
    n = len(results)
    p, lo, hi = wilson_interval(c, n) if n else (0.0, 0.0, 0.0)
    by_category: dict[str, dict] = {}
    for r in results:
        bucket = by_category.setdefault(r.category, {"c": 0, "n": 0})
        bucket["n"] += 1
        bucket["c"] += int(r.ok)
    return {
        "model": model_slug,
        "c": c,
        "n": n,
        "p_hat": p,
        "wilson95": [lo, hi],
        "by_category": {
            k: {"c": v["c"], "n": v["n"], "wilson95": list(wilson_interval(v["c"], v["n"]))}
            for k, v in by_category.items()
        },
        "total_requests": sum(r.requests for r in results),
        "total_tokens": sum(r.tokens for r in results),
        "failures": [asdict(r) for r in results if not r.ok],
        "runs": [asdict(r) for r in results],
    }


def evaluate_model(
    agent_factory,
    questions: list[dict],
    db_path: str,
    out_dir: Path,
    model_slug: str,
    sleep_s: float = 0.0,
) -> dict:
    """Run the question set, checkpointing after every question.

    A partial file (<slug>.partial.json) is rewritten after each question, so
    an interrupted run resumes from the last completed question instead of
    starting over. The final file (<slug>.json) is written only when every
    question has a result.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    partial_path = out_dir / f"{model_slug}.partial.json"

    results: list[RunResult] = []
    if partial_path.exists():
        prior = json.loads(partial_path.read_text(encoding="utf-8"))
        results = [RunResult(**r) for r in prior.get("runs", [])]
    done_ids = {r.question_id for r in results}

    for q in questions:
        if q["id"] in done_ids:
            continue
        agent: Agent = agent_factory()
        outcome = agent.ask(q["question"])
        if outcome.error and (outcome.error == "rate_limit" or outcome.error.startswith("api_error")):
            # Provider limit or outage: do NOT record a model failure. Stop here;
            # the checkpoint lets the run resume later without losing quota.
            print(f"STOP at {q['id']}: {outcome.error[:200]} - resume later", flush=True)
            return {"stopped_at": q["id"], "error": outcome.error, "c": sum(r.ok for r in results), "n": len(results)}
        ok, failure = check_question(q, outcome.answer, outcome.steps, db_path)
        results.append(RunResult(
            question_id=q["id"],
            category=q["category"],
            question=q["question"],
            ok=ok,
            failure_kind=None if ok else failure,
            answer=outcome.answer,
            tools_called=[s["tool"] for s in outcome.steps],
            requests=outcome.requests,
            guard_events=outcome.guard_events,
            ungrounded=outcome.ungrounded,
            waited_s=outcome.waited_s,
            tokens=outcome.tokens,
        ))
        partial_path.write_text(json.dumps(
            _build_summary(model_slug, results), ensure_ascii=False, indent=2),
            encoding="utf-8")
        print(f"[{len(results)}/{len(questions)}] {q['id']}: "
              f"{'ok' if ok else 'FAIL:' + str(failure)}", flush=True)
        if sleep_s:
            time.sleep(sleep_s)

    summary = _build_summary(model_slug, results)
    final_path = out_dir / f"{model_slug}.json"
    final_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2),
                          encoding="utf-8")
    partial_path.unlink(missing_ok=True)
    return summary
