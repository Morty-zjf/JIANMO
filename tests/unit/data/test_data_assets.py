from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from cross_border_agent.schemas import DataSource
from cross_border_agent.storage import ArtifactStore
from cross_border_agent.tools.data_assets import register_data_asset

NOW = datetime(2026, 8, 3, tzinfo=timezone.utc)


def source(*, source_type: str = "user_upload", real_time: bool = False) -> DataSource:
    return DataSource(
        source_id=uuid4(),
        source_name="fixture",
        source_type=source_type,
        official=False,
        real_time=real_time,
        license_or_permission="isolated_poc",
        retrieved_at=NOW,
        data_version="fixture-v1",
    )


def test_registers_utf8_csv_with_headers_and_is_idempotent(tmp_path: Path) -> None:
    file_path = tmp_path / "reviews.csv"
    file_path.write_text("Rating,Comment\n5,Great\n", encoding="utf-8")
    store = ArtifactStore(tmp_path / "artifacts")
    fixture_source = source()

    first = register_data_asset(
        store,
        source=fixture_source,
        asset_path=file_path,
        declared_data_kind="reviews",
        schema_version="v1",
    )
    repeated = register_data_asset(
        store,
        source=fixture_source,
        asset_path=file_path,
        declared_data_kind="reviews",
        schema_version="v1",
    )

    assert first.asset is not None
    assert repeated.asset == first.asset
    assert first.raw_records[0].raw_payload["Comment"] == "Great"
    assert first.issues == []


def test_registration_reports_empty_damaged_or_unsupported_files(tmp_path: Path) -> None:
    store = ArtifactStore(tmp_path / "artifacts")
    empty = tmp_path / "empty.csv"
    empty.write_bytes(b"")
    damaged = tmp_path / "damaged.csv"
    damaged.write_bytes(b"name,comment\nvalue,\xff")
    unsupported = tmp_path / "reviews.json"
    unsupported.write_text("{}", encoding="utf-8")

    for path, expected in (
        (empty, "CONTRACT_VALIDATION_ERROR"),
        (damaged, "CONTRACT_VALIDATION_ERROR"),
        (unsupported, "UNSUPPORTED_FORMAT"),
    ):
        result = register_data_asset(
            store,
            source=source(),
            asset_path=path,
            declared_data_kind="reviews",
            schema_version="v1",
        )
        assert result.asset is None
        assert result.issues[0].code == expected


def test_demo_source_is_not_realtime() -> None:
    try:
        source(source_type="demo", real_time=True)
    except ValueError as error:
        assert "real_time" in str(error)
    else:
        raise AssertionError("demo sources must reject real_time=true")
