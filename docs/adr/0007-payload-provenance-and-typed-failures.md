# ADR 0007 — the payload stamps its own provenance, and failures become data

**Date:** 2026-12-24
**Status:** Accepted

## Context

Everything downstream of ADR-0004 assumed a reader could tell which edition of which
guideline a result rested on. The 2026-10 audit's §D5 found they could not, and the
closure added `guideline.title` / `guideline.edition` for the citation half of that
question. Two halves remained open at the point this repository became publishable:

- **A stored payload ages silently.** A band or grade can change because a module was
  corrected, because a guideline edition was re-read, or because the corpus index itself
  was re-crawled. A JSON blob kept in an EHR export or a research dataset carries no way
  to tell which, and `guideline.edition` describes the edition a citation belongs to, not
  the snapshot the citation resolved against.
- **A failure was only a sentence.** `CalculatorRegistry.calculate` reported every
  problem — unknown id, bad input, a calculator that broke the envelope — as a bare
  `ValueError`, distinguished by wording. Inside Python the exception type carried the
  distinction; across an MCP boundary there is no type, and message text is not a
  contract. The "not found" message also dumped all 33 registered ids.
- **Unknown parameters were ignored.** `CalculatorInput` allowed extras, so a caller that
  reused a parameter bag (`score2`'s cholesterol fields passed to `score2_hf`) got a score
  computed without them and no sign of the omission.

## Decision

**`provenance` is a required field on the envelope.** `RiskResult.provenance` is a frozen
`Provenance` with `contract_version`, `package_version` and `corpus_stamp`. There is no
default: a result without provenance does not construct. `contract_version`
(`core/envelope.CONTRACT_VERSION`) moves when a field is added or a field's meaning
changes. `corpus_stamp` is derived from the canonical digest of
`docs/audit/esc-index/cited_nodes.jsonl` — the tracked evidence subset every citation
resolves against — computed by `scripts/fetch_esc_corpus.py:canonical_sha256` and
recorded in `docs/audit/esc-index/PROVENANCE.md`. One digest, three surfaces: the file,
the generated index, and every payload.

**Failures are typed in Python and structured across the wire.** `core/errors.py` defines
`UnknownCalculatorError`, `InvalidInputError`, `CalculatorDefectError` and
`InternalCalculatorError`, all reachable as `ValueError`, each carrying a stable `code`
and machine-readable `details`. The MCP tools catch them and return
`{"ok": false, "error": {…}}` instead of raising, because an agent client cannot read a
traceback. A "not found" reply states how many calculators exist and lists a dozen; the
full set is what `list_calculators` is for.

**Inputs forbid extras.** `CalculatorInput.model_config` sets `extra="forbid"`.

**Rights travel with the instrument.** `core/usage_terms.py` records, per calculator, who
holds rights to the score, what their published terms say, the source URL and the date it
was read; `list_calculators` and `get_calculator_schema` return it as `usage_terms`. The
ESC guideline condition is not a parallel table: it is emitted when and only when the
module declares a `guideline.episode`, so it cannot drift from the declaration.

## Consequences

- The envelope's field set is now pinned in 9 test sites plus
  `tests/test_core_errors.py`; adding a field is a contract-version decision, not an
  edit.
- Anything calling `calculate` through the tools must check `ok` / `error` rather than
  catching an exception. The Python API keeps exceptions, so a Python caller's
  `except ValueError` still works — including the tests written before this change.
- A caller passing a stray key now fails. That is intentional and documented in the
  changelog; it is a behaviour change, not a bug fix.
- `docs/audit/esc-index/cited_nodes.jsonl` (100 rows) becomes load-bearing: it is the
  artifact CI digests and the payload names. The full 19,823-row corpus index stays local
  and gitignored — size, and because its `title`/`path_string` fields are ESC-derived
  content this project cites but does not redistribute.
- The package's MIT licence is now explicitly narrower than the package: an instrument's
  terms and an ESC guideline's terms are disclosed in the API rather than left for a
  downstream user to discover. `THIRD_PARTY_NOTICES.md` is the long form and
  `tests/test_publishable_repo.py` fails if a calculator ships without an entry.

## Considered and rejected

- **Optional `provenance` with a default.** A default that is wrong for 99% of results is
  how an optional field becomes decorative.
- **Raising through the MCP boundary and letting FastMCP format it.** The client then
  parses prose again, which is the thing being fixed.
- **A rights table keyed by guideline episode instead of by calculator.** The instruments
  with real restrictions (QRISK, EuroSCORE II, PREVENT, GRACE) are not the guidelines;
  the guideline condition is the part that *is* uniform, and it is derived.
- **Keeping extras tolerated for convenience.** The convenience was for callers reusing a
  parameter bag, which is precisely the case where a silently dropped clinical variable
  changes the score.
