from __future__ import annotations

import io
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import numpy as np
import pytest
from sklearn.exceptions import ConvergenceWarning

from cross_border_agent.schemas import (
    AnalysisScope,
    CleanDataset,
    DataProfile,
    DataReadinessResult,
    DataSource,
    LocalMLRunMetadata,
    MLPurpose,
    ModuleCode,
    ModuleInputHeader,
    ReadinessStatus,
    ReviewInsightInput,
    ReviewTopic,
    RunMode,
)
from cross_border_agent.services.data_preparation import prepare_module_data
from cross_border_agent.services.review_analysis import analyze_reviews
from cross_border_agent.storage import ArtifactStore
from cross_border_agent.tools.review_clustering import cluster_reviews_local
from cross_border_agent.tools.review_embeddings import (
    EmbeddedReview,
    EmbeddingResult,
    embed_reviews_local,
    load_model_config,
)
from cross_border_agent.tools.review_insights import calculate_review_insights, name_review_topics


@pytest.mark.local_assets
def test_local_review_analysis_keeps_dataset_scope_and_never_uses_llm(tmp_path: Path) -> None:
    context = _review_context(tmp_path)
    result = analyze_reviews(
        store=context.store,
        review_input=context.review_input,
        clean_dataset=context.clean_dataset,
        readiness=context.readiness,
        profile=context.profile,
        config_path=Path("configs/models.yaml"),
    )

    assert result.insight.review_count == 2
    assert result.insight.rating_distribution == {"1": Decimal("0.5"), "5": Decimal("0.5")}
    assert result.insight.unclassified_ratio == Decimal("1")
    assert result.insight.product_association_coverage == Decimal("0")
    assert result.insight.market_association_coverage == Decimal("0")
    assert result.insight.prohibited_claims == [
        "product_level_review_claims",
        "market_level_review_claims",
    ]
    assert result.insight.llm_calls == result.llm_calls == 0
    assert result.local_ml_calls == 2
    assert [run.purpose.value for run in result.ml_runs] == ["embedding", "clustering"]
    assert result.ml_runs[0].model_version == "5617a9f61b028005a4858fdac845db406aefb181"
    assert result.ml_runs[1].random_seed == 20260803
    assert result.ml_runs[1].quality_metrics["silhouette"] is None
    assert any(issue.code == "LOCAL_MODEL_QUALITY_UNAVAILABLE" for issue in result.issues)
    assert [artifact.artifact_type for artifact in result.artifacts] == [
        "review_embeddings",
        "review_clusters",
    ]
    assert all(len(artifact.content_hash) == 64 for artifact in result.artifacts)
    assert not hasattr(result, "vectors")


def test_cluster_seed_traceability_and_version_conflict(tmp_path: Path) -> None:
    store = ArtifactStore(tmp_path / "artifacts")
    config = load_model_config(Path("configs/models.yaml"))
    config["clustering"] = {"n_clusters": 2, "n_init": 10, "max_iter": 300, "seed": 20260803}
    embeddings = _embedding_result(store, str(config["config_version"]))

    first = cluster_reviews_local(store=store, embeddings=embeddings, config=config)
    second = cluster_reviews_local(store=store, embeddings=embeddings, config=config)

    assert first.labels.tolist() == second.labels.tolist()
    assert first.ml_run.random_seed == 20260803
    assert sum(topic.sample_count for topic in first.topics) == 4
    assert first.unclassified_ratio == Decimal("0")
    conflicting = dict(config)
    conflicting["config_version"] = "different-version"
    with pytest.raises(ValueError, match="VERSION_MISMATCH"):
        cluster_reviews_local(store=store, embeddings=embeddings, config=conflicting)


def test_insights_keep_missing_ratings_null_and_do_not_treat_them_as_zero(tmp_path: Path) -> None:
    store = ArtifactStore(tmp_path / "artifacts")
    embeddings = _embedding_result(store, "m04_local_poc_v1", ratings=(None, None, None, None))
    config = load_model_config(Path("configs/models.yaml"))
    config["clustering"] = {"n_clusters": 2, "n_init": 10, "max_iter": 300, "seed": 20260803}
    clusters = cluster_reviews_local(store=store, embeddings=embeddings, config=config)

    calculated = calculate_review_insights(
        reviews=embeddings.reviews,
        clusters=clusters,
        ml_runs=[embeddings.ml_run, clusters.ml_run],
    )

    assert calculated.insight.rating_distribution is None
    assert calculated.insight.positive_topic_ids == []
    assert calculated.insight.negative_topic_ids == []
    assert all(topic.sentiment == "unknown" for topic in calculated.insight.topics)
    assert any(issue.code == "RATING_UNAVAILABLE" for issue in calculated.issues)


def test_empty_text_and_blocked_readiness_do_not_start_model(tmp_path: Path) -> None:
    context = _review_context(tmp_path)
    context.readiness.status = ReadinessStatus.BLOCKED
    with pytest.raises(ValueError, match="ready or degraded"):
        analyze_reviews(
            store=context.store,
            review_input=context.review_input,
            clean_dataset=context.clean_dataset,
            readiness=context.readiness,
            profile=context.profile,
            config_path=Path("configs/models.yaml"),
        )

    with pytest.raises(ValueError, match="no usable review text"):
        embed_reviews_local(
            store=context.store,
            records=[{"review_text": " "}],
            dataset_hash="a" * 64,
            config=load_model_config(Path("configs/models.yaml")),
        )


def test_missing_configured_model_fails_without_a_fallback(tmp_path: Path) -> None:
    config = load_model_config(Path("configs/models.yaml"))
    config["embedding"] = dict(config["embedding"])
    config["embedding"]["model_path"] = str(tmp_path / "missing-model")

    with pytest.raises(RuntimeError, match="LOCAL_MODEL_FAILURE"):
        embed_reviews_local(
            store=ArtifactStore(tmp_path / "artifacts"),
            records=[{"review_text": "short"}],
            dataset_hash="a" * 64,
            config=config,
        )


def test_single_cluster_quality_is_not_evaluable(tmp_path: Path) -> None:
    store = ArtifactStore(tmp_path / "artifacts")
    embeddings = _embedding_result(
        store,
        "m04_local_poc_v1",
        vectors=np.zeros((8, 2), dtype=np.float32),
        ratings=(Decimal("1"),) * 8,
    )
    with pytest.warns(ConvergenceWarning):
        result = cluster_reviews_local(
            store=store,
            embeddings=embeddings,
            config={
                "config_version": "m04_local_poc_v1",
                "clustering": {
                    "n_clusters": 8,
                    "n_init": 10,
                    "max_iter": 300,
                    "seed": 20260803,
                },
                "keyword_limit": 8,
                "representative_sample_limit": 3,
            },
        )

    assert result.ml_run.quality_metrics["silhouette"] is None
    assert any(issue.code == "LOCAL_MODEL_QUALITY_UNAVAILABLE" for issue in result.issues)


def test_topic_naming_falls_back_without_a_provider_or_llm_call() -> None:
    topic = ReviewTopic(
        topic_id="topic_0",
        cluster_id="0",
        name=None,
        sentiment="unknown",
        sample_count=1,
        sample_ratio=Decimal("1"),
        keywords=["quality"],
        representative_review_ids=["review-0"],
        average_rating=None,
    )
    named = name_review_topics([topic], enabled=True, llm_budget=1)

    assert named.llm_calls == 0
    assert named.topics[0].name == "topic_0: quality"
    assert [issue.code for issue in named.issues] == ["LLM_UNAVAILABLE"]


def test_small_sample_does_not_force_topics(tmp_path: Path) -> None:
    store = ArtifactStore(tmp_path / "artifacts")
    clusters = cluster_reviews_local(
        store=store,
        embeddings=_embedding_result(store, "m04_local_poc_v1"),
        config={
            "config_version": "m04_local_poc_v1",
            "clustering": {"n_clusters": 8, "n_init": 10, "max_iter": 300, "seed": 20260803},
            "keyword_limit": 8,
            "representative_sample_limit": 3,
        },
    )

    assert clusters.topics == []
    assert clusters.unclassified_ratio == Decimal("1")


def _embedding_result(
    store: ArtifactStore,
    config_version: str,
    ratings: tuple[Decimal | None, ...] = (
        Decimal("1"),
        Decimal("2"),
        Decimal("4"),
        Decimal("5"),
    ),
    vectors: np.ndarray | None = None,
) -> EmbeddingResult:
    reviews = tuple(
        EmbeddedReview(
            review_id=f"review-{index}",
            review_text=f"review text {index}",
            rating=rating,
            product_id=None,
            market=None,
        )
        for index, rating in enumerate(ratings)
    )
    vectors = (
        vectors
        if vectors is not None
        else np.asarray([[0.0, 0.0], [0.1, 0.1], [1.0, 1.0], [1.1, 1.1]], dtype=np.float32)
    )
    buffer = io.BytesIO()
    np.save(buffer, vectors, allow_pickle=False)
    artifact = store.write(
        buffer.getvalue(), artifact_type="review_embeddings", metadata_version=config_version
    )
    now = datetime.now(timezone.utc)
    return EmbeddingResult(
        artifact=artifact,
        reviews=reviews,
        vectors=vectors,
        ml_run=LocalMLRunMetadata(
            ml_run_id=uuid4(),
            purpose=MLPurpose.EMBEDDING,
            model_name="fixture",
            model_version="fixture-v1",
            parameters={"fixture": True},
            random_seed=None,
            input_dataset_hash="a" * 64,
            sample_count=len(reviews),
            vector_dimension=2,
            quality_metrics={},
            applicable_languages=["multilingual"],
            started_at=now,
            completed_at=now,
        ),
        issues=[],
    )


@dataclass
class _ReviewContext:
    store: ArtifactStore
    review_input: ReviewInsightInput
    clean_dataset: CleanDataset
    readiness: DataReadinessResult
    profile: DataProfile


def _review_context(tmp_path: Path) -> _ReviewContext:
    source_path = tmp_path / "reviews.csv"
    source_path.write_text(
        "Rating,Comment\n5,excellent quality\n1,质量很差\n4, \n", encoding="utf-8"
    )
    store = ArtifactStore(tmp_path / "artifacts")
    now = datetime(2026, 8, 3, tzinfo=timezone.utc)
    prepared = prepare_module_data(
        store=store,
        source=DataSource(
            source_id=uuid4(),
            source_name="T06 fixture",
            source_type="user_upload",
            official=False,
            real_time=False,
            license_or_permission="local_poc",
            retrieved_at=now,
            data_version="t06-fixture-v1",
        ),
        asset_path=source_path,
        data_kind="reviews",
        module=ModuleCode.M04,
        field_mapping={"rating": "Rating", "review_text": "Comment"},
        schema_version="t06-fixture-v1",
        validation_config_path=Path("configs/readiness/module_rules.yaml"),
    )
    assert prepared.clean_dataset is not None
    assert prepared.profile is not None
    header = ModuleInputHeader(
        task_id=uuid4(),
        scenario_id=uuid4(),
        request_version=1,
        run_mode=RunMode.MODULE_ANALYSIS,
        module=ModuleCode.M04,
        scope=AnalysisScope(claim_scope="current_dataset"),
        readiness_id=prepared.readiness.readiness_id,
        config_version="t06-fixture-v1",
        as_of=now,
    )
    return _ReviewContext(
        store=store,
        review_input=ReviewInsightInput(
            header=header,
            review_dataset_ref=prepared.clean_dataset.clean_dataset_id,
            text_field="review_text",
            rating_field="rating",
            ml_config_version="m04_local_poc_v1",
            representative_sample_limit=3,
        ),
        clean_dataset=prepared.clean_dataset,
        readiness=prepared.readiness,
        profile=prepared.profile,
    )
