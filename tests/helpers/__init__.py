"""Test-only helpers (plan: File Structure).

The package exists so the suite imports these as `tests.helpers.envelope`, the same
way `tests/test_contract_envelope.py` imports `tests.contract.migration`, instead of
depending on pytest putting `tests/` on `sys.path`.
"""
