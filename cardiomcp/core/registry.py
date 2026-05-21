"""Calculator registry system."""

from typing import Dict, Type, List, Optional, Any
from .base import BaseCalculator


# Global calculator registry mapping ID to Class
_calculator_registry: Dict[str, Type[BaseCalculator]] = {}


def register_calculator(calc_id: str):
    """Decorator to register a calculator class.

    Args:
        calc_id: Unique identifier for the calculator.
    """
    def decorator(cls: Type[BaseCalculator]):
        _calculator_registry[calc_id] = cls
        return cls
    return decorator


class CalculatorRegistry:
    """Manages calculator instances and discovery."""

    def __init__(self):
        self._instances: Dict[str, BaseCalculator] = {}
        self._load_calculators()

    def _load_calculators(self):
        """Instantiates all registered calculator classes."""
        for calc_id, calc_class in _calculator_registry.items():
            self._instances[calc_id] = calc_class()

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