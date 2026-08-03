"""TC-05 module-specific deterministic readiness evaluation."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from cross_border_agent.schemas import (
    CleanDataset,
    DataProfile,
    DataReadinessResult,
    Issue,
    IssueSeverity,
    ModuleCode,
    ReadinessStatus,
)
from cross_border_agent.storage import ArtifactStore

from .data_profile import read_clean_records


@dataclass(frozen=True)
class ModuleRule:
    required: list[str]
    optional: list[str]
    metrics: dict[str, list[str]]


@dataclass(frozen=True)
class ReadinessConfig:
    config_version: str
    rules: dict[ModuleCode, ModuleRule]


@dataclass
class ReadinessEvaluation:
    readiness: DataReadinessResult
    issues: list[Issue]
    prohibited_claims: list[str]


def load_readiness_config(path: Path) -> ReadinessConfig:
    payload = json.loads(path.read_text(encoding="utf-8"))
    return ReadinessConfig(
        config_version=payload["config_version"],
        rules={ModuleCode(code): ModuleRule(**rule) for code, rule in payload["modules"].items()},
    )


def evaluate_module_readiness(
    *,
    module: ModuleCode,
    clean_datasets: list[CleanDataset],
    profile: DataProfile,
    config: ReadinessConfig,
    store: ArtifactStore | None = None,
) -> ReadinessEvaluation:
    rule = config.rules[module]
    records = _records(clean_datasets, store)
    fields = {key for record in records for key in record}
    missing_required = [
        name for name in rule.required if _field_unusable(records, fields, profile, name)
    ]
    issues: list[Issue] = []
    if not records:
        missing_required = rule.required
    if missing_required:
        missing = ",".join(missing_required)
        issues.append(
            _issue(
                "MISSING_REQUIRED_FIELDS",
                missing,
                remediation=f"provide usable values for: {missing}",
            )
        )
        status = ReadinessStatus.BLOCKED
        available: list[str] = []
        disabled = sorted(rule.metrics)
    else:
        available = [
            metric
            for metric, inputs in rule.metrics.items()
            if not any(_field_unusable(records, fields, profile, name) for name in inputs)
        ]
        disabled = [metric for metric in rule.metrics if metric not in available]
        status = ReadinessStatus.DEGRADED if disabled else ReadinessStatus.READY
        if disabled:
            disabled_metrics = ",".join(disabled)
            issues.append(
                _issue(
                    "METRIC_DISABLED",
                    disabled_metrics,
                    IssueSeverity.WARNING,
                    remediation=f"provide fields required by: {disabled_metrics}",
                )
            )
    prohibited = _prohibited_claims(module, disabled)
    task_id = uuid5(NAMESPACE_URL, f"readiness:{module.value}:{config.config_version}")
    readiness = DataReadinessResult(
        readiness_id=uuid5(
            NAMESPACE_URL,
            f"{task_id}:{','.join(dataset.content_hash for dataset in clean_datasets)}",
        ),
        task_id=task_id,
        scenario_id=uuid5(NAMESPACE_URL, f"scenario:{task_id}"),
        module=module,
        status=status,
        validation_config_version=config.config_version,
        evaluated_at=datetime.now(timezone.utc),
        clean_data_refs=[dataset.clean_dataset_id for dataset in clean_datasets]
        if status is not ReadinessStatus.BLOCKED
        else [],
        available_metrics=available,
        disabled_metrics=disabled,
        warning_ids=[issue.issue_id for issue in issues if issue.severity is IssueSeverity.WARNING],
        error_ids=[
            issue.issue_id for issue in issues if issue.severity is not IssueSeverity.WARNING
        ],
        llm_calls=0,
    )
    return ReadinessEvaluation(readiness, issues, prohibited)


def _records(
    clean_datasets: list[CleanDataset], store: ArtifactStore | None
) -> list[dict[str, object]]:
    if store is None:
        return []
    return [record for dataset in clean_datasets for record in read_clean_records(store, dataset)]


def _all_missing(records: list[dict[str, object]], name: str) -> bool:
    return all(record.get(name) in (None, "") for record in records)


def _field_unusable(
    records: list[dict[str, object]],
    fields: set[str],
    profile: DataProfile,
    name: str,
) -> bool:
    return (
        name not in fields
        or _all_missing(records, name)
        or profile.invalid_ratio_by_field.get(name) == Decimal("1")
    )


def _issue(
    code: str,
    message: str,
    severity: IssueSeverity = IssueSeverity.BLOCKING,
    remediation: str | None = None,
) -> Issue:
    return Issue(
        uuid5(NAMESPACE_URL, f"{code}:{message}"),
        code,
        severity,
        message,
        datetime.now(timezone.utc),
        remediation=remediation,
    )


def _prohibited_claims(module: ModuleCode, disabled: list[str]) -> list[str]:
    claims = []
    if module is ModuleCode.M04:
        if "product_level_claims" in disabled:
            claims.append("product_level_review_claims")
        if "market_level_claims" in disabled:
            claims.append("market_level_review_claims")
    if module is ModuleCode.M08 and "inventory_coverage" in disabled:
        claims.append("inventory_coverage_claim")
    return claims
