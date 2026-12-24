"""QRISK3 cardiovascular risk calculator implementation.

QRISK3 is a validated cardiovascular risk prediction tool used to estimate
a patient's 10-year risk of developing cardiovascular disease. It is widely
used in UK primary care to support decisions about risk reduction, including
lifestyle advice and statin therapy.

One measure is returned: `cvd_risk_10y`, the 10-year risk of cardiovascular disease
in percent at 2 dp, banded `low` / `moderate` / `high` against the 5% and 10%
thresholds the score is used with. QRISK3 has no ESC anchor — the audit records
episode `—` and NICE as the recommending body — so `Guideline.episode` is null,
`primary_publication` carries the BMJ 2017 development paper, and every result
emits a `no_esc_anchor` warning (design §16 step 4). `guideline.bands` and
`.recommendation` record what the corpus actually does with QRISK3 - one mention,
in `ehab484` Sec 3.3.2, not a definition - and flag that ESC's own 5% / 10%
categories in `ehab484` Table 5 are SCORE2's, not this score's.

The module keeps its `max(0.0, min(100.0, risk_pct))` guard untouched, but the
guard is inert for every input the model accepts: `1 - S ** exp(a)` with `0 < S < 1`
and `exp(a) > 0` is confined to `(0, 100]`. The ceiling is reached at the top
corner without any underflow — `math.pow` there is 3.09e-28, and `1 - 3.09e-28`
rounds to exactly 1.0 in binary64 — so the guard can never change a number. Design
§9.4 triggers the disclosure on the value rather than on the presence of a clamp,
so a reported value at or above 95% is named by a `saturation_risk` warning, and
`result_clamped` would appear only on the branch where the guard actually bites —
which the migration sweep found in 0 of 576,000 grid rows.

Based on the implementation provided by https://github.com/emilyherrett/qrisk_cprd_gold/

Reference:
    - Hippisley-Cox J, Coupland C, Brindle P. Development and validation of QRISK3
      risk prediction algorithms to estimate future risk of cardiovascular disease:
      prospective cohort study. BMJ 2017;357:j2099. PMID 28637794.
"""

import math
from typing import Any, Annotated, Dict, Literal

from pydantic import BeforeValidator, Field

from cardioriskmcp.core.base import (
    BaseCalculator,
    CalculatorInput,
    Computation,
    normalize_sex,
)
from cardioriskmcp.core.declaration import Band, BandLadder, MeasureSpec
from cardioriskmcp.core.envelope import Guideline, Warning


# =========================================================
# NORMALIZER
# =========================================================

def _normalize_to_key(v: Any) -> str:
    """Normalize a string value to a snake_case key."""
    if isinstance(v, str):
        return v.strip().lower().replace(" ", "_").replace("-", "_")
    return str(v).lower()


# =========================================================
# QRISK3 MODEL COEFFICIENTS (QRISK3-2017)
# =========================================================

# Baseline 10-year survival by sex
_FEMALE_SURVIVOR_10 = 0.988876402378082
_MALE_SURVIVOR_10 = 0.977268040180206

# Sex-specific coefficient tables
_QRISK3_COEFFICIENTS: Dict[str, Dict[str, Any]] = {
    "female": {
        # Fractional polynomial exponents for age transforms
        "transform": {"age_1": -2, "age_2": 1},

        # Centering means for continuous variables
        "centre": {
            "age_1": 0.053274843841791,
            "age_2": 4.332503318786621,
            "bmi_1": 0.154946178197861,
            "bmi_2": 0.144462317228317,
            "ratio": 3.47632646560669,
            "sbp": 123.13001251220703,
            "sbps5": 9.002537727355957,
            "town": 0.392308831214905,
        },

        # Continuous variable coefficients
        "continuous": {
            "age_1": -8.138810924772619,
            "age_2": 0.797333766896991,
            "bmi_1": 0.292360922754601,
            "bmi_2": -4.151330021383767,
            "ratio": 0.153380358208026,
            "sbp": 0.013131488407103,
            "sbps5": 0.007889454101459,
            "town": 0.077223790588590,
        },

        # Boolean condition coefficients
        "boolean": {
            "atrial_fibrillation": 1.592335496926966,
            "atypical_antipsychotic": 0.252376420701156,
            "corticosteroids": 0.595207253046019,
            "migraine": 0.301267260870345,
            "rheumatoid_arthritis": 0.213648034351819,
            "chronic_kidney_disease": 0.651945694938458,
            "severe_mental_illness": 0.125553080588202,
            "systemic_lupus_erythematosus": 0.758809386542677,
            "treated_hypertension": 0.50931593683423,
            "diabetes_type1": 1.726797751053735,
            "diabetes_type2": 1.068877324461547,
            "family_history_cvd": 0.454453190208962,
            "erectile_dysfunction": 0.0,
        },

        # Interaction: age_1 x condition
        "interaction_age_1": {
            "smoking_ex_smoker": -4.705716178585189,
            "smoking_light_smoker": -2.743038340357334,
            "smoking_moderate_smoker": -0.866080888293922,
            "smoking_heavy_smoker": 0.902415623697106,
            "atrial_fibrillation": 19.93803488954656,
            "corticosteroids": -0.984080452359363,
            "migraine": 1.7634979587873,
            "chronic_kidney_disease": -3.587404773169411,
            "systemic_lupus_erythematosus": 19.69030373863829,
            "treated_hypertension": 11.872809733921812,
            "diabetes_type1": -1.244433271432075,
            "diabetes_type2": 6.86523420000096,
            "bmi_1": 23.80262341214174,
            "bmi_2": -71.18494769208701,
            "family_history_cvd": 0.994678079404351,
            "sbp": 0.034131842338615,
            "town": -1.030118080203564,
        },

        # Interaction: age_2 x condition
        "interaction_age_2": {
            "smoking_ex_smoker": -0.075589244643193,
            "smoking_light_smoker": -0.119511928748671,
            "smoking_moderate_smoker": -0.103663063975719,
            "smoking_heavy_smoker": -0.139918535917184,
            "atrial_fibrillation": -0.076182651011163,
            "corticosteroids": -0.120053649467425,
            "migraine": -0.0655869178987,
            "chronic_kidney_disease": -0.226888730864425,
            "systemic_lupus_erythematosus": 0.077347949679016,
            "treated_hypertension": 0.000968578235882,
            "diabetes_type1": -0.287240646244889,
            "diabetes_type2": -0.097112252590695,
            "bmi_1": 0.523699589336644,
            "bmi_2": 0.045744190122324,
            "family_history_cvd": -0.076885051698423,
            "sbp": -0.001508250142327,
            "town": -0.031593414674962,
        },
    },

    "male": {
        # Fractional polynomial exponents for age transforms
        "transform": {"age_1": -1, "age_2": 3},

        # Centering means for continuous variables
        "centre": {
            "age_1": 0.234766781330109,
            "age_2": 77.28408050537109,
            "bmi_1": 0.149176135659218,
            "bmi_2": 0.141913309693336,
            "ratio": 4.300998687744141,
            "sbp": 128.57157897949219,
            "sbps5": 8.756621360778809,
            "town": 0.52630490064621,
        },

        # Continuous variable coefficients
        "continuous": {
            "age_1": -17.839781666005575,
            "age_2": 0.002296488060577,
            "bmi_1": 2.456277666053636,
            "bmi_2": -8.301112231471135,
            "ratio": 0.173401968563271,
            "sbp": 0.012910126542553,
            "sbps5": 0.01025191429129,
            "town": 0.033268201277287,
        },

        # Boolean condition coefficients
        "boolean": {
            "atrial_fibrillation": 0.882092369280547,
            "atypical_antipsychotic": 0.130468798551735,
            "corticosteroids": 0.454853997504455,
            "erectile_dysfunction": 0.222518590867054,
            "migraine": 0.255841780741599,
            "rheumatoid_arthritis": 0.209706580139566,
            "chronic_kidney_disease": 0.718532612882744,
            "severe_mental_illness": 0.121330398820472,
            "systemic_lupus_erythematosus": 0.440157217445752,
            "treated_hypertension": 0.516598710826955,
            "diabetes_type1": 1.234342552167518,
            "diabetes_type2": 0.859420714309322,
            "family_history_cvd": 0.540554690093902,
        },

        # Interaction: age_1 x condition
        "interaction_age_1": {
            "smoking_ex_smoker": -0.210111339335163,
            "smoking_light_smoker": 0.752686764475032,
            "smoking_moderate_smoker": 0.993158875564058,
            "smoking_heavy_smoker": 2.133116341438908,
            "atrial_fibrillation": 3.489667553062321,
            "corticosteroids": 1.170813365348911,
            "erectile_dysfunction": -1.506400985745431,
            "migraine": 2.349115987140244,
            "chronic_kidney_disease": -0.506567163272237,
            "treated_hypertension": 6.511458109853267,
            "diabetes_type1": 5.337986487800653,
            "diabetes_type2": 3.646181740622131,
            "bmi_1": 31.004952956033886,
            "bmi_2": -111.29157184391643,
            "family_history_cvd": 2.780862850853189,
            "sbp": 0.018858524469866,
            "town": -0.100755487006373,
        },

        # Interaction: age_2 x condition
        "interaction_age_2": {
            "smoking_ex_smoker": -0.000498548702753,
            "smoking_light_smoker": -0.000798756333174,
            "smoking_moderate_smoker": -0.000837061842663,
            "smoking_heavy_smoker": -0.000784003191556,
            "atrial_fibrillation": -0.000349956083406,
            "corticosteroids": -0.00024960450953,
            "erectile_dysfunction": -0.001105821844123,
            "migraine": 0.000198964460415,
            "chronic_kidney_disease": -0.00183259301665,
            "treated_hypertension": 0.000638380531042,
            "diabetes_type1": 0.000640978080875,
            "diabetes_type2": -0.000246956955889,
            "bmi_1": 0.005038010235632,
            "bmi_2": -0.013074483002524,
            "family_history_cvd": -0.000247918099074,
            "sbp": -0.000012718741916,
            "town": -0.000093299642323,
        },
    },
}

# Ethnicity risk coefficients by sex
_FEMALE_ETHNICITY_RISK: Dict[str, float] = {
    "white": 0.0,
    "indian": 0.280403143329954,
    "pakistani": 0.562989941420754,
    "bangladeshi": 0.295900008511165,
    "other_asian": 0.072785379877983,
    "black_caribbean": -0.170721355088573,
    "black_african": -0.39371043314875,
    "chinese": -0.326324952835303,
    "other": -0.171270568832418,
}

_MALE_ETHNICITY_RISK: Dict[str, float] = {
    "white": 0.0,
    "indian": 0.277192487603083,
    "pakistani": 0.474463607149313,
    "bangladeshi": 0.529617299196894,
    "other_asian": 0.035100159186299,
    "black_caribbean": -0.358078996693279,
    "black_african": -0.400564852321651,
    "chinese": -0.415227928898302,
    "other": -0.2632134813475,
}

# Smoking risk coefficients by sex
_FEMALE_SMOKING_RISK: Dict[str, float] = {
    "non_smoker": 0.0,
    "ex_smoker": 0.133868337865463,
    "light_smoker": 0.562008580124385,
    "moderate_smoker": 0.667495933775025,
    "heavy_smoker": 0.849481776448308,
}

_MALE_SMOKING_RISK: Dict[str, float] = {
    "non_smoker": 0.0,
    "ex_smoker": 0.19128222863389,
    "light_smoker": 0.552415881926456,
    "moderate_smoker": 0.638350530275061,
    "heavy_smoker": 0.78983819881858,
}


# =========================================================
# QRISK3 INPUT MODEL
# =========================================================

class QRISK3Input(CalculatorInput):
    """Input model for QRISK3 cardiovascular risk calculator.

    Valid for ages 40-84 years. All clinical risk factors are required.
    """

    age: float = Field(
        ...,
        ge=40,
        le=84,
        title="Patient age",
        description="Patient age in years (40-84)",
        json_schema_extra={"units": "years"},
    )
    sex: Annotated[Literal["male", "female"], BeforeValidator(normalize_sex)] = Field(
        ...,
        title="Sex",
        description="Sex category (male or female)",
    )
    bmi: float = Field(..., ge=15, le=60, title="Body mass index", description="Body mass index (15-60)")
    cholesterol_hdl_ratio: float = Field(
        ...,
        ge=1.0,
        le=15.0,
        title="Total cholesterol to HDL cholesterol ratio",
        description="Total cholesterol to HDL cholesterol ratio",
    )
    systolic_bp: float = Field(
        ...,
        ge=80,
        le=220,
        title="Systolic blood pressure",
        description="Systolic blood pressure in mmHg (80-220)",
        json_schema_extra={"units": "mmHg"},
    )
    systolic_bp_std: float = Field(
        ...,
        ge=0,
        le=30,
        title="Standardized systolic blood pressure",
        description="Standardized systolic blood pressure value (0-30)",
    )
    townsend_score: float = Field(
        ...,
        ge=-15,
        le=15,
        title="Townsend deprivation index",
        description="Townsend deprivation index (-15 to 15)",
    )
    smoking_status: Annotated[
        Literal["non_smoker", "ex_smoker", "light_smoker", "moderate_smoker", "heavy_smoker"],
        BeforeValidator(_normalize_to_key),
    ] = Field(
        ...,
        title="Smoking status",
        description="Smoking status: non_smoker, ex_smoker, light_smoker, moderate_smoker, heavy_smoker",
    )
    ethnicity: Annotated[
        Literal[
            "white",
            "indian",
            "pakistani",
            "bangladeshi",
            "other_asian",
            "black_caribbean",
            "black_african",
            "chinese",
            "other",
        ],
        BeforeValidator(_normalize_to_key),
    ] = Field(
        ...,
        title="Ethnicity",
        description=(
            "Ethnicity category: white, indian, pakistani, bangladeshi, other_asian, "
            "black_caribbean, black_african, chinese, other"
        ),
    )
    atrial_fibrillation: bool = Field(
        ...,
        title="Atrial fibrillation",
        description="Atrial fibrillation diagnosis",
    )
    atypical_antipsychotic: bool = Field(
        ...,
        title="Atypical antipsychotic medication use",
        description="Atypical antipsychotic medication use",
    )
    corticosteroids: bool = Field(
        ...,
        title="Corticosteroid medication use",
        description="Corticosteroid medication use",
    )
    chronic_kidney_disease: bool = Field(
        ...,
        title="Chronic kidney disease",
        description="Chronic kidney disease diagnosis",
    )
    diabetes_status: Annotated[
        Literal["none", "type1", "type2"],
        BeforeValidator(_normalize_to_key),
    ] = Field(
        "none",
        title="Diabetes status",
        description="Diabetes status: none, type1, or type2",
    )
    erectile_dysfunction: bool = Field(
        ...,
        title="Erectile dysfunction",
        description="Erectile dysfunction (males only)",
    )
    family_history_cvd: bool = Field(
        ...,
        title="Family history of cardiovascular disease",
        description="Family history of cardiovascular disease",
    )
    migraine: bool = Field(
        ...,
        title="Migraine",
        description="Migraine diagnosis (females only)",
    )
    rheumatoid_arthritis: bool = Field(
        ...,
        title="Rheumatoid arthritis",
        description="Rheumatoid arthritis diagnosis",
    )
    severe_mental_illness: bool = Field(
        ...,
        title="Severe mental illness",
        description="Severe mental illness (schizophrenia, bipolar, recurrent depression)",
    )
    systemic_lupus_erythematosus: bool = Field(
        ...,
        title="Systemic lupus erythematosus",
        description="Systemic lupus erythematosus diagnosis",
    )
    treated_hypertension: bool = Field(
        ...,
        title="Treated hypertension",
        description="Treated hypertension diagnosis",
    )


# =========================================================
# QRISK3 CALCULATOR
# =========================================================

# Appendix A fixes the key (`cvd_risk_10y`), the horizon (`10y`), the 2 dp
# precision and the ladder `low`/None - `moderate`/5.0 - `high`/10.0. Both floors
# are inclusive, matching the deleted `_get_risk_level` (`>= 5.0`, `>= 10.0`), so
# neither needed restating on the grid (design §6.3).
CVD_RISK_10Y = MeasureSpec(
    key="cvd_risk_10y",
    label="10-year risk of cardiovascular disease",
    unit="percent",
    direction="higher_is_worse",
    horizon="10y",
    outcome="cardiovascular_disease",
    precision=2,
    bands=BandLadder(
        bands=[
            Band(slug="low", at_least=None),
            Band(slug="moderate", at_least=5.0),
            Band(slug="high", at_least=10.0),
        ]
    ),
)


# Design §9.4's shared saturation threshold.
_SATURATION_WARNING_PCT = 95.0


def _no_esc_anchor_warning() -> Warning:
    """Say out loud that this score has no ESC anchor (design §16 step 4).

    The 5% / 10% thresholds are NICE's treatment thresholds, not ESC-published
    cut-offs, and no corpus node defines QRISK3 — so the envelope's only source is
    the primary publication, and a caller reading `band_thresholds: [5.0, 10.0]`
    is owed that fact.
    """
    return Warning(
        code="no_esc_anchor",
        message=(
            "qrisk3 has no ESC guideline anchor: guideline.episode is null and "
            "guideline.primary_publication carries Hippisley-Cox 2017 (BMJ "
            "357:j2099). The 5% / 10% band thresholds are NICE treatment "
            "thresholds for UK primary care, not ESC risk categories; the ESC "
            "equivalent for this population is the SCORE2 family."
        ),
    )


def _saturation_disclosures(reported_value: float, clamp_bit: bool) -> list[Warning]:
    """The §9.4 disclosure for a saturated value, or none below the threshold.

    Two branches, never both for the same key: `result_clamped` where the module's
    `[0, 100]` guard changed the number, `saturation_risk` where it did not. The
    trigger is the value the caller is shown, not the presence of a `min`/`max` in
    the source. For this proportional-hazards form only the second branch is
    reachable — `1 - S ** exp(a)` with `0 < S < 1` never exceeds 100 and never
    drops below 0 — and `TestClampIsInert` pins both ends of that claim.
    """
    if reported_value < _SATURATION_WARNING_PCT:
        return []
    if clamp_bit:
        return [
            Warning(
                code="result_clamped",
                message=(
                    f"{CVD_RISK_10Y.key}: the model returned a risk outside "
                    "[0, 100] and the module's guard clamped it to the nearest bound. "
                    "The reported value is the clamp, not a measurement: the "
                    "proportional-hazards equation saturates at or above 95% for "
                    "input combinations outside the range the model was fitted to. "
                    "Do not read it as a treatment decision threshold."
                ),
            )
        ]
    return [
        Warning(
            code="saturation_risk",
            message=(
                f"{CVD_RISK_10Y.key}: predicted risk is at or above "
                f"{_SATURATION_WARNING_PCT:g}%. The module's [0, 100] guard did not "
                "change this number, but `1 - S ** exp(a)` saturates as the linear "
                "predictor grows, so a value this high marks an input combination "
                "outside the range the model was fitted to rather than a measurable "
                "difference from a patient at 90%. Do not read it as a treatment "
                "decision threshold."
            ),
        )
    ]


class QRISK3Calculator(BaseCalculator[QRISK3Input]):
    """QRISK3 cardiovascular disease risk calculator.

    Estimates 10-year risk of developing cardiovascular disease based on
    the QRISK3-2017 algorithm. Valid for adults aged 40-84 years not
    already with established cardiovascular disease or diabetes-related
    organ damage.

    The result is one measure, `cvd_risk_10y`, in percent.
    """

    # Audit §3: episode `—`, definition ❓ QRISK3, bands ❓ NICE, recommendation
    # ❓ no ESC anchor. Design §16 step 4 therefore leaves `episode` and
    # `definition` null and puts the development paper in `primary_publication`;
    # the `no_esc_anchor` warning says so on every result. Task 29 searched all 42
    # episodes: QRISK3 appears once, in `ehab484` `chk_023_01_af86d4a3` ("The most
    # contemporary relevant data come from the QRISK3 findings in the UK, although
    # this focuses on a wider range of CVD outcomes and not simply on CVD
    # mortality") — a mention in a section about ethnicity, not a definition. The
    # nulls are checked, not unsearched.
    #
    # Task 6 fills `bands` and `recommendation` with that finding instead of
    # leaving them empty, because a payload showing `band_thresholds: [5.0, 10.0]`
    # invites the reader to match it against the ESC table that prints the same two
    # numbers for a different instrument: `tbl_ehab484-T5` gives 5% and 10% as
    # SCORE2's 50-69 year boundaries. Coincidence, not a shared ladder.
    guideline = Guideline(
        bands=(
            "no ESC node bands this score. chk_023_01_af86d4a3 (ehab484 Sec 3.3.2) "
            "cites QRISK3 only as the source of UK ethnicity data; the 5% / 10% "
            "floors are QRISK3's own publication, used as NICE treatment "
            "thresholds in UK primary care. They coincide numerically with the "
            "5% / 10% SCORE2 boundaries for ages 50-69 in tbl_ehab484-T5 (ehab484 "
            "Table 5) - same two percentages, different instrument and different "
            "outcome - so a SCORE2 category must never be read off a QRISK3 total"
        ),
        recommendation=(
            "chk_023_01_af86d4a3 (ehab484 Sec 3.3.2 mentions QRISK3 - 'The most "
            "contemporary relevant data come from the QRISK3 findings in the UK, "
            "although this focuses on a wider range of CVD outcomes and not simply "
            "on CVD mortality' - in a section on ethnicity, as a mention rather "
            "than an endorsement; no ESC guideline assigns QRISK3 a class, and the "
            "ESC instrument for this population is the SCORE2 family)"
        ),
        primary_publication=(
            "Hippisley-Cox J, Coupland C, Brindle P. Development and validation of "
            "QRISK3 risk prediction algorithms to estimate future risk of "
            "cardiovascular disease: prospective cohort study. BMJ 2017;357:j2099. "
            "doi:10.1136/bmj.j2099. PMID 28536104."
        ),
    )
    measures = (CVD_RISK_10Y,)
    headline = "cvd_risk_10y"

    @property
    def name(self) -> str:
        return "qrisk3"

    @property
    def description(self) -> str:
        return (
            "QRISK3 estimates 10-year cardiovascular disease risk per UK NICE guidelines. "
            "Valid for ages 40-84. Uses sex, age, BMI, cholesterol ratio, blood pressure, "
            "smoking status, ethnicity, and clinical conditions. The result is one measure, "
            "cvd_risk_10y, in percent, banded low (<5%) / moderate (5-10%) / high (>=10%)."
        )

    def get_input_model(self) -> type[QRISK3Input]:
        return QRISK3Input

    def _compute(self, validated_input: QRISK3Input) -> Computation:
        """Compute the QRISK3 risk from validated input.

        The arithmetic is untouched by the migration: the same fractional polynomial
        transforms, the same centring, the same three groups of terms and the same
        `100.0 * (1 - survivor_10 ** exp(a))`. What leaves is the
        `round(risk_pct, 2)` and the `_get_risk_level` branch, because the base
        rounds to the declared 2 dp precision and bands the rounded value (design
        §10.1, §6.3.1). The guard's result is compared to the value before it so the
        §9.4 disclosure can say whether the clamp bit.
        """
        sex = validated_input.sex
        coeffs = _QRISK3_COEFFICIENTS[sex]
        survivor_10 = _FEMALE_SURVIVOR_10 if sex == "female" else _MALE_SURVIVOR_10

        a = self._compute_linear_predictor(validated_input, coeffs)
        risk_pct = 100.0 * (1 - math.pow(survivor_10, math.exp(a)))
        clamped_pct = max(0.0, min(100.0, risk_pct))
        clamp_bit = clamped_pct != risk_pct
        risk_pct = clamped_pct

        return Computation(
            values={"cvd_risk_10y": risk_pct},
            warnings=[
                _no_esc_anchor_warning(),
                *_saturation_disclosures(
                    round(risk_pct, CVD_RISK_10Y.precision), clamp_bit
                ),
            ],
        )

    @staticmethod
    def _compute_linear_predictor(
        patient: QRISK3Input,
        coeffs: Dict[str, Any],
    ) -> float:
        """Compute the linear predictor from patient data and sex-specific coefficients.

        Steps:
        1. Compute fractional polynomial transforms for age and BMI
        2. Center continuous variables using population means
        3. Sum: ethnicity + smoking + continuous + boolean + interaction terms
        """
        transform = coeffs["transform"]
        centre = coeffs["centre"]
        continuous = coeffs["continuous"]
        boolean = coeffs["boolean"]
        int_age1 = coeffs["interaction_age_1"]
        int_age2 = coeffs["interaction_age_2"]

        # --- Fractional polynomial transforms ---
        dage = patient.age / 10.0
        age_1 = math.pow(dage, transform["age_1"])
        age_2 = math.pow(dage, transform["age_2"])

        dbmi = patient.bmi / 10.0
        bmi_1 = math.pow(dbmi, -2)
        bmi_2 = bmi_1 * math.log(dbmi)

        # --- Center continuous variables ---
        age_1_c = age_1 - centre["age_1"]
        age_2_c = age_2 - centre["age_2"]
        bmi_1_c = bmi_1 - centre["bmi_1"]
        bmi_2_c = bmi_2 - centre["bmi_2"]
        ratio_c = patient.cholesterol_hdl_ratio - centre["ratio"]
        sbp_c = patient.systolic_bp - centre["sbp"]
        sbps5_c = patient.systolic_bp_std - centre["sbps5"]
        town_c = patient.townsend_score - centre["town"]

        # --- Diabetes indicators ---
        diabetes_type1 = 1 if patient.diabetes_status == "type1" else 0
        diabetes_type2 = 1 if patient.diabetes_status == "type2" else 0

        # --- Boolean indicator map ---
        booleans = {
            "atrial_fibrillation": patient.atrial_fibrillation,
            "atypical_antipsychotic": patient.atypical_antipsychotic,
            "corticosteroids": patient.corticosteroids,
            "migraine": patient.migraine,
            "rheumatoid_arthritis": patient.rheumatoid_arthritis,
            "chronic_kidney_disease": patient.chronic_kidney_disease,
            "severe_mental_illness": patient.severe_mental_illness,
            "systemic_lupus_erythematosus": patient.systemic_lupus_erythematosus,
            "treated_hypertension": patient.treated_hypertension,
            "diabetes_type1": diabetes_type1,
            "diabetes_type2": diabetes_type2,
            "family_history_cvd": patient.family_history_cvd,
            "erectile_dysfunction": patient.erectile_dysfunction,
        }

        # --- Smoking category for interaction keys ---
        smoke_cat = patient.smoking_status
        smoking_key = f"smoking_{smoke_cat}" if smoke_cat != "non_smoker" else None

        # --- Continuous variable centered values map ---
        continuous_vars = {
            "age_1": age_1_c,
            "age_2": age_2_c,
            "bmi_1": bmi_1_c,
            "bmi_2": bmi_2_c,
            "ratio": ratio_c,
            "sbp": sbp_c,
            "sbps5": sbps5_c,
            "town": town_c,
        }

        # --- Start sum ---
        a = 0.0

        # --- Ethnicity and smoking contributions ---
        ethrisk = _FEMALE_ETHNICITY_RISK if patient.sex == "female" else _MALE_ETHNICITY_RISK
        ismoke = _FEMALE_SMOKING_RISK if patient.sex == "female" else _MALE_SMOKING_RISK
        a += ethrisk[patient.ethnicity]
        a += ismoke[smoke_cat]

        # --- Continuous variable contributions ---
        for key, coef in continuous.items():
            a += continuous_vars[key] * coef

        # --- Boolean condition contributions ---
        for key, coef in boolean.items():
            a += int(booleans[key]) * coef

        # --- Interaction: age_1 x condition ---
        a += age_1_c * _interaction_sum(int_age1, booleans, smoking_key, continuous_vars)

        # --- Interaction: age_2 x condition ---
        a += age_2_c * _interaction_sum(int_age2, booleans, smoking_key, continuous_vars)

        return a


def _interaction_sum(
    interaction_coeffs: Dict[str, float],
    booleans: Dict[str, bool],
    smoking_key: str | None,
    continuous_vars: Dict[str, float],
) -> float:
    """Compute the sum of interaction terms for age_1 or age_2.

    Each interaction term is: coef * indicator, where the indicator is:
    - 1 (boolean) if the key maps to a boolean condition
    - centered continuous value if the key maps to a continuous variable (bmi_1, bmi_2, sbp, town)
    - 1 if the key matches the current smoking category (for smoking interactions)
    """
    total = 0.0
    for key, coef in interaction_coeffs.items():
        if key.startswith("smoking_"):
            indicator = 1 if smoking_key == key else 0
        elif key in booleans:
            indicator = int(booleans[key])
        elif key in continuous_vars:
            indicator = continuous_vars[key]
        else:
            raise KeyError(f"Unknown interaction key: {key}")
        total += coef * indicator
    return total
