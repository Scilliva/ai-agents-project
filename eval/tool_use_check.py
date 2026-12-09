"""Does the agent search the handbook, and is its answer right?

The 2026-12-08 batch showed the agent using the expected tools on only
4 of 20 week 4 tool questions (T-01 to T-10): it answered from the three
passages memory recalled, which the pipeline appends under "What is
already known". This runs the full app on the ten T questions once and
reports, per question, the tools the agent called and whether the answer
contains the gold facts (the same check as eval/score.py).

Run from the repo root, before and after a change, with a label:
    python eval/tool_use_check.py --label before
    python eval/tool_use_check.py --label after
Makes model calls (about 5 minutes on CPU). Does not write traces; writes
artifacts/tool_use_check_<label>.json.
"""
from __future__ import annotations

import argparse
import json
import platform
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "eval"))

from app import pipeline  # noqa: E402
from score import load_gold  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--label", required=True)
    args = ap.parse_args()
    gold = load_gold()
    cases = sorted(cid for cid in gold if cid.startswith("T-"))

    rows = []
    for cid in cases:
        case = gold[cid]
        exp = case["expected"]
        trace = pipeline.handle(case["question"], case_id=cid,
                                unattended=True, persist=False)
        t = trace.model_dump()
        tools = []
        for step in t["steps"]:
            if step.get("name") == "agent.run_task":
                tools = list((step.get("detail") or {}).get("tool_calls") or [])
        text = (t.get("output") or "").lower()
        has_all = all(g.lower() in text for g in exp.get("gold_all", []))
        any_list = exp.get("gold_any", [])
        correct = has_all and (not any_list
                               or any(g.lower() in text for g in any_list))
        expected_tools = exp.get("expected_tools", [])
        used_expected = (set(expected_tools) <= set(tools)
                         and (bool(expected_tools) or not tools))
        rows.append({"case_id": cid, "route": t["notes"].get("route"),
                     "outcome": t["outcome"], "tools": tools,
                     "expected_tools": expected_tools,
                     "used_expected_tools": used_expected,
                     "answer_correct": correct,
                     "answer": (t.get("output") or "")[:300]})
        print(f"  {cid:<5} {t['outcome']:<8} route {str(rows[-1]['route']):<9}"
              f" tools {','.join(tools) or '-':<32} "
              f"{'RIGHT' if correct else 'wrong'}")

    searched = sum(bool(r["tools"]) for r in rows)
    used = sum(r["used_expected_tools"] for r in rows)
    right = sum(r["answer_correct"] for r in rows)
    print(f"\n[{args.label}] searched at all {searched}/{len(rows)}, "
          f"expected tools {used}/{len(rows)}, answers right {right}/{len(rows)}")
    out = ROOT / "artifacts" / f"tool_use_check_{args.label}.json"
    out.write_text(json.dumps({
        "conditions": {
            "label": args.label,
            "run_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "machine": f"{platform.system()} {platform.release()}, "
                       f"{platform.processor()}",
            "cases": "T-01 to T-10 from artifacts/goldset.json, once each, "
                     "unattended, full app"},
        "summary": {"searched": searched, "expected_tools": used,
                    "answers_right": right, "of": len(rows)},
        "rows": rows}, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"written to {out.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
