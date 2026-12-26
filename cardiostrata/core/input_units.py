"""The registered vocabulary of input-field `units` declarations (design §12).

An input field that takes a physical quantity states its unit twice: once in prose
(`"Systolic blood pressure in mmHg"`) and once as machine-readable metadata
(`json_schema_extra={"units": "mmHg"}`), so an agent can convert a value it holds in
another convention before calling. The metadata value must be a member of this set.

The vocabulary is closed for the same reason `WARNING_CODES` is: the corpus already
drifts in prose — `mmHg` against `mm Hg`, `percent` against `%`, `kg/m2` against
`kg/m²`, `metres` against `meters` — and a free-form string would multiply that drift
into a second, machine-readable copy of it. One canonical spelling per unit, recorded
here once. `tests/test_contract_envelope.py` rejects a non-member by naming the value
and this set, exactly as it rejects an unregistered warning code; the check is the
contract suite's job rather than the input model's, following the Task 1 precedent
for `Warning.code`.

These are input units and are not the output `Unit` Literal in `core/envelope.py`
(`percent`, `points`, `years`, `ratio`), which describes measures. A measure's unit is
one of four contract shapes; an input's unit is whatever the guideline's own
measurement is, so the two vocabularies do not merge.

Spelling rules, so a new entry is added the same way every time: ASCII only, so
`kg/m2` rather than `kg/m²` and `x10^9/L` rather than `×10⁹/L`; the unit as the
guideline prints it, so `mL/min/1.73 m2` keeps its eGFR normalisation body and
`beats/min` is written out rather than abbreviated to `bpm`; and a compound unit is
one string, so the TAPSE/sPAP ratio is `mm/mmHg`.
"""

INPUT_UNITS: frozenset[str] = frozenset(
    {
        # Time and age.
        "years",
        "minutes",
        # Pressure and length.
        "mmHg",
        "mm",
        "mm/mmHg",
        "metres",
        # Rates.
        "beats/min",
        "breaths/min",
        # Temperature and electrical time.
        "degrees_celsius",
        "ms",
        # Concentrations and counts, by analyte convention rather than one generic
        # mass/volume: creatinine runs mg/dL against umol/L, NT-proBNP pg/mL against
        # ng/L, and the haematology counts carry their own multiplier.
        "mg/dL",
        "mg/L",
        "g/dL",
        "mmol/L",
        "mmol/mol",
        "umol/L",
        "pg/mL",
        "ng/L",
        "x10^9/L",
        "x10^3/uL",
        # Volume, index and ratio forms.
        "cm2",
        "kg/m2",
        "mL/min",
        "mL/min/1.73 m2",
        "mL/m2",
        "L/min/m2",
        "mL/min/kg",
        # Dimensionless but stated, because the prose says "percent" and a caller
        # holding a fraction must know which one the model expects.
        "percent",
    }
)
