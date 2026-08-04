"""T10 M04 nodes: thin orchestration over the independently tested services."""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime
from pathlib import Path
from uuid import NAMESPACE_URL, UUID, uuid5

from langgraph.types import interrupt

from cross_border_agent.schemas import (
    AnalysisRequest,
    ApprovalAction,
    BusinessStatus,
    DataSource,
    EvidenceStatus,
    ModuleCode,
    ModuleInputHeader,
    ReadinessStatus,
    ReportHeader,
    ReviewInsightInput,
)
from cross_border_agent.services.data_preparation import DataPreparationResult, prepare_module_data
from cross_border_agent.services.report_builder import build_m04_report
from cross_border_agent.services.review_analysis import ReviewAnalysisResult, analyze_reviews
from cross_border_agent.storage import ArtifactStore
from cross_border_agent.tools.approvals import ApprovalResult, record_user_approval
from cross_border_agent.tools.evidence_gate import evaluate_evidence_gate
from cross_border_agent.tools.report_export import export_approved_report

from .routing import route_readiness
from .state import M04WorkflowState


@dataclass(frozen=True)
class M04Dependencies:
    request: AnalysisRequest
    source: DataSource
    asset_path: Path
    field_mapping: dict[str, str]
    schema_version: str
    readiness_config_path: Path
    model_config_path: Path
    gate_config_path: Path
    store: ArtifactStore
    audit_path: Path
    exports_root: Path
    evaluated_at: datetime


@dataclass
class M04Runtime:
    prepared: DataPreparationResult | None = None
    analysis: ReviewAnalysisResult | None = None
    gate: object | None = None
    report: object | None = None
    markdown: str | None = None


def create_nodes(dependencies: M04Dependencies) -> dict[str, object]:
    runtime = M04Runtime()

    def initialize(state: M04WorkflowState) -> dict[str, object]:
        request = dependencies.request
        if (
            request.run_mode.value != "module_analysis"
            or request.selected_module is not ModuleCode.M04
        ):
            raise ValueError("CONTRACT_VALIDATION_ERROR")
        return _update(
            state,
            "N00",
            task_id=str(request.task_id),
            scenario_id=str(request.scenario_id),
            request_version=request.request_version,
            business_status=BusinessStatus.ANALYZABLE.value,
        )

    def prepare(state: M04WorkflowState) -> dict[str, object]:
        runtime.prepared = prepare_module_data(
            store=dependencies.store,
            source=dependencies.source,
            asset_path=dependencies.asset_path,
            data_kind="reviews",
            module=ModuleCode.M04,
            field_mapping=dependencies.field_mapping,
            schema_version=dependencies.schema_version,
            validation_config_path=dependencies.readiness_config_path,
        )
        runtime.prepared.readiness = replace(
            runtime.prepared.readiness,
            task_id=dependencies.request.task_id,
            scenario_id=dependencies.request.scenario_id,
        )
        readiness = runtime.prepared.readiness
        values: dict[str, object] = {
            "readiness_status": readiness.status.value,
            "readiness_id": str(readiness.readiness_id),
            "warning_ids": [str(value) for value in readiness.warning_ids],
            "error_ids": [str(value) for value in readiness.error_ids],
        }
        if runtime.prepared.clean_dataset is not None:
            values["clean_dataset_id"] = str(runtime.prepared.clean_dataset.clean_dataset_id)
        return _update(state, "N01", **values)

    def route(state: M04WorkflowState) -> dict[str, object]:
        return _update(state, "N02")

    def route_next(state: M04WorkflowState) -> str:
        route = route_readiness(ReadinessStatus(str(state["readiness_status"])))
        if route == "input_required":
            return "input_required"
        if route == "review_analysis":
            return "review"
        raise ValueError("CONTRACT_VALIDATION_ERROR")

    def review(state: M04WorkflowState) -> dict[str, object]:
        prepared = _prepared(runtime)
        if prepared.clean_dataset is None or prepared.profile is None:
            raise ValueError("RESULT_INTEGRITY_ERROR")
        header = ModuleInputHeader(
            task_id=dependencies.request.task_id,
            scenario_id=dependencies.request.scenario_id,
            request_version=dependencies.request.request_version,
            run_mode=dependencies.request.run_mode,
            module=ModuleCode.M04,
            scope=dependencies.request.scope,
            readiness_id=prepared.readiness.readiness_id,
            config_version=dependencies.schema_version,
            as_of=dependencies.evaluated_at,
        )
        runtime.analysis = analyze_reviews(
            store=dependencies.store,
            review_input=ReviewInsightInput(
                header=header,
                review_dataset_ref=prepared.clean_dataset.clean_dataset_id,
                text_field="review_text",
                rating_field="rating",
                ml_config_version="m04_local_poc_v1",
                representative_sample_limit=3,
            ),
            clean_dataset=prepared.clean_dataset,
            readiness=prepared.readiness,
            profile=prepared.profile,
            config_path=dependencies.model_config_path,
        )
        result_id = uuid5(
            NAMESPACE_URL,
            f"{dependencies.request.task_id}:{prepared.clean_dataset.content_hash}:m04-result-v1",
        )
        return _update(
            state,
            "N04",
            module_result_id=str(result_id),
            local_ml_calls=runtime.analysis.local_ml_calls,
            warning_ids=[str(issue.issue_id) for issue in runtime.analysis.issues],
        )

    def gate(state: M04WorkflowState) -> dict[str, object]:
        prepared, analysis = _prepared(runtime), _analysis(runtime)
        runtime.gate = evaluate_evidence_gate(
            request=dependencies.request,
            readiness=prepared.readiness,
            module_result_id=UUID(str(state["module_result_id"])),
            source=dependencies.source,
            insight=analysis.insight,
            ml_runs=analysis.ml_runs,
            config_path=dependencies.gate_config_path,
            evaluated_at=dependencies.evaluated_at,
        )
        return _update(
            state,
            "N09M",
            gate_result_id=str(runtime.gate.gate_result_id),
            gate_status=runtime.gate.evidence_status.value,
        )

    def route_gate(state: M04WorkflowState) -> str:
        gate_result = _gate(runtime)
        return "module_report" if gate_result.may_generate_report else "gap_report"

    def module_report(state: M04WorkflowState) -> dict[str, object]:
        prepared, analysis, gate_result = _prepared(runtime), _analysis(runtime), _gate(runtime)
        runtime.report, runtime.markdown = build_m04_report(
            task_id=dependencies.request.task_id,
            scenario_id=dependencies.request.scenario_id,
            request_version=dependencies.request.request_version,
            module_result_id=UUID(str(state["module_result_id"])),
            gate_result_id=gate_result.gate_result_id,
            readiness_id=prepared.readiness.readiness_id,
            claim_scope=dependencies.request.scope.claim_scope,
            evidence_status=gate_result.evidence_status,
            evidence_ids=[prepared.clean_dataset.clean_dataset_id],
            limitations=[
                *gate_result.prohibited_claims,
                *[issue.code for issue in analysis.issues],
            ],
            disabled_metrics=prepared.readiness.disabled_metrics,
            missing_requirements=gate_result.missing_requirements,
            store=dependencies.store,
            generated_at=dependencies.evaluated_at,
        )
        return _report_update(state, runtime.report, runtime.markdown, "N11M")

    def gap_report(state: M04WorkflowState) -> dict[str, object]:
        prepared, gate_result = _prepared(runtime), _gate(runtime)
        runtime.report, runtime.markdown = build_m04_report(
            task_id=dependencies.request.task_id,
            scenario_id=dependencies.request.scenario_id,
            request_version=dependencies.request.request_version,
            module_result_id=None,
            gate_result_id=gate_result.gate_result_id,
            readiness_id=prepared.readiness.readiness_id,
            claim_scope=dependencies.request.scope.claim_scope,
            evidence_status=EvidenceStatus.INSUFFICIENT_EVIDENCE,
            evidence_ids=[],
            limitations=[],
            disabled_metrics=prepared.readiness.disabled_metrics,
            missing_requirements=gate_result.missing_requirements,
            store=dependencies.store,
            generated_at=dependencies.evaluated_at,
        )
        return _report_update(state, runtime.report, runtime.markdown, "N11G")

    def await_review(state: M04WorkflowState) -> dict[str, object]:
        header = ReportHeader.from_dict(state["report_header"])
        command = interrupt(
            {
                "report_id": str(header.report_id),
                "report_version": header.report_version,
                "report_hash": header.content_hash,
                "allowed_actions": [action.value for action in ApprovalAction],
            }
        )
        if not isinstance(command, dict):
            raise ValueError("CONTRACT_VALIDATION_ERROR")
        return _update(state, "N12W", approval_command=command)

    def apply_user_action(state: M04WorkflowState) -> dict[str, object]:
        command = state.get("approval_command")
        if not isinstance(command, dict):
            raise ValueError("APPROVAL_REQUIRED")
        header = ReportHeader.from_dict(state["report_header"])
        outcome = record_user_approval(
            dependencies.audit_path,
            header,
            UUID(str(command["report_id"])),
            int(command["report_version"]),
            str(command["report_hash"]),
            BusinessStatus.NEEDS_REVIEW,
            str(command["actor_id"]),
            ApprovalAction(str(command["action"])),
            bool(command["explicit_confirmation"]),
            comment=_optional_string(command, "comment"),
            change_requests=_string_list(command, "change_requests"),
            requested_data=_string_list(command, "requested_data"),
            rejection_reason=_optional_string(command, "rejection_reason"),
            idempotency_key=str(command["idempotency_key"]),
        )
        return _update(
            state,
            "N12A",
            business_status=outcome.business_status.value,
            approval_record=outcome.record.to_dict(),
        )

    def input_required(state: M04WorkflowState) -> dict[str, object]:
        return _update(state, "NXI", business_status=BusinessStatus.WAITING_FOR_INPUT.value)

    def export_report(state: M04WorkflowState) -> dict[str, object]:
        if state.get("business_status") != BusinessStatus.ACCEPTED.value:
            raise ValueError("APPROVAL_REQUIRED")
        header = ReportHeader.from_dict(state["report_header"])
        approval = _approval_result(state)
        markdown = _read_markdown(dependencies.store, header)
        receipt = export_approved_report(dependencies.exports_root, header, markdown, approval)
        return _update(state, "N12E", export_path=str(receipt.path))

    return {
        "initialize": initialize,
        "prepare": prepare,
        "route": route,
        "route_next": route_next,
        "review": review,
        "gate": gate,
        "route_gate": route_gate,
        "module_report": module_report,
        "gap_report": gap_report,
        "await_review": await_review,
        "apply_user_action": apply_user_action,
        "input_required": input_required,
        "export_report": export_report,
    }


def _update(state: M04WorkflowState, stage: str, **values: object) -> dict[str, object]:
    return {"stage": stage, "state_version": int(state.get("state_version", 0)) + 1, **values}


def _report_update(
    state: M04WorkflowState, report: object, markdown: str, stage: str
) -> dict[str, object]:
    header = report.header
    return _update(
        state,
        stage,
        business_status=BusinessStatus.NEEDS_REVIEW.value,
        report_header=header.to_dict(),
        report_markdown_uri=header.content_ref,
    )


def _prepared(runtime: M04Runtime) -> DataPreparationResult:
    if runtime.prepared is None:
        raise ValueError("RESULT_INTEGRITY_ERROR")
    return runtime.prepared


def _analysis(runtime: M04Runtime) -> ReviewAnalysisResult:
    if runtime.analysis is None:
        raise ValueError("RESULT_INTEGRITY_ERROR")
    return runtime.analysis


def _gate(runtime: M04Runtime):
    if runtime.gate is None:
        raise ValueError("RESULT_INTEGRITY_ERROR")
    return runtime.gate


def _optional_string(command: dict[str, object], name: str) -> str | None:
    value = command.get(name)
    if value is not None and not isinstance(value, str):
        raise ValueError("CONTRACT_VALIDATION_ERROR")
    return value


def _string_list(command: dict[str, object], name: str) -> list[str] | None:
    value = command.get(name)
    if value is None:
        return None
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise ValueError("CONTRACT_VALIDATION_ERROR")
    return value


def _approval_result(state: M04WorkflowState) -> ApprovalResult:
    record = state.get("approval_record")
    if not isinstance(record, dict):
        raise ValueError("APPROVAL_REQUIRED")
    from cross_border_agent.schemas import ApprovalRecord, ReportReviewStatus

    parsed = ApprovalRecord.from_dict(record)
    return ApprovalResult(
        record=parsed,
        report_review_status=ReportReviewStatus.ACCEPTED,
        business_status=BusinessStatus.ACCEPTED,
    )


def _read_markdown(store: ArtifactStore, header: ReportHeader) -> str:
    content = store.resolve(header.content_ref).read_bytes()
    if __import__("hashlib").sha256(content).hexdigest() != header.content_hash:
        raise ValueError("EXPORT_INTEGRITY_ERROR")
    return content.decode("utf-8")
