"""Band resolution, action selection and interpretation generation (design §6.2, §7, §8).

A calculator declares its published strata as a `BandLadder` (see
`core/declaration.py`); this module turns one declaration plus a value into the
three band fields of a `Measure`, picks the clinical actions that value has
crossed, and renders the one sentence a caller may quote. The 33
`_get_risk_level` implementations the audit found are deleted rather than moved,
which is what stops band vocabulary drift from recurring, and it dissolves
audit defect 4 (`prevent_cvd_base10y` passing a 0-1 probability where every
other calculator passes the final percentage) because there is no parameter left
to mis-scale.

The rule is one line: `at_least` is an inclusive lower bound stated on the
measure's declared precision grid, so the band is the last rung whose floor the
value has reached (design §6.3). That inclusiveness is how a guideline's strict
inequality survives without a special case — `>8%` is `at_least=8.01` on a 2 dp
grid, so 8.0 stays `moderate` and 3.0 stays `intermediate` in `grace2`.
"""

import math

from cardioriskmcp.core.declaration import Band, BandLadder
from cardioriskmcp.core.envelope import Action, Measure

# How each unit is written next to a number in an interpretation (design §8.2).
# `percent` is the only symbol that closes up against the number, and `ratio`
# takes no suffix at all, which is why this is a table rather than a format string.
_UNIT_SUFFIXES: dict[str, str] = {
    "percent": "%",
    "points": " points",
    "years": " years",
    "ratio": "",
}

# design §8.3: the proximity window is a tenth of the reference width, which is
# what makes the rule scale-free across percent, points and negative ladders.
_PROXIMITY_FRACTION = 0.1

# design §6.6 and §8.2: the unbanded sentence is fixed prose, identical for every
# calculator. The calculator-specific reason for the gap belongs in the
# `no_published_risk_categories` Warning, which the contract suite asserts by
# code, not in this string.
_NO_BANDS_SENTENCE = "No published risk categories — do not categorise."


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


def select_actions(value: float, actions: list[Action] | None) -> list[Action]:
    """The actions whose threshold `value` has crossed, ascending (design §7).

    Actions hang off their own `at_least` ladder rather than off the band ladder,
    because a guideline attaches actions to thresholds and publishes categories
    independently: `ehac244` supports thromboprophylaxis at "Khorana score >= 2"
    while its 2008 primary publication tiers high risk at >= 3, so a band change can
    move a floor without moving an action (and `tests/test_khorana.py` pins that the
    two now agree at 2). A ceiling or prohibition has no form here at all — see ADR-0004
    known gap 3. `at_least` is inclusive, matching a band floor, and the
    comparison is arithmetic on the value alone — a `higher_is_better` measure
    such as `duke_treadmill` selects the same way, because its direction is
    carried by the measure, not by the threshold.

    A fresh list is returned so a caller cannot mutate a calculator's shared
    module-level declaration.
    """
    if not actions:
        return []
    crossed = [action for action in actions if value >= action.at_least]
    return sorted(crossed, key=lambda action: action.at_least)


def _render(number: float) -> str:
    """Render an already-rounded number exactly as the envelope holds it.

    `BaseCalculator` rounds every value to its `MeasureSpec.precision` before
    assembly (design §10.1), so the generator emits the canonical repr of that
    float: 5.0 stays `5.0` rather than being padded to a 2 dp grid. That is what
    lets design §8.4(1) be checked by parsing the numeral and comparing it to the
    measure's field values instead of to a decimal count.

    `repr` of a float switches to scientific notation outside roughly 1e-4 to 1e16,
    which a parser of §8.4(1) would have to cope with. Those magnitudes are
    unreachable here: the declared precision range is 0-4 (`declaration.PRECISION_*`),
    so a value that small rounds to `0.0`, and no measure in the corpus exceeds four
    digits. Fixed notation is therefore the whole contract today.
    """
    return str(float(number))


def _proximity_clause(m: Measure) -> str | None:
    """The "sits just below/above" sentence, or `None` when it does not apply.

    design §8.3 states the trigger but not the width of an open-ended band, and a
    bottom or top band has one edge and therefore no interval of its own. The
    reference width is taken from the adjacent band that shares that edge, which
    keeps the tolerance scale-free and suppresses the clause for a binary ladder
    (`dapt`, `spesi`, `precise_dapt`) where the adjacent band is itself unbounded
    and no width exists. A single-rung ladder has no closed edge at all and is
    suppressed for the same reason (Review Focus 3).

    The edges come from `m.band_scale` and `m.band_thresholds` — the resolved
    output — rather than from a ladder passed alongside, because two sources can
    disagree and the clause must quote a threshold that is a field of the measure
    it describes (design §8.4(1)). Called only for a banded measure with a
    non-null value: a null value takes the other template, and an unbanded
    measure has no edges to measure against.
    """
    scale = m.band_scale
    thresholds = m.band_thresholds
    if scale is None or thresholds is None:
        return None

    index = scale.index(m.band)
    lower = thresholds[index - 1] if index > 0 else None
    upper = thresholds[index] if index < len(thresholds) else None

    if lower is not None and upper is not None:
        width = upper - lower
        if m.value - lower <= upper - m.value:
            edge, slug, below = lower, scale[index - 1], False
        else:
            edge, slug, below = upper, scale[index + 1], True
    elif upper is not None:
        # Bottom rung: the only closed edge is the floor of the band above.
        if len(thresholds) < 2:
            return None
        edge, slug, below = upper, scale[index + 1], True
        width = thresholds[1] - thresholds[0]
    elif lower is not None:
        # Top rung: the only closed edge is this band's own floor.
        if index < 2:
            return None
        edge, slug, below = lower, scale[index - 1], False
        width = thresholds[index - 1] - thresholds[index - 2]
    else:
        return None

    distance = abs(m.value - edge)
    if distance == 0 or distance > _PROXIMITY_FRACTION * width:
        # A value exactly ON a closed edge is not "just below/above" it -- the
        # clause would assert that the number equals itself. Reachable on any
        # integer-grid ladder (pah_risk_4strata at 2/3/4, geneva simplified at 2).
        return None
    return (
        f"{_render(m.value)} sits just {'below' if below else 'above'} "
        f"the {slug} threshold of {_render(edge)}."
    )

def generate_interpretation(
    m: Measure, reason: str | None, *, not_applicable: bool = False
) -> str | None:
    """The one sentence a caller may quote about this measure (design §8.2).

    Four templates: three are selected by what the resolved measure holds, the
    fourth by the one flag a measure cannot carry in its own fields:

    - value is null — `"<label>: not available — <reason>."`, and `reason` is
      mandatory because design §5.4 forbids a null value without a stated cause.
    - no band triple and `not_applicable` false — `"<label>: <value><unit>. No
      published risk categories — do not categorise."`
    - banded — `"<label>: <value><unit> — <band>."`, then one sentence for the
      actions the value crossed and one for the proximity trigger, in that order
      and never more.
    - `not_applicable` true — the banded template with the band clause dropped:
      `"<label>: <value><unit>[. <action clause>]"`. Design §8.1 omits the sentence
      only for a `NOT_APPLICABLE` measure that declares no actions, so one that does
      declare an action must still say so. Nothing here is new prose: label, value,
      unit and action text are all declared data, and the proximity clause needs
      edges a not-applicable measure does not have.

    The generator reads only the resolved `Measure`: `m.actions` is re-filtered
    against `m.value` so the clause cannot disagree with the number in the same
    sentence, and every numeral the generator composes itself — the value and the
    band edges it quotes — is a field of that measure. The label, the declared
    action text and the null-value `reason` are copied verbatim, because design
    §8.4(3) forbids the generator rewriting caller- or guideline-supplied prose, so
    any numeral inside them comes from that declaration rather than from here. It
    never reads `m.interpretation`, and it is deterministic (design §8.4(4)).

    `NOT_APPLICABLE` and `NO_BANDS_PUBLISHED` reach this function as the same null
    band triple, so the base, which still holds the declaration, passes
    `not_applicable=True` for the first — and does not call this function at all for
    a not-applicable measure that declares no actions (design §8.1).

    Returns `None` only for a null value with no `reason`, which the `Measure`
    validator then rejects, rather than inventing a reason the calculator never
    gave.
    """
    if m.value is None:
        if reason is None:
            return None
        return f"{m.label}: not available — {reason}."

    rendered_value = f"{_render(m.value)}{_UNIT_SUFFIXES[m.unit]}"
    if m.band_scale is None and not not_applicable:
        return f"{m.label}: {rendered_value}. {_NO_BANDS_SENTENCE}"
    if m.band_scale is not None:
        clauses = [f"{m.label}: {rendered_value} — {m.band}."]
    else:
        clauses = [f"{m.label}: {rendered_value}."]
    crossed = select_actions(m.value, m.actions)
    if crossed:
        # One clause for any number of crossed thresholds, so the three-clause
        # ceiling in Review Focus 4 holds; the declared text is emitted verbatim
        # because design §8.4(3) forbids the generator rewriting guideline prose.
        clauses.append("; ".join(action.action for action in crossed) + ".")
    proximity = _proximity_clause(m)
    if proximity is not None:
        clauses.append(proximity)
    return " ".join(clauses)
