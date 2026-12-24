---
name: Calculator request
about: Add a risk score or clinical decision rule
title: "Add <instrument name>"
labels: needs-triage
---

## The instrument

Formal name, acronym, authors, and the derivation or validation paper (DOI/PMID).

## Where it is used

Which guideline recommends it, which edition, and the node if you know it
(`tbl_...`, `fig_...`, `chk_...`). If no guideline covers it, say so — the project will
then declare `guideline.episode` null and carry the publication instead.

## The source of truth for its numbers

- items and weights: which table, on which page
- bands or categories: printed where, or is the ladder external to the guideline?
- actions: does any recommendation attach a class/level to a threshold of this score's
  output? Quote it, or state that nothing does. `actions: null` with a reason is a valid
  outcome; inventing a ladder is not.

## Inputs

Field, unit, and range for each. Units are declared from a fixed vocabulary
(`core/input_units.py`); tell me if your score needs a unit that is not there.

## Rights

Who holds rights to the instrument, and what their published terms say about
implementations — link the page. If nothing is published, say "no terms found" and the
module will be marked `ask_first` in `core/usage_terms.py`. Publisher supplements and
spreadsheets go in the changelog as DOI plus checksum, never into git.

## Validation

A worked example from the paper or guideline: inputs, expected output, and where in the
source it appears. This becomes a test.
