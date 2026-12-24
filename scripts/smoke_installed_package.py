#!/usr/bin/env python3
"""Smoke test for an installed copy of the package, run outside the repository.

A wheel that only works inside a clone is a release defect: the citations, the
generated index and every calculator must come out of the package itself. CI runs
this from `/tmp` against the built wheel in a clean virtualenv.

    python scripts/smoke_installed_package.py

Checks the three things a caller touches first: a banded score with graded actions,
the guideline edition a result rests on, and that no machine node id leaks into a
payload.
"""
from __future__ import annotations

import sys

from cardioriskmcp.core.registry import CalculatorRegistry

CHARGE = {
    "age": 67,
    "sex": "female",
    "congestive_heart_failure": False,
    "hypertension": True,
    "diabetes": True,
    "stroke_tia_thromboembolism": False,
    "vascular_disease": False,
}


def main() -> int:
    registry = CalculatorRegistry()
    failures = []
    if len(registry.describe_all()) != 33:
        failures.append(f"expected 33 calculators, found {len(registry.describe_all())}")
    result = registry.calculate("cha2ds2_vasc", CHARGE)
    payload = str(result.model_dump())
    if result.scores[0].band != "high":
        failures.append(f"expected band high, got {result.scores[0].band}")
    if result.guideline.edition != "2020":
        failures.append(f"expected edition 2020, got {result.guideline.edition}")
    if not result.provenance.contract_version:
        failures.append("provenance.contract_version is empty")
    # `guideline.episode` is deliberately the machine code (it is how a reader gets
    # from a result to the article, and `PROVENANCE.md` explains the grammar); a node
    # id is not, because a guideline publishes "Recommendation Table 26", never
    # `tbl_ehad194-ILT26`.
    for leak in ("tbl_", "fig_", "chk_", "sec_"):
        if leak in payload:
            failures.append(f"payload carries a node id: {leak}")
    if failures:
        print("SMOKE FAILED:", file=sys.stderr)
        for failure in failures:
            print(f"  - {failure}", file=sys.stderr)
        return 1
    print(
        "installed package OK:",
        f"{result.scores[0].value} points, band {result.scores[0].band}, "
        f"edition {result.guideline.edition}, {result.provenance.model_dump()}",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
