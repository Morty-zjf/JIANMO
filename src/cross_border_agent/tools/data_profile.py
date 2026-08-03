"""TC-04 deterministic profiles for clean local datasets."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from uuid import NAMESPACE_URL, uuid5

from cross_border_agent.schemas import CleanDataset, DataProfile, Issue, IssueSeverity, ModuleCode
from cross_border_agent.storage import ArtifactStore, verify_content_hash


@dataclass
class ProfileResult:
    profile: DataProfile
    issues: list[Issue] = field(default_factory=list)
    llm_calls: int = 0


def read_clean_records(
    store: ArtifactStore, clean_dataset: CleanDataset
) -> list[dict[str, object]]:
    content = store.resolve(clean_dataset.uri).read_bytes()
    if not verify_content_hash(content, clean_dataset.content_hash):
        raise ValueError("RESULT_INTEGRITY_ERROR: clean dataset content hash differs")
    payload = json.loads(content)
    if not isinstance(payload, list) or not all(isinstance(row, dict) for row in payload):
        raise ValueError("CONTRACT_VALIDATION_ERROR: clean dataset must be a JSON record list")
    return payload


def profile_dataset(
    store: ArtifactStore,
    *,
    clean_dataset: CleanDataset,
    module: ModuleCode,
    quality_config_version: str,
) -> ProfileResult:
    records = read_clean_records(store, clean_dataset)
    fields = sorted({key for row in records for key in row})
    count = len(records)
    if count == 0:
        issue = Issue(
            issue_id=clean_dataset.clean_dataset_id,
            code="CONTRACT_VALIDATION_ERROR",
            severity=IssueSeverity.BLOCKING,
            message="clean dataset has no records",
            created_at=datetime.now().astimezone(),
        )
        return ProfileResult(DataProfile(0, {}, Decimal("0"), {}, {}), [issue])
    missing = {
        name: Decimal(sum(row.get(name) in (None, "") for row in records)) / Decimal(count)
        for name in fields
    }
    unique_count = len({json.dumps(row, sort_keys=True) for row in records})
    duplicate_ratio = Decimal(count - unique_count) / Decimal(count)
    invalid: dict[str, Decimal] = {}
    if module is ModuleCode.M04 and "rating" in fields:
        invalid["rating"] = Decimal(
            sum(
                not _valid_rating(row.get("rating"))
                for row in records
                if row.get("rating") not in (None, "")
            )
        ) / Decimal(count)
    if module is ModuleCode.M04 and "review_time" in fields:
        invalid["review_time"] = Decimal(
            sum(
                not _valid_datetime(row.get("review_time"))
                for row in records
                if row.get("review_time") not in (None, "")
            )
        ) / Decimal(count)
    association = {
        name: (Decimal(sum(row.get(name) not in (None, "") for row in records)) / Decimal(count))
        for name in ("product_id", "market")
        if name in fields
    }
    times = [
        datetime.fromisoformat(str(row["review_time"]))
        for row in records
        if row.get("review_time") not in (None, "") and _valid_datetime(row.get("review_time"))
    ]
    issues = _profile_issues(missing, duplicate_ratio, invalid, association)
    return ProfileResult(
        DataProfile(
            field_count=len(fields),
            missing_ratio_by_field=missing,
            duplicate_ratio=duplicate_ratio,
            invalid_ratio_by_field=invalid,
            association_coverage=association,
            time_min=min(times) if times else None,
            time_max=max(times) if times else None,
        ),
        issues,
    )


def _profile_issues(
    missing: dict[str, Decimal],
    duplicate_ratio: Decimal,
    invalid: dict[str, Decimal],
    association: dict[str, Decimal],
) -> list[Issue]:
    issues: list[Issue] = []
    for field_name, ratio in missing.items():
        if ratio > 0:
            issues.append(_issue("MISSING_FIELD_VALUES", field_name))
    if duplicate_ratio > 0:
        issues.append(_issue("DUPLICATE_RECORDS", str(duplicate_ratio)))
    for field_name, ratio in invalid.items():
        if ratio > 0:
            issues.append(_issue("INVALID_FIELD_VALUES", field_name))
    for field_name, coverage in association.items():
        if coverage < 1:
            issues.append(_issue("ASSOCIATION_COVERAGE_INCOMPLETE", field_name))
    return issues


def _issue(code: str, message: str) -> Issue:
    return Issue(
        uuid5(NAMESPACE_URL, f"{code}:{message}"),
        code,
        IssueSeverity.WARNING,
        message,
        datetime.now(timezone.utc),
    )


def _valid_rating(value: object) -> bool:
    try:
        rating = Decimal(str(value))
    except (ArithmeticError, ValueError):
        return False
    return Decimal("0") <= rating <= Decimal("5")


def _valid_datetime(value: object) -> bool:
    try:
        datetime.fromisoformat(str(value))
    except ValueError:
        return False
    return True
