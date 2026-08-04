"""TC-15 deterministic M04 module-scope evidence gate."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from uuid import NAMESPACE_URL, UUID, uuid5

from cross_border_agent.schemas import (
    AnalysisRequest,
    DataReadinessResult,
    DataSource,
    EvidenceGateResult,
    EvidenceStatus,
    GateScope,
    LocalMLRunMetadata,
    ModuleCode,
    ReadinessStatus,
    ReviewInsightResult,
    RunMode,
)


@dataclass(frozen=True)
class ModuleGateConfig:
    config_version: str
    approved: bool
    demo_only: bool
    module: ModuleCode
    allowed_licenses: list[str]
    max_source_age_days: int
    quality_metrics: list[str]


def load_module_gate_config(path: Path) -> ModuleGateConfig:
    payload = json.loads(path.read_text(encoding="utf-8"))
    config = ModuleGateConfig(
        config_version=payload["config_version"],
        approved=bool(payload["approved"]),
        demo_only=bool(payload["demo_only"]),
        module=ModuleCode(payload["module"]),
        allowed_licenses=list(payload["allowed_licenses"]),
        max_source_age_days=int(payload["max_source_age_days"]),
        quality_metrics=list(payload["quality_metrics"]),
    )
    if not config.config_version or config.module is not ModuleCode.M04:
        raise ValueError("CONTRACT_VALIDATION_ERROR: only M04 gate configuration is supported")
    if config.max_source_age_days < 0:
        raise ValueError("CONTRACT_VALIDATION_ERROR: source age must not be negative")
    if config.approved or not config.demo_only:
        raise ValueError("CONFIG_NOT_APPROVED: M04 POC gate must remain demo_only")
    return config


def evaluate_evidence_gate(
    *,
    request: AnalysisRequest,
    readiness: DataReadinessResult,
    module_result_id: UUID,
    source: DataSource,
    insight: ReviewInsightResult,
    ml_runs: list[LocalMLRunMetadata],
    config_path: Path,
    evaluated_at: datetime,
) -> EvidenceGateResult:
    """Evaluate M04 only; blocked modules bypass TC-15 and enter the gap flow."""
    config = load_module_gate_config(config_path)
    _validate_inputs(request, readiness, source, evaluated_at)

    missing: list[str] = []
    prohibited = [*insight.prohibited_claims, "production_acceptance_claims"]
    manual_review_issue_ids: list[UUID] = []

    if source.license_or_permission not in config.allowed_licenses:
        missing.append("confirm_source_license")
    if source.effective_to is not None and source.effective_to < evaluated_at.date():
        missing.append("provide_current_source")
    if (evaluated_at - source.retrieved_at).days > config.max_source_age_days:
        missing.append("provide_current_source")
    if insight.review_count == 0:
        missing.append("provide_usable_reviews")

    if insight.product_association_coverage < 1:
        prohibited.append("product_level_review_claims")
    if insight.market_association_coverage < 1:
        prohibited.append("market_level_review_claims")
    if readiness.disabled_metrics:
        prohibited.extend(_claims_for_disabled_metrics(readiness.disabled_metrics))
    if readiness.status is ReadinessStatus.DEGRADED:
        manual_review_issue_ids.append(_issue_id("readiness_degraded"))
    if _quality_not_evaluable(ml_runs, config.quality_metrics):
        manual_review_issue_ids.append(_issue_id("model_quality_not_evaluable"))

    missing = sorted(set(missing))
    prohibited = sorted(set(prohibited))
    if missing:
        status = EvidenceStatus.INSUFFICIENT_EVIDENCE
        may_generate_report = False
    elif readiness.status is ReadinessStatus.DEGRADED or manual_review_issue_ids:
        status = EvidenceStatus.LIMITED
        may_generate_report = True
    else:
        status = EvidenceStatus.SUFFICIENT
        may_generate_report = True

    return EvidenceGateResult(
        gate_result_id=uuid5(
            NAMESPACE_URL,
            f"{request.task_id}:{request.scenario_id}:{request.request_version}:{module_result_id}:"
            f"{config.config_version}",
        ),
        task_id=request.task_id,
        scenario_id=request.scenario_id,
        request_version=request.request_version,
        scope=GateScope.MODULE_SCOPE,
        module=ModuleCode.M04,
        evidence_status=status,
        evaluated_module_result_ids={ModuleCode.M04: module_result_id},
        missing_requirements=missing,
        prohibited_claims=prohibited,
        manual_review_issue_ids=manual_review_issue_ids,
        confidence_cap=None,
        may_generate_report=may_generate_report,
        may_calculate_decision=False,
        rule_config_version=config.config_version,
        evaluated_at=evaluated_at,
    )


def _validate_inputs(
    request: AnalysisRequest,
    readiness: DataReadinessResult,
    source: DataSource,
    evaluated_at: datetime,
) -> None:
    if (
        request.run_mode is not RunMode.MODULE_ANALYSIS
        or request.selected_module is not ModuleCode.M04
        or readiness.module is not ModuleCode.M04
    ):
        raise ValueError("CONTRACT_VALIDATION_ERROR: TC-15 currently supports M04 module analysis")
    if readiness.status not in {ReadinessStatus.READY, ReadinessStatus.DEGRADED}:
        raise ValueError("CONTRACT_VALIDATION_ERROR: only ready or degraded modules enter TC-15")
    if readiness.task_id != request.task_id or readiness.scenario_id != request.scenario_id:
        raise ValueError("VERSION_MISMATCH: readiness does not match the analysis request")
    if source.retrieved_at > evaluated_at:
        raise ValueError("CONTRACT_VALIDATION_ERROR: source retrieval must not follow evaluation")


def _quality_not_evaluable(ml_runs: list[LocalMLRunMetadata], metrics: list[str]) -> bool:
    return not ml_runs or any(
        not any(run.quality_metrics.get(metric) is not None for run in ml_runs)
        for metric in metrics
    )


def _claims_for_disabled_metrics(metrics: list[str]) -> list[str]:
    claims: list[str] = []
    if "product_level_claims" in metrics:
        claims.append("product_level_review_claims")
    if "market_level_claims" in metrics:
        claims.append("market_level_review_claims")
    return claims


def _issue_id(reason: str) -> UUID:
    return uuid5(NAMESPACE_URL, f"m04-evidence-gate:{reason}")
