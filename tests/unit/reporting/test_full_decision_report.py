from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

from cross_border_agent.schemas import (
    DecisionResult,
    EvidenceGateResult,
    EvidenceStatus,
    GateScope,
    ModuleCode,
    RecommendationStatus,
    ScoreComponent,
    ScoreDimension,
)
from cross_border_agent.services.report_builder import build_full_decision_report
from cross_border_agent.storage import ArtifactStore


def test_full_decision_report_is_needs_review_and_carries_all_module_results(
    tmp_path: Path,
) -> None:
    task_id, scenario_id = uuid4(), uuid4()
    module_result_ids = {module: uuid4() for module in ModuleCode}
    gate = EvidenceGateResult(
        gate_result_id=uuid4(),
        task_id=task_id,
        scenario_id=scenario_id,
        request_version=1,
        scope=GateScope.FULL_DECISION_SCOPE,
        module=None,
        evidence_status=EvidenceStatus.SUFFICIENT,
        evaluated_module_result_ids=module_result_ids,
        missing_requirements=[],
        prohibited_claims=["production_decision_claims"],
        manual_review_issue_ids=[],
        confidence_cap=None,
        may_generate_report=True,
        may_calculate_decision=True,
        rule_config_version="demo_gate_v1",
        evaluated_at=datetime(2026, 8, 5, tzinfo=timezone.utc),
    )
    decision = DecisionResult(
        decision_id=uuid4(),
        task_id=task_id,
        scenario_id=scenario_id,
        request_version=1,
        gate_result_id=gate.gate_result_id,
        score_components=[
            ScoreComponent(
                dimension=dimension,
                score=Decimal("80"),
                weight=Decimal("0.1"),
                computable=True,
                reason_codes=["fixture"],
                module_result_ids=[module_result_ids[ModuleCode.M03]],
                evidence_ids=[uuid4()],
            )
            for dimension in ScoreDimension
        ],
        overall_score=Decimal("80"),
        recommendation=RecommendationStatus.ENTER,
        vetoes=[],
        recommended_price_min=None,
        recommended_price_max=None,
        recommended_features=[],
        features_to_avoid=[],
        main_risks=["demo_only_scoring"],
        data_gaps=[],
        confidence=None,
        scoring_config_version="demo_scoring_v1",
        calculated_at=datetime(2026, 8, 5, tzinfo=timezone.utc),
    )

    report, markdown = build_full_decision_report(
        gate=gate,
        decision=decision,
        claim_scope="controlled technical demo only",
        store=ArtifactStore(tmp_path / "artifacts"),
        generated_at=datetime(2026, 8, 5, tzinfo=timezone.utc),
    )

    assert report.header.review_status.value == "needs_review"
    assert set(report.module_result_ids) == set(ModuleCode)
    assert report.decision_id == decision.decision_id
    assert "demo_only" in markdown
