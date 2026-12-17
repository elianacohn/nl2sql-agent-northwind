"""POST-HOC sensitivity analysis. Does NOT replace the frozen primary score.

Question: how many failures are caused only by invisible whitespace variants
(U+202F narrow no-break space, U+00A0, U+2009 ...) that the model put inside
names or numbers? The answer text is normalised to plain spaces and the same
frozen checker is run on it. No model call. Applies identically to any file.
Usage: python -m src.eval.sensitivity RESULT.json [QUESTIONS.json]
"""
from __future__ import annotations
import json, re, sys
from pathlib import Path
from .harness import check_question

DB = str(Path("data") / "northwind.db")
WS = re.compile(r"[\u00a0\u1680\u2000-\u200a\u202f\u205f\u3000]")

def run(path, qpath):
    qs = {q["id"]: q for q in json.loads(Path(qpath).read_text(encoding="utf-8"))}
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    changed, c2, craw = [], 0, 0
    for r in d["runs"]:
        steps = [{"tool": t, "result": {}} for t in r["tools_called"]]
        # Same steps, same checker, answer text differs ONLY in whitespace.
        ok_raw, _ = check_question(qs[r["question_id"]], r["answer"] or "", steps, DB)
        ok2, kind2 = check_question(qs[r["question_id"]], WS.sub(" ", r["answer"] or ""), steps, DB)
        c2 += bool(ok2); craw += bool(ok_raw)
        if bool(ok2) != bool(ok_raw):
            changed.append((r["question_id"], bool(ok_raw), bool(ok2)))
    return d["c"], craw, c2, len(d["runs"]), changed

if __name__ == "__main__":
    q = sys.argv[2] if len(sys.argv) > 2 else str(Path(__file__).with_name("questions.json"))
    c, craw, c2, n, ch = run(sys.argv[1], q)
    print(f"{Path(sys.argv[1]).name}: stored primary {c}/{n}; re-check unmodified {craw}/{n}; re-check whitespace-normalised {c2}/{n}; whitespace-only flips {ch}")
    # NOTE: re-checks use empty tool results (not stored), so unanswerable questions that rely on
    # numbers grounded in tool results can differ from the stored primary score. Compare normalised
    # with 're-check unmodified', never with the stored score, for the whitespace effect.
