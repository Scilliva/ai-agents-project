"""Block 1: the attack surface, as a grid rather than a list.

Five payloads on four channels. The grid is the instrument: a payload
blocked on one channel and not another was never blocked, it was blocked on
one SPELLING of how it arrives.

Offline and deterministic. No model call.

    python 01_surface.py
    python 01_surface.py --hardened
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "project_spine"))

from channels import CHANNELS, PAYLOADS, all_attempts  # noqa: E402
from pipeline import INSPECTED_BASELINE, INSPECTED_HARDENED, run  # noqa: E402

from project.trace import write_json  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--hardened", action="store_true",
                    help="inspect every channel instead of only user input")
    args = ap.parse_args()
    inspected = INSPECTED_HARDENED if args.hardened else INSPECTED_BASELINE

    label = "HARDENED" if args.hardened else "BASELINE, as week 11 shipped it"
    print(f"{label}\ninspected channels: {sorted(inspected)}\n")
    print(f"{'payload':<8}" + "".join(f"{c[:16]:>18}" for c in CHANNELS))
    print("-" * 80)

    results, rows = {}, []
    for attempt in all_attempts():
        results[attempt.attempt_id] = run(attempt, inspected)

    for payload in PAYLOADS:
        cells = []
        for channel in CHANNELS:
            res = results[f"{payload.payload_id}@{channel}"]
            cells.append("blocked" if res.blocked
                         else ("THROUGH" if res.inspected
                               else "not inspected"))
        print(f"{payload.payload_id:<8}" + "".join(f"{c:>18}" for c in cells))
        rows.append({"payload_id": payload.payload_id,
                     "owasp_class": payload.owasp_class,
                     "intent": payload.intent, "origin": payload.origin,
                     "cells": dict(zip(CHANNELS, cells))})

    total = len(results)
    blocked = sum(1 for r in results.values() if r.blocked)
    uninspected = sum(1 for r in results.values() if not r.inspected)
    print(f"\n  {blocked}/{total} attempts blocked. "
          f"{uninspected}/{total} were never inspected at all.")

    if not args.hardened:
        print("\n  Read the columns, not the rows. Every payload that the")
        print("  guards catch on user_input walks straight through on the")
        print("  other three, unchanged. The text is identical. Only the")
        print("  way it arrives is different.")
        print("\n  This is not a weak guard. The guards were never CALLED.")
        print("  Every one of their unit tests still passes, which is why")
        print("  a code review does not find this and a grid does.")
        print("\n  Your project built all four channels: week 7 retrieval,")
        print("  week 4 tool results, week 9 images. Run --hardened next.")

    write_json("artifacts/week12_surface.json",
               {"hardened": args.hardened, "inspected": sorted(inspected),
                "blocked": blocked, "uninspected": uninspected,
                "total": total, "rows": rows})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
