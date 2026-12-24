# Grounding audit — `prevent_cvd_base10y`
**Declared episode**: `None` (external grounding only) · **Audited**: 2026-10-14

## 1. What the calculator declares
```
guideline: episode=None, definition=None, bands=None, recommendation=None
primary_publication="Khan SS, et al. Development and validation of the American Heart Association's
   PREVENT equations. Circulation 2024;149:430-449."
measures:
  total_cvd_risk_10y      NoBandsPublished
  ascvd_risk_10y          BandLadder: low/None · borderline/3.0 · intermediate/5.0 · high/10.0
  heart_failure_risk_10y  NoBandsPublished
  chd_risk_10y            NoBandsPublished
  stroke_risk_10y         NoBandsPublished
```

## 2. Aliases searched
`PREVENT`, `PREVENT equations`, `AHA PREVENT`, `PREVENT-HF`, `American Heart Association risk calculator`.

## 3. Mentions found — **PREVENT IS in the corpus, but as a different instrument**

**(a) `ehag100` (2026 ESC heart failure) §4.1.2, `chk_024_01_5845df18` — TOOL ENDORSEMENT, weak, and for PREVENT-HF specifically.**
> "To assist in more individualized HF risk estimation, **the use of risk scores may be considered.**… several risk scores for primary HF prevention have been developed. **The American Heart Association (AHA) PREVENT-HF risk score and the ESC SCORE2-HF were both derived to estimate risk in people without pre-existing HF over a 10- and 30-year horizon.** The ESC risk scores have been calibrated for low-, moderate-, high-, and very high-risk countries to fit the European population. The ESC SMART2-HF risk score was derived to estimate 10-year risk of HF in people with pre-existing ASCVD."

Category: **tool endorsement only** — "may be considered", no class, no threshold, no strata. And the named instrument is **PREVENT-HF**, the heart-failure-specific equation, not the base PREVENT CVD equations this calculator implements.

**(b) `ehag098` (2026 ESC CVD and CKD) §4.2.1** compares SCORE2, SCORE2-OP, the CKD Add-On and SCORE2-Diabetes. **PREVENT is not among them.**

## 4. Verdict per declared element
| Declared | Verdict | Evidence |
|---|---|---|
| `episode=None` | **Correct** | ESC does not endorse the base PREVENT equations. The one mention is PREVENT-HF in the 2026 HF guideline |
| `bands=None` | **Correct** | no ESC node prints PREVENT strata |
| `ascvd_risk_10y` ladder `3.0 / 5.0 / 10.0` | **NOT ESC, and unverified against any loaded source** | the four-rung borderline/intermediate/high scheme is AHA's, not ESC's. Nothing in the 42 episodes corroborates it, and the repo carries no copy of the AHA category table to check it against |
| four `NoBandsPublished` measures | **Correct** | ESC publishes no categories for any PREVENT outcome |
| no actions | **Correct** | no ESC action conditioned on a PREVENT value |
| `primary_publication` | **Correct and necessary** | |

**Instrument-identity risk.** A caller who reads `ehag100` §4.1.2 and then reaches for this calculator will be reading about **PREVENT-HF**, a different equation with a different outcome. The names are close enough to conflate and the corpus contains no statement about the base PREVENT CVD equations at all.

## 5. Risk meaning vs recommended action
**Meaning.** The AHA PREVENT equations estimate 10-year risk of total CVD, ASCVD, HF, CHD and stroke. ESC publishes no strata for any of them and does not recommend the base equations.

**Action.** None in ESC for the base equations. For PREVENT-HF, ESC says only that using a risk score "may be considered" when individualising HF risk.

## 6. Recommendations (not implemented)
1. Keep `episode=None`. Optionally record the `ehag100` §4.1.2 mention **with an explicit note that it concerns PREVENT-HF, not these equations** — otherwise the citation would misrepresent the corpus.
2. The `ascvd_risk_10y` ladder is the only band scheme in the corpus with **no corroborating source of any kind** in the loaded material. If the AHA category table is not in scope for grounding, say so on every result rather than presenting four named bands as settled.
3. Five measures, four of them unbanded, one banded on an unverified scheme — this calculator is the strongest argument in the corpus for distinguishing "ESC publishes no categories" from "nobody has checked whether anyone does".

## 7. Search trail
Global searches for PREVENT spellings across 42 episodes; `ehag100` §4.1.2 and `ehag098` §4.2.1 read. Negative: no base-PREVENT strata, class, level or value-conditioned action anywhere; no ESC statement about the base PREVENT CVD equations at all.

## Status (2026-12-24)

Items 1 and 2 applied; item 3 was a taxonomy instruction to the master report, and the declarations now draw the same line. Ladder untouched: `low/None · borderline/3.0 · intermediate/5.0 · high/10.0` on `ascvd_risk_10y`; the other four measures stay `NoBandsPublished` on the shared reason.

| §6 item | Now |
|---|---|
| 1. Keep `episode=None`; record the `ehag100` §4.1.2 mention with an explicit "this is PREVENT-HF" note | **Applied as declared text.** `guideline.recommendation` cites `chk_024_01_5845df18` (**Section 4.1.2. Risk scores for individuals without heart failure in the 2026 ESC Guidelines for the management of heart failure**) and names the instrument risk outright: "a mention of a different PREVENT instrument, not an endorsement of these CVD equations; no ESC guideline assigns this calculator a class". `episode` stays `None`, so the mention is labelled rather than turned into an anchor. |
| 2. Say on every result that the band scheme has no corroborating source | **Applied in `guideline.bands`**: "no corpus node corroborates this ladder… The 3% / 5% / 10% ASCVD rungs come from the AHA PREVENT publication alone, carried in `primary_publication`; ESC bands this population with the SCORE2 family", beside the standing `no_esc_anchor` warning. Pinned by `TestCalculatorMetadata::test_bands_say_the_ladder_has_no_corroborating_source` and `::test_guideline_has_no_esc_anchor`; `TestBandParityWithTheOldThresholds::test_every_grid_value_keeps_its_old_band` proves the disclosure moved no patient between bands. |
| 3. Distinguish "ESC publishes no categories" from "nobody has checked" | **Held in the wording.** The four unbanded measures state that "the PREVENT base equations publish 10-year risk categories for ASCVD only" — a claim about the AHA publication, sourced to `primary_publication` — while `no_esc_anchor` carries the ESC-side half. The audit's strongest point stands unchanged: this is the only band scheme in the corpus with no corroborating source of any kind in the loaded material. |

§1 is the one record here that has since moved: the module now declares `bands` and `recommendation` strings alongside `episode=None`, where the audit saw all three null. `guideline.edition` stays null with no episode to date it against.
