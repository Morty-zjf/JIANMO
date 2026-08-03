"""TC-03 explicit, deterministic CSV normalization."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from uuid import NAMESPACE_URL, UUID, uuid5

from cross_border_agent.schemas import (
    CleanDataset,
    DataAsset,
    Issue,
    IssueSeverity,
    ModuleCode,
)
from cross_border_agent.storage import ArtifactStore
from cross_border_agent.tools.data_assets import RawDataRecord


@dataclass(frozen=True)
class TransformationRecord:
    transformation_id: UUID
    operation: str
    rule_id: str
    input_count: int
    affected_count: int
    parameters: dict[str, str]
    executed_at: datetime


@dataclass
class NormalizationResult:
    clean_dataset: CleanDataset | None
    records: list[dict[str, str | None]] = field(default_factory=list)
    transformations: list[TransformationRecord] = field(default_factory=list)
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


def _decimal(value: str) -> str:
    try:
        return str(Decimal(value.strip()))
    except (InvalidOperation, AttributeError) as error:
        raise ValueError("invalid decimal") from error


def _weight(value: str) -> str:
    value = value.strip().lower()
    if value.endswith("kg"):
        return _decimal(value[:-2])
    if value.endswith("g"):
        return str(Decimal(_decimal(value[:-1])) / Decimal("1000"))
    raise ValueError("weight requires kg or g")


def normalize_dataset(
    store: ArtifactStore,
    *,
    asset: DataAsset,
    raw_records: list[RawDataRecord],
    module: ModuleCode,
    field_mapping: dict[str, str],
    schema_version: str,
    validation_config_version: str,
) -> NormalizationResult:
    required = (
        {"rating", "review_text"}
        if asset.data_kind == "reviews"
        else {"product_id", "market", "title", "seller_id", "price"}
    )
    if not required <= set(field_mapping):
        return NormalizationResult(
            None,
            issues=[
                _issue("FIELD_MAPPING_REQUIRED", "explicit mapping for required fields is required")
            ],
        )
    known_headers = set(raw_records[0].raw_payload) if raw_records else set()
    if not set(field_mapping.values()) <= known_headers:
        return NormalizationResult(
            None,
            issues=[_issue("FIELD_MAPPING_REQUIRED", "mapping references an unknown source field")],
        )
    records: list[dict[str, str | None]] = []
    rejected = 0
    seen: set[str] = set()
    for raw in raw_records:
        try:
            source = raw.raw_payload
            if asset.data_kind == "reviews":
                text = source[field_mapping["review_text"]].strip()
                if not text:
                    raise ValueError("empty review")
                rating = _decimal(source[field_mapping["rating"]])
                if Decimal(rating) < 0 or Decimal(rating) > 5:
                    raise ValueError("rating out of range")
                time_value = source.get(field_mapping.get("review_time", ""), "").strip() or None
                if time_value:
                    datetime.fromisoformat(time_value)
                record = {
                    "rating": rating,
                    "review_time": time_value,
                    "review_text": text,
                    "product_id": None,
                    "market": None,
                    "source_ref": str(asset.source_id),
                }
            elif asset.data_kind == "products":
                record = {key: source[value].strip() for key, value in field_mapping.items()}
                if not all(record[key] for key in required):
                    raise ValueError("missing required product value")
                record["price"] = _decimal(record["price"])
                if "weight_kg" in record:
                    record["weight_kg"] = _weight(record["weight_kg"])
                record["source_ref"] = str(asset.source_id)
            else:
                return NormalizationResult(
                    None,
                    issues=[
                        _issue(
                            "CONTRACT_VALIDATION_ERROR",
                            "data kind is not supported by this T03 mapping",
                        )
                    ],
                )
            key = json.dumps(record, sort_keys=True, separators=(",", ":"))
            if key in seen:
                rejected += 1
                continue
            seen.add(key)
            records.append(record)
        except (KeyError, ValueError):
            rejected += 1
    now = datetime.now(timezone.utc)
    transformation = TransformationRecord(
        uuid5(NAMESPACE_URL, f"{asset.content_hash}:{schema_version}:{validation_config_version}"),
        f"normalize_{asset.data_kind}_v1",
        validation_config_version,
        len(raw_records),
        rejected,
        {"module": module.value},
        now,
    )
    payload = json.dumps(records, sort_keys=True, separators=(",", ":")).encode()
    artifact = store.write(payload, artifact_type="clean_data", metadata_version=schema_version)
    clean = CleanDataset(
        artifact.artifact_id,
        [asset.asset_id],
        asset.data_kind,
        artifact.uri,
        artifact.content_hash,
        schema_version,
        len(records),
        rejected,
        None,
        artifact.created_at,
        [transformation.transformation_id],
    )
    return NormalizationResult(clean, records, [transformation])
