"""TC-11 local policy-corpus boundary with explicit insufficient-evidence behavior."""

from __future__ import annotations

import hashlib
from datetime import datetime
from uuid import NAMESPACE_URL, uuid5

from cross_border_agent.schemas import (
    ComplianceInput, ComplianceResult, DataBasis, DataReadinessResult, Evidence,
    EvidenceStatus, Issue, IssueSeverity, ModuleCode, ModuleResultHeader, PolicyDocument,
    ReadinessStatus, RiskLevel,
)


def retrieve_compliance_evidence(
    compliance_input: ComplianceInput,
    readiness: DataReadinessResult,
    documents: list[PolicyDocument],
    data_basis: DataBasis,
    calculated_at: datetime,
) -> tuple[ComplianceResult, list[Evidence], list[Issue]]:
    if readiness.module is not ModuleCode.M05 or readiness.status not in {ReadinessStatus.READY, ReadinessStatus.DEGRADED}:
        raise ValueError("CONTRACT_VALIDATION_ERROR: M05 readiness is required")
    if readiness.readiness_id != compliance_input.header.readiness_id:
        raise ValueError("VERSION_MISMATCH: readiness does not match compliance input")
    applicable = [
        document for document in documents
        if document.market == compliance_input.target_market
        and document.effective_date <= compliance_input.as_of_date
        and (document.expiry_date is None or document.expiry_date >= compliance_input.as_of_date)
        and (not document.applicable_categories or compliance_input.category in document.applicable_categories)
    ]
    if applicable:
        raise ValueError("INSUFFICIENT_EVIDENCE: policy corpus evaluation is pending approved G1")
    issue = Issue(
        issue_id=uuid5(NAMESPACE_URL, f"m05:no-evidence:{compliance_input.policy_dataset_ref}"),
        code="INSUFFICIENT_EVIDENCE", severity=IssueSeverity.BLOCKING,
        message="No applicable registered policy document is available.", created_at=calculated_at,
        module=ModuleCode.M05, remediation="Provide an approved policy corpus and G1 annotations.",
    )
    result_hash = hashlib.sha256(f"{compliance_input.policy_dataset_ref}:unknown".encode()).hexdigest()
    header = ModuleResultHeader(
        result_id=uuid5(NAMESPACE_URL, f"m05:{compliance_input.header.task_id}:{result_hash}"),
        task_id=compliance_input.header.task_id, scenario_id=compliance_input.header.scenario_id,
        request_version=compliance_input.header.request_version, module=ModuleCode.M05,
        run_mode=compliance_input.header.run_mode, readiness_status=readiness.status,
        data_basis=data_basis, evidence_status=EvidenceStatus.INSUFFICIENT_EVIDENCE,
        calculated_at=calculated_at, result_hash=result_hash,
        prohibited_claims=["legal_or_customs_conclusion", "low_compliance_risk_claim"],
    )
    return ComplianceResult(header, RiskLevel.UNKNOWN, [], [], [], [], [], True, None, None), [], [issue]
