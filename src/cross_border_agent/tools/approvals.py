"""TC-18 local immutable approval audit."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID, uuid4

from cross_border_agent.schemas import (
    ApprovalAction,
    ApprovalRecord,
    BusinessStatus,
    ReportHeader,
    ReportReviewStatus,
)

_RESULTING_STATUS = {
    ApprovalAction.ACCEPT: ReportReviewStatus.ACCEPTED,
    ApprovalAction.REQUEST_CHANGES: ReportReviewStatus.CHANGES_REQUESTED,
    ApprovalAction.REQUEST_DATA: ReportReviewStatus.DATA_REQUESTED,
    ApprovalAction.REJECT: ReportReviewStatus.REJECTED,
    ApprovalAction.CREATE_SCENARIO: ReportReviewStatus.SUPERSEDED,
}
_BUSINESS_STATUS = {
    ApprovalAction.ACCEPT: BusinessStatus.ACCEPTED,
    ApprovalAction.REQUEST_CHANGES: BusinessStatus.WAITING_FOR_INPUT,
    ApprovalAction.REQUEST_DATA: BusinessStatus.WAITING_FOR_INPUT,
    ApprovalAction.REJECT: BusinessStatus.REJECTED,
    ApprovalAction.CREATE_SCENARIO: BusinessStatus.SUPERSEDED,
}


@dataclass(frozen=True)
class ApprovalResult:
    """TC-18 result containing the immutable audit record and updated statuses."""

    record: ApprovalRecord
    report_review_status: ReportReviewStatus
    business_status: BusinessStatus


def record_user_approval(
    audit_path: Path,
    report: ReportHeader,
    submitted_report_id: UUID,
    submitted_report_version: int,
    submitted_report_hash: str,
    current_business_status: BusinessStatus,
    actor_id: str,
    action: ApprovalAction,
    explicit_confirmation: bool,
    *,
    comment: str | None = None,
    change_requests: list[str] | None = None,
    requested_data: list[str] | None = None,
    rejection_reason: str | None = None,
    idempotency_key: str,
) -> ApprovalResult:
    """Append one validated user decision without mutating the report."""
    if not actor_id or not idempotency_key:
        raise ValueError("CONTRACT_VALIDATION_ERROR")
    if report.review_status is not ReportReviewStatus.NEEDS_REVIEW:
        raise ValueError("APPROVAL_REQUIRED")
    if current_business_status is not BusinessStatus.NEEDS_REVIEW:
        raise ValueError("APPROVAL_REQUIRED")
    if (submitted_report_id, submitted_report_version, submitted_report_hash) != (
        report.report_id,
        report.report_version,
        report.content_hash,
    ):
        raise ValueError("APPROVAL_VERSION_CONFLICT")
    if action is ApprovalAction.ACCEPT and not explicit_confirmation:
        raise ValueError("CONTRACT_VALIDATION_ERROR: accept requires confirmation")
    if action is ApprovalAction.REJECT and not rejection_reason:
        raise ValueError("CONTRACT_VALIDATION_ERROR: reject requires a reason")
    if action is ApprovalAction.REQUEST_CHANGES and not change_requests:
        raise ValueError("CONTRACT_VALIDATION_ERROR: request_changes requires items")
    if action is ApprovalAction.REQUEST_DATA and not requested_data:
        raise ValueError("CONTRACT_VALIDATION_ERROR: request_data requires items")
    if action is ApprovalAction.CREATE_SCENARIO:
        created_scenario_id = uuid4()
    else:
        created_scenario_id = None
    record = ApprovalRecord(
        approval_id=uuid4(),
        report_id=report.report_id,
        report_version=report.report_version,
        report_hash=report.content_hash,
        actor_id=actor_id,
        action=action,
        explicit_confirmation=explicit_confirmation,
        comment=comment,
        change_requests=change_requests or [],
        requested_data=requested_data or [],
        rejection_reason=rejection_reason,
        resulting_status=_RESULTING_STATUS[action],
        created_scenario_id=created_scenario_id,
        idempotency_key=idempotency_key,
        decided_at=datetime.now(timezone.utc),
    )
    audit_path.parent.mkdir(parents=True, exist_ok=True)
    if audit_path.exists():
        for line in audit_path.read_text(encoding="utf-8").splitlines():
            stored = ApprovalRecord.from_dict(json.loads(line))
            if stored.idempotency_key == idempotency_key:
                if (
                    stored.report_id,
                    stored.report_version,
                    stored.report_hash,
                    stored.actor_id,
                    stored.action,
                ) != (
                    record.report_id,
                    record.report_version,
                    record.report_hash,
                    record.actor_id,
                    record.action,
                ):
                    raise ValueError("CONTRACT_VALIDATION_ERROR: idempotency key reuse")
                return ApprovalResult(
                    record=stored,
                    report_review_status=stored.resulting_status,
                    business_status=_BUSINESS_STATUS[stored.action],
                )
    with audit_path.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(record.to_dict(), sort_keys=True, separators=(",", ":")) + "\n")
    return ApprovalResult(
        record=record,
        report_review_status=record.resulting_status,
        business_status=_BUSINESS_STATUS[action],
    )
