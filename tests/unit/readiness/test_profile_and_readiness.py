import json
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import pytest

from cross_border_agent.schemas import CleanDataset, ModuleCode
from cross_border_agent.storage import ArtifactStore
from cross_border_agent.tools.data_profile import profile_dataset
from cross_border_agent.tools.readiness import evaluate_module_readiness, load_readiness_config

NOW = datetime(2026, 8, 3, tzinfo=timezone.utc)


def clean_dataset(
    store: ArtifactStore, records: list[dict[str, object]], kind: str = "reviews"
) -> CleanDataset:
    artifact = store.write(
        json.dumps(records).encode(), artifact_type="clean_data", metadata_version="v1"
    )
    return CleanDataset(
        artifact.artifact_id,
        [uuid4()],
        kind,
        artifact.uri,
        artifact.content_hash,
        "v1",
        len(records),
        0,
        None,
        NOW,
    )


def test_profile_calculates_missing_duplicates_invalid_and_association_coverage(
    tmp_path: Path,
) -> None:
    store = ArtifactStore(tmp_path)
    clean = clean_dataset(
        store,
        [
            {
                "review_text": "same",
                "rating": "5",
                "review_time": "2026-08-01T00:00:00+00:00",
                "product_id": None,
                "market": None,
            },
            {
                "review_text": "same",
                "rating": "5",
                "review_time": "2026-08-01T00:00:00+00:00",
                "product_id": None,
                "market": None,
            },
            {
                "review_text": "other",
                "rating": "bad",
                "review_time": None,
                "product_id": "p1",
                "market": "PH",
            },
        ],
    )

    result = profile_dataset(
        store, clean_dataset=clean, module=ModuleCode.M04, quality_config_version="v1"
    )

    assert result.profile.duplicate_ratio == result.profile.duplicate_ratio.__class__(
        "0.3333333333333333333333333333"
    )
    assert result.profile.invalid_ratio_by_field["rating"] == result.profile.invalid_ratio_by_field[
        "rating"
    ].__class__("0.3333333333333333333333333333")
    assert result.profile.association_coverage == {
        "product_id": result.profile.duplicate_ratio.__class__("0.3333333333333333333333333333"),
        "market": result.profile.duplicate_ratio.__class__("0.3333333333333333333333333333"),
    }
    assert result.llm_calls == 0


def test_m04_no_links_is_degraded_and_m07_missing_cost_is_blocked(tmp_path: Path) -> None:
    config = load_readiness_config(Path("configs/readiness/module_rules.yaml"))
    store = ArtifactStore(tmp_path)
    reviews = clean_dataset(
        store,
        [
            {
                "review_text": "usable",
                "rating": "5",
                "review_time": "2026-08-01T00:00:00+00:00",
                "product_id": None,
                "market": None,
            }
        ],
    )
    review_profile = profile_dataset(
        store, clean_dataset=reviews, module=ModuleCode.M04, quality_config_version="v1"
    ).profile

    degraded = evaluate_module_readiness(
        module=ModuleCode.M04,
        clean_datasets=[reviews],
        profile=review_profile,
        config=config,
        store=store,
    )
    blocked = evaluate_module_readiness(
        module=ModuleCode.M07,
        clean_datasets=[reviews],
        profile=review_profile,
        config=config,
        store=store,
    )

    assert degraded.readiness.status.value == "degraded"
    assert "product_level_claims" in degraded.readiness.disabled_metrics
    assert "market_level_claims" in degraded.readiness.disabled_metrics
    assert degraded.readiness.llm_calls == 0
    assert blocked.readiness.status.value == "blocked"
    assert blocked.issues[0].code == "MISSING_REQUIRED_FIELDS"
    assert (
        blocked.issues[0].remediation
        == "provide usable values for: selling_price,purchase_cost,currency"
    )


def test_m04_complete_record_is_ready(tmp_path: Path) -> None:
    config = load_readiness_config(Path("configs/readiness/module_rules.yaml"))
    store = ArtifactStore(tmp_path)
    reviews = clean_dataset(
        store,
        [
            {
                "review_text": "usable",
                "rating": "5",
                "review_time": "2026-08-01T00:00:00+00:00",
                "product_id": "p1",
                "market": "PH",
            }
        ],
    )
    profile = profile_dataset(
        store, clean_dataset=reviews, module=ModuleCode.M04, quality_config_version="v1"
    ).profile

    evaluation = evaluate_module_readiness(
        module=ModuleCode.M04,
        clean_datasets=[reviews],
        profile=profile,
        config=config,
        store=store,
    )

    assert evaluation.readiness.status.value == "ready"
    assert evaluation.readiness.disabled_metrics == []


def test_m08_missing_on_hand_is_degraded_but_missing_core_is_blocked(tmp_path: Path) -> None:
    config = load_readiness_config(Path("configs/readiness/module_rules.yaml"))
    store = ArtifactStore(tmp_path)
    usable = clean_dataset(
        store,
        [
            {
                "average_daily_sales": "10",
                "demand_stddev": "3",
                "lead_time_days": "4",
                "service_level": "0.9",
            }
        ],
        "inventory_inputs",
    )
    profile = profile_dataset(
        store, clean_dataset=usable, module=ModuleCode.M08, quality_config_version="v1"
    ).profile
    degraded = evaluate_module_readiness(
        module=ModuleCode.M08, clean_datasets=[usable], profile=profile, config=config, store=store
    )
    incomplete = clean_dataset(
        store,
        [{"average_daily_sales": "10", "demand_stddev": "3", "lead_time_days": "4"}],
        "inventory_inputs",
    )
    blocked = evaluate_module_readiness(
        module=ModuleCode.M08,
        clean_datasets=[incomplete],
        profile=profile,
        config=config,
        store=store,
    )

    assert degraded.readiness.status.value == "degraded"
    assert degraded.readiness.disabled_metrics == ["inventory_coverage"]
    assert blocked.readiness.status.value == "blocked"


@pytest.mark.parametrize(
    ("module", "kind", "record", "missing_field"),
    [
        (
            ModuleCode.M03,
            "products",
            {"product_id": "p", "market": "PH", "price": "1", "rating": "5", "review_count": "1"},
            "price",
        ),
        (
            ModuleCode.M04,
            "reviews",
            {
                "review_text": "x",
                "rating": "5",
                "review_time": "2026-08-01T00:00:00+00:00",
                "product_id": "p",
                "market": "PH",
            },
            "review_text",
        ),
        (
            ModuleCode.M05,
            "policy_documents",
            {
                "market": "PH",
                "document_type": "platform_policy",
                "effective_date": "2026-08-01",
                "content_ref": "artifact://policy",
            },
            "content_ref",
        ),
        (
            ModuleCode.M06,
            "products",
            {"weight_kg": "1", "length_cm": "1", "width_cm": "1", "height_cm": "1"},
            "weight_kg",
        ),
        (
            ModuleCode.M07,
            "cost_rates",
            {"selling_price": "1", "purchase_cost": "1", "currency": "USD"},
            "purchase_cost",
        ),
        (
            ModuleCode.M08,
            "inventory_inputs",
            {
                "average_daily_sales": "1",
                "demand_stddev": "1",
                "lead_time_days": "1",
                "service_level": "0.9",
                "on_hand_units": "1",
            },
            "service_level",
        ),
    ],
)
def test_each_module_uses_its_own_required_fields(
    tmp_path: Path,
    module: ModuleCode,
    kind: str,
    record: dict[str, str],
    missing_field: str,
) -> None:
    config = load_readiness_config(Path("configs/readiness/module_rules.yaml"))
    store = ArtifactStore(tmp_path)
    complete = clean_dataset(store, [record], kind)
    profile = profile_dataset(
        store, clean_dataset=complete, module=module, quality_config_version="v1"
    ).profile
    ready = evaluate_module_readiness(
        module=module,
        clean_datasets=[complete],
        profile=profile,
        config=config,
        store=store,
    )
    incomplete_record = {key: value for key, value in record.items() if key != missing_field}
    incomplete = clean_dataset(store, [incomplete_record], kind)
    blocked = evaluate_module_readiness(
        module=module,
        clean_datasets=[incomplete],
        profile=profile,
        config=config,
        store=store,
    )

    assert ready.readiness.status.value == "ready"
    assert blocked.readiness.status.value == "blocked"
