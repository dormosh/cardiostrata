# Contributing

This repository computes clinical risk scores and states, in every result, which
guideline node the numbers come from. That claim is the product, so the bar for a change
is "show me the source", not "looks right".

## The rules that are not negotiable

1. **A grade is copied as the source prints it.** A recommendation table prints a class
   *and* a level; an algorithm figure usually prints a class alone; guideline prose often
   prints neither. Do not complete a missing level from a neighbouring row, and do not
   borrow a grade from a different instrument. See `docs/audit/esc-grounding/METHOD.md`
   (rules 1–10) — they are the lessons of two audit rounds, each learned by getting one
   wrong.
2. **Cite a node, not a memory.** Every citation is a node id in the corpus
   (`tbl_ehad194-ILT26`, `fig_ehac237-f9`, `chk_072_07_856b54d0`); `scripts/gen_citation_index.py`
   turns it into the name the guideline prints, and the payload only ever shows the name.
   A citation that resolves against nothing fails `tests/test_core_citations.py`.
3. **A change table is never a live recommendation.** "New recommendations" tables record
   what moved between editions. Citing one makes a superseded claim look current.
4. **An absence claim names the scope searched.** "No ESC node prints X" is the one kind
   of finding no test can catch, and two such claims in this repository were false. Search
   the whole corpus before writing the sentence, then prefer the narrow true claim.
5. **A band or grade change is a behaviour change.** It needs the node quoted, the
   affected inputs swept, and the count of results that move — the PESI respiratory-rate
   fix reported "7168 inputs swept, 1470 band moves, all downward". Put it in
   `CHANGELOG.md`.
6. **Third-party rights are part of the change.** A new calculator needs a
   `core/usage_terms.py` entry naming who holds the instrument, what their source says,
   and where; `tests/test_publishable_repo.py` fails without one. Publisher supplements
   and full-text corpora do not go in git — the checksum-and-DOI pattern in
   `THIRD_PARTY_NOTICES.md` is how those claims are evidenced instead.

## Adding or changing a calculator

```bash
python -m pytest tests/test_<calculator>.py tests/test_core_citations.py \
    tests/test_band_action_consistency.py -q     # your module and the grounding guards
python scripts/gen_citation_index.py             # after adding any citation
python scripts/gen_readme_examples.py            # after changing the payload shape
python scripts/gen_third_party_notices.py        # after adding a usage_terms entry
python tools/build_matrix_html.py                # after changing the audit matrix
python -m pytest tests/ -q                       # everything, before you push
```

The reader-facing documents are generated from the declarations, and CI checks each one
with a `--check` mode. A declaration that moves without its documents is a failing
build, not a follow-up task.

Start at `docs/adr/README.md`: the decisions table, the open decisions, and the
checklist a new module has to satisfy. `docs/calculators.md` is the node-id ledger;
`docs/audit/esc-grounding/METHOD.md` is how to audit one module properly.

## Tests

7042 tests, no skips, and every guard carries a positive control — a case proving the
guard can fail. That convention exists because the 2026-10 grounding gate reported
success while matching nothing. If you add a check, add the failure it catches.

Do not add tests that assert wiring, echo a constant, or re-pin a value the contract
does not fix. Prefer a test that would catch a specific plausible bug in a caller-visible
output.

## Pull requests

- Explain the clinical claim you are making and the node that supports it.
- For anything that changes a number a patient sees, put the sweep and the count in the
  description.
- Link the issue (`docs/agents/issue-tracker.md` describes the label vocabulary;
  `ready-for-agent` means the spec is complete, not merely desired).
- If you are an AI-assisted contributor: say so, and say what you verified by running
  rather than by reasoning. Two rounds of this repository's own audit found claims that
  looked reasoned and were wrong.

## What I will not merge

A score whose grade cannot be traced to a node. A "fix" that suppresses a warning. A
ceiling or prohibition rule invented to fill a gap in the declaration surface
(`docs/adr/0004-...md` records that gap as open — write it in `description` instead). A
third-party PDF, supplement or dataset dumped into `docs/` to prove a point.
