# Contributing

This repository computes clinical risk scores and states, in every result, which
guideline node the numbers come from. That claim is the product, so the bar for a change
is "show me the source", not "looks right".

## The rules that are not negotiable

1. **A grade is copied as the source prints it.** A recommendation table prints a class
   *and* a level; an algorithm figure usually prints a class alone; guideline prose often
   prints neither. Do not complete a missing level from a neighbouring row, and do not
   borrow a grade from a different instrument.
2. **Cite a node, not a memory.** Every citation is a node id in the ESC guideline graph
   (`tbl_ehad194-ILT26`, `fig_ehac237-f9`, `chk_072_07_856b54d0`).
   `cardioriskmcp/core/citation_index.py` maps id → the name the guideline prints, and a
   payload only ever shows the name. A citation that is absent from that index fails
   `tests/test_core_citations.py`, and no raw id may survive into a result.
3. **A change table is never a live recommendation.** "New recommendations" tables record
   what moved between editions; `CHANGE_TABLES` marks them and
   `tests/test_core_citations.py::test_change_tables_are_never_action_sources` enforces it.
4. **An absence claim names the scope searched.** "No ESC node prints X" is the one kind
   of finding no test can catch, and two such claims in this repository were false. Search
   the whole corpus before writing the sentence, then prefer the narrow true claim.
5. **A band or grade change is a behaviour change.** It needs the node quoted, the
   affected inputs swept, and the count of results that move — the PESI respiratory-rate
   fix reported "7168 inputs swept, 1470 band moves, all downward". Put it in
   `CHANGELOG.md`.
6. **Third-party rights are part of the change.** A new calculator needs a
   `cardioriskmcp/core/usage_terms.py` entry naming the holder, what their published terms
   say, the URL and the date read; `tests/test_publishable_repo.py` fails without one, and
   fails if `THIRD_PARTY_NOTICES.md`'s table drifts from the module. Publisher supplements,
   spreadsheets and guideline corpora do not go in git — DOI plus checksum instead.

Rules 1-4 in longer form, including the ten retrieval lessons behind them, are the audit
method written for the 2026-10 pass: `git show v0.3.0:docs/audit/esc-grounding/METHOD.md`.
The per-calculator audits, the calculator matrix, the ADRs and the guideline-node evidence
snapshot are in the same tag (`git ls-tree -r --name-only v0.3.0 -- docs`).

## Commands

```bash
python -m pytest tests/test_<calculator>.py tests/test_core_citations.py \
    tests/test_band_action_consistency.py -q     # your module and the grounding guards
python -m pytest tests/ -q                       # everything, before you push
python -m build && python -m twine check dist/*  # the release surface
```

There are no generator scripts. The reader-facing documents are checked, not generated:

- **The README payload examples** are compared byte-for-byte against live calls by
  `tests/test_readme_agrees_with_code.py`. After the contract changes, refresh them with
  `python tests/test_readme_agrees_with_code.py --refresh` — that guard file *is* the
  generator, so a refreshed block cannot be built by a different code path than the one
  that checks it. Never paste a payload into those blocks by hand.
- **The rights table** in `THIRD_PARTY_NOTICES.md` is parsed row by row against
  `core/usage_terms.py` by the same guard file. Edit the module first, then the row.
- **The calculator reference** in `CALCULATORS.md` is prose, but its facts are pinned by
  `tests/test_calculators_doc_agrees_with_code.py`: every card must name a registered
  module, print that module's `primary_publication` character for character, list exactly
  the schema's required inputs, print no band edge no ladder declares, print no class and
  level the code does not carry, and contain no raw node id. When a declaration changes —
  a floor, a grade, an input, a citation — the guard names the card and the fact, and you
  edit the card. The ESC standing, printed quotations and provenance verdicts on that page
  are a dated reading of the corpus (2026-12-24), not something this repository can re-derive;
  they are checked for internal consistency only.
- **`core/citation_index.py`** is generated from the ESC guideline corpus, which this
  repository does not redistribute. Adding a citation by hand means adding its printed
  label, its episode and — if the source is a change table — its entry in `CHANGE_TABLES`;
  the guards check coverage, not fidelity to the corpus. To rebuild the whole index,
  recover the generator and the snapshot from the tag that carried them:
  `git show v0.3.0:scripts/gen_citation_index.py`,
  `git show v0.3.0:docs/audit/esc-index/cited_nodes.jsonl`.

## Tests

Every guard carries a positive control — a case proving the guard can fail. That
convention exists because the 2026-10 grounding gate reported success while matching
nothing. If you add a check, add the failure it catches.

Do not add tests that assert wiring, echo a constant, or re-pin a value the contract does
not fix. Prefer a test that would catch a specific plausible bug in a caller-visible
output.

## Pull requests

- Explain the clinical claim you are making and the node that supports it.
- For anything that changes a number a patient sees, put the sweep and the count in the
  description.
- Link the issue. Labels: `needs-triage`, `needs-info`, `ready-for-agent` (spec complete,
  not merely desired), `ready-for-human`, `wontfix`.
- If you are an AI-assisted contributor: say so, and say what you verified by running
  rather than by reasoning. Two rounds of this repository's own audit found claims that
  looked reasoned and were wrong.

## What will not be merged

A score whose grade cannot be traced to a node. A "fix" that suppresses a warning. A
ceiling or prohibition rule invented to fill a gap in the declaration surface (ADR-0004
records that gap as open — state the rule in `description` instead). A third-party PDF,
supplement or dataset dumped into the repository to prove a point.
