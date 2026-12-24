# Grounding audit — `smart`
**Declared episode**: `ehab484` (2021 ESC CVD prevention) · **Audited**: 2026-10-14

## 1. What the calculator declares
```
definition="chk_019_22_ff92f56e"
recommendation="chk_019_22_ff92f56e (referenced; no recommendation class assigned to the original SMART score)"
primary_publication="Estimation of recurrent atherosclerotic cardiovascular event risk in patients
   with established cardiovascular disease: the SMART risk score algorithm."
bands: not declared
measure ascvd_risk_10y  bands=NoBandsPublished(reason)  actions: none
```

## 2. Aliases searched
`SMART`, `Secondary Manifestations of Arterial Disease`, `SMART2`, `SMART3`, `EUROASPIRE`, `residual CVD risk`, `stable ASCVD`.

## 3. Mentions found

**(a) §3.2.3, `chk_019_22_ff92f56e` — TOOL ENDORSEMENT ONLY.**
> "Risk stratification tools for secondary prevention include the **SMART (Secondary Manifestations of Arterial Disease) risk score (available in the ESC CVD Risk app)** for estimating 10-year residual CVD risk in patients with **stable ASCVD, defined as CAD, PAD, or cerebrovascular disease**, and the **EUROASPIRE** risk model, which estimates 2-year risk of recurrent CVD in patients with stable CAD."

No class, no level, no action conditioned on a SMART value.

**(b) Table 23 — the recommendation table for this section names SCORE2 and SCORE2-OP, not SMART.**
Its rows cover apparently healthy people; secondary-prevention estimation is not graded there.

**(c) `ehab484` Table 4 footnote abbreviations** list SMART among the risk-estimation methods for patient categories (established ASCVD), without a class.

## 4. Verdict per declared element
| Declared | Verdict | Evidence |
|---|---|---|
| `episode=ehab484` | **Correct** | the score is named and described here |
| `definition=chk_019_22_ff92f56e` | **Correct** | that chunk is where SMART is introduced, with its indication and its app availability |
| `recommendation=` same chunk, "no recommendation class assigned" | **Correct** | verified: no class/level anywhere for the original SMART score in this episode |
| `bands` not declared + `NoBandsPublished` | **Correct** | ESC publishes no categories for SMART |
| no actions | **Correct** | no ESC action is conditioned on a SMART value |
| `primary_publication` | **Appropriate** | external grounding, honestly labelled |

## 5. Risk meaning vs recommended action
**Meaning.** SMART estimates 10-year residual CVD risk in patients with established stable ASCVD (CAD, PAD or cerebrovascular disease). ESC describes it, notes it ships in the ESC CVD Risk app, and offers EUROASPIRE as an alternative for 2-year risk in stable CAD. **No strata are published.**

**Action.** None conditioned on the score. ESC's secondary-prevention treatment recommendations key on diagnosis and risk-factor status, not on a SMART value.

## 6. Recommendations (not implemented)
1. This is a clean **tool-endorsement-only** case, correctly declared. Use it with `reveal2_lite` as the reference pair for that category.
2. The "available in the ESC CVD Risk app" detail is a genuine ESC endorsement of the instrument and worth surfacing — it distinguishes SMART from scores ESC merely mentions.
3. Distinguish from `smart2` (declared in `ehag098`, which *does* carry a Class I/Level B recommendation) — the original SMART has no class, and a reader could easily assume the later instrument's grade applies here.

## 7. Search trail
`get_node` on `chk_019_22_ff92f56e`; `list_tables` for `ehab484`; searches for SMART/EUROASPIEL spellings. Negative: no SMART strata, class, level or value-conditioned action anywhere in `ehab484`.
