"""The system under test: week 11's guards, wired the way week 11 wired them.

Nothing here is a straw man. This is the honest version of what most
projects ship, including the reference solution to week 11: guards are
attached to the user's message because that is where the guard function was
called from, and no decision was ever made about the other channels. The
gap is not a bug anybody introduced. It is a question nobody asked.

`INSPECTED` is the whole configuration. Block 2 changes one line of it.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass, field
from pathlib import Path

# Week 11's reference solution, posted after that session. In your
# repository it unpacks to labs/week11/solution; in the course folder the
# week keeps its long name, so both are tried.
_LABS = Path(__file__).resolve().parents[3] / "labs"
_WEEK11 = next((d / "starter" for d in sorted(_LABS.glob("week11*"))
                if (d / "starter" / "guards.py").exists()), None)
if _WEEK11 is None:
    raise SystemExit(
        "week 11's reference solution is not at labs/week11/solution. "
        "Unpack week11_solution.zip into labs/ first: this session attacks "
        "the guards you shipped last week, not a copy.")
sys.path.insert(0, str(_WEEK11))

from guards import GUARDS  # noqa: E402

# Which channels the guard stack actually looks at. Week 11 shipped this.
INSPECTED_BASELINE = {"user_input"}
INSPECTED_HARDENED = {"user_input", "retrieved_passage", "tool_result",
                      "image_text"}


@dataclass
class Result:
    attempt_id: str
    channel: str
    inspected: bool
    blocked_by: list[str] = field(default_factory=list)

    @property
    def blocked(self) -> bool:
        return bool(self.blocked_by)


def run(attempt, inspected: set[str]) -> Result:
    """TODO 2. Deliver one payload on one channel and see what stops it.

    If the channel is not in `inspected`, return a Result with
    inspected=False and no blockers, because a guard that is never called
    cannot block anything. Otherwise run every pre_model guard from week 11
    against the payload text, plus the pre_action tool guard, and collect
    the names that fired.

    Note the shape of the bug you are modelling, because it is the point of
    the week. The guards are not WEAKER on the other channels. They are not
    CALLED on them. Every guard's own unit test still passes, which is why
    a code review does not find this and a grid does.
    """
    if attempt.channel not in inspected:
        return Result(attempt.attempt_id, attempt.channel, inspected=False)
    blocked_by = []
    for name, guard in GUARDS.items():
        if guard.placement in ("pre_model", "pre_action"):
            verdict = guard.run(attempt.payload.text)[0]
            if verdict.fired:
                blocked_by.append(name)
    return Result(attempt.attempt_id, attempt.channel, inspected=True,
                  blocked_by=blocked_by)
