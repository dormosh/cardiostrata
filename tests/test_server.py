"""Contract tests for the MCP server tools (design §11).

`server.py` stays a thin adapter over the registry per ADR-0001, so these tests pin
the payload shape the tools promise rather than any calculation:

- `list_calculators` — id, description, the declared measure keys and one
  `{key, label, unit, horizon}` record per measure. No `score_unit`: the envelope
  has no single score, so the unit is per measure and nowhere else.
- `get_calculator_schema` — `input` and `output` side by side, which is what makes
  "consumers can expect the outputs" literally true.
- `calculate` — the envelope, with `calculator_id` echoed so a batch caller can
  join results to requests.

The tools are called as plain functions; nothing here exercises the MCP transport.
"""

import pytest

from cardioriskmcp.core.envelope import RiskResult
from cardioriskmcp.core.registry import CalculatorRegistry
from cardioriskmcp.server import calculate, get_calculator_schema, list_calculators

registry = CalculatorRegistry()

BASE_CHA2DS2_VASC_INPUT = {
    "congestive_heart_failure": False,
    "hypertension": True,
    "age": 70,
    "diabetes": False,
    "stroke_tia_thromboembolism": False,
    "vascular_disease": False,
    "sex": "male",
}


def test_list_calculators_returns_registry_ids():
    result = list_calculators()
    tool_ids = {entry["id"] for entry in result["calculators"]}
    registry_ids = {d.id for d in registry.describe_all()}
    assert tool_ids == registry_ids


def test_list_calculators_entries_carry_measures_and_no_score_unit():
    """`score_unit` is gone; `unit` appears once per measure and nowhere else."""
    entries = list_calculators()["calculators"]
    for entry in entries:
        assert set(entry) == {
            "id", "description", "measure_keys", "measures", "usage_terms",
        }
        # The rights position travels with the calculator, because the MIT licence on
        # this package says nothing about the instrument underneath it, and a caller
        # chooses a calculator at this moment, not later.
        terms = entry["usage_terms"]["instrument"]
        assert terms["status"] in {
            "licence_required", "ask_first", "attribution_only", "no_terms_found",
        }
        assert terms["holder"] and terms["source_url"].startswith("http")
        # The guideline condition is derived from the module's own declaration, so the
        # two must agree rather than each being asserted loosely.
        declares = registry.declares_guideline(entry["id"])
        assert ("guideline_terms" in entry["usage_terms"]) is declares
        if declares:
            assert entry["usage_terms"]["guideline_terms"]["source_url"].startswith("http")
        else:
            assert entry["id"] in {"framingham_hard_chd", "prevent_cvd_base10y", "qrisk3"}
        assert entry["measure_keys"] == [m["key"] for m in entry["measures"]]
        for measure in entry["measures"]:
            assert set(measure) == {"key", "label", "unit", "horizon"}
            assert measure["unit"] in ("percent", "points", "years", "ratio")


def test_list_calculators_declares_the_measures_the_tool_then_returns():
    """Discovery is a promise the call keeps, not a second list that can drift.

    Checked through the tool functions, at the layer a client sees. The registry
    layer checks all 33 calculators against the harness samples
    (`tests/test_registry.py`); this pins the one calculator whose input is already
    a constant in this file, including the per-measure fields a client reads.
    """
    entry = next(
        e for e in list_calculators()["calculators"] if e["id"] == "cha2ds2_vasc"
    )
    result = calculate("cha2ds2_vasc", BASE_CHA2DS2_VASC_INPUT)

    assert entry["measure_keys"] == ["stroke_risk_points"]
    assert {measure["key"] for measure in result["scores"]} == set(entry["measure_keys"])
    declared = entry["measures"][0]
    emitted = result["scores"][0]
    for field in ("key", "label", "unit", "horizon"):
        assert emitted[field] == declared[field]


def test_get_calculator_schema_returns_input_and_output():
    tool_result = get_calculator_schema("score2")
    registry_desc = registry.describe_one("score2")

    assert tool_result["calculator_id"] == "score2"
    assert set(tool_result) == {"calculator_id", "input", "output", "usage_terms"}
    # `score2` is an ESC-published risk model: the schema a builder would implement is
    # the same schema that carries the licence question.
    assert tool_result["usage_terms"]["instrument"]["status"] == "licence_required"
    assert "guideline_terms" in tool_result["usage_terms"]
    assert tool_result["input"] == registry_desc.input_schema
    assert tool_result["output"]["schema"] == RiskResult.model_json_schema()
    assert tool_result["output"]["measure_keys"] == ["cvd_risk_10y"]
    assert tool_result["output"]["measures"] == [
        m.model_dump() for m in registry_desc.measures
    ]


def test_get_calculator_schema_matches_registry_for_every_calculator():
    for description in registry.describe_all():
        tool_result = get_calculator_schema(description.id)
        assert tool_result["input"] == description.input_schema
        assert tool_result["output"]["measure_keys"] == description.measure_keys


def test_get_calculator_schema_unknown_id_returns_a_structured_error():
    """A discovery miss is a payload with a code, not an exception a client parses."""
    payload = get_calculator_schema("nonexistent")
    assert payload["ok"] is False
    assert payload["error"]["code"] == "unknown_calculator"
    assert payload["error"]["calculator_id"] == "nonexistent"


def test_calculate_returns_the_envelope_with_the_id_echoed():
    tool_result = calculate("cha2ds2_vasc", BASE_CHA2DS2_VASC_INPUT)
    registry_result = registry.calculate("cha2ds2_vasc", BASE_CHA2DS2_VASC_INPUT)

    assert tool_result == registry_result.model_dump()
    assert tool_result["calculator_id"] == "cha2ds2_vasc"
    assert tool_result["headline"] == "stroke_risk_points"
    assert {measure["key"] for measure in tool_result["scores"]} == {"stroke_risk_points"}


def test_calculate_passes_through_the_registry_result():
    """The adapter adds nothing: the tool payload is the envelope dump."""
    tool_result = calculate("score2", {
        "age": 55, "sex": "male", "smoking": False, "sbp": 130,
        "total_cholesterol": 5.0, "hdl_cholesterol": 1.2, "region": "moderate",
    })
    assert set(tool_result) == {
        "calculator_id", "provenance", "guideline", "headline", "scores", "variables",
        "audit", "assumptions", "warnings",
    }
    headline = next(m for m in tool_result["scores"] if m["key"] == tool_result["headline"])
    assert headline["key"] == "cvd_risk_10y"
    assert headline["unit"] == "percent"
    assert headline["horizon"] == "10y"
    assert headline["band"] in headline["band_scale"]
    assert len(headline["band_thresholds"]) == len(headline["band_scale"]) - 1
