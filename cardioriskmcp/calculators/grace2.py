"""GRACE 2.0 (Global Registry of Acute Coronary Events) risk calculator implementation.

GRACE 2.0 predicts risk for patients with Acute Coronary Syndromes (ACS).
Reports 5 outcomes in every response:
  1. In-hospital mortality
  2. 6-month mortality
  3. 1-year mortality
  4. 3-year mortality
  5. 1-year mortality or MI (combined)

The `outcome` selector chooses only which measure is the envelope's `headline`; it
never filters data, because all five come from the same patient record (design
§5.2). GRACE 2.0 publishes low / intermediate / high risk categories for the first
two outcomes only, so `death_risk_1y`, `death_risk_3y` and `death_or_mi_risk_1y`
are declared `NoBandsPublished` and the base emits the standing warning for them.

Supports two calculation modes:
  - Long form: when both creatinine and Killip class are provided
  - Substituted form: when either creatinine or Killip class is missing,
    using renal_failure (bool) and diuretic_usage (bool) as substitutes.

Two numbers in the 6-month path are disclosed rather than settled, because design
§19.1 defers both until the GRACE 2.0 publication is checked: the `× 80/91`
correction (an `applied_factor` assumption) and the `>90 -> 92` cap, whose comment
says "Cap at 92%" while its condition triggers at 90 (a `result_clamped`
assumption). The arithmetic is left exactly as it is; only the disclosure is new.

Reference: https://www.outcomes-umassmed.org/grace/acs_risk2/
"""

from enum import StrEnum
import math
from typing import Annotated, Any, Callable, Dict, Literal, Optional, Tuple

from pydantic import BeforeValidator, Field

from cardioriskmcp.core.base import (
    BaseCalculator,
    CalculatorInput,
    Computation,
    IgnoredField,
)
from cardioriskmcp.core.declaration import (
    Band,
    BandLadder,
    MeasureSpec,
    NoBandsPublished,
)
from cardioriskmcp.core.envelope import Assumption, Guideline


# ============================================================
# GRADE 2.0 OUTCOME TYPES
# ============================================================

class Grace2Outcome(StrEnum):
    """The five GRACE 2.0 outcomes.

    An enum rather than a free `str` so an unknown selector is a validation error
    naming these five values, raised by the input model before any arithmetic
    (plan Review Focus 5).
    """

    IN_HOSPITAL_DEATH = "in_hospital_death"
    SIX_MONTH_DEATH = "six_month_death"
    ONE_YEAR_DEATH = "one_year_death"
    THREE_YEAR_DEATH = "three_year_death"
    ONE_YEAR_DEATH_OR_MI = "one_year_death_or_mi"


def _normalize_outcome(value: Any) -> Grace2Outcome:
    """Normalize the outcome selector: case-insensitive, strip whitespace.

    An unknown value raises with the five allowed spellings listed, which is the
    contract plan Review Focus 5 asks for. Pre-migration that contract was already
    met, by a hand-written `model_validator` restating the same five strings; what
    the enum changes is that those values now have one source instead of three (a
    `Literal`, that validator, and the `_OUTCOME_CALCULATORS` keys), and the
    `KeyError` the review focus predicted was never reachable.
    """
    if isinstance(value, Grace2Outcome):
        return value
    if isinstance(value, str):
        try:
            return Grace2Outcome(value.strip().lower())
        except ValueError:
            pass
    valid = ", ".join(member.value for member in Grace2Outcome)
    raise ValueError(f"Invalid outcome '{value}'. Must be one of: {valid}")


# ============================================================
# HELPER: Linear interpolation for lookup tables
# ============================================================

def _interpolate(value: float, table: Dict[str, str]) -> float:
    """Interpolate a value from a lookup table.
    
    The table maps string keys (numeric breakpoints) to string values.
    If value matches a key exactly, returns that value.
    Otherwise interpolates between the surrounding breakpoints.
    If value is below the minimum key, returns the minimum value.
    If value is above the maximum key, returns the maximum value.
    """
    # Convert table to sorted list of (float_key, float_value) tuples
    sorted_entries = sorted(
        [(float(k), float(v)) for k, v in table.items()],
        key=lambda x: x[0]
    )
    
    if not sorted_entries:
        return 0.0
    
    # If value is below minimum, return first value
    if value <= sorted_entries[0][0]:
        return sorted_entries[0][1]
    
    # If value is above maximum, return last value
    if value >= sorted_entries[-1][0]:
        return sorted_entries[-1][1]
    
    # Find the surrounding breakpoints
    for i in range(len(sorted_entries) - 1):
        k1, v1 = sorted_entries[i]
        k2, v2 = sorted_entries[i + 1]
        if k1 <= value <= k2:
            if k1 == k2:
                return v1
            # Linear interpolation
            return v1 + (v2 - v1) * (value - k1) / (k2 - k1)
    
    return sorted_entries[-1][1]


# ============================================================
# LOOKUP TABLES: In-Hospital Death
# ============================================================

_INHOSPITAL_AGE = {
    "29": "1.5399", "30": "1.593", "31": "1.6461", "32": "1.6992",
    "33": "1.7523", "34": "1.8054", "35": "1.8585", "36": "1.9116",
    "37": "1.9647", "38": "2.0178", "39": "2.0709", "40": "2.124",
    "41": "2.1771", "42": "2.2302", "43": "2.2833", "44": "2.3364",
    "45": "2.3895", "46": "2.4426", "47": "2.4957", "48": "2.5488",
    "49": "2.6019", "50": "2.655", "51": "2.7081", "52": "2.7612",
    "53": "2.8143", "54": "2.8674", "55": "2.9205", "56": "2.9736",
    "57": "3.0267", "58": "3.0798", "59": "3.1329", "60": "3.186",
    "61": "3.2391", "62": "3.2922", "63": "3.3453", "64": "3.3984",
    "65": "3.4515", "66": "3.5046", "67": "3.5577", "68": "3.6108",
    "69": "3.6639", "70": "3.717", "71": "3.7701", "72": "3.8232",
    "73": "3.8763", "74": "3.9294", "75": "3.9825", "76": "4.0356",
    "77": "4.0887", "78": "4.1418", "79": "4.1949", "80": "4.248",
    "81": "4.3011", "82": "4.3542", "83": "4.4073", "84": "4.4604",
    "85": "4.5135", "86": "4.5666", "87": "4.6197", "88": "4.6728",
    "89": "4.7259", "90": "4.779", "91": "4.8321", "92": "4.8852",
    "93": "4.9383", "94": "4.9914", "95": "5.0445", "96": "5.0976",
    "97": "5.1507", "98": "5.2038", "99": "5.2569", "100": "5.31",
}

_INHOSPITAL_PULSE = {
    "49": "0.4263", "59.5": "0.51765", "74.5": "0.64815",
    "84.5": "0.73515", "94.5": "0.82215", "104.5": "0.90915",
    "119.5": "1.03965", "139.5": "1.21365", "174.5": "1.51815",
    "200": "1.74",
}

_INHOSPITAL_BP = {
    "79": "-1.3272", "89.5": "-1.5036", "104.5": "-1.7556",
    "114.5": "-1.9236", "124.5": "-2.0916", "134.5": "-2.2596",
    "149.5": "-2.5116", "169.5": "-2.8476", "180": "-3.024",
}

_INHOSPITAL_CREATINE = {
    "0.195": "0.0355485", "0.595": "0.1084685", "0.995": "0.1813885",
    "1.395": "0.2543085", "1.795": "0.3272285",
    "2.995": "0.5459885", "4.0": "0.7292",
}

_INHOSPITAL_RENAL = {"no": "0.09115", "yes": "0.3646"}
_INHOSPITAL_KILLIP = {"1": "0.6931", "2": "1.3862", "3": "2.0793", "4": "2.7724"}
_INHOSPITAL_DIURETIC = {"no": "0.6931", "yes": "1.73275"}
_INHOSPITAL_CARDIAC = {"no": "0", "yes": "1.4586"}
_INHOSPITAL_ENZYMES = {"no": "0", "yes": "0.4700"}
_INHOSPITAL_STEMI = {"no": "0", "yes": "0.8755"}
_INHOSPITAL_FIDDLE = -7.7035


# ============================================================
# LOOKUP TABLES: 6-Month Death
# ============================================================

_SIXMONTH_AGE = {
    "29": "0", "30": "0", "31": "0", "32": "0", "33": "0", "34": "0",
    "35": "0", "36": "1.8", "37": "3.6", "38": "5.4", "39": "7.2",
    "40": "9", "41": "10.8", "42": "12.6", "43": "14.4", "44": "16.2",
    "45": "18", "46": "19.8", "47": "21.6", "48": "23.4", "49": "25.2",
    "50": "27", "51": "28.8", "52": "30.6", "53": "32.4", "54": "34.2",
    "55": "36", "56": "37.8", "57": "39.6", "58": "41.4", "59": "43.2",
    "60": "45", "61": "46.8", "62": "48.6", "63": "50.4", "64": "52.2",
    "65": "54", "66": "55.9", "67": "57.8", "68": "59.7", "69": "61.6",
    "70": "63.5", "71": "65.4", "72": "67.3", "73": "69.2", "74": "71.1",
    "75": "73", "76": "74.8", "77": "76.6", "78": "78.4", "79": "80.2",
    "80": "82", "81": "83.8", "82": "85.6", "83": "87.4", "84": "89.2",
    "85": "91", "86": "92.8", "87": "94.6", "88": "96.4", "89": "98.2",
    "90": "100", "91": "100", "92": "100", "93": "100", "94": "100",
    "95": "100", "96": "100", "97": "100", "98": "100", "99": "100",
    "100": "100",
}

_SIXMONTH_PULSE = {
    "49": "0", "59.5": "0", "74.5": "1.35", "84.5": "3.9",
    "94.5": "6.35", "104.5": "8.9", "119.5": "12.85",
    "139.5": "18.85", "174.5": "34.37", "200": "34.0",
}

_SIXMONTH_BP = {
    "79": "40", "89.5": "37.15", "104.5": "32.65",
    "114.5": "29.2", "124.5": "25.65", "134.5": "22.65",
    "149.5": "16.2", "169.5": "11.15", "180": "8.0",
}

_SIXMONTH_CREATINE = {
    "0.195": "0.975", "0.595": "3.975", "0.995": "6.975",
    "1.395": "9.95", "1.795": "12.95", "2.995": "20.965", "4.0": "28",
}

_SIXMONTH_RENAL = {"no": "3.5", "yes": "14"}
_SIXMONTH_KILLIP = {"1": "0", "2": "15", "3": "29", "4": "44"}
_SIXMONTH_DIURETIC = {"no": "0", "yes": "20"}
_SIXMONTH_CARDIAC = {"no": "0", "yes": "1"}
_SIXMONTH_ENZYMES = {"no": "0", "yes": "1"}
_SIXMONTH_STEMI = {"no": "0", "yes": "1"}

# 6-month death probability lookup table: alternating [lower_bound, probability, ...]
# Each pair means: if points > lower_bound and points <= next_lower_bound, use that probability
_SIXMONTH_DEATH_BOUND: list[float] = [
    6, 7, 27, 39, 48, 55, 60, 65, 69, 73, 76, 88,
    97, 104, 110, 115, 119, 123, 126, 129, 132, 134,
    137, 139, 141, 143, 146, 147, 149, 150, 152, 153,
    155, 156, 158, 159, 160, 162, 163, 174, 183, 191,
    200, 208, 219, 240,
]
_SIXMONTH_DEATH_PROB: list[float] = [
    0.002, 0.004, 0.004, 0.006, 0.008, 0.01, 0.012, 0.014,
    0.016, 0.018, 0.02, 0.03, 0.04, 0.05, 0.06, 0.07,
    0.08, 0.09, 0.10, 0.11, 0.12, 0.13, 0.14, 0.15,
    0.16, 0.17, 0.18, 0.19, 0.20, 0.21, 0.22, 0.23,
    0.24, 0.25, 0.26, 0.27, 0.28, 0.29, 0.30, 0.40,
    0.50, 0.60, 0.70, 0.80, 0.90, 0.99,
]
# Above 240 points: probability = 1.13


# ============================================================
# LOOKUP TABLES: 1-Year Death (Long Form - Spline)
# ============================================================

# Baseline survival rates
_S_ZERO_T = 0.9983577131  # Long form
_S_ZERO_T_SUBSTITUTED = 0.9994190637  # Substituted form

# Number of decimal places for intermediate rounding
_DECIMAL_PLACES = 12


# Age spline knot positions (in decades)
_A_A1 = 4.8165
_A_B1 = 6.6571
_A_C1 = 8.3095

# Pulse spline knot positions (in units of 30 bpm)
_P_A3 = 1.71
_P_B3 = 2.31
_P_C3 = 2.77
_P_D3 = 3.95

# SBP spline knot positions (in units of sbp / -20)
_S_A2 = -9.02
_S_B2 = -6.97
_S_C2 = -5.32

# Creatinine spline knot positions (mg/dL)
_C_A4 = 0.685
_C_B4 = 0.925
_C_C4 = 1.145
_C_D4 = 2.065


# ============================================================
# LOOKUP TABLES: 1-Year Death/MI (Long Form)
# ============================================================

_ONEYEAR_MI_AGE = {
    "29": "0.425633", "30": "0.44031", "31": "0.454987", "32": "0.469664",
    "33": "0.484341", "34": "0.499018", "35": "0.513695", "36": "0.528372",
    "37": "0.543049", "38": "0.557726", "39": "0.572403", "40": "0.58708",
    "41": "0.601757", "42": "0.616434", "43": "0.631111", "44": "0.645788",
    "45": "0.660465", "46": "0.675142", "47": "0.689819", "48": "0.704496",
    "49": "0.7191852", "50": "0.7339791", "51": "0.7490032", "52": "0.7643828",
    "53": "0.7802433", "54": "0.7967101", "55": "0.8139086", "56": "0.8319643",
    "57": "0.8510024", "58": "0.8711484", "59": "0.8925278", "60": "0.9152658",
    "61": "0.939488", "62": "0.9653197", "63": "0.9928863", "64": "1.0223132",
    "65": "1.0537258", "66": "1.0872495", "67": "1.1230062", "68": "1.1610029",
    "69": "1.2011081", "70": "1.2431822", "71": "1.2870853", "72": "1.332678",
    "73": "1.3798204", "74": "1.4283729", "75": "1.4781958", "76": "1.5291494",
    "77": "1.5810941", "78": "1.6338902", "79": "1.6873979", "80": "1.7414776",
    "81": "1.7959897", "82": "1.8507944", "83": "1.905752", "84": "1.9607402",
    "85": "2.0157283", "86": "2.0707165", "87": "2.1257047", "88": "2.1806929",
    "89": "2.2356811", "90": "2.2906693", "91": "2.3456574", "92": "2.4006456",
    "93": "2.4556338", "94": "2.510622", "95": "2.5656102", "96": "2.6205984",
    "97": "2.6755865", "98": "2.7305747", "99": "2.7855629", "100": "2.8405511",
}

_ONEYEAR_MI_PULSE = {
    "49": "0.06909", "59.5": "0.0916176", "74.5": "0.2734092",
    "84.5": "0.4685902", "94.5": "0.5750222", "104.5": "0.6017448",
    "119.5": "0.5650198", "139.5": "0.4958011", "174.5": "0.3746683",
    "200": "0.2864144",
}

_ONEYEAR_MI_BP = {
    "79": "0.6609103", "89.5": "0.529623", "104.5": "0.3420698",
    "114.5": "0.2178761", "124.5": "0.101392", "134.5": "0.0021112",
    "149.5": "-0.0967086", "169.5": "-0.1506446", "180": "-0.1617299",
}

_ONEYEAR_MI_CREATINE = {
    "0.195": "-0.0311318", "0.595": "-0.0949918", "0.995": "-0.0134909",
    "1.395": "0.4146596", "1.795": "0.5860543",
    "2.995": "0.7379644", "4.0": "0.8579377",
}

_ONEYEAR_MI_KILLIP = {"1": "0", "2": "0.53625", "3": "0.68594", "4": "1.15850"}
_ONEYEAR_MI_CARDIAC = {"no": "0", "yes": "0.67071"}
_ONEYEAR_MI_ENZYMES = {"no": "0", "yes": "0.22710"}
_ONEYEAR_MI_STEMI = {"no": "0", "yes": "0.32831"}
_ONEYEAR_MI_S_ZERO_T = 0.9865696068

# 1-Year Death/MI Substituted form
_ONEYEAR_SUBST_MI_AGE = {
    "29": "0.513068", "30": "0.53076", "31": "0.548452", "32": "0.566144",
    "33": "0.583836", "34": "0.601528", "35": "0.61922", "36": "0.636912",
    "37": "0.654604", "38": "0.672296", "39": "0.689988", "40": "0.70768",
    "41": "0.725372", "42": "0.743064", "43": "0.760756", "44": "0.778448",
    "45": "0.79614", "46": "0.813832", "47": "0.831524", "48": "0.849216",
    "49": "0.8669197", "50": "0.8847244", "51": "0.9027507", "52": "0.9211194",
    "53": "0.9399513", "54": "0.9593671", "55": "0.9794878", "56": "1.0004339",
    "57": "1.0223264", "58": "1.0452859", "59": "1.0694333", "60": "1.0948894",
    "61": "1.1217749", "62": "1.1502106", "63": "1.1803173", "64": "1.2122158",
    "65": "1.2460269", "66": "1.2818712", "67": "1.3198663", "68": "1.3600189",
    "69": "1.4022023", "70": "1.4462819", "71": "1.4921233", "72": "1.539592",
    "73": "1.5885533", "74": "1.6388727", "75": "1.6904158", "76": "1.7430479",
    "77": "1.7966346", "78": "1.8510413", "79": "1.9061334", "80": "1.9617764",
    "81": "2.0178359", "82": "2.0741772", "83": "2.1306658", "84": "2.1871838",
    "85": "2.2437019", "86": "2.3002199", "87": "2.3567379", "88": "2.413256",
    "89": "2.469774", "90": "2.526292", "91": "2.5828101", "92": "2.6393281",
    "93": "2.6958461", "94": "2.7523642", "95": "2.8088822", "96": "2.8654002",
    "97": "2.9219183", "98": "2.9784363", "99": "3.0349543", "100": "3.0914724",
}

_ONEYEAR_SUBST_MI_PULSE = {
    "49": "0.0504863", "59.5": "0.0699143", "74.5": "0.2646505",
    "84.5": "0.4814061", "94.5": "0.608825", "104.5": "0.655008",
    "119.5": "0.6460028", "139.5": "0.6133558", "174.5": "0.5562236",
    "200": "0.5145987",
}

_ONEYEAR_SUBST_MI_BP = {
    "79": "1.2166452", "89.5": "1.0395593", "104.5": "0.7865796",
    "114.5": "0.619228", "124.5": "0.4637959", "134.5": "0.3349614",
    "149.5": "0.2191705", "169.5": "0.1851043", "180": "0.1938601",
}

_ONEYEAR_SUBST_MI_RENAL = {"no": "0", "yes": "0.47766"}
_ONEYEAR_SUBST_MI_DIURETIC = {"no": "0", "yes": "0.53363"}
_ONEYEAR_SUBST_MI_CARDIAC = {"no": "0", "yes": "0.92949"}
_ONEYEAR_SUBST_MI_ENZYMES = {"no": "0", "yes": "0.25469"}
_ONEYEAR_SUBST_MI_STEMI = {"no": "0", "yes": "0.34746"}
_ONEYEAR_SUBST_MI_S_ZERO_T = 0.9919559302


# ============================================================
# LOOKUP TABLES: 3-Year Death (Long Form)
# ============================================================

_THREEYEAR_AGE = {
    "29": "1.767115", "30": "1.82805", "31": "1.888985", "32": "1.94992",
    "33": "2.010855", "34": "2.07179", "35": "2.132725", "36": "2.19366",
    "37": "2.254595", "38": "2.31553", "39": "2.376465", "40": "2.4374",
    "41": "2.498335", "42": "2.55927", "43": "2.620205", "44": "2.68114",
    "45": "2.742075", "46": "2.80301", "47": "2.863945", "48": "2.92488",
    "49": "2.985815", "50": "3.04675", "51": "3.107685", "52": "3.16862",
    "53": "3.229555", "54": "3.29049", "55": "3.351425", "56": "3.41236",
    "57": "3.473295", "58": "3.53423", "59": "3.595165", "60": "3.6561",
    "61": "3.717035", "62": "3.77797", "63": "3.838905", "64": "3.89984",
    "65": "3.960775", "66": "4.02171", "67": "4.082645", "68": "4.14358",
    "69": "4.204515", "70": "4.26545", "71": "4.326385", "72": "4.38732",
    "73": "4.448255", "74": "4.50919", "75": "4.570125", "76": "4.63106",
    "77": "4.691995", "78": "4.75293", "79": "4.813865", "80": "4.8748",
    "81": "4.935735", "82": "4.99667", "83": "5.057605", "84": "5.11854",
    "85": "5.179475", "86": "5.24041", "87": "5.301345", "88": "5.36228",
    "89": "5.423215", "90": "5.48415", "91": "5.545085", "92": "5.60602",
    "93": "5.666955", "94": "5.72789", "95": "5.788825", "96": "5.84976",
    "97": "5.910695", "98": "5.97163", "99": "6.032565", "100": "6.0935",
}

_THREEYEAR_PULSE = {
    "49": "-0.3933677", "59.5": "-0.4124267", "74.5": "-0.0754257",
    "84.5": "0.3396131", "94.5": "0.6204125", "104.5": "0.7338324",
    "119.5": "0.7313151", "139.5": "0.6404999", "174.5": "0.5199999",
    "200": "0.4400000",
}

_THREEYEAR_BP = {
    "79": "4.5186452", "89.5": "3.9359504", "104.5": "3.3671333",
    "114.5": "3.1024173", "124.5": "2.8777477", "134.5": "2.6501331",
    "149.5": "2.3521178", "169.5": "2.2909886", "180": "2.3824792",
}

_THREEYEAR_CREATINE = {
    "0.195": "-0.0542518", "0.595": "-0.1729918", "0.995": "-0.0449091",
    "1.395": "0.4313596", "1.795": "0.6200543",
    "2.995": "0.7779644", "4.0": "0.9079377",
}

_THREEYEAR_KILLIP = {"1": "0", "2": "0.52625", "3": "0.71094", "4": "1.13850"}
_THREEYEAR_CARDIAC = {"no": "0", "yes": "0.79071"}
_THREEYEAR_ENZYMES = {"no": "0", "yes": "0"}
_THREEYEAR_STEMI = {"no": "0", "yes": "0.41228"}
_THREEYEAR_S_ZERO_T = 0.9998715509

# 3-Year Death Substituted form
_THREEYEAR_SUBST_AGE = {
    "29": "1.710942", "30": "1.76994", "31": "1.828938", "32": "1.887936",
    "33": "1.946934", "34": "2.005932", "35": "2.06493", "36": "2.123928",
    "37": "2.182926", "38": "2.241924", "39": "2.300922", "40": "2.35992",
    "41": "2.418918", "42": "2.477916", "43": "2.536914", "44": "2.595912",
    "45": "2.65491", "46": "2.713908", "47": "2.772906", "48": "2.831904",
    "49": "2.890902", "50": "2.9499", "51": "3.008898", "52": "3.067896",
    "53": "3.126894", "54": "3.185892", "55": "3.24489", "56": "3.303888",
    "57": "3.362886", "58": "3.421884", "59": "3.480882", "60": "3.53988",
    "61": "3.598878", "62": "3.657876", "63": "3.716874", "64": "3.775872",
    "65": "3.83487", "66": "3.893868", "67": "3.952866", "68": "4.011864",
    "69": "4.070862", "70": "4.12986", "71": "4.188858", "72": "4.247856",
    "73": "4.306854", "74": "4.365852", "75": "4.42485", "76": "4.483848",
    "77": "4.542846", "78": "4.601844", "79": "4.660842", "80": "4.71984",
    "81": "4.778838", "82": "4.837836", "83": "4.896834", "84": "4.955832",
    "85": "5.01483", "86": "5.073828", "87": "5.132826", "88": "5.191824",
    "89": "5.250822", "90": "5.30982", "91": "5.368818", "92": "5.427816",
    "93": "5.486814", "94": "5.545812", "95": "5.60481", "96": "5.663808",
    "97": "5.722806", "98": "5.781804", "99": "5.840802", "100": "5.8998",
}

_THREEYEAR_SUBST_PULSE = {
    "49": "-0.1549543", "59.5": "-0.1704667", "74.5": "0.1507527",
    "84.5": "0.5491089", "94.5": "0.7759076", "104.5": "0.8453205",
    "119.5": "0.7977809", "139.5": "0.6944071", "174.5": "0.5135029",
    "200": "0.3817013",
}

_THREEYEAR_SUBST_BP = {
    "79": "4.5695482", "89.5": "3.9853504", "104.5": "3.4167333",
    "114.5": "3.1524173", "124.5": "2.9277477", "134.5": "2.7001331",
    "149.5": "2.4021178", "169.5": "2.3409886", "180": "2.4324792",
}

_THREEYEAR_SUBST_RENAL = {"no": "0", "yes": "0.69806"}
_THREEYEAR_SUBST_DIURETIC = {"no": "0", "yes": "0.68142"}
_THREEYEAR_SUBST_CARDIAC = {"no": "0", "yes": "1.17867"}
_THREEYEAR_SUBST_ENZYMES = {"no": "0", "yes": "0"}
_THREEYEAR_SUBST_STEMI = {"no": "0", "yes": "0.32912"}
_THREEYEAR_SUBST_S_ZERO_T = 0.9998961080


# ============================================================
# SPLINE HELPER FUNCTIONS (for 1-year mortality)
# ============================================================

def _round_dec(value: float, decimals: int) -> float:
    """Round a float to the given number of decimal places."""
    if decimals == 0:
        return round(value)
    multiplier = 10 ** decimals
    return round(value * multiplier) / multiplier


# --- Age spline ---
def _age_to_decades(age: float) -> float:
    return age / 10.0


def _age_f11(age_dec: float) -> float:
    return _round_dec((age_dec - _A_A1) ** 3, _DECIMAL_PLACES) if age_dec >= _A_A1 else 0.0


def _age_f12(age_dec: float) -> float:
    if age_dec >= _A_B1:
        return _round_dec((age_dec - _A_B1) ** 3 * (_A_C1 - _A_A1) / (_A_C1 - _A_B1), _DECIMAL_PLACES)
    return 0.0


def _age_f13(age_dec: float) -> float:
    if age_dec >= _A_C1:
        return _round_dec((age_dec - _A_C1) ** 3 * (_A_B1 - _A_A1) / (_A_C1 - _A_B1), _DECIMAL_PLACES)
    return 0.0


def _age_xbhat(age: float) -> float:
    age_dec = _age_to_decades(age)
    xbhat1 = _round_dec(age_dec * 0.41157, _DECIMAL_PLACES)
    x12_3 = _age_f11(age_dec) - _age_f12(age_dec) + _age_f13(age_dec)
    xbhat2 = _round_dec(x12_3 * 0.01290, _DECIMAL_PLACES)
    return _round_dec(xbhat1 + xbhat2, _DECIMAL_PLACES)


def _age_xbhat_substituted(age: float) -> float:
    age_dec = _age_to_decades(age)
    xbhat1 = _round_dec(age_dec * 0.44230, _DECIMAL_PLACES)
    x12_3 = _age_f11(age_dec) - _age_f12(age_dec) + _age_f13(age_dec)
    xbhat2 = _round_dec(x12_3 * 0.01231, _DECIMAL_PLACES)
    return _round_dec(xbhat1 + xbhat2, _DECIMAL_PLACES)


# --- Pulse spline ---
def _pulse_to_units(pulse: float) -> float:
    return _round_dec(pulse / 30.0, _DECIMAL_PLACES)


def _pulse_f31(p: float) -> float:
    return _round_dec((p - _P_A3) ** 3, _DECIMAL_PLACES) if p >= _P_A3 else 0.0


def _pulse_f32(p: float) -> float:
    if p >= _P_C3:
        return _round_dec((p - _P_C3) ** 3 * (_P_D3 - _P_A3) / (_P_D3 - _P_C3), _DECIMAL_PLACES)
    return 0.0


def _pulse_f33(p: float) -> float:
    if p >= _P_D3:
        return _round_dec((p - _P_D3) ** 3 * (_P_C3 - _P_A3) / (_P_D3 - _P_C3), _DECIMAL_PLACES)
    return 0.0


def _pulse_f34(p: float) -> float:
    return _round_dec((p - _P_B3) ** 3, _DECIMAL_PLACES) if p >= _P_B3 else 0.0


def _pulse_f35(p: float) -> float:
    if p >= _P_C3:
        return _round_dec((p - _P_C3) ** 3 * (_P_D3 - _P_B3) / (_P_D3 - _P_C3), _DECIMAL_PLACES)
    return 0.0


def _pulse_f36(p: float) -> float:
    if p >= _P_D3:
        return _round_dec((p - _P_D3) ** 3 * (_P_C3 - _P_B3) / (_P_D3 - _P_C3), _DECIMAL_PLACES)
    return 0.0


def _pulse_xbhat(pulse: float) -> float:
    p = _pulse_to_units(pulse)
    xbhat1 = _round_dec(p * 0.13138, _DECIMAL_PLACES)
    x32_4 = _pulse_f31(p) - _pulse_f32(p) + _pulse_f33(p)
    xbhat2 = _round_dec(x32_4 * 0.40176, _DECIMAL_PLACES)
    x33_4 = _pulse_f34(p) - _pulse_f35(p) + _pulse_f36(p)
    xbhat3 = _round_dec(x33_4 * -1.37249, _DECIMAL_PLACES)
    return _round_dec(xbhat1 + xbhat2 + xbhat3, _DECIMAL_PLACES)


def _pulse_xbhat_substituted(pulse: float) -> float:
    p = _pulse_to_units(pulse)
    xbhat1 = _round_dec(p * 0.16705, _DECIMAL_PLACES)
    x32_4 = _pulse_f31(p) - _pulse_f32(p) + _pulse_f33(p)
    xbhat2 = _round_dec(x32_4 * 0.43926, _DECIMAL_PLACES)
    x33_4 = _pulse_f34(p) - _pulse_f35(p) + _pulse_f36(p)
    xbhat3 = _round_dec(x33_4 * -1.48002, _DECIMAL_PLACES)
    return _round_dec(xbhat1 + xbhat2 + xbhat3, _DECIMAL_PLACES)


# --- SBP spline ---
def _sbp_to_units(sbp: float) -> float:
    return _round_dec(sbp / -20.0, _DECIMAL_PLACES)


def _sbp_f21(s: float) -> float:
    return _round_dec((s - _S_A2) ** 3, _DECIMAL_PLACES) if s >= _S_A2 else 0.0


def _sbp_f22(s: float) -> float:
    if s >= _S_B2:
        return _round_dec((s - _S_B2) ** 3 * (_S_C2 - _S_A2) / (_S_C2 - _S_B2), _DECIMAL_PLACES)
    return 0.0


def _sbp_f23(s: float) -> float:
    if s >= _S_C2:
        return _round_dec((s - _S_C2) ** 3 * (_S_B2 - _S_A2) / (_S_C2 - _S_B2), _DECIMAL_PLACES)
    return 0.0


def _sbp_xbhat(sbp: float) -> float:
    s = _sbp_to_units(sbp)
    xbhat1 = _round_dec(s * 0.08222, _DECIMAL_PLACES)
    x22_3 = _sbp_f21(s) - _sbp_f22(s) + _sbp_f23(s)
    xbhat2 = _round_dec(x22_3 * 0.01020, _DECIMAL_PLACES)
    return _round_dec(xbhat1 + xbhat2, _DECIMAL_PLACES)


def _sbp_xbhat_substituted(sbp: float) -> float:
    s = _sbp_to_units(sbp)
    xbhat1 = _round_dec(s * 0.02338, _DECIMAL_PLACES)
    x22_3 = _sbp_f21(s) - _sbp_f22(s) + _sbp_f23(s)
    xbhat2 = _round_dec(x22_3 * 0.01835, _DECIMAL_PLACES)
    return _round_dec(xbhat1 + xbhat2, _DECIMAL_PLACES)


# --- Creatinine spline ---
def _creatine_f41(c: float) -> float:
    return _round_dec((c - _C_A4) ** 3, _DECIMAL_PLACES) if c >= _C_A4 else 0.0


def _creatine_f42(c: float) -> float:
    if c >= _C_C4:
        return _round_dec((c - _C_C4) ** 3 * (_C_D4 - _C_A4) / (_C_D4 - _C_C4), _DECIMAL_PLACES)
    return 0.0


def _creatine_f43(c: float) -> float:
    if c >= _C_D4:
        return _round_dec((c - _C_D4) ** 3 * (_C_C4 - _C_A4) / (_C_D4 - _C_C4), _DECIMAL_PLACES)
    return 0.0


def _creatine_f44(c: float) -> float:
    return _round_dec((c - _C_B4) ** 3, _DECIMAL_PLACES) if c >= _C_B4 else 0.0


def _creatine_f45(c: float) -> float:
    if c >= _C_C4:
        return _round_dec((c - _C_C4) ** 3 * (_C_D4 - _C_B4) / (_C_D4 - _C_C4), _DECIMAL_PLACES)
    return 0.0


def _creatine_f46(c: float) -> float:
    if c >= _C_D4:
        return _round_dec((c - _C_D4) ** 3 * (_C_C4 - _C_B4) / (_C_D4 - _C_C4), _DECIMAL_PLACES)
    return 0.0


def _creatine_xbhat(creatinine: float) -> float:
    xbhat1 = _round_dec(creatinine * -0.51259, _DECIMAL_PLACES)
    x42_4 = _creatine_f41(creatinine) - _creatine_f42(creatinine) + _creatine_f43(creatinine)
    xbhat2 = _round_dec(x42_4 * 7.52634, _DECIMAL_PLACES)
    x43_4 = _creatine_f44(creatinine) - _creatine_f45(creatinine) + _creatine_f46(creatinine)
    xbhat3 = _round_dec(x43_4 * -18.23023, _DECIMAL_PLACES)
    return _round_dec(xbhat1 + xbhat2 + xbhat3, _DECIMAL_PLACES)


def _creatine_xbhat_substituted(renal_failure: bool) -> float:
    return 0.44469 if renal_failure else 0.0


# --- Killip class ---
_KILLIP_COEFFICIENTS = {1: 0.0, 2: 0.63827, 3: 0.85325, 4: 1.29372}


def _killip_xbhat(killip_class: int) -> float:
    return _KILLIP_COEFFICIENTS[killip_class]


def _killip_xbhat_substituted(diuretic_usage: bool) -> float:
    return 0.68008 if diuretic_usage else 0.0


# --- Cardiac arrest ---
def _cardiac_xbhat(cardiac_arrest: bool) -> float:
    return 0.87185 if cardiac_arrest else 0.0


def _cardiac_xbhat_substituted(cardiac_arrest: bool) -> float:
    return 1.18193 if cardiac_arrest else 0.0


# --- Enzymes ---
def _enzymes_xbhat(elevated: bool) -> float:
    return 0.37660 if elevated else 0.0


def _enzymes_xbhat_substituted(elevated: bool) -> float:
    return 0.39944 if elevated else 0.0


# --- ST deviation ---
def _stemi_xbhat(deviation: bool) -> float:
    return 0.44303 if deviation else 0.0


def _stemi_xbhat_substituted(deviation: bool) -> float:
    return 0.46524 if deviation else 0.0


# ============================================================
# 6-MONTH DEATH PROBABILITY LOOKUP
# ============================================================

def _six_month_death_probability(points: float) -> float:
    """Convert 6-month death points to probability using lookup table.
    
    The JS logic: if points <= bound[0], use prob[0].
    If points > bound[i] and points <= bound[i+1], use prob[i+1].
    If points > 240, return 1.13.
    """
    if points <= _SIXMONTH_DEATH_BOUND[0]:
        return _SIXMONTH_DEATH_PROB[0]
    
    for i in range(len(_SIXMONTH_DEATH_BOUND) - 1):
        if points <= _SIXMONTH_DEATH_BOUND[i + 1]:
            return _SIXMONTH_DEATH_PROB[i + 1]
    
    # points > 240
    return 1.13


# ============================================================
# OUTCOME CALCULATION FUNCTIONS
# ============================================================

def _calc_in_hospital_death(i: 'Grace2Input') -> float:
    """Calculate in-hospital mortality risk."""
    age_value = _interpolate(i.age, _INHOSPITAL_AGE)
    pulse_value = _interpolate(i.heart_rate, _INHOSPITAL_PULSE)
    bp_value = _interpolate(i.systolic_bp, _INHOSPITAL_BP)
    
    if i.creatinine is not None:
        creatinine_value = _interpolate(i.creatinine, _INHOSPITAL_CREATINE)
    else:
        creatinine_value = float(_INHOSPITAL_RENAL["yes" if i.renal_failure else "no"])
    
    if i.killip_class is not None:
        killip_value = float(_INHOSPITAL_KILLIP[str(i.killip_class)])
    else:
        killip_value = float(_INHOSPITAL_DIURETIC["yes" if i.diuretic_usage else "no"])
    
    cardiac_value = float(_INHOSPITAL_CARDIAC["yes" if i.cardiac_arrest else "no"])
    enzymes_value = float(_INHOSPITAL_ENZYMES["yes" if i.elevated_cardiac_enzymes else "no"])
    stemi_value = float(_INHOSPITAL_STEMI["yes" if i.st_segment_deviation else "no"])
    
    xbhat = (_INHOSPITAL_FIDDLE + age_value + pulse_value + bp_value +
             creatinine_value + cardiac_value + enzymes_value + stemi_value + killip_value)
    
    temp = math.exp(xbhat)
    return temp / (1.0 + temp)


def _six_month_death_points(i: 'Grace2Input') -> float:
    """The GRACE 2.0 6-month point total.

    Split out of `_calc_six_month_death` so the disclosure in `_compute` can say
    whether the `>90 -> 92` cap bit without re-deriving the number. The lookups and
    the weighted sum are the statements this function always had, in the same order.
    """
    age_value = _interpolate(i.age, _SIXMONTH_AGE)
    pulse_value = _interpolate(i.heart_rate, _SIXMONTH_PULSE)
    bp_value = _interpolate(i.systolic_bp, _SIXMONTH_BP)

    if i.creatinine is not None:
        creatinine_value = _interpolate(i.creatinine, _SIXMONTH_CREATINE)
    else:
        creatinine_value = float(_SIXMONTH_RENAL["yes" if i.renal_failure else "no"])

    if i.killip_class is not None:
        killip_value = float(_SIXMONTH_KILLIP[str(i.killip_class)])
    else:
        killip_value = float(_SIXMONTH_DIURETIC["yes" if i.diuretic_usage else "no"])

    cardiac_value = float(_SIXMONTH_CARDIAC["yes" if i.cardiac_arrest else "no"])
    enzymes_value = float(_SIXMONTH_ENZYMES["yes" if i.elevated_cardiac_enzymes else "no"])
    stemi_value = float(_SIXMONTH_STEMI["yes" if i.st_segment_deviation else "no"])

    points = (killip_value + bp_value + pulse_value + age_value +
              creatinine_value + (17 * stemi_value) + (13 * enzymes_value) + (30 * cardiac_value))
    return points


# The `>90 -> 92` cap, named so the disclosure and the arithmetic cannot drift.
# Design §19.1 defers whether the trigger should be 90 or 92; until the source is
# checked the behaviour is kept as written and reported.
_SIX_MONTH_CAP_TRIGGER = 90.0
_SIX_MONTH_CAP_VALUE = 92.0


def _six_month_death_uncapped(i: 'Grace2Input') -> float:
    """The 6-month percentage after the ×80/91 factor and before the cap.

    The three statements are the ones `_calc_six_month_death` has always run, in
    the same order, so this is the number the cap is applied to.
    """
    probability = _six_month_death_probability(_six_month_death_points(i))
    probability = probability * 100

    # Apply correction factor from JS: probability * (80 / 91)
    probability = probability * (80.0 / 91.0)
    return probability


def _calc_six_month_death(i: 'Grace2Input') -> float:
    """Calculate 6-month mortality risk."""
    probability = _six_month_death_uncapped(i)

    # Cap at 92%
    if probability > _SIX_MONTH_CAP_TRIGGER:
        probability = _SIX_MONTH_CAP_VALUE

    return probability


def _calc_one_year_death(i: 'Grace2Input') -> float:
    """Calculate 1-year mortality risk using spline functions."""
    use_substituted = (i.creatinine is None) or (i.killip_class is None)
    
    if use_substituted:
        xbhat_age = _age_xbhat_substituted(i.age)
        xbhat_pulse = _pulse_xbhat_substituted(i.heart_rate)
        xbhat_sbp = _sbp_xbhat_substituted(i.systolic_bp)
        xbhat_creatine = _creatine_xbhat_substituted(i.renal_failure or False)
        xbhat_cardiac = _cardiac_xbhat_substituted(i.cardiac_arrest)
        xbhat_enzymes = _enzymes_xbhat_substituted(i.elevated_cardiac_enzymes)
        xbhat_stemi = _stemi_xbhat_substituted(i.st_segment_deviation)
        xbhat_killip = _killip_xbhat_substituted(i.diuretic_usage or False)
        s_zero_t = _S_ZERO_T_SUBSTITUTED
    else:
        xbhat_age = _age_xbhat(i.age)
        xbhat_pulse = _pulse_xbhat(i.heart_rate)
        xbhat_sbp = _sbp_xbhat(i.systolic_bp)
        xbhat_creatine = _creatine_xbhat(i.creatinine)  # type: ignore[arg-type]
        xbhat_cardiac = _cardiac_xbhat(i.cardiac_arrest)
        xbhat_enzymes = _enzymes_xbhat(i.elevated_cardiac_enzymes)
        xbhat_stemi = _stemi_xbhat(i.st_segment_deviation)
        xbhat_killip = _killip_xbhat(i.killip_class)  # type: ignore[arg-type]
        s_zero_t = _S_ZERO_T
    
    xbhat = (xbhat_age + xbhat_pulse + xbhat_sbp + xbhat_creatine +
             xbhat_cardiac + xbhat_enzymes + xbhat_stemi + xbhat_killip)
    
    temp = math.exp(xbhat)
    temp2 = s_zero_t ** temp
    return 1.0 - temp2


def _calc_one_year_death_or_mi(i: 'Grace2Input') -> float:
    """Calculate 1-year mortality or MI risk."""
    use_substituted = (i.creatinine is None) or (i.killip_class is None)
    
    if use_substituted:
        age_value = _interpolate(i.age, _ONEYEAR_SUBST_MI_AGE)
        pulse_value = _interpolate(i.heart_rate, _ONEYEAR_SUBST_MI_PULSE)
        bp_value = _interpolate(i.systolic_bp, _ONEYEAR_SUBST_MI_BP)
        creatinine_value = float(_ONEYEAR_SUBST_MI_RENAL["yes" if i.renal_failure else "no"])
        killip_value = float(_ONEYEAR_SUBST_MI_DIURETIC["yes" if i.diuretic_usage else "no"])
        cardiac_value = float(_ONEYEAR_SUBST_MI_CARDIAC["yes" if i.cardiac_arrest else "no"])
        enzymes_value = float(_ONEYEAR_SUBST_MI_ENZYMES["yes" if i.elevated_cardiac_enzymes else "no"])
        stemi_value = float(_ONEYEAR_SUBST_MI_STEMI["yes" if i.st_segment_deviation else "no"])
        s_zero_t = _ONEYEAR_SUBST_MI_S_ZERO_T
    else:
        age_value = _interpolate(i.age, _ONEYEAR_MI_AGE)
        pulse_value = _interpolate(i.heart_rate, _ONEYEAR_MI_PULSE)
        bp_value = _interpolate(i.systolic_bp, _ONEYEAR_MI_BP)
        creatinine_value = _interpolate(i.creatinine, _ONEYEAR_MI_CREATINE) if i.creatinine is not None else 0.0
        killip_value = float(_ONEYEAR_MI_KILLIP[str(i.killip_class)]) if i.killip_class is not None else 0.0
        cardiac_value = float(_ONEYEAR_MI_CARDIAC["yes" if i.cardiac_arrest else "no"])
        enzymes_value = float(_ONEYEAR_MI_ENZYMES["yes" if i.elevated_cardiac_enzymes else "no"])
        stemi_value = float(_ONEYEAR_MI_STEMI["yes" if i.st_segment_deviation else "no"])
        s_zero_t = _ONEYEAR_MI_S_ZERO_T
    
    xbhat = age_value + pulse_value + bp_value + creatinine_value + cardiac_value + enzymes_value + stemi_value + killip_value
    
    temp = math.exp(xbhat)
    temp2 = s_zero_t ** temp
    return 1.0 - temp2


def _calc_three_year_death(i: 'Grace2Input') -> float:
    """Calculate 3-year mortality risk."""
    use_substituted = (i.creatinine is None) or (i.killip_class is None)
    
    if use_substituted:
        age_value = _interpolate(i.age, _THREEYEAR_SUBST_AGE)
        pulse_value = _interpolate(i.heart_rate, _THREEYEAR_SUBST_PULSE)
        bp_value = _interpolate(i.systolic_bp, _THREEYEAR_SUBST_BP)
        creatinine_value = float(_THREEYEAR_SUBST_RENAL["yes" if i.renal_failure else "no"])
        killip_value = float(_THREEYEAR_SUBST_DIURETIC["yes" if i.diuretic_usage else "no"])
        cardiac_value = float(_THREEYEAR_SUBST_CARDIAC["yes" if i.cardiac_arrest else "no"])
        enzymes_value = float(_THREEYEAR_SUBST_ENZYMES["yes" if i.elevated_cardiac_enzymes else "no"])
        stemi_value = float(_THREEYEAR_SUBST_STEMI["yes" if i.st_segment_deviation else "no"])
        s_zero_t = _THREEYEAR_SUBST_S_ZERO_T
    else:
        age_value = _interpolate(i.age, _THREEYEAR_AGE)
        pulse_value = _interpolate(i.heart_rate, _THREEYEAR_PULSE)
        bp_value = _interpolate(i.systolic_bp, _THREEYEAR_BP)
        creatinine_value = _interpolate(i.creatinine, _THREEYEAR_CREATINE) if i.creatinine is not None else 0.0
        killip_value = float(_THREEYEAR_KILLIP[str(i.killip_class)]) if i.killip_class is not None else 0.0
        cardiac_value = float(_THREEYEAR_CARDIAC["yes" if i.cardiac_arrest else "no"])
        enzymes_value = float(_THREEYEAR_ENZYMES["yes" if i.elevated_cardiac_enzymes else "no"])
        stemi_value = float(_THREEYEAR_STEMI["yes" if i.st_segment_deviation else "no"])
        s_zero_t = _THREEYEAR_S_ZERO_T
    
    xbhat = age_value + pulse_value + bp_value + creatinine_value + cardiac_value + enzymes_value + stemi_value + killip_value
    
    temp = math.exp(xbhat)
    temp2 = s_zero_t ** temp
    return 1.0 - temp2


# ============================================================
# INPUT MODEL
# ============================================================

class Grace2Input(CalculatorInput):
    """Input model for GRACE 2.0 ACS risk calculator.

    Predicts risk for patients with Acute Coronary Syndromes (ACS).
    Supports 5 outcomes: in_hospital_death, six_month_death, one_year_death,
    three_year_death, one_year_death_or_mi.

    Two calculation modes are supported:
    - Long form (preferred): when both creatinine and killip_class are provided
    - Substituted form: when either creatinine or killip_class is None,
      renal_failure and diuretic_usage are used as substitutes.
    """

    age: float = Field(
        ...,
        ge=18,
        le=120,
        title="Patient age",
        description="Patient age in years (18-120)",
        json_schema_extra={"units": "years"},
    )
    heart_rate: float = Field(
        ..., ge=20, le=300, title="Heart rate", description="Heart rate (pulse) in beats per minute (20-300)",
        json_schema_extra={"units": "beats/min"},
    )
    systolic_bp: float = Field(
        ..., ge=50, le=300, title="Systolic blood pressure", description="Systolic blood pressure in mmHg (50-300)",
        json_schema_extra={"units": "mmHg"},
    )
    creatinine: Optional[float] = Field(
        None,
        ge=0.1,
        le=20.0,
        title="Serum creatinine",
        description=(
            "Serum creatinine in mg/dL (0.1-20.0). "
            "If not provided, renal_failure must be used instead."
        ),
        json_schema_extra={"units": "mg/dL"},
    )
    killip_class: Optional[int] = Field(
        None,
        ge=1,
        le=4,
        title="Killip class",
        description=(
            "Killip class (1-4): "
            "1=no signs of heart failure, "
            "2=pulmonary rales (less than 50% lung fields), "
            "3=pulmonary edema (more than 50% lung fields), "
            "4=cardiogenic shock. "
            "If not provided, diuretic_usage must be used instead."
        ),
    )
    cardiac_arrest: bool = Field(
        ...,
        title="Cardiac arrest at admission",
        description="Cardiac arrest at admission (requires resuscitation)",
    )
    elevated_cardiac_enzymes: bool = Field(
        ...,
        title="Elevated cardiac enzymes",
        description="Elevated cardiac enzymes (troponin) on admission",
    )
    st_segment_deviation: bool = Field(
        ...,
        title="ST-segment deviation",
        description="ST-segment deviation on admission ECG",
    )
    renal_failure: Optional[bool] = Field(
        None,
        title="Renal failure",
        description=(
            "Renal failure (used only when creatinine is not provided). "
            "Set to True if patient has known renal failure."
        ),
    )
    diuretic_usage: Optional[bool] = Field(
        None,
        title="Diuretic usage",
        description=(
            "Diuretic usage (used only when killip_class is not provided). "
            "Set to True if patient is on diuretic therapy."
        ),
    )
    outcome: Annotated[Grace2Outcome, BeforeValidator(_normalize_outcome)] = Field(
        Grace2Outcome.ONE_YEAR_DEATH,
        title="Outcome",
        description=(
            "Outcome whose risk becomes the headline measure. One of: "
            "in_hospital_death, six_month_death, one_year_death, "
            "three_year_death, one_year_death_or_mi. All five risks are "
            "reported on every call, so this selects emphasis, not data."
        ),
    )

    # The allowed `outcome` values are the `Grace2Outcome` members, checked by
    # `_normalize_outcome` before any arithmetic; the hand-written `model_validator`
    # this field used to carry restated the same five strings and is gone.


# ============================================================
# CALCULATOR
# ============================================================

# ============================================================
# MEASURE DECLARATIONS (design §6.1, §10.2; plan Appendix A)
# ============================================================

# The labels are the five strings the module's unused `_OUTCOME_LABELS` table
# already carried; the table is gone and the labels now live on the declarations.
#
# Both ladders are stated on this measure's 2 dp grid, which is how GRACE 2.0's
# strict upper bounds survive without a special case (design §6.3): the published
# categories are `low <1% / 1-3% / >3%` in hospital and `low <3% / 3-8% / >8%` at
# six months, so `high` starts one grid step above the closed bound — 3.01 and
# 8.01 — and a reported 3.00 / 8.00 stays `intermediate`, exactly as the deleted
# `_RISK_LEVEL_THRESHOLDS` + `score <= high` test did.
#
# `bands=BandLadder(...)` on these two, while the three measures below carry
# `NoBandsPublished`, is the distinction design §6.1 draws, not an oversight: the
# unbanded trio are unbanded because *GRACE 2.0 itself* publishes no categories for
# them, whereas these two ladders are published — by the GRACE publications, not by
# ESC. No node in `ehad191` grades a GRACE mortality percentage, so `guideline.bands`
# names the ladders' source as `primary_publication` instead of leaving the state
# blank. Do not "fix" these two into `NoBandsPublished`: it would contradict the
# scheme they are lifted from and would silently drop a ladder callers band on.

DEATH_RISK_IN_HOSPITAL = MeasureSpec(
    key="death_risk_in_hospital",
    label="In-hospital mortality",
    unit="percent",
    direction="higher_is_worse",
    horizon="in_hospital",
    outcome="in_hospital_death",
    precision=2,
    bands=BandLadder(
        bands=[
            Band(slug="low", at_least=None),
            Band(slug="intermediate", at_least=1.0),
            Band(slug="high", at_least=3.01),
        ]
    ),
)

# Same provenance as `death_risk_in_hospital`: an external published ladder, so a
# `BandLadder` here and not `NoBandsPublished` — see the note above that measure.
DEATH_RISK_6M = MeasureSpec(
    key="death_risk_6m",
    label="6-month mortality",
    unit="percent",
    direction="higher_is_worse",
    horizon="6m",
    outcome="six_month_death",
    precision=2,
    bands=BandLadder(
        bands=[
            Band(slug="low", at_least=None),
            Band(slug="intermediate", at_least=3.0),
            Band(slug="high", at_least=8.01),
        ]
    ),
)

# One reason for all three, so the base emits one standing warning naming all
# three keys rather than three warnings (design §6.6). It states the published
# fact this module already encoded by leaving those outcomes out of
# `_RISK_LEVEL_THRESHOLDS`: GRACE 2.0 names risk categories for in-hospital and
# six-month mortality only.
_NO_BANDS_REASON = (
    "GRACE 2.0 publishes low / intermediate / high risk categories for "
    "in-hospital and 6-month mortality only"
)

DEATH_RISK_1Y = MeasureSpec(
    key="death_risk_1y",
    label="1-year mortality",
    unit="percent",
    direction="higher_is_worse",
    horizon="1y",
    outcome="one_year_death",
    precision=2,
    bands=NoBandsPublished(_NO_BANDS_REASON),
)

DEATH_RISK_3Y = MeasureSpec(
    key="death_risk_3y",
    label="3-year mortality",
    unit="percent",
    direction="higher_is_worse",
    horizon="3y",
    outcome="three_year_death",
    precision=2,
    bands=NoBandsPublished(_NO_BANDS_REASON),
)

DEATH_OR_MI_RISK_1Y = MeasureSpec(
    key="death_or_mi_risk_1y",
    label="1-year mortality or MI",
    unit="percent",
    direction="higher_is_worse",
    horizon="1y",
    outcome="one_year_death_or_mi",
    precision=2,
    bands=NoBandsPublished(_NO_BANDS_REASON),
)


# Map outcome -> calculation function
_OUTCOME_CALCULATORS: Dict[Grace2Outcome, Callable[[Grace2Input], float]] = {
    Grace2Outcome.IN_HOSPITAL_DEATH: _calc_in_hospital_death,
    Grace2Outcome.SIX_MONTH_DEATH: _calc_six_month_death,
    Grace2Outcome.ONE_YEAR_DEATH: _calc_one_year_death,
    Grace2Outcome.THREE_YEAR_DEATH: _calc_three_year_death,
    Grace2Outcome.ONE_YEAR_DEATH_OR_MI: _calc_one_year_death_or_mi,
}

# The five measures in declaration order, each with the outcome that names it.
# `_compute` walks this, so a measure can no longer be reachable only through the
# `outcome` selector.
_OUTCOME_MEASURES: Tuple[Tuple[Grace2Outcome, str], ...] = (
    (Grace2Outcome.IN_HOSPITAL_DEATH, "death_risk_in_hospital"),
    (Grace2Outcome.SIX_MONTH_DEATH, "death_risk_6m"),
    (Grace2Outcome.ONE_YEAR_DEATH, "death_risk_1y"),
    (Grace2Outcome.THREE_YEAR_DEATH, "death_risk_3y"),
    (Grace2Outcome.ONE_YEAR_DEATH_OR_MI, "death_or_mi_risk_1y"),
)

# outcome selector -> the measure it makes the headline (design §5.1).
_HEADLINE_BY_OUTCOME: Dict[Grace2Outcome, str] = {
    outcome: key for outcome, key in _OUTCOME_MEASURES
}

# Design §5: the long form reads creatinine and Killip class in all five outcome
# models, so a supplied `renal_failure` or `diuretic_usage` changes nothing on
# any outcome. Naming them in `Computation.ignored_fields` is what makes the
# ledger say `ignored` and the base emit the `predictor_ignored` warning; one
# shared reason makes that warning name both fields in one sentence (§6.6).
_SUBSTITUTE_FIELDS = ("renal_failure", "diuretic_usage")
_LONG_FORM_IGNORED_REASON = (
    "serum creatinine and Killip class are both supplied, so the long form was "
    "used and the renal failure and diuretic usage substitutes were not read"
)


def _headline_for(p: Grace2Input) -> str:
    """The measure the `outcome` selector points at; the other four stay in scores[]."""
    return _HEADLINE_BY_OUTCOME[p.outcome]


class Grace2Calculator(BaseCalculator[Grace2Input]):
    """GRACE 2.0 ACS risk calculator.

    Estimates risk for patients with Acute Coronary Syndromes (ACS). Reports all
    5 outcomes as measures:
      - In-hospital mortality
      - 6-month mortality
      - 1-year mortality
      - 3-year mortality
      - 1-year mortality or MI (combined)

    Uses age, heart rate, systolic BP, creatinine (or renal_failure),
    Killip class (or diuretic_usage), cardiac arrest, elevated enzymes,
    and ST-segment deviation.
    """

    # Verification pass of 2026-12-24, taken because the 2026-10-14 audit recorded
    # its own negative as provisional (§7). Trail: every node's content in all 42
    # loaded episodes scanned for the token `GRACE` — the episode's 26 tables
    # (`T1`-`T9`, `ILT1`-`ILT17`) and 20 figures included, since the search index
    # does not carry table footnotes and each hit's node was then read in full.
    # `ehad191` names GRACE in 11 nodes: `chk_084_02_b3e5296c` endorses the score
    # for risk assessment with no class attached, `chk_084_05_fe0d0e8f` notes that
    # creatinine and eGFR are its components, `tbl_ehad191-T5` grades the >140
    # criterion, `fig_ehad191-f8` prints it in the NSTE-ACS algorithm's "High risk"
    # tier, and the remaining seven (the Sec 5.2 and Sec 8.2.2 sections and their
    # prose chunks) repeat that threshold or discuss the trials around it. Outside
    # this episode only four other episodes mention GRACE at all — `ehad192`,
    # `ehag098`, `ehx393`, `ehy394` — and every mention that carries a number keys
    # a *score* threshold to the timing of an invasive strategy (`ehy394-f4` bands
    # the score itself: ">109 and <140" = intermediate risk, invasive within 72 h;
    # `ehx393` names the score only for risk assessment and outcome adjustment).
    # Nowhere in the corpus does a node print a GRACE mortality percentage
    # category.
    #
    # `tbl_ehad191-T5` read directly, both sides of the change table: the 2017/2020
    # column is "An early invasive strategy within 24 h is recommended in patients
    # with any of the following high-risk criteria: ... GRACE risk score >140" with
    # Class I, Level A; the 2023 column is "should be considered ... at least one of
    # the following high-risk criteria" with **Class IIa, Level A** — the class the
    # field used to quote. `chk_084_02_b3e5296c` therefore stays the only
    # `definition` anchor, ungraded, and `bands` now states what the search found
    # instead of staying null: two band ladders with no named source were the worst
    # citation state in the corpus (audit §4), so the ladders are attributed to
    # `primary_publication` in prose the caller reads.
    #
    # The >140 rule cannot hang off any measure as an `Action`: it is keyed to the
    # GRACE points score, and this calculator emits five outcome probabilities and
    # never that score. `guideline.recommendation` cites it, and the same rule is
    # restated in `description`, which is where a caller choosing this calculator
    # reads it before any result comes back.
    guideline = Guideline(
        episode="ehad191",
        definition=(
            "chk_084_02_b3e5296c (Sec 8.2.2 Risk assessment: the GRACE risk score "
            "'offers the best discriminative performance and is therefore "
            "recommended for risk assessment' — an endorsement with no class "
            "attached; the GRACE 2.0 coefficients come from primary_publication, "
            "not from this guideline)"
        ),
        bands=(
            "No node in the loaded corpus publishes GRACE 2.0 risk categories. "
            "What the guideline does grade numerically is the score: "
            "tbl_ehad191-T5 (2023 column; Class IIa, Level A) lists 'GRACE risk "
            "score >140' among the high-risk criteria for an early invasive "
            "strategy, and fig_ehad191-f8 prints the same criterion in its own "
            "wording, 'GRACE score >140'. The grade in T5 belongs to the change "
            "table's 2023 column: the live Recommendation Table 4 rows never name "
            "the score, so no current ehad191 row grades it. Either way the "
            "criterion is the score, never a mortality percentage. The low / "
            "intermediate / high ladders on "
            "death_risk_in_hospital and death_risk_6m therefore come from the "
            "GRACE 2.0 publications named in primary_publication, not from this "
            "guideline"
        ),
        recommendation=(
            "tbl_ehad191-T5 (2023 column; Class IIa, Level A: early invasive "
            "strategy within 24 h when the GRACE risk score is >140 — the table "
            "is the guideline's 'Revised recommendations' change table, and the "
            "2017/2020 column beside it carries a different class; the same "
            "threshold is printed in fig_ehad191-f8, the NSTE-ACS algorithm). No "
            "class is assigned to the score itself, and the recommendation is "
            "keyed to the score, not to these percentage measures"
        ),
        # The coefficients are GRACE 2.0's, derived and externally validated in the
        # paper below; the registry's calculator page (outcomes-umassmed.org/grace)
        # is where the tool is hosted, and its terms are recorded in
        # `core/usage_terms.py`, not here.
        primary_publication=(
            "Fox KA, Fitzgerald G, Puymirat E, et al. Should patients with acute "
            "coronary disease be stratified for management according to their risk? "
            "Derivation, external validation and outcomes using the updated GRACE "
            "risk score. BMJ Open 2014;4(2):e004425. doi:10.1136/bmjopen-2013-004425. "
            "PMID 24561498."
        ),
    )
    measures = (
        DEATH_RISK_IN_HOSPITAL,
        DEATH_RISK_6M,
        DEATH_RISK_1Y,
        DEATH_RISK_3Y,
        DEATH_OR_MI_RISK_1Y,
    )
    # `staticmethod` because a function stored on the class is a descriptor: the
    # base's `self.headline(validated)` would bind `self` and pass it first.
    headline = staticmethod(_headline_for)

    @property
    def name(self) -> str:
        return "grace2"

    @property
    def description(self) -> str:
        return (
            "GRACE 2.0 (Global Registry of Acute Coronary Events) estimates risk "
            "for patients with Acute Coronary Syndromes (ACS). "
            "Reports 5 outcomes: in_hospital_death, six_month_death, "
            "one_year_death, three_year_death, one_year_death_or_mi. "
            "Uses age, heart rate, systolic BP, creatinine (or renal_failure), "
            "Killip class (or diuretic_usage), cardiac arrest, elevated enzymes, "
            "and ST-segment deviation. The 2023 ESC acute coronary syndromes "
            "guideline grades one GRACE rule, and it is keyed to the score rather "
            "than to these percentages: an early invasive strategy within 24 h "
            "should be considered when the GRACE risk score exceeds 140 "
            "(Class IIa, Level A). This calculator emits the five outcome "
            "probabilities, not the GRACE points score, so that rule is stated "
            "here rather than attached to a measure."
        )

    def get_input_model(self) -> type[Grace2Input]:
        return Grace2Input

    def _compute(self, validated_input: Grace2Input) -> Computation:
        """Compute all five GRACE 2.0 outcome risks from validated input.

        The arithmetic is untouched by the migration: the same five outcome
        functions, the same `× 100` for the four outcomes that return a
        probability, the same `max(0.0, ...)` floor. What leaves is the
        `round(..., 2)` — the base rounds to each measure's declared precision,
        which is the same 2 dp — and the `_get_risk_level` branch (design §10.1).
        """
        i = validated_input
        values: Dict[str, float] = {}
        floored: list[str] = []

        for outcome, key in _OUTCOME_MEASURES:
            risk = _OUTCOME_CALCULATORS[outcome](i)

            # Convert to percentage
            if outcome is Grace2Outcome.SIX_MONTH_DEATH:
                # _calc_six_month_death already returns percentage
                risk_percent = risk
            else:
                # Other outcomes return probability [0, 1]
                risk_percent = risk * 100

            # Ensure non-negative
            if risk_percent < 0.0:
                floored.append(key)
            risk_percent = max(0.0, risk_percent)
            values[key] = risk_percent

        assumptions = self._six_month_disclosures(i)
        assumptions.extend(self._floor_disclosures(floored))
        assumptions.extend(self._outcome_assumption(i))
        return Computation(
            values=values,
            assumptions=assumptions,
            ignored_fields=self._ignored_substitutes(i),
        )

    @staticmethod
    def _ignored_substitutes(p: Grace2Input) -> list[IgnoredField]:
        """The substitutes a long-form call does not read.

        Every outcome model branches the same way: with `creatinine` and
        `killip_class` both supplied, all five take the long-form branch and
        neither `renal_failure` nor `diuretic_usage` is read. On any mixed or
        substituted call each supplied field feeds at least one outcome, so
        there is nothing to disclose. Naming both fields whenever the long form
        runs is safe: the base drops the name of a field that was never
        supplied (design §5), as `score2_hf` does for its type 2 diabetes
        details.
        """
        if p.creatinine is None or p.killip_class is None:
            return []
        return [
            IgnoredField(field=field, reason=_LONG_FORM_IGNORED_REASON)
            for field in _SUBSTITUTE_FIELDS
        ]

    @staticmethod
    def _six_month_disclosures(p: Grace2Input) -> list[Assumption]:
        """Disclose the `× 80/91` factor and, when it bites, the `>90 -> 92` cap.

        Design §9.3 requires both and design §19.1 leaves both undecided, so the
        numbers are reported as they are computed and the reason text says the
        source check is outstanding. The factor is applied on every 6-month call,
        so it is disclosed on every call; the cap is disclosed only when the
        uncapped value actually passes the trigger.
        """
        assumptions = [
            Assumption(
                kind="applied_factor",
                field="death_risk_6m",
                value="80/91",
                reason=(
                    "'death_risk_6m' is the GRACE 2.0 six-month probability "
                    "multiplied by 80/91, the correction the reference "
                    "implementation applies; its publication basis is unverified "
                    "(design §19.1)."
                ),
            )
        ]

        uncapped = _six_month_death_uncapped(p)
        if uncapped > _SIX_MONTH_CAP_TRIGGER:
            assumptions.append(
                Assumption(
                    kind="result_clamped",
                    field="death_risk_6m",
                    value=_SIX_MONTH_CAP_VALUE,
                    reason=(
                        f"the 6-month risk after the 80/91 factor was {uncapped:.2f}%, "
                        "above 90, so it was set to 92%: the module comment says "
                        "'Cap at 92%' while the condition triggers at 90, and design "
                        "§19.1 defers which of the two is intended."
                    ),
                )
            )
        return assumptions

    @staticmethod
    def _floor_disclosures(keys: list[str]) -> list[Assumption]:
        """Disclose the `max(0.0, risk_percent)` floor when it bites (design §9.3).

        Unreachable for every input the model accepts — each path is a logistic or
        a `1 - S(t)` survival complement — so in practice this returns nothing.
        """
        return [
            Assumption(
                kind="result_clamped",
                field=key,
                value=0.0,
                reason=(
                    f"'{key}' came out of the model below 0% and was floored to 0 "
                    "by the module's non-negative guard."
                ),
            )
            for key in keys
        ]

    @staticmethod
    def _outcome_assumption(p: Grace2Input) -> list[Assumption]:
        """Record that the caller did not choose an outcome (design §9.1, §9.3).

        Nothing is hidden by the default — all five measures come back — but the
        default does decide which one the `headline` points at.
        """
        if "outcome" in p.model_fields_set:
            return []
        return [
            Assumption(
                kind="defaulted_selector",
                field="outcome",
                value=p.outcome.value,
                reason=(
                    "'outcome' was not supplied, so 'death_risk_1y' is the "
                    "headline measure; all five outcome risks are reported "
                    "either way."
                ),
            )
        ]
