"""Pytest configuration to make cardioriskmcp importable without pip install."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# MIGRATION-ONLY: path-load every migrated calculator before pytest imports a test
# module. Task 30 Step 1 deletes this call along with the loader in
# `tests/contract/migration.py`, once registry discovery replaces both.
#
# Why it belongs here and not in the contract harness: pytest collects test modules
# alphabetically, and a test module that imports its own calculator
# (`from cardioriskmcp.calculators.cha2ds2_va import ...`) would otherwise execute
# `calculators/__init__.py`, which re-exports all 33 calculators and dies on the
# first unmigrated one, whose import still names the deleted `CalculatorResult`.
# Registering the submodule in `sys.modules` ahead of time is what makes that import
# short-circuit the package `__init__`.
#
# The failure mode without this call: any migrated calculator whose test file sorts
# before `tests/test_contract_envelope.py` — today `test_cha2ds2_va.py` and
# `test_cha2ds2_vasc.py` — stays a collection error even after its module is
# migrated. That does not only leave two red files; it silently breaks the plan's
# central migration gate, "the collection-error count drops by exactly one per
# migration", by reporting a number that no longer tracks the work.
# `tests/test_contract_envelope.py::test_conftest_preloads_every_migrated_id` pins it.
from tests.contract.migration import preload_migrated  # noqa: E402

preload_migrated()
