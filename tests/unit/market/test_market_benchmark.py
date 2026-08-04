import json
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import pytest

from cross_border_agent.schemas import (
    AnalysisScope,
    DataBasis,
    DataReadinessResult,
    MarketBenchmarkInput,
    ModuleCode,
    ModuleInputHeader,
    ProductRecord,
    ReadinessStatus,
    RunMode,
)
from cross_border_agent.tools.market_benchmark import calculate_market_benchmark

NOW = datetime(2026, 8, 4, tzinfo=timezone.utc)
FIXTURE = json.loads(Path("tests/fixtures/market/m03_market_demo_v1.json").read_text("utf-8"))


def _input() -> tuple[MarketBenchmarkInput, DataReadinessResult]:
    dataset_id = uuid4()
    header = ModuleInputHeader(
        task_id=uuid4(),
        scenario_id=uuid4(),
        request_version=1,
        run_mode=RunMode.MODULE_ANALYSIS,
        module=ModuleCode.M03,
        scope=AnalysisScope(
            claim_scope="controlled M03 standard demo", target_market="PH", category="demo"
        ),
        readiness_id=uuid4(),
        config_version="m03_market_demo_v1",
        as_of=NOW,
    )
    readiness = DataReadinessResult(
        readiness_id=header.readiness_id,
        task_id=header.task_id,
        scenario_id=header.scenario_id,
        module=ModuleCode.M03,
        status=ReadinessStatus.READY,
        validation_config_version="m03_market_demo_v1",
        evaluated_at=NOW,
        clean_data_refs=[dataset_id],
        available_metrics=["price", "rating", "review_count", "concentration"],
    )
    return MarketBenchmarkInput(header, dataset_id, [], ["market", "category"], {}), readiness


def _products() -> list[ProductRecord]:
    return [ProductRecord.from_dict(row) for row in FIXTURE["products"]]


def test_market_demo_golden_is_precise_and_explicitly_non_representative() -> None:
    analysis, readiness = _input()
    result = calculate_market_benchmark(
        analysis, readiness, _products(), DataBasis.STANDARD_DEMO, NOW
    )

    assert result.price_distribution.mean == Decimal("25")
    assert result.price_distribution.median == Decimal("25")
    assert result.rating_distribution.mean == Decimal("4.5")
    assert result.review_count_distribution.maximum == Decimal("40")
    assert result.brand_concentration == Decimal("0.375")
    assert "not representative" in result.sample_definition
    assert result.header.prohibited_claims == ["marketwide_representativeness_claim"]
    assert result.llm_calls == 0


def test_empty_or_missing_price_is_not_completed() -> None:
    analysis, readiness = _input()
    with pytest.raises(ValueError, match="no valid products"):
        calculate_market_benchmark(analysis, readiness, [], DataBasis.STANDARD_DEMO, NOW)
    products = _products()
    for product in products:
        product.price.amount = None
    with pytest.raises(ValueError, match="price"):
        calculate_market_benchmark(analysis, readiness, products, DataBasis.STANDARD_DEMO, NOW)


def test_mixed_currencies_and_duplicate_product_ids_are_rejected() -> None:
    analysis, readiness = _input()
    products = _products()
    products[1].price.currency = "USD"
    with pytest.raises(ValueError, match="currency"):
        calculate_market_benchmark(analysis, readiness, products, DataBasis.STANDARD_DEMO, NOW)
    with pytest.raises(ValueError, match="duplicate"):
        calculate_market_benchmark(
            analysis, readiness, [products[0], products[0]], DataBasis.STANDARD_DEMO, NOW
        )


def test_stable_results_ignore_input_order() -> None:
    analysis, readiness = _input()
    forward = calculate_market_benchmark(
        analysis, readiness, _products(), DataBasis.STANDARD_DEMO, NOW
    )
    reverse = calculate_market_benchmark(
        analysis, readiness, list(reversed(_products())), DataBasis.STANDARD_DEMO, NOW
    )
    assert forward.to_dict() == reverse.to_dict()
