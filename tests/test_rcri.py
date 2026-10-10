"""Tests for the Revised Cardiac Risk Index (2022 ESC non-cardiac surgery Table 6).

Every expected value comes from `tbl_ehac270-T6` (criteria, per-score event
rates with their confidence intervals, AUC, outcome) plus the Sec 4.1.1 prose
(chunk `chk_028_02_d096a019`) for the score-0 estimate, which Table 6 omits.
"""

from itertools import product

import pytest
from pydantic import ValidationError

from cardioriskmcp.calculators.rcri import (
    CREATININE_THRESHOLD_MG_DL,
    CREATININE_THRESHOLD_UMOL_L,
    CRITERION_KEYS,
    MAX_SCORE,
    MODEL_AUC,
    OUTCOME_DEFINITION,
    RISK_BY_SCORE,
    SurgeryCategory,
    RcriCalculator,
    RcriInput,
    RcriResult,
)
from cardioriskmcp.core.base import CalculatorResult


# A patient with no RCRI criteria undergoing a low-risk operation.
BASELINE = {
    "history_of_ischaemic_heart_disease": False,
    "history_of_congestive_heart_failure": False,
    "history_of_cerebrovascular_disease": False,
    "insulin_treated_diabetes": False,
    "serum_creatinine_mg_dl": 0.9,
    "surgery_category": "other",
}


def make_input(overrides: dict | None = None, **extra_overrides) -> dict:
    """Baseline input with overrides applied."""
    return {**BASELINE, **(overrides or {}), **extra_overrides}


@pytest.fixture
def calculator():
    return RcriCalculator()


class TestInputModel:
    """Tests for the RcriInput Pydantic model directly."""

    def test_valid_minimal_input(self):
        validated = RcriInput.model_validate(BASELINE)
        assert validated.serum_creatinine_mg_dl == 0.9
        assert validated.surgery_category is SurgeryCategory.OTHER

    @pytest.mark.parametrize(
        "missing_field",
        [
            "history_of_ischaemic_heart_disease",
            "history_of_congestive_heart_failure",
            "history_of_cerebrovascular_disease",
            "insulin_treated_diabetes",
            "surgery_category",
        ],
    )
    def test_every_criterion_field_is_required(self, missing_field):
        data = {k: v for k, v in BASELINE.items() if k != missing_field}
        with pytest.raises(ValidationError):
            RcriInput.model_validate(data)

    def test_creatinine_is_required(self):
        """The renal criterion cannot be skipped - it is one of the six."""
        data = {k: v for k, v in BASELINE.items() if k != "serum_creatinine_mg_dl"}
        with pytest.raises(ValidationError) as exc_info:
            RcriInput.model_validate(data)
        assert "serum_creatinine_mg_dl or serum_creatinine_umol_l" in str(exc_info.value)

    def test_both_creatinine_units_rejected(self):
        with pytest.raises(ValidationError) as exc_info:
            RcriInput.model_validate(
                make_input({"serum_creatinine_umol_l": 100.0})
            )
        assert "not both" in str(exc_info.value)

    def test_umol_only_input_is_accepted(self):
        data = {k: v for k, v in BASELINE.items() if k != "serum_creatinine_mg_dl"}
        data["serum_creatinine_umol_l"] = 100.0
        assert RcriInput.model_validate(data).serum_creatinine_umol_l == 100.0

    @pytest.mark.parametrize("creatinine", [0, -1, 21])
    def test_creatinine_domain_mg_dl(self, creatinine):
        with pytest.raises(ValidationError):
            RcriInput.model_validate(make_input(serum_creatinine_mg_dl=creatinine))

    @pytest.mark.parametrize(
        ("raw", "expected"),
        [
            ("intraperitoneal", SurgeryCategory.INTRAPERITONEAL),
            ("Intrathoracic", SurgeryCategory.INTRATHORACIC),
            ("  SUPRAINGUINAL_VASCULAR ", SurgeryCategory.SUPRAINGUINAL_VASCULAR),
            ("other", SurgeryCategory.OTHER),
            (SurgeryCategory.OTHER, SurgeryCategory.OTHER),
        ],
    )
    def test_surgery_category_normalization(self, raw, expected):
        assert RcriInput.model_validate(make_input(surgery_category=raw)).surgery_category is expected

    @pytest.mark.parametrize("raw", ["high risk", "vascular", "laparotomy", ""])
    def test_unknown_surgery_category_rejected_with_choices(self, raw):
        with pytest.raises(ValidationError) as exc_info:
            RcriInput.model_validate(make_input(surgery_category=raw))
        message = str(exc_info.value)
        assert "intraperitoneal" in message and "suprainguinal_vascular" in message


class TestCalculatorMetadata:
    def test_name(self, calculator):
        assert calculator.name == "rcri"

    def test_score_unit(self, calculator):
        assert calculator.score_unit == "points"

    def test_input_model(self, calculator):
        assert calculator.get_input_model() is RcriInput

    def test_description_names_all_six_criteria(self, calculator):
        description = calculator.description
        for fragment in (
            "ischaemic heart disease",
            "cerebrovascular disease",
            "congestive heart failure",
            "insulin-treated diabetes",
            "creatinine",
            "high-risk surgery",
        ):
            assert fragment in description

    def test_description_points_to_cardiac_surgery_alternative(self, calculator):
        assert "euroscore_ii" in calculator.description

    def test_schema_lists_all_fields(self, calculator):
        properties = calculator.get_input_schema()["properties"]
        assert set(BASELINE) <= set(properties)
        assert "serum_creatinine_umol_l" in properties


class TestCriteria:
    """Each Table 6 criterion alone scores exactly 1."""

    @pytest.mark.parametrize(
        ("field", "criterion_key"),
        [
            ("history_of_ischaemic_heart_disease", "ischaemic_heart_disease"),
            ("history_of_congestive_heart_failure", "congestive_heart_failure"),
            ("history_of_cerebrovascular_disease", "cerebrovascular_disease"),
            ("insulin_treated_diabetes", "insulin_treated_diabetes"),
        ],
    )
    def test_history_criterion_alone(self, calculator, field, criterion_key):
        result = calculator.calculate(make_input(**{field: True}))
        assert result.score == 1.0
        assert result.criteria_present[criterion_key] == 1
        assert sum(result.criteria_present.values()) == 1

    @pytest.mark.parametrize(
        "category",
        ["intraperitoneal", "intrathoracic", "suprainguinal_vascular"],
    )
    def test_high_risk_surgery_categories(self, calculator, category):
        result = calculator.calculate(make_input(surgery_category=category))
        assert result.score == 1.0
        assert result.criteria_present["high_risk_surgery"] == 1

    def test_other_surgery_scores_nothing(self, calculator):
        result = calculator.calculate(make_input(surgery_category="other"))
        assert result.score == 0.0
        assert result.criteria_present["high_risk_surgery"] == 0

    def test_criteria_keys_are_in_table_order(self, calculator):
        result = calculator.calculate(make_input())
        assert tuple(result.criteria_present.keys()) == CRITERION_KEYS

    def test_non_insulin_diabetes_scores_nothing(self, calculator):
        """The criterion is insulin therapy, not diabetes."""
        result = calculator.calculate(make_input(insulin_treated_diabetes=False))
        assert result.criteria_present["insulin_treated_diabetes"] == 0


class TestCreatinineThreshold:
    """Table 6: "Serum creatinine level >=2 mg/dL"."""

    @pytest.mark.parametrize(
        ("creatinine", "expected"),
        [(0.9, 0), (1.9, 0), (1.99, 0), (2.0, 1), (2.01, 1), (5.0, 1)],
    )
    def test_mg_dl_threshold_is_inclusive(self, calculator, creatinine, expected):
        result = calculator.calculate(make_input(serum_creatinine_mg_dl=creatinine))
        assert result.criteria_present["creatinine_threshold_met"] == expected

    @pytest.mark.parametrize(
        ("creatinine", "expected"),
        [(80.0, 0), (176.7, 0), (176.8, 1), (177.0, 1), (400.0, 1)],
    )
    def test_umol_l_threshold_matches_mg_dl(self, calculator, creatinine, expected):
        data = {k: v for k, v in BASELINE.items() if k != "serum_creatinine_mg_dl"}
        data["serum_creatinine_umol_l"] = creatinine
        result = calculator.calculate(data)
        assert result.criteria_present["creatinine_threshold_met"] == expected

    def test_unit_conversion_is_consistent(self):
        assert round(CREATININE_THRESHOLD_MG_DL * 88.4, 1) == CREATININE_THRESHOLD_UMOL_L


class TestRiskEstimates:
    """The four rows of Table 6, plus the score-0 figure from Sec 4.1.1 prose."""

    @pytest.mark.parametrize(
        ("score", "risk_pct", "risk_ci"),
        [
            (0, 4.0, None),
            (1, 6.0, "4.9-7.4"),
            (2, 10.1, "8.1-10.6"),
            (3, 15.0, "11.1-20.0"),
            (4, 15.0, "11.1-20.0"),
            (5, 15.0, "11.1-20.0"),
            (6, 15.0, "11.1-20.0"),
        ],
    )
    def test_risk_per_score(self, calculator, score, risk_pct, risk_ci):
        result = calculator.calculate(_input_for_score(score))
        assert result.score == float(score)
        assert result.estimated_mace_risk_pct == risk_pct
        assert result.estimated_mace_risk_ci == risk_ci
        assert RISK_BY_SCORE[score] == (risk_pct, risk_ci)

    def test_outcome_and_auc_are_reported(self, calculator):
        result = calculator.calculate(make_input())
        assert result.outcome_definition == OUTCOME_DEFINITION
        assert result.outcome_definition == "30-day myocardial infarction, cardiac arrest, or death"
        assert result.model_auc == MODEL_AUC == "0.68-0.76"

    def test_risk_level_is_not_available(self, calculator):
        """The guideline defines no named RCRI categories."""
        for score in range(MAX_SCORE + 1):
            assert calculator.calculate(_input_for_score(score)).risk_level == "Not available"


class TestExhaustiveEnumeration:
    """All 2^6 = 64 criterion combinations."""

    _BOOL_FIELDS = (
        "history_of_ischaemic_heart_disease",
        "history_of_congestive_heart_failure",
        "history_of_cerebrovascular_disease",
        "insulin_treated_diabetes",
    )

    def _all_inputs(self):
        for flags, creatinine, category in product(
            product([False, True], repeat=len(self._BOOL_FIELDS)),
            [0.9, 2.5],
            ["other", "intraperitoneal"],
        ):
            yield make_input(
                dict(zip(self._BOOL_FIELDS, flags)),
                serum_creatinine_mg_dl=creatinine,
                surgery_category=category,
            )

    def test_score_equals_the_criterion_count(self, calculator):
        for data in self._all_inputs():
            result = calculator.calculate(data)
            assert result.score == float(sum(result.criteria_present.values()))

    def test_every_score_0_to_6_is_reachable(self, calculator):
        seen = {calculator.calculate(data).score for data in self._all_inputs()}
        assert seen == {float(i) for i in range(0, 7)}

    def test_risk_estimate_is_monotone_non_decreasing(self, calculator):
        previous = None
        for score in range(MAX_SCORE + 1):
            risk = calculator.calculate(_input_for_score(score)).estimated_mace_risk_pct
            if previous is not None:
                assert risk >= previous
            previous = risk


class TestWarnings:
    def test_no_categories_warning_always_present(self, calculator):
        for score in range(MAX_SCORE + 1):
            result = calculator.calculate(_input_for_score(score))
            assert any("no named risk categories" in w for w in result.warnings)

    def test_score_zero_warning(self, calculator):
        result = calculator.calculate(make_input())
        assert any("Table 6 prints no score-0 row" in w for w in result.warnings)

    def test_score_one_has_no_score_zero_warning(self, calculator):
        result = calculator.calculate(make_input(history_of_ischaemic_heart_disease=True))
        assert not any("Table 6 prints no score-0 row" in w for w in result.warnings)

    def test_creatinine_exactly_at_threshold_warns(self, calculator):
        result = calculator.calculate(make_input(serum_creatinine_mg_dl=2.0))
        assert any("exactly 2.0" in w for w in result.warnings)

    def test_creatinine_above_threshold_does_not_warn(self, calculator):
        result = calculator.calculate(make_input(serum_creatinine_mg_dl=2.4))
        assert not any("exactly 2.0" in w for w in result.warnings)

    def test_creatinine_umol_on_threshold_warns(self, calculator):
        data = {k: v for k, v in BASELINE.items() if k != "serum_creatinine_mg_dl"}
        data["serum_creatinine_umol_l"] = 177.0
        result = calculator.calculate(data)
        assert any("176.8 umol/L" in w for w in result.warnings)

    def test_other_surgery_warns_about_table_5(self, calculator):
        result = calculator.calculate(make_input(surgery_category="other"))
        assert any("Table 5 'high surgical risk (>5%)'" in w for w in result.warnings)

    def test_high_risk_surgery_has_no_surgery_warning(self, calculator):
        result = calculator.calculate(make_input(surgery_category="intraperitoneal"))
        assert not any("Table 5" in w for w in result.warnings)

    def test_clean_high_risk_patient_has_only_the_categories_warning(self, calculator):
        result = calculator.calculate(
            make_input(
                history_of_ischaemic_heart_disease=True,
                serum_creatinine_mg_dl=1.1,
                surgery_category="intrathoracic",
            )
        )
        assert len(result.warnings) == 1


class TestPublishedWorkedExample:
    """A hand-checkable case against Table 6.

    68-year-old with prior MI, prior stroke, insulin-treated diabetes,
    creatinine 2.3 mg/dL, having an open cholecystectomy (intraperitoneal):
    five criteria, score 5, so the >=3 row - 15% (11.1-20.0).
    """

    def test_five_criteria(self, calculator):
        result = calculator.calculate(
            make_input(
                history_of_ischaemic_heart_disease=True,
                history_of_cerebrovascular_disease=True,
                insulin_treated_diabetes=True,
                serum_creatinine_mg_dl=2.3,
                surgery_category="intraperitoneal",
            )
        )
        assert result.score == 5.0
        assert result.estimated_mace_risk_pct == 15.0
        assert result.estimated_mace_risk_ci == "11.1-20.0"
        assert result.risk_level == "Not available"


class TestResultShape:
    def test_result_is_a_calculator_result_subclass(self, calculator):
        result = calculator.calculate(make_input())
        assert isinstance(result, RcriResult)
        assert isinstance(result, CalculatorResult)

    def test_model_dump_keys(self, calculator):
        dumped = calculator.calculate(make_input()).model_dump()
        assert set(dumped) >= {
            "score",
            "score_type",
            "risk_level",
            "criteria_present",
            "estimated_mace_risk_pct",
            "estimated_mace_risk_ci",
            "outcome_definition",
            "model_auc",
            "warnings",
        }


# ── Helper: build an input that lands on a chosen score ──────────────────────

def _input_for_score(score: int) -> dict:
    """Input data whose RCRI total is exactly `score` (0-6)."""
    assert 0 <= score <= 6
    fields = [
        {"history_of_ischaemic_heart_disease": True},
        {"history_of_cerebrovascular_disease": True},
        {"insulin_treated_diabetes": True},
        {"history_of_congestive_heart_failure": True},
        {"serum_creatinine_mg_dl": 2.5},
        {"surgery_category": "intraperitoneal"},
    ]
    overrides = {}
    for entry in fields[:score]:
        overrides.update(entry)
    return make_input(overrides)
