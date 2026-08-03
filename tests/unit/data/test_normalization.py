from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from cross_border_agent.schemas import DataSource, ModuleCode
from cross_border_agent.storage import ArtifactStore
from cross_border_agent.tools.data_assets import register_data_asset
from cross_border_agent.tools.normalization import normalize_dataset

NOW = datetime(2026, 8, 3, tzinfo=timezone.utc)


def registered_reviews(tmp_path: Path):
    input_path = tmp_path / "reviews.csv"
    input_path.write_text(
        "Rating,Date and Time,Comment,Username\n"
        "5,2026-08-01T10:00:00+00:00,Useful,person-a\n"
        "5,2026-08-01T10:00:00+00:00,Useful,person-a\n"
        "invalid,not-a-date,,person-b\n",
        encoding="utf-8",
    )
    source = DataSource(
        source_id=uuid4(),
        source_name="fixture",
        source_type="user_upload",
        official=False,
        real_time=False,
        license_or_permission="isolated_poc",
        retrieved_at=NOW,
        data_version="v1",
    )
    store = ArtifactStore(tmp_path / "artifacts")
    registration = register_data_asset(
        store,
        source=source,
        asset_path=input_path,
        declared_data_kind="reviews",
        schema_version="v1",
    )
    assert registration.asset is not None
    return store, registration.asset, registration.raw_records


def test_reviews_require_explicit_mapping_and_preserve_unknown_market_product(
    tmp_path: Path,
) -> None:
    store, asset, raw_records = registered_reviews(tmp_path)

    missing = normalize_dataset(
        store,
        asset=asset,
        raw_records=raw_records,
        module=ModuleCode.M04,
        field_mapping={},
        schema_version="v1",
        validation_config_version="v1",
    )
    assert missing.clean_dataset is None
    assert missing.issues[0].code == "FIELD_MAPPING_REQUIRED"

    normalized = normalize_dataset(
        store,
        asset=asset,
        raw_records=raw_records,
        module=ModuleCode.M04,
        field_mapping={
            "rating": "Rating",
            "review_time": "Date and Time",
            "review_text": "Comment",
        },
        schema_version="v1",
        validation_config_version="v1",
    )

    assert normalized.clean_dataset is not None
    assert normalized.records == [
        {
            "rating": "5",
            "review_time": "2026-08-01T10:00:00+00:00",
            "review_text": "Useful",
            "product_id": None,
            "market": None,
            "source_ref": str(asset.source_id),
        }
    ]
    assert normalized.clean_dataset.record_count == 1
    assert normalized.clean_dataset.rejected_record_count == 2
    assert normalized.clean_dataset.profile is None
    assert normalized.transformations[0].operation == "normalize_reviews_v1"
    assert normalized.llm_calls == 0


def test_product_units_and_types_are_normalized_deterministically(tmp_path: Path) -> None:
    input_path = tmp_path / "products.csv"
    input_path.write_text(
        "sku,market,title,seller,price,weight\np-1,PH,Blend,shop-1,10.50,250g\n", encoding="utf-8"
    )
    source = DataSource(
        source_id=uuid4(),
        source_name="fixture",
        source_type="user_upload",
        official=False,
        real_time=False,
        license_or_permission="isolated_poc",
        retrieved_at=NOW,
        data_version="v1",
    )
    store = ArtifactStore(tmp_path / "artifacts")
    registered = register_data_asset(
        store,
        source=source,
        asset_path=input_path,
        declared_data_kind="products",
        schema_version="v1",
    )
    assert registered.asset is not None

    result = normalize_dataset(
        store,
        asset=registered.asset,
        raw_records=registered.raw_records,
        module=ModuleCode.M03,
        field_mapping={
            "product_id": "sku",
            "market": "market",
            "title": "title",
            "seller_id": "seller",
            "price": "price",
            "weight_kg": "weight",
        },
        schema_version="v1",
        validation_config_version="v1",
    )

    assert result.records[0]["price"] == "10.50"
    assert result.records[0]["weight_kg"] == "0.25"
    assert result.llm_calls == 0
