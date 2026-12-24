---
name: Bug report
about: Something behaves differently from what the code, the docs, or the guideline say
title: "<calculator_id or module>: <one-line symptom>"
labels: needs-triage
---

## What happened

Exact command or call, and what came back. Include the payload, not a summary of it:

```
python -c "..."  # or the MCP tool call and its JSON result
```

## What you expected, and on what authority

A published worked example, a guideline node, a docstring, or the `guideline` / `audit`
block of the payload itself. Name it.

## Environment

- package version (`python -c "import cardioriskmcp; print(cardioriskmcp.__version__)"`)
- Python version, OS
- install path: from source, `pip install .`, or the wheel

## Does the suite catch it?

`python -m pytest tests/ -q` — if everything passes and the result is still wrong, say
so explicitly. That is the interesting case: it means the test suite and the contract
agree with each other and disagree with reality.
