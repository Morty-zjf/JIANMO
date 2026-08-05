"""Validated, serializable domain contracts defined in ``docs/DataSchema.md``."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field, fields
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from types import UnionType
from typing import Any, Generic, TypeVar, Union, get_args, get_origin, get_type_hints
from uuid import UUID


class RunMode(StrEnum):
    MODULE_ANALYSIS = "module_analysis"
    FULL_DECISION = "full_decision"


class ModuleCode(StrEnum):
    M03 = "M03"
    M04 = "M04"
    M05 = "M05"
    M06 = "M06"
    M07 = "M07"
    M08 = "M08"


class DataAvailability(StrEnum):
    AVAILABLE = "available"
    PARTIALLY_AVAILABLE = "partially_available"
    PLANNED = "planned"
    UNAVAILABLE = "unavailable"
    REQUIRES_AUTHORIZATION = "requires_authorization"
    REQUIRES_MANUAL_INPUT = "requires_manual_input"


class ReadinessStatus(StrEnum):
    READY = "ready"
    DEGRADED = "degraded"
    BLOCKED = "blocked"


class EvidenceStatus(StrEnum):
    SUFFICIENT = "sufficient"
    LIMITED = "limited"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"


class GateScope(StrEnum):
    MODULE_SCOPE = "module_scope"
    FULL_DECISION_SCOPE = "full_decision_scope"


class RecommendationStatus(StrEnum):
    ENTER = "enter"
    PILOT = "pilot"
    HOLD = "hold"
    REJECT = "reject"
    INSUFFICIENT_DATA = "insufficient_data"


class ScoreDimension(StrEnum):
    DEMAND = "demand"
    COMPETITION = "competition"
    DIFFERENTIATION = "differentiation"
    PROFITABILITY = "profitability"
    LOGISTICS = "logistics"
    COMPLIANCE = "compliance"
    INVENTORY = "inventory"


class ValueStatus(StrEnum):
    KNOWN = "known"
    UNKNOWN = "unknown"
    NOT_AVAILABLE = "not_available"
    NOT_APPLICABLE = "not_applicable"


class ValueOrigin(StrEnum):
    OBSERVED = "observed"
    USER_DECLARED = "user_declared"
    CALCULATED = "calculated"
    ESTIMATED = "estimated"
    STANDARD_DEMO = "standard_demo"


class DataBasis(StrEnum):
    REAL_OBSERVATION = "real_observation"
    MANUAL_SCENARIO = "manual_scenario"
    STANDARD_DEMO = "standard_demo"


class ReportType(StrEnum):
    MODULE_REPORT = "module_report"
    DECISION_REPORT = "decision_report"
    GAP_REPORT = "gap_report"


class ReportReviewStatus(StrEnum):
    NEEDS_REVIEW = "needs_review"
    ACCEPTED = "accepted"
    CHANGES_REQUESTED = "changes_requested"
    DATA_REQUESTED = "data_requested"
    REJECTED = "rejected"
    SUPERSEDED = "superseded"


class BusinessStatus(StrEnum):
    DRAFT = "draft"
    WAITING_FOR_INPUT = "waiting_for_input"
    ANALYZABLE = "analyzable"
    ANALYZED = "analyzed"
    NEEDS_REVIEW = "needs_review"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    SUPERSEDED = "superseded"


class ApprovalAction(StrEnum):
    ACCEPT = "accept"
    REQUEST_CHANGES = "request_changes"
    REQUEST_DATA = "request_data"
    REJECT = "reject"
    CREATE_SCENARIO = "create_scenario"


class IssueSeverity(StrEnum):
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    BLOCKING = "blocking"


class RiskLevel(StrEnum):
    UNKNOWN = "unknown"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    PROHIBITED = "prohibited"


class ExecutionStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    SKIPPED = "skipped"


class MLPurpose(StrEnum):
    EMBEDDING = "embedding"
    CLUSTERING = "clustering"
    CLASSIFICATION = "classification"
    LANGUAGE_DETECTION = "language_detection"
    ANOMALY_DETECTION = "anomaly_detection"


def _serialize(value: Any) -> Any:
    if isinstance(value, SchemaModel):
        return value.to_dict()
    if isinstance(value, (UUID, Decimal, datetime, date, StrEnum)):
        return str(value)
    if isinstance(value, list):
        return [_serialize(item) for item in value]
    if isinstance(value, dict):
        return {str(_serialize(key)): _serialize(item) for key, item in value.items()}
    return value


def _parse(value: Any, annotation: Any) -> Any:
    if value is None:
        return None
    origin, args = get_origin(annotation), get_args(annotation)
    if origin in (Union, UnionType):
        return next((_parse(value, arg) for arg in args if arg is not type(None)), value)
    if origin is list:
        return [_parse(item, args[0]) for item in value]
    if origin is dict:
        return {_parse(key, args[0]): _parse(item, args[1]) for key, item in value.items()}
    if origin is TypedValue:
        parsed = dict(value)
        if parsed["value"] is not None:
            parsed["value"] = _parse(parsed["value"], args[0])
        return TypedValue.from_dict(parsed)
    if origin is not None:
        return value
    if annotation is Decimal:
        return Decimal(value)
    if annotation is UUID:
        return UUID(value)
    if annotation is datetime:
        return datetime.fromisoformat(value)
    if annotation is date:
        return date.fromisoformat(value)
    if isinstance(annotation, type) and issubclass(annotation, StrEnum):
        return annotation(value)
    if isinstance(annotation, type) and issubclass(annotation, SchemaModel):
        return annotation.from_dict(value)
    return value


@dataclass
class SchemaModel:
    """Small standard-library model base with explicit validation hooks."""

    def to_dict(self) -> dict[str, Any]:
        return _serialize(asdict(self))

    @classmethod
    def from_dict(cls, data: dict[str, Any]):
        hints = get_type_hints(cls)
        return cls(
            **{
                item.name: _parse(data[item.name], hints[item.name])
                for item in fields(cls)
                if item.name in data
            }
        )


@dataclass
class ApprovalRecord(SchemaModel):
    """Immutable record of one explicit review action against one report version."""

    approval_id: UUID
    report_id: UUID
    report_version: int
    report_hash: str
    actor_id: str
    action: ApprovalAction
    explicit_confirmation: bool
    comment: str | None
    change_requests: list[str]
    requested_data: list[str]
    rejection_reason: str | None
    resulting_status: ReportReviewStatus
    created_scenario_id: UUID | None
    idempotency_key: str
    decided_at: datetime


T = TypeVar("T")


@dataclass
class TypedValue(SchemaModel, Generic[T]):
    value: T | None
    status: ValueStatus
    origin: ValueOrigin
    source_ref: UUID | None = None
    as_of: datetime | None = None

    def __post_init__(self) -> None:
        if (self.status is ValueStatus.KNOWN) != (self.value is not None):
            raise ValueError("known status requires a value; non-known values must be null")


@dataclass
class MoneyValue(SchemaModel):
    amount: Decimal | None
    currency: str | None
    status: ValueStatus
    origin: ValueOrigin
    source_ref: UUID | None = None
    as_of: datetime | None = None

    def __post_init__(self) -> None:
        if (self.status is ValueStatus.KNOWN) != (self.amount is not None):
            raise ValueError("known status requires an amount; non-known amounts must be null")
        if self.amount is not None and not self.currency:
            raise ValueError("currency is required when amount is known")


@dataclass
class AnalysisScope(SchemaModel):
    claim_scope: str
    target_market: str | None = None
    category: str | None = None
    keyword: str | None = None
    dataset_scope: str | None = None
    period_start: datetime | None = None
    period_end: datetime | None = None
    filters: dict[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.period_start and self.period_end and self.period_end < self.period_start:
            raise ValueError("period_end must not precede period_start")


@dataclass
class CandidateProduct(SchemaModel):
    candidate_id: UUID
    name: str
    purchase_cost: MoneyValue
    weight_kg: TypedValue[Decimal]
    length_cm: TypedValue[Decimal]
    width_cm: TypedValue[Decimal]
    height_cm: TypedValue[Decimal]
    has_battery: TypedValue[bool]
    contains_liquid: TypedValue[bool]
    is_magnetic: TypedValue[bool]
    is_fragile: TypedValue[bool]
    source_ref: UUID
    sku_or_model: str | None = None
    features: list[str] = field(default_factory=list)


@dataclass
class PriceScenario(SchemaModel):
    price_scenario_id: UUID
    label: str
    selling_price: MoneyValue
    basis: str
    market_result_id: UUID | None = None
    assumption_ids: list[UUID] = field(default_factory=list)

    def __post_init__(self) -> None:
        if self.basis not in {"user_declared", "market_benchmark"}:
            raise ValueError("invalid price scenario basis")
        if self.basis == "market_benchmark" and self.market_result_id is None:
            raise ValueError("market benchmark requires market_result_id")


@dataclass
class AnalysisRequest(SchemaModel):
    task_id: UUID
    scenario_id: UUID
    request_version: int
    run_mode: RunMode
    objective: str
    scope: AnalysisScope
    requested_by: str
    requested_at: datetime
    parent_scenario_id: UUID | None = None
    selected_module: ModuleCode | None = None
    candidate_product: CandidateProduct | None = None
    price_scenarios: list[PriceScenario] = field(default_factory=list)
    report_audience: str | None = None

    def __post_init__(self) -> None:
        if self.request_version < 1:
            raise ValueError("request_version must start at 1")
        if self.run_mode is RunMode.MODULE_ANALYSIS and self.selected_module is None:
            raise ValueError("module_analysis requires selected_module")
        if self.run_mode is RunMode.FULL_DECISION and self.selected_module is not None:
            raise ValueError("full_decision requires selected_module to be null")
        if self.run_mode is RunMode.FULL_DECISION and (
            not self.scope.target_market or not self.scope.category
        ):
            raise ValueError("full_decision requires target_market and category")


@dataclass
class DataSource(SchemaModel):
    source_id: UUID
    source_name: str
    source_type: str
    official: bool | None
    real_time: bool
    license_or_permission: str
    retrieved_at: datetime
    data_version: str
    market: str | None = None
    owner: str | None = None
    effective_from: date | None = None
    effective_to: date | None = None

    def __post_init__(self) -> None:
        if self.source_type not in {
            "user_upload",
            "authorized_api",
            "authoritative_public",
            "internal",
            "manual_input",
            "demo",
        }:
            raise ValueError("invalid source_type")
        if self.source_type == "demo" and self.real_time:
            raise ValueError("demo sources must not be real_time")


@dataclass
class DataAsset(SchemaModel):
    asset_id: UUID
    source_id: UUID
    data_kind: str
    uri: str
    format: str
    content_hash: str
    schema_version: str
    byte_size: int
    created_at: datetime
    row_count: int | None = None

    def __post_init__(self) -> None:
        if self.data_kind not in {
            "products",
            "reviews",
            "policy_documents",
            "logistics_rates",
            "cost_rates",
            "inventory_inputs",
            "supplier_specs",
        }:
            raise ValueError("invalid data_kind")
        if self.byte_size < 0 or self.row_count is not None and self.row_count < 0:
            raise ValueError("counts must not be negative")


@dataclass
class DataProfile(SchemaModel):
    field_count: int
    missing_ratio_by_field: dict[str, Decimal]
    duplicate_ratio: Decimal
    invalid_ratio_by_field: dict[str, Decimal]
    association_coverage: dict[str, Decimal]
    time_min: datetime | None = None
    time_max: datetime | None = None
    language_distribution: dict[str, Decimal] = field(default_factory=dict)

    def __post_init__(self) -> None:
        ratios = [
            self.duplicate_ratio,
            *self.missing_ratio_by_field.values(),
            *self.invalid_ratio_by_field.values(),
            *self.association_coverage.values(),
            *self.language_distribution.values(),
        ]
        if self.field_count < 0 or any(item < 0 or item > 1 for item in ratios):
            raise ValueError("counts and ratios are out of range")


@dataclass
class CleanDataset(SchemaModel):
    clean_dataset_id: UUID
    source_asset_ids: list[UUID]
    data_kind: str
    uri: str
    content_hash: str
    schema_version: str
    record_count: int
    rejected_record_count: int
    profile: DataProfile | None
    created_at: datetime
    transformation_ids: list[UUID] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not self.source_asset_ids:
            raise ValueError("source_asset_ids must not be empty")
        if self.record_count < 0 or self.rejected_record_count < 0:
            raise ValueError("record counts must not be negative")


@dataclass
class DataReadinessResult(SchemaModel):
    readiness_id: UUID
    task_id: UUID
    scenario_id: UUID
    module: ModuleCode
    status: ReadinessStatus
    validation_config_version: str
    evaluated_at: datetime
    clean_data_refs: list[UUID] = field(default_factory=list)
    available_metrics: list[str] = field(default_factory=list)
    disabled_metrics: list[str] = field(default_factory=list)
    warning_ids: list[UUID] = field(default_factory=list)
    error_ids: list[UUID] = field(default_factory=list)
    transformation_ids: list[UUID] = field(default_factory=list)
    llm_calls: int = 0

    def __post_init__(self) -> None:
        if self.llm_calls != 0:
            raise ValueError("readiness llm_calls must be 0")
        if self.status in {ReadinessStatus.READY, ReadinessStatus.DEGRADED} and (
            not self.clean_data_refs or not self.available_metrics
        ):
            raise ValueError("ready/degraded requires available data and metrics")
        if self.status is ReadinessStatus.DEGRADED and not (
            self.warning_ids or self.disabled_metrics
        ):
            raise ValueError("degraded requires a warning or disabled metric")


@dataclass
class ModuleInputHeader(SchemaModel):
    task_id: UUID
    scenario_id: UUID
    request_version: int
    run_mode: RunMode
    module: ModuleCode
    scope: AnalysisScope
    readiness_id: UUID
    config_version: str
    as_of: datetime


@dataclass
class ModuleResultHeader(SchemaModel):
    result_id: UUID
    task_id: UUID
    scenario_id: UUID
    request_version: int
    module: ModuleCode
    run_mode: RunMode
    readiness_status: ReadinessStatus
    data_basis: DataBasis
    evidence_status: EvidenceStatus
    calculated_at: datetime
    result_hash: str
    evidence_ids: list[UUID] = field(default_factory=list)
    assumption_ids: list[UUID] = field(default_factory=list)
    warning_ids: list[UUID] = field(default_factory=list)
    error_ids: list[UUID] = field(default_factory=list)
    disabled_metrics: list[str] = field(default_factory=list)
    prohibited_claims: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if self.evidence_status is EvidenceStatus.SUFFICIENT and not self.evidence_ids:
            raise ValueError("sufficient evidence requires evidence_ids")


@dataclass
class EvidenceGateResult(SchemaModel):
    gate_result_id: UUID
    task_id: UUID
    scenario_id: UUID
    request_version: int
    scope: GateScope
    module: ModuleCode | None
    evidence_status: EvidenceStatus
    evaluated_module_result_ids: dict[ModuleCode, UUID | None]
    missing_requirements: list[str]
    prohibited_claims: list[str]
    manual_review_issue_ids: list[UUID]
    confidence_cap: Decimal | None
    may_generate_report: bool
    may_calculate_decision: bool
    rule_config_version: str
    evaluated_at: datetime

    def __post_init__(self) -> None:
        if self.request_version < 1 or not self.rule_config_version:
            raise ValueError("gate request and rule configuration are required")
        if self.confidence_cap is not None and not Decimal("0") <= self.confidence_cap <= Decimal(
            "1"
        ):
            raise ValueError("confidence cap must be between 0 and 1")
        if self.scope is GateScope.MODULE_SCOPE:
            if self.module is None:
                raise ValueError("module scope requires a selected module")
            if set(self.evaluated_module_result_ids) != {self.module}:
                raise ValueError("module scope must only contain the selected module")
            if self.evaluated_module_result_ids[self.module] is None:
                raise ValueError("module scope requires a selected module result")
            if self.may_calculate_decision:
                raise ValueError("module scope may not calculate a decision")
        elif self.module is not None:
            raise ValueError("full decision scope must not select a module")


@dataclass
class ScoreComponent(SchemaModel):
    dimension: ScoreDimension
    score: Decimal | None
    weight: Decimal | None
    computable: bool
    reason_codes: list[str]
    module_result_ids: list[UUID]
    evidence_ids: list[UUID]

    def __post_init__(self) -> None:
        if self.computable:
            if self.score is None or self.weight is None:
                raise ValueError("computable score components require score and weight")
            if not self.module_result_ids or not self.evidence_ids:
                raise ValueError(
                    "computable score components require result and evidence references"
                )
        elif self.score is not None:
            raise ValueError("non-computable score components must keep score null")


@dataclass
class VetoRecord(SchemaModel):
    veto_id: UUID
    rule_id: str
    triggered: bool
    reason: str
    evidence_ids: list[UUID]
    needs_manual_review: bool

    def __post_init__(self) -> None:
        if not self.rule_id or not self.reason:
            raise ValueError("veto records require rule and reason")
        if self.triggered and not self.evidence_ids:
            raise ValueError("triggered vetoes require evidence")


@dataclass
class DecisionResult(SchemaModel):
    decision_id: UUID
    task_id: UUID
    scenario_id: UUID
    request_version: int
    gate_result_id: UUID
    score_components: list[ScoreComponent]
    overall_score: Decimal | None
    recommendation: RecommendationStatus
    vetoes: list[VetoRecord]
    recommended_price_min: MoneyValue | None
    recommended_price_max: MoneyValue | None
    recommended_features: list[str]
    features_to_avoid: list[str]
    main_risks: list[str]
    data_gaps: list[str]
    confidence: Decimal | None
    scoring_config_version: str
    calculated_at: datetime

    def __post_init__(self) -> None:
        if self.request_version < 1 or not self.scoring_config_version:
            raise ValueError("decision request and scoring configuration are required")
        if {component.dimension for component in self.score_components} != set(ScoreDimension):
            raise ValueError("decision results require exactly seven score dimensions")
        if self.confidence is not None and not Decimal("0") <= self.confidence <= Decimal("1"):
            raise ValueError("decision confidence must be between 0 and 1")
        if (
            self.recommended_price_min is not None
            and self.recommended_price_max is not None
            and self.recommended_price_min.amount is not None
            and self.recommended_price_max.amount is not None
            and self.recommended_price_min.amount > self.recommended_price_max.amount
        ):
            raise ValueError("recommended minimum price must not exceed maximum price")


@dataclass
class ReportHeader(SchemaModel):
    report_id: UUID
    report_version: int
    task_id: UUID
    scenario_id: UUID
    request_version: int
    report_type: ReportType
    review_status: ReportReviewStatus
    title: str
    claim_scope: str
    generated_at: datetime
    content_ref: str
    content_hash: str
    evidence_ids: list[UUID] = field(default_factory=list)
    assumption_ids: list[UUID] = field(default_factory=list)
    warning_ids: list[UUID] = field(default_factory=list)
    prohibited_claims: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if self.report_version < 1 or self.review_status is not ReportReviewStatus.NEEDS_REVIEW:
            raise ValueError("new reports must be versioned and needs_review")


@dataclass
class ModuleReport(SchemaModel):
    header: ReportHeader
    module: ModuleCode
    module_result_id: UUID
    gate_result_id: UUID
    data_readiness_id: UUID
    result_summary: dict[str, Any]
    limitations: list[str]
    recommended_data_actions: list[str]

    def __post_init__(self) -> None:
        if self.header.report_type is not ReportType.MODULE_REPORT or not self.result_summary:
            raise ValueError("module report requires a summary")


@dataclass
class DecisionReport(SchemaModel):
    header: ReportHeader
    full_gate_result_id: UUID
    module_result_ids: dict[ModuleCode, UUID]
    decision_id: UUID
    executive_summary: str
    market_positioning: str | None
    product_spec_recommendations: list[str]
    differentiation_directions: list[str]
    listing_selling_points: list[str]
    pricing_summary: str | None
    strategy_evidence_map: dict[str, list[UUID]]
    recommended_actions: list[str]
    limitations: list[str]

    def __post_init__(self) -> None:
        if self.header.report_type is not ReportType.DECISION_REPORT:
            raise ValueError("decision report requires a decision header")
        if set(self.module_result_ids) != set(ModuleCode) or not self.executive_summary:
            raise ValueError("decision report requires all module results and a summary")
        strategy_items = {
            *self.product_spec_recommendations,
            *self.differentiation_directions,
            *self.listing_selling_points,
        }
        if any(not self.strategy_evidence_map.get(item) for item in strategy_items):
            raise ValueError("decision report strategies require evidence mappings")


@dataclass
class GapReport(SchemaModel):
    header: ReportHeader
    gate_result_id: UUID
    affected_modules: list[ModuleCode]
    missing_requirements: list[str]
    available_partial_results: dict[ModuleCode, UUID]
    next_data_actions: list[str]
    recommendation: RecommendationStatus | None = None

    def __post_init__(self) -> None:
        if self.header.report_type is not ReportType.GAP_REPORT:
            raise ValueError("gap report requires a gap header")
        if not self.affected_modules or not self.missing_requirements:
            raise ValueError("gap report requires affected modules and missing requirements")


@dataclass
class Evidence(SchemaModel):
    evidence_id: UUID
    task_id: UUID
    scenario_id: UUID
    evidence_type: str
    source_ref: UUID
    locator: str
    summary: str
    content_hash: str
    module: ModuleCode | None = None
    observed_value: str | None = None
    authority_level: str | None = None
    effective_at: date | None = None
    retrieved_at: datetime | None = None
    supports_claim_ids: list[str] = field(default_factory=list)


@dataclass
class Assumption(SchemaModel):
    assumption_id: UUID
    task_id: UUID
    scenario_id: UUID
    field_path: str
    value: str
    basis: DataBasis
    provided_by: str
    provided_at: datetime
    unit: str | None = None
    source_ref: UUID | None = None


@dataclass
class Issue(SchemaModel):
    issue_id: UUID
    code: str
    severity: IssueSeverity
    message: str
    created_at: datetime
    module: ModuleCode | None = None
    field_path: str | None = None
    source_ref: UUID | None = None
    affected_metric_ids: list[str] = field(default_factory=list)
    remediation: str | None = None


@dataclass
class ModuleExecution(SchemaModel):
    module: ModuleCode
    status: ExecutionStatus
    readiness_id: UUID | None = None
    result_id: UUID | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
    failure_issue_id: UUID | None = None

    def __post_init__(self) -> None:
        if self.status is ExecutionStatus.COMPLETED and self.result_id is None:
            raise ValueError("completed execution requires result_id")
        if self.status is ExecutionStatus.FAILED and self.failure_issue_id is None:
            raise ValueError("failed execution requires failure_issue_id")


@dataclass
class Runtime(SchemaModel):
    run_id: UUID
    status: ExecutionStatus
    current_stage: str
    module_executions: dict[ModuleCode, ModuleExecution]
    llm_calls_total: int
    data_processing_llm_calls: int
    started_at: datetime | None = None
    completed_at: datetime | None = None
    local_ml_run_ids: list[UUID] = field(default_factory=list)
    operation_counts: dict[str, int] = field(default_factory=dict)
    stage_timings_ms: dict[str, int] = field(default_factory=dict)
    data_versions: dict[UUID, str] = field(default_factory=dict)
    config_versions: dict[str, str] = field(default_factory=dict)
    token_usage: dict[str, int] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.llm_calls_total < 0 or self.data_processing_llm_calls != 0:
            raise ValueError("invalid LLM call counts")


@dataclass
class ProductResearchState(SchemaModel):
    state_version: int
    request: AnalysisRequest
    business_status: BusinessStatus
    runtime: Runtime
    updated_at: datetime
    data_asset_refs: list[UUID] = field(default_factory=list)
    clean_dataset_refs: list[UUID] = field(default_factory=list)
    readiness_by_module: dict[ModuleCode, UUID] = field(default_factory=dict)
    module_result_ids: dict[ModuleCode, UUID] = field(default_factory=dict)
    gate_result_ids: list[UUID] = field(default_factory=list)
    decision_id: UUID | None = None
    report_ids: list[UUID] = field(default_factory=list)
    current_report_id: UUID | None = None
    approval_ids: list[UUID] = field(default_factory=list)
    evidence_ids: list[UUID] = field(default_factory=list)
    assumption_ids: list[UUID] = field(default_factory=list)
    warning_ids: list[UUID] = field(default_factory=list)
    error_ids: list[UUID] = field(default_factory=list)

    def __post_init__(self) -> None:
        if self.state_version < 1:
            raise ValueError("state_version must be positive")
        if self.request.run_mode is RunMode.MODULE_ANALYSIS and set(self.readiness_by_module) - {
            self.request.selected_module
        }:
            raise ValueError("module state may only contain selected module")


@dataclass
class Lineage(SchemaModel):
    lineage_id: UUID
    artifact_type: str
    artifact_id: UUID
    input_ids: list[UUID]
    input_hashes: dict[UUID, str]
    config_versions: dict[str, str]
    output_hash: str
    created_at: datetime


@dataclass
class LocalMLRunMetadata(SchemaModel):
    ml_run_id: UUID
    purpose: MLPurpose
    model_name: str
    model_version: str
    parameters: dict[str, Any]
    random_seed: int | None
    input_dataset_hash: str
    sample_count: int
    vector_dimension: int | None
    quality_metrics: dict[str, Decimal | None]
    applicable_languages: list[str]
    started_at: datetime
    completed_at: datetime
    llm_calls: int = 0

    def __post_init__(self) -> None:
        if self.llm_calls != 0 or self.sample_count < 0:
            raise ValueError("invalid local ML metadata")
        if self.completed_at < self.started_at:
            raise ValueError("local ML completion must not precede start")
        if self.purpose is MLPurpose.EMBEDDING and self.vector_dimension is None:
            raise ValueError("embedding metadata requires vector dimension")
        if self.purpose is MLPurpose.CLUSTERING and self.random_seed is None:
            raise ValueError("clustering metadata requires random seed")


@dataclass
class ReviewInsightInput(SchemaModel):
    header: ModuleInputHeader
    review_dataset_ref: UUID
    text_field: str
    rating_field: str | None
    ml_config_version: str
    representative_sample_limit: int

    def __post_init__(self) -> None:
        if self.header.module is not ModuleCode.M04:
            raise ValueError("review insight input requires M04 header")
        if self.text_field != "review_text":
            raise ValueError("review text field must use normalized review_text")
        if self.rating_field not in {None, "rating"}:
            raise ValueError("review rating field must use normalized rating")
        if not self.ml_config_version or self.representative_sample_limit < 1:
            raise ValueError("review ML configuration is incomplete")


@dataclass
class ReviewTopic(SchemaModel):
    topic_id: str
    cluster_id: str | None
    name: str | None
    sentiment: str
    sample_count: int
    sample_ratio: Decimal
    keywords: list[str]
    representative_review_ids: list[str]
    average_rating: Decimal | None

    def __post_init__(self) -> None:
        if self.sentiment not in {"positive", "negative", "mixed", "unknown"}:
            raise ValueError("invalid review topic sentiment")
        if self.sample_count < 0 or not Decimal("0") <= self.sample_ratio <= Decimal("1"):
            raise ValueError("invalid review topic sample statistics")


@dataclass
class ReviewInsightResult(SchemaModel):
    review_count: int
    rating_distribution: dict[str, Decimal] | None
    topics: list[ReviewTopic]
    positive_topic_ids: list[str]
    negative_topic_ids: list[str]
    unclassified_ratio: Decimal
    ml_run_ids: list[UUID]
    product_association_coverage: Decimal
    market_association_coverage: Decimal
    prohibited_claims: list[str]
    llm_calls: int = 0

    def __post_init__(self) -> None:
        if self.review_count < 0 or self.llm_calls != 0:
            raise ValueError("invalid review insight result")
        if not Decimal("0") <= self.unclassified_ratio <= Decimal("1"):
            raise ValueError("invalid unclassified ratio")
        if not Decimal("0") <= self.product_association_coverage <= Decimal("1"):
            raise ValueError("invalid product association coverage")
        if not Decimal("0") <= self.market_association_coverage <= Decimal("1"):
            raise ValueError("invalid market association coverage")


@dataclass
class InventoryInputRecord(SchemaModel):
    inventory_input_id: UUID
    candidate_id: UUID
    basis: DataBasis
    average_daily_sales: TypedValue[Decimal]
    demand_stddev: TypedValue[Decimal]
    lead_time_days: TypedValue[Decimal]
    service_level: TypedValue[Decimal]
    on_hand_units: TypedValue[Decimal] | None
    source_ref: UUID
    in_transit_units: TypedValue[Decimal] | None = None
    minimum_order_qty: TypedValue[Decimal] | None = None
    period_start: date | None = None
    period_end: date | None = None

    def __post_init__(self) -> None:
        for field_name in ("average_daily_sales", "demand_stddev", "on_hand_units"):
            value = getattr(self, field_name)
            if value is not None and value.value is not None and value.value < 0:
                raise ValueError(f"{field_name} must not be negative")
        if self.lead_time_days.value is not None and self.lead_time_days.value <= 0:
            raise ValueError("lead_time_days must be positive")
        service_level = self.service_level.value
        if service_level is not None and not Decimal("0") <= service_level <= Decimal("1"):
            raise ValueError("service_level must be between 0 and 1")
        if self.period_start and self.period_end and self.period_end < self.period_start:
            raise ValueError("period_end must not precede period_start")


@dataclass
class InventoryAnalysisInput(SchemaModel):
    header: ModuleInputHeader
    inventory_input_ref: UUID
    formula_config_version: str
    rounding_rule: str

    def __post_init__(self) -> None:
        if self.header.module is not ModuleCode.M08:
            raise ValueError("inventory analysis input requires M08")
        if not self.formula_config_version or not self.rounding_rule:
            raise ValueError("inventory formula configuration is required")


@dataclass
class InventoryAnalysisResult(SchemaModel):
    header: ModuleResultHeader
    average_daily_sales: TypedValue[Decimal]
    safety_stock_units: TypedValue[Decimal]
    reorder_point_units: TypedValue[Decimal]
    inventory_coverage_days: TypedValue[Decimal]
    service_level: TypedValue[Decimal]
    lead_time_days: TypedValue[Decimal]
    formula_trace: dict[str, str]
    business_validity: str
    claim_limit: str
    llm_calls: int = 0

    def __post_init__(self) -> None:
        if self.business_validity not in {
            "validated_for_scenario",
            "function_only",
            "not_evaluable",
        }:
            raise ValueError("invalid inventory business validity")
        if not self.formula_trace or not self.claim_limit or self.llm_calls != 0:
            raise ValueError("inventory result requires trace, claim limit, and zero LLM calls")


@dataclass
class ProductRecord(SchemaModel):
    product_id: str
    market: str
    category: str
    title: str
    seller_id: str
    brand: str | None
    price: MoneyValue
    rating: Decimal | None
    review_count: int | None
    source_ref: UUID
    collected_at: datetime
    sold_count: int | None = None

    def __post_init__(self) -> None:
        if not all((self.product_id, self.market, self.category, self.title, self.seller_id)):
            raise ValueError("product identity fields are required")
        if (
            self.price.status is not ValueStatus.KNOWN
            or self.price.amount is None
            or self.price.amount < 0
        ):
            raise ValueError("product price must be known and non-negative")
        if self.rating is not None and not Decimal("0") <= self.rating <= Decimal("5"):
            raise ValueError("rating must be between 0 and 5")
        if any(value is not None and value < 0 for value in (self.review_count, self.sold_count)):
            raise ValueError("product counts must not be negative")


@dataclass
class DistributionBucket(SchemaModel):
    lower_bound: Decimal | None
    upper_bound: Decimal | None
    count: int
    ratio: Decimal


@dataclass
class DistributionSummary(SchemaModel):
    count: int
    minimum: Decimal | None
    maximum: Decimal | None
    mean: Decimal | None
    median: Decimal | None
    p25: Decimal | None
    p75: Decimal | None
    buckets: list[DistributionBucket]
    unit: str | None


@dataclass
class MarketBenchmarkInput(SchemaModel):
    header: ModuleInputHeader
    product_dataset_ref: UUID
    candidate_price_scenarios: list[PriceScenario]
    grouping_keys: list[str]
    sample_filters: dict[str, str]

    def __post_init__(self) -> None:
        if self.header.module is not ModuleCode.M03:
            raise ValueError("market benchmark input requires M03")


@dataclass
class MarketBenchmarkResult(SchemaModel):
    header: ModuleResultHeader
    sample_count: int
    sample_definition: str
    price_distribution: DistributionSummary | None
    rating_distribution: DistributionSummary | None
    review_count_distribution: DistributionSummary | None
    sold_count_distribution: DistributionSummary | None
    brand_concentration: Decimal | None
    seller_concentration: Decimal | None
    competition_metrics: dict[str, Decimal]
    candidate_price_positions: dict[UUID, Decimal | None]
    llm_calls: int = 0

    def __post_init__(self) -> None:
        if self.sample_count < 0 or not self.sample_definition or self.llm_calls != 0:
            raise ValueError("invalid market benchmark result")


@dataclass
class PolicyDocument(SchemaModel):
    document_id: str
    market: str
    document_type: str
    title: str
    source_identifier: str
    effective_date: date
    retrieved_at: datetime
    content_ref: str
    content_hash: str
    authority_level: str
    source_ref: UUID
    expiry_date: date | None = None
    applicable_categories: list[str] = field(default_factory=list)


@dataclass
class ComplianceInput(SchemaModel):
    header: ModuleInputHeader
    policy_dataset_ref: UUID
    target_market: str
    category: str
    product_attributes: dict[str, ValueStatus]
    query_terms: list[str]
    as_of_date: date

    def __post_init__(self) -> None:
        if self.header.module is not ModuleCode.M05:
            raise ValueError("compliance input requires M05")


@dataclass
class ComplianceResult(SchemaModel):
    header: ModuleResultHeader
    risk_level: RiskLevel
    prohibited_flags: list[str]
    restricted_flags: list[str]
    certification_requirements: list[str]
    labeling_requirements: list[str]
    citation_ids: list[UUID]
    needs_manual_review: bool
    effective_date_min: date | None
    retrieved_at_max: datetime | None
    llm_calls: int = 0

    def __post_init__(self) -> None:
        if self.llm_calls != 0:
            raise ValueError("compliance retrieval llm_calls must be 0")


@dataclass
class LogisticsInput(SchemaModel):
    header: ModuleInputHeader
    candidate_product: CandidateProduct
    logistics_rate_dataset_ref: UUID | None
    logistics_rule_dataset_ref: UUID | None
    volumetric_divisor: TypedValue[Decimal] | None

    def __post_init__(self) -> None:
        if self.header.module is not ModuleCode.M06:
            raise ValueError("logistics input requires M06")


@dataclass
class ShippingModeAssessment(SchemaModel):
    shipping_mode: str
    availability: str
    reason_codes: list[str]
    estimated_cost: MoneyValue | None
    estimated_days: int | None
    evidence_ids: list[UUID]


@dataclass
class LogisticsResult(SchemaModel):
    header: ModuleResultHeader
    actual_weight_kg: TypedValue[Decimal]
    volumetric_weight_kg: TypedValue[Decimal]
    chargeable_weight_kg: TypedValue[Decimal]
    size_class: str | None
    special_handling_flags: list[str]
    shipping_modes: list[ShippingModeAssessment]
    last_mile_risks: list[str]
    reverse_logistics_risks: list[str]
    llm_calls: int = 0


@dataclass
class UnitEconomicsInput(SchemaModel):
    header: ModuleInputHeader
    price_scenarios: list[PriceScenario]
    validated_cost_dataset_ref: UUID
    target_currency: str
    exchange_rate_ref: UUID | None = None
    market_benchmark_result_id: UUID | None = None
    logistics_result_id: UUID | None = None

    def __post_init__(self) -> None:
        if (
            self.header.module is not ModuleCode.M07
            or not self.price_scenarios
            or not self.target_currency
        ):
            raise ValueError("unit economics requires M07, prices, and target currency")
        if not any(item.basis == "user_declared" for item in self.price_scenarios):
            raise ValueError("unit economics requires a user_declared price scenario")


@dataclass
class CostComponentResult(SchemaModel):
    cost_type: str
    amount: MoneyValue
    calculation_basis: str
    source_ref: UUID


@dataclass
class UnitEconomicsScenarioResult(SchemaModel):
    price_scenario_id: UUID
    selling_price: MoneyValue
    cost_components: list[CostComponentResult]
    known_cost_total: MoneyValue
    missing_cost_types: list[str]
    contribution_margin: MoneyValue
    contribution_margin_rate: TypedValue[Decimal]
    break_even_units: TypedValue[Decimal]


@dataclass
class UnitEconomicsModuleResult(SchemaModel):
    header: ModuleResultHeader
    target_currency: str
    scenario_results: list[UnitEconomicsScenarioResult]
    exchange_rate_source_ref: UUID | None
    profitable_scenario_ids: list[UUID]
    llm_calls: int = 0


# The concise implementation names above retain the exact public contract names
# used by DataSchema for callers and serialized artifact documentation.
DataSourceDescriptor = DataSource
DataAssetRef = DataAsset
CleanDatasetRef = CleanDataset
EvidenceItem = Evidence
AssumptionRecord = Assumption
IssueRecord = Issue
RuntimeRecord = Runtime
ModuleExecutionRecord = ModuleExecution
LineageRecord = Lineage
