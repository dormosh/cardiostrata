"""QRISK3 cardiovascular risk calculator implementation.

QRISK3 is a validated cardiovascular risk prediction tool used to estimate
a patient's 10-year risk of developing cardiovascular disease. It is widely
used in UK primary care to support decisions about risk reduction, including
lifestyle advice and statin therapy.

Based on the original QRISK3-2017 algorithm developed by ClinRisk Ltd.
"""

import math
from typing import Any, Dict, Literal, Annotated

from pydantic import Field, BeforeValidator

from cardiomcp.core.base import BaseCalculator, CalculatorInput, CalculatorResult, normalize_sex
from cardiomcp.core.registry import register_calculator


# =========================================================
# QRISK3 MODEL COEFFICIENTS (QRISK3-2017)
# =========================================================

# Ethnicity risk coefficients for females
_FEMALE_ETHNICITY_RISK: Dict[str, float] = {
    "white": 0.0,
    "indian": 0.28040314332995425,
    "pakistani": 0.56298994142075398,
    "bangladeshi": 0.29590000851116516,
    "other_asian": 0.072785379877982545,
    "black_caribbean": -0.17072135508857317,
    "black_african": -0.39371043314874971,
    "chinese": -0.32632495283530272,
    "other": -0.17127056883241784,
}

# Ethnicity risk coefficients for males
_MALE_ETHNICITY_RISK: Dict[str, float] = {
    "white": 0.0,
    "indian": 0.27719248760308279,
    "pakistani": 0.47446360714931268,
    "bangladeshi": 0.52961729919689371,
    "other_asian": 0.035100159186299017,
    "black_caribbean": -0.35807899669327919,
    "black_african": -0.4005648523216514,
    "chinese": -0.41522792889830173,
    "other": -0.26321348134749967,
}

# Smoking risk coefficients for females
_FEMALE_SMOKING_RISK: Dict[str, float] = {
    "non_smoker": 0.0,
    "ex_smoker": 0.13386833786546262,
    "light_smoker": 0.56200858012438537,
    "moderate_smoker": 0.66749593377502547,
    "heavy_smoker": 0.84948177644830847,
}

# Smoking risk coefficients for males
_MALE_SMOKING_RISK: Dict[str, float] = {
    "non_smoker": 0.0,
    "ex_smoker": 0.19128222863388983,
    "light_smoker": 0.55241588192645552,
    "moderate_smoker": 0.63835053027506072,
    "heavy_smoker": 0.78983819881858019,
}

# Female baseline survival (10-year)
_FEMALE_SURVIVOR_10 = 0.988876402378082

# Male baseline survival (10-year)
_MALE_SURVIVOR_10 = 0.977268040180206


# =========================================================
# NORMALIZERS
# =========================================================

def _normalize_smoking_status(v: Any) -> str:
    """Normalize smoking status field."""
    if isinstance(v, str):
        return v.strip().lower().replace(" ", "_").replace("-", "_")
    return str(v).lower()


def _normalize_ethnicity(v: Any) -> str:
    """Normalize ethnicity field."""
    if isinstance(v, str):
        return v.strip().lower().replace(" ", "_").replace("-", "_")
    return str(v).lower()


def _normalize_diabetes_status(v: Any) -> str:
    """Normalize diabetes status field."""
    if isinstance(v, str):
        return v.strip().lower().replace(" ", "_").replace("-", "_")
    return str(v).lower()


# =========================================================
# QRISK3 INPUT MODEL
# =========================================================

class QRISK3Input(CalculatorInput):
    """Input model for QRISK3 cardiovascular risk calculator.

    Valid for ages 40-84 years. All clinical risk factors default to False
    (assume absent if not provided).
    """

    age: float = Field(..., ge=40, le=84, description="Patient age in years (40-84)")
    sex: Annotated[Literal["male", "female"], BeforeValidator(normalize_sex)] = Field(
        ...,
        description="Sex category (male or female)",
    )
    bmi: float = Field(..., ge=15, le=60, description="Body mass index (15-60)")
    cholesterol_hdl_ratio: float = Field(
        ...,
        ge=1.0,
        le=15.0,
        description="Total cholesterol to HDL cholesterol ratio",
    )
    systolic_bp: float = Field(..., ge=80, le=220, description="Systolic blood pressure in mmHg (80-220)")
    systolic_bp_std: float = Field(
        ...,
        ge=0,
        le=30,
        description="Standardized systolic blood pressure value (0-30)",
    )
    townsend_score: float = Field(
        ...,
        ge=-15,
        le=15,
        description="Townsend deprivation index (-15 to 15)",
    )
    smoking_status: Annotated[
        Literal["non_smoker", "ex_smoker", "light_smoker", "moderate_smoker", "heavy_smoker"],
        BeforeValidator(_normalize_smoking_status),
    ] = Field(
        ...,
        description="Smoking status: non_smoker, ex_smoker, light_smoker, moderate_smoker, heavy_smoker",
    )
    ethnicity: Annotated[
        Literal[
            "white",
            "indian",
            "pakistani",
            "bangladeshi",
            "other_asian",
            "black_caribbean",
            "black_african",
            "chinese",
            "other",
        ],
        BeforeValidator(_normalize_ethnicity),
    ] = Field(
        ...,
        description=(
            "Ethnicity category: white, indian, pakistani, bangladeshi, other_asian, "
            "black_caribbean, black_african, chinese, other"
        ),
    )
    atrial_fibrillation: bool = Field(
        False,
        description="Atrial fibrillation diagnosis",
    )
    atypical_antipsychotic: bool = Field(
        False,
        description="Atypical antipsychotic medication use",
    )
    corticosteroids: bool = Field(
        False,
        description="Corticosteroid medication use",
    )
    chronic_kidney_disease: bool = Field(
        False,
        description="Chronic kidney disease diagnosis",
    )
    diabetes_status: Annotated[
        Literal["none", "type1", "type2"],
        BeforeValidator(_normalize_diabetes_status),
    ] = Field(
        "none",
        description="Diabetes status: none, type1, or type2",
    )
    erectile_dysfunction: bool = Field(
        False,
        description="Erectile dysfunction (males only)",
    )
    family_history_cvd: bool = Field(
        False,
        description="Family history of cardiovascular disease",
    )
    migraine: bool = Field(
        False,
        description="Migraine diagnosis (females only)",
    )
    rheumatoid_arthritis: bool = Field(
        False,
        description="Rheumatoid arthritis diagnosis",
    )
    severe_mental_illness: bool = Field(
        False,
        description="Severe mental illness (schizophrenia, bipolar, recurrent depression)",
    )
    systemic_lupus_erythematosus: bool = Field(
        False,
        description="Systemic lupus erythematosus diagnosis",
    )
    treated_hypertension: bool = Field(
        False,
        description="Treated hypertension diagnosis",
    )


# =========================================================
# QRISK3 CALCULATOR
# =========================================================

@register_calculator("qrisk3")
class QRISK3Calculator(BaseCalculator[QRISK3Input]):
    """QRISK3 cardiovascular disease risk calculator.

    Estimates 10-year risk of developing cardiovascular disease based on
    the QRISK3-2017 algorithm. Valid for adults aged 40-84 years not
    already with established cardiovascular disease or diabetes-related
    organ damage.

    Returns risk as a percentage and probability.
    """

    @property
    def name(self) -> str:
        return "qrisk3"

    @property
    def description(self) -> str:
        return (
            "QRISK3 estimates 10-year cardiovascular disease risk per UK NICE guidelines. "
            "Valid for ages 40-84. Uses sex, age, BMI, cholesterol ratio, blood pressure, "
            "smoking status, ethnicity, and clinical conditions. Returns risk as a percentage "
            "and probability."
        )

    def get_input_model(self) -> type[QRISK3Input]:
        return QRISK3Input

    def _calculate_from_validated(
        self, validated_input: QRISK3Input
    ) -> CalculatorResult:
        """Compute the QRISK3 risk from validated input."""
        sex = validated_input.sex
        survivor_10 = _FEMALE_SURVIVOR_10 if sex == "female" else _MALE_SURVIVOR_10

        if sex == "female":
            risk_pct = self._cvd_female_raw(validated_input, survivor_10)
        else:
            risk_pct = self._cvd_male_raw(validated_input, survivor_10)

        # Determine risk level based on NICE guideline thresholds
        risk_level = self._get_risk_level(risk_pct)

        return CalculatorResult(
            score=round(risk_pct, 2),
            risk_level=risk_level,
            metadata={
                "risk_probability": round(risk_pct / 100, 6),
                "risk_percent": round(risk_pct, 2),
                "age": validated_input.age,
                "sex": validated_input.sex,
                "bmi": validated_input.bmi,
                "cholesterol_hdl_ratio": validated_input.cholesterol_hdl_ratio,
                "systolic_bp": validated_input.systolic_bp,
                "systolic_bp_std": validated_input.systolic_bp_std,
                "townsend_score": validated_input.townsend_score,
                "smoking_status": validated_input.smoking_status,
                "ethnicity": validated_input.ethnicity,
                "atrial_fibrillation": validated_input.atrial_fibrillation,
                "atypical_antipsychotic": validated_input.atypical_antipsychotic,
                "corticosteroids": validated_input.corticosteroids,
                "chronic_kidney_disease": validated_input.chronic_kidney_disease,
                "diabetes_status": validated_input.diabetes_status,
                "erectile_dysfunction": validated_input.erectile_dysfunction,
                "family_history_cvd": validated_input.family_history_cvd,
                "migraine": validated_input.migraine,
                "rheumatoid_arthritis": validated_input.rheumatoid_arthritis,
                "severe_mental_illness": validated_input.severe_mental_illness,
                "systemic_lupus_erythematosus": validated_input.systemic_lupus_erythematosus,
                "treated_hypertension": validated_input.treated_hypertension,
            },
        )

    @staticmethod
    def _cvd_female_raw(patient: QRISK3Input, surv: float) -> float:
        """Calculate cardiovascular disease risk for females.

        Ported from the original QRISK3-2017 C implementation.
        """
        # Ethnicity and smoking risk coefficients
        iethrisk = _FEMALE_ETHNICITY_RISK
        ismoke = _FEMALE_SMOKING_RISK

        # Convert enum values to integers
        smoke_cat = patient.smoking_status
        ethrisk = patient.ethnicity
        b_type1 = 1 if patient.diabetes_status == "type1" else 0
        b_type2 = 1 if patient.diabetes_status == "type2" else 0

        # Fractional polynomial transforms
        dage = patient.age / 10.0
        age_1 = math.pow(dage, -2)
        age_2 = dage

        dbmi = patient.bmi / 10.0
        bmi_1 = math.pow(dbmi, -2)
        bmi_2 = math.pow(dbmi, -2) * math.log(dbmi)

        # Center continuous variables (subtract population means)
        age_1 = age_1 - 0.053274843841791
        age_2 = age_2 - 4.332503318786621
        bmi_1 = bmi_1 - 0.154946178197861
        bmi_2 = bmi_2 - 0.144462317228317
        rati = patient.cholesterol_hdl_ratio - 3.476326465606690
        sbp = patient.systolic_bp - 123.130012512207030
        sbps5 = patient.systolic_bp_std - 9.002537727355957
        town = patient.townsend_score - 0.392308831214905

        # Start sum calculation
        a = 0.0

        # Add ethnicity and smoking contributions
        a += iethrisk[ethrisk]
        a += ismoke[smoke_cat]

        # Add continuous variable contributions
        a += age_1 * -8.1388109247726188000000000
        a += age_2 * 0.7973337668969909800000000
        a += bmi_1 * 0.2923609227546005200000000
        a += bmi_2 * -4.1513300213837665000000000
        a += rati * 0.1533803582080255400000000
        a += sbp * 0.0131314884071034240000000
        a += sbps5 * 0.0078894541014586095000000
        a += town * 0.0772237905885901080000000

        # Add boolean condition contributions
        a += int(patient.atrial_fibrillation) * 1.5923354969269663000000000
        a += int(patient.atypical_antipsychotic) * 0.2523764207011555700000000
        a += int(patient.corticosteroids) * 0.5952072530460185100000000
        a += int(patient.migraine) * 0.3012672608703450000000000
        a += int(patient.rheumatoid_arthritis) * 0.2136480343518194200000000
        a += int(patient.chronic_kidney_disease) * 0.6519456949384583300000000
        a += int(patient.severe_mental_illness) * 0.1255530805882017800000000
        a += int(patient.systemic_lupus_erythematosus) * 0.7588093865426769300000000
        a += int(patient.treated_hypertension) * 0.5093159368342300400000000
        a += b_type1 * 1.7267977510537347000000000
        a += b_type2 * 1.0688773244615468000000000
        a += int(patient.family_history_cvd) * 0.4544531902089621300000000

        # Add interaction terms
        a += age_1 * (smoke_cat == "ex_smoker") * -4.7057161785851891000000000
        a += age_1 * (smoke_cat == "light_smoker") * -2.7430383403573337000000000
        a += age_1 * (smoke_cat == "moderate_smoker") * -0.8660808882939218200000000
        a += age_1 * (smoke_cat == "heavy_smoker") * 0.9024156236971064800000000
        a += age_1 * int(patient.atrial_fibrillation) * 19.9380348895465610000000000
        a += age_1 * int(patient.corticosteroids) * -0.9840804523593628100000000
        a += age_1 * int(patient.migraine) * 1.7634979587872999000000000
        a += age_1 * int(patient.chronic_kidney_disease) * -3.5874047731694114000000000
        a += age_1 * int(patient.systemic_lupus_erythematosus) * 19.6903037386382920000000000
        a += age_1 * int(patient.treated_hypertension) * 11.8728097339218120000000000
        a += age_1 * b_type1 * -1.2444332714320747000000000
        a += age_1 * b_type2 * 6.8652342000009599000000000
        a += age_1 * bmi_1 * 23.8026234121417420000000000
        a += age_1 * bmi_2 * -71.1849476920870070000000000
        a += age_1 * int(patient.family_history_cvd) * 0.9946780794043512700000000
        a += age_1 * sbp * 0.0341318423386154850000000
        a += age_1 * town * -1.0301180802035639000000000

        a += age_2 * (smoke_cat == "ex_smoker") * -0.0755892446431930260000000
        a += age_2 * (smoke_cat == "light_smoker") * -0.1195119287486707400000000
        a += age_2 * (smoke_cat == "moderate_smoker") * -0.1036630639757192300000000
        a += age_2 * (smoke_cat == "heavy_smoker") * -0.1399185359171838900000000
        a += age_2 * int(patient.atrial_fibrillation) * -0.0761826510111625050000000
        a += age_2 * int(patient.corticosteroids) * -0.1200536494674247200000000
        a += age_2 * int(patient.migraine) * -0.0655869178986998590000000
        a += age_2 * int(patient.chronic_kidney_disease) * -0.2268887308644250700000000
        a += age_2 * int(patient.systemic_lupus_erythematosus) * 0.0773479496790162730000000
        a += age_2 * int(patient.treated_hypertension) * 0.0009685782358817443600000
        a += age_2 * b_type1 * -0.2872406462448894900000000
        a += age_2 * b_type2 * -0.0971122525906954890000000
        a += age_2 * bmi_1 * 0.5236995893366442900000000
        a += age_2 * bmi_2 * 0.0457441901223237590000000
        a += age_2 * int(patient.family_history_cvd) * -0.0768850516984230380000000
        a += age_2 * sbp * -0.0015082501423272358000000
        a += age_2 * town * -0.0315934146749623290000000

        # Calculate final score
        score = 100.0 * (1 - math.pow(surv, math.exp(a)))
        return score

    @staticmethod
    def _cvd_male_raw(patient: QRISK3Input, surv: float) -> float:
        """Calculate cardiovascular disease risk for males.

        Ported from the original QRISK3-2017 C implementation.
        """
        # Ethnicity and smoking risk coefficients
        iethrisk = _MALE_ETHNICITY_RISK
        ismoke = _MALE_SMOKING_RISK

        # Convert enum values to integers
        smoke_cat = patient.smoking_status
        ethrisk = patient.ethnicity
        b_type1 = 1 if patient.diabetes_status == "type1" else 0
        b_type2 = 1 if patient.diabetes_status == "type2" else 0

        # Fractional polynomial transforms
        dage = patient.age / 10.0
        age_1 = math.pow(dage, -1)
        age_2 = math.pow(dage, 3)

        dbmi = patient.bmi / 10.0
        bmi_1 = math.pow(dbmi, -2)
        bmi_2 = math.pow(dbmi, -2) * math.log(dbmi)

        # Center continuous variables (subtract population means)
        age_1 = age_1 - 0.234766781330109
        age_2 = age_2 - 77.284080505371094
        bmi_1 = bmi_1 - 0.149176135659218
        bmi_2 = bmi_2 - 0.141913309693336
        rati = patient.cholesterol_hdl_ratio - 4.300998687744141
        sbp = patient.systolic_bp - 128.571578979492190
        sbps5 = patient.systolic_bp_std - 8.756621360778809
        town = patient.townsend_score - 0.526304900646210

        # Start sum calculation
        a = 0.0

        # Add ethnicity and smoking contributions
        a += iethrisk[ethrisk]
        a += ismoke[smoke_cat]

        # Add continuous variable contributions
        a += age_1 * -17.8397816660055750000000000
        a += age_2 * 0.0022964880605765492000000
        a += bmi_1 * 2.4562776660536358000000000
        a += bmi_2 * -8.3011122314711354000000000
        a += rati * 0.1734019685632711100000000
        a += sbp * 0.0129101265425533050000000
        a += sbps5 * 0.0102519142912904560000000
        a += town * 0.0332682012772872950000000

        # Add boolean condition contributions
        a += int(patient.atrial_fibrillation) * 0.8820923692805465700000000
        a += int(patient.atypical_antipsychotic) * 0.1304687985517351300000000
        a += int(patient.corticosteroids) * 0.4548539975044554300000000
        a += int(patient.erectile_dysfunction) * 0.2225185908670538300000000
        a += int(patient.migraine) * 0.2558417807415991300000000
        a += int(patient.rheumatoid_arthritis) * 0.2097065801395656700000000
        a += int(patient.chronic_kidney_disease) * 0.7185326128827438400000000
        a += int(patient.severe_mental_illness) * 0.1213303988204716400000000
        a += int(patient.systemic_lupus_erythematosus) * 0.4401572174457522000000000
        a += int(patient.treated_hypertension) * 0.5165987108269547400000000
        a += b_type1 * 1.2343425521675175000000000
        a += b_type2 * 0.8594207143093222100000000
        a += int(patient.family_history_cvd) * 0.5405546900939015600000000

        # Add interaction terms
        a += age_1 * (smoke_cat == "ex_smoker") * -0.2101113393351634600000000
        a += age_1 * (smoke_cat == "light_smoker") * 0.7526867644750319100000000
        a += age_1 * (smoke_cat == "moderate_smoker") * 0.9931588755640579100000000
        a += age_1 * (smoke_cat == "heavy_smoker") * 2.1331163414389076000000000
        a += age_1 * int(patient.atrial_fibrillation) * 3.4896675530623207000000000
        a += age_1 * int(patient.corticosteroids) * 1.1708133653489108000000000
        a += age_1 * int(patient.erectile_dysfunction) * -1.5064009857454310000000000
        a += age_1 * int(patient.migraine) * 2.3491159871402441000000000
        a += age_1 * int(patient.chronic_kidney_disease) * -0.5065671632722369400000000
        a += age_1 * int(patient.treated_hypertension) * 6.5114581098532671000000000
        a += age_1 * b_type1 * 5.3379864878006531000000000
        a += age_1 * b_type2 * 3.6461817406221311000000000
        a += age_1 * bmi_1 * 31.0049529560338860000000000
        a += age_1 * bmi_2 * -111.2915718439164300000000000
        a += age_1 * int(patient.family_history_cvd) * 2.7808628508531887000000000
        a += age_1 * sbp * 0.0188585244698658530000000
        a += age_1 * town * -0.1007554870063731000000000

        a += age_2 * (smoke_cat == "ex_smoker") * -0.0004985487027532612100000
        a += age_2 * (smoke_cat == "light_smoker") * -0.0007987563331738541400000
        a += age_2 * (smoke_cat == "moderate_smoker") * -0.0008370618426625129600000
        a += age_2 * (smoke_cat == "heavy_smoker") * -0.0007840031915563728900000
        a += age_2 * int(patient.atrial_fibrillation) * -0.0003499560834063604900000
        a += age_2 * int(patient.corticosteroids) * -0.0002496045095297166000000
        a += age_2 * int(patient.erectile_dysfunction) * -0.0011058218441227373000000
        a += age_2 * int(patient.migraine) * 0.0001989644604147863100000
        a += age_2 * int(patient.chronic_kidney_disease) * -0.0018325930166498813000000
        a += age_2 * int(patient.treated_hypertension) * 0.0006383805310416501300000
        a += age_2 * b_type1 * 0.0006409780808752897000000
        a += age_2 * b_type2 * -0.0002469569558886831500000
        a += age_2 * bmi_1 * 0.0050380102356322029000000
        a += age_2 * bmi_2 * -0.0130744830025243190000000
        a += age_2 * int(patient.family_history_cvd) * -0.0002479180990739603700000
        a += age_2 * sbp * -0.0000127187419158845700000
        a += age_2 * town * -0.0000932996423232728880000

        # Calculate final score
        score = 100.0 * (1 - math.pow(surv, math.exp(a)))
        return score

    @staticmethod
    def _get_risk_level(risk_percent: float) -> str:
        """Determine risk level based on QRISK3 risk percentage.

        Uses NICE guideline thresholds for cardiovascular disease risk.
        """
        if risk_percent >= 10.0:
            return "high"
        elif risk_percent >= 5.0:
            return "moderate"
        else:
            return "low"