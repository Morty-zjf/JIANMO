# Cross-border Product Intelligence Agent

An evidence-oriented, local-first decision-support prototype for cross-border
product research. It is designed to make data scope, evidence, limitations,
and human review explicit rather than turning incomplete data into a business
recommendation.

## Current status

The repository provides a controlled local technical demonstration, not an
accepted production MVP. The D1 demo runs versioned M03-M08 inputs through the
full Graph, pauses for explicit review, and permits a separate Markdown export
only after acceptance. It does not make a real market, legal, logistics, profit,
or inventory recommendation.

## What it demonstrates

- Deterministic M02 data preparation with `ready` / `degraded` / `blocked` states.
- Local M03-M08 Demo analysis, evidence gates, and decision routing.
- A local M04 review-analysis POC using a pinned BGE-M3 model and fixed KMeans
  configuration; no LLM or external fact API is used in the analysis path.
- Immutable local artifacts, explicit report review, version validation, and
  approval-gated export.

## What it does not claim

- No real Philippines market-entry, legal, logistics, profit, or inventory advice.
- No live Shopee, ERP/WMS, carrier, or pricing API integration.
- No automatic approval, marketplace listing, price change, procurement, or
  inventory write-back.
- No generalisation from the local R1 review snapshot beyond its documented POC scope.

## Supported modes

The domain supports `module_analysis` and `full_decision`. The Streamlit MVP exposes
only the approved D1 `full_decision` demo; uploaded data never upgrades a task to a
full decision.

## Requirements

- Python 3.13

## Quick start

```powershell
uv sync --locked --extra dev
uv run ruff format --check src tests
uv run ruff check .
uv run pytest
```

Install `uv` first if it is not already available: `python -m pip install uv`.

## Local D1 demo UI

Run the local interface after syncing dependencies:

```powershell
uv run streamlit run src/cross_border_agent/app/streamlit_app.py
```

Use a reviewer ID, start the controlled D1 demo, inspect the run evidence and
`demo_only` report, then choose an explicit review action. Export is a separate
action and is rejected until the exact current report version has been explicitly
accepted. Runtime artifacts, checkpoints, audit records, and exports are written
under `runtime/`, which is local-only.

## Repository guide

| Path | Purpose |
|---|---|
| `src/cross_border_agent/` | Schemas, deterministic tools, services, Graph, UI, and observability. |
| `demo/` | Versioned D1/D2 controlled technical-demo inputs and golden results. |
| `data/` | R1 local-POC governance metadata; the raw snapshot is not redistributed. |
| `tests/` | Unit, integration, workflow, RAG, report, approval, and UI contract tests. |
| `docs/` | Frozen design contracts, implementation plan, and evaluation evidence. |

## Design documentation

Approved design contracts are in [docs](docs/), starting with
`docs/Architecture.md`, `docs/DataSchema.md`, `docs/ToolContracts.md`, and
`docs/AcceptanceCriteria.md`. The staged implementation plan is
[`ImplementationPlan.md`](ImplementationPlan.md).

## Evaluation evidence

The current local T20 record is
[`docs/evaluation/T20_mvp_acceptance_2026-08-09.md`](docs/evaluation/T20_mvp_acceptance_2026-08-09.md).
It records executed checks and explicitly marks the MVP as not accepted until
all MUST criteria and the final human review are complete.

The local M04 fixed-sample verification record is
[`docs/evaluation/M04_r1_fixed_sample_verification_2026-08-09.md`](docs/evaluation/M04_r1_fixed_sample_verification_2026-08-09.md).
It is a limited local POC result, not a market or product recommendation.

The full R1 snapshot is intentionally not used as a release-quality market
dataset. Its fixed 1,000-comment POC verification took 44.114 seconds locally;
the complete snapshot is materially slower and must not be mistaken for a
production performance claim.

## Limits and security

The repository currently makes no LLM, external API, or commercial side-effect calls.
Do not commit credentials, tokens, connection strings, unlicensed data, or personal
information. `.env.example` contains no secrets and exists only as a future local
configuration placeholder.

## License

No license has been selected yet; distribution terms require human review.
