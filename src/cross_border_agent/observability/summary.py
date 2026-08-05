"""Project state into a UI-safe operational summary."""

from __future__ import annotations


def summarize_workflow_state(state: dict[str, object]) -> dict[str, object]:
    """Expose only identifiers, statuses, and counters; never raw inputs or report content."""
    allowed = (
        "task_id",
        "scenario_id",
        "request_version",
        "stage",
        "business_status",
        "readiness_status",
        "gate_status",
        "report_type",
        "module_execution_status",
        "local_ml_calls",
        "warning_ids",
        "error_ids",
        "export_path",
    )
    return {name: state[name] for name in allowed if name in state}
