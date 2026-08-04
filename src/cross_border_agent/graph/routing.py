"""Deterministic M04-only routing for T10."""

from __future__ import annotations

from cross_border_agent.schemas import ReadinessStatus


def route_readiness(status: ReadinessStatus) -> str:
    if status is ReadinessStatus.BLOCKED:
        return "input_required"
    if status in {ReadinessStatus.READY, ReadinessStatus.DEGRADED}:
        return "review_analysis"
    raise ValueError("CONTRACT_VALIDATION_ERROR")
