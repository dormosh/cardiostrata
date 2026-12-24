"""Calculator registry system."""

import importlib
import inspect
import pkgutil
from functools import lru_cache
from types import ModuleType
from typing import Any, Dict, List, Type
from pydantic import ValidationError
from .base import BaseCalculator, CalculatorDescription, MeasureSummary
from .envelope import ResultContractError, RiskResult
from .errors import (
    CalculatorDefectError,
    InternalCalculatorError,
    InvalidInputError,
    UnknownCalculatorError,
)

def discover_calculator_modules(package_name: str = "cardioriskmcp.calculators") -> List[ModuleType]:
    """Import and return all calculator modules in deterministic order."""
    package = importlib.import_module(package_name)
    module_names = sorted(
        name
        for _, name, is_pkg in pkgutil.iter_modules(package.__path__)
        if not is_pkg and not name.startswith("_")
    )
    modules: List[ModuleType] = []
    for module_name in module_names:
        full_name = f"{package_name}.{module_name}"
        modules.append(importlib.import_module(full_name))
    return modules


def _discover_calculator_classes(package_name: str = "cardioriskmcp.calculators") -> List[Type[BaseCalculator]]:
    """Discover concrete BaseCalculator subclasses from calculator modules."""
    discovered: List[Type[BaseCalculator]] = []
    for module in discover_calculator_modules(package_name):
        for _, cls in inspect.getmembers(module, inspect.isclass):
            if cls.__module__ != module.__name__:
                continue
            if cls is BaseCalculator:
                continue
            if not issubclass(cls, BaseCalculator):
                continue
            if inspect.isabstract(cls):
                continue
            discovered.append(cls)
    return discovered


@lru_cache(maxsize=1)
def _output_schema() -> Dict[str, Any]:
    """The `RiskResult` JSON schema, generated once per process.

    The output contract is one shared type, so the schema is a property of the
    contract rather than of a calculator; what varies per calculator is which
    measures it declares. Pydantic copies a `dict` field when it validates, so
    handing the cached object to 33 descriptions cannot leak a mutation between them.
    """
    return RiskResult.model_json_schema()


def _describe(calc: BaseCalculator) -> CalculatorDescription:
    """Generate one calculator's discovery record from its declarations (design §11).

    Both schemas are generated, never hand-written. The measure list comes from the
    static `measures` tuple rather than `measures_for`, because discovery happens
    before any input exists; for the three calculators that key measure names on a
    selected horizon (`life_hf`, `life_preserved`, `smart2_hf`) the listed `<years>`
    keys are the default horizon's, and their descriptions name the selector.
    """
    measures = [
        MeasureSummary(key=spec.key, label=spec.label, unit=spec.unit, horizon=spec.horizon)
        for spec in calc.measures
    ]
    return CalculatorDescription(
        id=calc.name,
        description=calc.description,
        measures=measures,
        measure_keys=[measure.key for measure in measures],
        input_schema=calc.get_input_schema(),
        output_schema=_output_schema(),
    )


class CalculatorRegistry:
    """Manages calculator instances and discovery."""

    def __init__(self, auto_discover: bool = True, package_name: str = "cardioriskmcp.calculators"):
        self._instances: Dict[str, BaseCalculator] = {}
        self._package_name = package_name
        if auto_discover:
            self._load_discovered_calculators()
        else:
            self._load_calculators([])

    def _load_discovered_calculators(self):
        """Discover and instantiate all calculator classes."""
        classes = _discover_calculator_classes(self._package_name)
        self._load_calculators(classes)

    def _load_calculators(self, calculator_classes: List[Type[BaseCalculator]]):
        """Instantiate discovered calculator classes and validate unique IDs."""
        self._instances = {}
        for calc_class in sorted(calculator_classes, key=lambda cls: (cls.__module__, cls.__name__)):
            calculator = calc_class()
            calc_id = calculator.name
            existing = self._instances.get(calc_id)
            if existing is not None:
                raise ValueError(
                    f"Duplicate calculator id '{calc_id}' for "
                    f"{existing.__class__.__module__}.{existing.__class__.__name__} and "
                    f"{calc_class.__module__}.{calc_class.__name__}."
                )
            self._instances[calc_id] = calculator

    def describe_all(self) -> List[CalculatorDescription]:
        """Return a sorted list of calculator descriptions."""
        return [
            _describe(calc)
            for calc in sorted(self._instances.values(), key=lambda c: c.name)
        ]

    def describe_one(self, calc_id: str) -> CalculatorDescription:
        """Return the description for a single calculator by ID.

        The description carries both schemas: the input schema from the calculator's
        input model and the output schema of the shared `RiskResult` envelope, plus
        the measure keys and the per-measure label/unit/horizon it declares (§11).

        Raises:
            UnknownCalculatorError: if the calculator ID is not found.
        """
        if calc_id not in self._instances:
            raise UnknownCalculatorError(calc_id, list(self._instances))
        return _describe(self._instances[calc_id])

    def calculate(self, calc_id: str, parameters: Dict[str, Any]) -> RiskResult:
        """Calculate a score for a registered calculator.

        The branch is on exception type rather than on anything read off the error
        object: a `ValidationError` can only come from the input validation in
        `BaseCalculator.calculate`, because every failure of the assembly phase is a
        `ResultContractError`. Each branch raises its own class from `core/errors.py`,
        so "the caller's input" and "this package is broken" are visible as types and
        as error codes, not only as wording — under the old single-`ValidationError`
        branch the two were indistinguishable, and the label could lie.

        Raises:
            UnknownCalculatorError: the id is not registered.
            InvalidInputError: the parameters failed the calculator's input model
                (missing, mistyped, out of range, or an unknown key).
            CalculatorDefectError: a calculator broke the envelope contract — a bug
                in this package, never the caller's fault.
            InternalCalculatorError: anything else.
            All four are `ValueError`s, so a caller that only ever caught
            `ValueError` keeps working; the class and `.as_payload()` are what make
            the difference machine-readable (see `core/errors.py`).
        """
        if calc_id not in self._instances:
            raise UnknownCalculatorError(calc_id, list(self._instances))
        calc = self._instances[calc_id]
        try:
            return calc.calculate(parameters)
        except ValidationError as e:
            raise InvalidInputError(calc_id, e) from e
        except ResultContractError as e:
            # Already a contract failure raised by the assembly phase (or wrapped by
            # a previous pass through here); report it as a defect, not an input bug.
            raise CalculatorDefectError(calc_id, e) from e
        except Exception as e:
            raise InternalCalculatorError(calc_id, e) from e

    def declares_guideline(self, calc_id: str) -> bool:
        """Whether a calculator declares an ESC guideline episode.

        The ESC copyright condition follows from this declaration rather than from a
        table someone has to keep in sync, so the discovery surface can state it
        without a second list drifting (see `core/usage_terms.py`).
        """
        instance = self._instances.get(calc_id)
        return bool(instance is not None and instance.guideline.episode)

    def has_calculator(self, calc_id: str) -> bool:
        """Checks if a calculator is registered."""
        return calc_id in self._instances