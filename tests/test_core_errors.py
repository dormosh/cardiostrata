"""The published failure and provenance contract (release 0.3.0).

Two things a caller outside Python needs and the envelope did not carry before:

- **A failure it can branch on.** `calculate` used to raise a bare `ValueError` whose
  wording was the only signal, and the wording distinguished "your input" from "our
  bug" only if you read it. `core/errors.py` makes that a type and a `code`, and
  `server.py` turns it into a payload so an MCP client sees the same thing.
- **A stamp saying what produced the payload.** `provenance` carries the envelope
  contract version, the package version, and the digest of the guideline snapshot the
  citations resolved against, so a stored result can be re-read years later.
"""
from __future__ import annotations

import pytest

from cardioriskmcp.core.base import PROVENANCE
from cardioriskmcp.core.citations import CORPUS_STAMP
from cardioriskmcp.core.envelope import CONTRACT_VERSION, RiskResult
from cardioriskmcp.core.errors import (
    CalculatorDefectError,
    InvalidInputError,
    UnknownCalculatorError,
)
from cardioriskmcp.core.registry import CalculatorRegistry
from cardioriskmcp.core.warning_codes import WARNING_CODES

VALID_CHA2DS2 = {
    "age": 67,
    "sex": "female",
    "congestive_heart_failure": False,
    "hypertension": True,
    "diabetes": True,
    "stroke_tia_thromboembolism": False,
    "vascular_disease": False,
}

ERROR_CODES = {
    "unknown_calculator",
    "invalid_input",
    "calculator_defect",
    "internal_error",
}


@pytest.fixture(scope="module")
def registry() -> CalculatorRegistry:
    return CalculatorRegistry()


class TestFailureContract:
    def test_an_unknown_id_reports_a_code_and_a_bounded_sample(self, registry):
        with pytest.raises(UnknownCalculatorError) as caught:
            registry.calculate("does_not_exist", {})
        payload = caught.value.as_payload()
        assert payload["ok"] is False
        assert payload["error"]["code"] == "unknown_calculator"
        assert payload["error"]["known_count"] == len(registry.describe_all())
        assert len(payload["error"]["known_sample"]) < payload["error"]["known_count"]
        # The old message embedded all 33 ids; a mistake should not be a dump.
        assert "cha2ds2_va, cha2ds2_vasc, dapt, duke_treadmill, euroscore_ii" not in str(
            caught.value
        )

    def test_a_bad_input_names_the_fields_not_the_whole_model(self, registry):
        with pytest.raises(InvalidInputError) as caught:
            registry.calculate("cha2ds2_vasc", {"age": 67})
        error = caught.value.as_payload()["error"]
        assert error["code"] == "invalid_input"
        named = {entry["field"] for entry in error["errors"]}
        assert named == {
            "sex",
            "congestive_heart_failure",
            "hypertension",
            "diabetes",
            "stroke_tia_thromboembolism",
            "vascular_disease",
        }
        assert all(entry["type"] for entry in error["errors"])

    def test_an_out_of_range_value_is_reported_as_a_field_error(self, registry):
        with pytest.raises(InvalidInputError) as caught:
            registry.calculate("cha2ds2_vasc", {**VALID_CHA2DS2, "age": 200})
        entries = caught.value.as_payload()["error"]["errors"]
        assert [entry["field"] for entry in entries] == ["age"]

    def test_an_unknown_key_is_refused_and_named(self, registry):
        """A mistyped clinical field must fail loudly, not compute a partial score."""
        with pytest.raises(InvalidInputError) as caught:
            registry.calculate("cha2ds2_vasc", {**VALID_CHA2DS2, "systolic_bp": 130})
        entries = caught.value.as_payload()["error"]["errors"]
        assert entries[0]["field"] == "systolic_bp"
        assert entries[0]["type"] == "extra_forbidden"

    def test_a_broken_calculator_is_our_fault_not_the_callers(self, registry):
        """The two failure kinds stay distinguishable as types."""
        calculator = registry._instances["cha2ds2_vasc"]
        original = calculator._assemble

        def broken(*args, **kwargs):
            raise CalculatorDefectError("cha2ds2_vasc", RuntimeError("assembler lied"))

        calculator._assemble = broken
        try:
            with pytest.raises(CalculatorDefectError) as caught:
                registry.calculate("cha2ds2_vasc", VALID_CHA2DS2)
        finally:
            calculator._assemble = original
        assert caught.value.as_payload()["error"]["code"] == "calculator_defect"

    def test_every_error_code_is_documented_in_one_place(self):
        """A code a caller cannot look up is a code nobody can branch on."""
        from cardioriskmcp.core import errors

        declared = {
            value.code
            for value in vars(errors).values()
            if isinstance(value, type) and hasattr(value, "code")
        } - {"calculator_error"}
        assert declared == ERROR_CODES

    def test_the_tool_layer_returns_the_payload_rather_than_raising(self):
        from cardioriskmcp.server import calculate as calculate_tool

        payload = calculate_tool("does_not_exist", {})
        assert payload["ok"] is False
        assert payload["error"]["code"] == "unknown_calculator"
        assert "error" not in calculate_tool("cha2ds2_vasc", VALID_CHA2DS2)


class TestProvenanceContract:
    def test_every_result_carries_the_stamp(self, registry):
        result = registry.calculate("cha2ds2_vasc", VALID_CHA2DS2)
        provenance = result.provenance
        assert provenance.contract_version == CONTRACT_VERSION
        assert provenance.corpus_stamp == CORPUS_STAMP
        from cardioriskmcp import __version__

        assert provenance.package_version == __version__

    def test_the_envelope_requires_it(self):
        """A result without provenance is not a result: no default, no silent None."""
        from pydantic import ValidationError

        from tests.test_core_envelope import make_measure, _variable

        with pytest.raises(ValidationError) as caught:
            RiskResult(
                calculator_id="x",
                guideline=None,
                headline="cvd_risk_10y",
                scores=[make_measure()],
                variables=[_variable()],
            )
        assert any(
            item["loc"] == ("provenance",) and item["type"] == "missing"
            for item in caught.value.errors()
        )

    def test_the_corpus_stamp_names_the_index_the_payloads_resolve_against(self):
        """The stamp is derived from the shipped index, not written beside it.

        The corpus snapshot and the digest tool lived under `docs/` and `scripts/` and
        are no longer in this repository, so the stamp's only local referent is
        `citation_index.SNAPSHOT` — the same table `render_citation` resolves every
        citation through. Deriving the assertion from that table catches the real
        defect: an index regenerated (or hand-edited) while the stamp in the payload
        keeps naming the old text, which would make a stored result say something about
        a corpus nobody can check. The reader-facing reference names the value too, so a
        stamp in an old payload can be followed back to the index it points at.
        """
        import pathlib

        from cardioriskmcp.core.citation_index import SNAPSHOT

        assert CORPUS_STAMP == f"esc-index/{SNAPSHOT['corpus_canonical_sha256'][:10]}"
        root = pathlib.Path(__file__).resolve().parents[1]
        assert CORPUS_STAMP in (root / "API.md").read_text()
        assert SNAPSHOT["episodes"] >= 20 and SNAPSHOT["cited_nodes"] >= 80

    def test_the_contract_version_is_a_release_decision_not_a_timestamp(self):
        """It has to be stable across runs, or a consumer cannot pin anything."""
        assert PROVENANCE.contract_version == CONTRACT_VERSION
        assert CONTRACT_VERSION.count(".") == 2


class TestWarningCodesAreStable:
    def test_error_codes_and_warning_codes_do_not_collide(self):
        """`warnings[].code` and `error.code` are separate vocabularies; a shared name
        would let a caller confuse a disclosure on a good result for a failure."""
        assert not (ERROR_CODES & set(WARNING_CODES))
