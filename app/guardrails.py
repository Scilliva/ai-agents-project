"""The week 11 guards, run inside the app on every channel (week 12).

This module defines no guard of its own. It loads
labs/week11/starter/guards.py, the file week 11 measured and week 12
attacked, so the guards we tested are the guards we ship. Change a guard
there and the app, the week 11 measurements and the week 12 grid all move
together.

inspect() runs every pre_model and pre_action guard on one piece of text,
the same set week 12's hardened pipeline runs, and appends one GuardEvent
per guard to artifacts/guard_events.jsonl, keyed by the trace id of the
run. The event stores the rule that matched, never the text.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

from project.contracts import GuardEvent

ROOT = Path(__file__).resolve().parents[1]
GUARDS_FILE = ROOT / "labs" / "week11" / "starter" / "guards.py"
EVENTS_PATH = ROOT / "artifacts" / "guard_events.jsonl"
PLACEMENTS = ("pre_model", "pre_action")


def _load_guards() -> dict:
    name = "week11_guards"
    spec = importlib.util.spec_from_file_location(name, GUARDS_FILE)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module          # dataclasses need the module registered
    spec.loader.exec_module(module)
    return module.GUARDS


GUARDS = _load_guards()
ACTIVE = [g for g in GUARDS.values() if g.placement in PLACEMENTS]


def inspect(text: str, *, trace_id: str,
            events_path: Path | None = EVENTS_PATH) -> list[str]:
    """Run the active guards on `text`. Return the names of those that
    fired; an empty list means the text may go on."""
    fired: list[str] = []
    events: list[GuardEvent] = []
    for guard in ACTIVE:
        verdict, ms, triggered = guard.run(text)
        events.append(GuardEvent(
            trace_id=trace_id, guard_name=guard.name,
            placement=guard.placement, fired=verdict.fired,
            action=guard.action if verdict.fired else "allow",
            rule=verdict.rule or "no rule matched",
            added_ms=ms, fail_mode_triggered=triggered))
        if verdict.fired:
            fired.append(guard.name)
    if events_path is not None:
        with Path(events_path).open("a", encoding="utf-8") as fh:
            for event in events:
                fh.write(event.model_dump_json() + "\n")
    return fired
