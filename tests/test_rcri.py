"""Tests for the Revised Cardiac Risk Index (2022 ESC non-cardiac surgery Table 6).

Every expected value comes from `tbl_ehac270-T6` (criteria, per-score event
rates with their confidence intervals, AUC, outcome) plus the Sec 4.1.1 prose
(chunk `chk_028_02_d096a019`) for the score-0 estimate, which Table 6 omits.

Every expected number carries over verbatim from the pre-envelope assertions
(design §17.1). The score is the `rcri_points` measure and the event rate is
`mace_risk_30d`; the criterion breakdown, the confidence interval printed beside
that rate, and the outcome and AUC strings are `RcriAudit` fields. Neither
measure is ever banded: Table 6 publishes an event rate per score rather than
named strata, so both are declared `NoBandsPublished` and the base emits the
standing warning (design §6.6). The old `"Not available"` risk level and the old
hand-written warning sentence about it are both gone.
"""

from itertools import product

import pytest
from pydantic import ValidationError

from cardioriskmcp.calculators.rcri import (
    CREATININE_THRESHOLD_MG_DL,
    CREATININE_THRESHOLD_UMOL_L,
    CRITERION_KEYS,
    MACE_RISK_30D,
    MAX_SCORE,
    MODEL_AUC,
    OUTCOME_DEFINITION,
    RCRI_POINTS,
    RISK_BY_SCORE,
    SurgeryCategory,
    RcriAudit,
    RcriCalculator,
    RcriInput,
    _NO_BANDS_REASON,
)
from cardioriskmcp.core.envelope import RiskResult
from cardioriskmcp.core.warning_codes import WARNING_CODES
from tests.helpers.envelope import (
    cites,
    assert_headline,
    assert_no_band,
    assert_value,
    assert_warning,
    get_measure,
)

# The two measure keys this calculator declares (design §13).
POINTS_KEY = "rcri_points"
MACE_KEY = "mace_risk_30d"

# A patient with no RCRI criteria undergoing a low-risk operation.
BASELINE = {
    "history_of_ischaemic_heart_disease": False,
    "history_of_congestive_heart_failure": False,
    "history_of_cerebrovascular_disease": False,
    "insulin_treated_diabetes": False,
    "serum_creatinine_mg_dl": 0.9,
    "surgery_category": "other",
}

# The five-criteria patient `TestPublishedWorkedExample` pins by hand against
# Table 6: score 5, so the >=3 row - 15.0% (11.1-20.0).
WORKED_EXAMPLE_OVERRIDES = {
    "history_of_ischaemic_heart_disease": True,
    "history_of_cerebrovascular_disease": True,
    "insulin_treated_diabetes": True,
    "serum_creatinine_mg_dl": 2.3,
    "surgery_category": "intraperitoneal",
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

    def test_description_does_not_promise_the_deleted_fields(self, calculator):
        """The old description named `risk_level` and `estimated_mace_risk_pct`.

        Neither exists any more, so the discovery text has to point at the
        measures and the standing warning instead of at a sentinel string.
        """
        description = calculator.description
        for gone in ("risk_level", "estimated_mace_risk_pct", "Not available"):
            assert gone not in description
        assert "mace_risk_30d" in description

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
        assert_value(result, POINTS_KEY, 1.0)
        assert result.audit.criteria_present[criterion_key] == 1
        assert sum(result.audit.criteria_present.values()) == 1

    @pytest.mark.parametrize(
        "category",
        ["intraperitoneal", "intrathoracic", "suprainguinal_vascular"],
    )
    def test_high_risk_surgery_categories(self, calculator, category):
        result = calculator.calculate(make_input(surgery_category=category))
        assert_value(result, POINTS_KEY, 1.0)
        assert result.audit.criteria_present["high_risk_surgery"] == 1

    def test_other_surgery_scores_nothing(self, calculator):
        result = calculator.calculate(make_input(surgery_category="other"))
        assert_value(result, POINTS_KEY, 0.0)
        assert result.audit.criteria_present["high_risk_surgery"] == 0

    def test_criteria_keys_are_in_table_order(self, calculator):
        result = calculator.calculate(make_input())
        assert tuple(result.audit.criteria_present.keys()) == CRITERION_KEYS

    def test_non_insulin_diabetes_scores_nothing(self, calculator):
        """The criterion is insulin therapy, not diabetes."""
        result = calculator.calculate(make_input(insulin_treated_diabetes=False))
        assert result.audit.criteria_present["insulin_treated_diabetes"] == 0


class TestCreatinineThreshold:
    """Table 6: "Serum creatinine level >=2 mg/dL"."""

    @pytest.mark.parametrize(
        ("creatinine", "expected"),
        [(0.9, 0), (1.9, 0), (1.99, 0), (2.0, 1), (2.01, 1), (5.0, 1)],
    )
    def test_mg_dl_threshold_is_inclusive(self, calculator, creatinine, expected):
        result = calculator.calculate(make_input(serum_creatinine_mg_dl=creatinine))
        assert result.audit.criteria_present["creatinine_threshold_met"] == expected
        assert_value(result, POINTS_KEY, float(expected))

    @pytest.mark.parametrize(
        ("creatinine", "expected"),
        [(80.0, 0), (176.7, 0), (176.8, 1), (177.0, 1), (400.0, 1)],
    )
    def test_umol_l_threshold_matches_mg_dl(self, calculator, creatinine, expected):
        data = {k: v for k, v in BASELINE.items() if k != "serum_creatinine_mg_dl"}
        data["serum_creatinine_umol_l"] = creatinine
        result = calculator.calculate(data)
        assert result.audit.criteria_present["creatinine_threshold_met"] == expected
        assert_value(result, POINTS_KEY, float(expected))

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
        assert_value(result, POINTS_KEY, float(score))
        assert_value(result, MACE_KEY, risk_pct)
        assert result.audit.mace_risk_ci == risk_ci
        assert RISK_BY_SCORE[score] == (risk_pct, risk_ci)

    def test_outcome_and_auc_are_reported(self, calculator):
        result = calculator.calculate(make_input())
        assert result.audit.outcome_definition == OUTCOME_DEFINITION
        assert result.audit.outcome_definition == "30-day myocardial infarction, cardiac arrest, or death"
        assert result.audit.model_auc == MODEL_AUC == "0.68-0.76"

    def test_neither_measure_is_ever_banded(self, calculator):
        """The guideline defines no RCRI categories, for any score 0-6.

        This replaces the pre-migration assertion that `risk_level` was the
        string "Not available"; the envelope's answer is a null band triple on
        both measures plus the standing warning the base emits (design §6.6).
        """
        for score in range(MAX_SCORE + 1):
            result = calculator.calculate(_input_for_score(score))
            assert_no_band(result, POINTS_KEY)
            assert_no_band(result, MACE_KEY)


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
            assert_value(
                result, POINTS_KEY, float(sum(result.audit.criteria_present.values()))
            )

    def test_every_score_0_to_6_is_reachable(self, calculator):
        seen = {
            get_measure(calculator.calculate(data), POINTS_KEY).value
            for data in self._all_inputs()
        }
        assert seen == {float(i) for i in range(0, 7)}

    def test_risk_estimate_is_monotone_non_decreasing(self, calculator):
        previous = None
        for score in range(MAX_SCORE + 1):
            risk = get_measure(
                calculator.calculate(_input_for_score(score)), MACE_KEY
            ).value
            if previous is not None:
                assert risk >= previous
            previous = risk


class TestWarnings:
    def test_no_categories_warning_always_present(self, calculator):
        """The base emits it from the declarations, once, naming both keys."""
        for score in range(MAX_SCORE + 1):
            result = calculator.calculate(_input_for_score(score))
            warnings = assert_warning(result, "no_published_risk_categories")
            assert len(warnings) == 1
            assert cites(_NO_BANDS_REASON) in warnings[0].message
            for key in (POINTS_KEY, MACE_KEY):
                assert key in warnings[0].message

    def test_no_categories_warning_names_where_the_rates_come_from(self, calculator):
        """Task 6: refusing a category must not leave the rates authorless.

        The four per-score numbers this calculator returns are quoted by the
        standing warning, with the node that prints them named - `chk_028_02_d096a019`
        is the only place in the guideline that states the score-0 row at all.
        """
        message = assert_warning(
            calculator.calculate(_input_for_score(0)), "no_published_risk_categories"
        )[0].message
        assert cites("chk_028_02_d096a019") in message
        assert (
            "A score of 0 indicates a 4% risk of 30 day mortality, MI, or cardiac "
            "arrest" in message
        )
        assert "reports an event rate per score, not named strata" in message
        assert "chk_" not in message

    def test_score_zero_warning(self, calculator):
        result = calculator.calculate(make_input())
        warnings = assert_warning(result, "guideline_gap")
        assert any("Table 6 prints no score-0 row" in w.message for w in warnings)

    def test_score_one_has_no_score_zero_warning(self, calculator):
        result = calculator.calculate(make_input(history_of_ischaemic_heart_disease=True))
        assert not any(
            "Table 6 prints no score-0 row" in w.message for w in result.warnings
        )

    def test_creatinine_exactly_at_threshold_warns(self, calculator):
        result = calculator.calculate(make_input(serum_creatinine_mg_dl=2.0))
        warnings = assert_warning(result, "boundary_inclusiveness_disagrees")
        assert len(warnings) == 1
        assert "exactly 2.0" in warnings[0].message

    def test_creatinine_above_threshold_does_not_warn(self, calculator):
        result = calculator.calculate(make_input(serum_creatinine_mg_dl=2.4))
        assert not any(
            "exactly 2.0" in w.message for w in result.warnings
        )

    def test_creatinine_umol_on_threshold_warns(self, calculator):
        data = {k: v for k, v in BASELINE.items() if k != "serum_creatinine_mg_dl"}
        data["serum_creatinine_umol_l"] = 177.0
        result = calculator.calculate(data)
        warnings = assert_warning(result, "boundary_inclusiveness_disagrees")
        assert len(warnings) == 1
        assert "176.8 umol/L" in warnings[0].message

    def test_other_surgery_warns_about_table_5(self, calculator):
        result = calculator.calculate(make_input(surgery_category="other"))
        warnings = assert_warning(result, "guideline_gap")
        assert any(
            "Table 5 'high surgical risk (>5%)'" in w.message for w in warnings
        )

    def test_high_risk_surgery_has_no_surgery_warning(self, calculator):
        result = calculator.calculate(make_input(surgery_category="intraperitoneal"))
        assert not any("Table 5" in w.message for w in result.warnings)

    def test_clean_high_risk_patient_has_only_the_categories_warning(self, calculator):
        result = calculator.calculate(
            make_input(
                history_of_ischaemic_heart_disease=True,
                serum_creatinine_mg_dl=1.1,
                surgery_category="intrathoracic",
            )
        )
        assert len(result.warnings) == 1
        assert_warning(result, "no_published_risk_categories")

    def test_every_warning_is_a_registered_code_and_message_pair(self, calculator):
        """The old `list[str]` of notes is a coded vocabulary now (design §9.2)."""
        for data in (
            make_input(),
            make_input(serum_creatinine_mg_dl=2.0),
            make_input(WORKED_EXAMPLE_OVERRIDES),
        ):
            result = calculator.calculate(data)
            assert all(warning.code and warning.message for warning in result.warnings)
            assert {warning.code for warning in result.warnings} <= WARNING_CODES
        assert {w.code for w in calculator.calculate(make_input()).warnings} == {
            "guideline_gap",
            "no_published_risk_categories",
        }
        assert {w.code for w in calculator.calculate(
            make_input(WORKED_EXAMPLE_OVERRIDES)
        ).warnings} == {"no_published_risk_categories"}


class TestPublishedWorkedExample:
    """A hand-checkable case against Table 6.

    68-year-old with prior MI, prior stroke, insulin-treated diabetes,
    creatinine 2.3 mg/dL, having an open cholecystectomy (intraperitoneal):
    five criteria, score 5, so the >=3 row - 15% (11.1-20.0).
    """

    def test_five_criteria(self, calculator):
        result = calculator.calculate(make_input(WORKED_EXAMPLE_OVERRIDES))
        assert_value(result, POINTS_KEY, 5.0)
        assert_value(result, MACE_KEY, 15.0)
        assert result.audit.mace_risk_ci == "11.1-20.0"
        assert_no_band(result, POINTS_KEY)
        assert_no_band(result, MACE_KEY)


class TestMeasureDeclarations:
    """What the base assembles from, pinned as data rather than as behaviour.

    The identity fields are the Appendix A row for `rcri`: `rcri_points` on the
    integer grid at `30d`, `mace_risk_30d` at 1 dp, both `NO_BANDS_PUBLISHED`.
    """

    def test_both_measures_are_declared(self, calculator):
        assert calculator.measures == (RCRI_POINTS, MACE_RISK_30D)
        assert calculator.headline == POINTS_KEY

    def test_points_measure_identity(self):
        assert RCRI_POINTS.unit == "points"
        assert RCRI_POINTS.direction == "higher_is_worse"
        assert RCRI_POINTS.horizon == "30d"
        assert RCRI_POINTS.outcome == "mi_cardiac_arrest_or_death"
        assert RCRI_POINTS.precision == 0

    def test_mace_measure_identity(self):
        assert MACE_RISK_30D.unit == "percent"
        assert MACE_RISK_30D.direction == "higher_is_worse"
        assert MACE_RISK_30D.horizon == "30d"
        assert MACE_RISK_30D.outcome == "mi_cardiac_arrest_or_death"
        assert MACE_RISK_30D.precision == 1

    def test_both_measures_declare_the_same_unbanded_reason(self):
        """One reason string, so the base emits one §6.6 warning naming both keys."""
        for spec in (RCRI_POINTS, MACE_RISK_30D):
            assert spec.bands.reason == _NO_BANDS_REASON

    def test_no_measure_declares_actions(self):
        """Design §7: no source node attaches an action to an RCRI threshold."""
        for measure in RcriCalculator.measures:
            assert measure.actions is None

    def test_guideline_is_anchored_to_table_6(self, calculator):
        guideline = calculator.guideline
        assert guideline.episode == "ehac270"
        assert guideline.definition == "tbl_ehac270-T6"
        # Table 6 publishes event rates, not categories, so there is no band
        # node to cite; Sec 3.3.1 Table 2 carries the Class I for pre-operative
        # assessment, which the guideline does not attach to the RCRI by name.
        assert guideline.bands is None
        assert guideline.recommendation.startswith("tbl_ehac270-ILT2 (Class I, Level B")
        assert "Lee TH" in guideline.primary_publication


class TestEnvelopeShape:
    """The shape every migrated calculator must produce (design §17.2)."""

    def test_result_is_a_risk_result(self, calculator):
        result = calculator.calculate(make_input())
        assert isinstance(result, RiskResult)
        assert result.calculator_id == "rcri"
        assert set(result.model_dump().keys()) == {
            "calculator_id", "provenance", "guideline", "headline", "scores",
            "variables", "audit", "assumptions", "warnings",
        }

    def test_headline_is_the_points_measure_on_every_call(self, calculator):
        for score in range(MAX_SCORE + 1):
            assert_headline(calculator.calculate(_input_for_score(score)), POINTS_KEY)

    def test_both_measures_are_present_and_unique(self, calculator):
        """Compared as a set: `scores[]` position carries no meaning (design §5.1)."""
        keys = [measure.key for measure in calculator.calculate(make_input()).scores]
        assert len(keys) == len(set(keys)) == 2

    def test_audit_is_the_criterion_breakdown_and_the_table_strings(self, calculator):
        result = calculator.calculate(make_input(WORKED_EXAMPLE_OVERRIDES))
        assert isinstance(result.audit, RcriAudit)
        assert result.audit.model_dump() == {
            "criteria_present": {
                "ischaemic_heart_disease": 1,
                "cerebrovascular_disease": 1,
                "congestive_heart_failure": 0,
                "insulin_treated_diabetes": 1,
                "creatinine_threshold_met": 1,
                "high_risk_surgery": 1,
            },
            "mace_risk_ci": "11.1-20.0",
            "outcome_definition": OUTCOME_DEFINITION,
            "model_auc": MODEL_AUC,
        }

    def test_both_interpretations_use_the_no_categories_template(self, calculator):
        """Design §8.2: label, value in the measure's own unit, then the fixed clause."""
        result = calculator.calculate(_input_for_score(2))
        assert get_measure(result, POINTS_KEY).interpretation == (
            "Revised Cardiac Risk Index points: 2.0 points. No published risk "
            "categories — do not categorise."
        )
        assert get_measure(result, MACE_KEY).interpretation == (
            "30-day risk of myocardial infarction, cardiac arrest or death: "
            "10.1%. No published risk categories — do not categorise."
        )

    def test_values_are_reported_on_the_declared_grids(self, calculator):
        """The base rounds to 0 dp and 1 dp; every published rate is already there."""
        result = calculator.calculate(_input_for_score(2))
        assert get_measure(result, POINTS_KEY).value == 2.0
        assert get_measure(result, MACE_KEY).value == 10.1

    def test_the_creatinine_twin_the_call_did_not_use_is_not_ledged(self, calculator):
        """Design §6.2, decision H: the renal criterion was assessed through
        `serum_creatinine_umol_l`, so `serum_creatinine_mg_dl` is absent from the
        ledger entirely.

        `rcri` declares no `considered_absent` candidates. Every RCRI criterion is a
        required field, so there is no absent input the score averages over, and an
        echoed unit twin would read as missing clinical data that is not missing.
        """
        result = calculator.calculate(
            make_input(
                {"serum_creatinine_mg_dl": None, "serum_creatinine_umol_l": 150.0}
            )
        )
        fields = [v.field for v in result.variables]

        assert "serum_creatinine_mg_dl" not in fields
        assert [
            v.state for v in result.variables if v.field == "serum_creatinine_umol_l"
        ] == ["supplied"]
        assert "not_supplied" not in {v.state for v in result.variables}

    def test_no_assumptions_are_recorded(self, calculator):
        """Every input is required, nothing is defaulted or imputed, and no
        context-keyed ladder exists, so there is nothing to record (design §9.3)."""
        for data in (make_input(), make_input(WORKED_EXAMPLE_OVERRIDES)):
            assert calculator.calculate(data).assumptions == []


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
