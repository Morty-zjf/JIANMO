"""TC-19 guarded Markdown export."""

from __future__ import annotations

import os
import tempfile
from dataclasses import dataclass
from pathlib import Path

from cross_border_agent.schemas import (
    ApprovalAction,
    ReportHeader,
    ReportReviewStatus,
)
from cross_border_agent.storage.hashing import content_hash
from cross_border_agent.tools.approvals import ApprovalResult


@dataclass(frozen=True)
class ExportReceipt:
    path: Path
    content_hash: str


def export_approved_report(
    exports_root: Path, report: ReportHeader, markdown: str, approval: ApprovalResult | None
) -> ExportReceipt:
    """Export only the exact, explicitly accepted Markdown report version."""
    if (
        approval is None
        or approval.record.action is not ApprovalAction.ACCEPT
        or not approval.record.explicit_confirmation
        or approval.report_review_status is not ReportReviewStatus.ACCEPTED
    ):
        raise ValueError("APPROVAL_REQUIRED")
    if (
        approval.record.report_id != report.report_id
        or approval.record.report_version != report.report_version
        or approval.record.report_hash != report.content_hash
    ):
        raise ValueError("APPROVAL_VERSION_CONFLICT")
    encoded = markdown.encode("utf-8")
    if content_hash(encoded) != report.content_hash:
        raise ValueError("EXPORT_INTEGRITY_ERROR")
    exports_root.mkdir(parents=True, exist_ok=True)
    root = exports_root.resolve()
    path = root / f"{report.report_id}-v{report.report_version}.md"
    if path.exists():
        if content_hash(path.read_bytes()) != report.content_hash:
            raise ValueError("EXPORT_INTEGRITY_ERROR")
        return ExportReceipt(path=path, content_hash=report.content_hash)
    handle, temporary_name = tempfile.mkstemp(dir=root, prefix=".report-", suffix=".tmp")
    temporary_path = Path(temporary_name)
    try:
        with os.fdopen(handle, "wb") as stream:
            stream.write(encoded)
            stream.flush()
            os.fsync(stream.fileno())
        try:
            os.link(temporary_path, path)
        except FileExistsError:
            if content_hash(path.read_bytes()) != report.content_hash:
                raise ValueError("EXPORT_INTEGRITY_ERROR")
    finally:
        temporary_path.unlink(missing_ok=True)
    if content_hash(path.read_bytes()) != report.content_hash:
        raise ValueError("EXPORT_INTEGRITY_ERROR")
    return ExportReceipt(path=path, content_hash=report.content_hash)
