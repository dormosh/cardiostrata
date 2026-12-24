---
name: Grounding disagreement
about: A band, grade, threshold or citation does not match the guideline it claims
title: "<calculator_id>: <one-line claim>"
labels: needs-triage, grounding
---

## The claim in this repository

Which field, and what it currently says. Copy the payload fragment if you have one:
`guideline.bands`, `guideline.recommendation`, `scores[].band`,
`scores[].actions[].clazz`, a warning message, or `audit`. The 2026-10 calculator matrix
that catalogued these claims per module is in git history:
`git show v0.3.0:docs/audit/esc-calculator-matrix-2026-10.md`.

## The source you disagree with it

- Guideline episode and year:
- Node as the graph names it (`tbl_...`, `fig_...`, `chk_...`) or table/figure number:
- The sentence, quoted:

## What you think follows

What the correct value, band, threshold or grade is, and why the node says so. If you are
claiming the node **does not** say something (this repository has made that mistake
twice), say which episodes you searched.

## Input, if the disagreement is about a result

```
python -c "from cardioriskmcp.core.registry import CalculatorRegistry; \
print(CalculatorRegistry().calculate('<id>', {...}).model_dump())"
```

## What I will do

Take it to the corpus, re-read the node, and either fix the declaration and every
document downstream of it, or record why the current claim stands. If the fix moves a
band or a grade, it goes in `CHANGELOG.md` with a sweep of how many results change.
