# ESC Grounding Audit — 2026-10

**Scope**: all 33 registered calculators against the 42 loaded ESC guideline episodes.
**Method**: `docs/superpowers/plans/2026-10-14-esc-grounding-audit.md`; per-calculator contract `docs/audit/esc-grounding/METHOD.md`.
**Per-calculator detail**: `docs/audit/esc-grounding/<id>.md` (33 files).
**This is a report. No calculator, model, test or response shape was changed.**

---

## §A Summary

| Calculator | Episode | Category | Bands | Actions | One-line finding |
|---|---|---|---|---|---|
| `score2_op` | ehab484 | action at a threshold | ✅ grounded | ✅ grounded | Table 5 + Table 23 print the ≥15% / 7.5–<15% rules with Class I/C and IIa/C |
| `precise_dapt` | ehx419 | action at a threshold | ✅ grounded | ✅ grounded | Table 3: "Score ≥25 → Short DAPT" verbatim. *T7 class/level unconfirmed* |
| `hcm_risk_scd` | ehad194 | action at a threshold | ✅ grounded | ✅ grounded | Figure 16 prints <4% / ≥4–<6% / ≥6% with Class IIb/IIa/I |
| `pah_risk_4strata` | ehac237 | action at a threshold | ✅ grounded | ✅ grounded | Table 18 prints points 1–4 **and** the mean-and-round rule in a footnote |
| `cha2ds2_va` | ehae176 | action at a threshold | ✅ grounded | ✅ grounded | Recommendation Table 6: score ≥2 Class I/C, score 1 Class IIa/C |
| `cha2ds2_vasc` | ehaa612 | action at a threshold | ✅ grounded | ⚠️ lost | Bands exact, but **superseded** — 2024 AF replaced CHA2DS2-VASc with CHA2DS2-VA |
| `dapt` | ehx419 | band source | ✅ grounded | — | "high-risk score (i.e. ≥2)" in prose; band node should be Table 3. *T7 class/level unconfirmed* |
| `score2` | ehab484 | band source | ✅ grounded | ⚠️ lost | Both age buckets exact; two Class I/C + IIa/C actions unusable (flat ladder) |
| `score2_diabetes` | ehad192 | band source | ✅ grounded | ❓ unresolved | Table 7 prints all four boundaries; **recommendation cites a change table**. Whether a value-conditioned action exists was not settled |
| `geneva` | ehz405 | band source | ✅ grounded | ✅ correctly null | Table 5 is the sole band source; Table 17 Class I/A correct |
| `pesi` / `spesi` | ehz405 | band source | ✅ grounded | ✅ correctly null | Sharing Table 7 / Table 18 is legitimate — Table 7 prints both scores |
| `lqts_diagnostic_score` | ehac262 | band source (partial) | ⚠️ half | — | `>3` grounded (→3.5); the `1.5` rung is external Schwartz |
| `rcri` | ehac270 | tool endorsement only | ✅ correctly null | ✅ correctly null | ESC publishes score→outcome rates (0→4%…≥3→15%) that the payload never shows. *ILT2 class/level unconfirmed* |
| `smart2` | ehag098 | tool endorsement only (**graded**) | ✅ correctly null | ✅ correctly null | "use of the SMART2 risk score is recommended" — Class I, Level B |
| `smart` | ehab484 | tool endorsement only | ✅ correctly null | ✅ correctly null | Named, in the ESC CVD Risk app, **no class** |
| `reveal2_lite` | ehac237 | tool endorsement only | ⚠️ external | ✅ correctly null | Rightly refuses to borrow REVEAL 2.0's thresholds |
| `life_hf` / `life_preserved` | ehag100 | tool endorsement only | ✅ correctly null | ✅ correctly null | Named in §4.3; "may be considered"; no class for the scores |
| `score2_hf` / `smart2_hf` | ehag100 | tool endorsement only | ✅ correctly null | ✅ correctly null | Named in §4.1.2; **definition node is from ehag098** (episode mismatch) |
| `khorana` | ehac244 | action at a threshold | ❌ **contradicts** | ✅ grounded | ESC: ≥2 = high risk. Code: high starts at 3 — a Khorana-2 patient is banded intermediate *and* given the high-risk action |
| `reveal2` | ehac237 | action at a threshold | ⚠️ external | ✅ grounded | >7→8, >10→11 correct; **units of ">7"/">10" undetermined** (may be %, not points) |
| `has_bled` | ehae176 | tool endorsement only | ❌ **no source** | ✅ correctly null | Four-rung ladder with **no ESC strata anywhere**; 2024 Class III prohibition handled well |
| `pah_risk_3strata` | ehac237 | band source (partial) | ❌ **not grounded** | ⚠️ half | Table 16 has no points row and no derivation footnote — the 3-strata model is qualitative |
| `lmna_risk_vta` | ehad194 | tool endorsement only | ❌ **invalid citation** | ✅ correctly null | `bands` holds a PubMed string; ESC discusses 10% and ≥7% and criticises ≥7% |
| `pln_risk` | ehad194 | tool endorsement only | ❌ **invalid citation** | ✅ correctly null | Same; **identical 5.0/15.01 floors to lmna** — suspected copy-paste |
| `euroscore_ii` | ehaf194 | mixed | ⚠️ mis-cited | ❌ **2021 text** | `<4%` live in footnote ᴅ of Recommendation Table 4; `>8%` + TAVI action absent from 2025 |
| `duke_treadmill` | ehae177 | band source (partial) | ⚠️ half | ❓ **unconfirmed** | `−10` grounded (Class I/B); `5.0` external; action at `≥5.0` may fire on the *lowest*-risk group — but its source chunk `chk_021_03_6bfde87d` was never read, so this is a suspicion, not a finding |
| `grace2` | ehad191 | unresolved | ❌ **unsourced** | ? | Two band ladders with no source node; recommendation cites a change table. *The "no GRACE 2.0 categories" negative is provisional* |
| `qrisk3` | none | mentioned, not endorsed | ⚠️ external | ✅ correctly null | ESC cites QRISK3 as the ethnicity evidence in `ehab484` §3.3.2 |
| `framingham_hard_chd` | none | incidental | ⚠️ external | ✅ correctly null | One list-item mention in `ehae179` §4.2 |
| `prevent_cvd_base10y` | none | mentioned (different instrument) | ⚠️ external | ✅ correctly null | ESC names **PREVENT-HF**, not the base PREVENT equations |

---

## §B Grounded and correct
Twelve calculators have bands and actions that match the cited ESC text verbatim, with correct grid normalisation of strict inequalities (`>8%` → `8.01`, `>7` → `8`, `>3` → `3.5`).

The strongest cases — **`score2_op`, `precise_dapt`, `hcm_risk_scd`, `pah_risk_4strata`, `cha2ds2_va`** — are worth holding up as the standard: the guideline prints the instrument name, the numeric threshold, the action and (where applicable) the class and level, and the code reproduces all of it.

Two useful negatives: `geneva`/`pesi`/`spesi` were suspected of shared mis-citation and are **clean** — Table 7 genuinely prints both PESI and sPESI. And `rcri`, `smart`, `smart2`, `has_bled`, `reveal2_lite` show `NoBandsPublished` being the honest answer rather than an evasion.

## §C Grounded but mis-cited
| Calculator | Defect |
|---|---|
| `euroscore_ii` | `bands` cites **Table 4 "Revised recommendations"** (a *What is new* diff table). The live `<4%` is footnote ᴅ of **Recommendation Table 4** |
| `score2_diabetes` | `recommendation` cites **Table 3 "New recommendations"** — same change-table class of error |
| `grace2` | `recommendation` cites **Table 5 "Revised recommendations"** |
| `dapt` | `bands` cites the prose chunk rather than **Table 3**, which that chunk annotates and which `precise_dapt` correctly cites |
| `has_bled` | `definition` cites a **2020** node while declaring the **2024** episode |
| `life_preserved`, `score2_hf`, `smart2_hf` | `definition` cites `tbl_ehag098-T4` (2026 **CKD**) while declaring `ehag100` (2026 HF) |
| `khorana` | cited chunk is a **sentence fragment**; the governing clause sits in the uncited previous sibling |
| `lqts_diagnostic_score` | the band node's *title* is about genetic screening; the diagnostic criterion is in fact inside it. A title-based check would have wrongly failed this one |

## §D Not grounded, and cannot be
- **`framingham_hard_chd`** — one incidental list mention; no ESC endorsement, no strata, no action. `episode=None` + `primary_publication` is right.
- **`prevent_cvd_base10y`** — ESC names **PREVENT-HF**, a different equation. Nothing in the corpus concerns the base PREVENT CVD equations.
- **`qrisk3`** — ESC cites it as the *evidence* for ethnic risk multipliers, not as a recommended instrument.

None of these should be given a fabricated ESC anchor. All three are correctly declared; the report's contribution is that "no ESC presence" is the wrong label for them — they are **mentioned but not endorsed**, which is materially different.

## §E Not grounded, but can be — the recovery list
1. **`grace2`** — two complete band ladders with **no source node at all**. Highest priority: either find the current GRACE 2.0 category text in `ehad191` or convert both measures to `NoBandsPublished` with a stated reason.
2. **`has_bled`** — four rungs, no ESC strata in either AF edition. ESC's only bleeding statement is a Class III *prohibition* on using scores to decide anticoagulation.
3. **`pah_risk_3strata`** — floors 1.5/2.5 invented. The three-strata model is a qualitative read-across table; only the four-strata tool is scored.
4. **`lmna_risk_vta` / `pln_risk`** — `bands` fields hold PubMed citation strings, not node ids. Their identical 5.0/15.01 floors across two unrelated instruments suggest copying, not two independent publications agreeing. ESC actually discusses **10%** and **≥7%** for LMNA and reports that ≥7% overestimated risk (specificity 26%).
5. **`khorana`** — the band ladder contradicts the guideline it cites (ESC ≥2 = high; code high = ≥3).
6. **`duke_treadmill`** — the `5.0` floor is external, and the `at_least=5.0` action sits on the wrong side of an inverted scale.
7. **`reveal2`** — resolve whether Table 20's ">7"/">10" are points or percent before treating the actions as ESC-grounded.
8. **Lost actions** — `score2` and `cha2ds2_vasc` hold ESC actions with classes that the flat action ladder cannot express. Table 23 prints one recommendation with one class and **three** age-band thresholds in a single cell, so only `Action.at_least` needs to vary by bucket — a small change that recovers real clinical content.
9. **Missing class/level** — `score2_op`, `precise_dapt`, `hcm_risk_scd`, `cha2ds2_va`, `cha2ds2_vasc`, `duke_treadmill`, `score2_diabetes` all cite tables that print class and level; none carries them.
10. **`rcri` calibration** — ESC publishes score→outcome rates that no field currently surfaces.

## §F Tool endorsement only
ESC recommends **using** these scores without conditioning any action on their value: `rcri`, `smart`, `smart2`, `smart2_hf`, `score2_hf`, `life_hf`, `life_preserved`, `reveal2_lite`, `has_bled`, `lmna_risk_vta`, `pln_risk`.

Two refinements this group forces:
- **Endorsement can be graded.** `smart2` carries **Class I, Level B** ("the use of the SMART2 risk score is recommended…"), while `smart` carries none. "Tool endorsement" and "ungraded" are independent axes.
- **Endorsement can be a prohibition.** `has_bled`'s current ESC statement is Class III — *do not* use bleeding scores to decide anticoagulation. The escalation-only action model has no form for this; the standing warning is currently the only channel.
- **Endorsement can come with a validation caveat.** For `life_hf` and `life_preserved`, `ehag100` §4.3 (`chk_030_01_7dc0a3e4`) says:
  > "LIFE-HF included patients with LVEF ≤40% and LIFE-Preserved patients with LVEF ≥50%. **The ESC scores therefore need to be validated for HFrEF patients in the upper range of LVEF (>40%–49%)** and, ideally, in external samples across the entire LVEF spectrum before widespread implementation… **Although pharmacological treatments are indicated in patients with established HF regardless of estimated risks**, these risk scores may be helpful in identifying high-risk patients that may benefit from closer follow-up and to facilitate discussions around patient goals of care."

  Two things a caller must not infer from a LIFE-HF result: that the score is validated across the whole LVEF spectrum, and that a low score means treatment is withheld. Neither per-file caveat currently reaches the summary layer.

## §G Per-calculator detail
`docs/audit/esc-grounding/<id>.md` — 33 files, each with: declarations, aliases searched, every mention quoted verbatim with its category and printed class/level, a verdict table per declared element, risk-meaning vs recommended-action, recommendations (not implemented), and a search trail making every negative auditable.

## §H Citation appendix
`docs/audit/esc-index/` — `episodes.json` (42 short titles), `nodes.jsonl` (19,823 nodes with resolved labels), `GATE.md` (the citation gate).

Labels: `tbl_<ep>-T<n>` → **"Table *n*"**; `tbl_<ep>-ILT<n>` → **"Recommendation Table *n*"** (verified from publisher HTML: 602 vs 580 printed labels). ⚠️ `number` collides across the two families — `ehaf194` has both "Table 4" and "Recommendation Table 4". The words carry the disambiguation.

---

## Cross-cutting findings

1. **Footnotes carry the definitions, and search cannot find them.** Table 18's scoring rule and Recommendation Table 4's `<4%` both live in `content.structure.footnotes`, which is **not in the search index**. Any method relying on search alone will report these as absent.
2. **Change tables are being cited as authority.** Three calculators do. A "Revised recommendations" / "New recommendations" table under *What is new* is commentary; the live definition may sit elsewhere — as it did for `euroscore_ii`.
3. **Currency is invisible.** `cha2ds2_vasc` is grounded in a superseded instrument (2024 AF dropped the sex category); `dapt`/`precise_dapt` rest on a 2017 focused update while the 2023 ACS guideline is the current framework. Nothing in a result says which edition it came from.
4. **Corpus coverage gap.** `ehac237` has **no Recommendation-Table family at all** (only T1–T24), so PAH actions are readable only from figure algorithms. Absence of a node is not absence of a recommendation.
5. **Thresholds must bind to the instrument they are stated for.** The `<4 / 4–8 / >8` bands in `ehae177` belong to **STS-PROM**, in a passage preferring it to EuroSCORE II. `ehag100` names **PREVENT-HF**, not PREVENT. Matching numbers to the wrong instrument produces false "grounded" verdicts.
6. **A guideline can deny that a ladder exists.** `ehy394`: "There are no established cut-offs for low predicted surgical mortality based on the EuroSCORE II or STS score." That is a finding, not a gap in the search.
7. **"Class" is overloaded in the corpus, and a future Class/Level field must not collide with it.** `ehz405-T7` labels PESI's severity strata **"Class I … Class V"** — severity classes, not recommendation classes — two nodes away from `ehz405-T18`, which carries genuine recommendation classes (I, IIa, IIb) for the same clinical pathway. The code already guards this deliberately: `PESI_PUBLISHED_CLASS` maps each band slug back to the published string ("Class I (Very Low Risk)") precisely so it cannot be re-derived wrongly. Any `recommendation_class` field must be unambiguous against a published band label that ESC itself spells "Class I".
8. **Confidence is not uniform across this report.** Five claims are carried on trust rather than verified against node text — `rcri`'s ILT2 grade, `dapt` and `precise_dapt`'s T7 grade, `grace2`'s negative result, and `duke_treadmill`'s action source `chk_021_03_6bfde87d`, which underpins the sharpest suspicion in §E but was never opened. See `docs/audit/esc-grounding-VERIFICATION.md` §2.3.

## What this report deliberately does not do
It does not change any calculator, model, test or response shape, and it does not specify the Class/Level data model. That work should follow from §E and §F — adding a grade field before knowing which actions survive this audit would encode the current mistakes in a tidier type.
