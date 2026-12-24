"""Shared envelope assertions for the calculator test suite (design §17.1).

These are the accessors the migration tasks rewrite the corpus onto: 249 `score`
assertions become `assert_value`, 247 `risk_level` assertions become `assert_band`.
Two rules shape every helper here.

- **Lookup by key, never by position.** `scores[]` order carries no meaning in this
  contract (design §5.1), so a positional helper would break when a calculator
  reorders its declarations rather than when its behaviour changes.
- **A band assertion pins the ladder that produced the band.** The old
  `result.risk_level == "high"` check could not tell a correct `score2` result from
  one that resolved the wrong `ByInput` bucket, because the same slug comes from two
  different threshold sets (design §6.4). `assert_band` takes both.

A failure names the calculator, the measure key, what was expected, and what the
result actually holds — including the alternatives where a key, band, action or
warning is missing. The helpers raise `AssertionError` explicitly rather than with
an `assert` statement, so the message survives a run with optimizations enabled and
stays the same shape whether or not pytest rewrites the module.

The `assert_*` helpers that pin a scalar return nothing; the two that pin the
presence of a structured record return it (`assert_action` returns the `Action`,
`assert_warning` returns every `Warning` carrying the code) so a test can pin the
prose fields the signature does not name.
"""

from cardioriskmcp.core.citations import render_citation
from cardioriskmcp.core.envelope import Action, Measure, RiskResult, Warning


def cites(node_id: str) -> str:
    """The name a caller is shown for a node id the calculator declares.

    A calculator cites `fig_ehad194-f16` because the audit chain resolves ids; the
    payload renders the name the guideline prints, "Figure 16 (Flow chart for
    implantation of an implantable cardioverter defibrillator …) of the 2023 ESC
    Guidelines for the management of cardiomyopathies". Tests keep naming the node
    by id — one spelling, no maintenance of long strings — and this helper applies
    the same render the base does.
    """
    return render_citation(node_id)


def get_measure(result: RiskResult, key: str) -> Measure:
    """The measure named `key`, or a failure listing the keys the result has."""
    for measure in result.scores:
        if measure.key == key:
            return measure
    raise AssertionError(
        f"'{result.calculator_id}' has no measure '{key}'. "
        f"scores[] keys: {', '.join(m.key for m in result.scores)}"
    )


def _where(result: RiskResult, key: str) -> str:
    """Where a failed assertion is: which calculator's which measure."""
    return f"{result.calculator_id} scores['{key}']"


def assert_value(result: RiskResult, key: str, expected: float | None) -> None:
    """Pin `scores[key].value` to `expected`, exactly as the base rounded it.

    Expected numbers carry over verbatim from the pre-envelope assertions because
    the arithmetic does not change (design §17.1), so a mismatch here is a
    migration bug rather than a test to update. `None` is a legal expectation for a
    measure that can legitimately produce no value (design §5.4).
    """
    measure = get_measure(result, key)
    if measure.value != expected:
        raise AssertionError(
            f"{_where(result, key)}.value is {measure.value!r}, expected {expected!r}"
        )


def assert_band(result: RiskResult, key: str, band: str, thresholds: list[float]) -> None:
    """Pin the band *and* the cut-points that produced it (design §17.1).

    `thresholds` is the whole `band_thresholds` array, so a context-keyed ladder
    (design §6.4) is pinned rung by rung: `score2` at 49 and `score2` at 50 can both
    report `high`, and only the thresholds say which ladder resolved.
    """
    measure = get_measure(result, key)
    if measure.band is None:
        raise AssertionError(
            f"{_where(result, key)} carries no band triple — band, band_scale and "
            f"band_thresholds are all null — so it cannot be '{band}'. Use "
            "assert_no_band for a measure whose guideline publishes no categories "
            "or where banding does not apply."
        )
    if measure.band != band or measure.band_thresholds != thresholds:
        raise AssertionError(
            f"{_where(result, key)} is band '{measure.band}' with band_thresholds "
            f"{measure.band_thresholds}, expected band '{band}' with band_thresholds "
            f"{thresholds} (band_scale {measure.band_scale})"
        )


def assert_no_band(result: RiskResult, key: str) -> None:
    """Pin the null band triple: `NoBandsPublished` or `NOT_APPLICABLE` (design §6.1).

    All three fields are null together or none is — the `Measure` validator enforces
    that — so checking `band` is enough to catch a banded measure landing here; the
    other two are reported anyway because the failure message should show the ladder
    that should not have resolved.
    """
    measure = get_measure(result, key)
    if measure.band is None and measure.band_scale is None and measure.band_thresholds is None:
        return
    raise AssertionError(
        f"{_where(result, key)} is banded: band '{measure.band}', band_scale "
        f"{measure.band_scale}, band_thresholds {measure.band_thresholds}; expected "
        "all three null."
    )


def assert_action(result: RiskResult, key: str, at_least: float, source: str) -> Action:
    """Pin one action by its threshold and its guideline source; return it.

    Actions hang off their own `at_least` ladder rather than off the band ladder
    (design §7), so a band assertion never implies this one. The returned `Action`
    lets the caller pin `action` — the clinical text — without a fourth parameter.
    """
    measure = get_measure(result, key)
    if measure.actions is None:
        raise AssertionError(
            f"{_where(result, key)} declares no actions at all (actions is null), "
            f"expected one at at_least={at_least} sourced to '{source}'."
        )
    expected_source = cites(source)
    for action in measure.actions:
        if action.at_least == at_least and action.source == expected_source:
            return action
    crossed = (
        ", ".join(f"at_least={a.at_least} source='{a.source}'" for a in measure.actions)
        or "none crossed by this value"
    )
    raise AssertionError(
        f"{_where(result, key)} has no action at at_least={at_least} sourced to "
        f"'{source}'; actions lists only the thresholds this value crossed. "
        f"actions on this measure: {crossed}"
    )


def assert_warning(result: RiskResult, code: str) -> list[Warning]:
    """Pin that this response emitted `code`; return every warning carrying it.

    Several warnings can share one code — the base emits one
    `no_published_risk_categories` per distinct reason (design §6.6) — so the return
    value is the list, which is how a test pins the message prose. That the code is
    in the registered vocabulary is the contract suite's job (design §17.2(11)), not
    this helper's.
    """
    matches = [warning for warning in result.warnings if warning.code == code]
    if not matches:
        emitted = ", ".join(warning.code for warning in result.warnings) or "none"
        raise AssertionError(
            f"{result.calculator_id} emitted no warning with code '{code}'. "
            f"codes emitted: {emitted}"
        )
    return matches


def assert_headline(result: RiskResult, key: str) -> None:
    """Pin which measure this call points at (design §5.1).

    A selector moves this pointer and nothing else (design §5.2), so a calculator
    with several horizons or outcomes asserts one headline per selector value.
    """
    if result.headline != key:
        raise AssertionError(
            f"{result.calculator_id} headline is '{result.headline}', expected "
            f"'{key}'. scores[] keys: {', '.join(m.key for m in result.scores)}"
        )
