from __future__ import annotations

from contextlib import contextmanager
from dataclasses import asdict
from datetime import datetime, timezone
from functools import wraps
import hashlib
import json
from typing import Any, Iterable

from .errors import AuthorizationError, ConflictError, NotFoundError, ValidationError
from .models import (
    Approval,
    ApprovalAction,
    ApprovalHistoryEntry,
    ApprovalRouteSnapshot,
    ApprovalStep,
    ApprovalStatus,
    AsyncJob,
    AsyncJobStatus,
    AuditEvent,
    ContractReference,
    ContractSupplierSnapshot,
    ExecutionDocument,
    ExecutionDocumentOrderLink,
    ExecutionDocumentStatus,
    ExecutionLeg,
    FileKind,
    FileRecord,
    FileRecordStatus,
    Invoice,
    InvoiceInput,
    InvoiceMatch,
    InvoiceStatus,
    LoadingRateHistoryEntry,
    LoadingRateRecord,
    LoadingRateStatus,
    MatchContext,
    Order,
    OrderInput,
    OrderStatus,
    Role,
    RoutingCandidate,
    RoutingCandidateStatus,
    RoutingDecision,
    RoutingDecisionAction,
    RoutingDynamicSnapshot,
    RoutingOrderSnapshot,
    RoutingRecommendation,
    RoutingRecommendationStatus,
    SupplierReference,
    ToleranceDecision,
    ToleranceDecisionStatus,
    ToleranceRule,
    ToleranceScope,
    ToleranceType,
    UserContext,
)
from .persistence import SQLiteBackboneStore


def _utc_now() -> datetime:
    return datetime.now(tz=timezone.utc)


def _mutation_boundary(method):
    @wraps(method)
    def wrapped(self: "BackboneService", *args, **kwargs):
        self._require_loadable_persistence()
        with self._persistence_transaction():
            return method(self, *args, **kwargs)

    return wrapped


class BackboneService:
    """GTMS transactional backbone service with optional SQLite persistence."""

    def __init__(self, db_path: str | None = None) -> None:
        self._store = SQLiteBackboneStore(db_path) if db_path else None
        self._load_state_error: Exception | None = None
        self._next_id_value = 1
        self._persist_depth = 0
        self._persist_dirty = False
        self.orders: dict[str, Order] = {}
        self.files: dict[str, FileRecord] = {}
        self.jobs: dict[str, AsyncJob] = {}
        self.loading_rates: dict[str, LoadingRateRecord] = {}
        self.invoices: dict[str, Invoice] = {}
        self.approvals: dict[str, Approval] = {}
        self.contracts: dict[str, ContractReference] = {}
        self.suppliers: dict[str, SupplierReference] = {}
        self.tolerance_rules: dict[str, ToleranceRule] = {}
        self.users: dict[str, UserContext] = {}
        self.routing_recommendations: dict[str, RoutingRecommendation] = {}
        self.execution_documents: dict[str, ExecutionDocument] = {}
        self._execution_documents_by_order: dict[str, list[str]] = {}
        self.audit_log: list[AuditEvent] = []
        self._upload_index: dict[tuple[str, str, str, str, str], tuple[str, str]] = {}
        self._loading_rates_by_job: dict[str, str] = {}
        self._invoices_by_job: dict[str, str] = {}
        if self._store is not None:
            try:
                state = self._store.load_state()
            except (json.JSONDecodeError, KeyError, TypeError, ValueError) as exc:
                self._load_state_error = exc
            else:
                if state is not None:
                    self._load_state(state)

    def _next_id(self, prefix: str) -> str:
        value = self._next_id_value
        self._next_id_value += 1
        return f"{prefix}-{value:05d}"

    def _load_state(self, state: dict[str, Any]) -> None:
        self._next_id_value = state["id_counter"]
        self.orders = state["orders"]
        self.files = state["files"]
        self.jobs = state["jobs"]
        self.loading_rates = state["loading_rates"]
        self.invoices = state["invoices"]
        self.approvals = state["approvals"]
        self.contracts = state["contracts"]
        self.suppliers = state["suppliers"]
        self.tolerance_rules = state["tolerance_rules"]
        self.users = state["users"]
        self.routing_recommendations = state["routing_recommendations"]
        self.execution_documents = state["execution_documents"]
        self._execution_documents_by_order = state["execution_documents_by_order"]
        self.audit_log = state["audit_log"]
        self._upload_index = state["upload_index"]
        self._loading_rates_by_job = state["loading_rates_by_job"]
        self._invoices_by_job = state["invoices_by_job"]

    def _snapshot_state(self) -> dict[str, Any]:
        return {
            "id_counter": self._next_id_value,
            "orders": self.orders,
            "files": self.files,
            "jobs": self.jobs,
            "loading_rates": self.loading_rates,
            "invoices": self.invoices,
            "approvals": self.approvals,
            "contracts": self.contracts,
            "suppliers": self.suppliers,
            "tolerance_rules": self.tolerance_rules,
            "users": self.users,
            "routing_recommendations": self.routing_recommendations,
            "execution_documents": self.execution_documents,
            "execution_documents_by_order": self._execution_documents_by_order,
            "audit_log": self.audit_log,
            "upload_index": self._upload_index,
            "loading_rates_by_job": self._loading_rates_by_job,
            "invoices_by_job": self._invoices_by_job,
        }

    def verify_persistence_health(self) -> dict[str, Any]:
        if self._store is None:
            return {
                "ok": True,
                "issues": [],
                "findings": [],
                "recommendations": [],
                "schema_version": None,
                "mode": "in-memory",
                "summary": {"error_count": 0, "warning_count": 0, "check_count": 0},
            }
        return self._store.verify_health()

    def _require_loadable_persistence(self) -> None:
        if self._load_state_error is None:
            return
        raise RuntimeError(
            "persisted GTMS backbone state could not be loaded; run verify_persistence_health() for structured diagnostics before continuing"
        ) from self._load_state_error

    def _persist_state(self) -> None:
        if self._store is None:
            return
        self._require_loadable_persistence()
        if self._persist_depth > 0:
            self._persist_dirty = True
            return
        self._store.save_state(self._snapshot_state())
        self._persist_dirty = False

    @contextmanager
    def _persistence_transaction(self):
        self._persist_depth += 1
        try:
            yield
        finally:
            self._persist_depth -= 1
            if self._persist_depth == 0 and self._persist_dirty:
                if self._store is not None:
                    self._store.save_state(self._snapshot_state())
                self._persist_dirty = False

    def _record_audit(
        self,
        entity_type: str,
        entity_id: str,
        action: str,
        actor_id: str,
        detail: dict[str, Any],
    ) -> None:
        event = AuditEvent(
            event_id=self._next_id("AUD"),
            entity_type=entity_type,
            entity_id=entity_id,
            action=action,
            actor_id=actor_id,
            detail=detail,
            at=_utc_now(),
        )
        self.audit_log.append(event)
        self._persist_state()

    @_mutation_boundary
    def register_contract_reference(self, reference: ContractReference) -> None:
        self.contracts[reference.contract_id] = reference
        self._persist_state()

    @_mutation_boundary
    def register_supplier_reference(self, reference: SupplierReference) -> None:
        self.suppliers[reference.supplier_id] = reference
        self._persist_state()

    @_mutation_boundary
    def register_tolerance_rule(self, rule: ToleranceRule) -> None:
        self.tolerance_rules[rule.rule_id] = rule
        self._persist_state()

    def register_user(self, user: UserContext) -> None:
        self.register_user_context(user)

    @_mutation_boundary
    def register_user_context(self, user: UserContext) -> None:
        self.users[user.user_id] = user
        self._persist_state()

    def _permission_matrix(self) -> dict[Role, set[str]]:
        return {
            Role.ADMIN: {
                "create_order",
                "upload_loading_file",
                "confirm_loading_rate",
                "upload_invoice",
                "submit_approval",
                "approve_approval",
                "transfer_approval",
                "request_routing_recommendation",
                "decide_routing_recommendation",
            },
            Role.LOGISTICS_PLANNER: {
                "create_order",
                "upload_loading_file",
                "confirm_loading_rate",
                "submit_approval",
                "request_routing_recommendation",
                "decide_routing_recommendation",
            },
            Role.PLANT_LOGISTICS: {
                "upload_loading_file",
                "confirm_loading_rate",
                "decide_routing_recommendation",
            },
            Role.FINANCE: {
                "upload_invoice",
                "submit_approval",
                "approve_approval",
                "transfer_approval",
            },
            Role.PROCUREMENT: {
                "approve_approval",
                "transfer_approval",
            },
        }

    def _authorization_error(
        self,
        entity_type: str,
        entity_id: str,
        user: UserContext,
        reason: str,
        detail: dict[str, Any] | None = None,
    ) -> None:
        payload = {"reason": reason, "role": user.role.value}
        if detail:
            payload.update(detail)
        self._record_audit(entity_type, entity_id, "authorization_denied", user.user_id, payload)
        raise AuthorizationError(reason)

    def _record_rejection(
        self,
        entity_type: str,
        entity_id: str,
        action: str,
        actor_id: str,
        detail: dict[str, Any],
    ) -> None:
        self._record_audit(entity_type, entity_id, action, actor_id, detail)

    def _require_permission(
        self,
        user: UserContext,
        permission: str,
        entity_type: str,
        entity_id: str,
    ) -> None:
        if permission not in self._permission_matrix()[user.role]:
            self._authorization_error(
                entity_type,
                entity_id,
                user,
                f"{user.role.value} cannot perform {permission}",
                {"permission": permission},
            )

    def _create_snapshot(
        self,
        contract: ContractReference,
        supplier: SupplierReference,
    ) -> ContractSupplierSnapshot:
        return ContractSupplierSnapshot(
            contract_id=contract.contract_id,
            contract_version=contract.version,
            contract_effective_date=contract.effective_date,
            supplier_id=supplier.supplier_id,
            supplier_version=supplier.version,
            supplier_effective_date=supplier.effective_date,
            currency_basis=contract.currency_basis,
            rate_basis=contract.rate_basis,
            route_id=contract.route_id,
            plant_id=contract.plant_id,
            business_unit=contract.business_unit,
        )

    def _scope_basis(self, snapshot: ContractSupplierSnapshot) -> dict[str, str]:
        return {
            "plant_id": snapshot.plant_id,
            "business_unit": snapshot.business_unit,
            "supplier_id": snapshot.supplier_id,
        }

    def _user_in_scope(self, user: UserContext, snapshot: ContractSupplierSnapshot) -> bool:
        if user.role is Role.ADMIN:
            return True
        plant_ok = not user.allowed_plants or snapshot.plant_id in user.allowed_plants
        bu_ok = not user.allowed_bu or snapshot.business_unit in user.allowed_bu
        supplier_ok = not user.allowed_suppliers or snapshot.supplier_id in user.allowed_suppliers
        return plant_ok and bu_ok and supplier_ok

    def _require_snapshot_scope(
        self,
        user: UserContext,
        snapshot: ContractSupplierSnapshot,
        entity_type: str,
        entity_id: str,
        permission: str,
    ) -> None:
        if not self._user_in_scope(user, snapshot):
            self._authorization_error(
                entity_type,
                entity_id,
                user,
                f"user lacks scope for {permission}",
                {"permission": permission, **self._scope_basis(snapshot)},
            )

    def _require_order_scope(
        self,
        user: UserContext,
        order: Order,
        entity_type: str,
        entity_id: str,
        permission: str,
    ) -> None:
        self._require_snapshot_scope(user, order.snapshot, entity_type, entity_id, permission)

    def _require_order_status(
        self,
        order: Order,
        *,
        allowed: set[OrderStatus],
        entity_type: str,
        entity_id: str,
        action: str,
    ) -> None:
        if order.status in allowed:
            return
        self._record_rejection(
            entity_type,
            entity_id,
            "transition_rejected",
            "system",
            {
                "action": action,
                "current_order_status": order.status.value,
                "required_order_statuses": sorted(status.value for status in allowed),
            },
        )
        raise ValidationError(f"order must be in one of {[status.value for status in allowed]} for {action}")

    def _require_invoice_status(
        self,
        invoice: Invoice,
        *,
        allowed: set[InvoiceStatus],
        action: str,
    ) -> None:
        if invoice.status in allowed:
            return
        self._record_rejection(
            "invoice",
            invoice.invoice_id,
            "transition_rejected",
            "system",
            {
                "action": action,
                "current_invoice_status": invoice.status.value,
                "required_invoice_statuses": sorted(status.value for status in allowed),
            },
        )
        raise ValidationError(
            f"invoice must be in one of {[status.value for status in allowed]} for {action}"
        )

    def _transition_file(
        self,
        file_record: FileRecord,
        status: FileRecordStatus,
        actor_id: str,
        action: str,
        detail: dict[str, Any] | None = None,
    ) -> None:
        if file_record.status is status:
            return
        file_record.status = status
        payload = {"status": status.value}
        if detail:
            payload.update(detail)
        self._record_audit("file", file_record.file_id, action, actor_id, payload)

    def _transition_job(
        self,
        job: AsyncJob,
        status: AsyncJobStatus,
        actor_id: str,
        action: str,
        detail: dict[str, Any] | None = None,
    ) -> None:
        if job.status is status:
            return
        job.status = status
        payload = {"status": status.value, "attempt_count": job.attempt_count}
        if detail:
            payload.update(detail)
        self._record_audit("job", job.job_id, action, actor_id, payload)

    def _append_loading_rate_history(
        self,
        record: LoadingRateRecord,
        *,
        action: str,
        status: LoadingRateStatus,
        actor_id: str,
        detail: dict[str, Any] | None = None,
        at: datetime | None = None,
    ) -> datetime:
        recorded_at = at or _utc_now()
        record.history.append(
            LoadingRateHistoryEntry(
                action=action,
                status=status,
                actor_id=actor_id,
                at=recorded_at,
                detail=detail or {},
            )
        )
        return recorded_at

    def _upload_key(
        self,
        kind: FileKind,
        owner_entity_id: str,
        filename: str,
        provider: str,
        callback_key: str,
    ) -> tuple[str, str, str, str, str]:
        return (kind.value, owner_entity_id, filename, provider, callback_key)

    def _require_file_job(
        self,
        file_id: str,
        job_id: str,
        *,
        kind: FileKind | None = None,
    ) -> tuple[FileRecord, AsyncJob]:
        file_record = self.files.get(file_id)
        if file_record is None:
            raise NotFoundError(f"file {file_id} not found")
        if kind is not None and file_record.kind is not kind:
            raise ValidationError(f"file {file_id} is not a {kind.value} artifact")
        job = self.jobs.get(job_id)
        if job is None:
            raise NotFoundError(f"job {job_id} not found")
        if job.file_id != file_record.file_id:
            raise ValidationError("job does not belong to file")
        return file_record, job

    def _resolve_approval_route(self, snapshot: ContractSupplierSnapshot) -> ApprovalRouteSnapshot:
        candidate_groups = ("finance", "procurement")
        candidates: list[str] = []
        primary_group: str | None = None
        for group in candidate_groups:
            matching_ids = sorted(
                user_id
                for user_id, user in self.users.items()
                if group in user.approval_groups and self._user_in_scope(user, snapshot)
            )
            if matching_ids and primary_group is None:
                primary_group = group
            candidates.extend(matching_ids)
        deduped_candidates = tuple(dict.fromkeys(candidates))
        if not deduped_candidates:
            raise ValidationError("no approval candidates resolved for snapshot")
        group_key = f"{(primary_group or 'finance')}-approval"
        data_scope_basis = "|".join(
            [snapshot.plant_id, snapshot.business_unit, snapshot.supplier_id]
        )
        return ApprovalRouteSnapshot(
            group_key=group_key,
            data_scope_basis=data_scope_basis,
            candidate_approvers=deduped_candidates,
        )

    def _approval_snapshot(self, approval: Approval) -> ContractSupplierSnapshot:
        invoice = self.invoices[approval.invoice_id]
        return self.orders[invoice.order_id].snapshot

    def _approval_step(
        self,
        route_snapshot: ApprovalRouteSnapshot,
        *,
        owner_id: str | None,
        status: ApprovalStatus,
        entered_at: datetime | None = None,
    ) -> ApprovalStep:
        return ApprovalStep(
            step_key=f"{route_snapshot.group_key}:1",
            group_key=route_snapshot.group_key,
            owner_id=owner_id,
            candidate_approvers=route_snapshot.candidate_approvers,
            status=status,
            entered_at=entered_at or _utc_now(),
        )

    @_mutation_boundary
    def create_order(
        self,
        user: UserContext,
        order_input: OrderInput,
        contract_id: str,
        supplier_id: str,
    ) -> Order:
        self._require_permission(user, "create_order", "order", order_input.order_id)
        contract = self.contracts.get(contract_id)
        if contract is None:
            raise NotFoundError(f"contract {contract_id} not found")
        supplier = self.suppliers.get(supplier_id)
        if supplier is None:
            raise NotFoundError(f"supplier {supplier_id} not found")
        if contract.supplier_id != supplier.supplier_id or order_input.supplier_id != supplier.supplier_id:
            raise ValidationError("order supplier must match contract supplier")
        if order_input.plant_id != contract.plant_id:
            raise ValidationError("order plant must match contract plant")
        if order_input.business_unit != contract.business_unit:
            raise ValidationError("order business unit must match contract business unit")
        if order_input.route_id != contract.route_id:
            raise ValidationError("order route must match contract route")
        if order_input.requested_currency != contract.currency_basis:
            raise ValidationError("requested currency must match contract currency basis")
        snapshot = self._create_snapshot(contract, supplier)
        self._require_snapshot_scope(user, snapshot, "order", order_input.order_id, "create_order")
        order = Order(
            order_id=order_input.order_id,
            trip_no=order_input.trip_no,
            plant_id=snapshot.plant_id,
            business_unit=snapshot.business_unit,
            route_id=snapshot.route_id,
            supplier_id=snapshot.supplier_id,
            requested_currency=order_input.requested_currency,
            planned_quantity=order_input.planned_quantity,
            status=OrderStatus.CREATED,
            snapshot=snapshot,
        )
        self.orders[order.order_id] = order
        self._record_audit(
            "order",
            order.order_id,
            "created",
            user.user_id,
            {"snapshot": asdict(snapshot)},
        )
        return order

    @_mutation_boundary
    def create_file_and_job(
        self,
        user: UserContext,
        *,
        kind: FileKind,
        owner_entity_id: str,
        filename: str,
        provider: str,
        callback_key: str,
    ) -> tuple[FileRecord, AsyncJob]:
        permission = "upload_loading_file" if kind is FileKind.LOADING_RATE else "upload_invoice"
        self._require_permission(user, permission, "order", owner_entity_id)
        order = self.orders.get(owner_entity_id)
        if order is None:
            raise NotFoundError(f"order {owner_entity_id} not found")
        self._require_order_scope(user, order, "order", owner_entity_id, permission)
        upload_key = self._upload_key(kind, owner_entity_id, filename, provider, callback_key)
        if upload_key in self._upload_index:
            file_id, job_id = self._upload_index[upload_key]
            file_record = self.files[file_id]
            job = self.jobs[job_id]
            self._record_audit(
                "file",
                file_record.file_id,
                "upload_reused",
                user.user_id,
                {"job_id": job.job_id, "owner_entity_id": owner_entity_id, "kind": kind.value},
            )
            return file_record, job
        file_record = FileRecord(
            file_id=self._next_id("FIL"),
            kind=kind,
            owner_entity_id=owner_entity_id,
            filename=filename,
            storage_key=f"{kind.value}/{filename}",
            status=FileRecordStatus.UPLOADED,
            idempotency_key="|".join(upload_key),
        )
        job = AsyncJob(
            job_id=self._next_id("JOB"),
            file_id=file_record.file_id,
            status=AsyncJobStatus.QUEUED,
            provider=provider,
            callback_key=callback_key,
        )
        self.files[file_record.file_id] = file_record
        self.jobs[job.job_id] = job
        self._upload_index[upload_key] = (file_record.file_id, job.job_id)
        self._record_audit(
            "file",
            file_record.file_id,
            "uploaded",
            user.user_id,
            {"job_id": job.job_id, "kind": kind.value, "status": file_record.status.value},
        )
        self._record_audit(
            "job",
            job.job_id,
            "queued",
            user.user_id,
            {"file_id": file_record.file_id, "provider": provider, "attempt_count": job.attempt_count},
        )
        self._transition_file(
            file_record,
            FileRecordStatus.STORED,
            user.user_id,
            "stored",
            {"job_id": job.job_id},
        )
        return file_record, job

    @_mutation_boundary
    def begin_loading_rate_record(self, order_id: str, file_id: str, job_id: str) -> LoadingRateRecord:
        order = self.orders.get(order_id)
        if order is None:
            raise NotFoundError(f"order {order_id} not found")
        file_record, job = self._require_file_job(file_id, job_id, kind=FileKind.LOADING_RATE)
        if file_record.owner_entity_id != order_id:
            raise ValidationError("loading-rate file does not belong to order")
        if job.job_id in self._loading_rates_by_job:
            return self.loading_rates[self._loading_rates_by_job[job.job_id]]
        self._transition_file(
            file_record,
            FileRecordStatus.LINKED,
            "system",
            "linked",
            {"owner_entity_id": order_id},
        )
        self._transition_job(
            job,
            AsyncJobStatus.PROCESSING,
            "system",
            "processing_started",
            {"owner_entity_id": order_id},
        )
        record = LoadingRateRecord(
            record_id=self._next_id("LR"),
            order_id=order_id,
            file_id=file_id,
            job_id=job_id,
            status=LoadingRateStatus.PROCESSING,
        )
        self.loading_rates[record.record_id] = record
        self._loading_rates_by_job[job.job_id] = record.record_id
        self._append_loading_rate_history(
            record,
            action="processing_started",
            status=LoadingRateStatus.PROCESSING,
            actor_id="system",
            detail={"job_id": job.job_id, "file_id": file_record.file_id},
        )
        self._record_audit(
            "loading_rate",
            record.record_id,
            "processing_started",
            "system",
            {"job_id": job.job_id, "file_id": file_record.file_id},
        )
        return record

    def _hash_result(self, result: dict[str, Any]) -> str:
        return hashlib.sha256(repr(sorted(result.items())).encode("utf-8")).hexdigest()

    def _validate_callback(
        self,
        *,
        entity_type: str,
        entity_id: str,
        job: AsyncJob,
        callback_key: str,
        payload_hash: str,
    ) -> bool:
        if job.callback_key != callback_key:
            self._record_rejection(
                entity_type,
                entity_id,
                "callback_rejected",
                "system",
                {"job_id": job.job_id, "reason": "callback_key_mismatch"},
            )
            raise ValidationError("callback key mismatch")
        if job.status is AsyncJobStatus.SUCCEEDED:
            if job.last_result_hash == payload_hash:
                self._record_audit(
                    entity_type,
                    entity_id,
                    "callback_replayed",
                    "system",
                    {"job_id": job.job_id},
                )
                return False
            self._record_rejection(
                entity_type,
                entity_id,
                "callback_conflict",
                "system",
                {"job_id": job.job_id},
            )
            raise ConflictError("job already completed with different payload")
        if job.status in {AsyncJobStatus.FAILED, AsyncJobStatus.CANCELLED}:
            self._record_rejection(
                entity_type,
                entity_id,
                "callback_rejected",
                "system",
                {"job_id": job.job_id, "reason": f"job_{job.status.value}"},
            )
            raise ConflictError(f"cannot complete {job.status.value} job without retry")
        return True

    @_mutation_boundary
    def complete_loading_rate_job(
        self,
        record_id: str,
        *,
        ai_result: int | None,
        ai_confidence: float | None = None,
        visual_evidence: dict[str, Any] | None = None,
        ai_provider: str | None = None,
        ai_model_version: str | None = None,
        manual_review_reason: str | None = None,
        callback_key: str,
    ) -> LoadingRateRecord:
        record = self.loading_rates.get(record_id)
        if record is None:
            raise NotFoundError(f"loading rate record {record_id} not found")
        job = self.jobs[record.job_id]
        payload_hash = self._hash_result(
            {
                "ai_result": ai_result,
                "ai_confidence": ai_confidence,
                "manual_review_reason": manual_review_reason,
            }
        )
        if not self._validate_callback(
            entity_type="loading_rate",
            entity_id=record.record_id,
            job=job,
            callback_key=callback_key,
            payload_hash=payload_hash,
        ):
            return record
        self._transition_job(
            job,
            AsyncJobStatus.SUCCEEDED,
            "system",
            "succeeded",
            {"payload_hash": payload_hash},
        )
        job.last_result_hash = payload_hash
        next_status = (
            LoadingRateStatus.MANUAL_REVIEW_REQUIRED
            if manual_review_reason
            else LoadingRateStatus.RECOGNIZED
        )
        next_action = "manual_review_required" if manual_review_reason else "recognized"
        record.status = next_status
        record.ai_result = ai_result
        record.ai_confidence = ai_confidence
        record.visual_evidence = visual_evidence
        record.ai_provider = ai_provider
        record.ai_model_version = ai_model_version
        record.manual_review_reason = manual_review_reason
        recognized_at = self._append_loading_rate_history(
            record,
            action=next_action,
            status=next_status,
            actor_id="system",
            detail={
                "ai_result": ai_result,
                "ai_confidence": ai_confidence,
                "manual_review_reason": manual_review_reason,
                "provider": ai_provider,
            },
        )
        record.recognized_at = recognized_at
        self._record_audit(
            "loading_rate",
            record.record_id,
            next_action,
            "system",
            {
                "ai_result": ai_result,
                "ai_confidence": ai_confidence,
                "manual_review_reason": manual_review_reason,
                "provider": ai_provider,
            },
        )
        return record

    @_mutation_boundary
    def fail_job(self, job_id: str, reason: str) -> AsyncJob:
        job = self.jobs.get(job_id)
        if job is None:
            raise NotFoundError(f"job {job_id} not found")
        if job.status is AsyncJobStatus.SUCCEEDED:
            self._record_rejection(
                "job",
                job_id,
                "fail_rejected",
                "system",
                {"reason": reason, "status": job.status.value},
            )
            raise ConflictError("cannot fail succeeded job")
        if job.status is AsyncJobStatus.FAILED:
            return job
        self._transition_job(job, AsyncJobStatus.FAILED, "system", "failed", {"reason": reason})
        for record in self.loading_rates.values():
            if record.job_id == job_id:
                record.status = LoadingRateStatus.FAILED
                self._append_loading_rate_history(
                    record,
                    action="processing_failed",
                    status=LoadingRateStatus.FAILED,
                    actor_id="system",
                    detail={"job_id": job_id, "reason": reason},
                )
                self._record_audit(
                    "loading_rate",
                    record.record_id,
                    "processing_failed",
                    "system",
                    {"job_id": job_id, "reason": reason},
                )
        for invoice in self.invoices.values():
            if invoice.job_id == job_id:
                self._record_audit(
                    "invoice",
                    invoice.invoice_id,
                    "processing_failed",
                    "system",
                    {"job_id": job_id, "reason": reason},
                )
        return job

    @_mutation_boundary
    def retry_job(self, job_id: str, *, callback_key: str | None = None) -> AsyncJob:
        job = self.jobs.get(job_id)
        if job is None:
            raise NotFoundError(f"job {job_id} not found")
        if job.status not in {AsyncJobStatus.FAILED, AsyncJobStatus.CANCELLED}:
            self._record_rejection(
                "job",
                job_id,
                "retry_rejected",
                "system",
                {"status": job.status.value},
            )
            raise ConflictError("only failed or cancelled jobs can be retried")
        job.attempt_count += 1
        job.last_result_hash = None
        if callback_key is not None:
            job.callback_key = callback_key
        self._transition_job(job, AsyncJobStatus.RETRIED, "system", "retried", {"callback_key": job.callback_key})
        return job

    @_mutation_boundary
    def confirm_loading_rate(
        self,
        user: UserContext,
        record_id: str,
        *,
        confirmed_result: int,
        expected_version: int,
    ) -> LoadingRateRecord:
        self._require_permission(user, "confirm_loading_rate", "loading_rate", record_id)
        record = self.loading_rates.get(record_id)
        if record is None:
            raise NotFoundError(f"loading rate record {record_id} not found")
        order = self.orders[record.order_id]
        self._require_order_scope(user, order, "loading_rate", record_id, "confirm_loading_rate")
        if record.version != expected_version:
            raise ConflictError("stale loading rate version")
        if record.status not in {
            LoadingRateStatus.RECOGNIZED,
            LoadingRateStatus.MANUAL_REVIEW_REQUIRED,
            LoadingRateStatus.FAILED,
        }:
            raise ValidationError("loading rate record is not confirmable")
        record.status = LoadingRateStatus.CONFIRMED
        record.confirmed_result = confirmed_result
        record.confirmed_by = user.user_id
        confirmed_at = self._append_loading_rate_history(
            record,
            action="confirmed",
            status=LoadingRateStatus.CONFIRMED,
            actor_id=user.user_id,
            detail={"confirmed_result": confirmed_result, "expected_version": expected_version},
        )
        record.confirmed_at = confirmed_at
        record.version += 1
        order.status = OrderStatus.LOADING_CONFIRMED
        self._record_audit(
            "loading_rate",
            record.record_id,
            "confirmed",
            user.user_id,
            {"confirmed_result": confirmed_result, "expected_version": expected_version},
        )
        return record

    @_mutation_boundary
    def begin_invoice(self, invoice_input: InvoiceInput, file_id: str, job_id: str) -> Invoice:
        order = self.orders.get(invoice_input.order_id)
        if order is None:
            raise NotFoundError(f"order {invoice_input.order_id} not found")
        self._require_order_status(
            order,
            allowed={OrderStatus.LOADING_CONFIRMED},
            entity_type="invoice",
            entity_id=invoice_input.invoice_id,
            action="begin_invoice",
        )
        file_record, job = self._require_file_job(file_id, job_id, kind=FileKind.INVOICE)
        if file_record.owner_entity_id != invoice_input.order_id:
            raise ValidationError("invoice file does not belong to order")
        if job.job_id in self._invoices_by_job:
            return self.invoices[self._invoices_by_job[job.job_id]]
        self._transition_file(
            file_record,
            FileRecordStatus.LINKED,
            "system",
            "linked",
            {"owner_entity_id": invoice_input.order_id},
        )
        self._transition_job(
            job,
            AsyncJobStatus.PROCESSING,
            "system",
            "processing_started",
            {"owner_entity_id": invoice_input.order_id},
        )
        invoice = Invoice(
            invoice_id=invoice_input.invoice_id,
            order_id=invoice_input.order_id,
            amount_total=invoice_input.amount_total,
            currency=invoice_input.currency,
            file_id=file_id,
            job_id=job_id,
            status=InvoiceStatus.UPLOADED,
        )
        self.invoices[invoice.invoice_id] = invoice
        self._invoices_by_job[job.job_id] = invoice.invoice_id
        self._record_audit(
            "invoice",
            invoice.invoice_id,
            "uploaded",
            "system",
            {"job_id": job.job_id, "file_id": file_record.file_id},
        )
        return invoice

    @_mutation_boundary
    def parse_invoice_job(
        self,
        invoice_id: str,
        *,
        parsed_payload: dict[str, Any],
        callback_key: str,
    ) -> Invoice:
        invoice = self.invoices.get(invoice_id)
        if invoice is None:
            raise NotFoundError(f"invoice {invoice_id} not found")
        job = self.jobs[invoice.job_id]
        payload_hash = self._hash_result(parsed_payload)
        if not self._validate_callback(
            entity_type="invoice",
            entity_id=invoice.invoice_id,
            job=job,
            callback_key=callback_key,
            payload_hash=payload_hash,
        ):
            return invoice
        self._transition_job(
            job,
            AsyncJobStatus.SUCCEEDED,
            "system",
            "succeeded",
            {"payload_hash": payload_hash},
        )
        job.last_result_hash = payload_hash
        invoice.parsed_payload = parsed_payload
        invoice.status = InvoiceStatus.PARSED
        self._record_audit(
            "invoice",
            invoice.invoice_id,
            "parsed",
            "system",
            {"payload_keys": sorted(parsed_payload.keys())},
        )
        return invoice

    def _matching_context(self, order: Order) -> MatchContext:
        snapshot = order.snapshot
        return MatchContext(
            order_id=order.order_id,
            route_id=snapshot.route_id,
            supplier_id=snapshot.supplier_id,
            plant_id=snapshot.plant_id,
            business_unit=snapshot.business_unit,
            currency_basis=snapshot.currency_basis,
        )

    @_mutation_boundary
    def match_invoice(self, invoice_id: str) -> Invoice:
        invoice = self.invoices.get(invoice_id)
        if invoice is None:
            raise NotFoundError(f"invoice {invoice_id} not found")
        self._require_invoice_status(invoice, allowed={InvoiceStatus.PARSED}, action="match_invoice")
        order = self.orders[invoice.order_id]
        context = self._matching_context(order)
        if invoice.currency != context.currency_basis:
            raise ValidationError("invoice currency does not match contract snapshot currency basis")
        estimated_amount = float(order.planned_quantity)
        invoice.match = InvoiceMatch(
            matched_order_id=order.order_id,
            estimated_amount=estimated_amount,
            match_context=context,
        )
        invoice.status = InvoiceStatus.MATCHED
        self._record_audit(
            "invoice",
            invoice.invoice_id,
            "matched",
            "system",
            {"order_id": order.order_id, "context": asdict(context)},
        )
        return invoice

    def _candidate_rules(self, context: MatchContext) -> Iterable[ToleranceRule]:
        specificity = {
            ToleranceScope.ROUTE: context.route_id,
            ToleranceScope.SUPPLIER: context.supplier_id,
            ToleranceScope.PLANT: context.plant_id,
            ToleranceScope.GLOBAL: "GLOBAL",
        }
        for rule in self.tolerance_rules.values():
            if rule.scope_value == specificity[rule.scope]:
                yield rule

    @_mutation_boundary
    def evaluate_tolerance(self, invoice_id: str) -> Invoice:
        invoice = self.invoices.get(invoice_id)
        if invoice is None:
            raise NotFoundError(f"invoice {invoice_id} not found")
        self._require_invoice_status(
            invoice,
            allowed={InvoiceStatus.MATCHED},
            action="evaluate_tolerance",
        )
        if invoice.match is None:
            raise ValidationError("invoice must be matched before tolerance evaluation")
        match = invoice.match
        rules = sorted(
            self._candidate_rules(match.match_context),
            key=lambda item: (
                {
                    ToleranceScope.ROUTE: 0,
                    ToleranceScope.SUPPLIER: 1,
                    ToleranceScope.PLANT: 2,
                    ToleranceScope.GLOBAL: 3,
                }[item.scope],
                item.priority,
            ),
        )
        if not rules:
            raise ValidationError("no tolerance rule matched")
        chosen = rules[0]
        precedence_basis = tuple(
            f"{rule.scope.value}:{rule.rule_id}:p{rule.priority}"
            for rule in rules
        )
        difference = abs(invoice.amount_total - match.estimated_amount)
        threshold_amount = (
            match.estimated_amount * (chosen.threshold_value / 100)
            if chosen.tolerance_type is ToleranceType.PERCENTAGE
            else chosen.threshold_value
        )
        status = (
            ToleranceDecisionStatus.WITHIN_TOLERANCE
            if difference <= threshold_amount
            else ToleranceDecisionStatus.EXCEEDS_TOLERANCE
        )
        exception_required = status is ToleranceDecisionStatus.EXCEEDS_TOLERANCE
        exception_metadata = {
            "override_applied": False,
            "exception_reason": "tolerance_exceeded" if exception_required else None,
        }
        downstream_decision_input = {
            "approval_required": True,
            "exception_required": exception_required,
            "matched_rule_id": chosen.rule_id,
        }
        invoice.tolerance_decision = ToleranceDecision(
            status=status,
            rule_id=chosen.rule_id,
            rule_scope=chosen.scope,
            compared_amount=invoice.amount_total,
            expected_amount=match.estimated_amount,
            difference_amount=difference,
            threshold_value=chosen.threshold_value,
            threshold_type=chosen.tolerance_type,
            precedence_basis=precedence_basis,
            exception_metadata=exception_metadata,
            downstream_decision_input=downstream_decision_input,
        )
        invoice.status = InvoiceStatus.TOLERANCE_CHECKED
        self.orders[invoice.order_id].status = OrderStatus.INVOICE_MATCHED
        self._record_audit(
            "invoice",
            invoice.invoice_id,
            "tolerance_checked",
            "system",
            {
                "rule_id": chosen.rule_id,
                "compared_amount": invoice.amount_total,
                "expected_amount": match.estimated_amount,
                "difference_amount": difference,
                "precedence_basis": list(precedence_basis),
                "exception_metadata": exception_metadata,
                "downstream_decision_input": downstream_decision_input,
                "status": status.value,
            },
        )
        return invoice

    @_mutation_boundary
    def submit_approval(self, user: UserContext, invoice_id: str) -> Approval:
        self._require_permission(user, "submit_approval", "invoice", invoice_id)
        invoice = self.invoices.get(invoice_id)
        if invoice is None:
            raise NotFoundError(f"invoice {invoice_id} not found")
        self._require_invoice_status(
            invoice,
            allowed={InvoiceStatus.TOLERANCE_CHECKED},
            action="submit_approval",
        )
        if invoice.tolerance_decision is None:
            raise ValidationError("invoice must be tolerance checked before approval")
        order = self.orders[invoice.order_id]
        self._require_order_scope(user, order, "invoice", invoice_id, "submit_approval")
        route_snapshot = self._resolve_approval_route(order.snapshot)
        approval = Approval(
            approval_id=self._next_id("APR"),
            invoice_id=invoice_id,
            status=ApprovalStatus.ROUTED,
            route_snapshot=route_snapshot,
            current_owner=route_snapshot.candidate_approvers[0],
            current_step=self._approval_step(
                route_snapshot,
                owner_id=route_snapshot.candidate_approvers[0],
                status=ApprovalStatus.ROUTED,
            ),
        )
        self.approvals[approval.approval_id] = approval
        invoice.status = InvoiceStatus.SUBMITTED_FOR_APPROVAL
        order.status = OrderStatus.APPROVAL_READY
        self._record_audit(
            "approval",
            approval.approval_id,
            "submitted",
            user.user_id,
            {
                "candidates": list(route_snapshot.candidate_approvers),
                "group_key": route_snapshot.group_key,
                "data_scope_basis": route_snapshot.data_scope_basis,
            },
        )
        return approval

    @_mutation_boundary
    def decide_approval(
        self,
        user: UserContext,
        approval_id: str,
        *,
        action: ApprovalAction,
        expected_version: int,
        note: str | None = None,
        transfer_to: str | None = None,
    ) -> Approval:
        permission = "transfer_approval" if action is ApprovalAction.TRANSFER else "approve_approval"
        self._require_permission(user, permission, "approval", approval_id)
        approval = self.approvals.get(approval_id)
        if approval is None:
            raise NotFoundError(f"approval {approval_id} not found")
        if approval.version != expected_version:
            self._record_rejection(
                "approval",
                approval_id,
                "decision_conflict",
                user.user_id,
                {"expected_version": expected_version, "actual_version": approval.version},
            )
            raise ConflictError("stale approval version")
        if approval.status in {ApprovalStatus.APPROVED, ApprovalStatus.REJECTED}:
            self._record_rejection(
                "approval",
                approval_id,
                "decision_rejected",
                user.user_id,
                {
                    "attempted_action": action.value,
                    "status": approval.status.value,
                },
            )
            raise ConflictError("approval is already in a terminal state")
        snapshot = self._approval_snapshot(approval)
        self._require_snapshot_scope(user, snapshot, "approval", approval_id, permission)
        if action is ApprovalAction.TRANSFER and not transfer_to:
            self._record_rejection(
                "approval",
                approval_id,
                "transfer_rejected",
                user.user_id,
                {"reason": "missing_transfer_target"},
            )
            raise ValidationError("transfer target required")
        if approval.current_owner and approval.current_owner != user.user_id and user.role is not Role.ADMIN:
            self._authorization_error(
                "approval",
                approval_id,
                user,
                "user is not current approval owner",
                {"current_owner": approval.current_owner},
            )
        if action is ApprovalAction.TRANSFER:
            assert transfer_to is not None
            target = self.users.get(transfer_to)
            if target is None:
                raise NotFoundError(f"approval transfer target {transfer_to} not found")
            if transfer_to not in approval.route_snapshot.candidate_approvers:
                self._record_rejection(
                    "approval",
                    approval_id,
                    "transfer_rejected",
                    user.user_id,
                    {"reason": "target_not_resolved", "transfer_to": transfer_to},
                )
                raise ValidationError("transfer target is outside resolved approval route")
            if not self._user_in_scope(target, snapshot):
                self._record_rejection(
                    "approval",
                    approval_id,
                    "transfer_rejected",
                    user.user_id,
                    {"reason": "target_out_of_scope", "transfer_to": transfer_to},
                )
                raise ValidationError("transfer target is out of scope for this approval")
        actor_at = _utc_now()
        from_owner = approval.current_owner
        to_owner = transfer_to if action is ApprovalAction.TRANSFER else user.user_id
        next_status = (
            ApprovalStatus.APPROVED
            if action is ApprovalAction.APPROVE
            else ApprovalStatus.REJECTED
            if action is ApprovalAction.REJECT
            else ApprovalStatus.TRANSFERRED
        )
        approval.history.append(
            ApprovalHistoryEntry(
                action=action,
                actor_id=user.user_id,
                at=actor_at,
                step_key=approval.current_step.step_key if approval.current_step else f"{approval.route_snapshot.group_key}:1",
                status_after=next_status,
                from_owner=from_owner,
                to_owner=to_owner,
                note=note,
            )
        )
        approval.version += 1
        if action is ApprovalAction.APPROVE:
            approval.status = ApprovalStatus.APPROVED
            approval.current_owner = user.user_id
        elif action is ApprovalAction.REJECT:
            approval.status = ApprovalStatus.REJECTED
            approval.current_owner = user.user_id
        else:
            approval.status = ApprovalStatus.TRANSFERRED
            approval.current_owner = transfer_to
        approval.current_step = self._approval_step(
            approval.route_snapshot,
            owner_id=approval.current_owner,
            status=approval.status,
            entered_at=actor_at,
        )
        self._record_audit(
            "approval",
            approval.approval_id,
            action.value,
            user.user_id,
            {
                "from_owner": from_owner,
                "transfer_to": transfer_to,
                "to_owner": approval.current_owner,
                "note": note,
                "expected_version": expected_version,
                "step_key": approval.current_step.step_key if approval.current_step else None,
            },
        )
        return approval

    def _routing_status_for_candidates(
        self,
        candidates: list[RoutingCandidate],
        error_message: str | None = None,
    ) -> RoutingRecommendationStatus:
        if error_message:
            return RoutingRecommendationStatus.FAILED
        if any(candidate.status is RoutingCandidateStatus.VALID for candidate in candidates):
            return RoutingRecommendationStatus.READY
        return RoutingRecommendationStatus.BLOCKED

    def _require_recommendation_scope(
        self,
        user: UserContext,
        recommendation: RoutingRecommendation,
        permission: str,
    ) -> None:
        for order_id in recommendation.order_ids:
            order = self.orders.get(order_id)
            if order is None:
                raise NotFoundError(f"order {order_id} not found")
            self._require_order_scope(
                user,
                order,
                "routing_recommendation",
                recommendation.recommendation_id,
                permission,
            )

    def _find_execution_document_for_choice(
        self,
        recommendation_id: str,
        candidate_id: str,
    ) -> ExecutionDocument | None:
        for document in self.execution_documents.values():
            if (
                document.recommendation_id == recommendation_id
                and document.candidate_id == candidate_id
            ):
                return document
        return None

    def _create_execution_document_from_candidate(
        self,
        *,
        user: UserContext,
        recommendation: RoutingRecommendation,
        candidate: RoutingCandidate,
        note: str | None,
    ) -> ExecutionDocument:
        existing = self._find_execution_document_for_choice(
            recommendation.recommendation_id,
            candidate.candidate_id,
        )
        if existing is not None:
            return existing

        execution_document = ExecutionDocument(
            execution_document_id=self._next_id("EXE"),
            status=ExecutionDocumentStatus.CONFIRMED,
            recommendation_id=recommendation.recommendation_id,
            candidate_id=candidate.candidate_id,
            created_at=_utc_now(),
            created_by=user.user_id,
            order_links=[
                ExecutionDocumentOrderLink(
                    order_id=order_id,
                    recommendation_id=recommendation.recommendation_id,
                    candidate_id=candidate.candidate_id,
                )
                for order_id in recommendation.order_ids
            ],
            legs=[
                ExecutionLeg(
                    leg_id=leg.leg_id,
                    source_candidate_id=candidate.candidate_id,
                    route_id=leg.route_id,
                    supplier_id=leg.supplier_id,
                    vehicle_type=leg.vehicle_type,
                    stop_sequence=leg.stop_sequence,
                    projected_departure_at=leg.projected_departure_at,
                    projected_arrival_at=leg.projected_arrival_at,
                    projected_total_cost=leg.projected_total_cost,
                    capacity_used=leg.capacity_used,
                    capacity_limit=leg.capacity_limit,
                )
                for leg in candidate.legs
            ],
            note=note,
        )
        self.execution_documents[execution_document.execution_document_id] = execution_document
        for link in execution_document.order_links:
            self._execution_documents_by_order.setdefault(link.order_id, [])
            if execution_document.execution_document_id not in self._execution_documents_by_order[link.order_id]:
                self._execution_documents_by_order[link.order_id].append(execution_document.execution_document_id)
        self._record_audit(
            "execution_document",
            execution_document.execution_document_id,
            "created",
            user.user_id,
            {
                "recommendation_id": recommendation.recommendation_id,
                "candidate_id": candidate.candidate_id,
                "order_ids": list(recommendation.order_ids),
                "leg_count": len(execution_document.legs),
            },
        )
        return execution_document

    @_mutation_boundary
    def request_routing_recommendation(
        self,
        user: UserContext,
        *,
        order_snapshots: list[RoutingOrderSnapshot],
        dynamic_snapshot: RoutingDynamicSnapshot,
        candidates: list[RoutingCandidate],
        ai_provider: str,
        model_version: str,
        prompt_version: str,
        baseline_summary: dict[str, Any] | None = None,
        error_message: str | None = None,
    ) -> RoutingRecommendation:
        self._require_permission(
            user,
            "request_routing_recommendation",
            "routing_recommendation",
            "batch",
        )
        if not order_snapshots:
            raise ValidationError("at least one order snapshot is required")

        seen_order_ids: set[str] = set()
        order_ids: list[str] = []
        for snapshot in order_snapshots:
            if snapshot.order_id in seen_order_ids:
                raise ValidationError(f"duplicate routing snapshot for order {snapshot.order_id}")
            order = self.orders.get(snapshot.order_id)
            if order is None:
                raise NotFoundError(f"order {snapshot.order_id} not found")
            self._require_order_scope(
                user,
                order,
                "routing_recommendation",
                snapshot.order_id,
                "request_routing_recommendation",
            )
            seen_order_ids.add(snapshot.order_id)
            order_ids.append(snapshot.order_id)

        recommendation_id = self._next_id("RR")
        recommendation = RoutingRecommendation(
            recommendation_id=recommendation_id,
            batch_key="|".join(sorted(order_ids)),
            status=self._routing_status_for_candidates(candidates, error_message),
            created_at=_utc_now(),
            created_by=user.user_id,
            order_ids=tuple(order_ids),
            objective_priority=("on_time_delivery", "cost"),
            ai_provider=ai_provider,
            model_version=model_version,
            prompt_version=prompt_version,
            dynamic_snapshot=dynamic_snapshot,
            baseline_summary=baseline_summary or {},
            candidates=list(candidates),
            error_message=error_message,
        )
        self.routing_recommendations[recommendation.recommendation_id] = recommendation
        self._record_audit(
            "routing_recommendation",
            recommendation.recommendation_id,
            "generated",
            user.user_id,
            {
                "order_ids": list(recommendation.order_ids),
                "candidate_count": len(recommendation.candidates),
                "status": recommendation.status.value,
                "ai_provider": ai_provider,
                "model_version": model_version,
                "prompt_version": prompt_version,
                "dynamic_snapshot_id": dynamic_snapshot.snapshot_id,
            },
        )
        return recommendation

    @_mutation_boundary
    def decide_routing_recommendation(
        self,
        user: UserContext,
        recommendation_id: str,
        *,
        action: RoutingDecisionAction,
        selected_candidate_id: str | None = None,
        note: str | None = None,
        override_payload: dict[str, Any] | None = None,
    ) -> RoutingRecommendation:
        self._require_permission(
            user,
            "decide_routing_recommendation",
            "routing_recommendation",
            recommendation_id,
        )
        recommendation = self.routing_recommendations.get(recommendation_id)
        if recommendation is None:
            raise NotFoundError(f"routing recommendation {recommendation_id} not found")
        self._require_recommendation_scope(user, recommendation, "decide_routing_recommendation")

        candidate_map = {candidate.candidate_id: candidate for candidate in recommendation.candidates}
        candidate: RoutingCandidate | None = None
        if action is RoutingDecisionAction.ACCEPT:
            if not selected_candidate_id:
                raise ValidationError("selected candidate is required for accept")
            candidate = candidate_map.get(selected_candidate_id)
            if candidate is None:
                raise NotFoundError(f"routing candidate {selected_candidate_id} not found")
            if candidate.status is not RoutingCandidateStatus.VALID:
                raise ValidationError("cannot accept an invalid routing candidate")
            recommendation.selected_candidate_id = selected_candidate_id
        elif action is RoutingDecisionAction.REJECT:
            recommendation.selected_candidate_id = None
        else:
            if not note and not override_payload:
                raise ValidationError("override requires a note or override payload")
            recommendation.selected_candidate_id = selected_candidate_id

        if action is RoutingDecisionAction.ACCEPT:
            assert candidate is not None
            execution_document = self._create_execution_document_from_candidate(
                user=user,
                recommendation=recommendation,
                candidate=candidate,
                note=note,
            )
            recommendation.execution_document_id = execution_document.execution_document_id

        decision = RoutingDecision(
            action=action,
            actor_id=user.user_id,
            at=_utc_now(),
            selected_candidate_id=selected_candidate_id,
            note=note,
            override_payload=override_payload,
        )
        recommendation.decisions.append(decision)
        self._record_audit(
            "routing_recommendation",
            recommendation.recommendation_id,
            action.value,
            user.user_id,
            {
                "selected_candidate_id": selected_candidate_id,
                "execution_document_id": recommendation.execution_document_id,
                "note": note,
                "override_payload": override_payload,
                "decision_count": len(recommendation.decisions),
            },
        )
        return recommendation
