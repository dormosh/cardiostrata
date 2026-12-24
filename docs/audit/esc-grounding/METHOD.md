# METHOD — grounding audit for one calculator

Read this fully before starting. It is the contract for every audit file in this directory.
Parent plan: `docs/superpowers/plans/2026-10-14-esc-grounding-audit.md` (§3 method, §4
categories, §6 citation convention). Worked example: `euroscore_ii.md`.

## Hard scope

**This is a report. Do not modify any code, test, or model.** Do not edit anything under
`cardioriskmcp/`. You produce exactly one markdown file per assigned calculator in
`docs/audit/esc-grounding/`. If a finding implies a code change, write it under *Recommendations*
and stop there.

## Tools

Use the ESC guideline MCP tools (`ecs-guidelines_search`, `ecs-guidelines_get_node`,
`ecs-guidelines_list_tables`, `ecs-guidelines_list_figures`, `ecs-guidelines_get_children`,
`ecs-guidelines_get_context`). Prefer them over reading files. `get_node` output can be very
large — for a big table, fetch it once and inspect the saved output rather than refetching.

> **A gate that is not a test is a note.** `docs/audit/esc-index/GATE.md` ran this same
> check on 2026-10-14 and found three defect classes: a PubMed string where a node id
> belongs (`lmna_risk_vta.bands`, `pln_risk.bands`), change tables cited as authority
> (`grace2`, `score2_diabetes`), and citations from another episode filed under the wrong
> one (`has_bled`, `score2_hf`, `smart2_hf`, `life_preserved`). Ten weeks later all of them
> were still in the code, because the gate printed a report and nothing enforced it. Since
> 2026-12-24 the check lives in `tests/test_core_citations.py` — unresolvable ids,
> bare change-table citations, unlabelled cross-episode ids and any raw id reaching a
> payload all fail the suite. Write findings as checks where a check is possible.

## Retrieval rules (learned the hard way)

1. **Search finds candidates; `get_node` reads the truth.** Table **footnotes are not in the
   search index**. Exact-phrase searches for footnote text return other documents entirely.
   So: search to locate candidate tables → `get_node` each candidate → read
   `content.structure.footnotes[]` in full. Never conclude "the guideline does not state X"
   from search results alone.
2. **`content.footer_content` is NOT the footnote store.** It is usually `""` on
   Recommendation Tables. Footnotes live at `content.structure.footnotes[]` and at the tail of
   `content.markdown`.
3. **A threshold must bind to the score it is stated for.** The same numbers may be published
   for a *different* score (e.g. `<4% / 4–8% / >8%` appears for **STS-PROM** in `ehae177`).
   Record which score the sentence is about.
4. **Check other episodes, not just the declared one.** A threshold can be genuine ESC text in
   a different guideline than the one the calculator declares.
5. **A guideline can state that no cut-offs exist.** That is a finding, not an absence.
6. **A change table is never a live recommendation.** A `tbl_*-Tn` node titled *"New
   recommendations"* or *"Revised recommendations"* sits under *What is new* and prints the
   previous guideline's text beside the current one. Its **left / earlier column is superseded
   text**. Quote it only with the column named — `tbl_ehaf194-T4 (2021 column; superseded in
   2025)` — and never as the `source` of a live `Action`. This rule was written because
   `euroscore_ii` declared `Action(>8%, "TAVI is recommended", source="tbl_ehaf194-T4")`: the
   sentence is real, the grade is real, and the 2025 guideline had already replaced that row
   with an age/morphology/anatomy rule carrying no percentage at all. The audit
   (`esc-grounding/euroscore_ii.md`) found this and the code shipped it anyway — finding a
   defect is not the same as closing one, which is what
   `tests/test_matrix_agrees_with_code.py` now enforces.
7. **A class/level attaches to a score only when the recommendation's subject *is* the
   score.** When the graded sentence prescribes a treatment and the score appears only in a
   footnote defining a term inside it, record the grade against the treatment and say so.
   `tbl_ehaf194-ILT4`'s **I / B** grades *"SAVR is recommended in patients <70 years of age,
   if the surgical risk is low"*; EuroSCORE II reaches that row only through footnote ᴅ,
   *"Surgical risk based on STS-PROM and EuroSCORE II <4% and Heart Team assessment"*. No node
   in the episode grades the act of using EuroSCORE II, and `chk_023_01_1a65491a` calls it
   "the most common" model without a class.
8. **A figure id comes from its title, never from the number printed in the body text.** The
   cross-reference `['ehad194-F12']` inside `chk_074_02_2ac60757` ("Where such scores are
   available, they should be used to guide primary prevention ICD implantation") does **not**
   point at `fig_ehad194-f12`, which is the LVOTO assessment protocol. The figure that
   actually carries the gene-specific ICD route is `fig_ehad194-f17`, "Implantation of
   implantable cardioverter defibrillators in patients with dilated cardiomyopathy or
   non-dilated left ventricular cardiomyopathy". `list_figures` + a title match is the only
   safe route; the same trap applies to tables, whose `number` collides across the `T` and
   `ILT` families (see the citation convention below).
9. **A published grade is copied as the source prints it.** A recommendation table prints a
class *and* a level; an algorithm figure usually prints a class alone - `fig_ehac237-f9`
says "(Class IIa)" and nothing else, and `fig_ehad194-f16` likewise. Do not complete the
level from a neighbouring row. Where prose states an action with no grade at all
(`chk_072_07_856b54d0` on Khorana thromboprophylaxis), say so rather than borrowing one.
10. **A claim of absence must name the scope that was searched, and the search must be
the whole corpus.** The 2026-12-24 closure wrote two sentences of this shape and both were
false on re-check: `euroscore_ii`'s "the 8.01 floor is printed for EuroSCORE II nowhere in
`ehaf194`, and the `<4% / 4-8% / >8%` triple is the STS-PROM tiering" - `tbl_ehaf194-T4`'s
2021 column and `fig_ehab395-f4` print ">8%" and "<4%" for "STS-PROM/EuroSCORE II"
*jointly*, so only the intermediate tier is STS-PROM's alone; and `has_bled`'s "the
corpus's only numeric HAS-BLED statement" - `chk_032_03_c9a81162` (`ehx419`) and
`chk_125_03_c866eb74` (`ehy339`) both print "HAS-BLED ≥3" as an ungraded high-risk cut.
An absence claim is the one kind of finding a test cannot catch (nothing asserts that a
string appears nowhere), so it owes the reader its scope: name the episodes searched, and
search them - `mcp__esc_guidelines_search <term>` with no `episode`, then per-episode for
the near misses. Prefer the narrow true claim ("no **2025** text prints an 8% EuroSCORE II
cut-off"; "no node prints a 2-point **band floor**") over the wide false one.

## Categories — assign exactly one per mention

| Category | Meaning |
|---|---|
| **band source** | the node prints this score's own risk categories / cut-offs |
| **action at a threshold** | the guideline attaches a clinical action **conditioned on this score's value**, with class + level printed |
| **tool endorsement only** | the guideline recommends **using the score**, but no action is conditioned on its value |
| **historical / incidental** | change table ("What is new" / "Revised recommendations"), superseded column, reference list, or a table about other trials |
| **no ESC presence** | not mentioned in any of the 42 episodes |

Also record, where applicable: **grounded but in a different episode than declared** (a
citation error, not missing evidence), and **score-limitation statements** ("less accurate in
high-risk patients", "may underestimate risk in…") — these are findings, not prose.

## Citation convention

- Episode → short title from `docs/audit/esc-index/episodes.json`.
- `tbl_<ep>-T<n>` → **"Table *n*"**; `tbl_<ep>-ILT<n>` → **"Recommendation Table *n*"**
  (verified from publisher HTML: 602 vs 580 printed labels). `fig_<ep>-f<n>` → **"Figure *n*"**.
  ⚠ `number` collides across the two table families — the words carry the disambiguation.
  Node titles are in `docs/audit/esc-index/nodes.jsonl`.
- Class and level are copied from the printed cells, never inferred.

## Negative claims — the rule that must not be skipped

A claim of the form "no node prints X", "ESC publishes no strata for Y", or "not found
anywhere in the corpus" is the **least reliable** claim in this audit. Two checkers used
during the verification pass silently matched nothing and would have produced a clean bill of
health out of thin air:

- an episode pattern `[a-z]{3}\d{3}` that never matched 4-letter codes (`ehaf194`,
  `ehaa612`) — it reported zero mismatches, when there were five;
- a node-id pattern that required `_` before the table number and assumed `chk_` ids carry an
  episode code — it reported **0 citations across 33 files**, when there were 307.

So every negative claim must record:

1. **the check that produced it** — the pattern, the search terms, the node set swept; and
2. **evidence the check can find a positive** — at least one known-true match the same check
   returns. A checker that matches nothing has not proved absence.

Prefer a bounded, falsifiable phrasing ("no node in `ehac237` prints REVEAL 2.0 category
boundaries; searched all 24 tables and §6.2.7") over an unbounded one ("ESC never publishes
REVEAL strata"). Where the sweep was not exhaustive, say so — `grace2`'s negative is marked
provisional for exactly this reason.

## Alias discipline

List every spelling you searched. A "not found" claim is only valid for the aliases listed.
Watch for compound forms ("STS-PROM/EuroSCORE II"), substring collisions (`SCORE2` hits
`SCORE2-OP`, `SCORE2-HF`, `EuroSCORE`), and abbreviation-vs-expansion (`sPESI` vs "simplified
Pulmonary Embolism Severity Index").

## Output file template

```markdown
# Grounding audit — `<calculator_id>`
**Declared episode**: <ep> (<short title>) · **Audited**: 2026-10-14

## 1. What the calculator declares
<guideline slots, band ladder floors, actions — verbatim from the module>

## 2. Aliases searched
<list>

## 3. Mentions found
For each: node id + printed label + section path, verbatim quote, category,
class/level as printed, and — for a threshold — whether it is CURRENT and where the
live definition lives.

## 4. Verdict per declared element
Table: declared | verdict | evidence. One row per guideline slot, per band floor, per action.

## 5. Risk meaning vs recommended action
Two short paragraphs, kept separate. What the score means (published strata, outcome,
horizon, limitations) vs what action follows (and whether any does).

## 6. Recommendations (not implemented)
Numbered. What should change, and what the corpus does not support.

## 7. Search trail
What was searched where, and the negatives — so a "not found" is auditable.
```

## What to return to the parent

**Do not paste the file back.** Return only:

```
<calculator_id> | declared_ep | category | bands_grounded(yes/partial/no) | actions_grounded | key finding (one line)
```
