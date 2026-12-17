"""Build the model-comparison chart from real eval_results/*.json files.

Usage (from the project root, after running src.eval.run for each model):
    python -m src.eval.chart --results-dir eval_results --out eval_results/chart.png

The chart shows p-hat per model with Wilson 95% error bars, per the brief
(section 8, report part 4). It reads ONLY real result files written by
src.eval.run - never hand-entered numbers.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--results-dir", default="eval_results")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    results_dir = Path(args.results_dir)
    files = sorted(results_dir.glob("*.json"))
    if not files:
        raise SystemExit(f"no result files in {results_dir} - run python -m src.eval.run first")

    labels, p_hats, lows, highs = [], [], [], []
    for f in files:
        d = json.loads(f.read_text(encoding="utf-8"))
        if "runs" not in d:
            continue
        labels.append(d.get("label") or d["model"])
        p_hats.append(d["p_hat"])
        lows.append(d["p_hat"] - d["wilson95"][0])
        highs.append(d["wilson95"][1] - d["p_hat"])
    if not labels:
        raise SystemExit("result files found but none look like eval output")

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    out = args.out or str(results_dir / "chart.png")
    fig, ax = plt.subplots(figsize=(7, 4))
    bars = ax.bar(labels, p_hats, yerr=[lows, highs], capsize=6, color=["#2563eb", "#059669", "#d97706"][: len(labels)])
    ax.set_ylim(0, 1)
    ax.set_ylabel("success rate (p-hat)")
    ax.set_title("Model comparison with Wilson 95% intervals")
    for bar, d_c, d_n in zip(bars, [json.loads(f.read_text(encoding='utf-8'))['c'] for f in files], [json.loads(f.read_text(encoding='utf-8'))['n'] for f in files]):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.03, f"{d_c}/{d_n}", ha="center")
    fig.tight_layout()
    fig.savefig(out, dpi=150)
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
