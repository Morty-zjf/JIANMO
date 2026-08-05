"""SC-11 deterministic M04 module and gap report builder."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from uuid import NAMESPACE_URL, UUID, uuid5

from cross_border_agent.schemas import (
    DecisionReport,
    DecisionResult,
    EvidenceGateResult,
    EvidenceStatus,
    GapReport,
    ModuleCode,
    ModuleReport,
    ReportHeader,
    ReportReviewStatus,
    ReportType,
)
from cross_border_agent.storage import ArtifactStore
from cross_border_agent.tools.report_narrative import compose_report_narrative


def build_m04_report(
    *,
    task_id: UUID,
    scenario_id: UUID,
    request_version: int,
    module_result_id: UUID | None,
    gate_result_id: UUID,
    readiness_id: UUID,
    claim_scope: str,
    evidence_status: EvidenceStatus,
    evidence_ids: list[UUID],
    limitations: list[str],
    disabled_metrics: list[str],
    missing_requirements: list[str],
    store: ArtifactStore,
    generated_at: datetime,
) -> tuple[ModuleReport | GapReport, str]:
    if evidence_status is EvidenceStatus.INSUFFICIENT_EVIDENCE:
        return _gap(
            task_id,
            scenario_id,
            request_version,
            gate_result_id,
            claim_scope,
            missing_requirements,
            store,
            generated_at,
        )
    if module_result_id is None or not evidence_ids:
        raise ValueError("module report requires evidence and a module result")
    limits = [*limitations, *[f"disabled metric: {item}" for item in disabled_metrics]]
    markdown = (
        Path("reporting/templates/m04_module.md")
        .read_text(encoding="utf-8")
        .format(
            narrative=compose_report_narrative(claim_scope=claim_scope, limitations=limits),
            evidence_ids=", ".join(str(item) for item in evidence_ids),
        )
    )
    header = _header(
        task_id,
        scenario_id,
        request_version,
        ReportType.MODULE_REPORT,
        "M04 Review Dataset Report",
        claim_scope,
        markdown,
        evidence_ids,
        store,
        generated_at,
    )
    return ModuleReport(
        header,
        ModuleCode.M04,
        module_result_id,
        gate_result_id,
        readiness_id,
        {"module": "M04", "claim_scope": claim_scope},
        limits,
        missing_requirements,
    ), markdown


def build_full_decision_report(
    *,
    gate: EvidenceGateResult,
    decision: DecisionResult,
    claim_scope: str,
    store: ArtifactStore,
    generated_at: datetime,
) -> tuple[DecisionReport, str]:
    """Build a deterministic, Demo-scoped DecisionReport from sufficient full evidence."""
    if (
        gate.evidence_status is not EvidenceStatus.SUFFICIENT
        or not gate.may_calculate_decision
        or decision.gate_result_id != gate.gate_result_id
        or set(gate.evaluated_module_result_ids) != set(ModuleCode)
        or any(item is None for item in gate.evaluated_module_result_ids.values())
    ):
        raise ValueError("CONTRACT_VALIDATION_ERROR: sufficient full gate is required")
    module_result_ids = {
        module: result_id
        for module, result_id in gate.evaluated_module_result_ids.items()
        if result_id is not None
    }
    evidence_ids = sorted(
        {item for component in decision.score_components for item in component.evidence_ids},
        key=str,
    )
    markdown = (
        _template("full_decision.md")
        .read_text(encoding="utf-8")
        .format(
            claim_scope=claim_scope,
            recommendation=decision.recommendation.value,
            overall_score=decision.overall_score,
            module_results=", ".join(
                f"{module.value}: {result_id}" for module, result_id in module_result_ids.items()
            ),
            evidence_ids=", ".join(str(item) for item in evidence_ids),
        )
    )
    header = _header(
        decision.task_id,
        decision.scenario_id,
        decision.request_version,
        ReportType.DECISION_REPORT,
        "Controlled Demo Decision Report",
        claim_scope,
        markdown,
        evidence_ids,
        store,
        generated_at,
    )
    summary = (
        f"Demo recommendation: {decision.recommendation.value}; "
        f"score: {decision.overall_score}."
    )
    return (
        DecisionReport(
            header,
            gate.gate_result_id,
            module_result_ids,
            decision.decision_id,
            summary,
            None,
            [],
            [],
            [],
            None,
            {},
            ["Human review is required before any action."],
            [*gate.prohibited_claims, *decision.main_risks, "demo_only"],
        ),
        markdown,
    )


def build_full_gap_report(
    *,
    gate: EvidenceGateResult,
    claim_scope: str,
    store: ArtifactStore,
    generated_at: datetime,
) -> tuple[GapReport, str]:
    """Build a full-scope evidence gap report without creating a decision."""
    if gate.evidence_status is EvidenceStatus.SUFFICIENT or not gate.missing_requirements:
        raise ValueError("CONTRACT_VALIDATION_ERROR: insufficient full gate is required")
    available = {
        module: result_id
        for module, result_id in gate.evaluated_module_result_ids.items()
        if result_id is not None
    }
    affected = [
        module
        for module, result_id in gate.evaluated_module_result_ids.items()
        if result_id is None
        or f"module_evidence_not_sufficient:{module.value}" in gate.missing_requirements
    ]
    if not affected:
        affected = list(ModuleCode)
    markdown = (
        _template("full_gap.md")
        .read_text(encoding="utf-8")
        .format(
            claim_scope=claim_scope,
            missing_requirements="\n".join(f"- {item}" for item in gate.missing_requirements),
        )
    )
    header = _header(
        gate.task_id,
        gate.scenario_id,
        gate.request_version,
        ReportType.GAP_REPORT,
        "Controlled Demo Evidence Gap Report",
        claim_scope,
        markdown,
        [],
        store,
        generated_at,
    )
    return (
        GapReport(
            header,
            gate.gate_result_id,
            affected,
            gate.missing_requirements,
            available,
            gate.missing_requirements,
        ),
        markdown,
    )


def _gap(
    task_id: UUID,
    scenario_id: UUID,
    request_version: int,
    gate_result_id: UUID,
    claim_scope: str,
    missing: list[str],
    store: ArtifactStore,
    generated_at: datetime,
) -> tuple[GapReport, str]:
    if not missing:
        raise ValueError("gap report requires missing requirements")
    markdown = (
        Path("reporting/templates/m04_gap.md")
        .read_text(encoding="utf-8")
        .format(
            claim_scope=claim_scope, missing_requirements="\n".join(f"- {item}" for item in missing)
        )
    )
    header = _header(
        task_id,
        scenario_id,
        request_version,
        ReportType.GAP_REPORT,
        "M04 Evidence Gap Report",
        claim_scope,
        markdown,
        [],
        store,
        generated_at,
    )
    return GapReport(header, gate_result_id, [ModuleCode.M04], missing, {}, missing), markdown


def _header(
    task_id: UUID,
    scenario_id: UUID,
    request_version: int,
    report_type: ReportType,
    title: str,
    claim_scope: str,
    markdown: str,
    evidence_ids: list[UUID],
    store: ArtifactStore,
    generated_at: datetime,
) -> ReportHeader:
    artifact = store.write(
        markdown.encode(), artifact_type="report_markdown", metadata_version="m04_report_v1"
    )
    return ReportHeader(
        uuid5(NAMESPACE_URL, f"{task_id}:{report_type}:{artifact.content_hash}"),
        1,
        task_id,
        scenario_id,
        request_version,
        report_type,
        ReportReviewStatus.NEEDS_REVIEW,
        title,
        claim_scope,
        generated_at,
        artifact.uri,
        artifact.content_hash,
        evidence_ids,
    )


def _template(name: str) -> Path:
    return Path(__file__).parents[3] / "reporting" / "templates" / name
