"""Contract tests for MCP server tool functions."""

import pytest

from cardioriskmcp.server import calculate, get_calculator_schema, list_calculators


BASE_CHA2DS2_VASC_INPUT = {
    "congestive_heart_failure": False,
    "hypertension": True,
    "age": 70,
    "diabetes": False,
    "stroke_tia_thromboembolism": False,
    "vascular_disease": False,
    "sex": "male",
}


def test_list_calculators_includes_smart_and_has_bled():
    result = list_calculators()
    ids = {entry["id"] for entry in result["calculators"]}

    assert "smart" in ids
    assert "has_bled" in ids
    assert len(ids) >= 12


def test_get_calculator_schema_returns_meta_and_properties():
    result = get_calculator_schema("cha2ds2_vasc")

    assert result["calculator_id"] == "cha2ds2_vasc"
    assert result["meta"]["score_unit"] == "points"
    assert "properties" in result["schema"]
    assert "age" in result["schema"]["properties"]


def test_get_calculator_schema_unknown_id_raises_value_error():
    with pytest.raises(ValueError) as exc_info:
        get_calculator_schema("does_not_exist")

    message = str(exc_info.value)
    assert "does_not_exist" in message
    assert "Available calculators" in message


def test_calculate_success_returns_typed_result():
    result = calculate("cha2ds2_vasc", BASE_CHA2DS2_VASC_INPUT)

    assert result["score"] >= 0
    assert result["score_type"] == "points"


def test_calculate_validation_error_is_wrapped_with_calculator_context():
    invalid = dict(BASE_CHA2DS2_VASC_INPUT)
    invalid.pop("age")

    with pytest.raises(ValueError) as exc_info:
        calculate("cha2ds2_vasc", invalid)

    message = str(exc_info.value)
    assert "Input validation error" in message
    assert "cha2ds2_vasc" in message
