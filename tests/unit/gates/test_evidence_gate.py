from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import pytest

from cross_border_agent.schemas import (
    AnalysisRequest,
    AnalysisScope,
    DataReadinessResult,
    DataSource,
    LocalMLRunMetadata,
    MLPurpose,
    ModuleCode,
    ReadinessStatus,
    ReviewInsightResult,
    RunMode,
)
from cross_border_agent.tools.evidence_gate import evaluate_evidence_gate

NOW = datetime(2026, 8, 4, tzinfo=timezone.utc)
CONFIG_PATH = Path("configs/gates/module_m04_poc.yaml")


def test_ready_m04_with_current_licensed_data_is_sufficient() -> None:
    result = evaluate_evidence_gate(**_inputs())

    assert result.evidence_status.value == "sufficient"
    assert result.may_generate_report is True
    assert result.may_calculate_decision is False
    assert set(result.evaluated_module_result_ids) == {ModuleCode.M04}
    assert result.evaluated_module_result_ids[ModuleCode.M04] is not None
    assert result.prohibited_claims == ["production_acceptance_claims"]


def test_degraded_m04_is_limited_and_keeps_prohibited_claims() -> None:
    result = evaluate_evidence_gate(
        **_inputs(
            readiness_status=ReadinessStatus.DEGRADED,
            disabled_metrics=["product_level_claims"],
            prohibited_claims=["product_level_review_claims"],
        )
    )

    assert result.evidence_status.value == "limited"
    assert result.may_generate_report is True
    assert result.prohibited_claims == [
        "product_level_review_claims",
        "production_acceptance_claims",
    ]


def test_blocked_m04_does_not_enter_the_evidence_gate() -> None:
    with pytest.raises(ValueError, match="ready or degraded"):
        evaluate_evidence_gate(**_inputs(readiness_status=ReadinessStatus.BLOCKED))


def test_unknown_license_or_expired_source_is_insufficient() -> None:
    unknown_license = evaluate_evidence_gate(**_inputs(license_or_permission="unknown"))
    expired = evaluate_evidence_gate(**_inputs(effective_to=date(2026, 8, 3)))

    assert unknown_license.evidence_status.value == "insufficient_evidence"
    assert expired.evidence_status.value == "insufficient_evidence"
    assert unknown_license.may_generate_report is False
    assert expired.missing_requirements == ["provide_current_source"]


def test_unavailable_model_quality_limits_m04_report() -> None:
    result = evaluate_evidence_gate(**_inputs(quality_metrics={"silhouette": None}))

    assert result.evidence_status.value == "limited"
    assert result.may_generate_report is True
    assert result.confidence_cap is None


def _inputs(
    *,
    readiness_status: ReadinessStatus = ReadinessStatus.READY,
    disabled_metrics: list[str] | None = None,
    prohibited_claims: list[str] | None = None,
    license_or_permission: str = "local_poc",
    effective_to: date | None = None,
    quality_metrics: dict[str, Decimal | None] | None = None,
) -> dict[str, object]:
    task_id = uuid4()
    scenario_id = uuid4()
    module_result_id = uuid4()
    return {
        "request": AnalysisRequest(
            task_id=task_id,
            scenario_id=scenario_id,
            request_version=1,
            run_mode=RunMode.MODULE_ANALYSIS,
            selected_module=ModuleCode.M04,
            objective="review analysis",
            scope=AnalysisScope(claim_scope="fixture dataset"),
            requested_by="test",
            requested_at=NOW,
        ),
        "readiness": DataReadinessResult(
            readiness_id=uuid4(),
            task_id=task_id,
            scenario_id=scenario_id,
            module=ModuleCode.M04,
            status=readiness_status,
            validation_config_version="readiness_d2_v1",
            evaluated_at=NOW,
            clean_data_refs=[] if readiness_status is ReadinessStatus.BLOCKED else [uuid4()],
            available_metrics=(
                [] if readiness_status is ReadinessStatus.BLOCKED else ["review_text_analysis"]
            ),
            disabled_metrics=disabled_metrics or [],
            warning_ids=[uuid4()] if readiness_status is ReadinessStatus.DEGRADED else [],
        ),
        "module_result_id": module_result_id,
        "source": DataSource(
            source_id=uuid4(),
            source_name="M04 fixture",
            source_type="user_upload",
            official=False,
            real_time=False,
            license_or_permission=license_or_permission,
            retrieved_at=NOW - timedelta(days=1),
            data_version="m04-fixture-v1",
            effective_to=effective_to,
        ),
        "insight": ReviewInsightResult(
            review_count=2,
            rating_distribution={"5": Decimal("1")},
            topics=[],
            positive_topic_ids=[],
            negative_topic_ids=[],
            unclassified_ratio=Decimal("1"),
            ml_run_ids=[uuid4()],
            product_association_coverage=Decimal("1"),
            market_association_coverage=Decimal("1"),
            prohibited_claims=prohibited_claims or [],
        ),
        "ml_runs": [
            LocalMLRunMetadata(
                ml_run_id=uuid4(),
                purpose=MLPurpose.EMBEDDING,
                model_name="fixture",
                model_version="v1",
                parameters={},
                random_seed=None,
                input_dataset_hash="a" * 64,
                sample_count=2,
                vector_dimension=2,
                quality_metrics={},
                applicable_languages=["en"],
                started_at=NOW,
                completed_at=NOW,
            ),
            LocalMLRunMetadata(
                ml_run_id=uuid4(),
                purpose=MLPurpose.CLUSTERING,
                model_name="fixture",
                model_version="v1",
                parameters={},
                random_seed=1,
                input_dataset_hash="a" * 64,
                sample_count=2,
                vector_dimension=None,
                quality_metrics=quality_metrics or {"silhouette": Decimal("0.5")},
                applicable_languages=["en"],
                started_at=NOW,
                completed_at=NOW,
            ),
        ],
        "config_path": CONFIG_PATH,
        "evaluated_at": NOW,
    }
