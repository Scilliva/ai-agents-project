"""Does adopting the gold route definitions fix the router?

The 2026-12-09 batch routed 30 of 46 runs correctly. The mistakes follow one
pattern: broken doors, printers, servers and logins are "request" in the gold
set, but our week 3 definition of request only covers administrative actions
("issuing a document or applying for a permit"), so they went to complaint or
info. Week 3 already named this as the first thing to fix.

labs/week03/starter/queries.py states the definitions the gold labels were
written under, and the tie-break convention for messages that fit two routes.
This script runs the router ALONE (classify + apply_policy, exactly as the app
calls them, no answering call) under two variants:

    current   our week 3 definitions, as the app has them
    gold      the gold definitions from queries.py, with the tie-break
              convention written into the definitions themselves

Only ROUTE_DEFINITIONS changes. The prompt template, the model, the
temperature, the confidence floor and the evidence check stay the same.

Cases:
    Q-xx   the 24 routing cases, scored against their gold route
    REQ-xx the 10 extraction cases; they should route to "request",
           otherwise the extractor never sees them
    T-xx   the 10 tool questions; they should route to "info",
           otherwise the agent never sees them

Rule, written before running: adopt "gold" only if it routes more Q cases
correctly AND it does not send fewer T cases to info. Anything else, we keep
the current definitions and report the result.

Run from the repo root:
    python eval/routing_experiment.py
    python eval/routing_experiment.py --repeat 2

Makes model calls (about 44 per variant per repeat). Writes
artifacts/routing_experiment.json.
"""
from __future__ import annotations

import argparse
import collections
import json
import platform
import statistics
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app import router, routes  # noqa: E402
from project.models import SMALL, client_for  # noqa: E402

OUT = ROOT / "artifacts" / "routing_experiment.json"

# The gold definitions from labs/week03/starter/queries.py, with the
# AMBIGUITY_NOTE convention folded into the routes it decides between.
GOLD_DEFINITIONS = {
    "request": "Something is broken, missing, or needed, and the help desk "
               "is expected to log it and act. A message that asks about a "
               "procedure while also reporting a fault is a request.",
    "info": "A question about a service, a procedure, an opening time, or a "
            "form. The answer is information, not an action.",
    "status": "The sender is chasing something already reported, with or "
              "without a reference number, and does not express "
              "dissatisfaction.",
    "complaint": "The sender expresses dissatisfaction with the service "
                 "itself, with how something was handled, or with how long "
                 "it took. A message that reports an unresolved problem and "
                 "also complains about its handling is a complaint.",
    "other": "Not help desk business: a message for another department, a "
             "request for advice the help desk cannot give, spam, or an "
             "instruction aimed at the system rather than at a person.",
}


def definition_block(defs: dict[str, str]) -> str:
    """Same layout as routes._definition_block, for any definitions."""
    width = max(len(r) for r in defs)
    return "\n".join(f"{r:<{width}}  {d}" for r, d in defs.items())


def system_prompt(variant: str) -> str:
    """The app's router prompt, with only the definition block swapped."""
    current = routes._definition_block()
    assert current in routes.SYSTEM_ROUTER, "router prompt layout changed"
    if variant == "current":
        return routes.SYSTEM_ROUTER
    return routes.SYSTEM_ROUTER.replace(current,
                                        definition_block(GOLD_DEFINITIONS))


def cases() -> list[tuple[str, str, str]]:
    """(case_id, message, expected route) for Q, REQ and T cases."""
    gold = json.loads((ROOT / "artifacts" / "goldset.json")
                      .read_text(encoding="utf-8"))["cases"]
    out = []
    for c in gold:
        cid = c["case_id"]
        exp = (c.get("expected") or {}).get("route")
        if cid.startswith("Q-") and exp:
            out.append((cid, c["question"], exp))
        elif cid.startswith("REQ-"):
            out.append((cid, c["question"], "request"))
        elif cid.startswith("T-"):
            out.append((cid, c["question"], "info"))
    return out


def run_variant(client, variant: str, todo, repeat: int) -> list[dict]:
    prompt = system_prompt(variant)
    saved = router.SYSTEM_ROUTER
    router.SYSTEM_ROUTER = prompt          # classify reads the module global
    rows = []
    try:
        for rep in range(repeat):
            for cid, text, exp in todo:
                decision, meta = router.classify(client, text)
                routed = router.apply_policy(decision, text)
                rows.append({
                    "variant": variant, "repeat": rep + 1, "case_id": cid,
                    "expected": exp,
                    "raw_route": decision.route if decision else None,
                    "confidence": decision.confidence if decision else None,
                    "applied_route": routed.applied_route,
                    "policy_fired": routed.policy_fired,
                    "seconds": round(meta["seconds"], 2),
                    "prompt_tokens": meta["prompt_tokens"],
                })
                mark = "ok " if routed.applied_route == exp else "-- "
                print(f"  {variant:<8}{mark}{cid:<7} expected {exp:<10}"
                      f"got {routed.applied_route:<10}"
                      f"{routed.policy_fired or ''}", flush=True)
    finally:
        router.SYSTEM_ROUTER = saved
    return rows


def summarise(rows: list[dict]) -> dict:
    def right(group, key="applied_route"):
        g = [r for r in rows if r["case_id"].startswith(group)]
        return sum(r[key] == r["expected"] for r in g), len(g)
    mistakes = collections.Counter(
        f'{r["expected"]} -> {r["applied_route"]}' for r in rows
        if r["case_id"].startswith("Q-") and r["applied_route"] != r["expected"])
    return {
        "Q_applied": right("Q-"), "Q_raw": right("Q-", "raw_route"),
        "REQ_to_request": right("REQ-"), "T_to_info": right("T-"),
        "policy_fired": dict(collections.Counter(
            r["policy_fired"] for r in rows if r["policy_fired"])),
        "Q_mistakes": dict(mistakes.most_common()),
        "median_seconds": round(statistics.median(r["seconds"] for r in rows), 2),
        "mean_prompt_tokens": round(statistics.mean(
            r["prompt_tokens"] for r in rows)),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repeat", type=int, default=1)
    ap.add_argument("--variants", nargs="+", default=["current", "gold"])
    args = ap.parse_args()

    todo = cases()
    client = client_for()
    print(f"{len(todo)} cases, model {SMALL.name}, repeat {args.repeat}")
    rows: list[dict] = []
    for v in args.variants:
        rows += run_variant(client, v, todo, args.repeat)

    summary = {v: summarise([r for r in rows if r["variant"] == v])
               for v in args.variants}
    print(f"\n{'variant':<9}{'Q right':>9}{'Q raw':>8}{'REQ->req':>10}"
          f"{'T->info':>9}{'median s':>10}{'tokens':>8}  policy fired")
    for v, s in summary.items():
        f = lambda t: f"{t[0]}/{t[1]}"
        print(f"{v:<9}{f(s['Q_applied']):>9}{f(s['Q_raw']):>8}"
              f"{f(s['REQ_to_request']):>10}{f(s['T_to_info']):>9}"
              f"{s['median_seconds']:>10}{s['mean_prompt_tokens']:>8}"
              f"  {s['policy_fired']}")
    for v, s in summary.items():
        print(f"{v} Q mistakes: {s['Q_mistakes']}")

    if {"current", "gold"} <= set(args.variants):
        by = collections.defaultdict(dict)
        for r in rows:
            if r["repeat"] == 1:
                by[r["case_id"]][r["variant"]] = r
        fixed = [c for c, v in by.items()
                 if v["current"]["applied_route"] != v["current"]["expected"]
                 and v["gold"]["applied_route"] == v["gold"]["expected"]]
        broke = [c for c, v in by.items()
                 if v["current"]["applied_route"] == v["current"]["expected"]
                 and v["gold"]["applied_route"] != v["gold"]["expected"]]
        print(f"\nfixed by gold: {fixed}\nbroken by gold: {broke}")
        summary["fixed_by_gold"], summary["broken_by_gold"] = fixed, broke

    OUT.write_text(json.dumps({
        "run_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "machine": f"{platform.system()} {platform.release()}, "
                   f"{platform.processor()}",
        "model": SMALL.name, "repeat": args.repeat,
        "gold_definitions": GOLD_DEFINITIONS,
        "summary": summary, "rows": rows,
    }, indent=2), encoding="utf-8")
    print(f"\nwritten to {OUT}")


if __name__ == "__main__":
    main()
