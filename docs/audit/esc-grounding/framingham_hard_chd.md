# Grounding audit — `framingham_hard_chd`
**Declared episode**: `None` (external grounding only) · **Audited**: 2026-10-14

## 1. What the calculator declares
```
guideline: episode=None, definition=None, bands=None, recommendation=None
primary_publication="D'Agostino RB Sr, et al. General cardiovascular risk profile for use in primary
   care: the Framingham Heart Study. Circulation 2008;117:743-753."
measure hard_chd_risk_10y  BandLadder: low/None · moderate/10.0 · high/20.0   actions: none
```

## 2. Aliases searched
`Framingham`, `Framingham risk score`, `Framingham Heart Study`, `hard coronary heart disease`, `hard CHD`.

## 3. Mentions found — **Framingham IS in the corpus, but only in a list**

**(a) `ehae179` (2024 ESC peripheral arterial and aortic diseases) §4.2, `chk_013_01_e42cf959`.**
> "Traditional risk factors in tools like **Framingham**, Reynolds, Atherosclerotic Cardiovascular Disease (ASCVD) risk estimator Plus (United States of America), SCORE2…, SCORE2-Diabetes…, and SCORE2-OP… (Europe) also contribute to PAAD's pathophysiology and development."

Category: **historical / incidental** — Framingham appears as the first item in a list of named tools, in a sentence about risk *factors*, not about the instrument. No class, no level, no threshold, no strata.

**(b) `ehz455` (2019 ESC/EAS dyslipidaemias)** discusses risk-estimation systems generally and recommends **SCORE**; Framingham is not named in the passages retrieved.

## 4. Verdict per declared element
| Declared | Verdict | Evidence |
|---|---|---|
| `episode=None` | **Correct** | no ESC guideline endorses Framingham as an instrument; the one mention is a passing list item |
| `bands=None` | **Correct** | no ESC node prints Framingham strata |
| ladder `10.0` / `20.0` | **NOT ESC** | external (D'Agostino 2008). Correctly attributed |
| no actions | **Correct** | no ESC action conditioned on a Framingham value |
| `primary_publication` | **Correct and necessary** | |

## 5. Risk meaning vs recommended action
**Meaning.** The Framingham general CVD risk profile estimates 10-year risk of hard CHD. ESC does not stratify it and does not recommend it; the 2024 PAD guideline mentions it only while listing tools whose risk factors overlap with aortic/peripheral disease.

**Action.** None in ESC.

## 6. Recommendations (not implemented)
1. No change warranted. This is the corpus's cleanest **no ESC endorsement** case, and the module's `episode=None` + `primary_publication` handling is right.
2. Worth recording in the master report that the single Framingham mention exists, so a future "is this score in ESC?" query does not answer a flat no.

## 7. Search trail
Global searches for Framingham spellings across 42 episodes; `ehae179` §4.2 chunk read in full; `ehz455` risk-estimation section surveyed. Negative: no Framingham strata, class, level or value-conditioned action anywhere.

## Status (2026-12-24)

Item 1 held; item 2 applied, and one corpus mention this audit did not find is now named. The ladder is untouched: `low/None · moderate/10.0 · high/20.0`, `episode=None`.

| §6 item | Now |
|---|---|
| 1. No change warranted | **Held.** `episode` stays `None`, `primary_publication` still carries D'Agostino 2008, no actions declared (`TestMeasureDeclaration::test_the_measure_declares_no_actions`). |
| 2. Record the single mention | **Applied, and widened.** `guideline.bands` names two hits: `chk_013_01_e42cf959` ("Section 4.2. Risk factors in the 2024 ESC Guidelines for the management of peripheral arterial and aortic diseases"), the list item this audit found, and `chk_079_03_c94b0083` ("Section 8.1.2 Pseudo-resistant hypertension in the 2018 ESC/ESH Guidelines for the management of arterial hypertension"), which prints "a Framingham 10 year coronary risk score >20%" among the features associated with resistant hypertension — a different outcome, a different use, no category for `hard_chd_risk_10y`. The same string names the ladder's author: "The 10% / 20% ladder is the NCEP ATP III 10-year category scheme the score has always been read against, not an ESC threshold". Pinned by `TestNoEscAnchor::test_bands_name_the_ladder_source_and_the_only_corpus_number`. |

The `no_esc_anchor` warning this module has carried since 2026-10-11 is now an invariant rather than a convention: `tests/test_band_action_consistency.py::test_a_calculator_without_an_esc_anchor_carries_its_reason_in_the_result`. §7's negative still stands — the >20% mention is not a value-conditioned action — and `guideline.bands` says so instead of leaving the string to imply endorsement. With `episode=None` there is no edition to print, so `guideline.edition` stays null and the external grounding stays in `primary_publication`.
