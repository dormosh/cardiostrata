"""Contract tests for MCP server tool functions."""

import pytest

from cardioriskmcp.server import calculate, get_calculator_schema, list_calculators
from cardioriskmcp.core.registry import CalculatorRegistry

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


def test_get_calculator_schema_matches_registry():
    tool_result = get_calculator_schema("cha2ds2_vasc")
    registry_desc = registry.describe_one("cha2ds2_vasc")

    assert tool_result["calculator_id"] == "cha2ds2_vasc"
    assert tool_result["schema"] == registry_desc.schema
    assert tool_result["meta"]["score_unit"] == str(registry_desc.score_unit)


def test_calculate_passes_through_registry_result():
    tool_result = calculate("cha2ds2_vasc", BASE_CHA2DS2_VASC_INPUT)
    registry_result = registry.calculate("cha2ds2_vasc", BASE_CHA2DS2_VASC_INPUT)

    assert tool_result["score"] == registry_result.score
    assert tool_result["score_type"] == registry_result.score_type
