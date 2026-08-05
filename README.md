# Cross-border Product Intelligence Agent

An evidence-oriented decision-support project for cross-border product research.

## Current status

The project provides a local, controlled D1 technical demonstration. It runs the
versioned M03-M08 demo inputs through the full Graph, pauses for explicit review,
and permits a separate Markdown export only after acceptance. It does not make a
real market, legal, logistics, profit, or inventory recommendation.

## Supported modes

The domain supports `module_analysis` and `full_decision`. The Streamlit MVP exposes
only the approved D1 `full_decision` demo; uploaded data never upgrades a task to a
full decision.

## Requirements

- Python 3.13

## Install and verify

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

## Design documentation

Approved design contracts are in [docs](docs/), starting with
`docs/Architecture.md`, `docs/DataSchema.md`, `docs/ToolContracts.md`, and
`docs/AcceptanceCriteria.md`. The staged implementation plan is
[`ImplementationPlan.md`](ImplementationPlan.md).

## Limits and security

The repository currently makes no LLM, external API, or commercial side-effect calls.
Do not commit credentials, tokens, connection strings, unlicensed data, or personal
information. `.env.example` contains no secrets and exists only as a future local
configuration placeholder.

## License

No license has been selected yet; distribution terms require human review.
