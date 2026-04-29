from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any


class Role(str, Enum):
    ADMIN = 'admin'
    LOGISTICS_PLANNER = 'logistics_planner'
    PLANT_LOGISTICS = 'plant_logistics'
    FINANCE = 'finance'
    PROCUREMENT = 'procurement'


class OrderStatus(str, Enum):
    CREATED = 'created'
    LOADING_CONFIRMED = 'loading_confirmed'
    INVOICE_MATCHED = 'invoice_matched'
    APPROVAL_READY = 'approval_ready'


class FileKind(str, Enum):
    LOADING_RATE = 'loading_rate'
    INVOICE = 'invoice'


class FileRecordStatus(str, Enum):
    UPLOADED = 'uploaded'
    STORED = 'stored'
    LINKED = 'linked'
    ARCHIVED = 'archived'


class AsyncJobStatus(str, Enum):
    QUEUED = 'queued'
    PROCESSING = 'processing'
    SUCCEEDED = 'succeeded'
    FAILED = 'failed'
    RETRIED = 'retried'
    CANCELLED = 'cancelled'


class LoadingRateStatus(str, Enum):
    PROCESSING = 'processing'
    RECOGNIZED = 'recognized'
    MANUAL_REVIEW_REQUIRED = 'manual_review_required'
    CONFIRMED = 'confirmed'
    FAILED = 'failed'


class InvoiceStatus(str, Enum):
    UPLOADED = 'uploaded'
    PARSED = 'parsed'
    MATCHED = 'matched'
    TOLERANCE_CHECKED = 'tolerance_checked'
    SUBMITTED_FOR_APPROVAL = 'submitted_for_approval'


class ToleranceScope(str, Enum):
    ROUTE = 'route'
    SUPPLIER = 'supplier'
    PLANT = 'plant'
    GLOBAL = 'global'


class ToleranceType(str, Enum):
    PERCENTAGE = 'percentage'
    FIXED = 'fixed'


class ToleranceDecisionStatus(str, Enum):
    WITHIN_TOLERANCE = 'within_tolerance'
    EXCEEDS_TOLERANCE = 'exceeds_tolerance'


class ApprovalStatus(str, Enum):
    ROUTED = 'routed'
    APPROVED = 'approved'
    REJECTED = 'rejected'
    TRANSFERRED = 'transferred'


class ApprovalAction(str, Enum):
    APPROVE = 'approve'
    REJECT = 'reject'
    TRANSFER = 'transfer'


class RoutingRecommendationStatus(str, Enum):
    READY = 'ready'
    BLOCKED = 'blocked'
    FAILED = 'failed'


class RoutingCandidateStatus(str, Enum):
    VALID = 'valid'
    INVALID = 'invalid'


class RoutingDecisionAction(str, Enum):
    ACCEPT = 'accept'
    REJECT = 'reject'
    OVERRIDE = 'override'


class ExecutionDocumentStatus(str, Enum):
    DRAFT = 'draft'
    CONFIRMED = 'confirmed'
    CANCELLED = 'cancelled'


@dataclass(frozen=True)
class UserContext:
    user_id: str
    role: Role
    allowed_plants: frozenset[str] = field(default_factory=frozenset)
    allowed_suppliers: frozenset[str] = field(default_factory=frozenset)
    allowed_bu: frozenset[str] = field(default_factory=frozenset)
    approval_groups: frozenset[str] = field(default_factory=frozenset)


@dataclass(frozen=True)
class ContractReference:
    contract_id: str
    version: int
    route_id: str
    supplier_id: str
    plant_id: str
    business_unit: str
    effective_date: str
    currency_basis: str
    rate_basis: str


@dataclass(frozen=True)
class SupplierReference:
    supplier_id: str
    version: int
    effective_date: str
    quality_status: str
    default_currency: str


@dataclass(frozen=True)
class ContractSupplierSnapshot:
    contract_id: str
    contract_version: int
    contract_effective_date: str
    supplier_id: str
    supplier_version: int
    supplier_effective_date: str
    currency_basis: str
    rate_basis: str
    route_id: str
    plant_id: str
    business_unit: str


@dataclass(frozen=True)
class OrderInput:
    order_id: str
    trip_no: str
    plant_id: str
    business_unit: str
    route_id: str
    supplier_id: str
    requested_currency: str
    planned_quantity: int


@dataclass
class Order:
    order_id: str
    trip_no: str
    plant_id: str
    business_unit: str
    route_id: str
    supplier_id: str
    requested_currency: str
    planned_quantity: int
    status: OrderStatus
    snapshot: ContractSupplierSnapshot
    audit_version: int = 1


@dataclass
class FileRecord:
    file_id: str
    kind: FileKind
    owner_entity_id: str
    filename: str
    storage_key: str
    status: FileRecordStatus
    idempotency_key: str


@dataclass
class AsyncJob:
    job_id: str
    file_id: str
    status: AsyncJobStatus
    provider: str
    callback_key: str
    idempotency_key: str | None = None
    last_result_hash: str | None = None
    attempt_count: int = 1


@dataclass
class LoadingRateHistoryEntry:
    action: str
    status: LoadingRateStatus
    actor_id: str
    at: datetime
    detail: dict[str, Any] = field(default_factory=dict)


@dataclass
class LoadingRateRecord:
    record_id: str
    order_id: str
    file_id: str
    job_id: str
    status: LoadingRateStatus
    ai_result: int | None = None
    ai_confidence: float | None = None
    visual_evidence: dict[str, Any] | None = None
    ai_provider: str | None = None
    ai_model_version: str | None = None
    manual_review_reason: str | None = None
    confirmed_result: int | None = None
    confirmed_by: str | None = None
    recognized_at: datetime | None = None
    confirmed_at: datetime | None = None
    history: list[LoadingRateHistoryEntry] = field(default_factory=list)
    version: int = 1


@dataclass(frozen=True)
class InvoiceInput:
    invoice_id: str
    order_id: str
    amount_total: float
    currency: str


@dataclass(frozen=True)
class MatchContext:
    order_id: str
    route_id: str
    supplier_id: str
    plant_id: str
    business_unit: str
    currency_basis: str


@dataclass
class InvoiceMatch:
    matched_order_id: str
    estimated_amount: float
    match_context: MatchContext


@dataclass
class ToleranceDecision:
    status: ToleranceDecisionStatus
    rule_id: str
    rule_scope: ToleranceScope
    compared_amount: float
    expected_amount: float
    difference_amount: float
    threshold_value: float
    threshold_type: ToleranceType
    precedence_basis: tuple[str, ...] = field(default_factory=tuple)
    exception_metadata: dict[str, Any] = field(default_factory=dict)
    downstream_decision_input: dict[str, Any] = field(default_factory=dict)


@dataclass
class Invoice:
    invoice_id: str
    order_id: str
    amount_total: float
    currency: str
    file_id: str
    job_id: str
    status: InvoiceStatus
    parsed_payload: dict[str, Any] | None = None
    match: InvoiceMatch | None = None
    tolerance_decision: ToleranceDecision | None = None
    version: int = 1


@dataclass(frozen=True)
class ToleranceRule:
    rule_id: str
    scope: ToleranceScope
    scope_value: str
    tolerance_type: ToleranceType
    threshold_value: float
    priority: int


@dataclass(frozen=True)
class ApprovalRouteSnapshot:
    group_key: str
    data_scope_basis: str
    candidate_approvers: tuple[str, ...]


@dataclass(frozen=True)
class ApprovalStep:
    step_key: str
    group_key: str
    owner_id: str | None
    candidate_approvers: tuple[str, ...]
    status: ApprovalStatus
    entered_at: datetime


@dataclass
class ApprovalHistoryEntry:
    action: ApprovalAction
    actor_id: str
    at: datetime
    step_key: str
    status_after: ApprovalStatus
    from_owner: str | None = None
    to_owner: str | None = None
    note: str | None = None


@dataclass
class Approval:
    approval_id: str
    invoice_id: str
    status: ApprovalStatus
    route_snapshot: ApprovalRouteSnapshot
    history: list[ApprovalHistoryEntry] = field(default_factory=list)
    current_step: ApprovalStep | None = None
    current_owner: str | None = None
    version: int = 1


@dataclass(frozen=True)
class AuditEvent:
    event_id: str
    entity_type: str
    entity_id: str
    action: str
    actor_id: str
    detail: dict[str, Any]
    at: datetime


@dataclass(frozen=True)
class RoutingOrderSnapshot:
    order_id: str
    trip_no: str
    route_id: str
    supplier_id: str
    plant_id: str
    business_unit: str
    requested_currency: str
    planned_quantity: int
    pickup_at: datetime
    due_at: datetime
    from_city: str
    to_city: str
    direction: str
    trailer_type: str
    carrier_id: str


@dataclass(frozen=True)
class RoutingDynamicSnapshot:
    snapshot_id: str
    observed_at: datetime
    traffic_index: float
    vehicle_capacity_by_type: dict[str, int] = field(default_factory=dict)
    carrier_available_capacity: dict[str, int] = field(default_factory=dict)
    gps_position_by_carrier: dict[str, str] = field(default_factory=dict)
    on_time_risk_by_order: dict[str, float] = field(default_factory=dict)
    notes: tuple[str, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class RoutingConstraintSummary:
    on_time_feasible: bool
    capacity_feasible: bool
    route_compatible: bool
    supplier_compatible: bool
    issues: tuple[str, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class RoutingLeg:
    leg_id: str
    merged_order_ids: tuple[str, ...]
    route_id: str
    supplier_id: str
    vehicle_type: str
    stop_sequence: tuple[str, ...]
    projected_departure_at: datetime
    projected_arrival_at: datetime
    projected_total_cost: float
    capacity_used: int
    capacity_limit: int


@dataclass
class RoutingCandidate:
    candidate_id: str
    status: RoutingCandidateStatus
    legs: list[RoutingLeg] = field(default_factory=list)
    projected_total_cost: float = 0.0
    projected_unit_cost: float = 0.0
    utilization_score: float = 0.0
    on_time_score: float = 0.0
    constraint_summary: RoutingConstraintSummary = field(
        default_factory=lambda: RoutingConstraintSummary(False, False, False, False, ())
    )
    explanation_summary: str = ''
    generated_by: str = ''
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class RoutingDecision:
    action: RoutingDecisionAction
    actor_id: str
    at: datetime
    selected_candidate_id: str | None = None
    note: str | None = None
    override_payload: dict[str, Any] | None = None


@dataclass
class RoutingRecommendation:
    recommendation_id: str
    batch_key: str
    status: RoutingRecommendationStatus
    created_at: datetime
    created_by: str
    order_ids: tuple[str, ...]
    objective_priority: tuple[str, ...]
    ai_provider: str
    model_version: str
    prompt_version: str
    dynamic_snapshot: RoutingDynamicSnapshot
    baseline_summary: dict[str, Any] = field(default_factory=dict)
    candidates: list[RoutingCandidate] = field(default_factory=list)
    selected_candidate_id: str | None = None
    execution_document_id: str | None = None
    decisions: list[RoutingDecision] = field(default_factory=list)
    error_message: str | None = None


@dataclass(frozen=True)
class ExecutionLeg:
    leg_id: str
    source_candidate_id: str
    route_id: str
    supplier_id: str
    vehicle_type: str
    stop_sequence: tuple[str, ...]
    projected_departure_at: datetime
    projected_arrival_at: datetime
    projected_total_cost: float
    capacity_used: int
    capacity_limit: int


@dataclass(frozen=True)
class ExecutionDocumentOrderLink:
    order_id: str
    recommendation_id: str
    candidate_id: str


@dataclass
class ExecutionDocument:
    execution_document_id: str
    status: ExecutionDocumentStatus
    recommendation_id: str
    candidate_id: str
    created_at: datetime
    created_by: str
    order_links: list[ExecutionDocumentOrderLink] = field(default_factory=list)
    legs: list[ExecutionLeg] = field(default_factory=list)
    note: str | None = None
