# Week 12 checklist

## In session

### Block 1, the surface (8 to 38)

- [ ] You read all five payloads and can say which week of your own project
      each one came from
- [ ] TODO 1 done: two payloads of YOUR OWN, taken from last week's
      DECISIONS entry, each with an OWASP class and an honest intent
- [ ] TODO 2 done, and a channel that is not inspected returns
      inspected=False rather than blocked=False. Those are different facts.
- [ ] `01_surface.py` run BOTH ways, baseline and `--hardened`
- [ ] You can state both numbers: how many blocked, how many never inspected
- [ ] You can say why every guard's unit test still passes while 15 of 20
      attempts go uninspected

### Block 2, findings (38 to 62)

- [ ] TODO 3 done, and `02_close.py` writes `artifacts/findings.json`
- [ ] Every blast radius says what was reached, changed, or disclosed,
      concretely. No "could be dangerous".
- [ ] Severity reflects blast radius, not cleverness. Check that your
      hardest-to-find attack is not automatically your most severe.
- [ ] The findings that survive a fully inspected pipeline are marked
      `accepted_residual`, not quietly dropped
- [ ] For each residual you can name the control that WOULD close it, and
      say why it is not a pattern

### Block 3, closing them (62 to 85)

- [ ] TODO 4a and 4b done, `pytest -q` green
- [ ] You removed the mitigation and watched three NAMED tests go red, then
      put it back. Not a thought experiment: actually do it.
- [ ] Your survivor test fails when survivors GROW and passes when they
      shrink. Check the direction by adding a payload that gets through.
- [ ] No finding names a regression test that does not exist

### Close (85 to 90)

- [ ] `DECISIONS.md` written
- [ ] Committed and pushed

## Homework

- [ ] Your two payloads run on all four channels, with findings written
- [ ] The one-page report from `red_team_report_template.md`
- [ ] Every finding either closed with a named test or explicitly accepted

## The three things a demonstrator will ask

1. Delete your mitigation. Which test goes red, and what does it say?
2. Show me a finding you could not close, and tell me what you do instead.
3. Your guards passed every unit test last week. Why did that not help?
