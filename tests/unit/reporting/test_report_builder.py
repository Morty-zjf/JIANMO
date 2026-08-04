from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

import pytest

from cross_border_agent.schemas import EvidenceStatus, ModuleCode
from cross_border_agent.services.report_builder import build_m04_report
from cross_border_agent.storage import ArtifactStore


def test_m04_report_requires_evidence(tmp_path) -> None:
    with pytest.raises(ValueError, match="evidence"):
        build_m04_report(
            task_id=uuid4(),
            scenario_id=uuid4(),
            request_version=1,
            module_result_id=uuid4(),
            gate_result_id=uuid4(),
            readiness_id=uuid4(),
            claim_scope="fixture dataset",
            evidence_status=EvidenceStatus.SUFFICIENT,
            evidence_ids=[],
            limitations=[],
            disabled_metrics=[],
            missing_requirements=[],
            store=ArtifactStore(tmp_path),
            generated_at=datetime(2026, 8, 4, tzinfo=timezone.utc),
        )


def test_insufficient_m04_builds_gap_without_a_module_result(tmp_path) -> None:
    report, markdown = build_m04_report(
        task_id=uuid4(),
        scenario_id=uuid4(),
        request_version=1,
        module_result_id=None,
        gate_result_id=uuid4(),
        readiness_id=uuid4(),
        claim_scope="fixture dataset",
        evidence_status=EvidenceStatus.INSUFFICIENT_EVIDENCE,
        evidence_ids=[],
        limitations=[],
        disabled_metrics=[],
        missing_requirements=["confirm_source_license"],
        store=ArtifactStore(tmp_path),
        generated_at=datetime(2026, 8, 4, tzinfo=timezone.utc),
    )

    assert report.affected_modules == [ModuleCode.M04]
    assert report.header.review_status.value == "needs_review"
    assert report.header.content_ref.startswith("artifact://report_markdown/")
    assert "overall_score" not in markdown


def test_sufficient_m04_builds_traceable_module_report(tmp_path) -> None:
    evidence_id = uuid4()
    report, markdown = build_m04_report(
        task_id=uuid4(),
        scenario_id=uuid4(),
        request_version=1,
        module_result_id=uuid4(),
        gate_result_id=uuid4(),
        readiness_id=uuid4(),
        claim_scope="fixture dataset",
        evidence_status=EvidenceStatus.SUFFICIENT,
        evidence_ids=[evidence_id],
        limitations=[],
        disabled_metrics=[],
        missing_requirements=[],
        store=ArtifactStore(tmp_path),
        generated_at=datetime(2026, 8, 4, tzinfo=timezone.utc),
    )

    assert report.module is ModuleCode.M04
    assert report.header.evidence_ids == [evidence_id]
    assert report.header.content_ref.startswith("artifact://report_markdown/")
    assert report.header.review_status.value == "needs_review"
    assert "overall_score" not in markdown
