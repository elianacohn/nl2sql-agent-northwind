# Revision worklog (in progress, 24.11.2026)
Baseline files untouched: eval_results/gpt-oss-*-groq.json (+ .rescored.json = same answers, fixed oracle).
New evaluations: eval_results/v2_dev/ (revised agent, dev set). Held-out set: src/eval/questions_heldout.json (26 new questions, not yet run).
Free tier limit found: 200,000 tokens/day per model (rolling), 8,000 tokens/min. A full 34-question run costs about 140k tokens.
Resume a stopped run with the same command; checkpoints are kept.

## Results so far (20B, Groq free tier)
- Original baseline 21/34 (as scored then); same stored answers with fixed oracle: 25/34.
- Revised agent iteration 1 (dev set): 30/34 (31/34 after a rounding-tolerance oracle fix), 105k tokens.
- Iteration 2 = iteration 1 + prompt line (copy names exactly, digits for counts). Held-out run in progress: eval_results/heldout_v2.
- 120B daily token cap (200k) was exhausted at 15/34 of the first revised run; its partial files are in eval_results/prelim_discarded_toolformat (older tool format, not used in claims).

- Added guard: malformed tool-call JSON (provider 400) is re-sampled up to twice instead of failing the question (seen on 20B at held-out h10).

- Bug fixed: guard nudge text was counted as evidence on the second grounding check (found by unit test). Iteration-1 dev run affected only q07. Held-out partial (h01-h09) discarded; held-out must be re-run with the final code. Final-code dev run on both models also pending (TPD budgets).

- 24.11 08:45 UI polish: model row on top, theme.py, hidden stale table, readable write-approval text (screenshots in /downloads/shots, not packaged). Frozen eval files: eval_results/FROZEN.txt. Qwen3.8-27B final-code dev run in eval_results/v2_final (resumable, ~7k tokens/question).
- 08:55 qwen v2_final dev run at 16/34 (checkpoint eval_results/v2_final/qwen38-27b-groq.partial.json). ~1 question per 1-2 min due to 8k TPM.
- 09:25 qwen v2_final dev: 27/34 done (23 ok), stopped by qwen daily TPD cap (198,775/200,000 used). 7 questions (q28-q34) remain, resume next day. Failures so far: q02,q07,q23,q24 (see partial file). NOTE guard limitation: q23 percent values computed by model were not flagged.

## TODO list for next runs (24.11 09:30)
1. Finish qwen dev run (q28-q34) next morning; gpt-oss-20b/120B final-code dev runs after their buckets recover; then held-out: baseline and v2 for each model (separate dirs eval_results/heldout_baseline, heldout_v2_final). Oracle/held-out frozen (FROZEN.txt).
2. Report: report/build_report2.py = new Chrome/Noto layout (currently still the OLD content, 4 pages). Rewrite content with final numbers (baseline as scored, baseline re-scored, revised dev, held-out, 3 models, McNemar paired, honest limits, guard limits), new UI screenshots (evidence/ui), regenerate chart with 3 models (src/eval/chart.py), fit 3 pages max, replace report.pdf.
3. Landing page (landing/index.html), handoff docs (docs/*), presentation deck (presentations skill), short demo video re-record of the new UI (optional, must stay 3-5 min and genuine). Inspect all pixels.
4. Re-run 43 tests, rebuild zip, publish a new File generation ONLY as private File (no public sharing).

- 24.11 15:50-16:03 final-code dev runs (eval_results/v2_final): gpt-oss-20b stopped at q21 by 20B TPD cap (20 done); gpt-oss-120b stopped at q25 by cap (24 done); qwen at 27/34. All resumable from checkpoints; held-out not yet run.
- 24.11 17:20 draft deck (docs/deck_build.py), landing page rebuilt (landing/index.html + static/css/landing.css), docs/09-status-and-next-steps.md. Deck and landing show partial evals labelled pending.
- 17:24 landing grounding-card wording qualified; mobile width (390px) render checked OK.
- 19:08 report draft regenerated (3 pages, results marked partial/pending, numbers pulled from JSON); report still shows older UI screenshots; deck per-slide full-size QA done (8 slides at 90dpi, slide 4 crop fixed); landing wording persisted.
- 19:10 report: replaced old UI screenshot with mock-labelled current UI crops; old live screenshots labelled as earlier build; demo video described as earlier build.

- 24.11 22:30-22:53 final-code dev runs COMPLETE (eval_results/v2_final): 120B 32/34, 20B 30/34, Qwen 30/34 (frozen scoring; hashes verified). q26 (120B) failed only on the checker phrase list (answer was a correct refusal with no tool call): report as sensitivity line, frozen scoring unchanged.
- Held-out revised (eval_results/heldout_v2_final), partial, capped: 120B 15/26, 20B 7/26, Qwen 13/26. Held-out baseline runs (--variant baseline, eval_results/heldout_baseline) not started.
- 22:55 POST-HOC finding (does not change frozen scoring): models sometimes emit U+202F (narrow no-break space) inside names, e.g. "Dairy Products", so the exact-string check fails a visibly correct answer. src/eval/sensitivity.py re-checks stored answers with whitespace normalised (no model call, same frozen checker). Effects: original baseline 120B 22->26, 20B 21->25; revised dev 120B 32->32, 20B 30->31, Qwen 30->29 (q28 flips the other way); held-out partial 120B 8/15 -> 10/15. Report primary frozen numbers first, this as a separate sensitivity line. Held-out revised so far: 120B 8/15 primary (real wrong values at h05 1351 vs 1352 and h14 448M vs 3.28M; h06 gave CustomerID BSBEV instead of company name; h11 gave Hebrew transliterated names; h01 correct 93 but no SELECT was run), 20B 6/7, Qwen 13/13.
- 22:58 run.py now writes <slug>.steps.jsonl sidecar (tool results). Earlier runs lack it (Qwen dev q28 limitation documented in docs/10-reproducibility.md).
- 23:39 held-out revised partial: 120B 16/26, 20B ~10/26, Qwen 13/26; steps sidecar confirmed writing. Wakes 00:30 and 08:45.
- 01:05 held-out revised partial (primary, internal): 120B 12/19, 20B 11/14, Qwen 14/15. Capped again. Baselines not started.
- 04:47 held-out REVISED (final code, primary frozen scoring, no tuning): 120B 17/26 [0.46,0.81] (normal 7/12, edge 6/8, unanswerable 2/4, refusal 2/2); 20B 21/26 [0.62,0.91] (10/12, 7/8, 2/4, 2/2); Qwen partial 17/19 (19 of 26 run, capped). Whitespace-only sensitivity (separate): 120B 17 -> 19 (h02, h15), 20B no change. Held-out baselines not yet run (capped). Dev 32/34 vs held-out 17/26 for 120B: dev gains did NOT fully transfer; do not present dev as generalization.
- 25.11 13:35 required-material refresh: report (3 pages), deck slides 6-8, landing results table and docs/09 updated to the complete dev (34, tuned) and held-out (26, not tuned; Qwen 22/26 partial) numbers. Course PDF (section 7, p.6): no accuracy threshold; min 30 questions, code success rule, >=2 models, c/R + Wilson, overlap interpretation, failure analysis, budget. Held-out is supplementary (26 < 30), never merged with the 34.
- 25.11 13:50-14:00: Qwen held-out final 23/26 [0.71,0.96] (normal 12/12, edge 6/8, unanswerable 3/4, refusal 2/2; failures h14, h19, h23). Added display-only rounding of float cells in the results table (src/ui/app.py display_rows, CSV and agent steps keep raw values; tests/test_ui_display.py). Recorded 4 real live interactions against gpt-oss-20b (screenshot frames at 5 per second, evidence in landing video). Narrated video assembled from those frames and 7 TTS clips (118 s); edited pace, not a continuous screen recording. Playback checked in Chrome via the landing page.
- 26.11 16:25-17:24 baseline-sanitized held-out (separate dir eval_results/heldout_baseline_sanitized, all 3 models, 26 q each, free quota, no tuning): 120B 17/26, 20B 19/26, Qwen 23/26. Paired McNemar vs revised held-out: p=1.00, 0.73, 1.00 (no significant difference). Original baseline held-out is not scored: it fails with 413 at h02 (binary sample rows, ~74k tokens vs 8k TPM); h01 original partial is superseded and unused. Code change: make_registry(sanitize_binary=...) and run.py --variant baseline-sanitized (default behaviors unchanged; 48 tests pass).
