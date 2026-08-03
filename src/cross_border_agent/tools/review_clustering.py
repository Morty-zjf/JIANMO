"""TC-08 fixed-config local clustering for review embeddings."""

from __future__ import annotations

import io
import re
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from uuid import NAMESPACE_URL, uuid5

import numpy as np
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score

from cross_border_agent.schemas import (
    Issue,
    IssueSeverity,
    LocalMLRunMetadata,
    MLPurpose,
    ReviewTopic,
)
from cross_border_agent.storage import ArtifactStore
from cross_border_agent.storage.artifacts import ArtifactRef
from cross_border_agent.tools.review_embeddings import EmbeddingResult


@dataclass
class ReviewClusterResult:
    artifact: ArtifactRef
    topics: list[ReviewTopic]
    labels: np.ndarray
    unclassified_ratio: Decimal
    ml_run: LocalMLRunMetadata
    issues: list[Issue]
    llm_calls: int = 0


def cluster_reviews_local(
    *, store: ArtifactStore, embeddings: EmbeddingResult, config: dict[str, object]
) -> ReviewClusterResult:
    """Cluster an immutable embedding artifact or explicitly mark it not evaluable."""
    config_version = str(config["config_version"])
    if embeddings.artifact.metadata_version != config_version:
        raise ValueError("VERSION_MISMATCH: embedding artifact configuration differs")
    _read_vectors(store, embeddings)
    clustering = _clustering_config(config)
    sample_count = len(embeddings.reviews)
    started_at = datetime.now(timezone.utc)
    requested_clusters = int(clustering["n_clusters"])
    if sample_count < requested_clusters:
        labels = np.full(sample_count, -1, dtype=np.int32)
        artifact = _write_labels(store, labels, config_version)
        completed_at = datetime.now(timezone.utc)
        issue = _issue(
            "LOCAL_MODEL_QUALITY_UNAVAILABLE",
            "sample count is below the configured cluster count; no topics were forced",
        )
        metadata = _metadata(
            embeddings,
            clustering,
            artifact,
            {"silhouette": None, "unclassified_ratio": Decimal("1")},
            started_at,
            completed_at,
        )
        return ReviewClusterResult(artifact, [], labels, Decimal("1"), metadata, [issue])

    clusterer = KMeans(
        n_clusters=requested_clusters,
        n_init=int(clustering["n_init"]),
        max_iter=int(clustering["max_iter"]),
        random_state=int(clustering["seed"]),
    )
    labels = clusterer.fit_predict(embeddings.vectors).astype(np.int32)
    artifact = _write_labels(store, labels, config_version)
    topics = _topics(embeddings, labels, clusterer.cluster_centers_, config)
    quality, issues = _quality(labels, embeddings.vectors)
    completed_at = datetime.now(timezone.utc)
    metadata = _metadata(embeddings, clustering, artifact, quality, started_at, completed_at)
    return ReviewClusterResult(artifact, topics, labels, Decimal("0"), metadata, issues)


def _read_vectors(store: ArtifactStore, embeddings: EmbeddingResult) -> None:
    payload = store.read(embeddings.artifact, metadata_version=embeddings.artifact.metadata_version)
    loaded = np.load(io.BytesIO(payload), allow_pickle=False)
    if loaded.shape != embeddings.vectors.shape or not np.array_equal(loaded, embeddings.vectors):
        raise ValueError("RESULT_INTEGRITY_ERROR: embedding artifact differs from active vectors")


def _clustering_config(config: dict[str, object]) -> dict[str, object]:
    clustering = config.get("clustering")
    if not isinstance(clustering, dict):
        raise ValueError("CONTRACT_VALIDATION_ERROR: clustering configuration is missing")
    required = {"n_clusters", "n_init", "max_iter", "seed"}
    if required - set(clustering) or any(int(clustering[key]) < 1 for key in required):
        raise ValueError("CONTRACT_VALIDATION_ERROR: clustering configuration is invalid")
    return clustering


def _write_labels(store: ArtifactStore, labels: np.ndarray, config_version: str) -> ArtifactRef:
    buffer = io.BytesIO()
    np.save(buffer, labels, allow_pickle=False)
    return store.write(
        buffer.getvalue(), artifact_type="review_clusters", metadata_version=config_version
    )


def _metadata(
    embeddings: EmbeddingResult,
    clustering: dict[str, object],
    artifact: ArtifactRef,
    quality: dict[str, Decimal | None],
    started_at: datetime,
    completed_at: datetime,
) -> LocalMLRunMetadata:
    return LocalMLRunMetadata(
        ml_run_id=uuid5(
            NAMESPACE_URL,
            f"clustering:{embeddings.artifact.content_hash}:{artifact.content_hash}",
        ),
        purpose=MLPurpose.CLUSTERING,
        model_name="sklearn.KMeans",
        model_version="1.6.1",
        parameters=dict(clustering),
        random_seed=int(clustering["seed"]),
        input_dataset_hash=embeddings.artifact.content_hash,
        sample_count=len(embeddings.reviews),
        vector_dimension=None,
        quality_metrics=quality,
        applicable_languages=[],
        started_at=started_at,
        completed_at=completed_at,
    )


def _topics(
    embeddings: EmbeddingResult,
    labels: np.ndarray,
    centers: np.ndarray,
    config: dict[str, object],
) -> list[ReviewTopic]:
    topics: list[ReviewTopic] = []
    for cluster_id in sorted(set(labels.tolist())):
        member_indexes = np.flatnonzero(labels == cluster_id)
        members = [embeddings.reviews[index] for index in member_indexes]
        distances = np.linalg.norm(embeddings.vectors[member_indexes] - centers[cluster_id], axis=1)
        ordered_indexes = member_indexes[np.argsort(distances, kind="stable")]
        keywords = _keywords(members, int(config["keyword_limit"]))
        average_rating = _average([member.rating for member in members])
        topic_id = f"topic_{cluster_id}"
        topics.append(
            ReviewTopic(
                topic_id=topic_id,
                cluster_id=str(cluster_id),
                name=_fallback_name(topic_id, keywords),
                sentiment="unknown",
                sample_count=len(members),
                sample_ratio=Decimal(len(members)) / Decimal(len(embeddings.reviews)),
                keywords=keywords,
                representative_review_ids=[
                    embeddings.reviews[index].review_id
                    for index in ordered_indexes[: int(config["representative_sample_limit"])]
                ],
                average_rating=average_rating,
            )
        )
    return topics


def _quality(
    labels: np.ndarray, vectors: np.ndarray
) -> tuple[dict[str, Decimal | None], list[Issue]]:
    cluster_count = len(set(labels.tolist()))
    if not 2 <= cluster_count < len(labels):
        return (
            {"silhouette": None, "unclassified_ratio": Decimal("0")},
            [
                _issue(
                    "LOCAL_MODEL_QUALITY_UNAVAILABLE",
                    "silhouette is not evaluable for this cluster shape",
                )
            ],
        )
    return (
        {
            "silhouette": Decimal(str(silhouette_score(vectors, labels))),
            "unclassified_ratio": Decimal("0"),
        },
        [],
    )


def _keywords(reviews: list[object], limit: int) -> list[str]:
    counts: Counter[str] = Counter()
    for review in reviews:
        counts.update(re.findall(r"[^\W\d_]+", review.review_text.lower(), flags=re.UNICODE))
    ranked = sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    return [word for word, _count in ranked[:limit]]


def _average(values: list[Decimal | None]) -> Decimal | None:
    known = [value for value in values if value is not None]
    return sum(known) / Decimal(len(known)) if known else None


def _fallback_name(topic_id: str, keywords: list[str]) -> str:
    return f"{topic_id}: {', '.join(keywords)}" if keywords else topic_id


def _issue(code: str, message: str) -> Issue:
    return Issue(
        issue_id=uuid5(NAMESPACE_URL, f"{code}:{message}"),
        code=code,
        severity=IssueSeverity.WARNING,
        message=message,
        created_at=datetime.now(timezone.utc),
    )
