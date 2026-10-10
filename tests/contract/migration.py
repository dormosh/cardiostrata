"""The migration guard (plan: Global Constraints).

`MIGRATED_IDS` is the list of calculator ids whose module has been rewritten to the
envelope contract. `tests/test_contract_envelope.py` parametrizes the design §17.2
invariants over it, so the contract suite covers exactly the calculators that can
pass it while the rest of the suite is red. Each migration task appends its id
here and its sample inputs below; Task 30 deletes this file and re-parametrizes the
contract suite over the full registry.

`SAMPLE_INPUTS` is the harness's only source of calls. The rules are:

- the first sample for a calculator must be an input its existing golden tests
  already pin, so the contract suite exercises values already under test rather
  than new ones;
- a calculator able to produce a null measure value (`score2_hf`, `life_hf`,
  `life_preserved`) must contribute a second sample that triggers it, so the null
  path is covered by the contract suite and not only by that calculator's own file.

Every invariant runs over every sample.
"""

from typing import Any

MIGRATED_IDS: list[str] = []

SAMPLE_INPUTS: dict[str, list[dict[str, Any]]] = {}
