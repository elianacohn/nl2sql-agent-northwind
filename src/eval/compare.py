"""Paired comparison of two eval runs on the SAME question set.

Overlapping confidence intervals are not a significance test. Because both
models answered the same 34 questions, the correct comparison is paired:
McNemar's exact test over discordant questions (where exactly one model was
correct). Pure stdlib, no scipy.

Usage: python -m src.eval.compare eval_results/gpt-oss-120b-groq.json eval_results/gpt-oss-20b-groq.json
"""
from __future__ import annotations

import json
import sys
from math import comb


def load_outcomes(path: str) -> dict[str, bool]:
    data = json.loads(open(path, encoding="utf-8").read())
    return {r["question_id"]: bool(r["ok"]) for r in data["runs"]}


def mcnemar_exact(b: int, c: int) -> float:
    """Two-sided exact McNemar p-value under Binomial(b+c, 0.5)."""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    return min(1.0, 2 * sum(comb(n, i) for i in range(k + 1)) / 2**n)


def main() -> None:
    if len(sys.argv) != 3:
        sys.exit("usage: python -m src.eval.compare <modelA.json> <modelB.json>")
    a = load_outcomes(sys.argv[1])
    b = load_outcomes(sys.argv[2])
    shared = sorted(set(a) & set(b))
    if not shared:
        sys.exit("no shared question ids")
    b01 = [q for q in shared if a[q] and not b[q]]
    c10 = [q for q in shared if not a[q] and b[q]]
    both_ok = sum(1 for q in shared if a[q] and b[q])
    p = mcnemar_exact(len(b01), len(c10))
    print(f"shared questions: {len(shared)}")
    print(f"both correct: {both_ok}, both wrong: {len(shared) - both_ok - len(b01) - len(c10)}")
    print(f"A-only correct: {len(b01)} {b01}")
    print(f"B-only correct: {len(c10)} {c10}")
    print(f"McNemar exact p-value: {p:.4f}")
    print("Interpretation: p > 0.05 means the paired data show NO statistically")
    print("significant difference between the models on this question set.")


if __name__ == "__main__":
    main()
