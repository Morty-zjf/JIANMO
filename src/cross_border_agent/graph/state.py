"""Serializable state for the M04 and full-decision LangGraph workflows."""

from __future__ import annotations

from typing import Annotated, TypedDict


def append_unique(existing: list[str], incoming: list[str]) -> list[str]:
    """Keep append-only ID fields deterministic across checkpoint restores."""
    return [*existing, *(value for value in incoming if value not in existing)]


def merge_mapping(
    existing: dict[str, object], incoming: dict[str, object]
) -> dict[str, object]:
    """Merge independent module writes without dropping parallel branches."""
    return {**existing, **incoming}


def latest_value(_: object, incoming: object) -> object:
    return incoming


def maximum(existing: int, incoming: int) -> int:
    return max(existing, incoming)


def sum_values(existing: int, incoming: int) -> int:
    return existing + incoming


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


class FullDecisionWorkflowState(TypedDict, total=False):
    task_id: str
    scenario_id: str
    request_version: int
    state_version: Annotated[int, maximum]
    stage: Annotated[str, latest_value]
    business_status: str
    module_result_headers: Annotated[dict[str, object], merge_mapping]
    module_result_ids: Annotated[dict[str, object], merge_mapping]
    module_execution_status: Annotated[dict[str, object], merge_mapping]
    evidence: Annotated[dict[str, object], merge_mapping]
    sources: Annotated[dict[str, object], merge_mapping]
    gate_result: dict[str, object]
    gate_status: str
    decision_id: str
    report_type: str
    report_header: dict[str, object]
    report_markdown_uri: str
    approval_command: dict[str, object]
    approval_record: dict[str, object]
    export_path: str
    local_ml_calls: Annotated[int, sum_values]
