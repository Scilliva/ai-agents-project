"""Why does the week 5 planner fail, and which change fixes it?

The 2026-12-04 batch showed the planner failing in 26 of the 58 runs that
reached it, always with "Exceeded maximum output retries". This script runs
the planner ALONE (no agent loop, no tools) on the same questions, under a
few variants, and counts how often it returns a plan that passes
validate_plan.

Variants:
    current   the planner exactly as the app builds it (qwen2.5:7b, tool output)
    small     the same prompt and output on qwen3:4b-instruct
    native    qwen2.5:7b, but the JSON schema is sent as the response format
    prompted  qwen2.5:7b, the schema is put in the prompt and the reply parsed

Run from the repo root:
    python eval/planner_experiment.py
    python eval/planner_experiment.py --variants current small --repeat 2

Makes model calls. Writes artifacts/planner_experiment.json.
"""
from __future__ import annotations

import argparse
import json
import platform
import statistics
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pydantic_ai import Agent  # noqa: E402

from app import agents  # noqa: E402
from project.models import LARGE, SMALL, pydantic_ai_model  # noqa: E402

VARIANTS = ["current", "small", "native", "prompted"]
OUT = ROOT / "artifacts" / "planner_experiment.json"


def planner_questions(run_date: str | None) -> dict[str, str]:
    """Gold-set questions whose app runs reached agents.make_plan."""
    gold_file = ROOT / "artifacts" / "goldset.json"
    gold = {c["case_id"]: c
            for c in json.loads(gold_file.read_text(encoding="utf-8"))["cases"]}
    found: dict[str, str] = {}
    traces = ROOT / "artifacts" / "traces.jsonl"
    for line in traces.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        if (r.get("notes") or {}).get("source") != "app":
            continue
        if run_date and not r["conditions"]["run_date"].startswith(run_date):
            continue
        reached = any(s.get("name") == "agents.make_plan"
                      for s in r.get("steps", []))
        if reached and r["case_id"] in gold:
            found[r["case_id"]] = gold[r["case_id"]]["question"]
    return dict(sorted(found.items()))


def build(variant: str):
    """The planner agent for one variant, or None if this version of
    pydantic-ai does not offer that output mode."""
    if variant == "current":
        return agents.planner
    if variant == "small":
        return Agent(pydantic_ai_model(SMALL), output_type=agents.Plan,
                     retries=3, system_prompt=agents.PLANNER_PROMPT)
    try:
        if variant == "native":
            from pydantic_ai import NativeOutput
            output = NativeOutput(agents.Plan)
        else:
            from pydantic_ai import PromptedOutput
            output = PromptedOutput(agents.Plan)
    except ImportError:
        return None
    return Agent(pydantic_ai_model(LARGE), output_type=output,
                 retries=3, system_prompt=agents.PLANNER_PROMPT)


def model_of(variant: str) -> str:
    return SMALL.name if variant == "small" else LARGE.name


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--variants", nargs="+", default=VARIANTS,
                    choices=VARIANTS)
    ap.add_argument("--repeat", type=int, default=1)
    ap.add_argument("--run-date", default="2026-12-04",
                    help="take the questions from app runs on this date")
    args = ap.parse_args()

    questions = planner_questions(args.run_date)
    if not questions:
        print(f"No app run on {args.run_date} reached the planner.")
        return 1
    print(f"{len(questions)} questions reached the planner on "
          f"{args.run_date}; {args.repeat} attempt(s) each\n")

    results = []
    for variant in args.variants:
        agent = build(variant)
        if agent is None:
            print(f"{variant:<9} not available in this pydantic-ai version")
            continue
        for case_id, question in questions.items():
            for attempt in range(args.repeat):
                start = time.perf_counter()
                try:
                    plan = agent.run_sync(question).output
                    ok, problems = agents.validate_plan(plan)
                    result = "valid" if ok else "invalid"
                    detail = "; ".join(problems)
                except Exception as exc:  # we are measuring failures
                    result = "error"
                    detail = f"{type(exc).__name__}: {exc}"
                seconds = time.perf_counter() - start
                results.append({
                    "variant": variant, "model": model_of(variant),
                    "case_id": case_id, "attempt": attempt + 1,
                    "result": result, "seconds": round(seconds, 2),
                    "detail": detail[:300],
                })
                print(f"  {variant:<9} {case_id:<8} {result:<8} "
                      f"{seconds:6.1f} s")

    print(f"\n{'variant':<10}{'model':<20}{'valid':>7}{'invalid':>9}"
          f"{'error':>7}{'median s':>10}")
    print("-" * 63)
    summary = {}
    for variant in args.variants:
        rows = [r for r in results if r["variant"] == variant]
        if not rows:
            continue
        counts = {k: sum(r["result"] == k for r in rows)
                  for k in ("valid", "invalid", "error")}
        median = statistics.median(r["seconds"] for r in rows)
        summary[variant] = {**counts, "total": len(rows),
                            "median_seconds": round(median, 1),
                            "model": model_of(variant)}
        print(f"{variant:<10}{model_of(variant):<20}"
              f"{counts['valid']:>4}/{len(rows):<2}{counts['invalid']:>9}"
              f"{counts['error']:>7}{median:>10.1f}")

    OUT.write_text(json.dumps({
        "conditions": {
            "run_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "machine": f"{platform.system()} {platform.release()}, "
                       f"{platform.processor()}",
            "python": platform.python_version(),
            "questions_from": f"app runs on {args.run_date} that reached "
                              f"agents.make_plan",
            "repeat": args.repeat,
            "temperature": "server default (the app does not set one)",
        },
        "summary": summary,
        "results": results,
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nwritten to {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
