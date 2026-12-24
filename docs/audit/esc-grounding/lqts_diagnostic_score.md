# Grounding audit — `lqts_diagnostic_score`
**Declared episode**: `ehac262` (2022 ESC ventricular arrhythmias / SCD prevention) · **Audited**: 2026-10-14

## 1. What the calculator declares
```
definition="tbl_ehac262-T10"  bands="chk_055_02_e97522ca"
recommendation="chk_055_02_e97522ca (diagnostic criterion: QTc >=480 ms or LQTS risk score >=3.5
   for clinical diagnosis; no recommendation class assigned to the score itself)"
measure lqts_points  BandLadder: low/None · intermediate/1.5 · high/3.5
```
Citations: `tbl_ehac262-T10` = **Table 10 — "Modified long QT syndrome diagnostic score"** (§7.2.2); `chk_055_02_e97522ca` = body text §7.2.2.

## 2. Aliases searched
`LQTS`, `long QT syndrome`, `LQTS risk score`, `diagnostic score`, `QTc`.

## 3. Mentions found

**(a) `chk_055_02_e97522ca` — BAND SOURCE for the high boundary.**
> "This panel of experts has confirmed the diagnostic criteria proposed in the previous version of the guidelines: **a QTc ≥480 ms or a LQTS risk score >3** (`ehac262-T10`) **for clinical diagnosis**… In the presence of arrhythmic syncope or CA, a QTc ≥460 ms is sufficient to consider a diagnosis of LQTS."

**(b) Table 10 — the scoring instrument.** Prints points per finding: QTc ≥480 ms = 3.5; QTc 460–479 = 2.0; QTc 450–459 (males) = 1.0; exercise-recovery QTc ≥480 = 1.0; torsade de pointes = 2.0; T-wave alternans = 1.0; notched T wave in 3 leads = 1.0; low heart rate for age = 0.5; syncope with stress = 2.0 / without stress = 1.0; family member with definite LQTS = 1.0; unexplained SCD <30y in first degree = 0.5; pathogenic mutation = 3.5. **No category table.**

## 4. Verdict per declared element
| Declared | Verdict | Evidence |
|---|---|---|
| `definition=T10` | **Correct** | Table 10 is the score |
| `bands=chk_055_02_e97522ca` | **Correct, and my initial suspicion was wrong** | the chunk titled "Genetic screening identifies a mutation…" *does* contain the diagnostic criterion. Judging a node by its title would have mis-classified it — a caution for the whole audit |
| floor `3.5` | **FULLY GROUNDED** | ESC says "LQTS risk score **>3**"; points move in 0.5 increments, so >3 normalises to `at_least=3.5` exactly. The module's prose "≥3.5" is the grid form of ESC's ">3" |
| floor `1.5` | **NOT GROUNDED in ESC** | no node in `ehac262` states a low/intermediate boundary. The ≤1 / 2–3 / ≥4 probability bands are the external Schwartz convention |
| band names low/intermediate/high | **Calculator-authored** | ESC's vocabulary is diagnostic ("for clinical diagnosis"), not probability strata |
| "no recommendation class assigned to the score itself" | **Correct** | the criterion is a diagnostic statement, not a graded recommendation |
| missing scope caveat | **Gap** | the same sentence adds a lower bar — QTc ≥460 ms suffices with arrhythmic syncope or cardiac arrest — which the score-based band cannot express |

## 5. Risk meaning vs recommended action
**Meaning.** The modified LQTS diagnostic score sums ECG, clinical-history, family-history and genetic points. ESC publishes one threshold: **>3 supports clinical diagnosis**. No probability categories.

**Action.** This is a **diagnostic** instrument, not a risk-stratification one — no ESC treatment action is keyed to its value.

## 6. Recommendations (not implemented)
1. Label the `1.5` rung as external; ESC gives only the >3 diagnostic cut.
2. Surface the QTc ≥460 ms-with-syncope/CA alternative criterion.
3. Note the instrument class: diagnosis, not prognosis. A caller reading `low/intermediate/high` may infer prognostic stratification that ESC never claims.

## 7. Search trail
`get_node` on `tbl_ehac262-T10` (all 13 rows) and `chk_055_02_e97522ca` via search (full text). Negative: no LQTS probability categories anywhere in `ehac262`.
