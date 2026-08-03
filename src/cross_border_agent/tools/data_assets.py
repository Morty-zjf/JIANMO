"""TC-02 local data-asset registration."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from uuid import NAMESPACE_URL, UUID, uuid5

from cross_border_agent.adapters.csv_adapter import CsvAdapterError, read_csv
from cross_border_agent.schemas import DataAsset, DataSource, Issue, IssueSeverity
from cross_border_agent.storage import ArtifactStore, content_hash


@dataclass(frozen=True)
class RawDataRecord:
    raw_record_id: UUID
    asset_id: UUID
    source_row: int
    raw_payload: dict[str, str]
    raw_hash: str
    ingested_at: datetime


@dataclass
class DataRegistrationResult:
    asset: DataAsset | None
    raw_records: list[RawDataRecord] = field(default_factory=list)
    issues: list[Issue] = field(default_factory=list)
    llm_calls: int = 0


def _issue(code: str, message: str) -> Issue:
    return Issue(
        uuid5(NAMESPACE_URL, f"{code}:{message}"),
        code,
        IssueSeverity.BLOCKING,
        message,
        datetime.now(timezone.utc),
    )


def register_data_asset(
    store: ArtifactStore,
    *,
    source: DataSource,
    asset_path: Path,
    declared_data_kind: str,
    schema_version: str,
) -> DataRegistrationResult:
    if not source.license_or_permission:
        return DataRegistrationResult(
            None, issues=[_issue("SOURCE_PERMISSION_MISSING", "source permission is required")]
        )
    try:
        csv_rows = read_csv(asset_path)
        content = asset_path.read_bytes()
    except CsvAdapterError as error:
        return DataRegistrationResult(None, issues=[_issue(error.code, str(error))])
    except OSError as error:
        return DataRegistrationResult(
            None, issues=[_issue("CONTRACT_VALIDATION_ERROR", str(error))]
        )
    artifact = store.write(content, artifact_type="raw_data", metadata_version=schema_version)
    asset = DataAsset(
        asset_id=artifact.artifact_id,
        source_id=source.source_id,
        data_kind=declared_data_kind,
        uri=artifact.uri,
        format="csv",
        content_hash=artifact.content_hash,
        schema_version=schema_version,
        byte_size=len(content),
        row_count=len(csv_rows.rows),
        created_at=artifact.created_at,
    )
    now = datetime.now(timezone.utc)
    raw_records = [
        RawDataRecord(
            uuid5(NAMESPACE_URL, f"{asset.asset_id}:{index}"),
            asset.asset_id,
            index,
            row,
            content_hash(json.dumps(row, sort_keys=True, separators=(",", ":")).encode()),
            now,
        )
        for index, row in enumerate(csv_rows.rows, start=2)
    ]
    return DataRegistrationResult(asset, raw_records)
