from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import pytest

from cross_border_agent.schemas import (
    AnalysisScope,
    CandidateProduct,
    LogisticsInput,
    ModuleCode,
    ModuleInputHeader,
    MoneyValue,
    RunMode,
    TypedValue,
    ValueOrigin,
    ValueStatus,
)
from cross_border_agent.tools.logistics import (
    assess_logistics_contract,
    assess_logistics_fit,
    load_logistics_demo_rule,
)

FIXTURE = Path(__file__).parents[2] / "fixtures" / "logistics" / "logistics_demo_v1.json"
NOW = datetime(2026, 8, 4, tzinfo=timezone.utc)


def test_chargeable_weight_and_cost_golden() -> None:
    rule = load_logistics_demo_rule(FIXTURE)
    result = assess_logistics_fit(
        weight_kg=Decimal("1"),
        length_cm=Decimal("20"),
        width_cm=Decimal("10"),
        height_cm=Decimal("10"),
        has_battery=False,
        rule=rule,
    )
    assert result.volumetric_weight_kg == Decimal("0.4")
    assert result.chargeable_weight_kg == Decimal("1")
    assert result.estimated_cost == Decimal("10")
    assert result.llm_calls == 0
    assert result.claim_limit == "仅证明物流公式功能，不构成真实承运商覆盖、可运性或报价结论。"


def test_missing_rule_is_unknown_not_available() -> None:
    result = assess_logistics_fit(
        weight_kg=Decimal("1"),
        length_cm=Decimal("20"),
        width_cm=Decimal("10"),
        height_cm=Decimal("10"),
        has_battery=None,
        rule=None,
    )
    assert result.availability == "unknown"
    assert result.estimated_cost is None


def test_battery_and_weight_limit_are_unavailable() -> None:
    rule = load_logistics_demo_rule(FIXTURE)
    with pytest.raises(ValueError):
        assess_logistics_fit(
            weight_kg=Decimal("0"),
            length_cm=Decimal("1"),
            width_cm=Decimal("1"),
            height_cm=Decimal("1"),
            has_battery=False,
            rule=rule,
        )
    assert (
        assess_logistics_fit(
            weight_kg=Decimal("1"),
            length_cm=Decimal("1"),
            width_cm=Decimal("1"),
            height_cm=Decimal("1"),
            has_battery=True,
            rule=rule,
        ).availability
        == "unavailable"
    )
    assert (
        assess_logistics_fit(
            weight_kg=Decimal("1"),
            length_cm=Decimal("1"),
            width_cm=Decimal("1"),
            height_cm=Decimal("1"),
            has_battery=None,
            rule=rule,
        ).availability
        == "unknown"
    )


def test_logistics_contract_returns_m06_demo_result() -> None:
    rule = load_logistics_demo_rule(FIXTURE)
    source_ref = uuid4()

    def known(value: str) -> TypedValue[Decimal]:
        return TypedValue(Decimal(value), ValueStatus.KNOWN, ValueOrigin.STANDARD_DEMO)

    product = CandidateProduct(
        uuid4(),
        "demo",
        MoneyValue(None, None, ValueStatus.UNKNOWN, ValueOrigin.STANDARD_DEMO),
        known("1"),
        known("20"),
        known("10"),
        known("10"),
        TypedValue(None, ValueStatus.UNKNOWN, ValueOrigin.STANDARD_DEMO),
        TypedValue(None, ValueStatus.UNKNOWN, ValueOrigin.STANDARD_DEMO),
        TypedValue(None, ValueStatus.UNKNOWN, ValueOrigin.STANDARD_DEMO),
        TypedValue(None, ValueStatus.UNKNOWN, ValueOrigin.STANDARD_DEMO),
        source_ref,
    )
    header = ModuleInputHeader(
        uuid4(),
        uuid4(),
        1,
        RunMode.MODULE_ANALYSIS,
        ModuleCode.M06,
        AnalysisScope("demo"),
        uuid4(),
        "logistics_demo_v1",
        NOW,
    )
    result = assess_logistics_contract(
        LogisticsInput(header, product, None, None, known("5000")), rule, NOW
    )
    assert result.header.module is ModuleCode.M06
    assert result.chargeable_weight_kg.value == Decimal("1")
    assert result.shipping_modes[0].availability == "unknown"
    assert result.shipping_modes[0].estimated_cost is None
    assert result.header.prohibited_claims == ["real_carrier_coverage_claim"]
    assert result.llm_calls == 0
