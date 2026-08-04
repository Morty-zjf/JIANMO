"""TC-14 deterministic inventory formulas and standard-demo isolation."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import datetime
from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from cross_border_agent.schemas import (
    DataBasis,
    EvidenceStatus,
    InventoryAnalysisInput,
    InventoryAnalysisResult,
    InventoryInputRecord,
    ModuleResultHeader,
    ReadinessStatus,
    TypedValue,
    ValueOrigin,
    ValueStatus,
)

DEMO_CLAIM_LIMIT = "仅证明公式功能，不构成真实备货建议"


@dataclass(frozen=True)
class InventoryFormulaConfig:
    config_version: str
    approved: bool
    demo_only: bool
    z_value: Decimal
    unit_rounding: str
    coverage_decimal_places: int


def load_inventory_formula_config(path: Path) -> InventoryFormulaConfig:
    payload = json.loads(path.read_text(encoding="utf-8"))
    config = InventoryFormulaConfig(
        config_version=payload["config_version"],
        approved=bool(payload["approved"]),
        demo_only=bool(payload["demo_only"]),
        z_value=Decimal(str(payload["z_value"])),
        unit_rounding=payload["unit_rounding"],
        coverage_decimal_places=int(payload["coverage_decimal_places"]),
    )
    if (
        config.config_version != "inventory_formula_demo_v1"
        or not config.approved
        or not config.demo_only
    ):
        raise ValueError("CONFIG_NOT_APPROVED: only the approved standard demo is supported")
    if config.z_value < 0 or config.unit_rounding != "ceil" or config.coverage_decimal_places != 2:
        raise ValueError("CONTRACT_VALIDATION_ERROR: unsupported inventory formula configuration")
    return config


def calculate_inventory_metrics(
    analysis_input: InventoryAnalysisInput,
    inventory: InventoryInputRecord,
    *,
    config_path: Path,
    calculated_at: datetime,
) -> InventoryAnalysisResult:
    """Calculate TC-14 metrics with no external, LLM, or purchasing side effects."""
    config = load_inventory_formula_config(config_path)
    _validate_inputs(analysis_input, inventory, config)

    sales = _required_known(inventory.average_daily_sales, "average_daily_sales")
    demand_stddev = _required_known(inventory.demand_stddev, "demand_stddev")
    lead_time = _required_known(inventory.lead_time_days, "lead_time_days")
    service_level = _required_known(inventory.service_level, "service_level")
    safety_stock = _ceil(config.z_value * demand_stddev * lead_time.sqrt())
    reorder_point = _ceil(sales * lead_time + safety_stock)
    coverage = _coverage(inventory.on_hand_units, sales, config.coverage_decimal_places)
    validity = (
        "function_only"
        if inventory.basis is DataBasis.STANDARD_DEMO
        else "validated_for_scenario"
    )
    claim_limit = (
        DEMO_CLAIM_LIMIT
        if inventory.basis is DataBasis.STANDARD_DEMO
        else "Formula output is limited to the supplied scenario and is not a purchasing action."
    )
    trace = {
        "formula_config_version": config.config_version,
        "z_value": str(config.z_value),
        "average_daily_sales": str(sales),
        "demand_stddev": str(demand_stddev),
        "lead_time_days": str(lead_time),
        "service_level": str(service_level),
        "on_hand_units": "unknown"
        if inventory.on_hand_units is None or inventory.on_hand_units.value is None
        else str(inventory.on_hand_units.value),
        "safety_stock": "ceil(z * demand_stddev * sqrt(lead_time_days))",
        "reorder_point": "ceil(average_daily_sales * lead_time_days + safety_stock_units)",
        "inventory_coverage_days": "round(on_hand_units / average_daily_sales, 2)",
        "rounding_rule": analysis_input.rounding_rule,
    }
    output_values = {
        "average_daily_sales": str(sales),
        "safety_stock_units": str(safety_stock),
        "reorder_point_units": str(reorder_point),
        "inventory_coverage_days": None if coverage is None else str(coverage),
        "formula_trace": trace,
    }
    result_hash = hashlib.sha256(
        json.dumps(output_values, ensure_ascii=False, sort_keys=True).encode("utf-8")
    ).hexdigest()
    header = ModuleResultHeader(
        result_id=uuid5(
            NAMESPACE_URL,
            f"{analysis_input.header.task_id}:{analysis_input.header.scenario_id}:"
            f"{analysis_input.inventory_input_ref}:{config.config_version}",
        ),
        task_id=analysis_input.header.task_id,
        scenario_id=analysis_input.header.scenario_id,
        request_version=analysis_input.header.request_version,
        module=analysis_input.header.module,
        run_mode=analysis_input.header.run_mode,
        readiness_status=ReadinessStatus.READY,
        data_basis=inventory.basis,
        evidence_status=EvidenceStatus.LIMITED,
        calculated_at=calculated_at,
        result_hash=result_hash,
        prohibited_claims=["real_inventory_replenishment_recommendation"]
        if inventory.basis is DataBasis.STANDARD_DEMO
        else [],
    )
    return InventoryAnalysisResult(
        header=header,
        average_daily_sales=_calculated(sales, inventory.source_ref),
        safety_stock_units=_calculated(safety_stock, inventory.source_ref),
        reorder_point_units=_calculated(reorder_point, inventory.source_ref),
        inventory_coverage_days=_unknown(inventory.source_ref)
        if coverage is None
        else _calculated(coverage, inventory.source_ref),
        service_level=inventory.service_level,
        lead_time_days=inventory.lead_time_days,
        formula_trace=trace,
        business_validity=validity,
        claim_limit=claim_limit,
    )


def _validate_inputs(
    analysis_input: InventoryAnalysisInput,
    inventory: InventoryInputRecord,
    config: InventoryFormulaConfig,
) -> None:
    if analysis_input.inventory_input_ref != inventory.inventory_input_id:
        raise ValueError("VERSION_MISMATCH: inventory input reference does not match")
    if analysis_input.formula_config_version != config.config_version:
        raise ValueError("VERSION_MISMATCH: formula configuration does not match")
    if analysis_input.header.config_version != config.config_version:
        raise ValueError("VERSION_MISMATCH: header configuration does not match")
    if inventory.basis is not DataBasis.STANDARD_DEMO:
        raise ValueError("CONFIG_NOT_APPROVED: only standard demo inventory inputs are supported")


def _required_known(value: TypedValue[Decimal], field_name: str) -> Decimal:
    if value.status is not ValueStatus.KNOWN or value.value is None:
        raise ValueError(f"CONTRACT_VALIDATION_ERROR: {field_name} must be known")
    return value.value


def _ceil(value: Decimal) -> Decimal:
    return value.to_integral_value(rounding=ROUND_CEILING)


def _coverage(
    on_hand: TypedValue[Decimal] | None, sales: Decimal, decimal_places: int
) -> Decimal | None:
    if (
        on_hand is None
        or on_hand.status is not ValueStatus.KNOWN
        or on_hand.value is None
        or sales == 0
    ):
        return None
    return (on_hand.value / sales).quantize(
        Decimal(1).scaleb(-decimal_places), rounding=ROUND_HALF_UP
    )


def _calculated(value: Decimal, source_ref: object) -> TypedValue[Decimal]:
    return TypedValue(value, ValueStatus.KNOWN, ValueOrigin.CALCULATED, source_ref=source_ref)


def _unknown(source_ref: object) -> TypedValue[Decimal]:
    return TypedValue(None, ValueStatus.UNKNOWN, ValueOrigin.CALCULATED, source_ref=source_ref)
