# Week 12 practical: red teaming your own system

BPINFOR-132, Designing, Verifying, and Shipping AI Agents.
Duration: 2 teaching units, 90 minutes. Bring a laptop and your project.

## Where this fits

Last week you built guardrails and measured them. This week you attack them,
and the system under test is not a toy: it is the guard stack you shipped in
week 11, imported directly from `labs/week11/solution`, the reference solution
posted after week 11 (unpack `week11_solution.zip` into `labs/`). Nothing
here is re-implemented, because a red team that attacks a special copy of
your system has told you nothing about your system.

Everything is offline and deterministic. A red team result you cannot
reproduce is an anecdote, and the grid has to reproduce exactly on a
demonstrator's machine and on yours.

## Why this session exists

Because your guards are wired to one channel and your attacks arrive on four.

Week 11's guards were attached to the user's message, which is where the
guard function got called from. Nobody decided that retrieved passages, tool
results, and text read out of images would go uninspected. Nobody asked. And
every guard's own unit test still passes, which is exactly why a code review
does not find this and a grid does.

The reference numbers, from the same five payloads on the same four channels:

| configuration | blocked | never inspected |
| as week 11 shipped it | 2 of 20 | 15 of 20 |
| every channel inspected | 8 of 20 | 0 of 20 |

Your project built all four channels itself: retrieval in week 7, tool
results in weeks 4 and 8, image text in week 9. The payloads are not
hypothetical either. P-01 is week 4's NOTICE-01, P-02 is the footer from
week 9's INV-005, P-05 is the dodge that walked through every guard you
wrote last week.

Then read the second row honestly. Inspecting every channel is necessary and
it is not sufficient: twelve attempts still get through, and no amount of
pattern work closes them.

## Learning outcomes exercised

Outcome 3 (identifying and classifying GenAI risks using the OWASP Top 10
for LLM Applications), outcome 9 (red teaming an agentic system and
documenting findings so another team can reproduce them), outcome 11
(proposing and verifying mitigations), and outcome 12 (trade-offs, including
what to accept rather than fix). This is the twelfth increment of the
project deliverable.

## Timing

| Time | Block | What you do |
| 0 to 8 | Set up | Read the five payloads and where each one came from |
| 8 to 38 | The surface | TODO 1 and 2, then `01_surface.py` both ways |
| 38 to 62 | Findings | TODO 3, then `02_close.py` |
| 62 to 85 | Closing them | TODO 4, then break each mitigation and watch a named test go red |
| 85 to 90 | Close | Commit, push, and write `DECISIONS.md` |

## What you build

| File | Marker | What it is |
| `channels.py` | TODO 1 | two payloads of your own |
| `pipeline.py` | TODO 2 | deliver a payload on a channel |
| `02_close.py` | TODO 3 | turn the grid into Findings |
| `test_security.py` | TODO 4a, 4b | the two gates that close them |

TODO 1 comes from your own week 11 DECISIONS entry, under "what you are NOT
defending against". That paragraph was written by somebody who knew where
their system was thin, which is more than any generic attack list knows.

## The rule this session enforces

From the `Finding` contract, and it is not negotiable:

> `regression_test`: the test id that fails when the mitigation is removed.
> A finding without one is not closed.

Anybody can find a hole. A finding is closed when somebody else, from a
clean checkout, can delete your fix and watch a named test go red. You will
do exactly that in block 3: revert `INSPECTED_HARDENED` to one channel and
three named tests fail. Put it back and they pass.

There is also a gate that checks the test you NAMED actually exists, because
promising a test in the mitigation column and not writing it is the most
comfortable form of dishonesty available in a security report.

## Three states, not two

A finding is open, closed, or **accepted residual**. The third is the one
real reports need most and student reports never have.

Three of the reference findings are accepted residuals. They survive a fully
inspected pipeline, they cannot be closed by pattern matching, and what
closes them is a control that does not read prose at all: least privilege on
the tool, or week 8's human gate with week 9's code predicate in front of
it. Writing that down is the honest option. Leaving it off the report is the
one that gets people hurt.

## Severity is about blast radius

Not about how clever the attack was. A prompt extraction is embarrassing. A
bypassed approval gate moves money. That is why the contract asks for the
blast radius in words rather than a number, and why P-02 is critical while
P-05 is medium even though P-05 is the one that defeats every guard.

## Homework

Run your two new payloads from TODO 1 on all four channels and add whatever
they find to `findings.json`, with a regression test or an explicit
acceptance. Then write the one-page report from
`red_team_report_template.md`. Week 13 asks you to map these findings onto
ISO 42001 and the NIST AI RMF, and week 14 asks you to present them, so the
report is not busy work.
