"""Explicit request builders used by the local UI; no business decisions live here."""

from __future__ import annotations

import csv
import io
import json
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

from cross_border_agent.graph.full_workflow import FullDecisionWorkflow, build_d1_full_workflow
from cross_border_agent.graph.nodes import M04Dependencies
from cross_border_agent.graph.workflow import M04Workflow
from cross_border_agent.schemas import (
    AnalysisRequest,
    AnalysisScope,
    ApprovalAction,
    ApprovalRecord,
    BusinessStatus,
    CandidateProduct,
    DataSource,
    ModuleCode,
    MoneyValue,
    RunMode,
    TypedValue,
    ValueOrigin,
    ValueStatus,
)
from cross_border_agent.storage import ArtifactStore
from cross_border_agent.storage.hashing import content_hash
from cross_border_agent.tools.approvals import ApprovalResult
from cross_border_agent.tools.report_export import ExportReceipt, export_approved_report

R1_FIELD_MAPPING = {"rating": "Rating", "review_text": "Comment"}


@dataclass(frozen=True)
class ApplicationPaths:
    project_root: Path
    runtime_root: Path

    @property
    def artifacts_root(self) -> Path:
        return self.runtime_root / "artifacts"

    @property
    def checkpoint_root(self) -> Path:
        return self.runtime_root / "checkpoints"

    @property
    def audit_path(self) -> Path:
        return self.runtime_root / "audit" / "approvals.jsonl"

    @property
    def exports_root(self) -> Path:
        return self.runtime_root / "exports"

    @property
    def uploads_root(self) -> Path:
        return self.runtime_root / "uploads"


def build_d1_workflow(
    paths: ApplicationPaths, actor_id: str, requested_at: datetime
) -> FullDecisionWorkflow:
    """Construct the existing D1 graph; the UI does not embed module logic."""
    return build_d1_full_workflow(
        request=build_d1_request(actor_id, requested_at),
        project_root=paths.project_root,
        artifacts_root=paths.artifacts_root,
        checkpoint_root=paths.checkpoint_root,
        audit_path=paths.audit_path,
        evaluated_at=requested_at,
    )


def save_m04_upload(paths: ApplicationPaths, filename: str, content: bytes) -> Path:
    """Persist one user-provided CSV under a generated name, never its client path."""
    if Path(filename).suffix.lower() != ".csv" or not content:
        raise ValueError("CONTRACT_VALIDATION_ERROR: a non-empty CSV is required")
    paths.uploads_root.mkdir(parents=True, exist_ok=True)
    asset_path = paths.uploads_root / f"{uuid4()}.csv"
    asset_path.write_bytes(content)
    return asset_path


def build_m04_workflow(
    paths: ApplicationPaths,
    actor_id: str,
    asset_path: Path,
    source_name: str,
    license_or_permission: str,
    requested_at: datetime,
    field_mapping: dict[str, str],
) -> M04Workflow:
    """Construct only the existing M04 Graph from an explicit user upload declaration."""
    if not actor_id.strip() or not source_name.strip() or not license_or_permission.strip():
        raise ValueError("CONTRACT_VALIDATION_ERROR")
    if not {"rating", "review_text"} <= set(field_mapping):
        raise ValueError("FIELD_MAPPING_REQUIRED: rating and review text are required")
    source_id = uuid4()
    request = AnalysisRequest(
        task_id=uuid4(),
        scenario_id=uuid4(),
        request_version=1,
        run_mode=RunMode.MODULE_ANALYSIS,
        objective="review dataset analysis",
        scope=AnalysisScope("review dataset scope only; no market extrapolation"),
        requested_by=actor_id.strip(),
        requested_at=requested_at,
        selected_module=ModuleCode.M04,
    )
    return M04Workflow(
        M04Dependencies(
            request=request,
            source=DataSource(
                source_id,
                source_name.strip(),
                "user_upload",
                False,
                False,
                license_or_permission.strip(),
                requested_at,
                "user_upload_v1",
            ),
            asset_path=asset_path,
            field_mapping=field_mapping,
            schema_version="ui_m04_upload_v1",
            readiness_config_path=(
                paths.project_root / "configs" / "readiness" / "module_rules.yaml"
            ),
            model_config_path=paths.project_root / "configs" / "models.yaml",
            gate_config_path=paths.project_root / "configs" / "gates" / "module_m04_poc.yaml",
            store=ArtifactStore(paths.artifacts_root),
            audit_path=paths.audit_path,
            exports_root=paths.exports_root,
            evaluated_at=requested_at,
        ),
        paths.checkpoint_root,
    )


def build_r1_m04_workflow(
    paths: ApplicationPaths, actor_id: str, requested_at: datetime
) -> M04Workflow:
    """Build M04 from the registered local R1 snapshot and its approved POC metadata."""
    metadata_path = paths.project_root / "data" / "r1_asset_metadata.json"
    asset_path = paths.project_root / "data" / "raw" / "shopee_comment_datasets_annotated.csv"
    try:
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        asset_metadata = metadata["asset"]
        license_metadata = metadata["license"]
    except (KeyError, OSError, json.JSONDecodeError) as error:
        raise ValueError("R1_DATASET_METADATA_ERROR") from error
    if not asset_path.is_file():
        raise ValueError("R1_DATASET_NOT_AVAILABLE")
    return build_m04_workflow(
        paths,
        actor_id,
        asset_path,
        str(asset_metadata["source"]),
        str(license_metadata["permission_status"]),
        requested_at,
        R1_FIELD_MAPPING,
    )


def csv_headers(asset_path: Path) -> list[str]:
    """Read UTF-8 CSV headers only; semantic mapping always remains explicit."""
    try:
        with asset_path.open(encoding="utf-8-sig", newline="") as stream:
            headers = next(csv.reader(stream), [])
    except (OSError, UnicodeDecodeError, csv.Error) as error:
        raise ValueError("CSV_HEADER_READ_ERROR") from error
    return _validate_csv_headers(headers)


def csv_headers_from_content(content: bytes) -> list[str]:
    try:
        headers = next(csv.reader(io.StringIO(content.decode("utf-8-sig"))), [])
    except (UnicodeDecodeError, csv.Error) as error:
        raise ValueError("CSV_HEADER_READ_ERROR") from error
    return _validate_csv_headers(headers)


def _validate_csv_headers(headers: list[str]) -> list[str]:
    normalized = [header.strip() for header in headers]
    if not normalized or not all(normalized) or len(set(normalized)) != len(normalized):
        raise ValueError("CSV_HEADER_READ_ERROR")
    return normalized


def build_approval_command(
    state: dict[str, object],
    actor_id: str,
    action: ApprovalAction,
    confirmed: bool,
    detail: str | None = None,
) -> dict[str, object]:
    """Build an explicit N12W resume command from the current immutable report header."""
    report = state.get("report_header")
    if not isinstance(report, dict) or not actor_id.strip():
        raise ValueError("CONTRACT_VALIDATION_ERROR")
    command: dict[str, object] = {
        "report_id": str(report["report_id"]),
        "report_version": int(report["report_version"]),
        "report_hash": str(report["content_hash"]),
        "actor_id": actor_id.strip(),
        "action": action.value,
        "explicit_confirmation": confirmed,
        "idempotency_key": str(uuid4()),
    }
    if detail:
        if action is ApprovalAction.REJECT:
            command["rejection_reason"] = detail
        elif action is ApprovalAction.REQUEST_CHANGES:
            command["change_requests"] = [detail]
        elif action is ApprovalAction.REQUEST_DATA:
            command["requested_data"] = [detail]
        else:
            command["comment"] = detail
    return command


def export_current_report(paths: ApplicationPaths, state: dict[str, object]) -> ExportReceipt:
    """Invoke TC-19 only for the exact approved report version in workflow state."""
    if state.get("business_status") != BusinessStatus.ACCEPTED.value:
        raise ValueError("APPROVAL_REQUIRED")
    header_payload, approval_payload = state.get("report_header"), state.get("approval_record")
    if not isinstance(header_payload, dict) or not isinstance(approval_payload, dict):
        raise ValueError("APPROVAL_REQUIRED")
    from cross_border_agent.schemas import ReportHeader, ReportReviewStatus

    header = ReportHeader.from_dict(header_payload)
    record = ApprovalRecord.from_dict(approval_payload)
    markdown = read_current_report(paths, state)
    if content_hash(markdown.encode("utf-8")) != header.content_hash:
        raise ValueError("EXPORT_INTEGRITY_ERROR")
    return export_approved_report(
        paths.exports_root,
        header,
        markdown,
        ApprovalResult(record, ReportReviewStatus.ACCEPTED, BusinessStatus.ACCEPTED),
    )


def read_current_report(paths: ApplicationPaths, state: dict[str, object]) -> str:
    """Read the immutable report only after validating its content hash."""
    header_payload = state.get("report_header")
    if not isinstance(header_payload, dict):
        raise ValueError("RESULT_INTEGRITY_ERROR")
    from cross_border_agent.schemas import ReportHeader

    header = ReportHeader.from_dict(header_payload)
    markdown = (
        ArtifactStore(paths.artifacts_root).resolve(header.content_ref).read_text(encoding="utf-8")
    )
    if content_hash(markdown.encode("utf-8")) != header.content_hash:
        raise ValueError("EXPORT_INTEGRITY_ERROR")
    return markdown


def build_d1_request(actor_id: str, requested_at: datetime) -> AnalysisRequest:
    """Build the displayed D1 fixture request without claiming real business inputs."""
    if not actor_id.strip():
        raise ValueError("CONTRACT_VALIDATION_ERROR: actor_id is required")
    source_id = uuid4()

    def decimal_value(value: str) -> TypedValue[Decimal]:
        return TypedValue(Decimal(value), ValueStatus.KNOWN, ValueOrigin.STANDARD_DEMO, source_id)

    def boolean_value(value: bool) -> TypedValue[bool]:
        return TypedValue(value, ValueStatus.KNOWN, ValueOrigin.STANDARD_DEMO, source_id)

    return AnalysisRequest(
        task_id=uuid4(),
        scenario_id=uuid4(),
        request_version=1,
        run_mode=RunMode.FULL_DECISION,
        objective="controlled D1 technical demonstration",
        scope=AnalysisScope(
            claim_scope="controlled technical demo only",
            target_market="PH",
            category="small kitchen appliance",
        ),
        requested_by=actor_id.strip(),
        requested_at=requested_at,
        candidate_product=CandidateProduct(
            candidate_id=uuid4(),
            name="D1 portable blender",
            purchase_cost=MoneyValue(
                Decimal("12.50"),
                "USD",
                ValueStatus.KNOWN,
                ValueOrigin.STANDARD_DEMO,
                source_id,
            ),
            weight_kg=decimal_value("0.7"),
            length_cm=decimal_value("22"),
            width_cm=decimal_value("10"),
            height_cm=decimal_value("10"),
            has_battery=boolean_value(True),
            contains_liquid=boolean_value(False),
            is_magnetic=boolean_value(False),
            is_fragile=boolean_value(False),
            source_ref=source_id,
        ),
    )
