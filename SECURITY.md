# Security Policy

## Supported versions

| version | supported |
|---|---|
| 0.3.x | yes |
| < 0.3 | no (pre-public development) |

Security fixes land in the next patch release and are recorded in `CHANGELOG.md`.

## What this software is, for the purposes of a threat model

A stateless, local MCP server that computes clinical scores from parameters a caller
supplies. It stores nothing, authenticates nobody, and makes no outbound calls at
runtime. That narrows the interesting surface to four things.

**1. Wrong clinical output.** The most serious defect class here is not a crash: it is a
score, band or recommendation grade that does not match the guideline it cites. Every
citation in this package names a guideline node, and the suite resolves each one against
the shipped citation index (`cardioriskmcp/core/citation_index.py`) in CI — including the
rule that a change table can never be cited as a live recommendation, and that no machine
node id reaches a caller. A finding of this kind is in scope for a report: name the
calculator, the input, the expected value, and the node (table, figure or section) that
says so.

**2. Network exposure.** `run_streamable_http` and the `cardioriskmcp` console script
bind `127.0.0.1` by default. The server has **no authentication, no TLS and no rate
limiting of its own**. If you pass `--host 0.0.0.0` or a routable address, you are
exposing an unauthenticated endpoint that accepts patient-shaped data: put a reverse
proxy with authentication and TLS in front, bind the upstream to loopback, and keep the
service off a network reachable from untrusted clients. `--stdio` is the option that
listens on nothing at all and is what the README's client configurations use.

**3. Patient data in transit and in logs.** Nothing is written to disk and nothing is
sent anywhere by this package. Anything you put in front of it — an LLM host, a proxy
access log, a tracing layer — can retain the parameters you pass. Treat the request
payload as identifiable health data: send the minimum the calculator needs, and prefer
integer ages and ranges over exact dates of birth.

**4. Dependencies.** `fastmcp` and `pydantic` are bounded (`<4`, `<3`) in
`pyproject.toml`, and the build backend is pinned. The package ships no compiled code
and no data files beyond the generated citation index.

## Reporting a vulnerability

Open a **private security advisory** on GitHub: *Security → Report a vulnerability* at
<https://github.com/dormosh/cardiomcp/security/advisories/new>. For anything that
is a clinical-correctness issue rather than an exploitable flaw, a normal issue is
faster and welcome — see `.github/ISSUE_TEMPLATE/grounding-disagreement.md`.

Acknowledgement within 5 working days, then a fix or a decision on the timeline. Do not
open a public issue for an exploitable flaw until it is fixed.

## Out of scope

Attacks that require you to have already compromised the machine the server runs on;
denial of service against your own loopback endpoint; vulnerabilities in the guideline
text itself (those are for the ESC, though a report here that quotes a good source is
still a useful signal — it has changed this repository's code before).
