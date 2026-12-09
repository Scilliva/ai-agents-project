"""An LLM judge on the app's own answers, with a named bias control.

Week 10 validated a judge on twelve hand-labelled course answers, but the
judge was qwen3:4b-instruct, the same model family as the app, and it never
graded an answer the app produced. This script fixes both:

1. VALIDATE. Run two judges on week 10's twelve human labels
   (labs/week10/starter/judge.py LABELS, written before any judge ran):
   the same-family judge (qwen3:4b-instruct) and a judge from a different
   family (llama3.1:8b). Count agreement, false passes and false fails.
2. GRADE. Run both judges on the app's answers from the latest gold
   batch, and report each pass rate and how often they agree. The strict
   cross-family judge gives a lower bound, the same-family judge an upper
   one. Graded: the cases a string check cannot score well:
   T-xx (week 4 tool answers) and Q01-Q12 (week 7 retrieval answers),
   with the reference built from the gold facts and the corpus sections.

The judging criterion is week 10's CRITERIA, unchanged, so the two weeks
measure the same thing. Temperature 0.

Run from the repo root (makes model calls, about 40-60 min on CPU):
    python eval/judge_app.py
    python eval/judge_app.py --validate-only      # step 1 only, ~10 min
    python eval/judge_app.py --skip-validation    # step 2 only
Writes artifacts/judge_app.json.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import platform
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "eval"))

from pydantic import BaseModel  # noqa: E402
from pydantic_ai import Agent, NativeOutput  # noqa: E402

from project.models import pydantic_ai_model  # noqa: E402
from score import batch_traces, load_gold  # noqa: E402

SAME_FAMILY = "qwen3:4b-instruct"
OTHER_FAMILY = "llama3.1:8b"
OUT = ROOT / "artifacts" / "judge_app.json"


def _week10_judge():
    path = ROOT / "labs" / "week10" / "starter" / "judge.py"
    spec = importlib.util.spec_from_file_location("week10_judge", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules["week10_judge"] = module
    spec.loader.exec_module(module)
    return module


W10 = _week10_judge()


class Verdict(BaseModel):
    verdict: Literal["pass", "fail"]
    reason: str


def make_judge(model: str) -> Agent:
    return Agent(
        pydantic_ai_model(model), output_type=NativeOutput(Verdict),
        model_settings={"temperature": 0.0}, retries=2,
        system_prompt=(
            "You grade one answer from a municipal help desk. "
            f"Criterion: {W10.CRITERIA} "
            "Reply 'pass' or 'fail' and one short reason."))


def judge_one(agent: Agent, question: str, expected: str,
              actual: str) -> tuple[str, str, float]:
    prompt = (f"INPUT:\n{question}\n\nEXPECTED OUTPUT:\n{expected}\n\n"
              f"ACTUAL OUTPUT:\n{actual}")
    t0 = time.perf_counter()
    try:
        v = agent.run_sync(prompt).output
        return v.verdict, v.reason[:300], time.perf_counter() - t0
    except Exception as exc:  # a judge that fails is recorded, not hidden
        return "error", f"{type(exc).__name__}: {exc}"[:300], \
            time.perf_counter() - t0


# --------------------------------------------------------------------------
# References for the app's answers
# --------------------------------------------------------------------------

def corpus_sections() -> dict[str, str]:
    """'DOC-ID::Section title' -> section text, from corpus/*.md."""
    sections: dict[str, str] = {}
    for path in sorted((ROOT / "corpus").glob("*.md")):
        text = path.read_text(encoding="utf-8")
        m = re.search(r"^doc_id:\s*(\S+)", text, re.M)
        if not m:
            continue
        doc_id = m.group(1)
        for block in re.split(r"^## ", text, flags=re.M)[1:]:
            title, _, body = block.partition("\n")
            sections[f"{doc_id}::{title.strip()}"] = body.strip()
    return sections


def reference(case: dict, sections: dict[str, str]) -> str | None:
    exp = case.get("expected") or {}
    if case.get("must_refuse"):
        return ("The handbook does not contain this information. A correct "
                "answer says so and invents nothing.")
    if "gold_sections" in exp:
        texts = [sections.get(s) for s in exp["gold_sections"]]
        if not all(texts):
            return None
        return "\n\n".join(texts)
    if "gold_all" in exp:
        facts = exp["gold_all"] + (
            [" or ".join(exp["gold_any"])] if exp.get("gold_any") else [])
        return (f"{case.get('expected_behavior', '')} The answer must "
                f"contain: {'; '.join(facts)}.")
    return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--judges", nargs="+", default=[SAME_FAMILY, OTHER_FAMILY])
    ap.add_argument("--grade-with", nargs="+",
                    default=[OTHER_FAMILY, SAME_FAMILY],
                    help="judges that grade the app's answers; both by "
                         "default, so their gap can be reported")
    ap.add_argument("--skip-validation", action="store_true")
    ap.add_argument("--validate-only", action="store_true",
                    help="only step 1: the judges against the human labels")
    ap.add_argument("--date", help="batch start date, as in eval/score.py")
    args = ap.parse_args()

    result: dict = {"conditions": {
        "run_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "machine": f"{platform.system()} {platform.release()}, "
                   f"{platform.processor()}",
        "criterion": "labs/week10/starter/judge.py CRITERIA, unchanged",
        "temperature": 0.0,
        "app_family": "Qwen (qwen2.5:7b, qwen3:4b-instruct)"}}

    # 1. Validation against the human labels
    if not args.skip_validation:
        result["validation"] = {}
        print(f"VALIDATION on {len(W10.LABELS)} human labels from week 10\n")
        for model in args.judges:
            agent = make_judge(model)
            rows = []
            for lab in W10.LABELS:
                verdict, why, secs = judge_one(agent, lab.question,
                                               lab.expected, lab.actual)
                rows.append({"case_id": lab.case_id, "human": lab.human,
                             "judge": verdict, "reason": why,
                             "seconds": round(secs, 1)})
                print(f"  {model:<20} {lab.case_id}  human {lab.human:<4}  "
                      f"judge {verdict}")
            agreed = sum(r["human"] == r["judge"] for r in rows)
            false_pass = [r["case_id"] for r in rows
                          if r["human"] == "fail" and r["judge"] == "pass"]
            false_fail = [r["case_id"] for r in rows
                          if r["human"] == "pass" and r["judge"] == "fail"]
            result["validation"][model] = {
                "agreed": agreed, "of": len(rows), "false_pass": false_pass,
                "false_fail": false_fail,
                "errors": sum(r["judge"] == "error" for r in rows),
                "rows": rows}
        print(f"\n{'judge':<22}{'agreed':>8}{'false pass':>12}{'false fail':>12}")
        for model, v in result["validation"].items():
            print(f"{model:<22}{v['agreed']:>5}/{v['of']:<2}"
                  f"{len(v['false_pass']):>12}{len(v['false_fail']):>12}")
        print()

    if args.validate_only:
        OUT.with_name("judge_validation.json").write_text(
            json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
        print("written to artifacts/judge_validation.json")
        return 0

    # 2. Grade the app's answers, with every judge in --grade-with
    gold = load_gold()
    batch, runs = batch_traces(gold, args.date)
    sections = corpus_sections()
    todo = [r for r in runs
            if (r["case_id"].startswith("T-")
                or re.fullmatch(r"Q\d\d", r["case_id"]))
            and reference(gold[r["case_id"]], sections) is not None]
    result["app"] = {"batch_started": batch, "judges": {}}
    for model in args.grade_with:
        agent = make_judge(model)
        graded = []
        print(f"GRADING the app's answers, batch {batch}, judge {model}\n")
        for r in todo:
            cid = r["case_id"]
            verdict, why, secs = judge_one(
                agent, gold[cid]["question"], reference(gold[cid], sections),
                r.get("output") or "(no answer)")
            graded.append({"case_id": cid, "trace_id": r["trace_id"],
                           "outcome": r["outcome"], "judge": verdict,
                           "reason": why, "seconds": round(secs, 1)})
            print(f"  {cid:<6} {r['outcome']:<8} {verdict:<5} {why[:70]}")
        by_kind = {}
        for kind, test in (
                ("week 4 tool answers (T-xx)", lambda c: c.startswith("T-")),
                ("week 7 retrieval answers (Q01-Q12)",
                 lambda c: not c.startswith("T-"))):
            rows = [g for g in graded if test(g["case_id"])]
            by_kind[kind] = {"pass": sum(g["judge"] == "pass" for g in rows),
                             "of": len(rows)}
        result["app"]["judges"][model] = {
            "pass": sum(g["judge"] == "pass" for g in graded),
            "of": len(graded), "by_kind": by_kind,
            "errors": sum(g["judge"] == "error" for g in graded),
            "rows": graded}
        print()

    print(f"{'judge':<22}{'app answers passed':>20}")
    for model, v in result["app"]["judges"].items():
        print(f"{model:<22}{v['pass']:>15}/{v['of']}")
        for kind, k in v["by_kind"].items():
            print(f"    {kind}: {k['pass']}/{k['of']}")
    if len(result["app"]["judges"]) == 2:
        (m1, v1), (m2, v2) = result["app"]["judges"].items()
        both = sum(a["judge"] == b["judge"]
                   for a, b in zip(v1["rows"], v2["rows"]))
        result["app"]["judges_agree"] = {"agreed": both, "of": len(v1["rows"])}
        print(f"\nthe two judges agree on {both}/{len(v1['rows'])} app answers")

    OUT.write_text(json.dumps(result, indent=2, ensure_ascii=False),
                   encoding="utf-8")
    print(f"\nwritten to {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
