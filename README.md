# Cross-border Product Intelligence Agent

An evidence-oriented decision-support project for cross-border product research.

## Current status

Only the installable Python project skeleton is available. Business schemas, tools,
services, graph orchestration, UI, external integrations, and demos are not implemented.
No business decision or commercial action can be produced at this stage.

## Supported modes

The approved design defines `module_analysis` and `full_decision`, but neither mode is
implemented yet.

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
