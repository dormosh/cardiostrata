<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset=".github/assets/logo-dark.svg">
    <img src=".github/assets/logo-light.svg" width="420" alt="CardioStrata — stacked risk strata">
  </picture>
</p>
<h1 align="center">CardioStrata</h1>

<p align="center">
  <a href="https://www.python.org/downloads/" alt="Python 3.12+"><img src="https://img.shields.io/badge/python-3.12%2B-blue"></a>
  <a href="LICENSE" alt="MIT License"><img src="https://img.shields.io/badge/license-MIT-green"></a>
  <a href="https://github.com/dormosh/cardiostrata/releases" alt="release 0.1.0"><img src="https://img.shields.io/badge/release-0.1.0-informational"></a>
  <a href="CALCULATORS.md" alt="calculator reference"><img src="https://img.shields.io/badge/docs-calculator%20reference-lightgrey"></a>
</p>

<p align="center">
  Published cardiovascular risk calculators exposed as deterministic, auditable
  AI-accessible tools through the <a href="https://modelcontextprotocol.io/">Model Context Protocol</a>.
</p>

<p align="center">
  Where a guideline grades the use of an instrument, the grade ships as data:<br>
  <strong>33 calculators — 9 carrying that grade as data in the payload.</strong>
</p>

<p align="center">
  LLMs extract clinical variables. CardioStrata validates the inputs and computes the
  score using published algorithms.
</p>

---

## What is CardioStrata?

A language model can read a clinic note and name the variables a risk score needs. It
cannot compute the score: arithmetic in token space is approximation, and a risk number is
where approximation stops being harmless. So the work is split. The model extracts;
CardioStrata validates every input against a Pydantic model, computes with the published
coefficients and cut-offs, and returns a structured result.

Each result states which guideline edition and which printed table or figure its bands and
grades come from, every input it was built on, anything the calculator decided on the
caller's behalf, and any warning that qualifies the number. A reviewer can check a score
against its source without re-running anything, and a result stored today can be
re-interpreted in three years because the payload says which text produced it.

The instruments are the published ones — SCORE2 and its variants, CHA2DS2-VASc and
CHA2DS2-VA, HAS-BLED, GRACE 2.0, PESI and sPESI, the Geneva rules, the ESC/ERS pulmonary
arterial hypertension strata, REVEAL, EuroSCORE II, RCRI, QRISK3, PREVENT, Khorana and the
rest. [CALCULATORS.md](CALCULATORS.md) is the catalog.

## Key features

| Feature | What it means in a payload |
|---|---|
| 33 cardiovascular risk calculators | three MCP tools, one result envelope for all of them |
| Deterministic calculation | the same inputs produce the same numbers; the arithmetic is the published algorithm, not a model's estimate |
| Pydantic input validation | typed fields, ranges, units, enums; an unknown parameter key is an error, never a quiet omission |
| Guideline references | `guideline.*` names the edition and the table, figure or section the claim comes from |
| Recommendation grades | where the source prints one, `clazz` and `level` travel with the action; where it prints none, none is invented |
| Machine-readable clinical actions | `scores[].actions[]` where a guideline publishes an action ladder, keyed to a threshold, not to a band |
| Input-level audit | `variables[]`: one row per input, the value as supplied and as used, and its state |
| Assumptions and warnings | closed vocabularies — which band ladder was chosen, which variable was imputed, which instrument a later guideline superseded |
| Result provenance | contract version, package version and the guideline-index digest that produced the citations |
| Calculator usage terms | `usage_terms` per calculator: who holds rights to the instrument and what their published terms say |

> Deterministic computation removes the arithmetic error, not the extraction error. If the
> model reads `age 67` from a note that says 76, this tool computes 67 correctly and
> reports it back. That is what `variables[]` is for — every number the score used, as
> supplied and as used, on one page, so the extraction can be checked.

## Available calculators

33 calculators, grouped by clinical setting. [CALCULATORS.md](CALCULATORS.md) carries the
full reference per score — the development paper with its PMID, the ESC guideline edition
behind it, the printed table or figure that grades it, the class and level as printed, the
band cut-offs and where they come from, the outcome and horizon, and which inputs are
required versus defaulted or imputed — organised by guideline area rather than by setting.

| Category | Calculators |
|---|---|
| Cardiovascular disease prevention | `score2`, `score2_op`, `score2_diabetes`, `score2_hf`, `smart`, `smart2`, `smart2_hf`, `prevent_cvd_base10y`, `framingham_hard_chd`, `qrisk3` |
| Heart-failure prognosis | `life_hf`, `life_preserved` |
| Arrhythmias | `cha2ds2_va`, `cha2ds2_vasc`, `has_bled` |
| Acute cardiovascular care | `grace2`, `dapt`, `precise_dapt`, `pesi`, `spesi`, `geneva` |
| Perioperative risk | `euroscore_ii`, `rcri` |
| Pulmonary hypertension | `pah_risk_3strata`, `pah_risk_4strata`, `reveal2`, `reveal2_lite` |
| Inherited cardiomyopathies and arrhythmias | `hcm_risk_scd`, `lmna_risk_vta`, `pln_risk`, `lqts_diagnostic_score` |
| Exercise testing | `duke_treadmill` |
| Cancer-associated thrombosis | `khorana` |

Not every instrument has an ESC recommendation class attached to its use, and not every
measure returns machine-readable actions: `CALCULATORS.md` states the standing and the
grade per score, and a result states what it does and does not carry.

## Quick Start

Python 3.12 or newer, two version-bounded runtime dependencies (`fastmcp`, `pydantic`).
The citation data ships inside the package: no corpus server, no API keys, no network at
runtime. There is no PyPI release yet, so install from the repository.

```bash
git clone https://github.com/dormosh/cardiostrata.git
cd cardiostrata
pip install .
cardiostrata                 # streamable-HTTP on http://127.0.0.1:8000/mcp
```

Development install and the test suite:

```bash
pip install -e ".[dev]"
pytest tests/ -q
```

The default bind address is loopback. `cardiostrata --stdio` serves over the client's
pipes with no socket at all; `--host`/`--port` bind somewhere else deliberately, and that
is a deployment decision you own — see Privacy & security below.

## MCP integration

The server speaks **streamable-HTTP**; start it, then point the client at it. Claude
Desktop, in `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "cardiostrata": {
      "type": "http",
      "url": "http://127.0.0.1:8000/mcp"
    }
  }
}
```

Cursor and VS Code take the same URL in their MCP settings (`mcp.json`). A stdio client
spawns the console script and owns the process, so nothing listens on a port:

```json
{
  "mcpServers": {
    "cardiostrata": {
      "command": "cardiostrata",
      "args": ["--stdio"]
    }
  }
}
```

## Usage example

```text
You:   Calculate CHA2DS2-VASc for a 67-year-old female with hypertension and diabetes.

Tool:  calculate("cha2ds2_vasc", {age: 67, sex: "female", hypertension: true,
                                  diabetes: true, congestive_heart_failure: false,
                                  stroke_tia_thromboembolism: false,
                                  vascular_disease: false})

Result (excerpt of the envelope the tool returned — API.md has the whole payload):
  score                stroke_risk_points = 4.0 points, higher_is_worse
  band                 high          (ladder: low < 2 ≤ moderate < 3 ≤ high, keyed by sex)
  actions crossed      ≥2  oral anticoagulation should be considered   Class IIa, Level B
                       ≥3  oral anticoagulation is recommended          Class I, Level A
  guideline            2020 ESC AF Guidelines — Table 8 (definition), Table 29 (recommendations)
  warning              instrument_superseded — the 2024 AF guideline replaced CHA2DS2-VASc
                       with the sex-neutral CHA2DS2-VA, implemented as `cha2ds2_va`
  assumption           ladder_selected — the female ladder, keyed by the `sex` input
  built on             7 variables, all supplied: nothing defaulted, imputed or discarded
```

Those grades are the 2020 guideline's text, which is why the warning travels with them:
the 2024 ESC atrial fibrillation guideline replaced this score with the sex-neutral
CHA2DS2-VA, and `cha2ds2_va` implements that one.

Everything above is the calculator's output. The sentence a chat client wraps around it is
the model's. Check `variables[]` for what the score was actually built on, and read
`assumptions[]` and `warnings[]` as part of the result rather than as footnotes.

## API overview

| Tool | Purpose |
|---|---|
| `list_calculators` | Discover available calculators and their usage terms |
| `get_calculator_schema` | Retrieve calculator input/output schemas |
| `calculate` | Execute a deterministic calculation |

Every `calculate` call returns one envelope (fields elided; [API.md](API.md)
carries a real one, byte-for-byte from a live call):

```json
{
  "calculator_id": "cha2ds2_vasc",
  "provenance": {},
  "guideline": {},
  "headline": "stroke_risk_points",
  "scores": [],
  "variables": [],
  "audit": null,
  "assumptions": [],
  "warnings": []
}
```

| Field | Purpose |
|---|---|
| `provenance` | which contract, release and guideline index produced this number |
| `guideline` | edition and the printed table, figure or section each claim rests on, plus the development paper |
| `scores[]` | one self-describing entry per measure: value, unit, direction, horizon, band and its ladder, graded actions, interpretation |
| `variables[]` | the resolved-variable ledger — `supplied`, `defaulted`, `imputed`, `not_supplied`, `ignored` |
| `audit` | calculator-specific grading detail, or `null` when there is none to add |
| `assumptions[]` / `warnings[]` | what the calculator decided, and what qualifies the result |

A failure is a payload, not an exception: `{"ok": false, "error": {"code": …}}` with one of
`unknown_calculator`, `invalid_input`, `calculator_defect`, `internal_error`.
[API.md](API.md) holds the request framing, one envelope rendered in full from a
live call, what a partial input set does to the ledger and the audit block, and the rule
that separates `null` from `[]`.

## Privacy & security

- **Local calculation.** Calculations run where you run them; the default bind address is
  loopback and `--stdio` opens no socket.
- **Stateless.** No database, no files, no log of the parameters the server is handed.
- **No outbound calls at runtime** — the citation data ships inside the package.
- **No API keys** — zero credentials to manage.
- **No built-in authentication, TLS or rate limiting.** If you bind the server to a
  routable address, put a reverse proxy with TLS and authentication in front of it and
  keep the upstream on loopback.

Local execution does not make patient data safe by itself. Anything you put in front of
this tool — an LLM host, a proxy access log, a tracing layer — can retain what you send, so
treat every request payload as identifiable health data and send the minimum a score needs:
an integer age rather than a date of birth, a range rather than an exact measurement where
the score accepts one.

**Support and reporting.** Only the current patch release is supported; security fixes land
in the next one. Report a vulnerability privately through GitHub — *Security → Report a
vulnerability* at
<https://github.com/dormosh/cardiostrata/security/advisories/new> — rather than as a public
issue, and expect an acknowledgement within 5 working days. A wrong score, band or grade is
in scope for a report too: name the calculator, the input, the expected value, and the
guideline table or figure that says so. Attacks that require already having the machine,
denial of service against your own loopback endpoint, and flaws in the guideline text
itself are out of scope.

## License & third-party rights

[MIT License](LICENSE) — this project's own code, tests and documentation.

That grant stops at the instruments. A score's coefficients, cut-offs, band definitions and
name were published by other authors, sometimes in articles that are not open access and
sometimes under a registered trademark (`QRISK®`, `EuroSCORE`/`EuroSCORE II`, `HeartScore®`,
`PREVENT™`, `SCORE2`/`SCORE2-OP`). Guideline material is ESC copyright — 30 of the 33
calculators declare an ESC edition and cite that guideline's tables and figures in every
payload — and the ESC publishes guideline content for personal and educational use only.
Terms vary by calculator: `list_calculators` and `get_calculator_schema` return the position
per instrument as `usage_terms`, and [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) is the
long form,
including what this repository deliberately does **not** redistribute. Read it before you
ship anything beyond your own research. Those trademarks are named descriptively to identify
the scores implemented; this project is not affiliated with or endorsed by the ESC, AHA,
ERS, EACTS, the QRISK team, Royal Papworth Hospital, or the Framingham Heart Study.

## Medical disclaimer

CardioStrata is for informational and research purposes only. It is **not** intended for
direct clinical decision-making without review by a qualified healthcare professional.
Scores should always be interpreted in the full clinical context.

## Development Disclaimer

This project was initially set up by me, with subsequent development assisted by locally
hosted, open-weight AI coding agents.

## Documentation

| Document | What it holds |
|---|---|
| [CALCULATORS.md](CALCULATORS.md) | the 33 calculators: sources, guideline standing, grades, bands, inputs |
| [API.md](API.md) | the three tools, envelope fields, payload and error examples |
| [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) | instrument rights, per calculator |
| [Releases](https://github.com/dormosh/cardiostrata/releases) | every release, and each change that moves a band or a grade |
