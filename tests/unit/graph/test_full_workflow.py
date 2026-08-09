from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import pytest

from cross_border_agent.graph.full_workflow import build_d1_full_workflow
from cross_border_agent.graph.nodes import FullModuleRun
from cross_border_agent.schemas import (
    AnalysisRequest,
    AnalysisScope,
    ApprovalAction,
    CandidateProduct,
    DataBasis,
    DataSource,
    Evidence,
    EvidenceStatus,
    ModuleCode,
    ModuleResultHeader,
    MoneyValue,
    ReadinessStatus,
    RunMode,
    TypedValue,
    ValueOrigin,
    ValueStatus,
)
from cross_border_agent.storage import ArtifactStore

NOW = datetime(2026, 8, 5, tzinfo=timezone.utc)


def test_full_workflow_routes_sufficient_results_to_decision_report(tmp_path: Path) -> None:
    result = _workflow(tmp_path, missing_module=None).run("sufficient")

    assert result.interrupted is True
    assert result.state["stage"] == "N12W"
    assert result.state["report_type"] == "decision_report"
    assert result.state["gate_status"] == "sufficient"
    assert result.state["decision_id"]
    assert set(result.state["module_result_ids"]) == {module.value for module in ModuleCode}


def test_d1_factory_assembles_production_workflow_from_real_module_runner(tmp_path: Path) -> None:
    request, run_module = _request_and_runner(missing_module=None)
    workflow = build_d1_full_workflow(
        request=request,
        run_module=run_module,
        project_root=Path(__file__).parents[3],
        artifacts_root=tmp_path / "artifacts",
        checkpoint_root=tmp_path / "checkpoints",
        audit_path=tmp_path / "audit.jsonl",
        evaluated_at=NOW,
    )

    result = workflow.run("d1-factory")

    assert result.interrupted is True
    assert result.state["report_type"] == "decision_report"


@pytest.mark.local_assets
def test_d1_factory_runs_real_demo_assets_to_a_decision_report(tmp_path: Path) -> None:
    request = _d1_request()
    workflow = build_d1_full_workflow(
        request=request,
        project_root=Path(__file__).parents[3],
        artifacts_root=tmp_path / "artifacts",
        checkpoint_root=tmp_path / "checkpoints",
        audit_path=tmp_path / "audit.jsonl",
        evaluated_at=NOW,
    )

    result = workflow.run("d1-real-assets")

    assert result.interrupted is True
    assert result.state["report_type"] == "decision_report"
    assert result.state["gate_status"] == "sufficient"
    assert result.state["local_ml_calls"] == 2
    assert set(result.state["module_execution_status"].values()) == {"completed"}
    report_path = ArtifactStore(tmp_path / "artifacts").resolve(
        str(result.state["report_header"]["content_ref"])
    )
    assert "demo_only" in report_path.read_text(encoding="utf-8")


@pytest.mark.local_assets
def test_d1_factory_reports_gap_when_real_candidate_inputs_are_missing(tmp_path: Path) -> None:
    request = replace(_d1_request(), candidate_product=None)
    workflow = build_d1_full_workflow(
        request=request,
        project_root=Path(__file__).parents[3],
        artifacts_root=tmp_path / "artifacts",
        checkpoint_root=tmp_path / "checkpoints",
        audit_path=tmp_path / "audit.jsonl",
        evaluated_at=NOW,
    )

    result = workflow.run("d1-real-gap")

    assert result.interrupted is True
    assert result.state["report_type"] == "gap_report"
    assert result.state["module_execution_status"][ModuleCode.M06.value] == "blocked"
    assert result.state["module_execution_status"][ModuleCode.M08.value] == "blocked"


def test_full_workflow_routes_missing_module_to_gap_report_without_scoring(tmp_path: Path) -> None:
    result = _workflow(tmp_path, missing_module=ModuleCode.M06).run("missing-m06")

    assert result.interrupted is True
    assert result.state["stage"] == "N12W"
    assert result.state["report_type"] == "gap_report"
    assert result.state["gate_status"] == "insufficient_evidence"
    assert "decision_id" not in result.state
    assert result.state["module_execution_status"][ModuleCode.M06.value] == "blocked"


def test_full_workflow_keeps_failed_module_local_and_preserves_call_count(tmp_path: Path) -> None:
    workflow = _workflow(
        tmp_path,
        missing_module=ModuleCode.M04,
        missing_status="failed",
        local_ml_calls={ModuleCode.M03: 1, ModuleCode.M06: 2, ModuleCode.M07: 3},
    )
    result = workflow.run("failed-m04")

    assert result.state["report_type"] == "gap_report"
    assert "decision_id" not in result.state
    assert result.state["module_execution_status"][ModuleCode.M04.value] == "failed"
    assert result.state["local_ml_calls"] == 6


def test_full_workflow_requires_explicit_confirmation_to_resume(tmp_path: Path) -> None:
    workflow = _workflow(tmp_path, missing_module=None)
    paused = workflow.run("approval")
    header = paused.state["report_header"]

    resumed = workflow.resume(
        "approval",
        {
            "report_id": str(header["report_id"]),
            "report_version": header["report_version"],
            "report_hash": header["content_hash"],
            "actor_id": "reviewer",
            "action": ApprovalAction.ACCEPT.value,
            "explicit_confirmation": True,
            "idempotency_key": "approval-1",
        },
    )

    assert resumed.interrupted is False
    assert resumed.state["stage"] == "N12A"
    assert resumed.state["business_status"] == "accepted"


def _workflow(
    tmp_path: Path,
    missing_module: ModuleCode | None,
    missing_status: str = "blocked",
    local_ml_calls: dict[ModuleCode, int] | None = None,
) -> object:
    request, run_module = _request_and_runner(
        missing_module=missing_module,
        missing_status=missing_status,
        local_ml_calls=local_ml_calls,
    )
    return build_d1_full_workflow(
        request=request,
        run_module=run_module,
        project_root=Path(__file__).parents[3],
        artifacts_root=tmp_path / "artifacts",
        checkpoint_root=tmp_path / "checkpoints",
        audit_path=tmp_path / "audit.jsonl",
        evaluated_at=NOW,
    )


def _request_and_runner(
    *,
    missing_module: ModuleCode | None,
    missing_status: str = "blocked",
    local_ml_calls: dict[ModuleCode, int] | None = None,
) -> tuple[AnalysisRequest, object]:
    task_id, scenario_id, source_id = uuid4(), uuid4(), uuid4()
    request = AnalysisRequest(
        task_id=task_id,
        scenario_id=scenario_id,
        request_version=1,
        run_mode=RunMode.FULL_DECISION,
        objective="controlled demo decision",
        requested_by="test-user",
        requested_at=NOW,
        selected_module=None,
        scope=AnalysisScope(
            claim_scope="controlled technical demo only",
            target_market="PH",
            category="portable blender",
        ),
    )
    source = DataSource(
        source_id=source_id,
        source_name="D1 controlled fixture",
        source_type="demo",
        official=False,
        real_time=False,
        license_or_permission="controlled_demo",
        retrieved_at=NOW,
        data_version="d1",
        market="PH",
    )

    def run_module(module: ModuleCode) -> FullModuleRun:
        if module is missing_module:
            return FullModuleRun(result=None, evidence=[], sources=[source], status=missing_status)
        evidence = Evidence(
            evidence_id=uuid4(),
            task_id=task_id,
            scenario_id=scenario_id,
            evidence_type="controlled_fixture",
            source_ref=source.source_id,
            locator=f"demo/{module.value}",
            summary=f"controlled evidence for {module.value}",
            content_hash="fixture",
            module=module,
            retrieved_at=NOW,
        )
        result = ModuleResultHeader(
            result_id=uuid4(),
            task_id=task_id,
            scenario_id=scenario_id,
            request_version=1,
            module=module,
            run_mode=RunMode.FULL_DECISION,
            readiness_status=ReadinessStatus.READY,
            data_basis=DataBasis.STANDARD_DEMO,
            evidence_status=EvidenceStatus.SUFFICIENT,
            calculated_at=NOW,
            result_hash="fixture",
            evidence_ids=[evidence.evidence_id],
        )
        return FullModuleRun(
            result=result,
            evidence=[evidence],
            sources=[source],
            status="completed",
            local_ml_calls=(local_ml_calls or {}).get(module, 0),
        )

    return request, run_module


def _d1_request() -> AnalysisRequest:
    source_id = uuid4()

    def known_decimal(value: str) -> TypedValue[Decimal]:
        return TypedValue(Decimal(value), ValueStatus.KNOWN, ValueOrigin.STANDARD_DEMO, source_id)

    def known_bool(value: bool) -> TypedValue[bool]:
        return TypedValue(value, ValueStatus.KNOWN, ValueOrigin.STANDARD_DEMO, source_id)

    candidate = CandidateProduct(
        uuid4(),
        "D1 portable blender",
        MoneyValue(
            Decimal("12.50"),
            "USD",
            ValueStatus.KNOWN,
            ValueOrigin.STANDARD_DEMO,
            source_id,
        ),
        known_decimal("0.7"),
        known_decimal("22"),
        known_decimal("10"),
        known_decimal("10"),
        known_bool(True),
        known_bool(False),
        known_bool(False),
        known_bool(False),
        source_id,
    )
    return AnalysisRequest(
        task_id=uuid4(),
        scenario_id=uuid4(),
        request_version=1,
        run_mode=RunMode.FULL_DECISION,
        objective="controlled demo decision",
        requested_by="test-user",
        requested_at=NOW,
        scope=AnalysisScope("controlled technical demo only", "PH", "small kitchen appliance"),
        candidate_product=candidate,
    )
