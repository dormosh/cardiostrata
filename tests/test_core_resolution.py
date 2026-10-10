"""Contract tests for the band resolver in `cardioriskmcp/core/resolution.py`.

Design §6.2 makes `resolve_band` the only band code in the project: the 33
`_get_risk_level` implementations the audit found collapse into this one function,
and a calculator's published strata become a `BandLadder` it declares as data.
What is pinned here is therefore the resolution rule itself, on the ladders design
§6.3 verified against the published sources, plus the two cases the plan names as
Review Focus 2 (a value exactly on a rung floor) and Review Focus 3 (a one-rung
ladder) because no migration task would naturally exercise them.

`generate_interpretation` and `select_actions` are added to the same module in
Task 4 and tested there; nothing in this file asserts interpretation text.
"""

import pytest

from cardioriskmcp.core.declaration import Band, BandLadder
from cardioriskmcp.core.resolution import resolve_band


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
LQTS = ladder(("low", None), ("intermediate", 1.5), ("high", 3.5))
PAH_3STRATA_GRADE = ladder(("low", None), ("intermediate", 1.5), ("high", 2.5))
HCM_SCD = ladder(("low", None), ("intermediate", 4.0), ("high", 6.0))
KHORANA_POINTS = ladder(("low", None), ("intermediate", 1), ("high", 3))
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
        ("khorana", 3, "high"),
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
        ("khorana", 2, "intermediate"),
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


def test_single_rung_ladder_is_a_valid_measure_declaration():
    """The envelope's band-triple invariant holds for a one-rung ladder.

    `Measure` requires `band_thresholds` to be present (empty) whenever
    `band_scale` is, so a single-rung ladder must resolve to `[]` rather than
    `None` or a missing field.
    """
    band, scale, cuts = resolve_band(42.0, SINGLE_RUNG)
    assert len(cuts) == len(scale) - 1
    assert band in scale


# --------------------------------------------------------------------------
# The returned triple's shape (design §6.5)
# --------------------------------------------------------------------------

@pytest.mark.parametrize("ladder_name", sorted(ALL_LADDERS))
def test_scale_is_the_ladder_in_ascending_value_order(ladder_name):
    """`band_scale` is the declared ladder ordered by ascending `at_least`, with the
    open-bottom rung first."""
    declared = ALL_LADDERS[ladder_name]
    _, scale, cuts = resolve_band(0.0, declared)
    assert scale == [band.slug for band in declared.bands]
    assert cuts == [band.at_least for band in declared.bands if band.at_least is not None]
    assert cuts == sorted(cuts)


@pytest.mark.parametrize("ladder_name", sorted(ALL_LADDERS))
def test_each_threshold_is_the_floor_of_the_next_rung(ladder_name):
    """The one mechanical invariant design §6.5 keeps: one cut per rung above the
    lowest, and `band_thresholds[i]` is the floor of `band_scale[i + 1]`."""
    _, scale, cuts = resolve_band(0.0, ALL_LADDERS[ladder_name])
    assert len(cuts) == len(scale) - 1
    for index, cut in enumerate(cuts):
        assert cut == ALL_LADDERS[ladder_name].bands[index + 1].at_least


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
    """Appendix A writes points ladders as ints (`khorana` `[1, 3]`, `pesi` `[66, ...]`);
    the resolver's declared return type is `list[float]`, so the emitted thresholds
    must be floats for the contract suite to compare them against a 0 dp measure."""
    _, _, cuts = resolve_band(2, KHORANA_POINTS)
    assert cuts == [1.0, 3.0]
    assert all(isinstance(cut, float) for cut in cuts)


def test_int_and_float_values_resolve_identically():
    """A points measure arrives as an `int`, a percent measure as a `float`; the
    comparison is on value, not on type."""
    assert resolve_band(3, KHORANA_POINTS)[0] == resolve_band(3.0, KHORANA_POINTS)[0] == "high"


def test_resolution_is_deterministic():
    """Design §8.4(4): same input, byte-identical output — the base class calls the
    resolver once per measure per request and the contract suite re-runs it."""
    first = resolve_band(8.0, EUROSCORE)
    second = resolve_band(8.0, EUROSCORE)
    assert first == second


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
