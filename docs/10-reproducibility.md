# Reproducibility of stored scores (24.11.2026, 22:57)

All checks use the frozen checker (src/eval/harness.py, src/numbers.py; hashes in eval_results/FROZEN.txt, verified OK 22:38) and the frozen question files (src/eval/questions.json for dev, src/eval/questions_heldout.json for held-out). No code or prompt was changed after freezing. Original result files are untouched.

## Stored score vs a re-check of the stored answers (no model call)
Re-check = check_question on the stored answer with the stored tool names. Tool RESULTS are not stored, so they are replaced by empty results.
- Revised dev, 120B (eval_results/v2_final/gpt-oss-120b-groq.json): 32/34 stored, 32/34 re-check. Identical per question.
- Revised dev, 20B: 30/34 stored, 30/34 re-check. Identical.
- Revised dev, Qwen: 30/34 stored, 29/34 re-check. One difference: q28 (unanswerable). The stored pass used numbers grounded in that run's real tool results; the re-check has no tool results, so it cannot reproduce it. This is a limit of re-checking, NOT a whitespace effect. The stored 30/34 is the primary result.
- Held-out revised, all three models (partial): stored equals re-check per question.
- Original baseline files: stored scores were made with the ORIGINAL oracle (22/34, 21/34). The re-check uses the fixed oracle (25/34 each); this is the already documented oracle fix (*.rescored.json), not a new change.
- h01 (120B held-out): stored failure kind is wrong_tool (it answered 93, which is the correct value, from list_tables without running a SELECT; the check requires a run_select_query). I misread the log earlier; there is no discrepancy.

## Whitespace-only sensitivity (src/eval/sensitivity.py, post-hoc, separate from primary)
It re-checks with the answer text identical except that U+202F, U+00A0 and similar spaces become plain spaces, and compares with the UNMODIFIED re-check (same steps, same checker), so only whitespace can explain a flip.
- Original baseline 120B: +1 (q11). Baseline 20B: 0.
- Revised dev: 120B 0, 20B +1 (q11), Qwen 0.
- Held-out revised, partial: 120B +2 (h02, h15), 20B 0, Qwen 0.
Primary scores stay the frozen ones. The effect is a measurement artefact of how the model writes spaces inside names, not a difference in agent ability.

## From 22:58 on: tool results are logged
src/eval/run.py (not a frozen file) now appends every completed question to <out>/<slug>.steps.jsonl with the real tool calls and tool results, next to the unchanged checkpoint files. Run semantics, prompts, agent and checker are unchanged (FROZEN.txt: see 26.11 addendum, 43 tests pass). Runs made BEFORE this have no tool results; for them the Qwen dev q28 pass (grounded in that run's real results) cannot be re-derived from stored files and stays a documented historical limitation. The steps files contain only database query results, no keys.

הערה 26.11: sql_tools.py (קובץ קפוא) שונה בפרמטר אופציונלי חדש sanitize_binary (ברירת מחדל False, אין שינוי בהתנהגות כל הריצות הקודמות). ה-hash המקורי נשאר ב-FROZEN.txt עם הערת addendum ו-hash חדש. הריצה החדשה: `--variant baseline-sanitized --out eval_results/heldout_baseline_sanitized`.
