## Agent skills

### Issue tracker

Issues are tracked via GitHub Issues using the `gh` CLI (`gh issue create|edit|close`).
Close only what an issue names; if the fix is already merged, say so and close it.

### Triage labels

Five canonical labels: `needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`,
`wontfix`. `ready-for-agent` means the spec is complete, not merely desired.

### Domain records

There is no in-repo documentation tree. The design records (ADRs 0001-0007), the
grounding audits, the calculator matrix and the guideline-node evidence snapshot were
removed from the repository on 2026-12-24 and survive in git history. Read them from the
last release that carried them:

```bash
git show v0.3.0:docs/adr/README.md      # decisions, status, still-open items
git show v0.3.0:docs/audit/esc-grounding/METHOD.md   # how one module was audited
git ls-tree -r --name-only v0.3.0 -- docs            # the whole tree
```

The clinical claims those documents supported are not left to prose: they are pinned by
tests (`tests/test_core_citations.py`, `tests/test_band_action_consistency.py`,
`tests/test_publishable_repo.py`), and `cardioriskmcp/core/citation_index.py` is the
shipped artifact every citation resolves against.
