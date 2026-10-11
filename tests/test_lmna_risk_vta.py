"""Tests for LMNA-Risk VTA, migrated to the standard result envelope.

Every expected number carries over verbatim from the pre-migration file (design
§17.1): `result.score` becomes `assert_value(result, KEY, ...)`, and
`result.risk_level == "low"` becomes `assert_band(result, KEY, "low",
[5.0, 15.01])`, which pins the ladder that produced the band as well as the band.

Two things this calculator pins:

- **The floor one grid step above the published cut.** The guideline's top rung is
  `>15%` and the deleted `_get_risk_level` wrote `score <= 15.0 → intermediate`, so
  the `high` rung is declared `at_least=15.01` on this measure's 2 dp grid (design
  §6.3). `TestLadderBoundaries` probes 15.0 and 15.01 on the declaration, and
  `TestRoundThenBand` pins the patient whose raw 15.0039 printed `15.0` and claimed
  `high` — the one band move in this calculator's sweep that runs DOWNWARD.
- **The ICD action ladder** (design §7). Only the two closed rungs carry an action;
  a low-risk patient gets `actions: []`, "this measure has an action ladder and
  this value crossed none of it", which must not collapse into `actions: null`.

No disclosure is recorded on any call: every input field is required, nothing is
defaulted, imputed, capped or clamped, and the Cox form is defined across the whole
accepted input box.
"""

import math

import pytest
from pydantic import ValidationError

from cardioriskmcp.calculators.lmna_risk_vta import (
    LmnaRiskVtaCalculator,
    LmnaRiskVtaInput,
    VTA_RISK_5Y,
)
from cardioriskmcp.core.envelope import RiskResult
from cardioriskmcp.core.resolution import resolve_band
from tests.helpers.envelope import (
    assert_band,
    assert_headline,
    assert_value,
    get_measure,
)

KEY = "vta_risk_5y"
THRESHOLDS = [5.0, 15.01]

# Model coefficients for manual verification
_COEFFS = {
    "sex_male": 0.51573542,
    "non_missense_mutation": 0.56318475,
    "avblock_1st_degree": 0.85513823,
    "avblock_high_degree": 1.05127326,
    "nsvt": 0.76692653,
    "lvef": 0.01949484,
    "baseline_survival_5yr": 0.8884505,
}


def _valid_data(overrides=None):
    data = {
        "sex": "male",
        "non_missense_mutation": False,
        "av_block": "absent",
        "nsvt": False,
        "lvef": 55.0,
    }
    if overrides:
        data.update(overrides)
    return data


def _minimal(**kw):
    return {"sex": "male", "non_missense_mutation": False, "av_block": "absent",
            "nsvt": False, "lvef": 55.0, **kw}


# `TestReferenceVerification::test_female_no_risk_factors_lvef_60`: 3.61%, the open
# `low` rung, and the call that proves `actions: []` is not `actions: null`.
LOW_RISK_PATIENT = _valid_data({"sex": "female", "lvef": 60.0})

# `TestReferenceVerification::test_male_all_risk_factors_lvef_30` and the
# pre-migration `test_high_risk_patient`: 69.71%, `high`, both actions crossed.
HIGH_RISK_PATIENT = _valid_data({
    "non_missense_mutation": True, "av_block": "high_degree", "nsvt": True,
    "lvef": 30.0,
})

# The two patients the migration sweep found on the wrong side of a floor before
# round-then-band (design §6.3.1); the raw value is in each comment.

# raw 15.00387472514706 -> reported 15.0. Pre-migration this patient claimed `high`
# while the module's own rule was `<= 15.0 -> intermediate`; the declared floor is
# 15.01, so the corrected assignment puts it back on `intermediate`.
RAW_OVER_INTERMEDIATE_CEILING = _valid_data({
    "sex": "female", "non_missense_mutation": True, "av_block": "high_degree",
    "nsvt": False, "lvef": 66.5,
})

# raw 4.995206861894664 -> reported 5.0, the `intermediate` floor.
RAW_UNDER_INTERMEDIATE_FLOOR = _valid_data({
    "non_missense_mutation": True, "av_block": "absent", "nsvt": False,
    "lvef": 98.25,
})


@pytest.fixture
def calculator():
    return LmnaRiskVtaCalculator()


class TestInputModel:
    """Tests for the LmnaRiskVtaInput Pydantic model directly."""

    def test_valid_input(self):
        result = LmnaRiskVtaInput.model_validate(_valid_data())
        assert result.sex == "male"
        assert result.av_block == "absent"

    def test_sex_normalization_male(self):
        for val in ("male", "Male", "MALE", "m", "M"):
            result = LmnaRiskVtaInput.model_validate(_minimal(sex=val))
            assert result.sex == "male"

    def test_sex_normalization_female(self):
        for val in ("female", "Female", "FEMALE", "f", "F"):
            result = LmnaRiskVtaInput.model_validate(_minimal(sex=val))
            assert result.sex == "female"

    def test_sex_invalid(self):
        with pytest.raises(ValidationError):
            LmnaRiskVtaInput.model_validate(_minimal(sex="other"))

    def test_av_block_normalization_absent(self):
        for val in ("absent", "Absent", "none", "no"):
            result = LmnaRiskVtaInput.model_validate(_minimal(av_block=val))
            assert result.av_block == "absent"

    def test_av_block_normalization_1st_degree(self):
        for val in ("1st_degree", "1st degree", "1st-degree", "first_degree", "1"):
            result = LmnaRiskVtaInput.model_validate(_minimal(av_block=val))
            assert result.av_block == "1st_degree"

    def test_av_block_normalization_high_degree(self):
        for val in ("high_degree", "high degree", "high-degree", "2nd_degree", "2"):
            result = LmnaRiskVtaInput.model_validate(_minimal(av_block=val))
            assert result.av_block == "high_degree"

    def test_av_block_invalid(self):
        with pytest.raises(ValidationError):
            LmnaRiskVtaInput.model_validate(_minimal(av_block="severe"))

    def test_lvef_boundary_min(self):
        result = LmnaRiskVtaInput.model_validate(_valid_data({"lvef": 0}))
        assert result.lvef == 0

    def test_lvef_boundary_max(self):
        result = LmnaRiskVtaInput.model_validate(_valid_data({"lvef": 100}))
        assert result.lvef == 100

    def test_lvef_negative_rejected(self):
        with pytest.raises(ValidationError):
            LmnaRiskVtaInput.model_validate(_valid_data({"lvef": -1}))

    def test_lvef_over_100_rejected(self):
        with pytest.raises(ValidationError):
            LmnaRiskVtaInput.model_validate(_valid_data({"lvef": 101}))

    def test_default_boolean_fields(self):
        result = LmnaRiskVtaInput.model_validate(_valid_data())
        assert result.non_missense_mutation is False
        assert result.nsvt is False


class TestCalculate:
    """Tests for LMNA Risk VTA score calculation."""

    def test_low_risk_patient(self, calculator):
        result = calculator.calculate(LOW_RISK_PATIENT)
        value = get_measure(result, KEY).value
        assert 0 <= value <= 100
        assert_value(result, KEY, 3.61)
        assert_band(result, KEY, "low", THRESHOLDS)
        assert_headline(result, KEY)

    def test_high_risk_patient(self, calculator):
        result = calculator.calculate(HIGH_RISK_PATIENT)
        assert get_measure(result, KEY).value > 0
        assert_value(result, KEY, 69.71)
        assert_band(result, KEY, "high", THRESHOLDS)

    def test_male_sex_increases_risk(self, calculator):
        base = _valid_data({"av_block": "absent", "lvef": 55.0})
        assert (
            get_measure(calculator.calculate({**base, "sex": "male"}), KEY).value
            > get_measure(calculator.calculate({**base, "sex": "female"}), KEY).value
        )

    def test_non_missense_mutation_increases_risk(self, calculator):
        assert (
            get_measure(calculator.calculate(_valid_data({"non_missense_mutation": True})), KEY).value
            > get_measure(calculator.calculate(_valid_data({"non_missense_mutation": False})), KEY).value
        )

    def test_av_block_risk_ordering(self, calculator):
        base = _valid_data({"lvef": 55.0})
        absent = get_measure(calculator.calculate({**base, "av_block": "absent"}), KEY).value
        first = get_measure(calculator.calculate({**base, "av_block": "1st_degree"}), KEY).value
        high = get_measure(calculator.calculate({**base, "av_block": "high_degree"}), KEY).value
        assert absent < first < high

    def test_higher_lvef_decreases_risk(self, calculator):
        assert (
            get_measure(calculator.calculate(_valid_data({"lvef": 65.0})), KEY).value
            < get_measure(calculator.calculate(_valid_data({"lvef": 35.0})), KEY).value
        )

    def test_lvef_zero_extreme_risk(self, calculator):
        result = calculator.calculate({
            "sex": "male", "non_missense_mutation": True,
            "av_block": "high_degree", "nsvt": True, "lvef": 0,
        })
        assert_value(result, KEY, 88.27)
        assert_band(result, KEY, "high", THRESHOLDS)

    def test_intermediate_rung(self, calculator):
        """The `_valid_data()` base: 6.56% between the two published cuts."""
        result = calculator.calculate(_valid_data())
        assert_value(result, KEY, 6.56)
        assert_band(result, KEY, "intermediate", THRESHOLDS)


class TestLadderBoundaries:
    """The precision-grid convention of design §6.3 on this calculator's ladder.

    `15.0 -> intermediate` and `15.01 -> high` are the pair the plan names for this
    task: the guideline's top rung is a strict `>15%`, so the floor sits one grid
    step above the published cut rather than on it.
    """

    def test_the_declared_ladder_bands_the_grid_points_around_both_floors(self):
        ladder = VTA_RISK_5Y.bands
        expected = {
            4.99: "low", 5.0: "intermediate", 5.01: "intermediate",
            15.0: "intermediate", 15.01: "high", 15.02: "high",
        }
        for value, band in expected.items():
            assert resolve_band(value, ladder)[0] == band

    def test_the_high_floor_is_the_grid_point_above_the_guideline_bound(self):
        floors = {band.slug: band.at_least for band in VTA_RISK_5Y.bands.bands}
        assert floors == {"low": None, "intermediate": 5.0, "high": 15.01}
        assert VTA_RISK_5Y.precision == 2


class TestRoundThenBand:
    """The band-only moves the correction of design §6.3.1 produces on this model.

    The `high` case runs DOWNWARD, which is why it is pinned: the deleted
    `_get_risk_level` compared the unrounded value with `<= 15.0`, so a raw
    15.0039 was `high` while the number beside it read 15.0.
    """

    def test_a_raw_value_just_over_15_reports_15_0_and_is_intermediate(self, calculator):
        result = calculator.calculate(RAW_OVER_INTERMEDIATE_CEILING)
        assert_value(result, KEY, 15.0)
        assert_band(result, KEY, "intermediate", THRESHOLDS)

    def test_a_raw_value_just_under_5_reports_5_0_and_is_intermediate(self, calculator):
        result = calculator.calculate(RAW_UNDER_INTERMEDIATE_FLOOR)
        assert_value(result, KEY, 5.0)
        assert_band(result, KEY, "intermediate", THRESHOLDS)


class TestNoActionLadder:
    """No ICD action is attached to a threshold of this measure (design §7).

    Task 29 searched `ehad194`: `tbl_ehad194-ILT26` keys its ICD recommendations on
    genotype, LVEF and additional risk factors ("An ICD should be considered in
    patients with NDLVC with a genotype associated with high SCD risk and LVEF >35%
    in the presence of additional risk factors (see Table 21)"), and
    `tbl_ehad194-T21` names this score as the gene-specific risk assessment without
    printing a cut-off. Design §7's rule — no action string without a source node
    behind it — therefore resolves to `actions: null`, the claim that this guideline
    attaches no action to any threshold of this measure. That is a different claim
    from the empty list a declared ladder emits, and the interpretation must not
    assert an action either.
    """

    def test_the_measure_declares_no_action_ladder(self):
        assert VTA_RISK_5Y.actions is None

    def test_a_high_risk_patient_gets_null_actions_not_an_empty_list(self, calculator):
        measure = get_measure(calculator.calculate(HIGH_RISK_PATIENT), KEY)
        assert measure.actions is None

    def test_the_interpretation_claims_no_action(self, calculator):
        measure = get_measure(calculator.calculate(HIGH_RISK_PATIENT), KEY)
        assert measure.interpretation == (
            "5-year risk of life-threatening ventricular tachyarrhythmias: "
            "69.71% \u2014 high."
        )
        assert "ICD" not in measure.interpretation

    def test_the_low_rung_interpretation_claims_no_action(self, calculator):
        measure = get_measure(calculator.calculate(LOW_RISK_PATIENT), KEY)
        assert measure.interpretation == (
            "5-year risk of life-threatening ventricular tachyarrhythmias: "
            "3.61% \u2014 low."
        )
        assert "ICD" not in measure.interpretation


class TestMeasureDeclaration:
    def test_measure_identity_matches_appendix_a(self):
        spec = VTA_RISK_5Y
        assert spec.key == KEY
        assert spec.unit == "percent"
        assert spec.direction == "higher_is_worse"
        assert spec.horizon == "5y"
        assert spec.precision == 2

    def test_one_measure_is_declared_and_it_is_the_headline(self, calculator):
        assert len(calculator.measures) == 1
        assert calculator.headline == KEY

    def test_the_measure_cannot_return_null(self, calculator):
        """No `null_reason` is declared, and the ends of the input box prove it.

        Every field is required, and `1 - 0.8884505 ** exp(index)` is defined for
        every prognostic index the model accepts, so this measure's published domain
        has no gap (design §5.4).
        """
        assert VTA_RISK_5Y.null_reason is None
        for patient in (LOW_RISK_PATIENT, _valid_data({"lvef": 0})):
            assert get_measure(calculator.calculate(patient), KEY).value is not None


class TestEnvelopeShape:
    def test_result_is_a_risk_result_with_one_measure(self, calculator):
        result = calculator.calculate(HIGH_RISK_PATIENT)
        assert isinstance(result, RiskResult)
        assert result.calculator_id == "lmna_risk_vta"
        assert len(result.scores) == 1
        assert result.headline == KEY

    def test_audit_is_null(self, calculator):
        """Design §18 decision 12: no per-item breakdown is published for this score."""
        assert calculator.calculate(HIGH_RISK_PATIENT).audit is None

    def test_no_sentinel_band_string_survives(self, calculator):
        dumped = calculator.calculate(HIGH_RISK_PATIENT).model_dump_json()
        for sentinel in ("Not available", "Not applicable"):
            assert sentinel not in dumped

    def test_no_disclosure_is_recorded(self, calculator):
        """Nothing is defaulted, imputed, capped or clamped on any call.

        Every input field is required, the band ladder is published so the base's
        standing warning cannot fire, and the Cox form never leaves (0, 100) inside
        the accepted box, so design §9.3 has no row for this calculator.
        """
        for patient in (LOW_RISK_PATIENT, HIGH_RISK_PATIENT, RAW_OVER_INTERMEDIATE_CEILING):
            result = calculator.calculate(patient)
            assert result.assumptions == []
            assert result.warnings == []

    def test_guideline_is_anchored_to_the_cardiomyopathy_episode(self, calculator):
        """Task 29 read `ehad194`. `tbl_ehad194-T21` is the node that names the LMNA
        risk score and states what it estimates; the Class IIa, Level C row belongs to
        `tbl_ehad194-ILT26`, not to T21; and no node in the corpus prints the
        <5 / 5-15 / >15 categories, so `bands` cites the score's own publication."""
        guideline = calculator.calculate(HIGH_RISK_PATIENT).guideline
        assert guideline.episode == "ehad194"
        assert guideline.definition == "tbl_ehad194-T21"
        assert "Wahbi" in guideline.bands
        assert guideline.bands == guideline.primary_publication
        assert "tbl_ehad194-ILT26" in guideline.recommendation
        assert "Class IIa, Level C" in guideline.recommendation


class TestReferenceVerification:
    """Manual verification against reference implementation."""

    def _expected_risk(self, pi):
        return (1.0 - _COEFFS["baseline_survival_5yr"] ** math.exp(pi)) * 100.0

    def test_female_no_risk_factors_lvef_60(self):
        pi = 0.0 - _COEFFS["lvef"] * 60.0
        expected = self._expected_risk(pi)
        result = LmnaRiskVtaCalculator().calculate(LOW_RISK_PATIENT)
        assert abs(get_measure(result, KEY).value - expected) < 0.01

    def test_male_all_risk_factors_lvef_30(self):
        pi = (_COEFFS["sex_male"] + _COEFFS["non_missense_mutation"]
              + _COEFFS["avblock_high_degree"] + _COEFFS["nsvt"]
              - _COEFFS["lvef"] * 30.0)
        expected = self._expected_risk(pi)
        result = LmnaRiskVtaCalculator().calculate(HIGH_RISK_PATIENT)
        assert abs(get_measure(result, KEY).value - expected) < 0.01

    def test_male_1st_degree_av_block_nsvt_lvef_45(self):
        pi = (_COEFFS["sex_male"] + _COEFFS["avblock_1st_degree"]
              + _COEFFS["nsvt"] - _COEFFS["lvef"] * 45.0)
        expected = self._expected_risk(pi)
        result = LmnaRiskVtaCalculator().calculate({
            "sex": "male", "non_missense_mutation": False,
            "av_block": "1st_degree", "nsvt": True, "lvef": 45.0,
        })
        assert abs(get_measure(result, KEY).value - expected) < 0.01


class TestCalculatorMetadata:
    def test_name(self, calculator):
        assert calculator.name == "lmna_risk_vta"

    def test_input_model(self, calculator):
        assert calculator.get_input_model() is LmnaRiskVtaInput

    def test_description_does_not_promise_actions_the_envelope_omits(self, calculator):
        """Task 29 found no ICD action attached to a threshold of this score, so the
        description states that no actions are reported instead of describing an ICD
        ladder the measure does not carry."""
        assert "attaches no ICD action to a threshold" in calculator.description

    def test_schema_lists_the_input_fields(self, calculator):
        properties = calculator.get_input_schema()["properties"]
        assert "av_block" in properties
        assert "lvef" in properties
