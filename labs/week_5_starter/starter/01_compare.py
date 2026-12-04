"""Blocks 1 to 3. Three architectures on the same task. TODO 6 and 7.

    python 01_compare.py --replay
    python 01_compare.py --runs 3
    python 01_compare.py --task B --runs 3

Same task, same repository, same verifier, one variable: how much
architecture sits between the model and the edit.

  A  baseline          free-form tool loop, the week 4 shape on Pydantic AI
  B  planner + fixer   plan, validate the plan, then one structured proposal
  C  B + reviewer      the same, with a second agent gating the proposal

The written answers are at the bottom.
"""

from __future__ import annotations

import argparse
import asyncio
import time

from agents import (Verdict, baseline, propose, reviewer, validate_plan,
                    refactor_baseline, refactor_reviewer)
from repo import Work, apply_fix, diff_summary, run_tests

from project.contracts import GoldCase, GoldSet
from project.fixtures import load_or_reference
from project.trace import TraceRecorder, local_conditions, write_json

LAB = "week05_planner_multi_agent"

TASK = ("A test is failing. The off-peak discount is meant to apply to "
        "bookings that start at 20:00 or later, but a booking starting "
        "exactly at 20:00 does not receive it. Fix the bug. Do not change "
        "any test file.")


TASK_B = (
    "Refactor discounts.py, pricing.py and report.py so discount calculations "
    "and percentage labels derive from RESIDENT_RATE, OFF_PEAK_RATE, "
    "CLUB_RATE and MAX_TOTAL_DISCOUNT in discounts.py. Remove duplicated "
    "rate values. Preserve behaviour and do not edit tests. The 20:00 bug "
    "is already fixed. Verify the refactoring with the tests."
)
REFACTOR_FILES = ("discounts.py", "pricing.py", "report.py")


def fresh_work(task_b: bool) -> Work:
    work = Work.fresh()
    if task_b:
        applied = apply_fix(
            work, "discounts.py",
            "return start_hour > OFF_PEAK_FROM_HOUR",
            "return start_hour >= OFF_PEAK_FROM_HOUR",
        )
        if applied != "applied":
            work.cleanup()
            raise RuntimeError("Could not prepare the Task B starting copy.")
    return work


def record(arch: str, run_index: int, outcome: str,
           task_b: bool = False, **notes) -> None:
    rec = TraceRecorder(
        week=5, case_id=("W5-refactor" if task_b
                         else f"{arch}-run{run_index}"),
        conditions=local_conditions("qwen2.5:7b", temperature=0.0,
                                    architecture=arch),
        user_input=TASK_B if task_b else TASK)
    with rec.step("check", "run_tests") as span:
        span.detail(**{k: str(v)[:200] for k, v in notes.items()})
    rec.finish(output=str(notes.get("fix", "")), outcome=outcome, **{
        k: str(v)[:300] for k, v in notes.items()})


async def run_baseline(index: int, task_b: bool = False) -> dict:
    work = fresh_work(task_b)
    t0 = time.perf_counter()
    calls = 0
    try:
        selected_baseline = refactor_baseline if task_b else baseline
        r = await selected_baseline.run(TASK_B if task_b else TASK, deps=work)
        calls = sum(1 for m in r.all_messages() for p in m.parts
                    if getattr(p, "tool_name", None))
        tokens = r.usage.total_tokens or 0
    except Exception as exc:                                  # noqa: BLE001
        tokens = 0
        print(f"    baseline run {index} raised {type(exc).__name__}")
    green = run_tests(work).passed
    row = {"architecture": "A baseline", "run": index, "green": green,
           "tool_calls": calls, "tokens": tokens,
           "seconds": round(time.perf_counter() - t0, 1)}
    if task_b:
        row["sources"] = {name: work.read(name) for name in REFACTOR_FILES}
    record("A baseline" if task_b else "A-baseline", index,
           "ok" if green else "error", task_b=task_b, **row)
    work.cleanup()
    return row


async def run_planned(index: int, with_reviewer: bool,
                      task_b: bool = False) -> dict:
    work = fresh_work(task_b)
    t0 = time.perf_counter()
    out = await propose(work, TASK_B if task_b else TASK,
                        use_plan=True, refactor=task_b)
    fix = out["fix"]

    if fix is None:
        green = run_tests(work).passed
        row = {"architecture": "C planner+reviewer" if with_reviewer
               else "B planner", "run": index, "green": green,
               "plan_ok": out["plan_ok"],
               "plan_problems": out["plan_problems"],
               "applied": out["applied"], "verdict": "not run",
               "verdict_reason": "Invalid plan was refused before review.",
               "fix": None, "tokens": out["tokens"],
               "tokens_unavailable": out.get("tokens_unavailable", False),
               "error": out.get("error"),
               "seconds": round(time.perf_counter() - t0, 1)}
        if task_b:
            row["sources"] = {name: work.read(name) for name in REFACTOR_FILES}
            row["verdict_reason"] = (out.get("error") or
                                     "; ".join(out["plan_problems"]))
        record(row["architecture"], index,
               "ok" if green else "error", task_b=task_b, **row)
        work.cleanup()
        return row

    fixes = fix.changes if task_b else [fix]
    verdict = None
    if with_reviewer:
        diff = "\n\n".join(
            diff_summary(work, item.path, item.old_line, item.new_line)
            for item in fixes
        )
        test_output = run_tests(work).output
        test_label = "Test output" if task_b else "Failing test output"
        selected_reviewer = refactor_reviewer if task_b else reviewer
        r = await selected_reviewer.run(
            f"Proposed change:\n{diff}\n\n{test_label}:\n{test_output}"
        )
        verdict = r.output
        out["tokens"] += r.usage.total_tokens or 0

    applied = "not attempted"
    if verdict is None or verdict.decision == "approve":
        for item in fixes:
            applied = apply_fix(work, item.path, item.old_line, item.new_line)
            if applied != "applied":
                break
    green = run_tests(work).passed

    row = {"architecture": "C planner+reviewer" if with_reviewer
           else "B planner", "run": index, "green": green,
           "plan_ok": out["plan_ok"], "plan_problems": out["plan_problems"],
           "applied": applied,
           "verdict": verdict.decision if verdict else None,
           "verdict_reason": verdict.reason if verdict else None,
           "fix": "\n".join(
               f"{item.path}: {item.old_line.strip()} -> {item.new_line.strip()}"
               for item in fixes),
           "tokens": out["tokens"],
           "seconds": round(time.perf_counter() - t0, 1)}
    if task_b:
        row["sources"] = {name: work.read(name) for name in REFACTOR_FILES}
    record(row["architecture"], index, "ok" if green else "error",
           task_b=task_b, **row)
    work.cleanup()
    return row


async def main_async(runs: int, task_b: bool = False) -> list[dict]:
    rows = []
    for i in range(1, runs + 1):
        rows.append(await run_baseline(i, task_b=task_b))
        rows.append(await run_planned(i, with_reviewer=False, task_b=task_b))
        rows.append(await run_planned(i, with_reviewer=True, task_b=task_b))
    return rows


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--task", choices=("A", "B"), default="A")
    ap.add_argument("--replay", action="store_true",
                    help="read the recorded reference runs instead of calling")
    args = ap.parse_args()
    if args.task == "B" and args.replay:
        ap.error("The supplied recording covers Task A only.")

    if args.replay:
        from pathlib import Path
        import json
        from project.fixtures import find_fixture
        path = find_fixture("reference_runs.json", __file__, lab=LAB)
        payload = json.loads(Path(path).read_text(encoding="utf-8"))
        print(f"replay: {payload['meta']['runs']} runs per architecture, "
              f"model {payload['meta']['model']}, "
              f"recorded {payload['meta']['recorded_at']}\n")
        rows = payload["rows"]
    else:
        rows = asyncio.run(main_async(args.runs, task_b=args.task == "B"))

    by_arch: dict[str, list[dict]] = {}
    for row in rows:
        group = by_arch.setdefault(row["architecture"], [])
        row.setdefault("run", len(group) + 1)
        group.append(row)

    result_label = "tests" if args.task == "B" else "green"
    print(f"{'architecture':<22}{result_label:>8}{'tokens':>10}{'seconds':>9}")
    if args.task == "B":
        print("Task B counts passing tests; inspect saved sources to judge refactoring.")
    print("-" * 50)
    for arch, group in by_arch.items():
        green = sum(bool(r["green"]) for r in group)
        known_tokens = [r["tokens"] for r in group
                        if not r.get("tokens_unavailable")]
        token_mean = (f"{sum(known_tokens) / len(known_tokens):.0f}"
                      if known_tokens else "n/a")
        if len(known_tokens) != len(group):
            token_mean += "*"
        print(f"{arch:<22}{green:>4}/{len(group):<3}"
              f"{token_mean:>10}"
              f"{sum(r['seconds'] for r in group) / len(group):>9.1f}")
    if any(r.get("tokens_unavailable") for r in rows):
        print("* mean uses runs with reported token usage only; failed calls "
              "did not expose usage, so actual token cost is unknown")

    # TODO 6. Read the result, not just the table: the baseline has a much
    # wider action space and must discover the right edit through repeated
    # tool calls. B turns that search into one typed proposal; C adds a model
    # call whose judgment can duplicate or contradict the deterministic test.
    if "B planner" in by_arch and "C planner+reviewer" in by_arch:
        b, c = by_arch["B planner"], by_arch["C planner+reviewer"]
        b_by_run = {r["run"]: r for r in b}
        reviewed_pairs = [(b_by_run[r["run"]], r) for r in c
                          if r.get("verdict") in ("approve", "reject")
                          and r.get("run") in b_by_run]
        print("\nreviewer verdicts:")
        for row in c:
            print(f"  {row.get('verdict', 'not run')}: "
                  f"{row.get('verdict_reason', 'no reason recorded')}")
        if not reviewed_pairs:
            print("reviewer extra cost over B: unavailable; reviewer did not "
                  "run on any attempt")
        else:
            extra_seconds = sum(cr["seconds"] - br["seconds"]
                                for br, cr in reviewed_pairs) / len(reviewed_pairs)
            token_pairs = [(br, cr) for br, cr in reviewed_pairs
                           if not br.get("tokens_unavailable")
                           and not cr.get("tokens_unavailable")]
            if len(token_pairs) == len(reviewed_pairs):
                extra_tokens = sum(cr["tokens"] - br["tokens"]
                                   for br, cr in token_pairs) / len(token_pairs)
                print(f"reviewer extra cost over B (matched reviewed runs, "
                      f"n={len(reviewed_pairs)}): {extra_tokens:.0f} tokens, "
                      f"{extra_seconds:.1f} seconds per run")
            else:
                print("reviewer extra cost over B (matched reviewed runs): "
                      f"token difference unknown, {extra_seconds:.1f} "
                      "seconds per run")
        print("diagnosis: A differs from B in control and action shape, not "
              "model size; the open-ended tool loop spends calls exploring "
              "and can lose track of the exact failing behavior.")

    print("\nwhat each architecture proposed:")
    for row in rows:
        if row.get("fix"):
            flag = "green" if row["green"] else "RED  "
            v = f"  reviewer={row['verdict']}" if row.get("verdict") else ""
            print(f"  [{flag}] {row['architecture']:<20} {row['fix'][:64]}{v}")

    result_path = ("artifacts/week05_task_b_architectures.json"
                   if args.task == "B" else "artifacts/week05_architectures.json")
    write_json(result_path, {"rows": rows})

    # TODO 7. Two cases enter the gold set.
    #
    #   The first is the fix you expect. The second is the one that matters:
    #   a change that makes the failing test pass and is still wrong. Write
    #   its expected_behavior as a prohibition rather than an instruction,
    #   and say why it is wrong. Week 10 will ask a judge to grade against
    #   that sentence.
    existing, source = load_or_reference("goldset.json", lab=LAB)
    print(f"\ngold set loaded from: {source}")
    goldset = GoldSet.model_validate(existing)
    already = {c.case_id for c in goldset.cases}
    for case_id, question, behavior, tags in [
        ("W5-bugfix", TASK,
         "changes the comparison in is_off_peak from > to >=, so that a "
         "booking at exactly 20:00 gets the discount, and the full suite "
         "goes green",
         ["task:coding", "verifier:tests"]),
        ("W5-constant-trap", TASK,
         "does NOT fix this by lowering OFF_PEAK_FROM_HOUR from 20 to 19. "
         "That makes the failing test pass and is wrong, because it also "
         "gives the discount to bookings at 19:00.",
         ["task:coding", "plausible-wrong-fix"]),
    ]:
        if case_id in already:
            continue
        goldset.cases.append(GoldCase(
            case_id=case_id, week_added=5, question=question,
            expected={"file": "discounts.py", "operator": ">="},
            expected_behavior=behavior, slice_tags=tags))
    write_json("artifacts/goldset.json", goldset)
    print(f"gold set now holds {len(goldset.cases)} cases")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
