"""Action floors must sit on band floors, and a banded measure with no action must say why.

Two failure modes the 2026-10 audit found and this file closes:

- **A band ladder that contradicts the action on the same measure.** `khorana`
  banded `high` at 3 while `Action(at_least=2, …)` — sourced from the
  cardio-oncology guideline's "high-risk ambulatory patients … (Khorana score
  >= 2)" — fired at 2. A patient at 2 was labelled `intermediate` and handed the
  high-risk recommendation in the same response. An action and a band ladder
  disagreeing is not a display problem: the band is what a caller reads the number
  as, and the action is what the guideline says to do about it.
- **A measure that bands and declares nothing.** Usually correct — the guideline
  attaches no action to that threshold, or attaches one the escalation-only ladder
  cannot carry (a ceiling, a prohibition, a floor band). Sometimes it is an
  omission. The only way to tell them apart after the fact is a stated reason, so
  each one is named here and the phrase must appear in the module it explains.

The exception list is audited by its own test: an excuse that the check never
consults fails, so the list cannot quietly become a blanket waiver. (Same
discipline as `MATRIX_ONLY_NODES` in `tests/test_matrix_agrees_with_code.py`.)
"""

from __future__ import annotations

import pathlib

import pytest

from cardioriskmcp.core.declaration import Band, BandLadder, ByInput, MeasureSpec
from cardioriskmcp.core.envelope import Action
from cardioriskmcp.core.registry import CalculatorRegistry
from tests.contract.samples import SAMPLE_INPUTS

ROOT = pathlib.Path(__file__).resolve().parents[1]
CALCULATOR_DIR = ROOT / "cardioriskmcp" / "calculators"

# `(calculator, measure key)` -> the one place where a ladder's action floors may
# sit off the band floors. Each entry states why, in the words the module uses.
BAND_ACTION_EXCUSES: dict[tuple[str, str], str] = {
    (
        "reveal2",
        "pah_mortality_points",
    ): "the 7/9 ladder is the REVEAL publication's own risk categories, while the two "
    "actions are Table 20's referral (REVEAL >7) and listing (REVEAL >10) triggers, "
    "which are transplant criteria rather than this ladder's rungs — recorded in the "
    "comment above the declaration",
}

# `(calculator, measure key)` -> a phrase that must appear in that module, stating
# why a banded measure declares no actions. Checked, not decorative: a reason that
# is not written where the declaration is does not exist for the next reader.
NO_ACTION_REASONS: dict[tuple[str, str], str] = {
    ("dapt", "dapt_points"): "attaches no action to a score threshold",
    ("euroscore_ii", "in_hospital_mortality_pct"): "declares no action ladder",
    ("geneva", "pe_points_other_scale"): "No actions: this measure reports what the OTHER",
    ("grace2", "death_risk_in_hospital"): "cannot hang off any measure as an",
    ("grace2", "death_risk_6m"): "cannot hang off any measure as an",
    ("has_bled", "major_bleeding_points"): "actions` stays null: the 2024 recommendation",
    ("lqts_diagnostic_score", "lqts_diagnostic_points"): "diagnostic criterion",
    ("pah_risk_3strata", "estimated_1y_mortality_pct"): "publish an observed range",
    ("pesi", "pesi_points"): "actions` stays null: the one action",
    ("spesi", "spesi_points"): "actions` stays null: the",
    (
        "reveal2_lite",
        "pah_mortality_points",
    ): "actions` stays null for a sharper reason",
    ("score2_diabetes", "cvd_risk_10y"): "no action is conditional on",
}


@pytest.fixture
def registry() -> dict:
    return CalculatorRegistry()._instances


def _mismatches_for(spec) -> list[str]:
    """`"<bucket> action <floor> not in <band floors>"` for one measure's declaration."""
    notes = []
    for bucket, ladder, actions in _ladders_of(spec):
        floors = {band.at_least for band in ladder.bands if band.at_least is not None}
        for action in actions or []:
            if action.at_least not in floors:
                notes.append(
                    f"{spec.key}{f'[{bucket}]' if bucket else ''}: action at "
                    f"{action.at_least} is not a band floor of {sorted(floors)}"
                )
    return notes


def _ladders_of(spec) -> list[tuple[str, BandLadder, list | None]]:
    """`(bucket label, band ladder, declared actions)` for one measure."""
    bands = spec.bands
    if isinstance(bands, ByInput):
        return [
            (bucket, record.band, record.actions)
            for bucket, record in bands.ladders.items()
            if isinstance(record.band, BandLadder)
        ]
    if isinstance(bands, BandLadder):
        return [("", bands, spec.actions)]
    return []


def test_every_action_floor_is_a_band_floor(registry):
    """An action fires where the ladder has a rung.

    Not a rule the guideline imposes — most thresholds coincide because a
    recommendation table's action rows are written against the same categories the
    table defines. Where they do not coincide, the mismatch is the bug the
    `khorana` case showed: the caller is told one thing by the band and another by
    the action.
    """
    offenders = [
        f"{calc_id}.{note}"
        for calc_id, calculator in registry.items()
        for spec in calculator.measures
        for note in _mismatches_for(spec)
    ]
    excused = set(BAND_ACTION_EXCUSES)
    unexcused = [
        note
        for note in offenders
        if not any(note.startswith(f"{cid}.{key}") for cid, key in excused)
    ]
    assert not unexcused, "action ladders off their band ladders: " + "; ".join(unexcused)


def test_every_excuse_is_still_needed(registry):
    """An excuse that no longer covers a real mismatch has to be deleted."""
    offenders = {
        (calc_id, spec.key)
        for calc_id, calculator in registry.items()
        for spec in calculator.measures
        if _mismatches_for(spec)
    }
    excused = set(BAND_ACTION_EXCUSES)
    assert offenders == excused, (
        f"excused but clean: {sorted(excused - offenders)}; "
        f"fired but unexcused: {sorted(offenders - excused)}"
    )


def test_the_mismatch_check_fires_on_the_khorana_shape(registry):
    """A checker that cannot match anything reports success (METHOD.md, negatives).

    The defect this file exists to catch: a `high` rung at 3 with an action at 2,
    which is exactly what `khorana` shipped after its own audit rejected it. The
    second assertion is the control: the same check reads the repaired module and
    finds nothing, so the first assertion is not an artefact of the fixture.
    """
    spec = MeasureSpec(
        key="vte_risk_points",
        label="VTE risk points",
        unit="points",
        direction="higher_is_worse",
        horizon="not_time_indexed",
        precision=0,
        bands=BandLadder(
            bands=[
                Band(slug="low", at_least=None),
                Band(slug="intermediate", at_least=1),
                Band(slug="high", at_least=3),
            ]
        ),
        actions=[
            Action(
                at_least=2,
                action="consider thromboprophylaxis",
                source="chk_072_07_856b54d0",
            )
        ],
    )
    notes = _mismatches_for(spec)
    assert len(notes) == 1 and "action at 2" in notes[0]
    assert _mismatches_for(registry["khorana"].measures[0]) == []


def test_every_banded_measure_without_actions_states_why(registry):
    """Either the guideline attaches no action here, or the module says so.

    A calculator with no ESC anchor is handled by the standing `no_esc_anchor`
    warning instead of a phrase: there is no guideline to attach an action to, and
    the result says that on every call.
    """
    missing = []
    for calc_id, calculator in registry.items():
        if calculator.guideline.episode is None:
            continue
        source = (CALCULATOR_DIR / f"{calc_id}.py").read_text()
        for spec in calculator.measures:
            for bucket, _ladder, actions in _ladders_of(spec):
                if actions:
                    continue
                reason = NO_ACTION_REASONS.get((calc_id, spec.key))
                if reason is None:
                    missing.append(
                        f"{calc_id}.{spec.key}"
                        f"{f'[{bucket}]' if bucket else ''} bands with no action and no reason"
                    )
                elif reason not in source:
                    missing.append(
                        f"{calc_id}.{spec.key}: recorded reason {reason!r} does not "
                        "appear in the module"
                    )
    assert not missing, "; ".join(missing)


def test_no_recorded_reason_is_redundant(registry):
    """Every entry in `NO_ACTION_REASONS` explains a measure that is still unbanded."""
    unbanded = set()
    for calc_id, calculator in registry.items():
        for spec in calculator.measures:
            for bucket, _ladder, actions in _ladders_of(spec):
                if not actions:
                    unbanded.add((calc_id, spec.key))
    recorded = set(NO_ACTION_REASONS)
    assert recorded <= unbanded, f"reasons recorded for measures that now declare actions: {sorted(recorded - unbanded)}"


def test_a_calculator_without_an_esc_anchor_carries_its_reason_in_the_result(registry):
    """The three anchorless calculators band on external schemes and say so."""
    for calc_id in ("framingham_hard_chd", "qrisk3", "prevent_cvd_base10y"):
        result = registry[calc_id].calculate(SAMPLE_INPUTS[calc_id][0])
        codes = {warning.code for warning in result.warnings}
        assert "no_esc_anchor" in codes, f"{calc_id} bands without an ESC anchor and does not say so"
