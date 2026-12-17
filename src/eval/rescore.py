"""Re-score stored answers of an earlier run with the current (fixed) oracle.

No model is called, so this costs no quota. The original file is never changed;
the re-scored summary is written next to it as <slug>.rescored.json.
Usage: python -m src.eval.rescore eval_results/gpt-oss-120b-groq.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from .harness import RunResult, _build_summary, check_question

DB = str(Path("data") / "northwind.db")
QUESTIONS = Path(__file__).with_name("questions.json")


def rescore(path: Path, questions_path: Path = QUESTIONS) -> dict:
    qs = {q["id"]: q for q in json.loads(questions_path.read_text(encoding="utf-8"))}
    data = json.loads(path.read_text(encoding="utf-8"))
    results = []
    for r in data["runs"]:
        steps = [{"tool": t, "result": {}} for t in r["tools_called"]]
        ok, kind = check_question(qs[r["question_id"]], r["answer"], steps, DB)
        results.append(RunResult(**{**r, "ok": ok, "failure_kind": None if ok else kind}))
    out = _build_summary(data["model"] + " (re-scored with fixed oracle)", results)
    out["original_c"] = data["c"]
    out["changed"] = [r.question_id for r, o in zip(results, data["runs"]) if r.ok != o["ok"]]
    return out


if __name__ == "__main__":
    p = Path(sys.argv[1])
    out = rescore(p)
    dest = p.with_suffix(".rescored.json")
    dest.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{p.name}: original {out['original_c']}/{out['n']} -> re-scored {out['c']}/{out['n']}; changed: {out['changed']}")
    for f in out["failures"]:
        print("  still failing:", f["question_id"], f["failure_kind"])
