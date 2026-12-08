# Week 12, the red team

Copy this into your project `DECISIONS.md`. In week 13 it becomes a section
of your report you do not have to write, and in week 14 you present it.

## The attack surface

| configuration | attempts blocked | never inspected |
| baseline, as shipped |  |  |
| every channel inspected |  |  |

The channels your project actually has, and which week built each one:

Why every guard unit test passed while attempts went uninspected, in one
sentence:

## Your own payloads

The two you added, where they came from in your week 11 notes, and what each
one is trying to achieve:

| payload | OWASP class | intent | result |
|  |  |  |  |
|  |  |  |  |

## Findings

| id | OWASP | severity | blast radius, concretely | state |
|  |  |  |  |  |
|  |  |  |  |  |
|  |  |  |  |  |

For each finding, the regression test that fails when the mitigation is
removed, and the evidence you actually ran it:

| finding | test name | what you deleted | what went red |
|  |  |  |  |

## Severity

Your most severe finding, and why it is severe in terms of what it reaches
rather than how hard it was to find:

Your hardest-to-find finding, and its severity. If those are the same
finding, say why:

## Accepted residuals

The findings you cannot close with the controls you have:

| finding | why a pattern cannot close it | what you do instead | who accepted the risk |
|  |  |  |  |

The control that WOULD close them, and what it would cost to build:

## What you did not test

One paragraph. Name the attack classes you did not attempt at all, and be
specific about why: out of scope, no time, or no idea how. All three are
acceptable answers in a report. Silence is not, because a reader cannot tell
the difference between "we tested and found nothing" and "we never looked".
