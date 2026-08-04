from datetime import date, datetime, timezone
from uuid import uuid4

from cross_border_agent.schemas import (
    AnalysisScope,
    ComplianceInput,
    DataBasis,
    DataReadinessResult,
    ModuleCode,
    ModuleInputHeader,
    ReadinessStatus,
    RiskLevel,
    RunMode,
    ValueStatus,
)
from cross_border_agent.tools.compliance_retrieval import retrieve_compliance_evidence


NOW = datetime(2026, 8, 4, tzinfo=timezone.utc)


def test_missing_policy_corpus_returns_unknown_without_evidence_or_llm() -> None:
    dataset_id = uuid4()
    header = ModuleInputHeader(
        task_id=uuid4(), scenario_id=uuid4(), request_version=1,
        run_mode=RunMode.MODULE_ANALYSIS, module=ModuleCode.M05,
        scope=AnalysisScope(claim_scope="policy corpus unavailable", target_market="PH", category="demo"),
        readiness_id=uuid4(), config_version="m05_policy_boundary_v1", as_of=NOW,
    )
    readiness = DataReadinessResult(
        readiness_id=header.readiness_id, task_id=header.task_id, scenario_id=header.scenario_id,
        module=ModuleCode.M05, status=ReadinessStatus.DEGRADED,
        validation_config_version="m05_policy_boundary_v1", evaluated_at=NOW,
        clean_data_refs=[dataset_id], available_metrics=["policy_scope"],
        disabled_metrics=["policy_evidence"], warning_ids=[uuid4()],
    )
    result, evidence, issues = retrieve_compliance_evidence(
        ComplianceInput(header, dataset_id, "PH", "demo", {"has_battery": ValueStatus.UNKNOWN}, [], date(2026, 8, 4)),
        readiness, [], DataBasis.STANDARD_DEMO, NOW,
    )

    assert result.risk_level is RiskLevel.UNKNOWN
    assert result.needs_manual_review is True
    assert result.citation_ids == []
    assert result.llm_calls == 0
    assert evidence == []
    assert issues[0].code == "INSUFFICIENT_EVIDENCE"
