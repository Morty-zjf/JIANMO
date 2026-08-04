"""TC-16 deterministic aggregation of explicitly supplied, evidence-bound Demo scores."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from uuid import NAMESPACE_URL, UUID, uuid5

from cross_border_agent.schemas import (
    AnalysisRequest,
    DecisionResult,
    Evidence,
    EvidenceGateResult,
    EvidenceStatus,
    GateScope,
    ModuleCode,
    RecommendationStatus,
    RunMode,
    ScoreComponent,
    ScoreDimension,
    VetoRecord,
)


@dataclass(frozen=True)
class ScoringDimensionConfig:
    weight: Decimal
    direction: str
    minimum: Decimal
    maximum: Decimal


@dataclass(frozen=True)
class VetoRuleConfig:
    rule_id: str
    recommendation: RecommendationStatus


@dataclass(frozen=True)
class ScoringConfig:
    config_version: str
    dimensions: dict[ScoreDimension, ScoringDimensionConfig]
    thresholds: dict[str, Decimal]
    veto_rules: list[VetoRuleConfig]


def load_scoring_config(path: Path) -> ScoringConfig:
    """Load the approved, demo-only score aggregation configuration."""
    payload = json.loads(path.read_text(encoding="utf-8"))
    try:
        dimensions = {
            ScoreDimension(name): ScoringDimensionConfig(
                weight=Decimal(str(item["weight"])),
                direction=item["direction"],
                minimum=Decimal(str(item["normalization"]["minimum"])),
                maximum=Decimal(str(item["normalization"]["maximum"])),
            )
            for name, item in payload["dimensions"].items()
        }
        config = ScoringConfig(
            config_version=payload["config_version"],
            dimensions=dimensions,
            thresholds={
                name: Decimal(str(value))
                for name, value in payload["recommendation_thresholds"].items()
            },
            veto_rules=[
                VetoRuleConfig(item["rule_id"], RecommendationStatus(item["recommendation"]))
                for item in payload["veto_rules"]
            ],
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError("CONTRACT_VALIDATION_ERROR: invalid scoring configuration") from exc
    if (
        config.config_version != "demo_scoring_v1"
        or payload.get("approved") is not True
        or payload.get("approval_status") != "approved"
        or payload.get("demo_only") is not True
        or payload.get("production_use") != "prohibited"
    ):
        raise ValueError("CONFIG_NOT_APPROVED: scoring configuration is not approved Demo-only")
    if set(config.dimensions) != set(ScoreDimension) or sum(
        item.weight for item in config.dimensions.values()
    ) != Decimal("1"):
        raise ValueError("CONTRACT_VALIDATION_ERROR: seven score dimensions must have unit weight")
    if any(
        item.weight <= 0
        or item.minimum >= item.maximum
        or item.direction not in {"higher_is_better", "lower_is_better"}
        for item in config.dimensions.values()
    ):
        raise ValueError("CONTRACT_VALIDATION_ERROR: invalid score dimension configuration")
    if set(config.thresholds) != {"enter", "pilot", "hold"} or not (
        config.thresholds["enter"] >= config.thresholds["pilot"] >= config.thresholds["hold"]
    ):
        raise ValueError("CONTRACT_VALIDATION_ERROR: invalid recommendation thresholds")
    if len({rule.rule_id for rule in config.veto_rules}) != len(config.veto_rules):
        raise ValueError("CONTRACT_VALIDATION_ERROR: duplicate veto rules")
    return config


def calculate_opportunity_decision(
    *,
    request: AnalysisRequest,
    gate: EvidenceGateResult,
    score_inputs: dict[ScoreDimension, Decimal],
    module_result_ids_by_dimension: dict[ScoreDimension, list[UUID]],
    evidence_ids_by_dimension: dict[ScoreDimension, list[UUID]],
    evidence: list[Evidence],
    config_path: Path,
    calculated_at: datetime,
    triggered_veto_evidence: dict[str, list[UUID]] | None = None,
) -> DecisionResult:
    """Validate and aggregate the current Demo scorecard without inventing raw metrics."""
    config = load_scoring_config(config_path)
    _validate_gate(request, gate)
    _require_complete_dimensions(score_inputs, "score inputs")
    _require_complete_dimensions(module_result_ids_by_dimension, "module-result references")
    _require_complete_dimensions(evidence_ids_by_dimension, "evidence references")
    available_result_ids = {
        result_id
        for result_id in gate.evaluated_module_result_ids.values()
        if result_id is not None
    }
    available_evidence_ids = {item.evidence_id for item in evidence}
    if len(available_evidence_ids) != len(evidence):
        raise ValueError("RESULT_INTEGRITY_ERROR: duplicate evidence_id")

    components = []
    for dimension in ScoreDimension:
        raw_score = score_inputs[dimension]
        rule = config.dimensions[dimension]
        if raw_score < rule.minimum or raw_score > rule.maximum:
            raise ValueError(f"CONTRACT_VALIDATION_ERROR: {dimension.value} score is out of range")
        result_ids = module_result_ids_by_dimension[dimension]
        evidence_ids = evidence_ids_by_dimension[dimension]
        if not result_ids or not evidence_ids:
            raise ValueError(
                "CONTRACT_VALIDATION_ERROR: score inputs require result and evidence references"
            )
        if not set(result_ids) <= available_result_ids:
            raise ValueError("RESULT_INTEGRITY_ERROR: score references unknown module result")
        if not set(evidence_ids) <= available_evidence_ids:
            raise ValueError("RESULT_INTEGRITY_ERROR: score references unknown evidence")
        normalized = (raw_score - rule.minimum) / (rule.maximum - rule.minimum) * Decimal("100")
        if rule.direction == "lower_is_better":
            normalized = Decimal("100") - normalized
        components.append(
            ScoreComponent(
                dimension=dimension,
                score=normalized,
                weight=rule.weight,
                computable=True,
                reason_codes=["explicit_demo_score_input"],
                module_result_ids=sorted(set(result_ids), key=str),
                evidence_ids=sorted(set(evidence_ids), key=str),
            )
        )

    vetoes = _evaluate_vetoes(
        config.veto_rules, triggered_veto_evidence or {}, available_evidence_ids
    )
    triggered = [item for item in vetoes if item.triggered]
    if triggered:
        if any(
            rule.recommendation is not RecommendationStatus.REJECT
            for rule in config.veto_rules
            if rule.rule_id in {item.rule_id for item in triggered}
        ):
            raise ValueError(
                "CONTRACT_VALIDATION_ERROR: non-reject veto cannot create DecisionResult"
            )
        recommendation = RecommendationStatus.REJECT
        overall_score = sum(
            component.score * component.weight
            for component in components
            if component.score is not None
        )
        risks = [f"veto:{item.rule_id}" for item in triggered]
    else:
        overall_score = sum(
            component.score * component.weight
            for component in components
            if component.score is not None
        )
        recommendation = _recommendation(overall_score, config.thresholds)
        risks = ["demo_only_scoring"]
    payload = {
        "gate_result_id": str(gate.gate_result_id),
        "scores": {component.dimension.value: str(component.score) for component in components},
        "vetoes": {item.rule_id: item.triggered for item in vetoes},
        "config_version": config.config_version,
    }
    return DecisionResult(
        decision_id=uuid5(NAMESPACE_URL, json.dumps(payload, sort_keys=True)),
        task_id=request.task_id,
        scenario_id=request.scenario_id,
        request_version=request.request_version,
        gate_result_id=gate.gate_result_id,
        score_components=components,
        overall_score=overall_score,
        recommendation=recommendation,
        vetoes=vetoes,
        recommended_price_min=None,
        recommended_price_max=None,
        recommended_features=[],
        features_to_avoid=[],
        main_risks=risks,
        data_gaps=[],
        confidence=None,
        scoring_config_version=config.config_version,
        calculated_at=calculated_at,
    )


def _validate_gate(request: AnalysisRequest, gate: EvidenceGateResult) -> None:
    if (
        request.run_mode is not RunMode.FULL_DECISION
        or request.selected_module is not None
        or gate.scope is not GateScope.FULL_DECISION_SCOPE
        or gate.evidence_status is not EvidenceStatus.SUFFICIENT
        or not gate.may_calculate_decision
    ):
        raise ValueError(
            "CONTRACT_VALIDATION_ERROR: full_decision_scope with sufficient evidence is required"
        )
    if (
        gate.task_id != request.task_id
        or gate.scenario_id != request.scenario_id
        or gate.request_version != request.request_version
    ):
        raise ValueError("VERSION_MISMATCH: gate does not match analysis request")
    if set(gate.evaluated_module_result_ids) != set(ModuleCode) or any(
        result_id is None for result_id in gate.evaluated_module_result_ids.values()
    ):
        raise ValueError("RESULT_INTEGRITY_ERROR: full gate requires all module results")


def _require_complete_dimensions(values: dict[ScoreDimension, object], name: str) -> None:
    if set(values) != set(ScoreDimension):
        raise ValueError(
            f"CONTRACT_VALIDATION_ERROR: seven complete score inputs are required ({name})"
        )


def _evaluate_vetoes(
    rules: list[VetoRuleConfig],
    triggered_evidence: dict[str, list[UUID]],
    available_evidence_ids: set[UUID],
) -> list[VetoRecord]:
    unknown_rules = set(triggered_evidence) - {rule.rule_id for rule in rules}
    if unknown_rules:
        raise ValueError("CONTRACT_VALIDATION_ERROR: unknown veto rule")
    records = []
    for rule in rules:
        evidence_ids = sorted(set(triggered_evidence.get(rule.rule_id, [])), key=str)
        if evidence_ids and not set(evidence_ids) <= available_evidence_ids:
            raise ValueError("RESULT_INTEGRITY_ERROR: veto references unknown evidence")
        records.append(
            VetoRecord(
                veto_id=uuid5(NAMESPACE_URL, f"{rule.rule_id}:{','.join(map(str, evidence_ids))}"),
                rule_id=rule.rule_id,
                triggered=bool(evidence_ids),
                reason=(
                    f"{rule.rule_id} triggered by registered evidence."
                    if evidence_ids
                    else f"{rule.rule_id} not triggered."
                ),
                evidence_ids=evidence_ids,
                needs_manual_review=bool(evidence_ids),
            )
        )
    return records


def _recommendation(overall_score: Decimal, thresholds: dict[str, Decimal]) -> RecommendationStatus:
    if overall_score >= thresholds["enter"]:
        return RecommendationStatus.ENTER
    if overall_score >= thresholds["pilot"]:
        return RecommendationStatus.PILOT
    return RecommendationStatus.HOLD
