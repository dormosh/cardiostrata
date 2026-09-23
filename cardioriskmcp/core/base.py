"""Abstract base class for cardiovascular risk calculators."""

from abc import ABC, abstractmethod
from typing import Any, Dict, Generic, Literal, Optional, TypeVar

from pydantic import BaseModel, ConfigDict

ScoreType = Literal["points", "percentage"]


def normalize_sex(v: Any) -> str:
    """Normalize sex field: case-insensitive, accepts 'm'/'f' short forms."""
    if isinstance(v, str):
        lower = v.strip().lower()
        if lower in ("m", "male"):
            return "male"
        if lower in ("f", "female"):
            return "female"
    raise ValueError("Invalid sex value. Must be 'male' or 'female' (or 'm'/'f')")


class CalculatorInput(BaseModel):
    """Base model for calculator input data."""
    model_config = ConfigDict(str_strip_whitespace=True)


I = TypeVar("I", bound=CalculatorInput)


class CalculatorResult(BaseModel):
    """Base model for calculator result data."""
    model_config = ConfigDict(frozen=True)

    """The calculated risk score. Interpretation depends on the specific calculator."""
    score: float
    """Type of score: 'points' for point-based scores (e.g., CHA2DS2-VASc), 'percentage' for risk percentages."""
    score_type: ScoreType
    """Optional risk level/category (e.g., 'low', 'moderate', 'high') if the calculator defines such categories."""
    risk_level: Optional[str] = None


class CalculatorDescription(BaseModel):
    """Metadata about a registered calculator."""
    model_config = ConfigDict(frozen=True, protected_namespaces=())

    id: str
    description: str
    score_unit: ScoreType
    schema: Dict[str, Any]


class BaseCalculator(ABC, Generic[I]):
    """Abstract base class for all cardiovascular risk calculators.

    Each calculator implementation must:
    - Define its own Input model (a Pydantic BaseModel)
    - Implement `calculate()` which internally uses Pydantic's model_validate
      to normalize and validate input before delegating to _calculate_from_validated
    - Implement _calculate_from_validated to compute the score from validated data
    """

    @property
    @abstractmethod
    def name(self) -> str:
        """Return the name of the calculator."""
        ...

    @property
    @abstractmethod
    def description(self) -> str:
        """Return a description of the calculator."""
        ...

    @property
    @abstractmethod
    def score_unit(self) -> ScoreType:
        """Return the type of score this calculator produces.

        Either 'points' (e.g., CHA2DS2-VASc integer points) or
        'percentage' (e.g., SCORE2 10-year risk percent).
        """
        ...

    def calculate(self, input_data: Dict[str, Any]) -> CalculatorResult:
        """Calculate the risk score.

        Validates input using Pydantic's model_validate (which normalizes
        types and runs field validators), then delegates to _calculate_from_validated.

        Args:
            input_data: Raw input dictionary from the caller.

        Returns:
            A CalculatorResult with score, risk level, and metadata.

        Raises:
            pydantic.ValidationError: If input data fails validation.
        """
        validated = self.get_input_model().model_validate(input_data)
        return self._calculate_from_validated(validated)  # type: ignore[arg-type]

    @abstractmethod
    def _calculate_from_validated(self, validated_input: I) -> CalculatorResult:
        """Internal calculation method that operates on validated input.

        Subclasses implement their logic here. The public `calculate()` method
        calls `model_validate()` on the input model then delegates to this method.

        Args:
            validated_input: Validated input model instance.

        Returns:
            A CalculatorResult.
        """
        ...

    def get_input_schema(self) -> Dict[str, Any]:
        """Return the JSON schema for this calculator's input.

        Useful for MCP tool registration.
        """
        input_model = self.get_input_model()
        return input_model.model_json_schema()

    @abstractmethod
    def get_input_model(self) -> type[I]:
        """Return the Pydantic model used for validation."""
        ...

    @abstractmethod
    def _get_risk_level(self, score: float, *, validated_input: "I | None" = None) -> str:
        """Determine risk level based on score and optional context from validated input.

        Most calculators only need the score. Some (e.g., CHA2DS2-VASc, SCORE2) need
        additional fields from the validated input (sex, age, etc.).

        Args:
            score: The computed risk score.
            validated_input: The validated input model, available if additional context
                is needed to determine risk level thresholds. Keyword-only parameter.

        Returns:
            A string risk level (e.g., 'low', 'moderate', 'high', 'very high').
        """
        ...