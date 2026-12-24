# Phase 0 — Index & citation gate

Generated 2026-10-14 from `esc-scraper/node_graphs/` (42 episodes, 19,823 nodes indexed).
Artifacts: `episodes.json` (42 short titles), `nodes.jsonl` (all nodes with resolved labels).

## Gate results against the 33 calculators

75 cited guideline slots (`definition` / `bands` / `recommendation`). **73 resolve to a real
node; 2 do not.**

### A. Unresolvable citations — a citation string in a node-id field

| Calculator | Slot | Value |
|---|---|---|
| `lmna_risk_vta` | `bands` | `Wahbi et al. Development and Validation of a New Risk Prediction Score for Life…` |
| `pln_risk` | `bands` | `Verstraelen TE, et al. Prediction of ventricular arrhythmia in phospholamban p.A…` |

Both are PubMed references placed where a node id belongs. Not a formatting nit: it means
those calculators' band ladders have **no named ESC source at all**.

### B. Episode mismatch — declared episode differs from the cited node's episode

| Calculator | Slot | Declared | Cites |
|---|---|---|---|
| `has_bled` | `definition` | `ehae176` (2024 AF) | `tbl_ehaa612-T10` (2020 AF) |
| `has_bled` | `recommendation` | `ehae176` | `tbl_ehaa612-T29` (2020 AF) + `tbl_ehae176-ILT12` (2024 AF) |
| `life_preserved` | `definition` | `ehag100` (2026 HF) | `tbl_ehag098-T4` (2026 CKD) |
| `score2_hf` | `definition` | `ehag100` | `tbl_ehag098-T4` (2026 CKD) |
| `smart2_hf` | `definition` | `ehag100` | `tbl_ehag098-T4` (2026 CKD) |

`has_bled` is the clearest: it declares the 2024 AF guideline but its definition and
recommendation both rest on 2020 AF nodes. The three HF calculators share one definition node
from the 2026 CKD guideline — possibly correct (that table compares risk equations), but the
declared episode is then wrong.

### C. Change-table sources — a "What is new" table cited as authority

| Calculator | Slot | Node | Title | Path |
|---|---|---|---|---|
| `euroscore_ii` | `bands` | `tbl_ehaf194-T4` | "Revised recommendations" | 2. Introduction > 2.1. What is new |
| `grace2` | `recommendation` | `tbl_ehad191-T5` | "Revised recommendations" | 2. Introduction > 2.4. What is new |
| `score2_diabetes` | `recommendation` | `tbl_ehad192-T3` | "New recommendations" | 2. Introduction > 2.2. What is new |

Confirmed by the calibration run for `euroscore_ii`: a change table is commentary, and the
live definition may sit elsewhere (there, footnote ᴅ of Recommendation Table 4). `grace2` and
`score2_diabetes` need the same trace.

### D. Footnote exposure

41 distinct nodes are cited; **16 of them carry footnotes** in
`content.structure.footnotes`. Footnote text is **not in the search index** — it is only
reachable by `get_node` on the owning table. Any audit step that relies on search alone will
miss numeric definitions ESC parks in footnotes.

## Note on the gate itself

The first version of this gate silently reported zero episode mismatches: the episode pattern
was `[a-z]{3}\d{3}`, but episode codes are 4 letters + 3 digits (`ehaf194`, `ehaa612`), so it
never matched. Fixed to `[a-z]{3,4}\d{3}`. A checker that cannot match anything reports
success. Every negative result in this audit should be read as "the pattern matched at least
one positive somewhere."
