"""SC-11 deterministic M04 module and gap report builder."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from uuid import NAMESPACE_URL, UUID, uuid5

from cross_border_agent.schemas import (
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
