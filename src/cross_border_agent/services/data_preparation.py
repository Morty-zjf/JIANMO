"""SC-02 composition of local data registration, normalization, profiling, and readiness."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

from cross_border_agent.schemas import (
    CleanDataset,
    DataProfile,
    DataReadinessResult,
    DataSource,
    Issue,
    ModuleCode,
)
from cross_border_agent.storage import ArtifactStore
from cross_border_agent.tools.data_assets import register_data_asset
from cross_border_agent.tools.data_profile import profile_dataset
from cross_border_agent.tools.normalization import TransformationRecord, normalize_dataset
from cross_border_agent.tools.readiness import evaluate_module_readiness, load_readiness_config


@dataclass
class DataPreparationResult:
    readiness: DataReadinessResult
    clean_dataset: CleanDataset | None
    profile: DataProfile | None
    issues: list[Issue]
    transformations: list[TransformationRecord]
    prohibited_claims: list[str]
    llm_calls: int


def prepare_module_data(
    *,
    store: ArtifactStore,
    source: DataSource,
    asset_path: Path,
    data_kind: str,
    module: ModuleCode,
    field_mapping: dict[str, str],
    schema_version: str,
    validation_config_path: Path,
) -> DataPreparationResult:
    config = load_readiness_config(validation_config_path)
    registered = register_data_asset(
        store,
        source=source,
        asset_path=asset_path,
        declared_data_kind=data_kind,
        schema_version=schema_version,
    )
    if registered.asset is None:
        evaluation = evaluate_module_readiness(
            module=module, clean_datasets=[], profile=_empty_profile(), config=config
        )
        issues = [*registered.issues, *evaluation.issues]
        return DataPreparationResult(
            _with_issue_ids(evaluation.readiness, issues, []),
            None,
            None,
            issues,
            [],
            evaluation.prohibited_claims,
            0,
        )
    normalized = normalize_dataset(
        store,
        asset=registered.asset,
        raw_records=registered.raw_records,
        module=module,
        field_mapping=field_mapping,
        schema_version=schema_version,
        validation_config_version=config.config_version,
    )
    if normalized.clean_dataset is None:
        evaluation = evaluate_module_readiness(
            module=module, clean_datasets=[], profile=_empty_profile(), config=config
        )
        issues = [*registered.issues, *normalized.issues, *evaluation.issues]
        return DataPreparationResult(
            _with_issue_ids(evaluation.readiness, issues, normalized.transformations),
            None,
            None,
            issues,
            normalized.transformations,
            evaluation.prohibited_claims,
            0,
        )
    profile_result = profile_dataset(
        store,
        clean_dataset=normalized.clean_dataset,
        module=module,
        quality_config_version=config.config_version,
    )
    evaluation = evaluate_module_readiness(
        module=module,
        clean_datasets=[normalized.clean_dataset],
        profile=profile_result.profile,
        config=config,
        store=store,
    )
    issues = [
        *registered.issues,
        *normalized.issues,
        *profile_result.issues,
        *evaluation.issues,
    ]
    return DataPreparationResult(
        _with_issue_ids(evaluation.readiness, issues, normalized.transformations),
        normalized.clean_dataset,
        profile_result.profile,
        issues,
        normalized.transformations,
        evaluation.prohibited_claims,
        0,
    )


def _empty_profile():
    return DataProfile(0, {}, Decimal("0"), {}, {})


def _with_issue_ids(
    readiness: DataReadinessResult,
    issues: list[Issue],
    transformations: list[TransformationRecord],
) -> DataReadinessResult:
    readiness.warning_ids = [
        issue.issue_id for issue in issues if issue.severity.value == "warning"
    ]
    readiness.error_ids = [issue.issue_id for issue in issues if issue.severity.value != "warning"]
    readiness.transformation_ids = [
        transformation.transformation_id for transformation in transformations
    ]
    return readiness
