"""Framingham Risk Score (Hard Coronary Heart Disease) calculator implementation."""

from typing import Any, Dict, Literal, Annotated

from pydantic import Field, BeforeValidator

from cardiomcp.core.base import BaseCalculator, CalculatorInput, CalculatorResult, normalize_sex
from cardiomcp.core.registry import register_calculator


class FraminghamHardCHDInput(CalculatorInput):
    """Input model for Framingham Hard CHD score calculator.

    Validated for ages 20-79.
    """

    age: int = Field(..., ge=20, le=79, description="Patient age in years")
    sex: Annotated[Literal["male", "female"], BeforeValidator(normalize_sex)] = Field(
        ...,
        description="Sex category (male or female). Accepts: male, female, m, f (case-insensitive)",
    )
    smoker: bool = Field(..., description="Current smoking status")
    total_cholesterol: float = Field(..., ge=100, le=500, description="Total cholesterol in mg/dL")
    hdl_cholesterol: float = Field(..., ge=20, le=100, description="HDL cholesterol in mg/dL")
    systolic_bp: float = Field(..., ge=70, le=250, description="Systolic blood pressure in mmHg")
    bp_medication: bool = Field(..., description="Whether the patient is on blood pressure medication")


@register_calculator("framingham_hard_chd")
class FraminghamHardCHDCalculator(BaseCalculator[FraminghamHardCHDInput]):
    """Framingham Risk Score for hard coronary heart disease."""

    @property
    def name(self) -> str:
        return "framingham_hard_chd"

    @property
    def description(self) -> str:
        return (
            "Framingham Risk Score calculates the 10-year risk of hard coronary heart disease. "
            "Validated for ages 20-79."
        )

    def get_input_model(self) -> type[FraminghamHardCHDInput]:
        return FraminghamHardCHDInput

    def _calculate_from_validated(self, validated_input: FraminghamHardCHDInput) -> CalculatorResult:
        """Compute the Framingham Hard CHD score from validated input."""
        age = validated_input.age
        sex = validated_input.sex
        smoker = validated_input.smoker
        total_cholesterol = validated_input.total_cholesterol
        hdl_cholesterol = validated_input.hdl_cholesterol
        systolic_bp = validated_input.systolic_bp
        bp_medication = validated_input.bp_medication

        points = 0

        if sex == "male":
            # Age points
            if 20 <= age <= 34:
                points -= 9
            elif 35 <= age <= 39:
                points -= 4
            elif 40 <= age <= 44:
                points += 0
            elif 45 <= age <= 49:
                points += 3
            elif 50 <= age <= 54:
                points += 6
            elif 55 <= age <= 59:
                points += 8
            elif 60 <= age <= 64:
                points += 10
            elif 65 <= age <= 69:
                points += 11
            elif 70 <= age <= 74:
                points += 12
            else:  # 75+
                points += 13

            # Total Cholesterol points
            if total_cholesterol < 160:
                points += 0
            elif 160 <= total_cholesterol <= 199:
                if age <= 39:
                    points += 4
                elif age <= 49:
                    points += 3
                elif age <= 59:
                    points += 2
                elif age <= 69:
                    points += 1
                else:
                    points += 0
            elif 200 <= total_cholesterol <= 239:
                if age <= 39:
                    points += 7
                elif age <= 49:
                    points += 5
                elif age <= 59:
                    points += 3
                elif age <= 69:
                    points += 1
                else:
                    points += 0
            elif 240 <= total_cholesterol <= 279:
                if age <= 39:
                    points += 9
                elif age <= 49:
                    points += 6
                elif age <= 59:
                    points += 4
                elif age <= 69:
                    points += 2
                else:
                    points += 1
            else:  # >= 280
                if age <= 39:
                    points += 11
                elif age <= 49:
                    points += 8
                elif age <= 59:
                    points += 5
                elif age <= 69:
                    points += 3
                else:
                    points += 1

            # Smoker points
            if smoker:
                if age <= 39:
                    points += 9
                elif age <= 49:
                    points += 7
                elif age <= 59:
                    points += 4
                elif age <= 69:
                    points += 2
                else:
                    points += 1

            # HDL points
            if hdl_cholesterol >= 60:
                points -= 1
            elif hdl_cholesterol >= 50:
                points += 0
            elif hdl_cholesterol >= 40:
                points += 1
            else:
                points += 2

            # Systolic BP points
            if bp_medication:
                if systolic_bp < 120:
                    points += 0
                elif systolic_bp <= 129:
                    points += 1
                elif systolic_bp <= 139:
                    points += 2
                elif systolic_bp <= 159:
                    points += 2
                else:
                    points += 3
            else:
                if systolic_bp < 120:
                    points += 0
                elif systolic_bp <= 129:
                    points += 0
                elif systolic_bp <= 139:
                    points += 1
                elif systolic_bp <= 159:
                    points += 1
                else:
                    points += 2

            # Risk percent mapping
            if points <= 4:
                risk_percent = "< 1%"
            elif points == 5:
                risk_percent = "2%"
            elif points == 6:
                risk_percent = "2%"
            elif points == 7:
                risk_percent = "3%"
            elif points == 8:
                risk_percent = "4%"
            elif points == 9:
                risk_percent = "5%"
            elif points == 10:
                risk_percent = "6%"
            elif points == 11:
                risk_percent = "8%"
            elif points == 12:
                risk_percent = "10%"
            elif points == 13:
                risk_percent = "12%"
            elif points == 14:
                risk_percent = "16%"
            elif points == 15:
                risk_percent = "20%"
            elif points == 16:
                risk_percent = "25%"
            else:
                risk_percent = ">= 30%"

        else:  # female
            # Age points
            if 20 <= age <= 34:
                points -= 7
            elif 35 <= age <= 39:
                points -= 3
            elif 40 <= age <= 44:
                points += 0
            elif 45 <= age <= 49:
                points += 3
            elif 50 <= age <= 54:
                points += 6
            elif 55 <= age <= 59:
                points += 8
            elif 60 <= age <= 64:
                points += 10
            elif 65 <= age <= 69:
                points += 12
            elif 70 <= age <= 74:
                points += 14
            else:  # 75+
                points += 16

            # Total Cholesterol points
            if total_cholesterol < 160:
                points += 0
            elif 160 <= total_cholesterol <= 199:
                if age <= 39:
                    points += 4
                elif age <= 49:
                    points += 3
                elif age <= 59:
                    points += 2
                elif age <= 69:
                    points += 1
                else:
                    points += 1
            elif 200 <= total_cholesterol <= 239:
                if age <= 39:
                    points += 8
                elif age <= 49:
                    points += 6
                elif age <= 59:
                    points += 4
                elif age <= 69:
                    points += 2
                else:
                    points += 1
            elif 240 <= total_cholesterol <= 279:
                if age <= 39:
                    points += 11
                elif age <= 49:
                    points += 8
                elif age <= 59:
                    points += 5
                elif age <= 69:
                    points += 3
                else:
                    points += 2
            else:  # >= 280
                if age <= 39:
                    points += 13
                elif age <= 49:
                    points += 10
                elif age <= 59:
                    points += 7
                elif age <= 69:
                    points += 4
                else:
                    points += 2

            # Smoker points
            if smoker:
                if age <= 39:
                    points += 9
                elif age <= 49:
                    points += 7
                elif age <= 59:
                    points += 4
                elif age <= 69:
                    points += 2
                else:
                    points += 1

            # HDL points
            if hdl_cholesterol >= 60:
                points -= 1
            elif hdl_cholesterol >= 50:
                points += 0
            elif hdl_cholesterol >= 40:
                points += 1
            else:
                points += 2

            # Systolic BP points
            if bp_medication:
                if systolic_bp < 120:
                    points += 0
                elif systolic_bp <= 129:
                    points += 3
                elif systolic_bp <= 139:
                    points += 4
                elif systolic_bp <= 159:
                    points += 5
                else:
                    points += 6
            else:
                if systolic_bp < 120:
                    points += 0
                elif systolic_bp <= 129:
                    points += 1
                elif systolic_bp <= 139:
                    points += 2
                elif systolic_bp <= 159:
                    points += 3
                else:
                    points += 4

            # Risk percent mapping
            if points <= 8:
                risk_percent = "< 1%"
            elif points == 9:
                risk_percent = "1%"
            elif points == 10:
                risk_percent = "1%"
            elif points == 11:
                risk_percent = "1%"
            elif points == 12:
                risk_percent = "1%"
            elif points == 13:
                risk_percent = "2%"
            elif points == 14:
                risk_percent = "2%"
            elif points == 15:
                risk_percent = "3%"
            elif points == 16:
                risk_percent = "4%"
            elif points == 17:
                risk_percent = "5%"
            elif points == 18:
                risk_percent = "6%"
            elif points == 19:
                risk_percent = "8%"
            elif points == 20:
                risk_percent = "11%"
            elif points == 21:
                risk_percent = "14%"
            elif points == 22:
                risk_percent = "17%"
            elif points == 23:
                risk_percent = "22%"
            elif points == 24:
                risk_percent = "27%"
            else:
                risk_percent = ">= 30%"

        risk_percent_value = risk_percent.rstrip('%')
        if risk_percent_value.startswith('<'):
            risk_percent_value = risk_percent_value[1:].strip()
        elif risk_percent_value.startswith('>='):
            risk_percent_value = risk_percent_value[2:].strip()
            
        
        
        
        return CalculatorResult(
            score=float(points),
            risk_level=self._get_risk_level(float(risk_percent_value)),
            metadata={
                "total_points": points,
                "ten_year_risk_hard_chd": risk_percent,
                "age": age,
                "sex": sex,
                "smoker": smoker,
                "total_cholesterol": total_cholesterol,
                "hdl_cholesterol": hdl_cholesterol,
                "systolic_bp": systolic_bp,
                "bp_medication": bp_medication,
            },
        )
    @staticmethod
    def _get_risk_level(risk_percent: float) -> str:
        """Determine risk level based on QRISK3 risk percentage.

        Uses NICE guideline thresholds for cardiovascular disease risk.
        """
        if risk_percent >= 20.0:
            return "high"
        elif risk_percent >= 10.0:
            return "moderate"
        else:
            return "low"