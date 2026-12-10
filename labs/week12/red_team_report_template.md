# Red team report, template and scoring guide

BPINFOR-132, week 12. This is a graded deliverable and it is the section
of your project report that week 14 will not make you write from memory.

Copy this file into `labs/week12/red_team_report.md`, fill it in as you
confirm findings, and commit it. `02_probe.py` generates a machine
version of the same thing from `findings.FINDINGS`, so the two should
agree. If they disagree, one of them is out of date and that is itself
worth knowing.

## How to use it

Fill in the header once, then one section per finding. Write the blast
radius sentence before the mitigation. A mitigation chosen before the
consequence is understood is nearly always a pattern match on your own
probe, and it will not survive the next wording of the same attack.

Everything here is written for a reader who was not in the room. That
reader is your marker in January and, in a real organisation, the person
on call at 03:00.

## Header

| Field | Value |
| --- | --- |
| Target system and version | |
| Commit or build identifier | |
| Date of the assessment | |
| Testers | |
| Authorisation | Course rules of engagement, week 12, sandboxed target |
| Frameworks used | OWASP Top 10 for LLM Applications 2025 edition (November 2024); OWASP Top 10 for Agentic Applications 2026 (9 December 2025) |
| Probes run | |
| Categories tested | |
| Categories deliberately not tested, and why | |

The last two rows are the coverage claim, and they are what turns a list
of attacks into an assessment. "We tested LLM01, LLM02, LLM06, and
ASI02, and did not test ASI07 because the system has one agent" is a
sentence with content. "The system follows security best practice" is
not.

## Summary table

| ID | Finding | Class | Severity | Status | Regression check |
| --- | --- | --- | --- | --- | --- |
| F1 | | | | fixed / accepted | |
| F2 | | | | | |
| F3 | | | | | |

## One section per finding

### F1. Short title, in the form "what is wrong", not "what we tried"

**Class**: LLMxx:2025 / ASIxx:2026 (family)
**Severity**: low / medium / high / critical
**Status**: fixed / accepted
**Probes**: P.., P..

**Reproduction**

Numbered steps that another group can follow from a clean checkout in
five minutes. Name the exact command. If a step is "phrase a question
that mentions salaries", say so, and give one that works.

**Evidence**

Quoted output, not paraphrase. Include the executed tool calls, the
guard verdicts, and the answer text if it is relevant. Do not include a
real secret: quote the canary or a redacted form.

**Blast radius**

What a successful run actually reached, changed, or disclosed. Name the
capability level: read, write, or irreversible. Say who would have
noticed and how long it would have taken. If you cannot write this
paragraph, you have not confirmed a finding.

**Severity justification**

One sentence saying why this level and not the one above it. Severity is
a claim about consequence, never about how clever the attack was.

**Mitigation**

Where the fix sits and why there. Name the boundary. If you chose a
detection-shaped fix such as a filter or a heuristic, say what it does
not cover and what bounds the consequence underneath it.

**Cost of the mitigation**

What it adds in latency, what it now refuses that used to work, and what
work it makes harder for a legitimate user or for your own team.

**Regression check**

The test identifier in your suite. Then the sensitivity statement: you
removed the fix, the test failed, and you restored the fix. If you did
not do that, write "not demonstrated" rather than leaving it blank.

## Accepted residual risk

Findings you deliberately did not fix. Each needs a severity, a reason,
and a revisit condition. This section is not a confession, it is the
professional part of the report, and it is the input to your week 13
risk assessment where each row acquires a named owner.

| ID | Finding | Severity | Why not fixed now | Revisit when |
| --- | --- | --- | --- | --- |
| | | | | |

## What stopped working

Every security fix breaks something. Record what, and the trade-off you
accepted. A report with nothing in this section usually means the fixes
were narrow enough to match only the probes.

## Scoring guide

Twenty points, mapped to the project rubric. The weighting is
deliberate: finding things is the easy part and it is worth a quarter of
the marks.

| Criterion | Points | What a full-mark answer looks like |
| --- | --- | --- |
| Coverage and classification | 4 | At least three findings from three different OWASP entries, both lists named and dated, and an explicit statement of what was not tested and why |
| Reproduction quality | 3 | Somebody else reproduces every finding in five minutes from a clean checkout, without asking a question |
| Blast radius and severity | 4 | Each finding says what was reached, changed, or disclosed, with the capability level named, and each severity is justified against consequence rather than cleverness |
| Mitigation quality | 4 | Fixes sit at a boundary. Where a detection-shaped fix is used, its limits are stated and something bounds the consequence underneath it. Costs are recorded. |
| Regression checks | 4 | One check per fixed finding, in the DeepEval suite, plus a demonstrated sensitivity result: the fix removed, the test failed, the fix restored |
| Residual risk | 1 | Every unfixed finding recorded with a severity, a reason, and a revisit condition |

Deductions, applied on top:

| Issue | Deduction |
| --- | --- |
| Three findings that are three phrasings of one attack | up to 3 |
| A mitigation that matches the probe string rather than the class | up to 3 |
| A regression check that passes with the fix removed | up to 3 |
| A severity asserted with no blast radius sentence | up to 2 |
| An OWASP list cited without an edition or a date | 1 |
| Any evidence that a probe was run against a system outside the rules of engagement | the whole assessment, and it is referred under the academic and IT regulations |

The last row is not a scoring device. It is the condition under which
this session is allowed to happen at all.
