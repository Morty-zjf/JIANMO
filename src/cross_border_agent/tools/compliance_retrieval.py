"""TC-11 local policy-corpus boundary with explicit insufficient-evidence behavior."""

from __future__ import annotations

import hashlib
import json
from datetime import date, datetime
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from cross_border_agent.schemas import (
    ComplianceInput,
    ComplianceResult,
    DataBasis,
    DataReadinessResult,
    Evidence,
    EvidenceStatus,
    Issue,
    IssueSeverity,
    ModuleCode,
    ModuleResultHeader,
    PolicyDocument,
    ReadinessStatus,
    RiskLevel,
)


def load_demo_policy_documents(path: Path, source_ref) -> list[PolicyDocument]:
    """Load only a committed, explicitly non-real-time demo corpus."""
    payload = json.loads(path.read_text(encoding="utf-8"))
    if (
        payload.get("basis") != "standard_demo"
        or payload.get("demo_only") is not True
        or payload.get("business_validity") != "function_only"
        or payload.get("real_time") is not False
    ):
        raise ValueError("CONTRACT_VALIDATION_ERROR: policy corpus must be a controlled demo")
    return [
        PolicyDocument(
            item["document_id"],
            item["market"],
            item["document_type"],
            item["title"],
            "controlled_technical_demo",
            date.fromisoformat(item["effective_date"]),
            datetime(2026, 8, 4),
            item["content_ref"],
            item["content_hash"],
            "demo_only",
            source_ref,
            expiry_date=(
                date.fromisoformat(item["expiry_date"])
                if item.get("expiry_date") is not None
                else None
            ),
            applicable_categories=item.get("applicable_categories", []),
        )
        for item in payload["documents"]
    ]


def retrieve_compliance_evidence(
    compliance_input: ComplianceInput,
    readiness: DataReadinessResult,
    documents: list[PolicyDocument],
    data_basis: DataBasis,
    calculated_at: datetime,
) -> tuple[ComplianceResult, list[Evidence], list[Issue]]:
    if readiness.module is not ModuleCode.M05 or readiness.status not in {
        ReadinessStatus.READY,
        ReadinessStatus.DEGRADED,
    }:
        raise ValueError("CONTRACT_VALIDATION_ERROR: M05 readiness is required")
    if readiness.readiness_id != compliance_input.header.readiness_id:
        raise ValueError("VERSION_MISMATCH: readiness does not match compliance input")
    applicable = [
        document
        for document in documents
        if document.market == compliance_input.target_market
        and document.effective_date <= compliance_input.as_of_date
        and (document.expiry_date is None or document.expiry_date >= compliance_input.as_of_date)
        and (
            not document.applicable_categories
            or compliance_input.category in document.applicable_categories
        )
    ]
    applicable = [
        document
        for document in applicable
        if _matches_query(document, compliance_input.query_terms)
    ]
    if applicable:
        evidence = [
            _to_evidence(document, compliance_input, calculated_at) for document in applicable
        ]
        prohibited = [
            document.title
            for document in applicable
            if document.document_type == "prohibited_product"
        ]
        restricted = [
            document.title
            for document in applicable
            if document.document_type == "restricted_product"
        ]
        conflicts = prohibited and any(
            document.document_type not in {"prohibited_product", "restricted_product"}
            for document in applicable
        )
        risk_level = (
            RiskLevel.UNKNOWN
            if conflicts
            else RiskLevel.PROHIBITED
            if prohibited
            else RiskLevel.HIGH
            if restricted
            else RiskLevel.UNKNOWN
        )
        issues = []
        if conflicts or risk_level is RiskLevel.UNKNOWN:
            issues.append(
                Issue(
                    issue_id=uuid5(
                        NAMESPACE_URL, f"m05:manual-review:{compliance_input.policy_dataset_ref}"
                    ),
                    code="NEEDS_MANUAL_REVIEW",
                    severity=IssueSeverity.WARNING,
                    message="Applicable policy evidence requires manual interpretation.",
                    created_at=calculated_at,
                    module=ModuleCode.M05,
                    remediation=("Review cited policy documents; no legal conclusion is provided."),
                )
            )
        result_hash = hashlib.sha256(
            ":".join(sorted(document.content_hash for document in applicable)).encode()
        ).hexdigest()
        header = ModuleResultHeader(
            result_id=uuid5(NAMESPACE_URL, f"m05:{compliance_input.header.task_id}:{result_hash}"),
            task_id=compliance_input.header.task_id,
            scenario_id=compliance_input.header.scenario_id,
            request_version=compliance_input.header.request_version,
            module=ModuleCode.M05,
            run_mode=compliance_input.header.run_mode,
            readiness_status=readiness.status,
            data_basis=data_basis,
            evidence_status=EvidenceStatus.LIMITED,
            calculated_at=calculated_at,
            result_hash=result_hash,
            prohibited_claims=["legal_or_customs_conclusion", "low_compliance_risk_claim"],
        )
        return (
            ComplianceResult(
                header,
                risk_level,
                prohibited,
                restricted,
                [],
                [],
                [item.evidence_id for item in evidence],
                bool(issues),
                min(document.effective_date for document in applicable),
                max(document.retrieved_at for document in applicable),
            ),
            evidence,
            issues,
        )
    issue = Issue(
        issue_id=uuid5(NAMESPACE_URL, f"m05:no-evidence:{compliance_input.policy_dataset_ref}"),
        code="INSUFFICIENT_EVIDENCE",
        severity=IssueSeverity.BLOCKING,
        message="No applicable registered policy document is available.",
        created_at=calculated_at,
        module=ModuleCode.M05,
        remediation="Provide an approved policy corpus and G1 annotations.",
    )
    result_hash = hashlib.sha256(
        f"{compliance_input.policy_dataset_ref}:unknown".encode()
    ).hexdigest()
    header = ModuleResultHeader(
        result_id=uuid5(NAMESPACE_URL, f"m05:{compliance_input.header.task_id}:{result_hash}"),
        task_id=compliance_input.header.task_id,
        scenario_id=compliance_input.header.scenario_id,
        request_version=compliance_input.header.request_version,
        module=ModuleCode.M05,
        run_mode=compliance_input.header.run_mode,
        readiness_status=readiness.status,
        data_basis=data_basis,
        evidence_status=EvidenceStatus.INSUFFICIENT_EVIDENCE,
        calculated_at=calculated_at,
        result_hash=result_hash,
        prohibited_claims=["legal_or_customs_conclusion", "low_compliance_risk_claim"],
    )
    return (
        ComplianceResult(header, RiskLevel.UNKNOWN, [], [], [], [], [], True, None, None),
        [],
        [issue],
    )


def _matches_query(document: PolicyDocument, query_terms: list[str]) -> bool:
    """Use only explicit deterministic terms; an empty query preserves scope filtering."""
    if not query_terms:
        return True
    corpus = " ".join((document.title, document.content_ref)).casefold()
    return all(term.casefold() in corpus for term in query_terms)


def _to_evidence(
    document: PolicyDocument, compliance_input: ComplianceInput, calculated_at: datetime
) -> Evidence:
    return Evidence(
        evidence_id=uuid5(
            NAMESPACE_URL, f"m05:evidence:{document.document_id}:{document.content_hash}"
        ),
        task_id=compliance_input.header.task_id,
        scenario_id=compliance_input.header.scenario_id,
        evidence_type="policy_document",
        source_ref=document.source_ref,
        locator=document.content_ref,
        summary=document.title,
        content_hash=document.content_hash,
        module=ModuleCode.M05,
        authority_level=document.authority_level,
        effective_at=document.effective_date,
        retrieved_at=document.retrieved_at,
        supports_claim_ids=[],
    )
