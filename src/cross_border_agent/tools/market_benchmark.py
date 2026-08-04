"""TC-06 deterministic statistics for a bounded product sample."""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from datetime import datetime
from decimal import Decimal
from uuid import NAMESPACE_URL, uuid5

from cross_border_agent.schemas import (
    DataBasis,
    DataReadinessResult,
    DistributionBucket,
    DistributionSummary,
    EvidenceStatus,
    MarketBenchmarkInput,
    MarketBenchmarkResult,
    ModuleCode,
    ModuleResultHeader,
    ProductRecord,
    ReadinessStatus,
)


def calculate_market_benchmark(
    analysis_input: MarketBenchmarkInput,
    readiness: DataReadinessResult,
    products: list[ProductRecord],
    data_basis: DataBasis,
    calculated_at: datetime,
) -> MarketBenchmarkResult:
    if readiness.module is not ModuleCode.M03 or readiness.status not in {
        ReadinessStatus.READY,
        ReadinessStatus.DEGRADED,
    }:
        raise ValueError("CONTRACT_VALIDATION_ERROR: M03 readiness is required")
    if (
        readiness.readiness_id != analysis_input.header.readiness_id
        or readiness.task_id != analysis_input.header.task_id
    ):
        raise ValueError("VERSION_MISMATCH: readiness does not match market input")
    if not products:
        raise ValueError("CONTRACT_VALIDATION_ERROR: no valid products")
    if len({product.product_id for product in products}) != len(products):
        raise ValueError("CONTRACT_VALIDATION_ERROR: duplicate product_id")
    currencies = {product.price.currency for product in products}
    if len(currencies) != 1 or None in currencies:
        raise ValueError("CONTRACT_VALIDATION_ERROR: currency normalization is required")
    currency = next(iter(currencies))
    ordered = sorted(products, key=lambda product: product.product_id)
    prices = [product.price.amount for product in ordered if product.price.amount is not None]
    if not prices:
        raise ValueError("CONTRACT_VALIDATION_ERROR: no valid products with price")
    ratings = [product.rating for product in ordered if product.rating is not None]
    reviews = [
        Decimal(product.review_count) for product in ordered if product.review_count is not None
    ]
    sold = [Decimal(product.sold_count) for product in ordered if product.sold_count is not None]
    definition = "Controlled standard_demo product sample; not representative of any marketplace."
    payload = {
        "products": [product.to_dict() for product in ordered],
        "version": analysis_input.header.config_version,
    }
    output_hash = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
    header = ModuleResultHeader(
        result_id=uuid5(
            NAMESPACE_URL,
            f"{analysis_input.header.task_id}:{analysis_input.product_dataset_ref}:{output_hash}",
        ),
        task_id=analysis_input.header.task_id,
        scenario_id=analysis_input.header.scenario_id,
        request_version=analysis_input.header.request_version,
        module=ModuleCode.M03,
        run_mode=analysis_input.header.run_mode,
        readiness_status=readiness.status,
        data_basis=data_basis,
        evidence_status=EvidenceStatus.LIMITED,
        calculated_at=calculated_at,
        result_hash=output_hash,
        prohibited_claims=["marketwide_representativeness_claim"],
    )
    return MarketBenchmarkResult(
        header,
        len(ordered),
        definition,
        _summary(prices, currency),
        _summary(ratings),
        _summary(reviews),
        _summary(sold),
        _hhi([product.brand or "unknown" for product in ordered]),
        _hhi([product.seller_id for product in ordered]),
        {
            "brand_hhi_v1": _hhi([product.brand or "unknown" for product in ordered]),
            "seller_hhi_v1": _hhi([product.seller_id for product in ordered]),
        },
        {},
    )


def _summary(values: list[Decimal], unit: str | None = None) -> DistributionSummary | None:
    if not values:
        return None
    values = sorted(values)
    count = len(values)
    mean = sum(values) / Decimal(count)
    return DistributionSummary(
        count,
        values[0],
        values[-1],
        mean,
        _quantile(values, Decimal(".5")),
        _quantile(values, Decimal(".25")),
        _quantile(values, Decimal(".75")),
        [DistributionBucket(values[0], values[-1], count, Decimal("1"))],
        unit,
    )


def _quantile(values: list[Decimal], fraction: Decimal) -> Decimal:
    position = (len(values) - 1) * fraction
    lower = int(position)
    upper = min(lower + 1, len(values) - 1)
    return values[lower] + (values[upper] - values[lower]) * (position - lower)


def _hhi(values: list[str]) -> Decimal:
    count = Decimal(len(values))
    return sum((Decimal(amount) / count) ** 2 for amount in Counter(values).values())
