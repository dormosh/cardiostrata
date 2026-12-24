"""Contract tests for the declaration types in `cardioriskmcp/core/declaration.py`.

These are the types a calculator declares as data (design §6.1, §6.4, §10.2). The
algorithm that turns a declaration plus a value into a band triple belongs to
Task 3; nothing here asserts band resolution, only that a declaration cannot be
written in a way that would make resolution ambiguous.

Every case named in the plan's Task 2 Step 1 is pinned here.
"""

import pytest
from pydantic import ValidationError

from cardioriskmcp.core.declaration import (
    NOT_APPLICABLE,
    Band,
    BandLadder,
    BucketLadder,
    ByInput,
    MeasureSpec,
    NoBandsPublished,
    NotApplicable,
)
from cardioriskmcp.core.envelope import Action, Measure

# `NO_BANDS_PUBLISHED` is no longer a singleton: the state carries the reason the
# design §6.6 standing warning is built from, so every declaration states it.
UNBANDED = NoBandsPublished(reason="the source publishes an event rate, not named strata")

# --------------------------------------------------------------------------
# Fixtures: the declarations Appendix A and design §6.4 actually require
# --------------------------------------------------------------------------

EUROSCORE_LADDER = BandLadder(
    bands=[
        Band(slug="low", at_least=None),
        Band(slug="moderate", at_least=4.0),
        Band(slug="high", at_least=8.01),
    ]
)

DUKE_LADDER = BandLadder(
    bands=[
        Band(slug="high", at_least=None),
        Band(slug="moderate", at_least=-10.0),
        Band(slug="low", at_least=5.0),
    ]
)

# `khorana` vte_risk_points at precision 0 — low/None · intermediate/1 · high/2.
# The 2 sits where the cardio-oncology guideline states high risk
# ("high-risk ambulatory patients receiving systemic cancer therapy (Khorana score
# >= 2)"), so the band and the `at_least=2` thromboprophylaxis action agree.
KHORANA_LADDER = BandLadder(
    bands=[
        Band(slug="low", at_least=None),
        Band(slug="intermediate", at_least=1),
        Band(slug="high", at_least=2),
    ]
)


def score2_age_ladder() -> ByInput:
    """The context-keyed ladder from design §6.4."""
    return ByInput(
        field="age",
        bucket=lambda age: "under_50" if age < 50 else "age_50_69",
        ladders={
            "under_50": BucketLadder(
                band=BandLadder(
                    bands=[
                        Band(slug="low_to_moderate", at_least=None),
                        Band(slug="high", at_least=2.5),
                        Band(slug="very_high", at_least=7.5),
                    ]
                )
            ),
            "age_50_69": BucketLadder(
                band=BandLadder(
                    bands=[
                        Band(slug="low_to_moderate", at_least=None),
                        Band(slug="high", at_least=5.0),
                        Band(slug="very_high", at_least=10.0),
                    ]
                )
            ),
        },
    )


def make_spec(**overrides) -> MeasureSpec:
    """A minimal valid measure declaration: banded, no actions, no outcome."""
    fields = dict(
        key="cvd_risk_10y",
        label="10-year risk of fatal and non-fatal atherothrombotic CVD",
        unit="percent",
        direction="higher_is_worse",
        horizon="10y",
        precision=2,
        bands=EUROSCORE_LADDER,
    )
    fields.update(overrides)
    return MeasureSpec(**fields)


# --------------------------------------------------------------------------
# Band
# --------------------------------------------------------------------------

@pytest.mark.parametrize("slug", ["High", "high risk", "high-risk", "very high", "", "1high"])
def test_band_slug_must_be_snake_case(slug):
    with pytest.raises(ValidationError):
        Band(slug=slug, at_least=None)


def test_band_slug_accepts_the_corpus_vocabulary():
    for slug in [
        "low",
        "moderate",
        "high",
        "very_high",
        "low_to_moderate",
        "intermediate",
        "intermediate_low",
        "intermediate_high",
        "borderline",
        "pe_unlikely",
        "non_high_bleeding_risk",
        "class_ii",
    ]:
        assert Band(slug=slug, at_least=None).slug == slug


# --------------------------------------------------------------------------
# BandLadder: Step 1 — rejects bands not ascending by `at_least`
# --------------------------------------------------------------------------

def test_ascending_ladder_is_accepted():
    ladder = BandLadder(
        bands=[Band(slug="low", at_least=None), Band(slug="moderate", at_least=4.0)]
    )
    assert [band.slug for band in ladder.bands] == ["low", "moderate"]


def test_descending_ladder_is_rejected():
    with pytest.raises(ValidationError) as excinfo:
        BandLadder(
            bands=[
                Band(slug="low", at_least=None),
                Band(slug="high", at_least=8.01),
                Band(slug="moderate", at_least=4.0),
            ]
        )
    assert "ascending" in str(excinfo.value)


def test_out_of_order_ladder_is_rejected():
    with pytest.raises(ValidationError):
        BandLadder(
            bands=[
                Band(slug="low", at_least=None),
                Band(slug="high", at_least=8.01),
                Band(slug="moderate", at_least=4.0),
            ]
        )


def test_negative_thresholds_must_still_ascend():
    """`duke_treadmill` is the inverted-direction reference (design §6.5)."""
    assert [band.at_least for band in DUKE_LADDER.bands][1:] == [-10.0, 5.0]
    with pytest.raises(ValidationError):
        BandLadder(
            bands=[
                Band(slug="high", at_least=None),
                Band(slug="low", at_least=5.0),
                Band(slug="moderate", at_least=-10.0),
            ]
        )


def test_repeated_threshold_is_rejected():
    """Two rungs on the same floor make one rung unreachable."""
    with pytest.raises(ValidationError):
        BandLadder(
            bands=[
                Band(slug="low", at_least=None),
                Band(slug="moderate", at_least=4.0),
                Band(slug="high", at_least=4.0),
            ]
        )


# --------------------------------------------------------------------------
# BandLadder: Step 1 — rejects more than one `at_least=None`
# --------------------------------------------------------------------------

def test_more_than_one_open_rung_is_rejected():
    with pytest.raises(ValidationError) as excinfo:
        BandLadder(
            bands=[
                Band(slug="low", at_least=None),
                Band(slug="moderate", at_least=None),
                Band(slug="high", at_least=4.0),
            ]
        )
    assert "at_least" in str(excinfo.value)


def test_open_rung_must_come_first():
    with pytest.raises(ValidationError):
        BandLadder(
            bands=[
                Band(slug="moderate", at_least=4.0),
                Band(slug="low", at_least=None),
            ]
        )


def test_ladder_with_no_open_rung_is_rejected():
    """design §6.2: the resolver has no default below the lowest cut.

    A closed-bottom ladder would leave every value under 4.0 unresolvable, so the
    declaration is rejected rather than deferring a `StopIteration` to Task 3.
    """
    with pytest.raises(ValidationError) as excinfo:
        BandLadder(
            bands=[
                Band(slug="moderate", at_least=4.0),
                Band(slug="high", at_least=8.01),
            ]
        )
    assert "open-bottom" in str(excinfo.value)


def test_single_rung_ladder_is_a_valid_declaration():
    """Review Focus 3: one rung degenerates to zero thresholds."""
    ladder = BandLadder(bands=[Band(slug="only", at_least=None)])
    assert len(ladder.bands) == 1
    assert [band.at_least for band in ladder.bands if band.at_least is not None] == []


def test_empty_ladder_is_rejected():
    with pytest.raises(ValidationError):
        BandLadder(bands=[])


# --------------------------------------------------------------------------
# MeasureSpec: Step 1 — precision range and snake_case key
# --------------------------------------------------------------------------

@pytest.mark.parametrize("precision", [0, 1, 2, 3, 4])
def test_precision_within_the_declared_range_is_accepted(precision):
    assert make_spec(precision=precision).precision == precision


@pytest.mark.parametrize("precision", [-1, 5, 6, 10])
def test_precision_outside_the_declared_range_is_rejected(precision):
    with pytest.raises(ValidationError):
        make_spec(precision=precision)


@pytest.mark.parametrize(
    "key",
    ["CVD_risk_10y", "cvdRisk10y", "cvd-risk-10y", "cvd risk 10y", "cvd_risk_10y ", "", "10y"],
)
def test_measure_key_must_be_snake_case(key):
    with pytest.raises(ValidationError):
        make_spec(key=key)


@pytest.mark.parametrize(
    "key",
    ["cvd_risk_10y", "hf_risk_30y", "mean_stratum_grade", "pe_points_other_scale"],
)
def test_snake_case_measure_keys_are_accepted(key):
    assert make_spec(key=key).key == key


def test_horizon_suffixed_measure_key_is_accepted():
    """Appendix A / Task 18: `estimated_vte_risk_2.5m` carries a dotted horizon."""
    spec = make_spec(key="estimated_vte_risk_2.5m", horizon="2.5m", precision=1)
    assert spec.key == "estimated_vte_risk_2.5m"


def test_measure_spec_defaults():
    spec = make_spec()
    assert spec.outcome is None
    assert spec.actions is None


def test_measure_spec_carries_an_outcome_when_declared():
    """`outcome` is the endpoint id from design §10.3's `score2` declaration."""
    spec = make_spec(outcome="fatal_and_non_fatal_cvd")
    assert spec.outcome == "fatal_and_non_fatal_cvd"


def test_measure_spec_carries_actions_when_declared():
    """The only action text here is the plan-fixed one (Task 18, design §7).

    Design §7 forbids writing an action string without a node id or PMID behind
    it, and a test fixture is not a source: a fabricated threshold-and-action pair
    on a real measure key is what the rule exists to stop. The floor is a threshold,
    not a band: an `Action` hangs off its own `at_least` ladder even where that
    happens to coincide with a band floor, which is what the corrected `khorana`
    ladder now does at 2.
    """
    spec = make_spec(
        key="vte_risk_points",
        label="VTE risk points",
        unit="points",
        horizon="not_time_indexed",
        precision=0,
        bands=KHORANA_LADDER,
        actions=[
            Action(
                at_least=2,
                action="consider thromboprophylaxis with apixaban 2.5 mg twice daily",
                source="ehac244 / chk_072_07_856b54d0",
            )
        ],
    )
    assert spec.actions is not None
    assert [(a.at_least, a.source) for a in spec.actions] == [
        (2.0, "ehac244 / chk_072_07_856b54d0")
    ]


@pytest.mark.parametrize("unit", ["percent", "points", "years", "ratio"])
def test_measure_spec_uses_the_envelope_unit_vocabulary(unit):
    assert make_spec(unit=unit).unit == unit


@pytest.mark.parametrize("unit", ["percentage", "mmHg", ""])
def test_undeclared_unit_is_rejected_by_measure_spec(unit):
    with pytest.raises(ValidationError):
        make_spec(unit=unit)


@pytest.mark.parametrize("direction", ["higher_is_worse", "higher_is_better"])
def test_measure_spec_uses_the_envelope_direction_vocabulary(direction):
    assert make_spec(direction=direction).direction == direction


def test_undeclared_direction_is_rejected_by_measure_spec():
    with pytest.raises(ValidationError):
        make_spec(direction="lower_is_better")


# --------------------------------------------------------------------------
# MeasureSpec: exactly one of the four band states, never a string
# --------------------------------------------------------------------------

def test_measure_spec_accepts_a_band_ladder():
    spec = make_spec(bands=EUROSCORE_LADDER)
    assert isinstance(spec.bands, BandLadder)
    assert spec.bands is EUROSCORE_LADDER


def test_measure_spec_accepts_a_by_input_ladder():
    spec = make_spec(bands=score2_age_ladder())
    assert isinstance(spec.bands, ByInput)


def test_measure_spec_accepts_no_bands_published():
    spec = make_spec(bands=UNBANDED)
    assert spec.bands is UNBANDED


def test_measure_spec_accepts_not_applicable():
    spec = make_spec(bands=NOT_APPLICABLE)
    assert spec.bands is NOT_APPLICABLE


@pytest.mark.parametrize(
    "bands",
    ["no_bands", "not_applicable", "ladder", None, {}, 0],
)
def test_band_state_string_literals_are_rejected(bands):
    """Step 3: the three states are types, not strings."""
    with pytest.raises(ValidationError):
        make_spec(bands=bands)


def test_a_new_band_state_class_is_not_accepted():
    class SomethingElse:
        pass

    with pytest.raises(ValidationError):
        make_spec(bands=SomethingElse())


# --------------------------------------------------------------------------
# ByInput: context-keyed ladders (design §6.4)
# --------------------------------------------------------------------------

def test_by_input_selects_the_ladder_for_each_bucket():
    by_input = score2_age_ladder()
    assert by_input.bucket_for(49) == "under_50"
    assert by_input.bucket_for(50) == "age_50_69"
    assert by_input.ladder_for(49).bands[1].at_least == 2.5
    assert by_input.ladder_for(50).bands[1].at_least == 5.0


def test_by_input_rejects_a_bucket_key_missing_from_ladders():
    """Step 1: a bucket the mapping cannot answer is an error, not a silent fallback."""
    by_input = ByInput(
        field="version",
        bucket=lambda version: str(version),
        ladders={"original": BucketLadder(band=EUROSCORE_LADDER)},
    )
    with pytest.raises(ValueError) as excinfo:
        by_input.ladder_for("simplified")
    assert "simplified" in str(excinfo.value)
    assert "original" in str(excinfo.value)


def test_by_input_rejects_a_bucket_that_is_not_a_string():
    by_input = ByInput(
        field="version",
        bucket=lambda version: 3,
        ladders={"3": BucketLadder(band=EUROSCORE_LADDER)},
    )
    with pytest.raises(ValueError):
        by_input.ladder_for("anything")


def test_by_input_ladders_may_map_to_no_bands_published():
    """`grace2` and `prevent_cvd_base10y` key band state by `outcome` (design §6.4)."""
    by_input = ByInput(
        field="outcome",
        bucket=lambda outcome: str(outcome),
        ladders={
            "death_risk_6m": BucketLadder(
                band=BandLadder(
                    bands=[
                        Band(slug="low", at_least=None),
                        Band(slug="intermediate", at_least=3.0),
                        Band(slug="high", at_least=8.01),
                    ]
                )
            ),
            "death_risk_1y": BucketLadder(band=UNBANDED),
        },
    )
    assert by_input.ladder_for("death_risk_1y") is UNBANDED
    assert isinstance(by_input.ladder_for("death_risk_6m"), BandLadder)


def test_by_input_ladders_may_not_map_to_not_applicable():
    """`bands` may be NOT_APPLICABLE; a context-keyed ladder may not (Task 2 signature)."""
    with pytest.raises(ValidationError):
        ByInput(
            field="outcome",
            bucket=lambda outcome: str(outcome),
            ladders={"death_risk_1y": BucketLadder(band=NOT_APPLICABLE)},
        )


def test_by_input_requires_at_least_one_ladder():
    with pytest.raises(ValidationError):
        ByInput(field="age", bucket=lambda age: "under_50", ladders={})


def test_by_input_requires_a_field_name():
    """`field` names the validated input Task 5 reads, so it cannot be empty."""
    with pytest.raises(ValidationError):
        ByInput(
            field="",
            bucket=lambda age: "under_50",
            ladders={"under_50": BucketLadder(band=EUROSCORE_LADDER)},
        )


def test_by_input_ladder_is_validated_on_declaration():
    """A malformed ladder inside the mapping fails at declaration, not at call time.

    The value is written as a plain dict, so `ByInput` coerces it to a `BandLadder`
    and the ordering validator inside that coercion is what raises — a
    non-`BandLadder` object would fail the type check before any rule ran.
    """
    with pytest.raises(ValidationError) as excinfo:
        ByInput(
            field="age",
            bucket=lambda age: "under_50",
            ladders={
                "under_50": {
                    "band": {
                        "bands": [
                            {"slug": "low", "at_least": None},
                            {"slug": "high", "at_least": 1.0},
                            {"slug": "moderate", "at_least": 0.5},
                        ]
                    }
                }
            },
        )
    assert "ascending" in str(excinfo.value)


# --------------------------------------------------------------------------
# Bucket records: band ladder and action ladder together (design §6.4, §7)
# --------------------------------------------------------------------------


def test_a_bucket_record_carries_its_own_action_ladder():
    """`tbl_ehab484-T23` treats >=7.5% as very high under 50 and >=10% at 50-69.

    One flat list would attach one age band's threshold to the other band's
    patients, which is the failure ADR-0004 known gap 2 recorded and this shape
    removes.
    """
    under_50 = Action(
        at_least=7.5, action="treatment is recommended", source="tbl_ehab484-T23"
    )
    age_50_69 = Action(
        at_least=10.0, action="treatment is recommended", source="tbl_ehab484-T23"
    )
    by_input = ByInput(
        field="age",
        bucket=lambda age: "under_50" if age < 50 else "age_50_69",
        ladders={
            "under_50": BucketLadder(band=EUROSCORE_LADDER, actions=[under_50]),
            "age_50_69": BucketLadder(band=EUROSCORE_LADDER, actions=[age_50_69]),
        },
    )
    assert by_input.actions_for(45) == [under_50]
    assert by_input.actions_for(55) == [age_50_69]
    assert by_input.ladder_for(45) is EUROSCORE_LADDER


def test_a_bucket_may_declare_no_actions_at_all():
    """`None` (declares none) stays distinguishable from `[]` (crossed none)."""
    by_input = ByInput(
        field="age",
        bucket=lambda age: "under_50",
        ladders={"under_50": BucketLadder(band=EUROSCORE_LADDER)},
    )
    assert by_input.actions_for(45) is None


def test_an_undeclared_bucket_raises_for_actions_as_it_does_for_bands():
    by_input = ByInput(
        field="age",
        bucket=lambda age: "over_70",
        ladders={"under_50": BucketLadder(band=EUROSCORE_LADDER)},
    )
    with pytest.raises(ValueError) as excinfo:
        by_input.actions_for(72)
    assert "under_50" in str(excinfo.value)


def test_a_bucketed_measure_may_not_also_declare_flat_actions():
    """Two action ladders for one measure is the drift this shape exists to stop."""
    with pytest.raises(ValidationError) as excinfo:
        MeasureSpec(
            key="cvd_risk_10y",
            label="10-year CVD risk",
            unit="percent",
            direction="higher_is_worse",
            horizon="10y",
            precision=2,
            bands=score2_age_ladder(),
            actions=[
                Action(at_least=7.5, action="treat", source="tbl_ehab484-T23")
            ],
        )
    assert "BucketLadder" in str(excinfo.value)


def test_an_action_grade_is_copied_and_a_closed_vocabulary():
    """An invented class or level is a fabrication, not a typo.

    A class alone is legal — an algorithm figure prints "(Class IIa)" and no level —
    while a level with no class is a grade mis-copied from a recommendation table.
    """
    Action(
        at_least=2.5,
        action="add a prostacyclin analogue",
        source="fig_ehac237-f9",
        clazz="IIa",
    )
    with pytest.raises(ValidationError) as half:
        Action(
            at_least=7.5,
            action="treatment is recommended",
            source="tbl_ehab484-T23",
            level="C",
        )
    assert "no class of recommendation" in str(half.value)
    with pytest.raises(ValidationError):
        Action(
            at_least=7.5,
            action="treatment is recommended",
            source="tbl_ehab484-T23",
            clazz="IV",
            level="A",
        )
    with pytest.raises(ValidationError):
        Action(
            at_least=7.5,
            action="treatment is recommended",
            source="tbl_ehab484-T23",
            clazz="I",
            level="D",
        )
    graded = Action(
        at_least=7.5,
        action="treatment is recommended",
        source="tbl_ehab484-T23",
        clazz="I",
        level="C",
    )
    assert (graded.clazz, graded.level) == ("I", "C")


# --------------------------------------------------------------------------
# The two null band states (design §6.1)
# --------------------------------------------------------------------------

def test_singletons_are_distinct():
    assert UNBANDED is not NOT_APPLICABLE


def test_isinstance_distinguishes_the_two_states():
    assert isinstance(UNBANDED, NoBandsPublished)
    assert not isinstance(UNBANDED, NotApplicable)
    assert isinstance(NOT_APPLICABLE, NotApplicable)
    assert not isinstance(NOT_APPLICABLE, NoBandsPublished)


def test_both_null_states_serialize_to_a_null_band_triple():
    assert UNBANDED.band_triple() == (None, None, None)
    assert NOT_APPLICABLE.band_triple() == (None, None, None)


def test_null_band_triple_builds_a_valid_measure():
    """The point of the null triple: the envelope's three band fields all go null."""
    band, band_scale, band_thresholds = UNBANDED.band_triple()
    measure = Measure(
        key="treatment_hazard_ratio",
        label="Hazard ratio for treatment",
        value=0.8,
        unit="ratio",
        direction="higher_is_better",
        horizon="not_time_indexed",
        band=band,
        band_scale=band_scale,
        band_thresholds=band_thresholds,
    )
    assert (measure.band, measure.band_scale, measure.band_thresholds) == (None, None, None)


def test_null_states_carry_no_ladder_data():
    """Neither state can be mistaken for a ladder: they expose no bands."""
    for state in (UNBANDED, NOT_APPLICABLE):
        assert not isinstance(state, (BandLadder, ByInput))
        assert not hasattr(state, "bands")


# --------------------------------------------------------------------------
# The reason a measure publishes no bands (design §6.6)
# --------------------------------------------------------------------------

def test_no_bands_published_requires_a_reason():
    """The base builds the §6.6 standing warning from this string, so an empty one
    would emit a warning that says nothing — the drift class the declaration exists
    to prevent."""
    with pytest.raises(ValueError):
        NoBandsPublished(reason="")
    with pytest.raises(ValueError):
        NoBandsPublished(reason="   ")
    with pytest.raises(ValueError):
        NoBandsPublished()


def test_no_bands_published_carries_its_reason():
    state = NoBandsPublished(reason="2022 ESC Table 6 reports an event rate per score")
    assert state.reason == "2022 ESC Table 6 reports an event rate per score"


def test_not_applicable_takes_no_reason_because_it_is_silent():
    """The asymmetry is deliberate: `NOT_APPLICABLE` emits no warning, so it has no
    reason to state."""
    assert NotApplicable().band_triple() == (None, None, None)
    with pytest.raises(TypeError):
        NotApplicable(reason="invented")


# --------------------------------------------------------------------------
# `null_reason`: the reason a measure may legitimately return no value (§5.4)
# --------------------------------------------------------------------------

def test_null_reason_defaults_to_none_for_a_measure_that_always_produces_a_value():
    assert make_spec().null_reason is None


def test_null_reason_is_declared_on_the_measure_not_supplied_per_call():
    """Both real cases are static properties of the published domain: `score2_hf`'s
    30-year calibration stops at age 59 and `life_hf`'s lifetable ends at 95."""
    spec = make_spec(
        key="hf_risk_30y",
        bands=UNBANDED,
        null_reason="the 30-year calibration is published only for ages 40-59",
    )
    assert spec.null_reason == "the 30-year calibration is published only for ages 40-59"


def test_an_empty_null_reason_is_rejected():
    """An empty reason would render `"<label>: not available — ."`."""
    with pytest.raises(ValidationError):
        make_spec(null_reason="")


# --------------------------------------------------------------------------
# Declarations the migration tasks will actually write (Appendix A)
# --------------------------------------------------------------------------

def test_euroscore_declaration_is_stated_on_its_2dp_grid():
    """design §6.3: the guideline's `>8%` survives as `at_least=8.01` on the
    measure's own precision grid, so 8.0 stays `moderate`. Task 21 is the
    boundary reference for this ladder."""
    spec = make_spec(
        key="in_hospital_mortality_pct",
        label="In-hospital mortality",
        unit="percent",
        horizon="in_hospital",
        precision=2,
        bands=EUROSCORE_LADDER,
    )
    assert [band.slug for band in spec.bands.bands] == ["low", "moderate", "high"]
    cuts = [band.at_least for band in spec.bands.bands if band.at_least is not None]
    assert cuts == [4.0, 8.01]


def test_duke_treadmill_declaration_is_accepted_as_declared():
    spec = make_spec(
        key="duke_treadmill_score",
        label="Duke treadmill score",
        unit="points",
        direction="higher_is_better",
        horizon="not_time_indexed",
        precision=1,
        bands=DUKE_LADDER,
    )
    assert [band.slug for band in spec.bands.bands] == ["high", "moderate", "low"]
    assert [band.at_least for band in spec.bands.bands if band.at_least is not None] == [-10.0, 5.0]


def test_lqts_declaration_uses_the_half_point_grid():
    spec = make_spec(
        key="lqts_diagnostic_points",
        label="LQTS diagnostic score",
        unit="points",
        direction="higher_is_worse",
        horizon="not_time_indexed",
        precision=1,
        bands=BandLadder(
            bands=[
                Band(slug="low", at_least=None),
                Band(slug="intermediate", at_least=1.5),
                Band(slug="high", at_least=3.5),
            ]
        ),
    )
    assert spec.precision == 1
    assert spec.bands.bands[2].at_least == 3.5


# --------------------------------------------------------------------------
# Declarations are shared module-level constants: no calculator may rebind them
# --------------------------------------------------------------------------

@pytest.mark.parametrize(
    "declaration,attribute",
    [
        (EUROSCORE_LADDER, "bands"),
        (Band(slug="low", at_least=None), "at_least"),
        (score2_age_ladder(), "field"),
        (score2_age_ladder(), "ladders"),
        (make_spec(), "bands"),
        (make_spec(), "precision"),
    ],
)
def test_declarations_are_frozen(declaration, attribute):
    """No calculator may rebind a field of a shared module-level declaration.

    This is attribute assignment only: `bands` stays a `list` per the plan's
    signature, so not mutating a shared ladder in place is a declaration
    convention rather than something this model enforces.
    """
    with pytest.raises(ValidationError):
        setattr(declaration, attribute, None)
