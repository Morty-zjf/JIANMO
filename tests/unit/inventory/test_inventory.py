import json
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import pytest

from cross_border_agent.schemas import (
    AnalysisScope,
    DataBasis,
    InventoryAnalysisInput,
    InventoryInputRecord,
    ModuleCode,
    ModuleInputHeader,
    RunMode,
    TypedValue,
    ValueOrigin,
    ValueStatus,
)
from cross_border_agent.tools.inventory import calculate_inventory_metrics

NOW = datetime(2026, 8, 4, tzinfo=timezone.utc)
CONFIG_PATH = Path("configs/formulas/inventory_demo.yaml")
FIXTURE_PATH = Path("tests/fixtures/inventory/inventory_formula_demo_v1.json")
FIXTURE = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))


def _known(value: str) -> TypedValue[Decimal]:
    return TypedValue(Decimal(value), ValueStatus.KNOWN, ValueOrigin.STANDARD_DEMO)


def _input(**overrides: object) -> tuple[InventoryAnalysisInput, InventoryInputRecord]:
    record_values: dict[str, object] = {
        "inventory_input_id": uuid4(),
        "candidate_id": uuid4(),
        "basis": DataBasis(FIXTURE["basis"]),
        "average_daily_sales": _known(FIXTURE["average_daily_sales"]),
        "demand_stddev": _known(FIXTURE["demand_stddev"]),
        "lead_time_days": _known(FIXTURE["lead_time_days"]),
        "service_level": _known(FIXTURE["service_level"]),
        "on_hand_units": _known(FIXTURE["on_hand_units"]),
        "source_ref": uuid4(),
    }
    record_values.update(overrides)
    record = InventoryInputRecord(**record_values)  # type: ignore[arg-type]
    return (
        InventoryAnalysisInput(
            header=ModuleInputHeader(
                task_id=uuid4(),
                scenario_id=uuid4(),
                request_version=1,
                run_mode=RunMode.MODULE_ANALYSIS,
                module=ModuleCode.M08,
                scope=AnalysisScope(claim_scope="standard formula verification"),
                readiness_id=uuid4(),
                config_version="inventory_formula_demo_v1",
                as_of=NOW,
            ),
            inventory_input_ref=record.inventory_input_id,
            formula_config_version="inventory_formula_demo_v1",
            rounding_rule="ceil_units; coverage_days=2dp_half_up",
        ),
        record,
    )


def test_standard_demo_matches_frozen_inventory_golden() -> None:
    analysis_input, inventory = _input()
    result = calculate_inventory_metrics(
        analysis_input, inventory, config_path=CONFIG_PATH, calculated_at=NOW
    )

    assert result.average_daily_sales.value == Decimal(FIXTURE["expected"]["average_daily_sales"])
    assert result.safety_stock_units.value == Decimal(FIXTURE["expected"]["safety_stock_units"])
    assert result.reorder_point_units.value == Decimal(FIXTURE["expected"]["reorder_point_units"])
    assert result.inventory_coverage_days.value == Decimal(
        FIXTURE["expected"]["inventory_coverage_days"]
    )
    assert result.business_validity == "function_only"
    assert result.claim_limit == "仅证明公式功能，不构成真实备货建议"
    assert result.llm_calls == 0
    assert result.formula_trace["safety_stock"] == "ceil(z * demand_stddev * sqrt(lead_time_days))"
    assert result.formula_trace["demand_stddev"] == FIXTURE["demand_stddev"]


def test_zero_sales_returns_unknown_coverage_without_division_by_zero() -> None:
    analysis_input, inventory = _input(average_daily_sales=_known("0"))
    result = calculate_inventory_metrics(
        analysis_input, inventory, config_path=CONFIG_PATH, calculated_at=NOW
    )

    assert result.inventory_coverage_days.value is None
    assert result.inventory_coverage_days.status is ValueStatus.UNKNOWN
    assert result.reorder_point_units.value == Decimal("12")


@pytest.mark.parametrize(
    ("field", "value", "error"),
    [
        ("average_daily_sales", "-1", "average_daily_sales"),
        ("demand_stddev", "-1", "demand_stddev"),
        ("lead_time_days", "0", "lead_time_days"),
        ("service_level", "1.1", "service_level"),
    ],
)
def test_invalid_inventory_inputs_are_rejected(field: str, value: str, error: str) -> None:
    with pytest.raises(ValueError, match=error):
        analysis_input, inventory = _input(**{field: _known(value)})
        calculate_inventory_metrics(
            analysis_input, inventory, config_path=CONFIG_PATH, calculated_at=NOW
        )


def test_missing_on_hand_keeps_only_coverage_unknown() -> None:
    analysis_input, inventory = _input(on_hand_units=None)
    result = calculate_inventory_metrics(
        analysis_input, inventory, config_path=CONFIG_PATH, calculated_at=NOW
    )

    assert result.safety_stock_units.value == Decimal("12")
    assert result.inventory_coverage_days.value is None
    assert result.inventory_coverage_days.status is ValueStatus.UNKNOWN


def test_standard_demo_cannot_be_represented_as_a_real_business_result() -> None:
    analysis_input, inventory = _input()
    restored = InventoryAnalysisInput.from_dict(analysis_input.to_dict())

    assert inventory.basis is DataBasis.STANDARD_DEMO
    assert (
        calculate_inventory_metrics(
            restored, inventory, config_path=CONFIG_PATH, calculated_at=NOW
        ).business_validity
        == "function_only"
    )
