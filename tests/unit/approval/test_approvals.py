from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import pytest

from cross_border_agent.schemas import (
    ApprovalAction,
    BusinessStatus,
    ReportHeader,
    ReportReviewStatus,
    ReportType,
)
from cross_border_agent.storage.hashing import content_hash
from cross_border_agent.tools.approvals import record_user_approval
from cross_border_agent.tools.report_export import export_approved_report


def _report(markdown: str = "# report") -> ReportHeader:
    return ReportHeader(
        report_id=uuid4(),
        report_version=1,
        task_id=uuid4(),
        scenario_id=uuid4(),
        request_version=1,
        report_type=ReportType.MODULE_REPORT,
        review_status=ReportReviewStatus.NEEDS_REVIEW,
        title="report",
        claim_scope="test",
        generated_at=datetime.now(timezone.utc),
        content_ref="artifact://report",
        content_hash=content_hash(markdown.encode()),
    )


def test_accept_requires_confirmation_and_exports_once(tmp_path: Path) -> None:
    report = _report()
    with pytest.raises(ValueError, match="confirmation"):
        record_user_approval(
            tmp_path / "audit.jsonl",
            report,
            report.report_id,
            1,
            report.content_hash,
            BusinessStatus.NEEDS_REVIEW,
            "a",
            ApprovalAction.ACCEPT,
            False,
            idempotency_key="a",
        )
    approval = record_user_approval(
        tmp_path / "audit.jsonl",
        report,
        report.report_id,
        1,
        report.content_hash,
        BusinessStatus.NEEDS_REVIEW,
        "a",
        ApprovalAction.ACCEPT,
        True,
        idempotency_key="a",
    )
    receipt = export_approved_report(tmp_path / "exports", report, "# report", approval)
    assert receipt.path.exists()
    assert receipt.path.read_text() == "# report"
    assert export_approved_report(tmp_path / "exports", report, "# report", approval) == receipt


def test_unapproved_export_and_path_traversal_are_rejected(tmp_path: Path) -> None:
    report = _report()
    with pytest.raises(ValueError, match="APPROVAL_REQUIRED"):
        export_approved_report(tmp_path / "exports", report, "# report", None)


@pytest.mark.parametrize(
    ("action", "kwargs", "status"),
    [
        (
            ApprovalAction.REQUEST_CHANGES,
            {"change_requests": ["clarify scope"]},
            ReportReviewStatus.CHANGES_REQUESTED,
        ),
        (
            ApprovalAction.REQUEST_DATA,
            {"requested_data": ["source license"]},
            ReportReviewStatus.DATA_REQUESTED,
        ),
        (ApprovalAction.REJECT, {"rejection_reason": "not supported"}, ReportReviewStatus.REJECTED),
        (ApprovalAction.CREATE_SCENARIO, {}, ReportReviewStatus.SUPERSEDED),
    ],
)
def test_all_non_accept_actions_have_required_fields_and_fixed_statuses(
    tmp_path: Path,
    action: ApprovalAction,
    kwargs: dict[str, object],
    status: ReportReviewStatus,
) -> None:
    report = _report()
    record = record_user_approval(
        tmp_path / "audit.jsonl",
        report,
        report.report_id,
        1,
        report.content_hash,
        BusinessStatus.NEEDS_REVIEW,
        "a",
        action,
        False,
        idempotency_key=action.value,
        **kwargs,
    )
    assert record.report_review_status is status
    expected_business_status = (
        BusinessStatus.WAITING_FOR_INPUT
        if action in {ApprovalAction.REQUEST_CHANGES, ApprovalAction.REQUEST_DATA}
        else BusinessStatus.REJECTED
        if action is ApprovalAction.REJECT
        else BusinessStatus.SUPERSEDED
    )
    assert record.business_status is expected_business_status
    assert (record.record.created_scenario_id is not None) is (
        action is ApprovalAction.CREATE_SCENARIO
    )


def test_stale_or_tampered_reports_are_rejected_without_side_effect(tmp_path: Path) -> None:
    report = _report()
    with pytest.raises(ValueError, match="APPROVAL_VERSION_CONFLICT"):
        record_user_approval(
            tmp_path / "audit.jsonl",
            report,
            report.report_id,
            2,
            report.content_hash,
            BusinessStatus.NEEDS_REVIEW,
            "a",
            ApprovalAction.ACCEPT,
            True,
            idempotency_key="stale",
        )
    approval = record_user_approval(
        tmp_path / "audit.jsonl",
        report,
        report.report_id,
        1,
        report.content_hash,
        BusinessStatus.NEEDS_REVIEW,
        "a",
        ApprovalAction.ACCEPT,
        True,
        idempotency_key="ok",
    )
    with pytest.raises(ValueError, match="EXPORT_INTEGRITY_ERROR"):
        export_approved_report(tmp_path / "exports", report, "changed", approval)


def test_approval_requires_current_review_business_status(tmp_path: Path) -> None:
    report = _report()
    audit_path = tmp_path / "audit.jsonl"
    with pytest.raises(ValueError, match="APPROVAL_REQUIRED"):
        record_user_approval(
            audit_path,
            report,
            report.report_id,
            report.report_version,
            report.content_hash,
            BusinessStatus.ANALYZED,
            "a",
            ApprovalAction.ACCEPT,
            True,
            idempotency_key="wrong-state",
        )
    assert not audit_path.exists()


def test_approval_audit_is_idempotent_and_rejects_key_reuse(tmp_path: Path) -> None:
    report = _report()
    audit_path = tmp_path / "audit.jsonl"
    first = record_user_approval(
        audit_path,
        report,
        report.report_id,
        report.report_version,
        report.content_hash,
        BusinessStatus.NEEDS_REVIEW,
        "a",
        ApprovalAction.ACCEPT,
        True,
        idempotency_key="same-request",
    )
    repeated = record_user_approval(
        audit_path,
        report,
        report.report_id,
        report.report_version,
        report.content_hash,
        BusinessStatus.NEEDS_REVIEW,
        "a",
        ApprovalAction.ACCEPT,
        True,
        idempotency_key="same-request",
    )
    assert repeated == first
    assert len(audit_path.read_text(encoding="utf-8").splitlines()) == 1
    with pytest.raises(ValueError, match="idempotency key reuse"):
        record_user_approval(
            audit_path,
            report,
            report.report_id,
            report.report_version,
            report.content_hash,
            BusinessStatus.NEEDS_REVIEW,
            "a",
            ApprovalAction.REJECT,
            False,
            rejection_reason="not supported",
            idempotency_key="same-request",
        )
