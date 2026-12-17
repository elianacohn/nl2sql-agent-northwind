"""Number extraction that understands the formats LLMs actually write.

"16,282", "16 282", "6 154 115.34", "3.965.464,95" and "27 538,79" all appear in
model answers. A checker that only strips commas wrongly reports correct
answers as missing values (found during the revision audit, see
docs/09-reliability-revision.md). Ambiguous tokens such as "1,234" return both
readings, and a match on either reading counts.
"""
from __future__ import annotations

import re

_SEPS = " \u00a0\u202f\u2009,."
_TOKEN = re.compile(r"\d+(?:[ \u00a0\u202f\u2009,.]\d+)*")


def _readings(token: str) -> set[float]:
    parts = re.split(r"[ \u00a0\u202f\u2009,.]", token)
    seps = re.findall(r"[ \u00a0\u202f\u2009,.]", token)
    out: set[float] = set()
    if not seps:
        return {float(token)}
    if len(parts[0]) > 3 and len(set(len(p) for p in parts[1:])) >= 1 and False:
        return out
    # Reading A: every separator is a thousands separator.
    if all(len(p) == 3 for p in parts[1:]) and len(parts[0]) <= 3:
        out.add(float("".join(parts)))
    # Reading B: last separator is the decimal mark, earlier ones group thousands.
    if len(parts) >= 2:
        head, dec = parts[:-1], parts[-1]
        if all(len(p) == 3 for p in head[1:]) and len(head[0]) <= 3 or len(head) == 1:
            if len(set(seps[:-1])) <= 1 and (len(seps) == 1 or seps[-1] != seps[0] or len(dec) != 3):
                try:
                    out.add(float("".join(head) + "." + dec))
                except ValueError:
                    pass
    if not out:
        # Not a clean number (e.g. a date or an id): fall back to the pieces.
        out.update(float(p) for p in parts)
    return out


def number_sets(text: str) -> list[set[float]]:
    """One set of candidate values per numeric token in the text."""
    return [_readings(m.group(0)) for m in _TOKEN.finditer(text or "")]


def all_numbers(text: str) -> set[float]:
    vals: set[float] = set()
    for s in number_sets(text):
        vals |= s
    return vals


def contains_value(text: str, value: float, tol: float = 1e-6) -> bool:
    """True if the text states `value`, or a more precise unrounded form of it.

    A reference rounded to 2 decimals (448475298.72) is satisfied by 448475298.7200053:
    extra float digits are not an error. Integers must match exactly.
    """
    slack = 0.0051 if abs(value - round(value)) > 1e-9 or abs(value) >= 1000 and value != int(value) else tol
    return any(abs(value - v) <= max(tol, slack) for v in all_numbers(text))
