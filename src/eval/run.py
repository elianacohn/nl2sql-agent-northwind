"""CLI: run the evaluation set against one or more models (section 7 of the brief).

Usage (from the project root):
    python -m src.eval.run --model "openrouter/free-model-slug" \
        --base-url https://openrouter.ai/api/v1 --slug nemotron-free
    python -m src.eval.run --models-file models.json --out eval_results

models.json example:
[
  {"label": "Nemotron free (OpenRouter)", "model": "nvidia/...", "base_url": "https://openrouter.ai/api/v1", "slug": "nemotron-or"},
  {"label": "GPT-OSS 120B (Groq)", "model": "openai/gpt-oss-120b", "base_url": "https://api.groq.com/openai/v1", "slug": "gptoss-groq"}
]

Every run writes eval_results/<slug>.json. Results are real only when run
against live models with a valid API key in the environment (LLM_API_KEY or
OPENROUTER_API_KEY / GROQ_API_KEY).
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from ..agent import Agent
from ..prompts import BASELINE_PROMPT, SYSTEM_PROMPT
from ..tools.sql_tools import make_registry
from .harness import evaluate_model

QUESTIONS_PATH = Path(__file__).with_name("questions.json")


def load_questions(path: Path | None = None) -> list[dict]:
    return json.loads((path or QUESTIONS_PATH).read_text(encoding="utf-8"))


def run_one(spec: dict, questions: list[dict], out_dir: Path, sleep_s: float, variant: str = "v2") -> dict:
    import os

    final_path = out_dir / f"{spec['slug']}.json"
    if final_path.exists():
        # Never re-run a completed model: that would waste quota and
        # overwrite real evidence. To re-run, delete the JSON first.
        print(f"{spec['slug']}: final results exist, skipping (delete {final_path} to re-run)")
        summary = json.loads(final_path.read_text(encoding="utf-8"))
        summary["label"] = spec.get("label", spec["slug"])
        return summary

    v2 = variant == "v2"
    registry = make_registry(str(Path("data") / "northwind.db"), rich_schema=v2, sanitize_binary=(variant == "baseline-sanitized"))
    api_key = spec.get("api_key") or os.environ.get("LLM_API_KEY", "")

    steps_path = out_dir / f"{spec['slug']}.steps.jsonl"

    def _logging(agent: Agent) -> Agent:
        # Sidecar log of the real tool calls and results, so a stored score can
        # be re-checked independently. Run semantics and scoring are unchanged.
        orig = agent.ask

        def ask(question, *a, **kw):
            outcome = orig(question, *a, **kw)
            if not (outcome.error and (outcome.error == "rate_limit" or str(outcome.error).startswith("api_error"))):
                out_dir.mkdir(parents=True, exist_ok=True)
                with steps_path.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps({"question": question, "answer": outcome.answer,
                                         "steps": outcome.steps}, ensure_ascii=False, default=str) + "\n")
            return outcome
        agent.ask = ask
        return agent

    def factory() -> Agent:
        return _logging(Agent(
            registry=registry,
            api_key=api_key,
            base_url=spec["base_url"],
            model=spec["model"],
            system_prompt=SYSTEM_PROMPT if v2 else BASELINE_PROMPT,
            guards=v2,
            reasoning_effort="low" if (v2 and "gpt-oss" in spec["model"]) else None,
            rate_limit_retries=6,
        ))

    summary = evaluate_model(
        agent_factory=factory,
        questions=questions,
        db_path=str(Path("data") / "northwind.db"),
        out_dir=out_dir,
        model_slug=spec["slug"],
        sleep_s=sleep_s,
    )
    summary["label"] = spec.get("label", spec["slug"])
    return summary


def main() -> None:
    ap = argparse.ArgumentParser(description="Run the agent evaluation set.")
    ap.add_argument("--model", help="single model id (e.g. nvidia/nemotron-...:free)")
    ap.add_argument("--base-url", help="base URL for --model")
    ap.add_argument("--slug", default=None, help="file slug for --model results")
    ap.add_argument("--label", default=None, help="display label for --model")
    ap.add_argument("--models-file", help="JSON list of model specs (see docstring)")
    ap.add_argument("--out", default="eval_results", help="output directory")
    ap.add_argument("--variant", choices=["baseline", "baseline-sanitized", "v2"], default="v2",
                    help="baseline = original prompt/tools/no guards; v2 = revised agent")
    ap.add_argument("--questions", default=None, help="question file (default: dev set questions.json)")
    ap.add_argument("--sleep", type=float, default=4.0,
                    help="seconds between questions (respect free-tier RPM)")
    args = ap.parse_args()

    specs: list[dict] = []
    if args.models_file:
        specs = json.loads(Path(args.models_file).read_text(encoding="utf-8"))
    elif args.model and args.base_url:
        specs = [{
            "model": args.model,
            "base_url": args.base_url,
            "slug": args.slug or args.model.replace("/", "_"),
            "label": args.label or args.model,
        }]
    else:
        ap.error("pass --model with --base-url, or --models-file")

    questions = load_questions(Path(args.questions) if args.questions else None)
    print(f"Loaded {len(questions)} questions "
          f"({{}}).".format({c: sum(1 for q in questions if q['category'] == c)
                             for c in sorted({q['category'] for q in questions})}))
    out_dir = Path(args.out)
    summaries = [run_one(s, questions, out_dir, args.sleep, args.variant) for s in specs]

    print("\n=== summary ===")
    for s in summaries:
        if "stopped_at" in s:
            print(f"{s.get('label', '')} stopped at {s['stopped_at']} ({s['error'][:120]}); {s['n']} done. Re-run the same command to resume.")
            continue
        lo, hi = s["wilson95"]
        print(f"{s['label']}: {s['c']}/{s['n']}  p̂={s['p_hat']:.2f}  "
              f"Wilson95=[{lo:.2f}, {hi:.2f}]  requests={s['total_requests']}")
        for cat, v in s["by_category"].items():
            print(f"   {cat}: {v['c']}/{v['n']}")
    print(f"\nDetails written to {out_dir}/<slug>.json")


if __name__ == "__main__":
    main()
