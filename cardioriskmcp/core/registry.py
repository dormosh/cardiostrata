"""Calculator registry system."""

import importlib
import inspect
import pkgutil
from types import ModuleType
from typing import Dict, List, Type
from .base import BaseCalculator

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

    def get_calculator(self, calc_id: str) -> BaseCalculator:
        """Retrieve a calculator instance by its ID.

        Args:
            calc_id: The unique identifier of the calculator.

        Returns:
            The calculator instance.

        Raises:
            ValueError: If the calculator ID is not found.
        """
        if calc_id not in self._instances:
            raise ValueError(f"Calculator '{calc_id}' not found.")
        return self._instances[calc_id]

    def list_calculators(self) -> List[BaseCalculator]:
        """Returns all registered calculator instances."""
        return list(self._instances.values())

    def has_calculator(self, calc_id: str) -> bool:
        """Checks if a calculator is registered."""
        return calc_id in self._instances