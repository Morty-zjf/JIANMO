"""SC-04 composition of the independent local M04 review-analysis tools."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

from cross_border_agent.schemas import (
    CleanDataset,
    DataProfile,
    DataReadinessResult,
    Issue,
    LocalMLRunMetadata,
    ReadinessStatus,
    ReviewInsightInput,
    ReviewInsightResult,
)
from cross_border_agent.storage import ArtifactStore
from cross_border_agent.storage.artifacts import ArtifactRef
from cross_border_agent.tools.data_profile import read_clean_records
from cross_border_agent.tools.review_clustering import cluster_reviews_local
from cross_border_agent.tools.review_embeddings import embed_reviews_local, load_model_config
from cross_border_agent.tools.review_insights import calculate_review_insights, name_review_topics


@dataclass
class ReviewAnalysisResult:
    insight: ReviewInsightResult
    ml_runs: list[LocalMLRunMetadata]
    artifacts: list[ArtifactRef]
    issues: list[Issue]
    llm_calls: int = 0
    local_ml_calls: int = 2


def analyze_reviews(
    *,
    store: ArtifactStore,
    review_input: ReviewInsightInput,
    clean_dataset: CleanDataset,
    readiness: DataReadinessResult,
    profile: DataProfile,
    config_path: Path,
) -> ReviewAnalysisResult:
    """Run TC-07, TC-08, TC-09, and TC-10 fallback without Graph or external calls."""
    if readiness.module is not review_input.header.module:
        raise ValueError("VERSION_MISMATCH: readiness module differs from review input")
    if readiness.readiness_id != review_input.header.readiness_id:
        raise ValueError("VERSION_MISMATCH: readiness identifier differs from review input")
    if clean_dataset.clean_dataset_id != review_input.review_dataset_ref:
        raise ValueError("VERSION_MISMATCH: clean dataset differs from review input")
    if readiness.status not in {ReadinessStatus.READY, ReadinessStatus.DEGRADED}:
        raise ValueError("CONTRACT_VALIDATION_ERROR: M04 must be ready or degraded before analysis")
    config = load_model_config(config_path)
    if review_input.ml_config_version != config["config_version"]:
        raise ValueError("VERSION_MISMATCH: review input model configuration differs")
    if review_input.representative_sample_limit != config["representative_sample_limit"]:
        raise ValueError("VERSION_MISMATCH: representative sample limit differs")
    records = read_clean_records(store, clean_dataset)
    embeddings = embed_reviews_local(
        store=store,
        records=records,
        dataset_hash=clean_dataset.content_hash,
        config=config,
    )
    clusters = cluster_reviews_local(store=store, embeddings=embeddings, config=config)
    calculated = calculate_review_insights(
        reviews=embeddings.reviews,
        clusters=clusters,
        ml_runs=[embeddings.ml_run, clusters.ml_run],
    )
    _validate_profile_coverage(calculated.insight, profile)
    naming_config = config.get("topic_naming")
    if not isinstance(naming_config, dict):
        raise ValueError("CONTRACT_VALIDATION_ERROR: topic naming configuration is missing")
    naming = name_review_topics(
        calculated.insight.topics,
        enabled=bool(naming_config.get("enabled", False)),
        llm_budget=int(naming_config.get("llm_budget", 0)),
    )
    calculated.insight.topics = naming.topics
    return ReviewAnalysisResult(
        insight=calculated.insight,
        ml_runs=[embeddings.ml_run, clusters.ml_run],
        artifacts=[embeddings.artifact, clusters.artifact],
        issues=[*embeddings.issues, *clusters.issues, *calculated.issues, *naming.issues],
        llm_calls=0,
        local_ml_calls=2,
    )


def _validate_profile_coverage(insight: ReviewInsightResult, profile: DataProfile) -> None:
    expected_product = profile.association_coverage.get("product_id", Decimal("0"))
    expected_market = profile.association_coverage.get("market", Decimal("0"))
    if (
        insight.product_association_coverage != expected_product
        or insight.market_association_coverage != expected_market
    ):
        raise ValueError(
            "RESULT_INTEGRITY_ERROR: review association coverage differs from data profile"
        )
