from datetime import datetime, timezone
from decimal import Decimal
from uuid import uuid4

import pytest

from cross_border_agent.config.models import VersionedConfig
from cross_border_agent.schemas import (
    AnalysisRequest,
    AnalysisScope,
    CandidateProduct,
    DataReadinessResult,
    DataSource,
    ModuleCode,
    MoneyValue,
    ReadinessStatus,
    RunMode,
    TypedValue,
    ValueOrigin,
    ValueStatus,
)

NOW = datetime(2026, 8, 3, tzinfo=timezone.utc)


def test_typed_and_money_values_preserve_known_zero_and_unknown() -> None:
    known = TypedValue(value=Decimal("0"), status=ValueStatus.KNOWN, origin=ValueOrigin.OBSERVED)
    unknown = MoneyValue(
        amount=None, currency=None, status=ValueStatus.UNKNOWN, origin=ValueOrigin.OBSERVED
    )

    assert known.value == Decimal("0")
    assert unknown.amount is None
    assert MoneyValue.from_dict(unknown.to_dict()) == unknown


def test_value_status_requires_a_value_only_when_known() -> None:
    with pytest.raises(ValueError, match="known"):
        TypedValue(value=None, status=ValueStatus.KNOWN, origin=ValueOrigin.OBSERVED)

    with pytest.raises(ValueError, match="must be null"):
        MoneyValue(
            amount=Decimal("0"),
            currency="USD",
            status=ValueStatus.UNKNOWN,
            origin=ValueOrigin.OBSERVED,
        )


def test_analysis_request_enforces_run_mode_cross_fields_and_round_trips() -> None:
    request = AnalysisRequest(
        task_id=uuid4(),
        scenario_id=uuid4(),
        request_version=1,
        run_mode=RunMode.MODULE_ANALYSIS,
        selected_module=ModuleCode.M04,
        objective="Review dataset analysis",
        scope=AnalysisScope(claim_scope="only this dataset"),
        requested_by="tester",
        requested_at=NOW,
    )

    assert AnalysisRequest.from_dict(request.to_dict()) == request

    full_request = AnalysisRequest(
        task_id=uuid4(),
        scenario_id=uuid4(),
        request_version=1,
        run_mode=RunMode.FULL_DECISION,
        objective="Full decision",
        scope=AnalysisScope(target_market="SG", category="home", claim_scope="SG home"),
        requested_by="tester",
        requested_at=NOW,
    )
    assert full_request.selected_module is None

    with pytest.raises(ValueError, match="selected_module"):
        AnalysisRequest(
            task_id=uuid4(),
            scenario_id=uuid4(),
            request_version=1,
            run_mode=RunMode.FULL_DECISION,
            selected_module=ModuleCode.M04,
            objective="x",
            scope=AnalysisScope(target_market="SG", category="home", claim_scope="x"),
            requested_by="tester",
            requested_at=NOW,
        )


def test_readiness_invariants_and_fixed_enums() -> None:
    with pytest.raises(ValueError, match="available data"):
        DataReadinessResult(
            readiness_id=uuid4(),
            task_id=uuid4(),
            scenario_id=uuid4(),
            module=ModuleCode.M03,
            status=ReadinessStatus.READY,
            validation_config_version="v1",
            evaluated_at=NOW,
        )


    with pytest.raises(ValueError):
        ModuleCode("M09")

    with pytest.raises(ValueError, match="degraded requires"):
        DataReadinessResult(
            readiness_id=uuid4(),
            task_id=uuid4(),
            scenario_id=uuid4(),
            module=ModuleCode.M03,
            status=ReadinessStatus.DEGRADED,
            clean_data_refs=[uuid4()],
            available_metrics=["price"],
            validation_config_version="v1",
            evaluated_at=NOW,
        )

    with pytest.raises(ValueError, match="llm_calls"):
        DataReadinessResult(
            readiness_id=uuid4(),
            task_id=uuid4(),
            scenario_id=uuid4(),
            module=ModuleCode.M03,
            status=ReadinessStatus.BLOCKED,
            validation_config_version="v1",
            evaluated_at=NOW,
            llm_calls=1,
        )


def test_nested_decimal_time_and_demo_source_round_trip() -> None:
    source_id = uuid4()
    product = CandidateProduct(
        candidate_id=uuid4(),
        name="Product",
        purchase_cost=MoneyValue(
            amount=Decimal("12.30"),
            currency="USD",
            status=ValueStatus.KNOWN,
            origin=ValueOrigin.USER_DECLARED,
            source_ref=source_id,
            as_of=NOW,
        ),
        weight_kg=TypedValue(Decimal("0.25"), ValueStatus.KNOWN, ValueOrigin.OBSERVED),
        length_cm=TypedValue(Decimal("10"), ValueStatus.KNOWN, ValueOrigin.OBSERVED),
        width_cm=TypedValue(Decimal("5"), ValueStatus.KNOWN, ValueOrigin.OBSERVED),
        height_cm=TypedValue(Decimal("2"), ValueStatus.KNOWN, ValueOrigin.OBSERVED),
        has_battery=TypedValue(None, ValueStatus.UNKNOWN, ValueOrigin.USER_DECLARED),
        contains_liquid=TypedValue(None, ValueStatus.UNKNOWN, ValueOrigin.USER_DECLARED),
        is_magnetic=TypedValue(None, ValueStatus.UNKNOWN, ValueOrigin.USER_DECLARED),
        is_fragile=TypedValue(None, ValueStatus.UNKNOWN, ValueOrigin.USER_DECLARED),
        source_ref=source_id,
        sku_or_model=None,
    )

    restored = CandidateProduct.from_dict(product.to_dict())
    assert restored.purchase_cost.amount == Decimal("12.30")
    assert restored.purchase_cost.as_of == NOW
    assert restored.weight_kg.value == Decimal("0.25")
    assert restored.has_battery.value is None

    with pytest.raises(ValueError, match="real_time"):
        DataSource(
            source_id=source_id,
            source_name="demo",
            source_type="demo",
            official=None,
            real_time=True,
            license_or_permission="demo",
            retrieved_at=NOW,
            data_version="v1",
        )


def test_versioned_config_requires_version_and_approval_metadata() -> None:
    with pytest.raises(TypeError):
        VersionedConfig(approved=True, demo_only=False)  # type: ignore[call-arg]

    config = VersionedConfig(config_version="v1", approved=False, demo_only=True)
    assert VersionedConfig.from_dict(config.to_dict()) == config
