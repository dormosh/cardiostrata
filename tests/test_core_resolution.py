"""Contract tests for `cardioriskmcp/core/resolution.py`.

Design §6.2 makes `resolve_band` the only band code in the project: the 33
`_get_risk_level` implementations the audit found collapse into this one function,
and a calculator's published strata become a `BandLadder` it declares as data.
What is pinned here is therefore the resolution rule itself, on the ladders design
§6.3 verified against the published sources, plus the two cases the plan names as
Review Focus 2 (a value exactly on a rung floor) and Review Focus 3 (a one-rung
ladder) because no migration task would naturally exercise them.

Task 4 adds `select_actions` (design §7) and `generate_interpretation` (design
§8.2, §8.3) to the same module, and they are tested below. The interpretation
goldens are the corrected design §4.1 strings: the generator reads only the
resolved `Measure`, so every numeral it composes itself is a field value of that
measure. The label, the declared action text and the null-value reason are verbatim
echoes of declared data (design §8.4(3)) and are the only regions design §8.4(1) and
§17.2(8) exempt from that rule; the contract suite scans the rest.
"""

import re

import pytest
from pydantic import ValidationError

from cardioriskmcp.core.declaration import Band, BandLadder
from cardioriskmcp.core.envelope import Action, Measure
from cardioriskmcp.core.resolution import generate_interpretation, resolve_band, select_actions


def ladder(*rungs: tuple[str, float | None]) -> BandLadder:
    """Build a ladder from `(slug, at_least)` pairs, the Appendix A notation."""
    return BandLadder(bands=[Band(slug=slug, at_least=at_least) for slug, at_least in rungs])


# The two ladders the plan names, stated exactly as Appendix A declares them.
EUROSCORE = ladder(("low", None), ("moderate", 4.0), ("high", 8.01))
DUKE = ladder(("high", None), ("moderate", -10.0), ("low", 5.0))

# design §6.3's remaining verified rows, plus the Review Focus 2 ladders.
GRACE2_6M = ladder(("low", None), ("intermediate", 3.0), ("high", 8.01))
REVEAL2 = ladder(("low", None), ("intermediate", 7), ("high", 9))
PESI = ladder(
    ("very_low", None), ("low", 66), ("moderate", 86), ("high", 106), ("very_high", 126)
)
# Appendix A declares `lqts_diagnostic_score` at precision 1, which is the output
# rounding grid; design §6.3's "0.5 grid" describes the published scale's reachable
# values, not the declared precision. The two are different things and the steps
# below (1.4, 3.4) are finer than that scale, which is strictly safer: every real
# 0.5 step still lands on the rung the guideline names.
LQTS = ladder(("low", None), ("intermediate", 1.5), ("high", 3.5))
PAH_3STRATA_GRADE = ladder(("low", None), ("intermediate", 1.5), ("high", 2.5))
HCM_SCD = ladder(("low", None), ("intermediate", 4.0), ("high", 6.0))
# `high` starts at 2 because that is where the cardio-oncology guideline puts
# "high-risk ambulatory patients … (Khorana score >= 2)"; the 2008 paper's own
# tertile (>= 3) is not this ladder.
KHORANA_POINTS = ladder(("low", None), ("intermediate", 1), ("high", 2))
HAS_BLED = ladder(("low", None), ("moderate", 2), ("high", 3), ("very_high", 5))
SINGLE_RUNG = ladder(("only", None))

ALL_LADDERS = {
    "euroscore_ii": EUROSCORE,
    "duke_treadmill": DUKE,
    "grace2_6m": GRACE2_6M,
    "reveal2": REVEAL2,
    "pesi": PESI,
    "lqts_diagnostic_score": LQTS,
    "pah_risk_3strata": PAH_3STRATA_GRADE,
    "hcm_risk_scd": HCM_SCD,
    "khorana": KHORANA_POINTS,
    "has_bled": HAS_BLED,
    "single_rung": SINGLE_RUNG,
}


# --------------------------------------------------------------------------
# Task 3 Step 1: the plan's named cases
# --------------------------------------------------------------------------

@pytest.mark.parametrize(
    "value,expected",
    [
        (3.99, "low"),
        (4.0, "moderate"),
        (8.0, "moderate"),
        (8.01, "high"),
    ],
)
def test_euroscore_grid_boundaries(value, expected):
    """design §6.3: the guideline's `>8%` survives as `at_least=8.01` on the
    measure's own 2 dp grid, so 8.0 stays `moderate` and no clinical boundary moves."""
    assert resolve_band(value, EUROSCORE)[0] == expected


def test_duke_ascending_value_order_not_severity():
    """design §6.5: `band_scale` is ordered by ascending value even when that
    reads against intuition; `direction` on the measure carries the severity."""
    band, scale, cuts = resolve_band(-10.0, DUKE)
    assert (band, scale, cuts) == ("moderate", ["high", "moderate", "low"], [-10.0, 5.0])


# --------------------------------------------------------------------------
# Review Focus 2: a value exactly on the first banded rung's lower bound
# --------------------------------------------------------------------------

@pytest.mark.parametrize(
    "ladder_name,value,expected",
    [
        ("pah_risk_3strata", 1.5, "intermediate"),
        ("pah_risk_3strata", 2.5, "high"),
        ("hcm_risk_scd", 4.0, "intermediate"),
        ("hcm_risk_scd", 6.0, "high"),
        ("duke_treadmill", -10.0, "moderate"),
        ("duke_treadmill", 5.0, "low"),
        ("euroscore_ii", 4.0, "moderate"),
        ("grace2_6m", 3.0, "intermediate"),
        ("lqts_diagnostic_score", 1.5, "intermediate"),
        ("lqts_diagnostic_score", 3.5, "high"),
        ("reveal2", 7, "intermediate"),
        ("reveal2", 9, "high"),
        ("pesi", 66, "low"),
        ("pesi", 126, "very_high"),
        ("khorana", 1, "intermediate"),
        ("khorana", 2, "high"),
        ("has_bled", 2, "moderate"),
        ("has_bled", 5, "very_high"),
    ],
)
def test_value_on_a_rung_floor_takes_that_rung(ladder_name, value, expected):
    """`at_least` is an inclusive lower bound, so a value on the boundary takes the
    higher-severity-numbered rung in ascending-value order (Review Focus 2)."""
    assert resolve_band(value, ALL_LADDERS[ladder_name])[0] == expected


@pytest.mark.parametrize(
    "ladder_name,value,expected",
    [
        ("pah_risk_3strata", 1.49, "low"),
        ("pah_risk_3strata", 2.49, "intermediate"),
        ("hcm_risk_scd", 3.99, "low"),
        ("hcm_risk_scd", 5.99, "intermediate"),
        ("euroscore_ii", 3.99, "low"),
        ("euroscore_ii", 8.0, "moderate"),
        ("grace2_6m", 2.99, "low"),
        ("grace2_6m", 8.0, "intermediate"),
        ("lqts_diagnostic_score", 1.4, "low"),
        ("lqts_diagnostic_score", 3.4, "intermediate"),
        ("reveal2", 6, "low"),
        ("reveal2", 8, "intermediate"),
        ("pesi", 65, "very_low"),
        ("pesi", 125, "high"),
        ("khorana", 0, "low"),
        ("khorana", 1, "intermediate"),
        ("has_bled", 1, "low"),
        ("has_bled", 4, "high"),
        ("duke_treadmill", -10.1, "high"),
        ("duke_treadmill", 4.9, "moderate"),
    ],
)
def test_value_one_grid_step_below_a_rung_floor_stays_on_the_rung_below(
    ladder_name, value, expected
):
    """The other half of design §6.3: each published strict inequality is preserved
    at the step below the cut, so `pah_risk_3strata`'s `1.5-2.49` and `reveal2`'s
    `low <= 6` read the same way they do today."""
    assert resolve_band(value, ALL_LADDERS[ladder_name])[0] == expected


# --------------------------------------------------------------------------
# Review Focus 3: a ladder with a single rung
# --------------------------------------------------------------------------

@pytest.mark.parametrize("value", [-1000.0, -0.0, 0.0, 0.5, 7, 1e9])
def test_single_rung_ladder_returns_that_rung_for_any_value(value):
    """Review Focus 3: `len(band_thresholds) == len(band_scale) - 1` degenerates to
    zero thresholds, and the open-bottom rung is returned unconditionally."""
    assert resolve_band(value, SINGLE_RUNG) == ("only", ["only"], [])


def test_single_rung_triple_is_accepted_by_the_envelope():
    """Review Focus 3's output has to survive the `Measure` validator, not just be
    self-consistent: a one-rung ladder resolves to an empty `band_thresholds`, and
    `None` or a one-element list would be rejected by the
    `len(band_thresholds) == len(band_scale) - 1` rule."""
    band, scale, cuts = resolve_band(42.0, SINGLE_RUNG)
    m = Measure(
        key="single_rung",
        label="Single rung measure",
        value=42.0,
        unit="points",
        direction="higher_is_worse",
        horizon="not_time_indexed",
        band=band,
        band_scale=scale,
        band_thresholds=cuts,
    )
    assert (m.band, m.band_scale, m.band_thresholds) == ("only", ["only"], [])


# --------------------------------------------------------------------------
# The returned triple's shape (design §6.5)
# --------------------------------------------------------------------------

@pytest.mark.parametrize("ladder_name", sorted(ALL_LADDERS))
def test_scale_is_the_ladder_in_ascending_value_order(ladder_name):
    """`band_scale` is the declared ladder ordered by ascending value, with the
    open-bottom rung first — checked by what the ends of the array resolve to, so a
    reversed or truncated array fails rather than by restating the resolver's sort."""
    declared = ALL_LADDERS[ladder_name]
    _, scale, cuts = resolve_band(0.0, declared)
    assert scale == [band.slug for band in declared.bands]
    assert cuts == sorted(cuts)
    assert resolve_band(-1e9, declared)[0] == scale[0]
    assert resolve_band(1e9, declared)[0] == scale[-1]


@pytest.mark.parametrize("ladder_name", sorted(ALL_LADDERS))
def test_each_threshold_is_the_floor_of_the_next_rung(ladder_name):
    """The one mechanical invariant design §6.5 keeps, pinned behaviourally: the cut
    at index `i` is exactly the value at which resolution moves from `band_scale[i]`
    to `band_scale[i + 1]`, so the two returned arrays cannot drift apart."""
    declared = ALL_LADDERS[ladder_name]
    _, scale, cuts = resolve_band(0.0, declared)
    assert len(cuts) == len(scale) - 1
    for index, cut in enumerate(cuts):
        assert resolve_band(cut, declared)[0] == scale[index + 1]
        assert resolve_band(cut - 0.01, declared)[0] == scale[index]


@pytest.mark.parametrize("ladder_name", sorted(ALL_LADDERS))
@pytest.mark.parametrize("value", [-1e6, -12.5, -0.01, 0, 0.01, 1.5, 4.0, 8.01, 66, 1e6])
def test_every_value_resolves_to_a_rung_of_its_own_ladder(ladder_name, value):
    """No value is unresolvable and no slug outside the ladder is ever emitted —
    the invariant design §8.4(2) leans on for interpretation text."""
    band, scale, _ = resolve_band(value, ALL_LADDERS[ladder_name])
    assert band in scale


@pytest.mark.parametrize(
    "ladder_name,low_slug,high_slug",
    [
        ("euroscore_ii", "low", "high"),
        ("duke_treadmill", "high", "low"),
        ("grace2_6m", "low", "high"),
        ("pesi", "very_low", "very_high"),
        ("has_bled", "low", "very_high"),
    ],
)
def test_extreme_values_take_the_end_rungs(ladder_name, low_slug, high_slug):
    """The open-bottom rung absorbs everything below the first cut and the top rung
    everything above the last, whatever the sign of the thresholds."""
    assert resolve_band(-1e9, ALL_LADDERS[ladder_name])[0] == low_slug
    assert resolve_band(1e9, ALL_LADDERS[ladder_name])[0] == high_slug


def test_thresholds_are_floats_even_for_integer_grid_ladders():
    """Appendix A writes points ladders as ints (`khorana` `[1, 2]`, `pesi` `[66, ...]`);
    the resolver's declared return type is `list[float]`, so the emitted thresholds
    must be floats for the contract suite to compare them against a 0 dp measure."""
    _, _, cuts = resolve_band(2, KHORANA_POINTS)
    assert cuts == [1.0, 2.0]
    assert all(isinstance(cut, float) for cut in cuts)


def test_int_and_float_values_resolve_identically():
    """A points measure arrives as an `int`, a percent measure as a `float`; the
    comparison is on value, not on type."""
    assert resolve_band(3, KHORANA_POINTS)[0] == resolve_band(3.0, KHORANA_POINTS)[0] == "high"


def test_resolution_does_not_mutate_the_declaration():
    """Ladders are shared module-level constants (design §10.2), so design §6.2's
    sort must be on a copy: a resolver that reordered the ladder it was handed would
    corrupt every later call to that calculator, not just this one."""
    before = [(band.slug, band.at_least) for band in DUKE.bands]
    resolve_band(8.0, DUKE)
    resolve_band(-100.0, DUKE)
    assert [(band.slug, band.at_least) for band in DUKE.bands] == before


def test_returned_lists_are_fresh_per_call():
    """Ladders are shared module-level constants (design §10.2), so the resolver must
    hand back its own lists: a caller mutating a result's `band_scale` cannot corrupt
    the declaration every later call reads."""
    _, scale, cuts = resolve_band(8.0, EUROSCORE)
    scale.append("invented")
    cuts.append(99.0)

    band, later_scale, later_cuts = resolve_band(8.0, EUROSCORE)
    assert (band, later_scale, later_cuts) == ("moderate", ["low", "moderate", "high"], [4.0, 8.01])
    assert [band.at_least for band in EUROSCORE.bands] == [None, 4.0, 8.01]


# ==========================================================================
# Task 4: action selection (design §7) and the interpretation generator
# (design §8.2, §8.3)
# ==========================================================================

# design §4.1's worked example as corrected: a 55-year-old sits in the
# `age_50_69` bucket, so the resolved ladder is [5.0, 10.0]. The generator reads
# only the resolved `Measure`, so the measure and its thresholds are the single
# source of every numeral it can emit.
CVD_LABEL = "10-year risk of fatal and non-fatal atherothrombotic CVD"


def measure(**overrides) -> Measure:
    """A valid banded `Measure` with the design §4.1 fields, overridden per test.

    `interpretation` defaults to a placeholder because `Measure` rejects a null
    value with a null interpretation (design §5.4); the generator replaces it.
    """
    fields: dict = {
        "key": "cvd_risk_10y",
        "label": CVD_LABEL,
        "value": 3.7,
        "unit": "percent",
        "direction": "higher_is_worse",
        "horizon": "10y",
        "outcome": "fatal_and_non_fatal_cvd",
        "band": "low_to_moderate",
        "band_scale": ["low_to_moderate", "high", "very_high"],
        "band_thresholds": [5.0, 10.0],
        "actions": None,
        "interpretation": "placeholder replaced by the generator",
    }
    fields.update(overrides)
    return Measure(**fields)


def unbanded_measure(**overrides) -> Measure:
    """A `NO_BANDS_PUBLISHED` measure: the whole band triple is null (design §6.1)."""
    fields: dict = {
        "key": "hf_risk_10y",
        "label": "10-year risk of heart failure",
        "value": 12.5,
        "unit": "percent",
        "direction": "higher_is_worse",
        "horizon": "10y",
    }
    fields.update(overrides)
    return Measure(**fields)


def declared_action(at_least: float, text: str = "take the declared action") -> Action:
    """A synthetic action; these unit tests never assert clinical wording."""
    return Action(at_least=at_least, action=text, source="synthetic_node")


# Every number written as a bare decimal, including a negative sign: the scan in
# `test_every_composed_numeral_is_a_field_of_the_measure` uses this to pull the
# numerals out of a generated sentence.
_NUMERAL = re.compile(r"-?\d+(?:\.\d+)?")


def copied_prose(m: Measure, reason: str | None) -> list[str]:
    """The three regions design §8.4(1)/§17.2(8) exempt: verbatim echoes of declared
    data, not compositions — the label, each included action's text, and the
    null-value reason. Design §8.4(3) forbids rewriting any of them, so a numeral
    inside one is the declaration's, not the generator's."""
    prose = [m.label] + [action.action for action in m.actions or []]
    if reason is not None:
        prose.append(reason)
    return prose


# --------------------------------------------------------------------------
# select_actions: the threshold ladder is separate from the band ladder (§7)
# --------------------------------------------------------------------------

def test_select_actions_returns_only_crossed_thresholds_in_ascending_order():
    """`at_least` is a floor, so a value crosses it when `value >= at_least`;
    design §7 orders the emitted list ascending, whatever order it was declared in."""
    declared = [declared_action(3.0), declared_action(1.0), declared_action(2.0)]
    crossed = select_actions(2.0, declared)
    assert [action.at_least for action in crossed] == [1.0, 2.0]


def test_select_actions_treats_at_least_as_inclusive():
    """The Khorana case design §7 exists for: `at_least=2` fires at a score of exactly 2."""
    assert [a.at_least for a in select_actions(2.0, [declared_action(2.0)])] == [2.0]


@pytest.mark.parametrize("actions", [None, []])
def test_select_actions_returns_empty_when_nothing_is_declared(actions):
    assert select_actions(99.0, actions) == []


def test_select_actions_returns_empty_below_every_threshold():
    assert select_actions(0.9, [declared_action(1.0), declared_action(3.0)]) == []


def test_select_actions_compares_values_not_severity():
    """`duke_treadmill` is `higher_is_better` with negative floors; selection is
    arithmetic on the value, so the direction never enters it."""
    crossed = select_actions(-10.0, [declared_action(-10.0), declared_action(5.0)])
    assert [action.at_least for action in crossed] == [-10.0]


def test_select_actions_returns_a_fresh_list_of_the_declared_actions():
    """Ladders and action lists are shared module-level constants (design §10.2),
    so the returned list must not be the declaration itself."""
    declared = [declared_action(1.0)]
    crossed = select_actions(2.0, declared)
    crossed.append(declared_action(9.0))
    assert len(declared) == 1
    assert crossed[0] is declared[0]


# --------------------------------------------------------------------------
# design §8.2 template 1 — the ladder sentence
# --------------------------------------------------------------------------

def test_ladder_template_is_label_value_unit_dash_band():
    """design §4.1 as corrected: 3.7 is 1.3 below the 5.0 floor, which is 26% of
    the adjacent band's width, so no proximity clause is appended."""
    assert generate_interpretation(measure(value=3.7), None) == (
        "10-year risk of fatal and non-fatal atherothrombotic CVD: 3.7% — low_to_moderate."
    )


@pytest.mark.parametrize(
    "unit,value,rendered",
    [
        ("percent", 3.7, "3.7%"),
        ("points", 2.0, "2.0 points"),
        ("years", 4.5, "4.5 years"),
        ("ratio", 1.2345, "1.2345"),
    ],
)
def test_unit_suffixes_are_rendered_per_the_contract_table(unit, value, rendered):
    """Task 4 Step 3: `percent` takes a bare `%`, `points` and `years` take a
    leading space, `ratio` takes no suffix at all."""
    interpretation = generate_interpretation(
        unbanded_measure(unit=unit, value=value), None
    )
    assert interpretation.startswith(f"10-year risk of heart failure: {rendered}.")


def test_numbers_render_at_minimal_canonical_precision():
    """Design §8.4(1) as corrected: the base rounds to the declared precision
    before assembly, so the generator renders the already-rounded float as-is —
    7.0 stays `7.0`, it is not padded to the measure's 2 dp grid."""
    assert generate_interpretation(measure(value=7.0, band="high"), None) == (
        f"{CVD_LABEL}: 7.0% — high."
    )


def test_a_value_exactly_on_its_own_floor_emits_no_proximity_clause():
    """REVERSED from an earlier draft, which asserted `"5.0 sits just above the
    low_to_moderate threshold of 5.0"`.

    That sentence is false: a value equal to a threshold is not 'just above' it.
    The information it was reaching for -- that the value landed exactly on a
    boundary and which side it fell on -- is already carried by `band_thresholds`
    plus `band`. Suppressing a wrong clause is safer than inventing new copy
    ('exactly at the threshold') that no rule in §8.2 defines.
    """
    assert generate_interpretation(measure(value=5.0, band="high"), None) == (
        f"{CVD_LABEL}: 5.0% — high."
    )


# --------------------------------------------------------------------------
# design §8.3 — the proximity clause
# --------------------------------------------------------------------------

def test_bottom_band_triggers_on_the_adjacent_band_width():
    """One closed edge (5.0); the reference width is the adjacent `high` band's
    own span, 5.0 to 10.0, so the tolerance is 0.5 and 4.7 is inside it."""
    assert generate_interpretation(measure(value=4.7), None) == (
        f"{CVD_LABEL}: 4.7% — low_to_moderate. 4.7 sits just below the high threshold of 5.0."
    )


def test_top_band_triggers_on_the_adjacent_band_width():
    """The mirror case: the top band's only edge is its floor at 10.0, the
    adjacent band below spans [5.0, 10.0], so 10.3 sits just above it."""
    assert generate_interpretation(measure(value=10.3, band="very_high"), None) == (
        f"{CVD_LABEL}: 10.3% — very_high. 10.3 sits just above the high threshold of 10.0."
    )


def test_middle_band_uses_its_own_two_edges():
    """With both edges closed the width is the band's own interval, and the
    nearer edge decides the wording and the adjacent slug."""
    assert generate_interpretation(measure(value=5.2, band="high"), None) == (
        f"{CVD_LABEL}: 5.2% — high. 5.2 sits just above the low_to_moderate threshold of 5.0."
    )


def test_proximity_triggers_at_exactly_ten_percent_and_not_beyond():
    """§8.3 says `<=` 10% of the width: tolerance here is 0.5, so 4.5 is in and
    4.4 is out."""
    assert "sits just below the high threshold of 5.0." in generate_interpretation(
        measure(value=4.5), None
    )
    assert "sits just" not in generate_interpretation(measure(value=4.4), None)


@pytest.mark.parametrize(
    "m,reason,composed",
    [
        (measure(value=4.7), None, ["4.7", "4.7", "5.0"]),
        (measure(value=5.2, band="high"), None, ["5.2", "5.2", "5.0"]),
        (measure(value=10.3, band="very_high"), None, ["10.3", "10.3", "10.0"]),
        (measure(value=7.0, band="high"), None, ["7.0"]),
        (
            measure(
                value=5.2,
                band="high",
                actions=[declared_action(5.0, "start the synthetic therapy")],
            ),
            None,
            ["5.2", "5.2", "5.0"],
        ),
        (unbanded_measure(), None, ["12.5"]),
        (measure(value=None), "the requested horizon is past the published lifetable", []),
    ],
)
def test_every_composed_numeral_is_a_field_of_the_measure(m, reason, composed):
    """Design §8.4(1) for the part the generator owns. The prose it copies verbatim is
    removed first, then the remaining numerals are pinned exactly — so the scan cannot
    pass by matching nothing — and each must equal a field value of this measure,
    `value` or one of its `band_thresholds`. This is why the generator takes no ladder
    argument: a separately supplied ladder could quote a cut this measure does not have.
    The guard exists to stop the generator inventing derived numbers — a relative risk,
    "about a third" — not to police guideline copy.
    """
    text = generate_interpretation(m, reason)
    for prose in copied_prose(m, reason):
        text = text.replace(prose, "")

    found = _NUMERAL.findall(text)
    assert found == composed
    field_values = {m.value, *(m.band_thresholds or [])}
    for numeral in found:
        assert float(numeral) in field_values


def test_proximity_clause_only_names_a_slug_from_band_scale():
    """Design §8.4(2): the adjacent band named in the clause is a rung of this
    measure's own ladder."""
    for value, band in [(4.7, "low_to_moderate"), (10.3, "very_high"), (5.2, "high")]:
        interpretation = generate_interpretation(measure(value=value, band=band), None)
        sentence = interpretation.split(". ")[-1]
        slug = sentence.split(" the ")[1].split(" threshold")[0]
        assert slug in ["low_to_moderate", "high", "very_high"]


def test_binary_ladder_suppresses_the_proximity_clause():
    """One threshold means both rungs have a single edge and the band sharing
    that edge is itself unbounded, so there is no width to take 10% of
    (`dapt`, `spesi`, `precise_dapt`)."""
    binary = measure(band_scale=["low", "high"], band_thresholds=[2.0], band="high", value=2.1)
    assert generate_interpretation(binary, None) == f"{CVD_LABEL}: 2.1% — high."
    below = measure(band_scale=["low", "high"], band_thresholds=[2.0], band="low", value=1.9)
    assert generate_interpretation(below, None) == f"{CVD_LABEL}: 1.9% — low."


def test_single_rung_ladder_suppresses_the_proximity_clause():
    """Review Focus 3: a one-rung ladder resolves to zero thresholds, so the
    interval has no closed edges and the clause is suppressed."""
    single = measure(band_scale=["only"], band_thresholds=[], band="only", value=7.0)
    assert generate_interpretation(single, None) == f"{CVD_LABEL}: 7.0% — only."


def test_proximity_survives_negative_and_inverted_thresholds():
    """§8.3 calls the rule scale-free: `duke_treadmill`'s ladder runs
    `high`/`moderate`/`low` over floors -10.0 and 5.0, and the clause still reads
    off the nearer edge."""
    duke = {
        "key": "duke_treadmill_score",
        "label": "Duke treadmill score",
        "unit": "points",
        "direction": "higher_is_better",
        "horizon": "not_time_indexed",
        "band_scale": ["high", "moderate", "low"],
        "band_thresholds": [-10.0, 5.0],
    }
    middle = measure(**duke, band="moderate", value=-9.8)
    assert generate_interpretation(middle, None) == (
        "Duke treadmill score: -9.8 points — moderate. "
        "-9.8 sits just above the high threshold of -10.0."
    )
    bottom = measure(**duke, band="high", value=-11.0)
    assert generate_interpretation(bottom, None) == (
        "Duke treadmill score: -11.0 points — high. "
        "-11.0 sits just below the moderate threshold of -10.0."
    )


# --------------------------------------------------------------------------
# design §8.2 template 2 — no published risk categories
# --------------------------------------------------------------------------

def test_no_bands_published_template_states_the_value_and_the_prohibition():
    assert generate_interpretation(unbanded_measure(), None) == (
        "10-year risk of heart failure: 12.5%. No published risk categories — do not categorise."
    )


def test_a_null_band_triple_is_read_as_no_bands_published():
    """Without the `not_applicable` flag a null band triple is the unbanded template.

    The generator cannot tell the two null-band states apart from the measure alone,
    so the base passes the flag for `NOT_APPLICABLE`, and skips this call entirely for
    a not-applicable measure that declares no actions (design §8.1).
    """
    assert generate_interpretation(unbanded_measure(unit="ratio", value=0.85), None) == (
        "10-year risk of heart failure: 0.85. No published risk categories — do not categorise."
    )


# --------------------------------------------------------------------------
# design §8.2 template 4 — not applicable, with declared actions
# --------------------------------------------------------------------------

def _not_applicable_ratio(value: float, action_threshold: float) -> Measure:
    """A synthetic `NOT_APPLICABLE` measure carrying one declared action.

    No calculator in the corpus declares an action on a not-applicable measure yet, so
    the case is pinned on synthetic data with synthetic copy: inventing clinical text
    to make a test pass is what the plan's Review Focus 4 rule exists to prevent.
    """
    return unbanded_measure(
        key="treatment_hazard_ratio",
        label="Hazard ratio",
        unit="ratio",
        direction="higher_is_better",
        horizon="not_time_indexed",
        value=value,
        actions=[declared_action(action_threshold, "reconsider the regimen")],
    )


def test_a_not_applicable_measure_with_a_crossed_action_keeps_the_action_clause():
    """The band clause needs a band; the action clause does not (design §8.1)."""
    assert generate_interpretation(
        _not_applicable_ratio(value=1.4, action_threshold=1.0), None, not_applicable=True
    ) == "Hazard ratio: 1.4. reconsider the regimen."


def test_a_not_applicable_measure_with_an_uncrossed_action_states_the_value_only():
    assert generate_interpretation(
        _not_applicable_ratio(value=0.8, action_threshold=1.0), None, not_applicable=True
    ) == "Hazard ratio: 0.8."


def test_the_not_applicable_flag_emits_neither_the_prohibition_nor_a_proximity_clause():
    """Only the band clause is dropped: no `No published risk categories` sentence,
    and no proximity clause, because a measure with no thresholds has no edges."""
    sentence = generate_interpretation(
        _not_applicable_ratio(value=1.4, action_threshold=1.0), None, not_applicable=True
    )
    assert "No published risk categories" not in sentence
    assert "sits just" not in sentence


# --------------------------------------------------------------------------
# design §8.2 template 3 — the value is null
# --------------------------------------------------------------------------

def test_null_value_template_states_the_reason():
    """Design §8.2's third template, and design §5.4: the reason is the caller's
    prose, emitted verbatim. Kept numeral-free here because the lifetable limit is a
    clinical fact this module's tests must not state or restate."""
    reason = "the requested horizon is past the published lifetable"
    assert generate_interpretation(measure(value=None), reason) == (
        f"{CVD_LABEL}: not available — {reason}."
    )


def test_null_value_without_a_reason_produces_nothing_the_envelope_accepts():
    """Design §5.4: a null value requires an interpretation stating why. The
    generator does not invent a reason, and the `Measure` validator then rejects
    the null/null pair, so the gap surfaces as a validation error naming the
    constraint rather than as a sentence that hides it."""
    assert generate_interpretation(measure(value=None), None) is None
    with pytest.raises(ValidationError, match="null value requires an interpretation"):
        measure(value=None, interpretation=None)


# --------------------------------------------------------------------------
# Review Focus 4 — band, action and proximity clauses in one sentence set
# --------------------------------------------------------------------------

SYNTHETIC_FIELDS = {
    "key": "synthetic_points",
    "label": "Synthetic points measure",
    "unit": "points",
    "direction": "higher_is_worse",
    "horizon": "not_time_indexed",
    "band_scale": ["low", "intermediate", "high"],
    "band_thresholds": [1.0, 3.0],
}


def test_band_then_action_then_proximity_in_that_order():
    """Review Focus 4: one sentence per clause, in composition order, and the
    string never exceeds the three clauses. Synthetic because no calculator in
    the corpus has an action on a 0.1-grid measure."""
    m = measure(
        **SYNTHETIC_FIELDS,
        band="intermediate",
        value=2.9,
        actions=[declared_action(1.0, "take the synthetic action")],
    )
    interpretation = generate_interpretation(m, None)
    assert interpretation == (
        "Synthetic points measure: 2.9 points — intermediate. "
        "take the synthetic action. 2.9 sits just below the high threshold of 3.0."
    )
    band_clause, action_clause, proximity_clause = interpretation.split(". ")
    assert band_clause.endswith("intermediate")
    assert action_clause == "take the synthetic action"
    assert proximity_clause.startswith("2.9 sits just below")


def test_action_clause_is_one_sentence_even_with_several_crossed_actions():
    """§8.2 gives the action clause one slot; several crossed thresholds are
    joined inside it, so the three-clause ceiling holds."""
    m = measure(
        **SYNTHETIC_FIELDS,
        band="intermediate",
        value=2.0,
        actions=[
            declared_action(2.0, "take the second action"),
            declared_action(1.0, "take the first action"),
        ],
    )
    assert generate_interpretation(m, None) == (
        "Synthetic points measure: 2.0 points — intermediate. "
        "take the first action; take the second action."
    )


def test_uncrossed_actions_are_not_rendered():
    m = measure(
        **SYNTHETIC_FIELDS,
        band="low",
        value=0.5,
        actions=[declared_action(1.0, "take the synthetic action")],
    )
    assert generate_interpretation(m, None) == "Synthetic points measure: 0.5 points — low."


def test_action_text_is_emitted_verbatim():
    """Design §8.4(3): the generator may not rewrite guideline prose, so the
    declared text appears exactly as declared, including its case."""
    text = "consider thromboprophylaxis with apixaban 2.5 mg twice daily"
    actions = [declared_action(1.0, text)]
    m = measure(**SYNTHETIC_FIELDS, band="intermediate", value=2.0, actions=actions)
    assert text in generate_interpretation(m, None)


# --------------------------------------------------------------------------
# design §8.4(4) — determinism
# --------------------------------------------------------------------------

def test_interpretation_is_byte_identical_across_calls():
    first = generate_interpretation(measure(value=4.7), None)
    second = generate_interpretation(measure(value=4.7), None)
    assert first == second


def test_generator_does_not_read_the_existing_interpretation_field():
    """The base calls the generator to produce the field, so a stale value in the
    argument cannot leak into the output."""
    stale = "a stale sentence about 99.9 and invented_band"
    assert generate_interpretation(measure(value=3.7, interpretation=stale), None) == (
        f"{CVD_LABEL}: 3.7% — low_to_moderate."
    )


def test_value_exactly_on_a_closed_edge_emits_no_proximity_clause():
    """A number equal to a threshold is not 'just below/above' that threshold.

    Reachable on any integer-grid ladder: pah_risk_4strata's points measure has
    floors 2/3/4 at precision 0, so three of its four strata sat exactly on an
    edge; geneva simplified sits on 2.
    """
    ladder = BandLadder(bands=[
        Band(slug="low", at_least=None), Band(slug="intermediate_low", at_least=2.0),
        Band(slug="intermediate_high", at_least=3.0), Band(slug="high", at_least=4.0),
    ])
    for value, band in ((2.0, "intermediate_low"), (3.0, "intermediate_high"),
                        (4.0, "high")):
        slug, scale, cuts = resolve_band(value, ladder)
        assert slug == band
        m = Measure(
            key="mean_stratum_grade", label="Mean stratum grade", value=value,
            unit="points", direction="higher_is_worse", horizon="1y",
            outcome=None, band=slug, band_scale=scale, band_thresholds=cuts,
            actions=None, interpretation=None,
        )
        text = generate_interpretation(m, None)
        assert "sits just" not in text, f"{value} -> {text!r}"


def test_value_near_but_not_on_an_edge_still_emits_the_clause():
    """The guard must not suppress genuine near-misses."""
    m = Measure(
        key="cvd_risk_10y", label="10-year risk of fatal and non-fatal atherothrombotic CVD",
        value=4.7, unit="percent", direction="higher_is_worse", horizon="10y",
        outcome="fatal_and_non_fatal_cvd", band="low_to_moderate",
        band_scale=["low_to_moderate", "high", "very_high"],
        band_thresholds=[5.0, 10.0], actions=None, interpretation=None,
    )
    assert generate_interpretation(m, None).endswith(
        "4.7 sits just below the high threshold of 5.0."
    )
