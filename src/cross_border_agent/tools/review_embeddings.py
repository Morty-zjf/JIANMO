"""TC-07 deterministic, local-only review embedding."""

from __future__ import annotations

import hashlib
import io
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

import numpy as np
from sentence_transformers import SentenceTransformer

from cross_border_agent.schemas import Issue, LocalMLRunMetadata, MLPurpose
from cross_border_agent.storage import ArtifactStore
from cross_border_agent.storage.artifacts import ArtifactRef


@dataclass(frozen=True)
class EmbeddedReview:
    """A normalized review kept only for the active local analysis call."""

    review_id: str
    review_text: str
    rating: Decimal | None
    product_id: str | None
    market: str | None


@dataclass
class EmbeddingResult:
    artifact: ArtifactRef
    reviews: tuple[EmbeddedReview, ...]
    vectors: np.ndarray
    ml_run: LocalMLRunMetadata
    issues: list[Issue]
    llm_calls: int = 0


def load_model_config(config_path: Path) -> dict[str, object]:
    """Load the repository's JSON-compatible YAML model configuration."""
    try:
        config = json.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise ValueError(
            f"CONTRACT_VALIDATION_ERROR: invalid model configuration: {error}"
        ) from error
    if not isinstance(config, dict) or config.get("approved") is not True:
        raise ValueError("CONFIG_NOT_APPROVED: local review model configuration is not approved")
    return config


def embed_reviews_local(
    *,
    store: ArtifactStore,
    records: list[dict[str, object]],
    dataset_hash: str,
    config: dict[str, object],
) -> EmbeddingResult:
    """Write one immutable local vector artifact without any network fallback."""
    _validate_dataset_hash(dataset_hash)
    embedding = _embedding_config(config)
    reviews = _prepare_reviews(records)
    if not reviews:
        raise ValueError("CONTRACT_VALIDATION_ERROR: no usable review text")

    model_path = Path(str(embedding["model_path"]))
    _verify_model_asset(model_path, str(embedding["weight_sha256"]))
    started_at = datetime.now(timezone.utc)
    try:
        model = SentenceTransformer(str(model_path), local_files_only=True)
        model.max_seq_length = int(embedding["max_length"])
        vectors = np.asarray(
            model.encode(
                [review.review_text for review in reviews],
                batch_size=int(embedding["batch_size"]),
                normalize_embeddings=bool(embedding["normalize_embeddings"]),
                show_progress_bar=False,
            ),
            dtype=np.float32,
        )
    except Exception as error:  # The model library does not expose a stable exception base.
        raise RuntimeError(
            f"LOCAL_MODEL_FAILURE: unable to load or encode with configured model: {error}"
        ) from error
    if vectors.ndim != 2 or vectors.shape[0] != len(reviews):
        raise RuntimeError(
            "LOCAL_MODEL_FAILURE: configured model returned an invalid embedding matrix"
        )

    buffer = io.BytesIO()
    np.save(buffer, vectors, allow_pickle=False)
    artifact = store.write(
        buffer.getvalue(),
        artifact_type="review_embeddings",
        metadata_version=str(config["config_version"]),
    )
    completed_at = datetime.now(timezone.utc)
    metadata = LocalMLRunMetadata(
        ml_run_id=uuid5(
            NAMESPACE_URL,
            f"embedding:{dataset_hash}:{config['config_version']}:{artifact.content_hash}",
        ),
        purpose=MLPurpose.EMBEDDING,
        model_name=str(embedding["name"]),
        model_version=str(embedding["model_revision"]),
        parameters=dict(embedding),
        random_seed=None,
        input_dataset_hash=dataset_hash,
        sample_count=len(reviews),
        vector_dimension=int(vectors.shape[1]),
        quality_metrics={},
        applicable_languages=list(embedding["applicable_languages"]),
        started_at=started_at,
        completed_at=completed_at,
    )
    return EmbeddingResult(artifact, reviews, vectors, metadata, [])


def _prepare_reviews(records: list[dict[str, object]]) -> tuple[EmbeddedReview, ...]:
    reviews: list[EmbeddedReview] = []
    for record in records:
        text = str(record.get("review_text") or "").strip()
        if not text:
            continue
        canonical = json.dumps(record, ensure_ascii=False, sort_keys=True, default=str)
        review_id = str(record.get("review_id") or uuid5(NAMESPACE_URL, canonical))
        reviews.append(
            EmbeddedReview(
                review_id=review_id,
                review_text=text,
                rating=_rating_or_none(record.get("rating")),
                product_id=_optional_text(record.get("product_id")),
                market=_optional_text(record.get("market")),
            )
        )
    return tuple(sorted(reviews, key=lambda review: review.review_id))


def _embedding_config(config: dict[str, object]) -> dict[str, object]:
    embedding = config.get("embedding")
    if not isinstance(embedding, dict):
        raise ValueError("CONTRACT_VALIDATION_ERROR: embedding configuration is missing")
    required = {
        "name",
        "model_path",
        "model_revision",
        "weight_sha256",
        "max_length",
        "batch_size",
        "normalize_embeddings",
        "applicable_languages",
    }
    if required - set(embedding):
        raise ValueError("CONTRACT_VALIDATION_ERROR: embedding configuration is incomplete")
    return embedding


def _verify_model_asset(model_path: Path, expected_hash: str) -> None:
    weight_path = model_path / "pytorch_model.bin"
    if not model_path.is_dir() or not weight_path.is_file():
        raise RuntimeError("LOCAL_MODEL_FAILURE: configured local model asset is unavailable")
    with weight_path.open("rb") as weight_file:
        actual_hash = hashlib.file_digest(weight_file, "sha256").hexdigest()
    if actual_hash != expected_hash:
        raise RuntimeError("LOCAL_MODEL_FAILURE: configured local model hash does not match")


def _rating_or_none(value: object) -> Decimal | None:
    if value in (None, ""):
        return None
    try:
        rating = Decimal(str(value))
    except (ArithmeticError, ValueError):
        return None
    return rating if Decimal("0") <= rating <= Decimal("5") else None


def _optional_text(value: object) -> str | None:
    text = str(value or "").strip()
    return text or None


def _validate_dataset_hash(dataset_hash: str) -> None:
    if len(dataset_hash) != 64 or any(
        character not in "0123456789abcdef" for character in dataset_hash
    ):
        raise ValueError("CONTRACT_VALIDATION_ERROR: dataset hash must be a lower-case SHA-256")
