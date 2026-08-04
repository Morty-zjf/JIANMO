"""TC-13 deterministic, demo-scoped unit-economics calculations."""

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from uuid import NAMESPACE_URL, UUID, uuid5

from cross_border_agent.schemas import (
    CostComponentResult,
    DataBasis,
    EvidenceStatus,
    ModuleResultHeader,
    MoneyValue,
    ReadinessStatus,
    TypedValue,
    UnitEconomicsInput,
    UnitEconomicsModuleResult,
    UnitEconomicsScenarioResult,
    ValueOrigin,
    ValueStatus,
)

CLAIM_LIMIT = "仅证明单位经济性公式功能，不构成真实利润、定价或经营建议。"


@dataclass(frozen=True)
class CostItem:
    name: str
    amount: Decimal | None
    currency: str | None = None
    required: bool = True
    source_ref: UUID | None = None


@dataclass(frozen=True)
class ExchangeRate:
    from_currency: str
    to_currency: str
    rate: Decimal
    as_of: str
    version: str
    source_ref: UUID | None = None


@dataclass(frozen=True)
class UnitEconomicsResult:
    currency: str
    total_cost: Decimal | None
    contribution_margin: Decimal | None
    profitability_status: str
    missing_cost_types: list[str]
    cost_breakdown: dict[str, Decimal | None]
    exchange_rate_versions: list[str]
    claim_limit: str = CLAIM_LIMIT
    llm_calls: int = 0


def calculate_unit_economics(
    selling_price: Decimal,
    costs: list[CostItem],
    currency: str,
    exchange_rates: list[ExchangeRate] | None = None,
) -> UnitEconomicsResult:
    """Calculate only when every required cost can be expressed in sale currency."""
    if selling_price <= 0 or not currency:
        raise ValueError(
            "CONTRACT_VALIDATION_ERROR: positive selling price and currency are required"
        )
    if not costs:
        return _unknown(currency, ["cost_items"], {}, [])
    exchange_rates = exchange_rates or []
    breakdown: dict[str, Decimal | None] = {}
    missing: list[str] = []
    versions: list[str] = []
    for cost in costs:
        if not cost.name:
            raise ValueError("CONTRACT_VALIDATION_ERROR: cost name is required")
        if cost.amount is None:
            breakdown[cost.name] = None
            if cost.required:
                missing.append(cost.name)
            continue
        if cost.amount < 0:
            raise ValueError("CONTRACT_VALIDATION_ERROR: costs must not be negative")
        source_currency = cost.currency or currency
        converted, version = _convert(cost.amount, source_currency, currency, exchange_rates)
        breakdown[cost.name] = converted
        if converted is None:
            if cost.required:
                missing.append(f"exchange_rate:{source_currency}->{currency}")
        elif version is not None:
            versions.append(version)
    if missing:
        return _unknown(currency, missing, breakdown, sorted(set(versions)))
    total_cost = sum((value for value in breakdown.values() if value is not None), Decimal("0"))
    margin = selling_price - total_cost
    return UnitEconomicsResult(
        currency, total_cost, margin, "known", [], breakdown, sorted(set(versions))
    )


def _convert(
    amount: Decimal, from_currency: str, to_currency: str, rates: list[ExchangeRate]
) -> tuple[Decimal | None, str | None]:
    if from_currency == to_currency:
        return amount, None
    matching = [
        rate
        for rate in rates
        if rate.from_currency == from_currency and rate.to_currency == to_currency
    ]
    if len(matching) != 1 or matching[0].rate <= 0:
        return None, None
    return amount * matching[0].rate, matching[0].version


def _unknown(
    currency: str, missing: list[str], breakdown: dict[str, Decimal | None], versions: list[str]
) -> UnitEconomicsResult:
    return UnitEconomicsResult(currency, None, None, "unknown", missing, breakdown, versions)


def calculate_unit_economics_contract(
    economics_input: UnitEconomicsInput,
    costs: list[CostItem],
    exchange_rates: list[ExchangeRate],
    calculated_at: datetime,
) -> UnitEconomicsModuleResult:
    """Apply TC-13 to each M01/M03 price scenario without inventing missing values."""
    scenarios = []
    profitable = []
    for scenario in economics_input.price_scenarios:
        price = scenario.selling_price
        if (
            price.status is not ValueStatus.KNOWN
            or price.amount is None
            or price.currency != economics_input.target_currency
        ):
            raise ValueError(
                "CONTRACT_VALIDATION_ERROR: scenario price must be known in target currency"
            )
        result = calculate_unit_economics(
            price.amount, costs, economics_input.target_currency, exchange_rates
        )
        components = [
            CostComponentResult(
                cost.name,
                MoneyValue(
                    value,
                    economics_input.target_currency,
                    ValueStatus.KNOWN,
                    ValueOrigin.CALCULATED,
                    cost.source_ref or economics_input.validated_cost_dataset_ref,
                )
                if value is not None
                else MoneyValue(
                    None,
                    None,
                    ValueStatus.UNKNOWN,
                    ValueOrigin.CALCULATED,
                    cost.source_ref or economics_input.validated_cost_dataset_ref,
                ),
                "unit_amount",
                cost.source_ref or economics_input.validated_cost_dataset_ref,
            )
            for cost, value in ((cost, result.cost_breakdown.get(cost.name)) for cost in costs)
        ]
        known = MoneyValue(
            result.total_cost,
            economics_input.target_currency if result.total_cost is not None else None,
            ValueStatus.KNOWN if result.total_cost is not None else ValueStatus.UNKNOWN,
            ValueOrigin.CALCULATED,
        )
        margin = MoneyValue(
            result.contribution_margin,
            economics_input.target_currency if result.contribution_margin is not None else None,
            ValueStatus.KNOWN if result.contribution_margin is not None else ValueStatus.UNKNOWN,
            ValueOrigin.CALCULATED,
        )
        rate = TypedValue(
            result.contribution_margin / price.amount
            if result.contribution_margin is not None
            else None,
            ValueStatus.KNOWN if result.contribution_margin is not None else ValueStatus.UNKNOWN,
            ValueOrigin.CALCULATED,
        )
        scenarios.append(
            UnitEconomicsScenarioResult(
                scenario.price_scenario_id,
                price,
                components,
                known,
                result.missing_cost_types,
                margin,
                rate,
                TypedValue(None, ValueStatus.UNKNOWN, ValueOrigin.CALCULATED),
            )
        )
        if result.contribution_margin is not None and result.contribution_margin > 0:
            profitable.append(scenario.price_scenario_id)
    header = ModuleResultHeader(
        uuid5(
            NAMESPACE_URL,
            f"m07:{economics_input.header.task_id}:{economics_input.header.request_version}",
        ),
        economics_input.header.task_id,
        economics_input.header.scenario_id,
        economics_input.header.request_version,
        economics_input.header.module,
        economics_input.header.run_mode,
        ReadinessStatus.DEGRADED,
        DataBasis.STANDARD_DEMO,
        EvidenceStatus.LIMITED,
        calculated_at,
        "unit-economics-demo",
        ["real_profit_or_price_claim"],
    )
    return UnitEconomicsModuleResult(
        header,
        economics_input.target_currency,
        scenarios,
        economics_input.exchange_rate_ref,
        profitable,
    )
