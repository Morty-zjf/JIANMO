"""Serializable, M04-only state for the T10 LangGraph workflow."""

from __future__ import annotations

from typing import Annotated, TypedDict


def append_unique(existing: list[str], incoming: list[str]) -> list[str]:
    """Keep append-only ID fields deterministic across checkpoint restores."""
    return [*existing, *(value for value in incoming if value not in existing)]


class M04WorkflowState(TypedDict, total=False):
    task_id: str
    scenario_id: str
    request_version: int
    state_version: int
    stage: str
    readiness_status: str
    clean_dataset_id: str
    readiness_id: str
    module_result_id: str
    gate_result_id: str
    gate_status: str
    business_status: str
    report_header: dict[str, object]
    report_markdown_uri: str
    approval_command: dict[str, object]
    approval_record: dict[str, object]
    export_path: str
    local_ml_calls: int
    warning_ids: Annotated[list[str], append_unique]
    error_ids: Annotated[list[str], append_unique]
