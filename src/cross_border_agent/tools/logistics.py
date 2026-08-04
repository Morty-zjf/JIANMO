"""TC-12 controlled-demo logistics calculations; no external carrier claims."""

import json
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from cross_border_agent.schemas import (
    DataBasis,
    EvidenceStatus,
    LogisticsInput,
    LogisticsResult,
    ModuleResultHeader,
    MoneyValue,
    ReadinessStatus,
    ShippingModeAssessment,
    TypedValue,
    ValueOrigin,
    ValueStatus,
)


@dataclass(frozen=True)
class LogisticsDemoRule:
    rule_id: str
    volumetric_divisor: Decimal
    max_weight_kg: Decimal
    rate_per_kg: Decimal | None
    claim_limit: str = "仅证明物流公式功能，不构成真实承运商覆盖、可运性或报价结论。"


def load_logistics_demo_rule(path: Path) -> LogisticsDemoRule:
    """Load a committed, explicitly non-real-time controlled-demo rule."""
    payload = json.loads(path.read_text(encoding="utf-8"))
    if (
        payload.get("basis") != "standard_demo"
        or payload.get("demo_only") is not True
        or payload.get("business_validity") != "function_only"
        or payload.get("real_time") is not False
    ):
        raise ValueError("CONTRACT_VALIDATION_ERROR: logistics rule must be a controlled demo")
    return LogisticsDemoRule(
        payload["rule_id"],
        Decimal(payload["volumetric_divisor"]),
        Decimal(payload["max_weight_kg"]),
        Decimal(payload["rate_per_kg"]),
        payload["claim_limit"],
    )


@dataclass(frozen=True)
class LogisticsAssessment:
    actual_weight_kg: Decimal | None
    volumetric_weight_kg: Decimal | None
    chargeable_weight_kg: Decimal | None
    availability: str
    estimated_cost: Decimal | None
    reason_codes: list[str]
    special_handling_flags: list[str]
    claim_limit: str
    llm_calls: int = 0


def assess_logistics_fit(
    *,
    weight_kg: Decimal | None,
    length_cm: Decimal | None,
    width_cm: Decimal | None,
    height_cm: Decimal | None,
    has_battery: bool | None,
    rule: LogisticsDemoRule | None,
) -> LogisticsAssessment:
    if any(value is None or value <= 0 for value in (weight_kg, length_cm, width_cm, height_cm)):
        raise ValueError(
            "CONTRACT_VALIDATION_ERROR: positive package dimensions and weight are required"
        )
    flags = (
        ["battery_unknown_requires_manual_review"]
        if has_battery is None
        else (["battery_restriction"] if has_battery else [])
    )
    if rule is None:
        return LogisticsAssessment(
            weight_kg,
            None,
            None,
            "unknown",
            None,
            ["RULE_UNAVAILABLE"],
            flags,
            "No transport or cost claim without rules.",
        )
    volumetric = length_cm * width_cm * height_cm / rule.volumetric_divisor
    chargeable = max(weight_kg, volumetric)
    if has_battery is None:
        return LogisticsAssessment(
            weight_kg,
            volumetric,
            chargeable,
            "unknown",
            None,
            ["BATTERY_STATUS_UNKNOWN", rule.rule_id],
            flags,
            rule.claim_limit,
        )
    if has_battery:
        return LogisticsAssessment(
            weight_kg,
            volumetric,
            chargeable,
            "unavailable",
            None,
            ["BATTERY_RESTRICTED", rule.rule_id],
            flags,
            rule.claim_limit,
        )
    if chargeable > rule.max_weight_kg:
        return LogisticsAssessment(
            weight_kg,
            volumetric,
            chargeable,
            "unavailable",
            None,
            ["WEIGHT_LIMIT_EXCEEDED", rule.rule_id],
            flags,
            rule.claim_limit,
        )
    cost = None if rule.rate_per_kg is None else chargeable * rule.rate_per_kg
    return LogisticsAssessment(
        weight_kg,
        volumetric,
        chargeable,
        "available",
        cost,
        [rule.rule_id],
        flags,
        rule.claim_limit,
    )


def assess_logistics_contract(
    logistics_input: LogisticsInput,
    rule: LogisticsDemoRule | None,
    calculated_at: datetime,
) -> LogisticsResult:
    product = logistics_input.candidate_product
    assessment = assess_logistics_fit(
        weight_kg=product.weight_kg.value,
        length_cm=product.length_cm.value,
        width_cm=product.width_cm.value,
        height_cm=product.height_cm.value,
        has_battery=product.has_battery.value,
        rule=rule,
    )
    source_ref = product.source_ref

    def known(value: Decimal) -> TypedValue[Decimal]:
        return TypedValue(value, ValueStatus.KNOWN, ValueOrigin.CALCULATED, source_ref)

    def unknown() -> TypedValue[Decimal]:
        return TypedValue(None, ValueStatus.UNKNOWN, ValueOrigin.CALCULATED, source_ref)

    header = ModuleResultHeader(
        result_id=uuid5(
            NAMESPACE_URL,
            f"m06:{logistics_input.header.task_id}:{rule.rule_id if rule else 'none'}",
        ),
        task_id=logistics_input.header.task_id,
        scenario_id=logistics_input.header.scenario_id,
        request_version=logistics_input.header.request_version,
        module=logistics_input.header.module,
        run_mode=logistics_input.header.run_mode,
        readiness_status=ReadinessStatus.DEGRADED,
        data_basis=DataBasis.STANDARD_DEMO,
        evidence_status=EvidenceStatus.LIMITED,
        calculated_at=calculated_at,
        result_hash="controlled-demo-m06",
        prohibited_claims=["real_carrier_coverage_claim"],
    )
    cost = (
        None
        if assessment.estimated_cost is None
        else MoneyValue(
            assessment.estimated_cost, "DEMO", ValueStatus.KNOWN, ValueOrigin.CALCULATED, source_ref
        )
    )
    mode = ShippingModeAssessment(
        rule.rule_id if rule else "unknown",
        assessment.availability,
        assessment.reason_codes,
        cost,
        None,
        [],
    )
    return LogisticsResult(
        header,
        product.weight_kg,
        unknown()
        if assessment.volumetric_weight_kg is None
        else known(assessment.volumetric_weight_kg),
        unknown()
        if assessment.chargeable_weight_kg is None
        else known(assessment.chargeable_weight_kg),
        None,
        assessment.special_handling_flags,
        [mode],
        [],
        [],
    )
