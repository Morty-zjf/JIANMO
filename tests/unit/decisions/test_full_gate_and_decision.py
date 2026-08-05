from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from uuid import UUID, uuid4

import pytest

from cross_border_agent.schemas import (
    AnalysisRequest,
    AnalysisScope,
    DataBasis,
    DataSource,
    Evidence,
    EvidenceGateResult,
    EvidenceStatus,
    GateScope,
    ModuleCode,
    ModuleResultHeader,
    ReadinessStatus,
    RunMode,
    ScoreDimension,
)
from cross_border_agent.tools.evidence_gate import evaluate_full_evidence_gate
from cross_border_agent.tools.opportunity_decision import calculate_opportunity_decision

NOW = datetime(2026, 8, 5, tzinfo=timezone.utc)
GATE_CONFIG_PATH = Path("demo/gate_config.json")
SCORING_CONFIG_PATH = Path("demo/scoring_config.json")
UNAPPROVED_SCORING_CONFIG_PATH = Path("tests/fixtures/decisions/unapproved_scoring_config.json")
MODULES = tuple(ModuleCode)
DIMENSIONS = tuple(ScoreDimension)


@pytest.mark.parametrize("missing_module", MODULES)
def test_full_gate_preserves_all_module_keys_when_any_required_result_is_missing(
    missing_module: ModuleCode,
) -> None:
    inputs = _full_gate_inputs()
    inputs["module_results"][missing_module] = None

    result = evaluate_full_evidence_gate(**inputs)

    assert set(result.evaluated_module_result_ids) == set(MODULES)
    assert result.evaluated_module_result_ids[missing_module] is None
    assert result.evidence_status is EvidenceStatus.INSUFFICIENT_EVIDENCE
    assert result.may_calculate_decision is False
    assert f"missing_module_result:{missing_module.value}" in result.missing_requirements


def test_full_gate_rejects_unknown_license_and_expired_policy_evidence() -> None:
    inputs = _full_gate_inputs()
    sources = inputs["sources"]
    sources[0].license_or_permission = "unknown"
    sources[2].effective_to = NOW.date() - timedelta(days=1)

    result = evaluate_full_evidence_gate(**inputs)

    assert result.evidence_status is EvidenceStatus.INSUFFICIENT_EVIDENCE
    assert "confirm_source_license:M03" in result.missing_requirements
    assert "provide_current_source:M05" in result.missing_requirements


def test_demo_gate_does_not_treat_non_demo_module_results_as_sufficient() -> None:
    inputs = _full_gate_inputs()
    inputs["module_results"][ModuleCode.M03].data_basis = DataBasis.REAL_OBSERVATION

    result = evaluate_full_evidence_gate(**inputs)

    assert result.evidence_status is EvidenceStatus.INSUFFICIENT_EVIDENCE
    assert "non_demo_result:M03" in result.missing_requirements


def test_full_gate_is_sufficient_only_for_full_decision_with_all_valid_module_evidence() -> None:
    result = evaluate_full_evidence_gate(**_full_gate_inputs())

    assert result.scope is GateScope.FULL_DECISION_SCOPE
    assert result.module is None
    assert result.evidence_status is EvidenceStatus.SUFFICIENT
    assert result.may_generate_report is True
    assert result.may_calculate_decision is True


def test_decision_requires_sufficient_full_gate() -> None:
    inputs = _decision_inputs()
    inputs["gate"] = _gate(EvidenceStatus.LIMITED, may_calculate_decision=False)

    with pytest.raises(ValueError, match="full_decision_scope.*sufficient"):
        calculate_opportunity_decision(**inputs)


@pytest.mark.parametrize(
    ("score", "recommendation"),
    [
        (Decimal("80"), "enter"),
        (Decimal("60"), "pilot"),
        (Decimal("40"), "hold"),
        (Decimal("39"), "hold"),
    ],
)
def test_decision_uses_demo_weights_and_threshold_boundaries(
    score: Decimal, recommendation: str
) -> None:
    inputs = _decision_inputs(score=score)

    result = calculate_opportunity_decision(**inputs)

    assert result.overall_score == score
    assert result.recommendation.value == recommendation
    assert {component.dimension for component in result.score_components} == set(DIMENSIONS)
    assert all(component.computable for component in result.score_components)
    assert sum(
        component.weight for component in result.score_components if component.weight
    ) == Decimal("1")


def test_decision_rejects_only_vetoes_with_registered_evidence() -> None:
    inputs = _decision_inputs(score=Decimal("90"))
    evidence_id = inputs["evidence"][0].evidence_id
    inputs["triggered_veto_evidence"] = {"prohibited_product": [evidence_id]}

    result = calculate_opportunity_decision(**inputs)

    assert result.recommendation.value == "reject"
    assert result.vetoes[0].triggered is True
    assert result.vetoes[0].evidence_ids == [evidence_id]


def test_decision_rejects_unapproved_config_and_missing_dimension_without_averaging() -> None:
    with pytest.raises(ValueError, match="CONFIG_NOT_APPROVED"):
        calculate_opportunity_decision(
            **_decision_inputs(config_path=UNAPPROVED_SCORING_CONFIG_PATH)
        )

    incomplete = _decision_inputs()
    incomplete["score_inputs"].pop(ScoreDimension.INVENTORY)
    with pytest.raises(ValueError, match="seven complete score inputs"):
        calculate_opportunity_decision(**incomplete)


def _full_gate_inputs() -> dict[str, object]:
    task_id = uuid4()
    scenario_id = uuid4()
    source_ids = {module: uuid4() for module in MODULES}
    evidence = [
        Evidence(
            evidence_id=uuid4(),
            task_id=task_id,
            scenario_id=scenario_id,
            evidence_type="controlled_demo",
            source_ref=source_ids[module],
            locator=f"demo/{module.value}",
            summary=f"{module.value} fixture evidence",
            content_hash="a" * 64,
            module=module,
            effective_at=NOW.date() - timedelta(days=1),
            retrieved_at=NOW - timedelta(days=1),
        )
        for module in MODULES
    ]
    results = {
        module: ModuleResultHeader(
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
            result_hash=f"{module.value.lower()}-hash",
            evidence_ids=[item.evidence_id for item in evidence if item.module is module],
        )
        for module in MODULES
    }
    return {
        "request": _request(task_id, scenario_id),
        "module_results": results,
        "evidence": evidence,
        "sources": [
            DataSource(
                source_id=source_ids[module],
                source_name=f"{module.value} fixture",
                source_type="demo",
                official=False,
                real_time=False,
                license_or_permission="controlled_technical_demo",
                retrieved_at=NOW - timedelta(days=1),
                data_version="d1-v1",
            )
            for module in MODULES
        ],
        "config_path": GATE_CONFIG_PATH,
        "evaluated_at": NOW,
    }


def _decision_inputs(
    *, score: Decimal = Decimal("80"), config_path: Path = SCORING_CONFIG_PATH
) -> dict[str, object]:
    full_gate_inputs = _full_gate_inputs()
    gate = evaluate_full_evidence_gate(**full_gate_inputs)
    result_ids = {
        module: module_result.result_id
        for module, module_result in full_gate_inputs["module_results"].items()
        if module_result is not None
    }
    evidence = full_gate_inputs["evidence"]
    return {
        "request": full_gate_inputs["request"],
        "gate": gate,
        "score_inputs": {dimension: score for dimension in DIMENSIONS},
        "module_result_ids_by_dimension": {
            dimension: [result_ids[ModuleCode.M04]] for dimension in DIMENSIONS
        },
        "evidence_ids_by_dimension": {
            dimension: [evidence[0].evidence_id] for dimension in DIMENSIONS
        },
        "evidence": evidence,
        "config_path": config_path,
        "calculated_at": NOW,
    }


def _request(task_id: UUID, scenario_id: UUID) -> AnalysisRequest:
    return AnalysisRequest(
        task_id=task_id,
        scenario_id=scenario_id,
        request_version=1,
        run_mode=RunMode.FULL_DECISION,
        selected_module=None,
        objective="controlled decision test",
        scope=AnalysisScope(
            claim_scope="controlled technical demo",
            target_market="PH",
            category="small kitchen appliance",
        ),
        requested_by="test",
        requested_at=NOW,
    )


def _gate(status: EvidenceStatus, *, may_calculate_decision: bool) -> EvidenceGateResult:
    task_id = uuid4()
    scenario_id = uuid4()
    return EvidenceGateResult(
        gate_result_id=uuid4(),
        task_id=task_id,
        scenario_id=scenario_id,
        request_version=1,
        scope=GateScope.FULL_DECISION_SCOPE,
        module=None,
        evidence_status=status,
        evaluated_module_result_ids={module: uuid4() for module in MODULES},
        missing_requirements=[],
        prohibited_claims=[],
        manual_review_issue_ids=[],
        confidence_cap=None,
        may_generate_report=True,
        may_calculate_decision=may_calculate_decision,
        rule_config_version="demo_gate_v1",
        evaluated_at=NOW,
    )
