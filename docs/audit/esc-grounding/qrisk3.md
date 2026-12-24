# Grounding audit — `qrisk3`
**Declared episode**: `None` (external grounding only) · **Audited**: 2026-10-14

## 1. What the calculator declares
```
guideline: episode=None, definition=None, bands=None, recommendation=None
primary_publication="Hippisley-Cox J, Coupland C, Brindle P. Development and validation of QRISK3
   risk prediction algorithms… BMJ 2017;357:j2099. PMID 28637794."
measure cvd_risk_10y  BandLadder: low/None · moderate/5.0 · high/10.0   actions: none
```

## 2. Aliases searched
`QRISK3`, `QRISK`, `QRISK2`, `JBS3`, `ethnicity risk multiplier`.

## 3. Mentions found — **QRISK3 IS in the ESC corpus**

**(a) `ehab484` §3.3.2 Ethnicity, `chk_023_01_af86d4a3` — substantive, and uncited by the module.**
> "Europe includes many citizens whose ethnic background originates in countries such as India, China, North Africa, and Pakistan. Given the considerable variability in ASCVD risk factors between immigrant groups, **no single CVD risk score performs adequately in all groups.** Rather, the use of a multiplying factor would be helpful… **The most contemporary relevant data come from the QRISK3 findings in the UK**, although this focuses on a wider range of CVD outcomes and not simply on CVD mortality."

Category: **incidental / evidence-citation** — QRISK3 is cited as the *source of ethnicity data*, not as a recommended instrument. The following chunk (`chk_023_02_c8073f93`) proposes correction factors "based on data from the UK".

**(b) No recommendation table anywhere in the 42 episodes names QRISK3.**

## 4. Verdict per declared element
| Declared | Verdict | Evidence |
|---|---|---|
| `episode=None` | **Defensible but incomplete** | ESC never recommends QRISK3 as an instrument, so no episode anchors it. But ESC *does* cite it, in the 2021 CVD prevention guideline, as the best available evidence on ethnic risk adjustment. That mention is currently invisible |
| `bands=None` | **Correct** | no ESC node prints QRISK3 strata |
| ladder `5.0` / `10.0` | **NOT ESC** | external. Note these coincide with SCORE2's 50–69y boundaries (Table 5: <5% / 5–<10% / ≥10%) — a coincidence a reader could easily mistake for ESC grounding |
| no actions | **Correct** | no ESC action conditioned on a QRISK3 value |
| `primary_publication` | **Correct and necessary** | the only honest anchor available |

## 5. Risk meaning vs recommended action
**Meaning.** QRISK3 estimates 10-year CVD risk in the UK primary-care population, including ethnic and comorbidity terms SCORE2 omits. ESC publishes no strata for it and does not recommend it.

**Action.** None in ESC. ESC's only use of QRISK3 is as evidence that European scores under-perform across ethnic groups.

## 6. Recommendations (not implemented)
1. Keep `episode=None` — correct — but consider surfacing the `ehab484` §3.3.2 citation as a **context note**, since it is ESC telling the caller something material about this score's advantage and its limits ("focuses on a wider range of CVD outcomes and not simply on CVD mortality").
2. Flag the numeric coincidence with SCORE2's age-50–69 boundaries. Identical bands on different instruments invite conflation.
3. This is **not** a "no ESC presence" case. It is "ESC mentions it, ESC does not endorse it" — a distinct finding the report's taxonomy should keep separate.

## 7. Search trail
Global searches for QRISK3/QRISK across all 42 episodes; `ehab484` §3.3.2 chunks read in full. Negative: no QRISK3 strata, class, level or value-conditioned action in any episode.
