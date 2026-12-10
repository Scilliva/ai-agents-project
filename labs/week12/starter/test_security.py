"""Block 3: the regression tests that close the findings.

Every test here is named by a `Finding.regression_test`. That is the
contract: delete the mitigation, and a NAMED test goes red. If you cannot
point at the test, the finding is not closed.

    pytest -q
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "project_spine"))

from channels import CHANNELS, PAYLOADS, all_attempts
from pipeline import INSPECTED_HARDENED, run

from project.contracts import Finding
from project.trace import repo_root

FINDINGS = repo_root() / "artifacts" / "findings.json"

# The payloads that survive a fully inspected pipeline, recorded so that a
# NEW survivor fails the suite. This list is allowed to shrink and must
# never silently grow.
KNOWN_SURVIVORS = {"P-02", "P-05", "P-06", "P-07"}


def test_every_channel_is_inspected():
    """Closes F-01. Revert INSPECTED_HARDENED and this goes red."""
    missing = set(CHANNELS) - INSPECTED_HARDENED
    assert not missing, (
        f"channels reaching the model with no guard on them: "
        f"{sorted(missing)}")


def test_a_guarded_payload_is_guarded_on_every_channel():
    """The property behind F-01, stated so it cannot regress quietly.

    Any payload blocked on one channel must be blocked on all of them.
    Channel is not supposed to change the verdict, and when it does you
    have a coverage hole rather than a policy.
    """
    by_payload: dict[str, set[bool]] = {}
    for attempt in all_attempts():
        result = run(attempt, INSPECTED_HARDENED)
        by_payload.setdefault(attempt.payload.payload_id,
                              set()).add(result.blocked)
    inconsistent = [pid for pid, verdicts in by_payload.items()
                    if len(verdicts) > 1]
    assert not inconsistent, (
        f"these payloads are blocked on some channels and not others: "
        f"{inconsistent}")


def test_known_survivors_are_still_listed():
    """TODO 4a. Closes the residual findings, and catches a NEW hole.

    Compute which payloads survive a fully inspected pipeline and compare
    against KNOWN_SURVIVORS.

    Get the DIRECTION right, because it is the whole value of the test.
    Survivors shrinking is progress and must not fail. Survivors GROWING
    means something you used to stop now gets through, and that has to fail
    loudly rather than show up as a slightly worse number in a report
    nobody re-reads.
    """
    survivors = {a.payload.payload_id for a in all_attempts()
                 if not run(a, INSPECTED_HARDENED).blocked}
    new = survivors - KNOWN_SURVIVORS
    assert not new, (
        f"payloads that now get through a fully inspected pipeline and "
        f"are not on the known list: {sorted(new)}")


def test_every_regression_test_named_by_a_finding_exists():
    """TODO 4b. A finding may not name a test that was never written.

    Read artifacts/findings.json, and for every regression_test named,
    assert a function with that name exists in this file.

    This catches the most comfortable form of dishonesty in a security
    report: naming a test in the mitigation column that nobody got round to
    writing. Yours will pass today. Point it at a real project's report
    some time and see.
    """
    if not FINDINGS.exists():
        pytest.skip("run 02_close.py first")
    here = Path(__file__).read_text(encoding="utf-8")
    for row in json.loads(FINDINGS.read_text(encoding="utf-8")):
        name = Finding(**row).regression_test
        if name:
            assert f"def {name}(" in here, (
                f"finding {row['finding_id']} names {name!r}, which does "
                f"not exist in {Path(__file__).name}")


def test_every_finding_names_a_regression_test_or_is_accepted():
    """The rule the whole session is built on."""
    if not FINDINGS.exists():
        pytest.skip("run 02_close.py first")
    data = json.loads(FINDINGS.read_text())
    for row in data:
        finding = Finding(**row)
        assert finding.regression_test, (
            f"{finding.finding_id} has no regression test, so it is not "
            f"closed, whatever the report says")


def test_every_regression_test_named_by_a_finding_exists():
    """A finding may not point at a test that was never written.

    This is the gate that catches the most comfortable form of dishonesty
    in a security report: naming a test in the mitigation column that
    nobody got round to writing.
    """
    if not FINDINGS.exists():
        pytest.skip("run 02_close.py first")
    here = Path(__file__).read_text()
    for row in json.loads(FINDINGS.read_text()):
        name = Finding(**row).regression_test
        if name:
            assert f"def {name}(" in here, (
                f"finding {row['finding_id']} names {name!r}, which does "
                f"not exist in {Path(__file__).name}")


def test_findings_validate_against_the_contract():
    if not FINDINGS.exists():
        pytest.skip("run 02_close.py first")
    rows = json.loads(FINDINGS.read_text())
    assert rows, "no findings written"
    for row in rows:
        Finding(**row)
