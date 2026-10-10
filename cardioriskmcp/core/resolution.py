"""Band resolution — the only band code in the project (design §6.2).

A calculator declares its published strata as a `BandLadder` (see
`core/declaration.py`); this module turns one declaration plus a value into the
three band fields of a `Measure`. The 33 `_get_risk_level` implementations the
audit found are deleted rather than moved, which is what stops band vocabulary
drift from recurring, and it dissolves audit defect 4 (`prevent_cvd_base10y`
passing a 0-1 probability where every other calculator passes the final
percentage) because there is no parameter left to mis-scale.

The rule is one line: `at_least` is an inclusive lower bound stated on the
measure's declared precision grid, so the band is the last rung whose floor the
value has reached (design §6.3). That inclusiveness is how a guideline's strict
inequality survives without a special case — `>8%` is `at_least=8.01` on a 2 dp
grid, so 8.0 stays `moderate` and 3.0 stays `intermediate` in `grace2`.
"""

import math

from cardioriskmcp.core.declaration import Band, BandLadder


def _floor(band: Band) -> float:
    """A rung's lower bound, with `None` ("no lower bound") below every number."""
    return -math.inf if band.at_least is None else band.at_least


def resolve_band(value: float, ladder: BandLadder) -> tuple[str, list[str], list[float]]:
    """Resolve `value` against `ladder` to `(band_slug, band_scale, band_thresholds)`.

    `band_scale` is every slug in the ladder ordered by ascending *value*, not by
    severity, so `duke_treadmill` yields `["high", "moderate", "low"]`; the
    measure's `direction` says whether ascending value is worse or better
    (design §6.5). `band_thresholds` holds one cut per rung above the lowest, so
    `band_thresholds[i]` is the inclusive floor of `band_scale[i + 1]` and
    `len(band_thresholds) == len(band_scale) - 1` — which degenerates to `[]` for
    a single-rung ladder.

    The three returned values are the whole band triple: a measure whose band
    state is `NO_BANDS_PUBLISHED` or `NOT_APPLICABLE` never reaches this function,
    and `None` values are not resolved either, so `value` is always a real number.

    The sort is a no-op for a validated `BandLadder` — that model already rejects
    a ladder that is not ascending or has more than one open rung — and is kept
    because design §6.2 states it: the resolver owns the ordering guarantee it
    returns, rather than inheriting it from whoever built the argument. It also
    means the first rung always has `at_least is None`, so the scan below cannot
    run out of rungs.
    """
    rungs = sorted(ladder.bands, key=_floor)
    band = next(
        rung.slug for rung in reversed(rungs) if rung.at_least is None or value >= rung.at_least
    )
    band_scale = [rung.slug for rung in rungs]
    band_thresholds = [rung.at_least for rung in rungs if rung.at_least is not None]
    return band, band_scale, band_thresholds
