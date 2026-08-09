import json
from datetime import date, datetime, timezone
from pathlib import Path
from uuid import uuid4

from cross_border_agent.schemas import (
    AnalysisScope,
    ComplianceInput,
    DataBasis,
    DataReadinessResult,
    ModuleCode,
    ModuleInputHeader,
    PolicyDocument,
    ReadinessStatus,
    RiskLevel,
    RunMode,
    ValueStatus,
)
from cross_border_agent.tools.compliance_retrieval import (
    load_demo_policy_documents,
    retrieve_compliance_evidence,
)

NOW = datetime(2026, 8, 4, tzinfo=timezone.utc)
FIXTURE = Path(__file__).parents[2] / "fixtures" / "compliance" / "policy_demo_v1.json"
G1 = Path(__file__).parents[2] / "fixtures" / "compliance" / "policy_g1_v1.json"


def test_missing_policy_corpus_returns_unknown_without_evidence_or_llm() -> None:
    dataset_id = uuid4()
    header = ModuleInputHeader(
        task_id=uuid4(),
        scenario_id=uuid4(),
        request_version=1,
        run_mode=RunMode.MODULE_ANALYSIS,
        module=ModuleCode.M05,
        scope=AnalysisScope(
            claim_scope="policy corpus unavailable", target_market="PH", category="demo"
        ),
        readiness_id=uuid4(),
        config_version="m05_policy_boundary_v1",
        as_of=NOW,
    )
    readiness = DataReadinessResult(
        readiness_id=header.readiness_id,
        task_id=header.task_id,
        scenario_id=header.scenario_id,
        module=ModuleCode.M05,
        status=ReadinessStatus.DEGRADED,
        validation_config_version="m05_policy_boundary_v1",
        evaluated_at=NOW,
        clean_data_refs=[dataset_id],
        available_metrics=["policy_scope"],
        disabled_metrics=["policy_evidence"],
        warning_ids=[uuid4()],
    )
    result, evidence, issues = retrieve_compliance_evidence(
        ComplianceInput(
            header,
            dataset_id,
            "PH",
            "demo",
            {"has_battery": ValueStatus.UNKNOWN},
            [],
            date(2026, 8, 4),
        ),
        readiness,
        [],
        DataBasis.STANDARD_DEMO,
        NOW,
    )

    assert result.risk_level is RiskLevel.UNKNOWN
    assert result.needs_manual_review is True
    assert result.citation_ids == []
    assert result.llm_calls == 0
    assert evidence == []
    assert issues[0].code == "INSUFFICIENT_EVIDENCE"


def test_applicable_prohibition_returns_citable_evidence() -> None:
    dataset_id = uuid4()
    header = ModuleInputHeader(
        uuid4(),
        uuid4(),
        1,
        RunMode.MODULE_ANALYSIS,
        ModuleCode.M05,
        AnalysisScope(claim_scope="PH demo", target_market="PH", category="demo"),
        uuid4(),
        "v1",
        NOW,
    )
    readiness = DataReadinessResult(
        header.readiness_id,
        header.task_id,
        header.scenario_id,
        ModuleCode.M05,
        ReadinessStatus.READY,
        "v1",
        NOW,
        clean_data_refs=[dataset_id],
        available_metrics=["policy_scope"],
    )
    document = load_demo_policy_documents(FIXTURE, uuid4())[0]
    result, evidence, issues = retrieve_compliance_evidence(
        ComplianceInput(header, dataset_id, "PH", "demo", {}, ["battery"], date(2026, 8, 4)),
        readiness,
        [document],
        DataBasis.STANDARD_DEMO,
        NOW,
    )
    assert result.risk_level is RiskLevel.PROHIBITED
    assert result.citation_ids == [evidence[0].evidence_id]
    assert evidence[0].content_hash == "demo-ph-battery-v1"
    assert evidence[0].authority_level == "demo_only"
    assert issues == []


def test_wrong_market_expired_and_category_mismatch_are_refused() -> None:
    dataset_id = uuid4()
    header = ModuleInputHeader(
        uuid4(),
        uuid4(),
        1,
        RunMode.MODULE_ANALYSIS,
        ModuleCode.M05,
        AnalysisScope(claim_scope="PH demo"),
        uuid4(),
        "v1",
        NOW,
    )
    readiness = DataReadinessResult(
        header.readiness_id,
        header.task_id,
        header.scenario_id,
        ModuleCode.M05,
        ReadinessStatus.DEGRADED,
        "v1",
        NOW,
        clean_data_refs=[dataset_id],
        available_metrics=["policy_scope"],
        disabled_metrics=["policy_evidence"],
        warning_ids=[uuid4()],
    )
    document = PolicyDocument(
        "old",
        "US",
        "prohibited_product",
        "battery",
        "official",
        date(2020, 1, 1),
        NOW,
        "demo/policies/old.md",
        "old-hash",
        "official",
        uuid4(),
        date(2021, 1, 1),
        ["other"],
    )
    result, evidence, issues = retrieve_compliance_evidence(
        ComplianceInput(header, dataset_id, "PH", "demo", {}, ["battery"], date(2026, 8, 4)),
        readiness,
        [document],
        DataBasis.STANDARD_DEMO,
        NOW,
    )
    assert result.risk_level is RiskLevel.UNKNOWN
    assert evidence == []
    assert issues[0].code == "INSUFFICIENT_EVIDENCE"


def test_category_mismatch_in_g1_is_refused() -> None:
    header = ModuleInputHeader(
        uuid4(),
        uuid4(),
        1,
        RunMode.MODULE_ANALYSIS,
        ModuleCode.M05,
        AnalysisScope(claim_scope="PH demo"),
        uuid4(),
        "v1",
        NOW,
    )
    readiness = DataReadinessResult(
        header.readiness_id,
        header.task_id,
        header.scenario_id,
        ModuleCode.M05,
        ReadinessStatus.READY,
        "v1",
        NOW,
        clean_data_refs=[uuid4()],
        available_metrics=["policy_scope"],
    )

    result, evidence, issues = retrieve_compliance_evidence(
        ComplianceInput(
            header,
            uuid4(),
            "PH",
            "demo",
            {},
            ["category", "mismatch"],
            date(2026, 8, 4),
        ),
        readiness,
        load_demo_policy_documents(FIXTURE, uuid4()),
        DataBasis.STANDARD_DEMO,
        NOW,
    )

    assert result.risk_level is RiskLevel.UNKNOWN
    assert evidence == []
    assert issues[0].code == "INSUFFICIENT_EVIDENCE"


def test_conflicting_g1_sources_require_manual_review() -> None:
    header = ModuleInputHeader(
        uuid4(),
        uuid4(),
        1,
        RunMode.MODULE_ANALYSIS,
        ModuleCode.M05,
        AnalysisScope(claim_scope="PH demo"),
        uuid4(),
        "v1",
        NOW,
    )
    readiness = DataReadinessResult(
        header.readiness_id,
        header.task_id,
        header.scenario_id,
        ModuleCode.M05,
        ReadinessStatus.READY,
        "v1",
        NOW,
        clean_data_refs=[uuid4()],
        available_metrics=["policy_scope"],
    )

    result, evidence, issues = retrieve_compliance_evidence(
        ComplianceInput(
            header,
            uuid4(),
            "PH",
            "demo",
            {},
            ["conflict", "signal"],
            date(2026, 8, 4),
        ),
        readiness,
        load_demo_policy_documents(FIXTURE, uuid4()),
        DataBasis.STANDARD_DEMO,
        NOW,
    )

    assert result.risk_level is RiskLevel.UNKNOWN
    assert result.needs_manual_review is True
    assert {item.content_hash for item in evidence} == {
        "demo-ph-conflict-prohibition-v1",
        "demo-ph-conflict-guidance-v1",
    }
    assert issues[0].code == "NEEDS_MANUAL_REVIEW"


def test_expired_g1_source_is_refused() -> None:
    header = ModuleInputHeader(
        uuid4(),
        uuid4(),
        1,
        RunMode.MODULE_ANALYSIS,
        ModuleCode.M05,
        AnalysisScope(claim_scope="PH demo"),
        uuid4(),
        "v1",
        NOW,
    )
    readiness = DataReadinessResult(
        header.readiness_id,
        header.task_id,
        header.scenario_id,
        ModuleCode.M05,
        ReadinessStatus.READY,
        "v1",
        NOW,
        clean_data_refs=[uuid4()],
        available_metrics=["policy_scope"],
    )

    result, evidence, issues = retrieve_compliance_evidence(
        ComplianceInput(
            header,
            uuid4(),
            "PH",
            "demo",
            {},
            ["expired", "legacy"],
            date(2026, 8, 4),
        ),
        readiness,
        load_demo_policy_documents(FIXTURE, uuid4()),
        DataBasis.STANDARD_DEMO,
        NOW,
    )

    assert result.risk_level is RiskLevel.UNKNOWN
    assert evidence == []
    assert issues[0].code == "INSUFFICIENT_EVIDENCE"


def test_g1_fixture_declares_only_function_level_demo_cases() -> None:
    golden = json.loads(G1.read_text(encoding="utf-8"))
    assert golden["basis"] == "standard_demo"
    assert golden["business_validity"] == "function_only"
    cases = {case["name"]: case for case in golden["cases"]}
    assert set(cases) == {
        "correct_hit",
        "wrong_market",
        "expired_source",
        "category_mismatch",
        "conflicting_sources",
        "no_data",
    }
    assert cases["correct_hit"]["expected_document_ids"] == ["demo-ph-battery"]
    assert cases["expired_source"]["expected_document_ids"] == []
    assert cases["category_mismatch"]["expected_document_ids"] == []
    assert cases["conflicting_sources"]["expected_document_ids"] == [
        "demo-ph-conflict-prohibition",
        "demo-ph-conflict-guidance",
    ]
