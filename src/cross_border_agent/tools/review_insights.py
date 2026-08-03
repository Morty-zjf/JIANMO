"""TC-09 deterministic review-level statistics and scope restrictions."""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime, timezone
from decimal import Decimal
from uuid import NAMESPACE_URL, uuid5

from cross_border_agent.schemas import (
    Issue,
    IssueSeverity,
    LocalMLRunMetadata,
    ReviewInsightResult,
    ReviewTopic,
)
from cross_border_agent.tools.review_clustering import ReviewClusterResult
from cross_border_agent.tools.review_embeddings import EmbeddedReview


@dataclass
class ReviewInsightsCalculation:
    insight: ReviewInsightResult
    issues: list[Issue]
    llm_calls: int = 0


@dataclass
class TopicNamingResult:
    topics: list[ReviewTopic]
    issues: list[Issue]
    llm_calls: int = 0


def name_review_topics(
    topics: list[ReviewTopic], *, enabled: bool, llm_budget: int
) -> TopicNamingResult:
    """TC-10's local fallback when no LLM Provider is configured for this MVP."""
    fallback_topics = [replace(topic, name=_fallback_name(topic)) for topic in topics]
    if not enabled:
        return TopicNamingResult(fallback_topics, [])
    if llm_budget < 1:
        return TopicNamingResult(
            fallback_topics,
            [_issue("LLM_UNAVAILABLE", "topic naming requested without an approved LLM budget")],
        )
    return TopicNamingResult(
        fallback_topics,
        [_issue("LLM_UNAVAILABLE", "no approved topic-naming Provider is configured")],
    )


def calculate_review_insights(
    *,
    reviews: tuple[EmbeddedReview, ...],
    clusters: ReviewClusterResult,
    ml_runs: list[LocalMLRunMetadata],
) -> ReviewInsightsCalculation:
    """Build an M04-only result; unknown sentiment stays unknown rather than numeric."""
    if not reviews:
        raise ValueError("CONTRACT_VALIDATION_ERROR: no usable review text")
    if clusters.ml_run.ml_run_id not in [run.ml_run_id for run in ml_runs]:
        raise ValueError("VERSION_MISMATCH: clustering metadata is missing")
    if sum(topic.sample_count for topic in clusters.topics) + int(
        clusters.unclassified_ratio * Decimal(len(reviews))
    ) != len(reviews):
        raise ValueError(
            "RESULT_INTEGRITY_ERROR: topic and unclassified counts differ from review count"
        )

    issues = list(clusters.issues)
    distribution = _rating_distribution(reviews, issues)
    product_coverage = _coverage(reviews, "product_id")
    market_coverage = _coverage(reviews, "market")
    prohibited_claims: list[str] = []
    if product_coverage < Decimal("1"):
        prohibited_claims.append("product_level_review_claims")
    if market_coverage < Decimal("1"):
        prohibited_claims.append("market_level_review_claims")
    issues.append(
        _issue(
            "SENTIMENT_CLASSIFICATION_UNAVAILABLE",
            "no approved deterministic sentiment classifier is configured; topics remain unknown",
        )
    )
    return ReviewInsightsCalculation(
        ReviewInsightResult(
            review_count=len(reviews),
            rating_distribution=distribution,
            topics=clusters.topics,
            positive_topic_ids=[],
            negative_topic_ids=[],
            unclassified_ratio=clusters.unclassified_ratio,
            ml_run_ids=[run.ml_run_id for run in ml_runs],
            product_association_coverage=product_coverage,
            market_association_coverage=market_coverage,
            prohibited_claims=prohibited_claims,
            llm_calls=0,
        ),
        issues,
    )


def _rating_distribution(
    reviews: tuple[EmbeddedReview, ...], issues: list[Issue]
) -> dict[str, Decimal] | None:
    ratings = [review.rating for review in reviews if review.rating is not None]
    invalid_count = sum(review.rating is None for review in reviews)
    if invalid_count:
        issues.append(
            _issue(
                "RATING_UNAVAILABLE",
                "reviews with missing or invalid ratings are excluded from the rating distribution",
            )
        )
    if not ratings:
        return None
    denominator = Decimal(len(ratings))
    return {
        str(rating): Decimal(sum(candidate == rating for candidate in ratings)) / denominator
        for rating in sorted(set(ratings))
    }


def _coverage(reviews: tuple[EmbeddedReview, ...], field_name: str) -> Decimal:
    return Decimal(sum(getattr(review, field_name) is not None for review in reviews)) / Decimal(
        len(reviews)
    )


def _issue(code: str, message: str) -> Issue:
    return Issue(
        issue_id=uuid5(NAMESPACE_URL, f"{code}:{message}"),
        code=code,
        severity=IssueSeverity.WARNING,
        message=message,
        created_at=datetime.now(timezone.utc),
    )


def _fallback_name(topic: ReviewTopic) -> str:
    return f"{topic.topic_id}: {', '.join(topic.keywords)}" if topic.keywords else topic.topic_id
