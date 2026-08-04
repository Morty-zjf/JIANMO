import json
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import pytest

from cross_border_agent.schemas import (
    AnalysisScope,
    ModuleCode,
    ModuleInputHeader,
    MoneyValue,
    PriceScenario,
    RunMode,
    UnitEconomicsInput,
    ValueOrigin,
    ValueStatus,
)
from cross_border_agent.tools.unit_economics import (
    CostItem,
    ExchangeRate,
    calculate_unit_economics,
    calculate_unit_economics_contract,
)

FIXTURE = Path(__file__).parents[2] / "fixtures" / "economics" / "unit_economics_demo_v1.json"
NOW = datetime(2026, 8, 4, tzinfo=timezone.utc)


def test_demo_contribution_margin_is_reproducible() -> None:
    fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
    scenario = fixture["scenario"]
    result = calculate_unit_economics(
        selling_price=Decimal(scenario["selling_price"]["amount"]),
        costs=[
            CostItem(item["name"], Decimal(item["amount"]), item["currency"])
            for item in scenario["cost_items"]
        ],
        currency=fixture["target_currency"],
    )
    assert result.contribution_margin == Decimal(scenario["expected_contribution_margin"])
    assert fixture["basis"] == "standard_demo"
    assert fixture["demo_only"] is True
    assert fixture["real_time"] is False
    assert fixture["business_validity"] == "function_only"
    assert result.claim_limit == fixture["claim_limit"]
    assert result.llm_calls == 0
    assert result.cost_breakdown == {
        "purchase": Decimal("20"),
        "shipping": Decimal("5"),
        "platform_fee": Decimal("5"),
    }


def test_missing_cost_keeps_margin_unknown() -> None:
    result = calculate_unit_economics(Decimal("50"), [CostItem("purchase", None)], "USD")
    assert result.contribution_margin is None
    assert result.profitability_status == "unknown"
    assert result.missing_cost_types == ["purchase"]


def test_currency_conversion_requires_one_positive_versioned_rate() -> None:
    result = calculate_unit_economics(
        Decimal("50"),
        [CostItem("purchase", Decimal("100"), "CNY")],
        "USD",
        [ExchangeRate("CNY", "USD", Decimal("0.14"), "2026-08-04", "fx_demo_v1")],
    )
    assert result.total_cost == Decimal("14.00")
    assert result.contribution_margin == Decimal("36.00")
    assert result.exchange_rate_versions == ["fx_demo_v1"]


def test_missing_or_ambiguous_exchange_rate_keeps_margin_unknown() -> None:
    missing = calculate_unit_economics(
        Decimal("50"), [CostItem("purchase", Decimal("100"), "CNY")], "USD"
    )
    assert missing.contribution_margin is None
    assert missing.missing_cost_types == ["exchange_rate:CNY->USD"]
    ambiguous = calculate_unit_economics(
        Decimal("50"),
        [CostItem("purchase", Decimal("100"), "CNY")],
        "USD",
        [
            ExchangeRate("CNY", "USD", Decimal("0.1"), "today", "v1"),
            ExchangeRate("CNY", "USD", Decimal("0.2"), "today", "v2"),
        ],
    )
    assert ambiguous.profitability_status == "unknown"


def test_negative_cost_and_zero_price_are_rejected() -> None:
    with pytest.raises(ValueError, match="costs"):
        calculate_unit_economics(Decimal("50"), [CostItem("purchase", Decimal("-1"))], "USD")
    with pytest.raises(ValueError, match="selling"):
        calculate_unit_economics(Decimal("0"), [CostItem("purchase", Decimal("1"))], "USD")


def test_contract_calculates_each_price_scenario_with_input_lineage() -> None:
    task_id, scenario_id, source_ref, cost_ref = uuid4(), uuid4(), uuid4(), uuid4()
    header = ModuleInputHeader(
        task_id,
        scenario_id,
        1,
        RunMode.MODULE_ANALYSIS,
        ModuleCode.M07,
        AnalysisScope("controlled demo"),
        uuid4(),
        "unit_economics_demo_v1",
        NOW,
    )
    prices = [
        PriceScenario(
            uuid4(),
            "low",
            MoneyValue(
                Decimal("40"), "USD", ValueStatus.KNOWN, ValueOrigin.USER_DECLARED, source_ref
            ),
            "user_declared",
        ),
        PriceScenario(
            uuid4(),
            "high",
            MoneyValue(
                Decimal("50"), "USD", ValueStatus.KNOWN, ValueOrigin.USER_DECLARED, source_ref
            ),
            "user_declared",
        ),
    ]
    result = calculate_unit_economics_contract(
        UnitEconomicsInput(header, prices, cost_ref, "USD"),
        [CostItem("purchase", Decimal("20"), "USD", source_ref=cost_ref)],
        [],
        NOW,
    )
    assert [item.contribution_margin.amount for item in result.scenario_results] == [
        Decimal("20"),
        Decimal("30"),
    ]
    assert result.scenario_results[0].cost_components[0].source_ref == cost_ref
    assert result.profitable_scenario_ids == [price.price_scenario_id for price in prices]
