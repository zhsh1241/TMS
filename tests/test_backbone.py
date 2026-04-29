from __future__ import annotations

import gc
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest

PROJECT_ROOT = os.path.dirname(os.path.dirname(__file__))
SRC_ROOT = os.path.join(PROJECT_ROOT, "src")
if SRC_ROOT not in sys.path:
    sys.path.insert(0, SRC_ROOT)

from gtms_backbone import (
    ApprovalAction,
    ApprovalStatus,
    AsyncJobStatus,
    AuthorizationError,
    BackboneService,
    ConflictError,
    ContractReference,
    FileKind,
    FileRecordStatus,
    InvoiceInput,
    LoadingRateStatus,
    OrderInput,
    Role,
    SupplierReference,
    ToleranceDecisionStatus,
    ToleranceRule,
    ToleranceScope,
    ToleranceType,
    UserContext,
    ValidationError,
)
from gtms_backbone.persistence import CURRENT_SCHEMA_VERSION


class BackboneFixture(unittest.TestCase):
    def setUp(self) -> None:
        self.service = BackboneService()
        self.contract = ContractReference(
            contract_id="CTR-001",
            version=3,
            route_id="ROUTE-001",
            supplier_id="SUP-001",
            plant_id="PLANT-001",
            business_unit="BU-001",
            effective_date="2026-03-01",
            currency_basis="USD",
            rate_basis="per_trip",
        )
        self.supplier = SupplierReference(
            supplier_id="SUP-001",
            version=7,
            effective_date="2026-02-15",
            quality_status="approved",
            default_currency="USD",
        )
        self.service.register_contract_reference(self.contract)
        self.service.register_supplier_reference(self.supplier)
        self.service.register_tolerance_rule(
            ToleranceRule(
                rule_id="TOL-ROUTE",
                scope=ToleranceScope.ROUTE,
                scope_value="ROUTE-001",
                tolerance_type=ToleranceType.PERCENTAGE,
                threshold_value=10,
                priority=1,
            )
        )
        self.planner = UserContext(
            user_id="planner-1",
            role=Role.LOGISTICS_PLANNER,
            allowed_plants=frozenset({"PLANT-001"}),
            allowed_suppliers=frozenset({"SUP-001"}),
            allowed_bu=frozenset({"BU-001"}),
        )
        self.finance = UserContext(
            user_id="finance-1",
            role=Role.FINANCE,
            allowed_plants=frozenset({"PLANT-001"}),
            allowed_suppliers=frozenset({"SUP-001"}),
            allowed_bu=frozenset({"BU-001"}),
            approval_groups=frozenset({"finance"}),
        )
        self.procurement = UserContext(
            user_id="procurement-1",
            role=Role.PROCUREMENT,
            allowed_plants=frozenset({"PLANT-001"}),
            allowed_suppliers=frozenset({"SUP-001"}),
            allowed_bu=frozenset({"BU-001"}),
            approval_groups=frozenset({"procurement"}),
        )
        self.plant_logistics = UserContext(
            user_id="plant-1",
            role=Role.PLANT_LOGISTICS,
            allowed_plants=frozenset({"PLANT-001"}),
            allowed_suppliers=frozenset({"SUP-001"}),
            allowed_bu=frozenset({"BU-001"}),
        )
        self.admin = UserContext(
            user_id="admin-1",
            role=Role.ADMIN,
        )
        for user in (
            self.planner,
            self.finance,
            self.procurement,
            self.plant_logistics,
            self.admin,
        ):
            self.service.register_user_context(user)
        self.order = self.service.create_order(
            self.planner,
            OrderInput(
                order_id="ORD-001",
                trip_no="TRIP-001",
                plant_id="PLANT-001",
                business_unit="BU-001",
                route_id="ROUTE-001",
                supplier_id="SUP-001",
                requested_currency="USD",
                planned_quantity=100,
            ),
            contract_id="CTR-001",
            supplier_id="SUP-001",
        )

    def _audit_actions(self, entity_type: str, entity_id: str) -> list[str]:
        return [
            event.action
            for event in self.service.audit_log
            if event.entity_type == entity_type and event.entity_id == entity_id
        ]

    def _audit_details(self, entity_type: str, entity_id: str, action: str) -> dict[str, object]:
        for event in reversed(self.service.audit_log):
            if (
                event.entity_type == entity_type
                and event.entity_id == entity_id
                and event.action == action
            ):
                return event.detail
        self.fail(f"missing audit event {entity_type}:{entity_id}:{action}")

    def _assert_audit_contains(self, entity_type: str, entity_id: str, action: str) -> None:
        self.assertIn(action, self._audit_actions(entity_type, entity_id))


class BackboneTests(BackboneFixture):
    def _confirm_loading_rate(self, *, confirmed_result: int = 86) -> None:
        file_record, job = self.service.create_file_and_job(
            self.planner,
            kind=FileKind.LOADING_RATE,
            owner_entity_id=self.order.order_id,
            filename="load.png",
            provider="cv-provider",
            callback_key="cb-load-shared",
        )
        record = self.service.begin_loading_rate_record(
            self.order.order_id,
            file_record.file_id,
            job.job_id,
        )
        self.service.complete_loading_rate_job(
            record.record_id,
            ai_result=84,
            callback_key="cb-load-shared",
        )
        self.service.confirm_loading_rate(
            self.planner,
            record.record_id,
            confirmed_result=confirmed_result,
            expected_version=1,
        )

    def test_ts_003_order_creation_persists_reference_snapshot(self) -> None:
        snapshot = self.order.snapshot
        self.assertEqual(snapshot.contract_version, 3)
        self.assertEqual(snapshot.supplier_version, 7)
        self.assertEqual(snapshot.currency_basis, "USD")
        self.assertEqual(self.order.route_id, self.contract.route_id)
        self.assertEqual(self.order.business_unit, self.contract.business_unit)

    def test_ts_001_artifact_completeness(self) -> None:
        required_files = [
            ".omx/plans/prd-gtms-transactional-backbone-mvp.md",
            ".omx/plans/test-spec-gtms-transactional-backbone-mvp.md",
            ".omx/plans/adr-001-state-ownership.md",
            ".omx/plans/adr-002-file-job-lifecycle.md",
            ".omx/plans/adr-003-tolerance-authority.md",
            ".omx/plans/adr-004-approval-routing-authority.md",
        ]
        for path in required_files:
            self.assertTrue(os.path.exists(path), path)

    def test_ts_002_scope_wording_is_approval_ready_only(self) -> None:
        with open(
            ".omx/plans/prd-gtms-transactional-backbone-mvp.md",
            "r",
            encoding="utf-8",
        ) as handle:
            contents = handle.read()
        self.assertIn("approval-ready transactional backbone", contents)
        self.assertIn("This MVP explicitly stops **before** settlement posting", contents)
        self.assertNotIn("settlement-posted MVP", contents)

    def test_ts_004_role_and_data_scope_enforcement_on_order_creation(self) -> None:
        outsider = UserContext(
            user_id="planner-2",
            role=Role.LOGISTICS_PLANNER,
            allowed_plants=frozenset({"PLANT-001"}),
            allowed_suppliers=frozenset({"SUP-001"}),
            allowed_bu=frozenset({"BU-XYZ"}),
        )
        with self.assertRaises(AuthorizationError):
            self.service.create_order(
                outsider,
                OrderInput(
                    order_id="ORD-002",
                    trip_no="TRIP-002",
                    plant_id="PLANT-001",
                    business_unit="BU-001",
                    route_id="ROUTE-001",
                    supplier_id="SUP-001",
                    requested_currency="USD",
                    planned_quantity=10,
                ),
                contract_id="CTR-001",
                supplier_id="SUP-001",
            )
        self._assert_audit_contains("order", "ORD-002", "authorization_denied")

    def test_plant_logistics_can_confirm_loading_rate_but_cannot_create_orders(self) -> None:
        file_record, job = self.service.create_file_and_job(
            self.plant_logistics,
            kind=FileKind.LOADING_RATE,
            owner_entity_id=self.order.order_id,
            filename="plant-load.png",
            provider="cv-provider",
            callback_key="cb-plant-load",
        )
        record = self.service.begin_loading_rate_record(
            self.order.order_id,
            file_record.file_id,
            job.job_id,
        )
        self.service.complete_loading_rate_job(
            record.record_id,
            ai_result=88,
            callback_key="cb-plant-load",
        )
        confirmed = self.service.confirm_loading_rate(
            self.plant_logistics,
            record.record_id,
            confirmed_result=90,
            expected_version=1,
        )
        self.assertEqual(confirmed.confirmed_by, "plant-1")
        with self.assertRaises(AuthorizationError):
            self.service.create_order(
                self.plant_logistics,
                OrderInput(
                    order_id="ORD-PLANT",
                    trip_no="TRIP-PLANT",
                    plant_id="PLANT-001",
                    business_unit="BU-001",
                    route_id="ROUTE-001",
                    supplier_id="SUP-001",
                    requested_currency="USD",
                    planned_quantity=10,
                ),
                contract_id="CTR-001",
                supplier_id="SUP-001",
            )

    def test_admin_can_override_current_owner_constraint(self) -> None:
        approval = self._prepare_approval("INV-ADMIN", 111.0)
        transferred = self.service.decide_approval(
            self.finance,
            approval.approval_id,
            action=ApprovalAction.TRANSFER,
            expected_version=1,
            transfer_to="procurement-1",
            note="Need procurement review",
        )
        approved = self.service.decide_approval(
            self.admin,
            transferred.approval_id,
            action=ApprovalAction.APPROVE,
            expected_version=2,
            note="Admin override",
        )
        self.assertEqual(approved.status, ApprovalStatus.APPROVED)
        self.assertEqual(approved.history[-1].actor_id, "admin-1")

    def test_ts_005_file_upload_creates_file_and_async_job(self) -> None:
        first_file, first_job = self.service.create_file_and_job(
            self.planner,
            kind=FileKind.LOADING_RATE,
            owner_entity_id=self.order.order_id,
            filename="load.png",
            provider="cv-provider",
            callback_key="cb-load-1",
        )
        second_file, second_job = self.service.create_file_and_job(
            self.planner,
            kind=FileKind.LOADING_RATE,
            owner_entity_id=self.order.order_id,
            filename="load.png",
            provider="cv-provider",
            callback_key="cb-load-1",
        )
        self.assertEqual(first_file.file_id, second_file.file_id)
        self.assertEqual(first_job.job_id, second_job.job_id)
        self.assertEqual(first_file.status, FileRecordStatus.STORED)
        self.assertEqual(first_job.status, AsyncJobStatus.QUEUED)
        self._assert_audit_contains("file", first_file.file_id, "upload_reused")

    def test_ts_006_loading_rate_recognize_then_confirm(self) -> None:
        file_record, job = self.service.create_file_and_job(
            self.planner,
            kind=FileKind.LOADING_RATE,
            owner_entity_id=self.order.order_id,
            filename="load.png",
            provider="cv-provider",
            callback_key="cb-load-2",
        )
        record = self.service.begin_loading_rate_record(
            self.order.order_id,
            file_record.file_id,
            job.job_id,
        )
        self.assertEqual(file_record.status, FileRecordStatus.LINKED)
        self.assertEqual(job.status, AsyncJobStatus.PROCESSING)
        record = self.service.complete_loading_rate_job(
            record.record_id,
            ai_result=84,
            callback_key="cb-load-2",
        )
        self.assertEqual(job.status, AsyncJobStatus.SUCCEEDED)
        self.assertEqual(record.ai_result, 84)
        confirmed = self.service.confirm_loading_rate(
            self.planner,
            record.record_id,
            confirmed_result=86,
            expected_version=1,
        )
        self.assertEqual(confirmed.confirmed_result, 86)
        self.assertIsNotNone(confirmed.recognized_at)
        self.assertIsNotNone(confirmed.confirmed_at)
        self.assertEqual(
            [entry.status for entry in confirmed.history],
            [
                LoadingRateStatus.PROCESSING,
                LoadingRateStatus.RECOGNIZED,
                LoadingRateStatus.CONFIRMED,
            ],
        )
        self.assertEqual(confirmed.history[-1].actor_id, "planner-1")
        self.assertEqual(
            self.service.orders[self.order.order_id].status.value,
            "loading_confirmed",
        )

    def test_invoice_requires_loading_rate_confirmation_first(self) -> None:
        file_record, job = self.service.create_file_and_job(
            self.finance,
            kind=FileKind.INVOICE,
            owner_entity_id=self.order.order_id,
            filename="invoice.pdf",
            provider="ocr-provider",
            callback_key="cb-invoice-precheck",
        )
        with self.assertRaises(ValidationError):
            self.service.begin_invoice(
                InvoiceInput(
                    invoice_id="INV-PRECHECK",
                    order_id=self.order.order_id,
                    amount_total=105.0,
                    currency="USD",
                ),
                file_record.file_id,
                job.job_id,
            )

    def test_ts_007_invoice_parse_and_match_uses_reference_context(self) -> None:
        self._confirm_loading_rate()
        file_record, job = self.service.create_file_and_job(
            self.finance,
            kind=FileKind.INVOICE,
            owner_entity_id=self.order.order_id,
            filename="invoice.pdf",
            provider="ocr-provider",
            callback_key="cb-invoice-1",
        )
        invoice = self.service.begin_invoice(
            InvoiceInput(
                invoice_id="INV-001",
                order_id=self.order.order_id,
                amount_total=105.0,
                currency="USD",
            ),
            file_record.file_id,
            job.job_id,
        )
        self.assertEqual(file_record.status, FileRecordStatus.LINKED)
        self.assertEqual(job.status, AsyncJobStatus.PROCESSING)
        self.service.parse_invoice_job(
            invoice.invoice_id,
            parsed_payload={"invoice_no": "A-1"},
            callback_key="cb-invoice-1",
        )
        matched = self.service.match_invoice(invoice.invoice_id)
        self.assertEqual(matched.match.match_context.route_id, "ROUTE-001")
        self.assertEqual(matched.match.match_context.currency_basis, "USD")

    def test_invoice_match_requires_parse_completion(self) -> None:
        self._confirm_loading_rate()
        file_record, job = self.service.create_file_and_job(
            self.finance,
            kind=FileKind.INVOICE,
            owner_entity_id=self.order.order_id,
            filename="invoice.pdf",
            provider="ocr-provider",
            callback_key="cb-invoice-preparse",
        )
        invoice = self.service.begin_invoice(
            InvoiceInput(
                invoice_id="INV-PREPARSE",
                order_id=self.order.order_id,
                amount_total=105.0,
                currency="USD",
            ),
            file_record.file_id,
            job.job_id,
        )
        with self.assertRaises(ValidationError):
            self.service.match_invoice(invoice.invoice_id)

    def test_ts_008_tolerance_rule_authority_records_rule_hit(self) -> None:
        self._confirm_loading_rate()
        self.service.register_tolerance_rule(
            ToleranceRule(
                rule_id="TOL-GLOBAL",
                scope=ToleranceScope.GLOBAL,
                scope_value="GLOBAL",
                tolerance_type=ToleranceType.FIXED,
                threshold_value=50,
                priority=1,
            )
        )
        file_record, job = self.service.create_file_and_job(
            self.finance,
            kind=FileKind.INVOICE,
            owner_entity_id=self.order.order_id,
            filename="invoice.pdf",
            provider="ocr-provider",
            callback_key="cb-invoice-2",
        )
        invoice = self.service.begin_invoice(
            InvoiceInput(
                invoice_id="INV-002",
                order_id=self.order.order_id,
                amount_total=109.0,
                currency="USD",
            ),
            file_record.file_id,
            job.job_id,
        )
        self.service.parse_invoice_job(
            invoice.invoice_id,
            parsed_payload={"invoice_no": "A-2"},
            callback_key="cb-invoice-2",
        )
        self.service.match_invoice(invoice.invoice_id)
        evaluated = self.service.evaluate_tolerance(invoice.invoice_id)
        self.assertEqual(evaluated.tolerance_decision.rule_id, "TOL-ROUTE")
        self.assertEqual(
            evaluated.tolerance_decision.status,
            ToleranceDecisionStatus.WITHIN_TOLERANCE,
        )
        self.assertEqual(
            evaluated.tolerance_decision.precedence_basis,
            ("route:TOL-ROUTE:p1", "global:TOL-GLOBAL:p1"),
        )
        self.assertEqual(
            evaluated.tolerance_decision.downstream_decision_input,
            {
                "approval_required": True,
                "exception_required": False,
                "matched_rule_id": "TOL-ROUTE",
            },
        )
        self.assertEqual(
            evaluated.tolerance_decision.exception_metadata,
            {"override_applied": False, "exception_reason": None},
        )
        self.assertEqual(
            self._audit_details("invoice", invoice.invoice_id, "tolerance_checked")["precedence_basis"],
            ["route:TOL-ROUTE:p1", "global:TOL-GLOBAL:p1"],
        )

    def test_ts_009_submit_approval_routes_with_snapshot(self) -> None:
        approval = self._prepare_approval("INV-003", 120.0)
        self.assertEqual(approval.route_snapshot.group_key, "finance-approval")
        self.assertEqual(approval.current_owner, "finance-1")
        self.assertEqual(approval.current_step.step_key, "finance-approval:1")
        self.assertEqual(approval.current_step.owner_id, "finance-1")
        self.assertEqual(approval.current_step.status, ApprovalStatus.ROUTED)
        self.assertEqual(approval.current_step.candidate_approvers, approval.route_snapshot.candidate_approvers)
        self.assertIn("procurement-1", approval.route_snapshot.candidate_approvers)

    def test_ts_010_approval_decision_and_transfer_history(self) -> None:
        approval = self._prepare_approval("INV-004", 150.0)
        transferred = self.service.decide_approval(
            self.finance,
            approval.approval_id,
            action=ApprovalAction.TRANSFER,
            expected_version=1,
            transfer_to="procurement-1",
            note="Need procurement review",
        )
        self.assertEqual(transferred.current_owner, "procurement-1")
        self.assertEqual(transferred.current_step.owner_id, "procurement-1")
        self.assertEqual(transferred.history[0].from_owner, "finance-1")
        self.assertEqual(transferred.history[0].to_owner, "procurement-1")
        self.assertEqual(transferred.history[0].status_after, ApprovalStatus.TRANSFERRED)
        finance_peer = UserContext(
            user_id="finance-2",
            role=Role.FINANCE,
            allowed_plants=frozenset({"PLANT-001"}),
            allowed_suppliers=frozenset({"SUP-001"}),
            allowed_bu=frozenset({"BU-001"}),
            approval_groups=frozenset({"finance"}),
        )
        self.service.register_user_context(finance_peer)
        with self.assertRaises(AuthorizationError):
            self.service.decide_approval(
                finance_peer,
                approval.approval_id,
                action=ApprovalAction.TRANSFER,
                expected_version=2,
                transfer_to="finance-1",
                note="Illicit transfer",
            )
        approved = self.service.decide_approval(
            self.procurement,
            approval.approval_id,
            action=ApprovalAction.APPROVE,
            expected_version=2,
            note="Approved",
        )
        self.assertEqual(approved.status.value, "approved")
        self.assertEqual(len(approved.history), 2)
        self.assertEqual(approved.current_step.status, ApprovalStatus.APPROVED)
        self.assertEqual(approved.history[-1].from_owner, "procurement-1")
        self.assertEqual(approved.history[-1].to_owner, "procurement-1")
        self.assertEqual(approved.history[-1].status_after, ApprovalStatus.APPROVED)
        self._assert_audit_contains("approval", approval.approval_id, "authorization_denied")

    def test_approval_terminal_state_blocks_further_actions(self) -> None:
        approval = self._prepare_approval("INV-TERMINAL", 108.0)
        self.service.decide_approval(
            self.finance,
            approval.approval_id,
            action=ApprovalAction.APPROVE,
            expected_version=1,
            note="Approved",
        )
        with self.assertRaises(ConflictError):
            self.service.decide_approval(
                self.finance,
                approval.approval_id,
                action=ApprovalAction.REJECT,
                expected_version=2,
                note="Should not be allowed",
            )
        self._assert_audit_contains("approval", approval.approval_id, "decision_rejected")

    def test_ts_011_async_provider_failure_still_allows_manual_fallback(self) -> None:
        file_record, job = self.service.create_file_and_job(
            self.planner,
            kind=FileKind.LOADING_RATE,
            owner_entity_id=self.order.order_id,
            filename="load.png",
            provider="cv-provider",
            callback_key="cb-load-3",
        )
        record = self.service.begin_loading_rate_record(
            self.order.order_id,
            file_record.file_id,
            job.job_id,
        )
        self.service.fail_job(job.job_id, "provider timeout")
        retried = self.service.retry_job(job.job_id, callback_key="cb-load-3b")
        self.assertEqual(retried.status, AsyncJobStatus.RETRIED)
        fallback = self.service.confirm_loading_rate(
            self.planner,
            record.record_id,
            confirmed_result=75,
            expected_version=1,
        )
        self.assertEqual(record.status, LoadingRateStatus.CONFIRMED)
        self.assertEqual(fallback.confirmed_result, 75)
        self.assertEqual(
            [entry.status for entry in fallback.history[-2:]],
            [LoadingRateStatus.FAILED, LoadingRateStatus.CONFIRMED],
        )
        self._assert_audit_contains("job", job.job_id, "retried")

    def test_ts_012_idempotent_retry_on_callbacks(self) -> None:
        self._confirm_loading_rate()
        file_record, job = self.service.create_file_and_job(
            self.finance,
            kind=FileKind.INVOICE,
            owner_entity_id=self.order.order_id,
            filename="invoice.pdf",
            provider="ocr-provider",
            callback_key="cb-invoice-3",
        )
        invoice = self.service.begin_invoice(
            InvoiceInput(
                invoice_id="INV-005",
                order_id=self.order.order_id,
                amount_total=101.0,
                currency="USD",
            ),
            file_record.file_id,
            job.job_id,
        )
        first = self.service.parse_invoice_job(
            invoice.invoice_id,
            parsed_payload={"invoice_no": "A-3"},
            callback_key="cb-invoice-3",
        )
        second = self.service.parse_invoice_job(
            invoice.invoice_id,
            parsed_payload={"invoice_no": "A-3"},
            callback_key="cb-invoice-3",
        )
        self.assertIs(first, second)
        self._assert_audit_contains("invoice", invoice.invoice_id, "callback_replayed")

    def test_ts_013_optimistic_locking_on_approval_actions(self) -> None:
        approval = self._prepare_approval("INV-006", 140.0)
        self.service.decide_approval(
            self.finance,
            approval.approval_id,
            action=ApprovalAction.REJECT,
            expected_version=1,
            note="Mismatch",
        )
        with self.assertRaises(ConflictError):
            self.service.decide_approval(
                self.finance,
                approval.approval_id,
                action=ApprovalAction.APPROVE,
                expected_version=1,
            )
        self._assert_audit_contains("approval", approval.approval_id, "decision_conflict")

    def test_ts_014_inferred_behavior_is_documented_in_plan(self) -> None:
        with open(
            ".omx/plans/approved-ralplan-gtms-transactional-backbone-mvp.md",
            "r",
            encoding="utf-8",
        ) as handle:
            contents = handle.read()
        self.assertIn("Separate prototype evidence from engineering inference", contents)

    def test_invoice_requires_matching_currency_basis(self) -> None:
        self._confirm_loading_rate()
        file_record, job = self.service.create_file_and_job(
            self.finance,
            kind=FileKind.INVOICE,
            owner_entity_id=self.order.order_id,
            filename="invoice.pdf",
            provider="ocr-provider",
            callback_key="cb-invoice-4",
        )
        invoice = self.service.begin_invoice(
            InvoiceInput(
                invoice_id="INV-007",
                order_id=self.order.order_id,
                amount_total=101.0,
                currency="EUR",
            ),
            file_record.file_id,
            job.job_id,
        )
        self.service.parse_invoice_job(
            invoice.invoice_id,
            parsed_payload={"invoice_no": "A-7"},
            callback_key="cb-invoice-4",
        )
        with self.assertRaises(ValidationError):
            self.service.match_invoice(invoice.invoice_id)

    def _prepare_approval(self, invoice_id: str, amount: float):
        self._confirm_loading_rate()
        file_record, job = self.service.create_file_and_job(
            self.finance,
            kind=FileKind.INVOICE,
            owner_entity_id=self.order.order_id,
            filename=f"{invoice_id}.pdf",
            provider="ocr-provider",
            callback_key=f"cb-{invoice_id}",
        )
        invoice = self.service.begin_invoice(
            InvoiceInput(
                invoice_id=invoice_id,
                order_id=self.order.order_id,
                amount_total=amount,
                currency="USD",
            ),
            file_record.file_id,
            job.job_id,
        )
        self.service.parse_invoice_job(
            invoice.invoice_id,
            parsed_payload={"invoice_no": invoice_id},
            callback_key=f"cb-{invoice_id}",
        )
        self.service.match_invoice(invoice.invoice_id)
        self.service.evaluate_tolerance(invoice.invoice_id)
        return self.service.submit_approval(self.finance, invoice.invoice_id)


class PersistentBackboneTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tempdir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tempdir.name, "backbone.db")

    def tearDown(self) -> None:
        gc.collect()
        self.tempdir.cleanup()

    def _build_service(self) -> BackboneService:
        return BackboneService(db_path=self.db_path)

    def _run_healthcheck_cli(self) -> subprocess.CompletedProcess[str]:
        env = os.environ.copy()
        env["PYTHONPATH"] = SRC_ROOT
        return subprocess.run(
            [sys.executable, "-m", "gtms_backbone", "--verify-persistence", "--db", self.db_path],
            cwd=PROJECT_ROOT,
            env=env,
            text=True,
            capture_output=True,
            check=False,
        )

    def _run_healthcheck_cli_without_pythonpath(self) -> subprocess.CompletedProcess[str]:
        env = os.environ.copy()
        env.pop("PYTHONPATH", None)
        return subprocess.run(
            [sys.executable, "-m", "gtms_backbone", "--verify-persistence", "--db", self.db_path],
            cwd=PROJECT_ROOT,
            env=env,
            text=True,
            capture_output=True,
            check=False,
        )

    def _count_persist_calls(self, service: BackboneService):
        self.assertIsNotNone(service._store)
        original_save_state = service._store.save_state
        calls = {"count": 0}

        def wrapped(state):
            calls["count"] += 1
            return original_save_state(state)

        service._store.save_state = wrapped
        return calls

    def _trace_store_sql(self, service: BackboneService) -> list[str]:
        self.assertIsNotNone(service._store)
        original_connect = service._store._connect
        statements: list[str] = []

        def traced_connect():
            connection = original_connect()
            connection.set_trace_callback(statements.append)
            return connection

        service._store._connect = traced_connect
        return statements

    def _seed_service(self, service: BackboneService) -> tuple[UserContext, UserContext, UserContext]:
        contract = ContractReference(
            contract_id="CTR-001",
            version=3,
            route_id="ROUTE-001",
            supplier_id="SUP-001",
            plant_id="PLANT-001",
            business_unit="BU-001",
            effective_date="2026-03-01",
            currency_basis="USD",
            rate_basis="per_trip",
        )
        supplier = SupplierReference(
            supplier_id="SUP-001",
            version=7,
            effective_date="2026-02-15",
            quality_status="approved",
            default_currency="USD",
        )
        planner = UserContext(
            user_id="planner-1",
            role=Role.LOGISTICS_PLANNER,
            allowed_plants=frozenset({"PLANT-001"}),
            allowed_suppliers=frozenset({"SUP-001"}),
            allowed_bu=frozenset({"BU-001"}),
        )
        finance = UserContext(
            user_id="finance-1",
            role=Role.FINANCE,
            allowed_plants=frozenset({"PLANT-001"}),
            allowed_suppliers=frozenset({"SUP-001"}),
            allowed_bu=frozenset({"BU-001"}),
            approval_groups=frozenset({"finance"}),
        )
        procurement = UserContext(
            user_id="procurement-1",
            role=Role.PROCUREMENT,
            allowed_plants=frozenset({"PLANT-001"}),
            allowed_suppliers=frozenset({"SUP-001"}),
            allowed_bu=frozenset({"BU-001"}),
            approval_groups=frozenset({"procurement"}),
        )
        service.register_contract_reference(contract)
        service.register_supplier_reference(supplier)
        service.register_tolerance_rule(
            ToleranceRule(
                rule_id="TOL-ROUTE",
                scope=ToleranceScope.ROUTE,
                scope_value="ROUTE-001",
                tolerance_type=ToleranceType.PERCENTAGE,
                threshold_value=10,
                priority=1,
            )
        )
        for user in (planner, finance, procurement):
            service.register_user_context(user)
        return planner, finance, procurement

    def test_sqlite_persistence_survives_restart_for_upload_idempotency(self) -> None:
        service = self._build_service()
        planner, _, _ = self._seed_service(service)
        order = service.create_order(
            planner,
            OrderInput(
                order_id="ORD-001",
                trip_no="TRIP-001",
                plant_id="PLANT-001",
                business_unit="BU-001",
                route_id="ROUTE-001",
                supplier_id="SUP-001",
                requested_currency="USD",
                planned_quantity=100,
            ),
            contract_id="CTR-001",
            supplier_id="SUP-001",
        )
        first_file, first_job = service.create_file_and_job(
            planner,
            kind=FileKind.LOADING_RATE,
            owner_entity_id=order.order_id,
            filename="load.png",
            provider="cv-provider",
            callback_key="cb-load-1",
        )

        reloaded = self._build_service()
        self.assertIn(order.order_id, reloaded.orders)
        self.assertGreater(len(reloaded.audit_log), 0)
        second_file, second_job = reloaded.create_file_and_job(
            planner,
            kind=FileKind.LOADING_RATE,
            owner_entity_id=order.order_id,
            filename="load.png",
            provider="cv-provider",
            callback_key="cb-load-1",
        )
        self.assertEqual(first_file.file_id, second_file.file_id)
        self.assertEqual(first_job.job_id, second_job.job_id)

    def test_nested_mutation_batches_persistence_for_file_upload(self) -> None:
        service = self._build_service()
        planner, _, _ = self._seed_service(service)
        order = service.create_order(
            planner,
            OrderInput(
                order_id="ORD-001",
                trip_no="TRIP-001",
                plant_id="PLANT-001",
                business_unit="BU-001",
                route_id="ROUTE-001",
                supplier_id="SUP-001",
                requested_currency="USD",
                planned_quantity=100,
            ),
            contract_id="CTR-001",
            supplier_id="SUP-001",
        )
        calls = self._count_persist_calls(service)
        service.create_file_and_job(
            planner,
            kind=FileKind.LOADING_RATE,
            owner_entity_id=order.order_id,
            filename="load.png",
            provider="cv-provider",
            callback_key="cb-load-batch",
        )
        self.assertEqual(calls["count"], 1)

    def test_nested_mutation_batches_persistence_for_loading_rate_completion(self) -> None:
        service = self._build_service()
        planner, _, _ = self._seed_service(service)
        order = service.create_order(
            planner,
            OrderInput(
                order_id="ORD-001",
                trip_no="TRIP-001",
                plant_id="PLANT-001",
                business_unit="BU-001",
                route_id="ROUTE-001",
                supplier_id="SUP-001",
                requested_currency="USD",
                planned_quantity=100,
            ),
            contract_id="CTR-001",
            supplier_id="SUP-001",
        )
        file_record, job = service.create_file_and_job(
            planner,
            kind=FileKind.LOADING_RATE,
            owner_entity_id=order.order_id,
            filename="load.png",
            provider="cv-provider",
            callback_key="cb-load-batch-2",
        )
        record = service.begin_loading_rate_record(order.order_id, file_record.file_id, job.job_id)
        calls = self._count_persist_calls(service)
        service.complete_loading_rate_job(
            record.record_id,
            ai_result=84,
            callback_key="cb-load-batch-2",
        )
        self.assertEqual(calls["count"], 1)

    def test_save_state_avoids_whole_table_deletes_for_file_upload(self) -> None:
        service = self._build_service()
        planner, _, _ = self._seed_service(service)
        order = service.create_order(
            planner,
            OrderInput(
                order_id="ORD-001",
                trip_no="TRIP-001",
                plant_id="PLANT-001",
                business_unit="BU-001",
                route_id="ROUTE-001",
                supplier_id="SUP-001",
                requested_currency="USD",
                planned_quantity=100,
            ),
            contract_id="CTR-001",
            supplier_id="SUP-001",
        )
        statements = self._trace_store_sql(service)
        service.create_file_and_job(
            planner,
            kind=FileKind.LOADING_RATE,
            owner_entity_id=order.order_id,
            filename="load.png",
            provider="cv-provider",
            callback_key="cb-load-upsert",
        )
        normalized_table_deletes = [
            statement
            for statement in statements
            if statement.strip()
            in {
                "DELETE FROM orders",
                "DELETE FROM files",
                "DELETE FROM jobs",
                "DELETE FROM loading_rates",
                "DELETE FROM invoices",
                "DELETE FROM approvals",
                "DELETE FROM contracts",
                "DELETE FROM suppliers",
                "DELETE FROM tolerance_rules",
                "DELETE FROM users",
                "DELETE FROM audit_events",
            }
        ]
        self.assertEqual(normalized_table_deletes, [])

    def test_save_state_avoids_whole_table_deletes_for_approval_mutation(self) -> None:
        service = self._build_service()
        planner, finance, procurement = self._seed_service(service)
        order = service.create_order(
            planner,
            OrderInput(
                order_id="ORD-001",
                trip_no="TRIP-001",
                plant_id="PLANT-001",
                business_unit="BU-001",
                route_id="ROUTE-001",
                supplier_id="SUP-001",
                requested_currency="USD",
                planned_quantity=100,
            ),
            contract_id="CTR-001",
            supplier_id="SUP-001",
        )
        load_file, load_job = service.create_file_and_job(
            planner,
            kind=FileKind.LOADING_RATE,
            owner_entity_id=order.order_id,
            filename="load.png",
            provider="cv-provider",
            callback_key="cb-load-approval",
        )
        record = service.begin_loading_rate_record(order.order_id, load_file.file_id, load_job.job_id)
        service.complete_loading_rate_job(record.record_id, ai_result=84, callback_key="cb-load-approval")
        service.confirm_loading_rate(planner, record.record_id, confirmed_result=86, expected_version=1)
        file_record, job = service.create_file_and_job(
            finance,
            kind=FileKind.INVOICE,
            owner_entity_id=order.order_id,
            filename="invoice.pdf",
            provider="ocr-provider",
            callback_key="cb-invoice-upsert",
        )
        invoice = service.begin_invoice(
            InvoiceInput(
                invoice_id="INV-001",
                order_id=order.order_id,
                amount_total=109.0,
                currency="USD",
            ),
            file_record.file_id,
            job.job_id,
        )
        service.parse_invoice_job(
            invoice.invoice_id,
            parsed_payload={"invoice_no": "A-1"},
            callback_key="cb-invoice-upsert",
        )
        service.match_invoice(invoice.invoice_id)
        service.evaluate_tolerance(invoice.invoice_id)
        approval = service.submit_approval(finance, invoice.invoice_id)
        statements = self._trace_store_sql(service)
        service.decide_approval(
            finance,
            approval.approval_id,
            action=ApprovalAction.TRANSFER,
            expected_version=1,
            transfer_to="procurement-1",
            note="Need procurement review",
        )
        normalized_table_deletes = [
            statement
            for statement in statements
            if statement.strip()
            in {
                "DELETE FROM orders",
                "DELETE FROM files",
                "DELETE FROM jobs",
                "DELETE FROM loading_rates",
                "DELETE FROM invoices",
                "DELETE FROM approvals",
                "DELETE FROM approval_history",
                "DELETE FROM contracts",
                "DELETE FROM suppliers",
                "DELETE FROM tolerance_rules",
                "DELETE FROM users",
                "DELETE FROM audit_events",
            }
        ]
        self.assertEqual(normalized_table_deletes, [])

    def test_file_upload_persistence_skips_unchanged_tables(self) -> None:
        service = self._build_service()
        planner, _, _ = self._seed_service(service)
        order = service.create_order(
            planner,
            OrderInput(
                order_id="ORD-001",
                trip_no="TRIP-001",
                plant_id="PLANT-001",
                business_unit="BU-001",
                route_id="ROUTE-001",
                supplier_id="SUP-001",
                requested_currency="USD",
                planned_quantity=100,
            ),
            contract_id="CTR-001",
            supplier_id="SUP-001",
        )
        statements = self._trace_store_sql(service)
        service.create_file_and_job(
            planner,
            kind=FileKind.LOADING_RATE,
            owner_entity_id=order.order_id,
            filename="load.png",
            provider="cv-provider",
            callback_key="cb-load-skip-unchanged",
        )
        unexpected_writes = [
            statement
            for statement in statements
            if statement.startswith(
                (
                    "INSERT INTO orders ",
                    "DELETE FROM orders",
                    "UPDATE orders ",
                    "INSERT INTO loading_rates ",
                    "DELETE FROM loading_rates",
                    "UPDATE loading_rates ",
                    "INSERT INTO loading_rate_history ",
                    "DELETE FROM loading_rate_history",
                    "UPDATE loading_rate_history ",
                    "INSERT INTO invoices ",
                    "DELETE FROM invoices",
                    "UPDATE invoices ",
                    "INSERT INTO approvals ",
                    "DELETE FROM approvals",
                    "UPDATE approvals ",
                    "INSERT INTO approval_history ",
                    "DELETE FROM approval_history",
                    "UPDATE approval_history ",
                    "INSERT INTO contracts ",
                    "DELETE FROM contracts",
                    "UPDATE contracts ",
                    "INSERT INTO suppliers ",
                    "DELETE FROM suppliers",
                    "UPDATE suppliers ",
                    "INSERT INTO tolerance_rules ",
                    "DELETE FROM tolerance_rules",
                    "UPDATE tolerance_rules ",
                    "INSERT INTO users ",
                    "DELETE FROM users",
                    "UPDATE users ",
                )
            )
        ]
        self.assertEqual(unexpected_writes, [])

    def test_approval_mutation_persistence_skips_unchanged_tables(self) -> None:
        service = self._build_service()
        planner, finance, procurement = self._seed_service(service)
        order = service.create_order(
            planner,
            OrderInput(
                order_id="ORD-001",
                trip_no="TRIP-001",
                plant_id="PLANT-001",
                business_unit="BU-001",
                route_id="ROUTE-001",
                supplier_id="SUP-001",
                requested_currency="USD",
                planned_quantity=100,
            ),
            contract_id="CTR-001",
            supplier_id="SUP-001",
        )
        load_file, load_job = service.create_file_and_job(
            planner,
            kind=FileKind.LOADING_RATE,
            owner_entity_id=order.order_id,
            filename="load.png",
            provider="cv-provider",
            callback_key="cb-load-skip-approval",
        )
        record = service.begin_loading_rate_record(order.order_id, load_file.file_id, load_job.job_id)
        service.complete_loading_rate_job(record.record_id, ai_result=84, callback_key="cb-load-skip-approval")
        service.confirm_loading_rate(planner, record.record_id, confirmed_result=86, expected_version=1)
        file_record, job = service.create_file_and_job(
            finance,
            kind=FileKind.INVOICE,
            owner_entity_id=order.order_id,
            filename="invoice.pdf",
            provider="ocr-provider",
            callback_key="cb-invoice-skip-approval",
        )
        invoice = service.begin_invoice(
            InvoiceInput(
                invoice_id="INV-001",
                order_id=order.order_id,
                amount_total=109.0,
                currency="USD",
            ),
            file_record.file_id,
            job.job_id,
        )
        service.parse_invoice_job(
            invoice.invoice_id,
            parsed_payload={"invoice_no": "A-1"},
            callback_key="cb-invoice-skip-approval",
        )
        service.match_invoice(invoice.invoice_id)
        service.evaluate_tolerance(invoice.invoice_id)
        approval = service.submit_approval(finance, invoice.invoice_id)
        statements = self._trace_store_sql(service)
        service.decide_approval(
            finance,
            approval.approval_id,
            action=ApprovalAction.TRANSFER,
            expected_version=1,
            transfer_to="procurement-1",
            note="Need procurement review",
        )
        unexpected_writes = [
            statement
            for statement in statements
            if statement.startswith(
                (
                    "INSERT INTO orders ",
                    "DELETE FROM orders",
                    "UPDATE orders ",
                    "INSERT INTO files ",
                    "DELETE FROM files",
                    "UPDATE files ",
                    "INSERT INTO jobs ",
                    "DELETE FROM jobs",
                    "UPDATE jobs ",
                    "INSERT INTO loading_rates ",
                    "DELETE FROM loading_rates",
                    "UPDATE loading_rates ",
                    "INSERT INTO loading_rate_history ",
                    "DELETE FROM loading_rate_history",
                    "UPDATE loading_rate_history ",
                    "INSERT INTO invoices ",
                    "DELETE FROM invoices",
                    "UPDATE invoices ",
                    "INSERT INTO contracts ",
                    "DELETE FROM contracts",
                    "UPDATE contracts ",
                    "INSERT INTO suppliers ",
                    "DELETE FROM suppliers",
                    "UPDATE suppliers ",
                    "INSERT INTO tolerance_rules ",
                    "DELETE FROM tolerance_rules",
                    "UPDATE tolerance_rules ",
                    "INSERT INTO users ",
                    "DELETE FROM users",
                    "UPDATE users ",
                )
            )
        ]
        self.assertEqual(unexpected_writes, [])

    def test_sqlite_store_connections_enable_foreign_keys(self) -> None:
        service = self._build_service()
        self.assertIsNotNone(service._store)
        connection = service._store._connect()
        try:
            row = connection.execute("PRAGMA foreign_keys").fetchone()
        finally:
            connection.close()
        self.assertEqual(row[0], 1)

    def test_sqlite_enforces_foreign_keys_for_workflow_tables(self) -> None:
        service = self._build_service()
        planner, _, _ = self._seed_service(service)
        order = service.create_order(
            planner,
            OrderInput(
                order_id="ORD-001",
                trip_no="TRIP-001",
                plant_id="PLANT-001",
                business_unit="BU-001",
                route_id="ROUTE-001",
                supplier_id="SUP-001",
                requested_currency="USD",
                planned_quantity=100,
            ),
            contract_id="CTR-001",
            supplier_id="SUP-001",
        )
        self.assertEqual(order.order_id, "ORD-001")
        self.assertIsNotNone(service._store)
        connection = service._store._connect()
        try:
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute(
                    """
                    INSERT INTO jobs (
                        job_id, file_id, status, provider, callback_key, idempotency_key,
                        last_result_hash, attempt_count
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        "JOB-BOGUS",
                        "FIL-BOGUS",
                        "queued",
                        "ocr-provider",
                        "cb-bogus",
                        None,
                        None,
                        1,
                    ),
                )
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute(
                    """
                    INSERT INTO approvals (
                        approval_id, invoice_id, status, route_group_key, route_data_scope_basis,
                        route_candidate_approvers, current_step_key, current_step_group_key,
                        current_step_owner_id, current_step_candidate_approvers, current_step_status,
                        current_step_entered_at, current_owner, version
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        "APR-BOGUS",
                        "INV-BOGUS",
                        "routed",
                        "finance-approval",
                        "PLANT-001|BU-001|SUP-001",
                        json.dumps(["finance-1"]),
                        "finance-approval:1",
                        "finance-approval",
                        "finance-1",
                        json.dumps(["finance-1"]),
                        "routed",
                        "2026-04-08T00:00:00+00:00",
                        "finance-1",
                        1,
                    ),
                )
        finally:
            connection.close()

    def test_sqlite_enforces_unique_file_idempotency_key(self) -> None:
        service = self._build_service()
        planner, _, _ = self._seed_service(service)
        order = service.create_order(
            planner,
            OrderInput(
                order_id="ORD-001",
                trip_no="TRIP-001",
                plant_id="PLANT-001",
                business_unit="BU-001",
                route_id="ROUTE-001",
                supplier_id="SUP-001",
                requested_currency="USD",
                planned_quantity=100,
            ),
            contract_id="CTR-001",
            supplier_id="SUP-001",
        )
        file_record, _ = service.create_file_and_job(
            planner,
            kind=FileKind.LOADING_RATE,
            owner_entity_id=order.order_id,
            filename="load.png",
            provider="cv-provider",
            callback_key="cb-uniq",
        )
        self.assertIsNotNone(service._store)
        connection = service._store._connect()
        try:
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute(
                    """
                    INSERT INTO files (
                        file_id, kind, owner_entity_id, filename, storage_key, status, idempotency_key
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        "FIL-DUP",
                        "loading_rate",
                        order.order_id,
                        "other-load.png",
                        "loading_rate/other-load.png",
                        "uploaded",
                        file_record.idempotency_key,
                    ),
                )
        finally:
            connection.close()

    def test_sqlite_enforces_positive_job_attempt_count(self) -> None:
        service = self._build_service()
        planner, _, _ = self._seed_service(service)
        order = service.create_order(
            planner,
            OrderInput(
                order_id="ORD-001",
                trip_no="TRIP-001",
                plant_id="PLANT-001",
                business_unit="BU-001",
                route_id="ROUTE-001",
                supplier_id="SUP-001",
                requested_currency="USD",
                planned_quantity=100,
            ),
            contract_id="CTR-001",
            supplier_id="SUP-001",
        )
        file_record, _ = service.create_file_and_job(
            planner,
            kind=FileKind.LOADING_RATE,
            owner_entity_id=order.order_id,
            filename="load.png",
            provider="cv-provider",
            callback_key="cb-check",
        )
        self.assertIsNotNone(service._store)
        connection = service._store._connect()
        try:
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute(
                    """
                    INSERT INTO jobs (
                        job_id, file_id, status, provider, callback_key, idempotency_key,
                        last_result_hash, attempt_count
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        "JOB-CHECK",
                        file_record.file_id,
                        "queued",
                        "ocr-provider",
                        "cb-check-invalid",
                        None,
                        None,
                        0,
                    ),
                )
        finally:
            connection.close()

    def test_sqlite_prevents_audit_event_updates_and_deletes(self) -> None:
        service = self._build_service()
        planner, _, _ = self._seed_service(service)
        service.create_order(
            planner,
            OrderInput(
                order_id="ORD-001",
                trip_no="TRIP-001",
                plant_id="PLANT-001",
                business_unit="BU-001",
                route_id="ROUTE-001",
                supplier_id="SUP-001",
                requested_currency="USD",
                planned_quantity=100,
            ),
            contract_id="CTR-001",
            supplier_id="SUP-001",
        )
        self.assertIsNotNone(service._store)
        connection = service._store._connect()
        try:
            event_id = connection.execute(
                "SELECT event_id FROM audit_events ORDER BY event_id LIMIT 1"
            ).fetchone()[0]
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute(
                    "UPDATE audit_events SET action = 'tampered' WHERE event_id = ?",
                    (event_id,),
                )
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute(
                    "DELETE FROM audit_events WHERE event_id = ?",
                    (event_id,),
                )
        finally:
            connection.close()

    def test_sqlite_enforces_nonnegative_invoice_amount(self) -> None:
        service = self._build_service()
        planner, _, _ = self._seed_service(service)
        order = service.create_order(
            planner,
            OrderInput(
                order_id="ORD-001",
                trip_no="TRIP-001",
                plant_id="PLANT-001",
                business_unit="BU-001",
                route_id="ROUTE-001",
                supplier_id="SUP-001",
                requested_currency="USD",
                planned_quantity=100,
            ),
            contract_id="CTR-001",
            supplier_id="SUP-001",
        )
        file_record, job = service.create_file_and_job(
            planner,
            kind=FileKind.LOADING_RATE,
            owner_entity_id=order.order_id,
            filename="load.png",
            provider="cv-provider",
            callback_key="cb-invoice-check",
        )
        self.assertIsNotNone(service._store)
        connection = service._store._connect()
        try:
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute(
                    """
                    INSERT INTO invoices (
                        invoice_id, order_id, amount_total, currency, file_id, job_id, status,
                        parsed_payload_json, match_json, tolerance_json, version
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        "INV-NEG",
                        order.order_id,
                        -1.0,
                        "USD",
                        file_record.file_id,
                        job.job_id,
                        "uploaded",
                        None,
                        None,
                        None,
                        1,
                    ),
                )
        finally:
            connection.close()

    def test_sqlite_enforces_positive_order_quantity(self) -> None:
        service = self._build_service()
        planner, _, _ = self._seed_service(service)
        service.create_order(
            planner,
            OrderInput(
                order_id="ORD-001",
                trip_no="TRIP-001",
                plant_id="PLANT-001",
                business_unit="BU-001",
                route_id="ROUTE-001",
                supplier_id="SUP-001",
                requested_currency="USD",
                planned_quantity=100,
            ),
            contract_id="CTR-001",
            supplier_id="SUP-001",
        )
        self.assertIsNotNone(service._store)
        connection = service._store._connect()
        try:
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute(
                    """
                    INSERT INTO orders (
                        order_id, trip_no, plant_id, business_unit, route_id, supplier_id,
                        requested_currency, planned_quantity, status, audit_version,
                        snapshot_contract_id, snapshot_contract_version, snapshot_contract_effective_date,
                        snapshot_supplier_id, snapshot_supplier_version, snapshot_supplier_effective_date,
                        snapshot_currency_basis, snapshot_rate_basis, snapshot_route_id,
                        snapshot_plant_id, snapshot_business_unit
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        "ORD-BAD",
                        "TRIP-BAD",
                        "PLANT-001",
                        "BU-001",
                        "ROUTE-001",
                        "SUP-001",
                        "USD",
                        0,
                        "created",
                        1,
                        "CTR-001",
                        3,
                        "2026-03-01",
                        "SUP-001",
                        7,
                        "2026-02-15",
                        "USD",
                        "per_trip",
                        "ROUTE-001",
                        "PLANT-001",
                        "BU-001",
                    ),
                )
        finally:
            connection.close()

    def test_sqlite_enforces_valid_approval_status(self) -> None:
        service = self._build_service()
        planner, finance, _ = self._seed_service(service)
        order = service.create_order(
            planner,
            OrderInput(
                order_id="ORD-001",
                trip_no="TRIP-001",
                plant_id="PLANT-001",
                business_unit="BU-001",
                route_id="ROUTE-001",
                supplier_id="SUP-001",
                requested_currency="USD",
                planned_quantity=100,
            ),
            contract_id="CTR-001",
            supplier_id="SUP-001",
        )
        load_file, load_job = service.create_file_and_job(
            planner,
            kind=FileKind.LOADING_RATE,
            owner_entity_id=order.order_id,
            filename="load.png",
            provider="cv-provider",
            callback_key="cb-approval-check",
        )
        record = service.begin_loading_rate_record(order.order_id, load_file.file_id, load_job.job_id)
        service.complete_loading_rate_job(record.record_id, ai_result=84, callback_key="cb-approval-check")
        service.confirm_loading_rate(planner, record.record_id, confirmed_result=86, expected_version=1)
        file_record, job = service.create_file_and_job(
            finance,
            kind=FileKind.INVOICE,
            owner_entity_id=order.order_id,
            filename="invoice.pdf",
            provider="ocr-provider",
            callback_key="cb-approval-check-invoice",
        )
        invoice = service.begin_invoice(
            InvoiceInput(
                invoice_id="INV-001",
                order_id=order.order_id,
                amount_total=109.0,
                currency="USD",
            ),
            file_record.file_id,
            job.job_id,
        )
        service.parse_invoice_job(
            invoice.invoice_id,
            parsed_payload={"invoice_no": "A-1"},
            callback_key="cb-approval-check-invoice",
        )
        service.match_invoice(invoice.invoice_id)
        service.evaluate_tolerance(invoice.invoice_id)
        self.assertIsNotNone(service._store)
        connection = service._store._connect()
        try:
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute(
                    """
                    INSERT INTO approvals (
                        approval_id, invoice_id, status, route_group_key, route_data_scope_basis,
                        route_candidate_approvers, current_step_key, current_step_group_key,
                        current_step_owner_id, current_step_candidate_approvers, current_step_status,
                        current_step_entered_at, current_owner, version
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        "APR-BAD",
                        invoice.invoice_id,
                        "broken",
                        "finance-approval",
                        "PLANT-001|BU-001|SUP-001",
                        json.dumps(["finance-1"]),
                        "finance-approval:1",
                        "finance-approval",
                        "finance-1",
                        json.dumps(["finance-1"]),
                        "broken",
                        "2026-04-08T00:00:00+00:00",
                        "finance-1",
                        1,
                    ),
                )
        finally:
            connection.close()

    def test_sqlite_enforces_valid_user_role_and_tolerance_values(self) -> None:
        service = self._build_service()
        planner, _, _ = self._seed_service(service)
        service.create_order(
            planner,
            OrderInput(
                order_id="ORD-001",
                trip_no="TRIP-001",
                plant_id="PLANT-001",
                business_unit="BU-001",
                route_id="ROUTE-001",
                supplier_id="SUP-001",
                requested_currency="USD",
                planned_quantity=100,
            ),
            contract_id="CTR-001",
            supplier_id="SUP-001",
        )
        self.assertIsNotNone(service._store)
        connection = service._store._connect()
        try:
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute(
                    """
                    INSERT INTO users (
                        user_id, role, allowed_plants_json, allowed_suppliers_json,
                        allowed_bu_json, approval_groups_json
                    ) VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        "user-bad",
                        "ghost",
                        json.dumps([]),
                        json.dumps([]),
                        json.dumps([]),
                        json.dumps([]),
                    ),
                )
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute(
                    """
                    INSERT INTO tolerance_rules (
                        rule_id, scope, scope_value, tolerance_type, threshold_value, priority
                    ) VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        "TOL-BAD",
                        "route",
                        "ROUTE-001",
                        "percentage",
                        -1.0,
                        0,
                    ),
                )
        finally:
            connection.close()

    def test_sqlite_enforces_valid_loading_rate_status_and_nonnegative_results(self) -> None:
        service = self._build_service()
        planner, _, _ = self._seed_service(service)
        order = service.create_order(
            planner,
            OrderInput(
                order_id="ORD-001",
                trip_no="TRIP-001",
                plant_id="PLANT-001",
                business_unit="BU-001",
                route_id="ROUTE-001",
                supplier_id="SUP-001",
                requested_currency="USD",
                planned_quantity=100,
            ),
            contract_id="CTR-001",
            supplier_id="SUP-001",
        )
        file_record, job = service.create_file_and_job(
            planner,
            kind=FileKind.LOADING_RATE,
            owner_entity_id=order.order_id,
            filename="load.png",
            provider="cv-provider",
            callback_key="cb-loading-check",
        )
        self.assertIsNotNone(service._store)
        connection = service._store._connect()
        try:
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute(
                    """
                    INSERT INTO loading_rates (
                        record_id, order_id, file_id, job_id, status, ai_result, confirmed_result,
                        confirmed_by, recognized_at, confirmed_at, version
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        "LR-BAD-STATUS",
                        order.order_id,
                        file_record.file_id,
                        job.job_id,
                        "broken",
                        1,
                        1,
                        "planner-1",
                        None,
                        None,
                        1,
                    ),
                )
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute(
                    """
                    INSERT INTO loading_rates (
                        record_id, order_id, file_id, job_id, status, ai_result, confirmed_result,
                        confirmed_by, recognized_at, confirmed_at, version
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        "LR-BAD-AMOUNT",
                        order.order_id,
                        file_record.file_id,
                        job.job_id,
                        "confirmed",
                        1,
                        -1,
                        "planner-1",
                        None,
                        None,
                        1,
                    ),
                )
        finally:
            connection.close()

    def test_sqlite_enforces_valid_approval_history_action_and_status_after(self) -> None:
        service = self._build_service()
        planner, finance, _ = self._seed_service(service)
        order = service.create_order(
            planner,
            OrderInput(
                order_id="ORD-001",
                trip_no="TRIP-001",
                plant_id="PLANT-001",
                business_unit="BU-001",
                route_id="ROUTE-001",
                supplier_id="SUP-001",
                requested_currency="USD",
                planned_quantity=100,
            ),
            contract_id="CTR-001",
            supplier_id="SUP-001",
        )
        load_file, load_job = service.create_file_and_job(
            planner,
            kind=FileKind.LOADING_RATE,
            owner_entity_id=order.order_id,
            filename="load.png",
            provider="cv-provider",
            callback_key="cb-approval-history-check",
        )
        record = service.begin_loading_rate_record(order.order_id, load_file.file_id, load_job.job_id)
        service.complete_loading_rate_job(record.record_id, ai_result=84, callback_key="cb-approval-history-check")
        service.confirm_loading_rate(planner, record.record_id, confirmed_result=86, expected_version=1)
        file_record, job = service.create_file_and_job(
            finance,
            kind=FileKind.INVOICE,
            owner_entity_id=order.order_id,
            filename="invoice.pdf",
            provider="ocr-provider",
            callback_key="cb-approval-history-invoice",
        )
        invoice = service.begin_invoice(
            InvoiceInput(
                invoice_id="INV-001",
                order_id=order.order_id,
                amount_total=109.0,
                currency="USD",
            ),
            file_record.file_id,
            job.job_id,
        )
        service.parse_invoice_job(
            invoice.invoice_id,
            parsed_payload={"invoice_no": "A-1"},
            callback_key="cb-approval-history-invoice",
        )
        service.match_invoice(invoice.invoice_id)
        service.evaluate_tolerance(invoice.invoice_id)
        approval = service.submit_approval(finance, invoice.invoice_id)
        self.assertIsNotNone(service._store)
        connection = service._store._connect()
        try:
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute(
                    """
                    INSERT INTO approval_history (
                        approval_id, sequence_no, action, actor_id, at, step_key,
                        status_after, from_owner, to_owner, note
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        approval.approval_id,
                        1,
                        "oops",
                        "finance-1",
                        "2026-04-08T00:00:00+00:00",
                        "finance-approval:1",
                        "routed",
                        "finance-1",
                        "finance-1",
                        None,
                    ),
                )
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute(
                    """
                    INSERT INTO approval_history (
                        approval_id, sequence_no, action, actor_id, at, step_key,
                        status_after, from_owner, to_owner, note
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        approval.approval_id,
                        1,
                        "approve",
                        "finance-1",
                        "2026-04-08T00:00:00+00:00",
                        "finance-approval:1",
                        "broken",
                        "finance-1",
                        "finance-1",
                        None,
                    ),
                )
        finally:
            connection.close()

    def test_sqlite_enforces_valid_loading_rate_history_rows(self) -> None:
        service = self._build_service()
        planner, _, _ = self._seed_service(service)
        order = service.create_order(
            planner,
            OrderInput(
                order_id="ORD-001",
                trip_no="TRIP-001",
                plant_id="PLANT-001",
                business_unit="BU-001",
                route_id="ROUTE-001",
                supplier_id="SUP-001",
                requested_currency="USD",
                planned_quantity=100,
            ),
            contract_id="CTR-001",
            supplier_id="SUP-001",
        )
        file_record, job = service.create_file_and_job(
            planner,
            kind=FileKind.LOADING_RATE,
            owner_entity_id=order.order_id,
            filename="load.png",
            provider="cv-provider",
            callback_key="cb-loading-history-check",
        )
        record = service.begin_loading_rate_record(order.order_id, file_record.file_id, job.job_id)
        self.assertIsNotNone(service._store)
        connection = service._store._connect()
        try:
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute(
                    """
                    INSERT INTO loading_rate_history (
                        record_id, sequence_no, action, status, actor_id, at, detail_json
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        record.record_id,
                        2,
                        "oops",
                        "processing",
                        "system",
                        "2026-04-09T00:00:00+00:00",
                        "{}",
                    ),
                )
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute(
                    """
                    INSERT INTO loading_rate_history (
                        record_id, sequence_no, action, status, actor_id, at, detail_json
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        record.record_id,
                        3,
                        "recognized",
                        "broken",
                        "system",
                        "2026-04-09T00:00:00+00:00",
                        "{}",
                    ),
                )
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute(
                    """
                    INSERT INTO loading_rate_history (
                        record_id, sequence_no, action, status, actor_id, at, detail_json
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        record.record_id,
                        0,
                        "recognized",
                        "recognized",
                        "system",
                        "2026-04-09T00:00:00+00:00",
                        "{}",
                    ),
                )
        finally:
            connection.close()

    def test_sqlite_prevents_loading_and_approval_history_updates_and_deletes(self) -> None:
        service = self._build_service()
        planner, finance, _ = self._seed_service(service)
        order = service.create_order(
            planner,
            OrderInput(
                order_id="ORD-001",
                trip_no="TRIP-001",
                plant_id="PLANT-001",
                business_unit="BU-001",
                route_id="ROUTE-001",
                supplier_id="SUP-001",
                requested_currency="USD",
                planned_quantity=100,
            ),
            contract_id="CTR-001",
            supplier_id="SUP-001",
        )
        load_file, load_job = service.create_file_and_job(
            planner,
            kind=FileKind.LOADING_RATE,
            owner_entity_id=order.order_id,
            filename="load.png",
            provider="cv-provider",
            callback_key="cb-history-immutability-load",
        )
        record = service.begin_loading_rate_record(order.order_id, load_file.file_id, load_job.job_id)
        service.complete_loading_rate_job(
            record.record_id,
            ai_result=84,
            callback_key="cb-history-immutability-load",
        )
        service.confirm_loading_rate(planner, record.record_id, confirmed_result=86, expected_version=1)

        file_record, job = service.create_file_and_job(
            finance,
            kind=FileKind.INVOICE,
            owner_entity_id=order.order_id,
            filename="invoice.pdf",
            provider="ocr-provider",
            callback_key="cb-history-immutability-invoice",
        )
        invoice = service.begin_invoice(
            InvoiceInput(
                invoice_id="INV-001",
                order_id=order.order_id,
                amount_total=109.0,
                currency="USD",
            ),
            file_record.file_id,
            job.job_id,
        )
        service.parse_invoice_job(
            invoice.invoice_id,
            parsed_payload={"invoice_no": "A-1"},
            callback_key="cb-history-immutability-invoice",
        )
        service.match_invoice(invoice.invoice_id)
        service.evaluate_tolerance(invoice.invoice_id)
        approval = service.submit_approval(finance, invoice.invoice_id)
        approval = service.decide_approval(
            finance,
            approval.approval_id,
            action=ApprovalAction.APPROVE,
            expected_version=approval.version,
        )

        self.assertIsNotNone(service._store)
        connection = service._store._connect()
        try:
            loading_history_row = connection.execute(
                """
                SELECT record_id, sequence_no
                FROM loading_rate_history
                ORDER BY record_id, sequence_no
                LIMIT 1
                """
            ).fetchone()
            approval_history_row = connection.execute(
                """
                SELECT approval_id, sequence_no
                FROM approval_history
                ORDER BY approval_id, sequence_no
                LIMIT 1
                """
            ).fetchone()
            self.assertIsNotNone(loading_history_row)
            self.assertIsNotNone(approval_history_row)

            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute(
                    """
                    UPDATE loading_rate_history
                    SET action = 'tampered'
                    WHERE record_id = ? AND sequence_no = ?
                    """,
                    (record.record_id, loading_history_row["sequence_no"]),
                )
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute(
                    """
                    DELETE FROM loading_rate_history
                    WHERE record_id = ? AND sequence_no = ?
                    """,
                    (record.record_id, loading_history_row["sequence_no"]),
                )
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute(
                    """
                    UPDATE approval_history
                    SET note = 'tampered'
                    WHERE approval_id = ? AND sequence_no = ?
                    """,
                    (approval.approval_id, approval_history_row["sequence_no"]),
                )
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute(
                    """
                    DELETE FROM approval_history
                    WHERE approval_id = ? AND sequence_no = ?
                    """,
                    (approval.approval_id, approval_history_row["sequence_no"]),
                )
        finally:
            connection.close()
    def test_sqlite_enforces_positive_contract_and_supplier_versions(self) -> None:
        service = self._build_service()
        self.assertIsNotNone(service._store)
        connection = service._store._connect()
        try:
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute(
                    """
                    INSERT INTO contracts (
                        contract_id, version, route_id, supplier_id, plant_id, business_unit,
                        effective_date, currency_basis, rate_basis
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        "CTR-BAD",
                        0,
                        "ROUTE-001",
                        "SUP-001",
                        "PLANT-001",
                        "BU-001",
                        "2026-03-01",
                        "USD",
                        "per_trip",
                    ),
                )
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute(
                    """
                    INSERT INTO suppliers (
                        supplier_id, version, effective_date, quality_status, default_currency
                    ) VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        "SUP-BAD",
                        0,
                        "2026-02-15",
                        "approved",
                        "USD",
                    ),
                )
        finally:
            connection.close()

    def test_sqlite_enforces_unique_loading_rate_job_id(self) -> None:
        service = self._build_service()
        planner, _, _ = self._seed_service(service)
        order = service.create_order(
            planner,
            OrderInput(
                order_id="ORD-001",
                trip_no="TRIP-001",
                plant_id="PLANT-001",
                business_unit="BU-001",
                route_id="ROUTE-001",
                supplier_id="SUP-001",
                requested_currency="USD",
                planned_quantity=100,
            ),
            contract_id="CTR-001",
            supplier_id="SUP-001",
        )
        file_record, job = service.create_file_and_job(
            planner,
            kind=FileKind.LOADING_RATE,
            owner_entity_id=order.order_id,
            filename="load.png",
            provider="cv-provider",
            callback_key="cb-unique-loading-job",
        )
        record = service.begin_loading_rate_record(order.order_id, file_record.file_id, job.job_id)
        self.assertIsNotNone(service._store)
        connection = service._store._connect()
        try:
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute(
                    """
                    INSERT INTO loading_rates (
                        record_id, order_id, file_id, job_id, status, ai_result, confirmed_result,
                        confirmed_by, recognized_at, confirmed_at, version
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        "LR-DUPLICATE",
                        order.order_id,
                        file_record.file_id,
                        job.job_id,
                        "processing",
                        None,
                        None,
                        None,
                        None,
                        None,
                        1,
                    ),
                )
        finally:
            connection.close()

    def test_sqlite_enforces_unique_invoice_job_id(self) -> None:
        service = self._build_service()
        planner, finance, _ = self._seed_service(service)
        order = service.create_order(
            planner,
            OrderInput(
                order_id="ORD-001",
                trip_no="TRIP-001",
                plant_id="PLANT-001",
                business_unit="BU-001",
                route_id="ROUTE-001",
                supplier_id="SUP-001",
                requested_currency="USD",
                planned_quantity=100,
            ),
            contract_id="CTR-001",
            supplier_id="SUP-001",
        )
        load_file, load_job = service.create_file_and_job(
            planner,
            kind=FileKind.LOADING_RATE,
            owner_entity_id=order.order_id,
            filename="load.png",
            provider="cv-provider",
            callback_key="cb-unique-invoice-load",
        )
        record = service.begin_loading_rate_record(order.order_id, load_file.file_id, load_job.job_id)
        service.complete_loading_rate_job(record.record_id, ai_result=84, callback_key="cb-unique-invoice-load")
        service.confirm_loading_rate(planner, record.record_id, confirmed_result=86, expected_version=1)
        file_record, job = service.create_file_and_job(
            finance,
            kind=FileKind.INVOICE,
            owner_entity_id=order.order_id,
            filename="invoice.pdf",
            provider="ocr-provider",
            callback_key="cb-unique-invoice-job",
        )
        invoice = service.begin_invoice(
            InvoiceInput(
                invoice_id="INV-001",
                order_id=order.order_id,
                amount_total=109.0,
                currency="USD",
            ),
            file_record.file_id,
            job.job_id,
        )
        self.assertEqual(invoice.job_id, job.job_id)
        self.assertIsNotNone(service._store)
        connection = service._store._connect()
        try:
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute(
                    """
                    INSERT INTO invoices (
                        invoice_id, order_id, amount_total, currency, file_id, job_id, status,
                        parsed_payload_json, match_json, tolerance_json, version
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        "INV-DUPLICATE",
                        order.order_id,
                        109.0,
                        "USD",
                        file_record.file_id,
                        job.job_id,
                        "uploaded",
                        None,
                        None,
                        None,
                        1,
                    ),
                )
        finally:
            connection.close()

    def test_sqlite_enforces_nonempty_contract_and_supplier_text_fields(self) -> None:
        service = self._build_service()
        self.assertIsNotNone(service._store)
        connection = service._store._connect()
        try:
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute(
                    """
                    INSERT INTO contracts (
                        contract_id, version, route_id, supplier_id, plant_id, business_unit,
                        effective_date, currency_basis, rate_basis
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        "CTR-EMPTY",
                        1,
                        "",
                        "SUP-001",
                        "PLANT-001",
                        "BU-001",
                        "2026-03-01",
                        "USD",
                        "per_trip",
                    ),
                )
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute(
                    """
                    INSERT INTO suppliers (
                        supplier_id, version, effective_date, quality_status, default_currency
                    ) VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        "SUP-EMPTY",
                        1,
                        "2026-02-15",
                        "",
                        "USD",
                    ),
                )
        finally:
            connection.close()

    def test_sqlite_enforces_nonempty_workflow_text_fields(self) -> None:
        service = self._build_service()
        planner, finance, _ = self._seed_service(service)
        order = service.create_order(
            planner,
            OrderInput(
                order_id="ORD-001",
                trip_no="TRIP-001",
                plant_id="PLANT-001",
                business_unit="BU-001",
                route_id="ROUTE-001",
                supplier_id="SUP-001",
                requested_currency="USD",
                planned_quantity=100,
            ),
            contract_id="CTR-001",
            supplier_id="SUP-001",
        )
        file_record, _ = service.create_file_and_job(
            planner,
            kind=FileKind.LOADING_RATE,
            owner_entity_id=order.order_id,
            filename="load.png",
            provider="cv-provider",
            callback_key="cb-nonempty-file",
        )
        invoice_file, invoice_job = service.create_file_and_job(
            finance,
            kind=FileKind.INVOICE,
            owner_entity_id=order.order_id,
            filename="invoice.pdf",
            provider="ocr-provider",
            callback_key="cb-nonempty-invoice",
        )
        self.assertIsNotNone(service._store)
        connection = service._store._connect()
        try:
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute(
                    """
                    INSERT INTO orders (
                        order_id, trip_no, plant_id, business_unit, route_id, supplier_id,
                        requested_currency, planned_quantity, status, audit_version,
                        snapshot_contract_id, snapshot_contract_version, snapshot_contract_effective_date,
                        snapshot_supplier_id, snapshot_supplier_version, snapshot_supplier_effective_date,
                        snapshot_currency_basis, snapshot_rate_basis, snapshot_route_id,
                        snapshot_plant_id, snapshot_business_unit
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        "ORD-EMPTY",
                        "   ",
                        "PLANT-001",
                        "BU-001",
                        "ROUTE-001",
                        "SUP-001",
                        "USD",
                        1,
                        "created",
                        1,
                        "CTR-001",
                        3,
                        "2026-03-01",
                        "SUP-001",
                        7,
                        "2026-02-15",
                        "USD",
                        "per_trip",
                        "ROUTE-001",
                        "PLANT-001",
                        "BU-001",
                    ),
                )
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute(
                    """
                    INSERT INTO files (
                        file_id, kind, owner_entity_id, filename, storage_key, status, idempotency_key
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        "FIL-EMPTY",
                        "invoice",
                        order.order_id,
                        "   ",
                        "invoice/empty.pdf",
                        "uploaded",
                        "empty-file-key",
                    ),
                )
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute(
                    """
                    INSERT INTO jobs (
                        job_id, file_id, status, provider, callback_key, idempotency_key,
                        last_result_hash, attempt_count
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        "JOB-EMPTY",
                        file_record.file_id,
                        "queued",
                        "   ",
                        "cb-empty-job",
                        None,
                        None,
                        1,
                    ),
                )
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute(
                    """
                    INSERT INTO invoices (
                        invoice_id, order_id, amount_total, currency, file_id, job_id, status,
                        parsed_payload_json, match_json, tolerance_json, version
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        "INV-EMPTY",
                        order.order_id,
                        1.0,
                        "   ",
                        invoice_file.file_id,
                        invoice_job.job_id,
                        "uploaded",
                        None,
                        None,
                        None,
                        1,
                    ),
                )
        finally:
            connection.close()

    def test_sqlite_enforces_nonempty_approval_and_scope_text_fields(self) -> None:
        service = self._build_service()
        planner, finance, _ = self._seed_service(service)
        order = service.create_order(
            planner,
            OrderInput(
                order_id="ORD-001",
                trip_no="TRIP-001",
                plant_id="PLANT-001",
                business_unit="BU-001",
                route_id="ROUTE-001",
                supplier_id="SUP-001",
                requested_currency="USD",
                planned_quantity=100,
            ),
            contract_id="CTR-001",
            supplier_id="SUP-001",
        )
        load_file, load_job = service.create_file_and_job(
            planner,
            kind=FileKind.LOADING_RATE,
            owner_entity_id=order.order_id,
            filename="load.png",
            provider="cv-provider",
            callback_key="cb-approval-empty-load",
        )
        record = service.begin_loading_rate_record(order.order_id, load_file.file_id, load_job.job_id)
        service.complete_loading_rate_job(record.record_id, ai_result=84, callback_key="cb-approval-empty-load")
        service.confirm_loading_rate(planner, record.record_id, confirmed_result=86, expected_version=1)
        invoice_file, invoice_job = service.create_file_and_job(
            finance,
            kind=FileKind.INVOICE,
            owner_entity_id=order.order_id,
            filename="invoice.pdf",
            provider="ocr-provider",
            callback_key="cb-approval-empty-invoice",
        )
        invoice = service.begin_invoice(
            InvoiceInput(
                invoice_id="INV-001",
                order_id=order.order_id,
                amount_total=109.0,
                currency="USD",
            ),
            invoice_file.file_id,
            invoice_job.job_id,
        )
        service.parse_invoice_job(
            invoice.invoice_id,
            parsed_payload={"invoice_no": "A-1"},
            callback_key="cb-approval-empty-invoice",
        )
        service.match_invoice(invoice.invoice_id)
        service.evaluate_tolerance(invoice.invoice_id)
        self.assertIsNotNone(service._store)
        connection = service._store._connect()
        try:
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute(
                    """
                    INSERT INTO approvals (
                        approval_id, invoice_id, status, route_group_key, route_data_scope_basis,
                        route_candidate_approvers, current_step_key, current_step_group_key,
                        current_step_owner_id, current_step_candidate_approvers, current_step_status,
                        current_step_entered_at, current_owner, version
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        "APR-EMPTY",
                        invoice.invoice_id,
                        "routed",
                        "   ",
                        "PLANT-001|BU-001|SUP-001",
                        json.dumps(["finance-1"]),
                        "finance-approval:1",
                        "finance-approval",
                        "finance-1",
                        json.dumps(["finance-1"]),
                        "routed",
                        "2026-04-09T00:00:00+00:00",
                        "finance-1",
                        1,
                    ),
                )
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute(
                    """
                    INSERT INTO tolerance_rules (
                        rule_id, scope, scope_value, tolerance_type, threshold_value, priority
                    ) VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        "TOL-EMPTY",
                        "route",
                        "   ",
                        "percentage",
                        1.0,
                        1,
                    ),
                )
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute(
                    """
                    INSERT INTO users (
                        user_id, role, allowed_plants_json, allowed_suppliers_json,
                        allowed_bu_json, approval_groups_json
                    ) VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        "user-empty-json",
                        "finance",
                        "   ",
                        json.dumps([]),
                        json.dumps([]),
                        json.dumps(["finance"]),
                    ),
                )
        finally:
            connection.close()

    def test_sqlite_enforces_single_approval_per_invoice(self) -> None:
        service = self._build_service()
        planner, finance, _ = self._seed_service(service)
        order = service.create_order(
            planner,
            OrderInput(
                order_id="ORD-001",
                trip_no="TRIP-001",
                plant_id="PLANT-001",
                business_unit="BU-001",
                route_id="ROUTE-001",
                supplier_id="SUP-001",
                requested_currency="USD",
                planned_quantity=100,
            ),
            contract_id="CTR-001",
            supplier_id="SUP-001",
        )
        load_file, load_job = service.create_file_and_job(
            planner,
            kind=FileKind.LOADING_RATE,
            owner_entity_id=order.order_id,
            filename="load.png",
            provider="cv-provider",
            callback_key="cb-approval-unique-load",
        )
        record = service.begin_loading_rate_record(order.order_id, load_file.file_id, load_job.job_id)
        service.complete_loading_rate_job(record.record_id, ai_result=84, callback_key="cb-approval-unique-load")
        service.confirm_loading_rate(planner, record.record_id, confirmed_result=86, expected_version=1)
        file_record, job = service.create_file_and_job(
            finance,
            kind=FileKind.INVOICE,
            owner_entity_id=order.order_id,
            filename="invoice.pdf",
            provider="ocr-provider",
            callback_key="cb-approval-unique-invoice",
        )
        invoice = service.begin_invoice(
            InvoiceInput(
                invoice_id="INV-001",
                order_id=order.order_id,
                amount_total=109.0,
                currency="USD",
            ),
            file_record.file_id,
            job.job_id,
        )
        service.parse_invoice_job(
            invoice.invoice_id,
            parsed_payload={"invoice_no": "A-1"},
            callback_key="cb-approval-unique-invoice",
        )
        service.match_invoice(invoice.invoice_id)
        service.evaluate_tolerance(invoice.invoice_id)
        approval = service.submit_approval(finance, invoice.invoice_id)
        self.assertIsNotNone(service._store)
        connection = service._store._connect()
        try:
            original = connection.execute(
                """
                SELECT invoice_id, status, route_group_key, route_data_scope_basis,
                       route_candidate_approvers, current_step_key, current_step_group_key,
                       current_step_owner_id, current_step_candidate_approvers, current_step_status,
                       current_step_entered_at, current_owner, version
                FROM approvals
                WHERE approval_id = ?
                """,
                (approval.approval_id,),
            ).fetchone()
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute(
                    """
                    INSERT INTO approvals (
                        approval_id, invoice_id, status, route_group_key, route_data_scope_basis,
                        route_candidate_approvers, current_step_key, current_step_group_key,
                        current_step_owner_id, current_step_candidate_approvers, current_step_status,
                        current_step_entered_at, current_owner, version
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        "APR-DUPLICATE",
                        original["invoice_id"],
                        original["status"],
                        original["route_group_key"],
                        original["route_data_scope_basis"],
                        original["route_candidate_approvers"],
                        original["current_step_key"],
                        original["current_step_group_key"],
                        original["current_step_owner_id"],
                        original["current_step_candidate_approvers"],
                        original["current_step_status"],
                        original["current_step_entered_at"],
                        original["current_owner"],
                        original["version"],
                    ),
                )
        finally:
            connection.close()

    def test_sqlite_health_check_reports_healthy_database(self) -> None:
        service = self._build_service()
        planner, _, _ = self._seed_service(service)
        order = service.create_order(
            planner,
            OrderInput(
                order_id="ORD-001",
                trip_no="TRIP-001",
                plant_id="PLANT-001",
                business_unit="BU-001",
                route_id="ROUTE-001",
                supplier_id="SUP-001",
                requested_currency="USD",
                planned_quantity=100,
            ),
            contract_id="CTR-001",
            supplier_id="SUP-001",
        )
        file_record, job = service.create_file_and_job(
            planner,
            kind=FileKind.LOADING_RATE,
            owner_entity_id=order.order_id,
            filename="load.png",
            provider="cv-provider",
            callback_key="cb-health",
        )
        self.assertEqual(job.file_id, file_record.file_id)
        report = service.verify_persistence_health()
        self.assertTrue(report["ok"])
        self.assertEqual(report["issues"], [])
        self.assertEqual(report["schema_version"], CURRENT_SCHEMA_VERSION)

    def test_sqlite_health_check_flags_tampered_metadata_index(self) -> None:
        service = self._build_service()
        planner, _, _ = self._seed_service(service)
        order = service.create_order(
            planner,
            OrderInput(
                order_id="ORD-001",
                trip_no="TRIP-001",
                plant_id="PLANT-001",
                business_unit="BU-001",
                route_id="ROUTE-001",
                supplier_id="SUP-001",
                requested_currency="USD",
                planned_quantity=100,
            ),
            contract_id="CTR-001",
            supplier_id="SUP-001",
        )
        service.create_file_and_job(
            planner,
            kind=FileKind.LOADING_RATE,
            owner_entity_id=order.order_id,
            filename="load.png",
            provider="cv-provider",
            callback_key="cb-health-bad",
        )
        with sqlite3.connect(self.db_path) as connection:
            connection.execute(
                """
                UPDATE metadata
                SET value = ?
                WHERE key = 'upload_index'
                """,
                (json.dumps({"loading_rate|ORD-001|load.png|cv-provider|cb-health-bad": ["FIL-BOGUS", "JOB-BOGUS"]}),),
            )
            connection.commit()
        reloaded = self._build_service()
        report = reloaded.verify_persistence_health()
        del reloaded
        self.assertFalse(report["ok"])
        self.assertTrue(any("upload_index" in issue for issue in report["issues"]))
        self.assertTrue(report["findings"])
        self.assertTrue(any(finding["code"] == "UPLOAD_INDEX_MISSING_TARGET" for finding in report["findings"]))
        self.assertTrue(report["recommendations"])

    def test_sqlite_health_check_flags_malformed_metadata_json(self) -> None:
        service = self._build_service()
        planner, _, _ = self._seed_service(service)
        order = service.create_order(
            planner,
            OrderInput(
                order_id="ORD-001",
                trip_no="TRIP-001",
                plant_id="PLANT-001",
                business_unit="BU-001",
                route_id="ROUTE-001",
                supplier_id="SUP-001",
                requested_currency="USD",
                planned_quantity=100,
            ),
            contract_id="CTR-001",
            supplier_id="SUP-001",
        )
        service.create_file_and_job(
            planner,
            kind=FileKind.LOADING_RATE,
            owner_entity_id=order.order_id,
            filename="load.png",
            provider="cv-provider",
            callback_key="cb-health-malformed-meta",
        )
        with sqlite3.connect(self.db_path) as connection:
            connection.execute(
                "UPDATE metadata SET value = ? WHERE key = 'upload_index'",
                ("{",),
            )
            connection.commit()
        report = self._build_service().verify_persistence_health()
        self.assertFalse(report["ok"])
        self.assertTrue(any(finding["code"] == "METADATA_JSON_MALFORMED" for finding in report["findings"]))
        self.assertTrue(any("upload_index" in finding["message"] for finding in report["findings"]))

    def test_sqlite_health_check_flags_malformed_persisted_json_columns(self) -> None:
        service = self._build_service()
        planner, finance, _ = self._seed_service(service)
        order = service.create_order(
            planner,
            OrderInput(
                order_id="ORD-001",
                trip_no="TRIP-001",
                plant_id="PLANT-001",
                business_unit="BU-001",
                route_id="ROUTE-001",
                supplier_id="SUP-001",
                requested_currency="USD",
                planned_quantity=100,
            ),
            contract_id="CTR-001",
            supplier_id="SUP-001",
        )
        load_file, load_job = service.create_file_and_job(
            planner,
            kind=FileKind.LOADING_RATE,
            owner_entity_id=order.order_id,
            filename="load.png",
            provider="cv-provider",
            callback_key="cb-health-json-load",
        )
        record = service.begin_loading_rate_record(order.order_id, load_file.file_id, load_job.job_id)
        service.complete_loading_rate_job(record.record_id, ai_result=84, callback_key="cb-health-json-load")
        service.confirm_loading_rate(planner, record.record_id, confirmed_result=86, expected_version=1)
        invoice_file, invoice_job = service.create_file_and_job(
            finance,
            kind=FileKind.INVOICE,
            owner_entity_id=order.order_id,
            filename="invoice.pdf",
            provider="ocr-provider",
            callback_key="cb-health-json-invoice",
        )
        invoice = service.begin_invoice(
            InvoiceInput(
                invoice_id="INV-001",
                order_id=order.order_id,
                amount_total=109.0,
                currency="USD",
            ),
            invoice_file.file_id,
            invoice_job.job_id,
        )
        service.parse_invoice_job(
            invoice.invoice_id,
            parsed_payload={"invoice_no": "A-1"},
            callback_key="cb-health-json-invoice",
        )
        service.match_invoice(invoice.invoice_id)
        service.evaluate_tolerance(invoice.invoice_id)
        approval = service.submit_approval(finance, invoice.invoice_id)
        with sqlite3.connect(self.db_path) as connection:
            connection.execute(
                "UPDATE approvals SET route_candidate_approvers = ? WHERE approval_id = ?",
                ("{", approval.approval_id),
            )
            connection.execute(
                "UPDATE invoices SET parsed_payload_json = ? WHERE invoice_id = ?",
                ("{", invoice.invoice_id),
            )
            connection.execute(
                "UPDATE users SET allowed_plants_json = ? WHERE user_id = ?",
                ("{", "finance-1"),
            )
            connection.commit()
        report = self._build_service().verify_persistence_health()
        self.assertFalse(report["ok"])
        malformed = [finding for finding in report["findings"] if finding["code"] == "PERSISTED_JSON_MALFORMED"]
        self.assertTrue(any("approvals.route_candidate_approvers" in finding["message"] for finding in malformed))
        self.assertTrue(any("invoices.parsed_payload_json" in finding["message"] for finding in malformed))
        self.assertTrue(any("users.allowed_plants_json" in finding["message"] for finding in malformed))

    def test_sqlite_health_check_flags_foreign_key_violations(self) -> None:
        service = self._build_service()
        planner, _, _ = self._seed_service(service)
        order = service.create_order(
            planner,
            OrderInput(
                order_id="ORD-001",
                trip_no="TRIP-001",
                plant_id="PLANT-001",
                business_unit="BU-001",
                route_id="ROUTE-001",
                supplier_id="SUP-001",
                requested_currency="USD",
                planned_quantity=100,
            ),
            contract_id="CTR-001",
            supplier_id="SUP-001",
        )
        self.assertEqual(order.order_id, "ORD-001")
        with sqlite3.connect(self.db_path) as connection:
            connection.execute("PRAGMA foreign_keys = OFF")
            connection.execute(
                """
                INSERT INTO jobs (
                    job_id, file_id, status, provider, callback_key, idempotency_key,
                    last_result_hash, attempt_count
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                ("JOB-BAD", "FIL-MISSING", "queued", "ocr-provider", "cb-bad", None, None, 1),
            )
            connection.commit()
        reloaded = self._build_service()
        report = reloaded.verify_persistence_health()
        del reloaded
        self.assertFalse(report["ok"])
        self.assertTrue(any("foreign key" in issue.lower() for issue in report["issues"]))
        self.assertTrue(any(finding["code"] == "FOREIGN_KEY_VIOLATION" for finding in report["findings"]))

    def test_sqlite_health_check_flags_order_status_invariant_drift(self) -> None:
        service = self._build_service()
        planner, _, _ = self._seed_service(service)
        order = service.create_order(
            planner,
            OrderInput(
                order_id="ORD-001",
                trip_no="TRIP-001",
                plant_id="PLANT-001",
                business_unit="BU-001",
                route_id="ROUTE-001",
                supplier_id="SUP-001",
                requested_currency="USD",
                planned_quantity=100,
            ),
            contract_id="CTR-001",
            supplier_id="SUP-001",
        )
        file_record, job = service.create_file_and_job(
            planner,
            kind=FileKind.LOADING_RATE,
            owner_entity_id=order.order_id,
            filename="load.png",
            provider="cv-provider",
            callback_key="cb-invariant",
        )
        record = service.begin_loading_rate_record(order.order_id, file_record.file_id, job.job_id)
        service.complete_loading_rate_job(record.record_id, ai_result=84, callback_key="cb-invariant")
        service.confirm_loading_rate(planner, record.record_id, confirmed_result=86, expected_version=1)
        with sqlite3.connect(self.db_path) as connection:
            connection.execute(
                "UPDATE orders SET status = 'created' WHERE order_id = ?",
                (order.order_id,),
            )
            connection.commit()
        reloaded = self._build_service()
        report = reloaded.verify_persistence_health()
        del reloaded
        self.assertFalse(report["ok"])
        self.assertTrue(any(finding["code"] == "ORDER_STATUS_INVARIANT" for finding in report["findings"]))

    def test_sqlite_health_check_flags_invoice_missing_approval(self) -> None:
        service = self._build_service()
        planner, finance, _ = self._seed_service(service)
        order = service.create_order(
            planner,
            OrderInput(
                order_id="ORD-001",
                trip_no="TRIP-001",
                plant_id="PLANT-001",
                business_unit="BU-001",
                route_id="ROUTE-001",
                supplier_id="SUP-001",
                requested_currency="USD",
                planned_quantity=100,
            ),
            contract_id="CTR-001",
            supplier_id="SUP-001",
        )
        load_file, load_job = service.create_file_and_job(
            planner,
            kind=FileKind.LOADING_RATE,
            owner_entity_id=order.order_id,
            filename="load.png",
            provider="cv-provider",
            callback_key="cb-invoice-approval-gap-load",
        )
        record = service.begin_loading_rate_record(order.order_id, load_file.file_id, load_job.job_id)
        service.complete_loading_rate_job(record.record_id, ai_result=84, callback_key="cb-invoice-approval-gap-load")
        service.confirm_loading_rate(planner, record.record_id, confirmed_result=86, expected_version=1)
        file_record, job = service.create_file_and_job(
            finance,
            kind=FileKind.INVOICE,
            owner_entity_id=order.order_id,
            filename="invoice.pdf",
            provider="ocr-provider",
            callback_key="cb-invoice-approval-gap",
        )
        invoice = service.begin_invoice(
            InvoiceInput(
                invoice_id="INV-GAP",
                order_id=order.order_id,
                amount_total=109.0,
                currency="USD",
            ),
            file_record.file_id,
            job.job_id,
        )
        service.parse_invoice_job(
            invoice.invoice_id,
            parsed_payload={"invoice_no": "A-1"},
            callback_key="cb-invoice-approval-gap",
        )
        service.match_invoice(invoice.invoice_id)
        service.evaluate_tolerance(invoice.invoice_id)
        service.submit_approval(finance, invoice.invoice_id)
        with sqlite3.connect(self.db_path) as connection:
            connection.execute("DELETE FROM approvals")
            connection.execute("DELETE FROM approval_history")
            connection.commit()
        reloaded = self._build_service()
        report = reloaded.verify_persistence_health()
        del reloaded
        self.assertFalse(report["ok"])
        self.assertTrue(any(finding["code"] == "INVOICE_MISSING_APPROVAL" for finding in report["findings"]))

    def test_sqlite_health_check_flags_loading_rate_file_owner_mismatch(self) -> None:
        service = self._build_service()
        planner, _, _ = self._seed_service(service)
        order = service.create_order(
            planner,
            OrderInput(
                order_id="ORD-001",
                trip_no="TRIP-001",
                plant_id="PLANT-001",
                business_unit="BU-001",
                route_id="ROUTE-001",
                supplier_id="SUP-001",
                requested_currency="USD",
                planned_quantity=100,
            ),
            contract_id="CTR-001",
            supplier_id="SUP-001",
        )
        file_record, job = service.create_file_and_job(
            planner,
            kind=FileKind.LOADING_RATE,
            owner_entity_id=order.order_id,
            filename="load.png",
            provider="cv-provider",
            callback_key="cb-loading-owner-drift",
        )
        record = service.begin_loading_rate_record(order.order_id, file_record.file_id, job.job_id)
        with sqlite3.connect(self.db_path) as connection:
            connection.execute(
                "UPDATE files SET owner_entity_id = ? WHERE file_id = ?",
                ("ORD-ROGUE", file_record.file_id),
            )
            connection.commit()
        report = self._build_service().verify_persistence_health()
        self.assertFalse(report["ok"])
        self.assertTrue(any(finding["code"] == "LOADING_RATE_FILE_OWNER_MISMATCH" for finding in report["findings"]))

    def test_sqlite_health_check_flags_invoice_job_file_link_mismatch(self) -> None:
        service = self._build_service()
        planner, finance, _ = self._seed_service(service)
        order = service.create_order(
            planner,
            OrderInput(
                order_id="ORD-001",
                trip_no="TRIP-001",
                plant_id="PLANT-001",
                business_unit="BU-001",
                route_id="ROUTE-001",
                supplier_id="SUP-001",
                requested_currency="USD",
                planned_quantity=100,
            ),
            contract_id="CTR-001",
            supplier_id="SUP-001",
        )
        load_file, load_job = service.create_file_and_job(
            planner,
            kind=FileKind.LOADING_RATE,
            owner_entity_id=order.order_id,
            filename="load.png",
            provider="cv-provider",
            callback_key="cb-invoice-job-link-load",
        )
        record = service.begin_loading_rate_record(order.order_id, load_file.file_id, load_job.job_id)
        service.complete_loading_rate_job(record.record_id, ai_result=84, callback_key="cb-invoice-job-link-load")
        service.confirm_loading_rate(planner, record.record_id, confirmed_result=86, expected_version=1)
        file_record, job = service.create_file_and_job(
            finance,
            kind=FileKind.INVOICE,
            owner_entity_id=order.order_id,
            filename="invoice.pdf",
            provider="ocr-provider",
            callback_key="cb-invoice-job-link",
        )
        invoice = service.begin_invoice(
            InvoiceInput(
                invoice_id="INV-001",
                order_id=order.order_id,
                amount_total=109.0,
                currency="USD",
            ),
            file_record.file_id,
            job.job_id,
        )
        rogue_file, _ = service.create_file_and_job(
            finance,
            kind=FileKind.INVOICE,
            owner_entity_id=order.order_id,
            filename="rogue.pdf",
            provider="ocr-provider",
            callback_key="cb-invoice-job-link-rogue",
        )
        with sqlite3.connect(self.db_path) as connection:
            connection.execute(
                "UPDATE jobs SET file_id = ? WHERE job_id = ?",
                (rogue_file.file_id, job.job_id),
            )
            connection.commit()
        report = self._build_service().verify_persistence_health()
        self.assertFalse(report["ok"])
        self.assertTrue(any(finding["code"] == "INVOICE_JOB_FILE_LINK_MISMATCH" for finding in report["findings"]))

    def test_sqlite_health_check_flags_loading_rate_file_kind_mismatch(self) -> None:
        service = self._build_service()
        planner, _, _ = self._seed_service(service)
        order = service.create_order(
            planner,
            OrderInput(
                order_id="ORD-001",
                trip_no="TRIP-001",
                plant_id="PLANT-001",
                business_unit="BU-001",
                route_id="ROUTE-001",
                supplier_id="SUP-001",
                requested_currency="USD",
                planned_quantity=100,
            ),
            contract_id="CTR-001",
            supplier_id="SUP-001",
        )
        file_record, job = service.create_file_and_job(
            planner,
            kind=FileKind.LOADING_RATE,
            owner_entity_id=order.order_id,
            filename="load.png",
            provider="cv-provider",
            callback_key="cb-loading-kind-drift",
        )
        service.begin_loading_rate_record(order.order_id, file_record.file_id, job.job_id)
        with sqlite3.connect(self.db_path) as connection:
            connection.execute(
                "UPDATE files SET kind = ? WHERE file_id = ?",
                ("invoice", file_record.file_id),
            )
            connection.commit()
        reloaded = self._build_service()
        report = reloaded.verify_persistence_health()
        del reloaded
        self.assertFalse(report["ok"])
        self.assertTrue(any(finding["code"] == "LOADING_RATE_FILE_KIND_MISMATCH" for finding in report["findings"]))

    def test_sqlite_health_check_flags_loading_rate_job_file_link_mismatch(self) -> None:
        service = self._build_service()
        planner, _, _ = self._seed_service(service)
        order = service.create_order(
            planner,
            OrderInput(
                order_id="ORD-001",
                trip_no="TRIP-001",
                plant_id="PLANT-001",
                business_unit="BU-001",
                route_id="ROUTE-001",
                supplier_id="SUP-001",
                requested_currency="USD",
                planned_quantity=100,
            ),
            contract_id="CTR-001",
            supplier_id="SUP-001",
        )
        file_record, job = service.create_file_and_job(
            planner,
            kind=FileKind.LOADING_RATE,
            owner_entity_id=order.order_id,
            filename="load.png",
            provider="cv-provider",
            callback_key="cb-loading-job-link-drift",
        )
        service.begin_loading_rate_record(order.order_id, file_record.file_id, job.job_id)
        rogue_file, _ = service.create_file_and_job(
            planner,
            kind=FileKind.LOADING_RATE,
            owner_entity_id=order.order_id,
            filename="rogue.png",
            provider="cv-provider",
            callback_key="cb-loading-job-link-rogue",
        )
        with sqlite3.connect(self.db_path) as connection:
            connection.execute(
                "UPDATE jobs SET file_id = ? WHERE job_id = ?",
                (rogue_file.file_id, job.job_id),
            )
            connection.commit()
        reloaded = self._build_service()
        report = reloaded.verify_persistence_health()
        del reloaded
        self.assertFalse(report["ok"])
        self.assertTrue(any(finding["code"] == "LOADING_RATE_JOB_FILE_LINK_MISMATCH" for finding in report["findings"]))

    def test_sqlite_health_check_flags_invoice_file_kind_mismatch(self) -> None:
        service = self._build_service()
        planner, finance, _ = self._seed_service(service)
        order = service.create_order(
            planner,
            OrderInput(
                order_id="ORD-001",
                trip_no="TRIP-001",
                plant_id="PLANT-001",
                business_unit="BU-001",
                route_id="ROUTE-001",
                supplier_id="SUP-001",
                requested_currency="USD",
                planned_quantity=100,
            ),
            contract_id="CTR-001",
            supplier_id="SUP-001",
        )
        load_file, load_job = service.create_file_and_job(
            planner,
            kind=FileKind.LOADING_RATE,
            owner_entity_id=order.order_id,
            filename="load.png",
            provider="cv-provider",
            callback_key="cb-invoice-kind-load",
        )
        record = service.begin_loading_rate_record(order.order_id, load_file.file_id, load_job.job_id)
        service.complete_loading_rate_job(record.record_id, ai_result=84, callback_key="cb-invoice-kind-load")
        service.confirm_loading_rate(planner, record.record_id, confirmed_result=86, expected_version=1)
        file_record, job = service.create_file_and_job(
            finance,
            kind=FileKind.INVOICE,
            owner_entity_id=order.order_id,
            filename="invoice.pdf",
            provider="ocr-provider",
            callback_key="cb-invoice-kind-drift",
        )
        service.begin_invoice(
            InvoiceInput(
                invoice_id="INV-001",
                order_id=order.order_id,
                amount_total=109.0,
                currency="USD",
            ),
            file_record.file_id,
            job.job_id,
        )
        with sqlite3.connect(self.db_path) as connection:
            connection.execute(
                "UPDATE files SET kind = ? WHERE file_id = ?",
                ("loading_rate", file_record.file_id),
            )
            connection.commit()
        reloaded = self._build_service()
        report = reloaded.verify_persistence_health()
        del reloaded
        self.assertFalse(report["ok"])
        self.assertTrue(any(finding["code"] == "INVOICE_FILE_KIND_MISMATCH" for finding in report["findings"]))

    def test_sqlite_health_check_flags_invoice_file_owner_mismatch(self) -> None:
        service = self._build_service()
        planner, finance, _ = self._seed_service(service)
        order = service.create_order(
            planner,
            OrderInput(
                order_id="ORD-001",
                trip_no="TRIP-001",
                plant_id="PLANT-001",
                business_unit="BU-001",
                route_id="ROUTE-001",
                supplier_id="SUP-001",
                requested_currency="USD",
                planned_quantity=100,
            ),
            contract_id="CTR-001",
            supplier_id="SUP-001",
        )
        load_file, load_job = service.create_file_and_job(
            planner,
            kind=FileKind.LOADING_RATE,
            owner_entity_id=order.order_id,
            filename="load.png",
            provider="cv-provider",
            callback_key="cb-invoice-owner-load",
        )
        record = service.begin_loading_rate_record(order.order_id, load_file.file_id, load_job.job_id)
        service.complete_loading_rate_job(record.record_id, ai_result=84, callback_key="cb-invoice-owner-load")
        service.confirm_loading_rate(planner, record.record_id, confirmed_result=86, expected_version=1)
        file_record, job = service.create_file_and_job(
            finance,
            kind=FileKind.INVOICE,
            owner_entity_id=order.order_id,
            filename="invoice.pdf",
            provider="ocr-provider",
            callback_key="cb-invoice-owner-drift",
        )
        service.begin_invoice(
            InvoiceInput(
                invoice_id="INV-001",
                order_id=order.order_id,
                amount_total=109.0,
                currency="USD",
            ),
            file_record.file_id,
            job.job_id,
        )
        with sqlite3.connect(self.db_path) as connection:
            connection.execute(
                "UPDATE files SET owner_entity_id = ? WHERE file_id = ?",
                ("ORD-ROGUE", file_record.file_id),
            )
            connection.commit()
        reloaded = self._build_service()
        report = reloaded.verify_persistence_health()
        del reloaded
        self.assertFalse(report["ok"])
        self.assertTrue(any(finding["code"] == "INVOICE_FILE_OWNER_MISMATCH" for finding in report["findings"]))

    def test_sqlite_health_check_flags_missing_loading_rate_job_index_entry(self) -> None:
        service = self._build_service()
        planner, _, _ = self._seed_service(service)
        order = service.create_order(
            planner,
            OrderInput(
                order_id="ORD-001",
                trip_no="TRIP-001",
                plant_id="PLANT-001",
                business_unit="BU-001",
                route_id="ROUTE-001",
                supplier_id="SUP-001",
                requested_currency="USD",
                planned_quantity=100,
            ),
            contract_id="CTR-001",
            supplier_id="SUP-001",
        )
        file_record, job = service.create_file_and_job(
            planner,
            kind=FileKind.LOADING_RATE,
            owner_entity_id=order.order_id,
            filename="load.png",
            provider="cv-provider",
            callback_key="cb-missing-loading-index",
        )
        record = service.begin_loading_rate_record(order.order_id, file_record.file_id, job.job_id)
        with sqlite3.connect(self.db_path) as connection:
            metadata_raw = connection.execute(
                "SELECT value FROM metadata WHERE key = 'loading_rates_by_job'"
            ).fetchone()[0]
            metadata = json.loads(metadata_raw)
            metadata.pop(job.job_id, None)
            connection.execute(
                "UPDATE metadata SET value = ? WHERE key = 'loading_rates_by_job'",
                (json.dumps(metadata),),
            )
            connection.commit()
        report = self._build_service().verify_persistence_health()
        self.assertFalse(report["ok"])
        self.assertTrue(any(finding["code"] == "JOB_INDEX_MISSING_ENTRY" for finding in report["findings"]))
        self.assertTrue(any("loading_rates_by_job" in finding["message"] for finding in report["findings"]))

    def test_sqlite_health_check_flags_missing_invoice_job_index_entry(self) -> None:
        service = self._build_service()
        planner, finance, _ = self._seed_service(service)
        order = service.create_order(
            planner,
            OrderInput(
                order_id="ORD-001",
                trip_no="TRIP-001",
                plant_id="PLANT-001",
                business_unit="BU-001",
                route_id="ROUTE-001",
                supplier_id="SUP-001",
                requested_currency="USD",
                planned_quantity=100,
            ),
            contract_id="CTR-001",
            supplier_id="SUP-001",
        )
        load_file, load_job = service.create_file_and_job(
            planner,
            kind=FileKind.LOADING_RATE,
            owner_entity_id=order.order_id,
            filename="load.png",
            provider="cv-provider",
            callback_key="cb-missing-invoice-index-load",
        )
        record = service.begin_loading_rate_record(order.order_id, load_file.file_id, load_job.job_id)
        service.complete_loading_rate_job(record.record_id, ai_result=84, callback_key="cb-missing-invoice-index-load")
        service.confirm_loading_rate(planner, record.record_id, confirmed_result=86, expected_version=1)
        file_record, job = service.create_file_and_job(
            finance,
            kind=FileKind.INVOICE,
            owner_entity_id=order.order_id,
            filename="invoice.pdf",
            provider="ocr-provider",
            callback_key="cb-missing-invoice-index",
        )
        invoice = service.begin_invoice(
            InvoiceInput(
                invoice_id="INV-001",
                order_id=order.order_id,
                amount_total=109.0,
                currency="USD",
            ),
            file_record.file_id,
            job.job_id,
        )
        with sqlite3.connect(self.db_path) as connection:
            metadata_raw = connection.execute(
                "SELECT value FROM metadata WHERE key = 'invoices_by_job'"
            ).fetchone()[0]
            metadata = json.loads(metadata_raw)
            metadata.pop(job.job_id, None)
            connection.execute(
                "UPDATE metadata SET value = ? WHERE key = 'invoices_by_job'",
                (json.dumps(metadata),),
            )
            connection.commit()
        report = self._build_service().verify_persistence_health()
        self.assertFalse(report["ok"])
        self.assertTrue(any(finding["code"] == "JOB_INDEX_MISSING_ENTRY" for finding in report["findings"]))
        self.assertTrue(any("invoices_by_job" in finding["message"] for finding in report["findings"]))
        self.assertEqual(invoice.invoice_id, "INV-001")

    def test_sqlite_health_check_flags_approval_owner_out_of_route(self) -> None:
        service = self._build_service()
        planner, finance, procurement = self._seed_service(service)
        order = service.create_order(
            planner,
            OrderInput(
                order_id="ORD-001",
                trip_no="TRIP-001",
                plant_id="PLANT-001",
                business_unit="BU-001",
                route_id="ROUTE-001",
                supplier_id="SUP-001",
                requested_currency="USD",
                planned_quantity=100,
            ),
            contract_id="CTR-001",
            supplier_id="SUP-001",
        )
        load_file, load_job = service.create_file_and_job(
            planner,
            kind=FileKind.LOADING_RATE,
            owner_entity_id=order.order_id,
            filename="load.png",
            provider="cv-provider",
            callback_key="cb-approval-owner-drift-load",
        )
        record = service.begin_loading_rate_record(order.order_id, load_file.file_id, load_job.job_id)
        service.complete_loading_rate_job(record.record_id, ai_result=84, callback_key="cb-approval-owner-drift-load")
        service.confirm_loading_rate(planner, record.record_id, confirmed_result=86, expected_version=1)
        file_record, job = service.create_file_and_job(
            finance,
            kind=FileKind.INVOICE,
            owner_entity_id=order.order_id,
            filename="invoice.pdf",
            provider="ocr-provider",
            callback_key="cb-approval-owner-drift",
        )
        invoice = service.begin_invoice(
            InvoiceInput(
                invoice_id="INV-OWNER",
                order_id=order.order_id,
                amount_total=109.0,
                currency="USD",
            ),
            file_record.file_id,
            job.job_id,
        )
        service.parse_invoice_job(
            invoice.invoice_id,
            parsed_payload={"invoice_no": "A-1"},
            callback_key="cb-approval-owner-drift",
        )
        service.match_invoice(invoice.invoice_id)
        service.evaluate_tolerance(invoice.invoice_id)
        approval = service.submit_approval(finance, invoice.invoice_id)
        service.decide_approval(
            finance,
            approval.approval_id,
            action=ApprovalAction.TRANSFER,
            expected_version=1,
            transfer_to="procurement-1",
            note="Need procurement review",
        )
        with sqlite3.connect(self.db_path) as connection:
            connection.execute(
                """
                UPDATE approvals
                SET current_owner = ?, current_step_owner_id = ?
                WHERE approval_id = ?
                """,
                ("rogue-user", "rogue-user", approval.approval_id),
            )
            connection.commit()
        report = self._build_service().verify_persistence_health()
        self.assertFalse(report["ok"])
        self.assertTrue(any(finding["code"] == "APPROVAL_OWNER_OUT_OF_ROUTE" for finding in report["findings"]))

    def test_cli_health_check_reports_healthy_database(self) -> None:
        service = self._build_service()
        planner, _, _ = self._seed_service(service)
        service.create_order(
            planner,
            OrderInput(
                order_id="ORD-001",
                trip_no="TRIP-001",
                plant_id="PLANT-001",
                business_unit="BU-001",
                route_id="ROUTE-001",
                supplier_id="SUP-001",
                requested_currency="USD",
                planned_quantity=100,
            ),
            contract_id="CTR-001",
            supplier_id="SUP-001",
        )
        result = self._run_healthcheck_cli()
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["issues"], [])
        self.assertEqual(payload["findings"], [])
        self.assertEqual(payload["summary"]["error_count"], 0)

    def test_cli_health_check_requires_src_path_in_pure_src_layout(self) -> None:
        service = self._build_service()
        planner, _, _ = self._seed_service(service)
        service.create_order(
            planner,
            OrderInput(
                order_id="ORD-001",
                trip_no="TRIP-001",
                plant_id="PLANT-001",
                business_unit="BU-001",
                route_id="ROUTE-001",
                supplier_id="SUP-001",
                requested_currency="USD",
                planned_quantity=100,
            ),
            contract_id="CTR-001",
            supplier_id="SUP-001",
        )
        result = self._run_healthcheck_cli_without_pythonpath()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("No module named gtms_backbone", result.stderr)

    def test_cli_health_check_reports_unhealthy_database(self) -> None:
        service = self._build_service()
        planner, _, _ = self._seed_service(service)
        order = service.create_order(
            planner,
            OrderInput(
                order_id="ORD-001",
                trip_no="TRIP-001",
                plant_id="PLANT-001",
                business_unit="BU-001",
                route_id="ROUTE-001",
                supplier_id="SUP-001",
                requested_currency="USD",
                planned_quantity=100,
            ),
            contract_id="CTR-001",
            supplier_id="SUP-001",
        )
        service.create_file_and_job(
            planner,
            kind=FileKind.LOADING_RATE,
            owner_entity_id=order.order_id,
            filename="load.png",
            provider="cv-provider",
            callback_key="cb-cli-health",
        )
        with sqlite3.connect(self.db_path) as connection:
            connection.execute(
                """
                UPDATE metadata
                SET value = ?
                WHERE key = 'upload_index'
                """,
                (json.dumps({"loading_rate|ORD-001|load.png|cv-provider|cb-cli-health": ["FIL-XXX", "JOB-XXX"]}),),
            )
            connection.commit()
        result = self._run_healthcheck_cli()
        self.assertNotEqual(result.returncode, 0)
        payload = json.loads(result.stdout)
        self.assertFalse(payload["ok"])
        self.assertTrue(any("upload_index" in issue for issue in payload["issues"]))

    def test_sqlite_records_schema_version_for_fresh_database(self) -> None:
        service = self._build_service()
        with sqlite3.connect(self.db_path) as connection:
            row = connection.execute(
                "SELECT value FROM metadata WHERE key = 'schema_version'"
            ).fetchone()
        del service
        self.assertIsNotNone(row)
        self.assertEqual(int(row[0]), CURRENT_SCHEMA_VERSION)

    def test_sqlite_persistence_restores_approval_state_and_history(self) -> None:
        service = self._build_service()
        planner, finance, procurement = self._seed_service(service)
        order = service.create_order(
            planner,
            OrderInput(
                order_id="ORD-001",
                trip_no="TRIP-001",
                plant_id="PLANT-001",
                business_unit="BU-001",
                route_id="ROUTE-001",
                supplier_id="SUP-001",
                requested_currency="USD",
                planned_quantity=100,
            ),
            contract_id="CTR-001",
            supplier_id="SUP-001",
        )
        load_file, load_job = service.create_file_and_job(
            planner,
            kind=FileKind.LOADING_RATE,
            owner_entity_id=order.order_id,
            filename="load.png",
            provider="cv-provider",
            callback_key="cb-load-2",
        )
        record = service.begin_loading_rate_record(order.order_id, load_file.file_id, load_job.job_id)
        service.complete_loading_rate_job(record.record_id, ai_result=84, callback_key="cb-load-2")
        service.confirm_loading_rate(planner, record.record_id, confirmed_result=86, expected_version=1)
        file_record, job = service.create_file_and_job(
            finance,
            kind=FileKind.INVOICE,
            owner_entity_id=order.order_id,
            filename="invoice.pdf",
            provider="ocr-provider",
            callback_key="cb-invoice-1",
        )
        invoice = service.begin_invoice(
            InvoiceInput(
                invoice_id="INV-001",
                order_id=order.order_id,
                amount_total=109.0,
                currency="USD",
            ),
            file_record.file_id,
            job.job_id,
        )
        service.parse_invoice_job(
            invoice.invoice_id,
            parsed_payload={"invoice_no": "A-1"},
            callback_key="cb-invoice-1",
        )
        service.match_invoice(invoice.invoice_id)
        service.evaluate_tolerance(invoice.invoice_id)
        approval = service.submit_approval(finance, invoice.invoice_id)

        reloaded = self._build_service()
        persisted_approval = reloaded.approvals[approval.approval_id]
        self.assertEqual(persisted_approval.current_step.owner_id, "finance-1")
        reloaded.decide_approval(
            finance,
            approval.approval_id,
            action=ApprovalAction.TRANSFER,
            expected_version=1,
            transfer_to="procurement-1",
            note="Need procurement review",
        )

        final_service = self._build_service()
        final_service.decide_approval(
            procurement,
            approval.approval_id,
            action=ApprovalAction.APPROVE,
            expected_version=2,
            note="Approved",
        )
        final_approval = final_service.approvals[approval.approval_id]
        self.assertEqual(final_approval.current_step.status, ApprovalStatus.APPROVED)
        self.assertEqual(
            [(entry.action.value, entry.from_owner, entry.to_owner) for entry in final_approval.history],
            [
                ("transfer", "finance-1", "procurement-1"),
                ("approve", "procurement-1", "procurement-1"),
            ],
        )

    def test_sqlite_uses_normalized_tables_for_core_workflow_records(self) -> None:
        service = self._build_service()
        planner, finance, _ = self._seed_service(service)
        order = service.create_order(
            planner,
            OrderInput(
                order_id="ORD-001",
                trip_no="TRIP-001",
                plant_id="PLANT-001",
                business_unit="BU-001",
                route_id="ROUTE-001",
                supplier_id="SUP-001",
                requested_currency="USD",
                planned_quantity=100,
            ),
            contract_id="CTR-001",
            supplier_id="SUP-001",
        )
        load_file, load_job = service.create_file_and_job(
            planner,
            kind=FileKind.LOADING_RATE,
            owner_entity_id=order.order_id,
            filename="load.png",
            provider="cv-provider",
            callback_key="cb-load-3",
        )
        record = service.begin_loading_rate_record(order.order_id, load_file.file_id, load_job.job_id)
        service.complete_loading_rate_job(record.record_id, ai_result=84, callback_key="cb-load-3")
        service.confirm_loading_rate(planner, record.record_id, confirmed_result=86, expected_version=1)
        file_record, job = service.create_file_and_job(
            finance,
            kind=FileKind.INVOICE,
            owner_entity_id=order.order_id,
            filename="invoice.pdf",
            provider="ocr-provider",
            callback_key="cb-invoice-3",
        )
        invoice = service.begin_invoice(
            InvoiceInput(
                invoice_id="INV-002",
                order_id=order.order_id,
                amount_total=109.0,
                currency="USD",
            ),
            file_record.file_id,
            job.job_id,
        )
        service.parse_invoice_job(
            invoice.invoice_id,
            parsed_payload={"invoice_no": "A-2"},
            callback_key="cb-invoice-3",
        )
        service.match_invoice(invoice.invoice_id)
        service.evaluate_tolerance(invoice.invoice_id)
        approval = service.submit_approval(finance, invoice.invoice_id)

        connection = sqlite3.connect(self.db_path)
        try:
            order_row = connection.execute(
                "SELECT order_id, status, snapshot_contract_version FROM orders WHERE order_id = ?",
                (order.order_id,),
            ).fetchone()
            approval_row = connection.execute(
                "SELECT approval_id, status, current_step_owner_id FROM approvals WHERE approval_id = ?",
                (approval.approval_id,),
            ).fetchone()
            file_row = connection.execute(
                "SELECT file_id, kind, status, owner_entity_id FROM files WHERE file_id = ?",
                (file_record.file_id,),
            ).fetchone()
            job_row = connection.execute(
                "SELECT job_id, status, provider, callback_key FROM jobs WHERE job_id = ?",
                (job.job_id,),
            ).fetchone()
            loading_rate_row = connection.execute(
                "SELECT record_id, status, confirmed_by FROM loading_rates WHERE record_id = ?",
                (record.record_id,),
            ).fetchone()
            invoice_row = connection.execute(
                "SELECT invoice_id, status, currency FROM invoices WHERE invoice_id = ?",
                (invoice.invoice_id,),
            ).fetchone()
            contract_row = connection.execute(
                "SELECT contract_id, version, route_id FROM contracts WHERE contract_id = ?",
                ("CTR-001",),
            ).fetchone()
            supplier_row = connection.execute(
                "SELECT supplier_id, version, default_currency FROM suppliers WHERE supplier_id = ?",
                ("SUP-001",),
            ).fetchone()
            tolerance_rule_row = connection.execute(
                "SELECT rule_id, scope, threshold_value FROM tolerance_rules WHERE rule_id = ?",
                ("TOL-ROUTE",),
            ).fetchone()
            user_row = connection.execute(
                "SELECT user_id, role FROM users WHERE user_id = ?",
                ("finance-1",),
            ).fetchone()
            audit_count = connection.execute("SELECT COUNT(*) FROM audit_events").fetchone()[0]
            legacy_order_count = connection.execute(
                "SELECT COUNT(*) FROM state_entries WHERE collection = 'orders'"
            ).fetchone()[0]
            legacy_approval_count = connection.execute(
                "SELECT COUNT(*) FROM state_entries WHERE collection = 'approvals'"
            ).fetchone()[0]
            legacy_file_count = connection.execute(
                "SELECT COUNT(*) FROM state_entries WHERE collection = 'files'"
            ).fetchone()[0]
            legacy_job_count = connection.execute(
                "SELECT COUNT(*) FROM state_entries WHERE collection = 'jobs'"
            ).fetchone()[0]
            legacy_loading_rate_count = connection.execute(
                "SELECT COUNT(*) FROM state_entries WHERE collection = 'loading_rates'"
            ).fetchone()[0]
            legacy_invoice_count = connection.execute(
                "SELECT COUNT(*) FROM state_entries WHERE collection = 'invoices'"
            ).fetchone()[0]
            legacy_contract_count = connection.execute(
                "SELECT COUNT(*) FROM state_entries WHERE collection = 'contracts'"
            ).fetchone()[0]
            legacy_supplier_count = connection.execute(
                "SELECT COUNT(*) FROM state_entries WHERE collection = 'suppliers'"
            ).fetchone()[0]
            legacy_tolerance_rule_count = connection.execute(
                "SELECT COUNT(*) FROM state_entries WHERE collection = 'tolerance_rules'"
            ).fetchone()[0]
            legacy_user_count = connection.execute(
                "SELECT COUNT(*) FROM state_entries WHERE collection = 'users'"
            ).fetchone()[0]
            legacy_audit_count = connection.execute(
                "SELECT COUNT(*) FROM state_entries WHERE collection = 'audit_log'"
            ).fetchone()[0]
        finally:
            connection.close()

        self.assertEqual(order_row, ("ORD-001", "approval_ready", 3))
        self.assertEqual(approval_row, (approval.approval_id, "routed", "finance-1"))
        self.assertEqual(file_row, (file_record.file_id, "invoice", "linked", "ORD-001"))
        self.assertEqual(job_row, (job.job_id, "succeeded", "ocr-provider", "cb-invoice-3"))
        self.assertEqual(loading_rate_row, (record.record_id, "confirmed", "planner-1"))
        self.assertEqual(invoice_row, ("INV-002", "submitted_for_approval", "USD"))
        self.assertEqual(contract_row, ("CTR-001", 3, "ROUTE-001"))
        self.assertEqual(supplier_row, ("SUP-001", 7, "USD"))
        self.assertEqual(tolerance_rule_row, ("TOL-ROUTE", "route", 10.0))
        self.assertEqual(user_row, ("finance-1", "finance"))
        self.assertGreater(audit_count, 0)
        self.assertEqual(legacy_order_count, 0)
        self.assertEqual(legacy_approval_count, 0)
        self.assertEqual(legacy_file_count, 0)
        self.assertEqual(legacy_job_count, 0)
        self.assertEqual(legacy_loading_rate_count, 0)
        self.assertEqual(legacy_invoice_count, 0)
        self.assertEqual(legacy_contract_count, 0)
        self.assertEqual(legacy_supplier_count, 0)
        self.assertEqual(legacy_tolerance_rule_count, 0)
        self.assertEqual(legacy_user_count, 0)
        self.assertEqual(legacy_audit_count, 0)

    def test_sqlite_migrates_version_1_database_to_current_schema(self) -> None:
        with sqlite3.connect(self.db_path) as connection:
            connection.executescript(
                """
                CREATE TABLE metadata (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );
                CREATE TABLE state_entries (
                    collection TEXT NOT NULL,
                    entity_id TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    PRIMARY KEY (collection, entity_id)
                );
                CREATE TABLE orders (
                    order_id TEXT PRIMARY KEY,
                    trip_no TEXT NOT NULL,
                    plant_id TEXT NOT NULL,
                    business_unit TEXT NOT NULL,
                    route_id TEXT NOT NULL,
                    supplier_id TEXT NOT NULL,
                    requested_currency TEXT NOT NULL,
                    planned_quantity INTEGER NOT NULL,
                    status TEXT NOT NULL,
                    audit_version INTEGER NOT NULL,
                    snapshot_contract_id TEXT NOT NULL,
                    snapshot_contract_version INTEGER NOT NULL,
                    snapshot_contract_effective_date TEXT NOT NULL,
                    snapshot_supplier_id TEXT NOT NULL,
                    snapshot_supplier_version INTEGER NOT NULL,
                    snapshot_supplier_effective_date TEXT NOT NULL,
                    snapshot_currency_basis TEXT NOT NULL,
                    snapshot_rate_basis TEXT NOT NULL,
                    snapshot_route_id TEXT NOT NULL,
                    snapshot_plant_id TEXT NOT NULL,
                    snapshot_business_unit TEXT NOT NULL
                );
                CREATE TABLE approvals (
                    approval_id TEXT PRIMARY KEY,
                    invoice_id TEXT NOT NULL,
                    status TEXT NOT NULL,
                    route_group_key TEXT NOT NULL,
                    route_data_scope_basis TEXT NOT NULL,
                    route_candidate_approvers TEXT NOT NULL,
                    current_step_key TEXT,
                    current_step_group_key TEXT,
                    current_step_owner_id TEXT,
                    current_step_candidate_approvers TEXT,
                    current_step_status TEXT,
                    current_step_entered_at TEXT,
                    current_owner TEXT,
                    version INTEGER NOT NULL
                );
                CREATE TABLE approval_history (
                    approval_id TEXT NOT NULL,
                    sequence_no INTEGER NOT NULL,
                    action TEXT NOT NULL,
                    actor_id TEXT NOT NULL,
                    at TEXT NOT NULL,
                    step_key TEXT NOT NULL,
                    status_after TEXT NOT NULL,
                    from_owner TEXT,
                    to_owner TEXT,
                    note TEXT,
                    PRIMARY KEY (approval_id, sequence_no)
                );
                CREATE TABLE audit_events (
                    event_id TEXT PRIMARY KEY,
                    entity_type TEXT NOT NULL,
                    entity_id TEXT NOT NULL,
                    action TEXT NOT NULL,
                    actor_id TEXT NOT NULL,
                    detail_json TEXT NOT NULL,
                    at TEXT NOT NULL
                );
                """
            )
            connection.execute(
                "INSERT INTO metadata (key, value) VALUES ('schema_version', '1')"
            )
            connection.execute(
                """
                INSERT INTO orders (
                    order_id, trip_no, plant_id, business_unit, route_id, supplier_id,
                    requested_currency, planned_quantity, status, audit_version,
                    snapshot_contract_id, snapshot_contract_version, snapshot_contract_effective_date,
                    snapshot_supplier_id, snapshot_supplier_version, snapshot_supplier_effective_date,
                    snapshot_currency_basis, snapshot_rate_basis, snapshot_route_id,
                    snapshot_plant_id, snapshot_business_unit
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    "ORD-LEGACY",
                    "TRIP-LEGACY",
                    "PLANT-001",
                    "BU-001",
                    "ROUTE-001",
                    "SUP-001",
                    "USD",
                    100,
                    "created",
                    1,
                    "CTR-001",
                    3,
                    "2026-03-01",
                    "SUP-001",
                    7,
                    "2026-02-15",
                    "USD",
                    "per_trip",
                    "ROUTE-001",
                    "PLANT-001",
                    "BU-001",
                ),
            )
            connection.commit()

        migrated = self._build_service()
        self.assertIn("ORD-LEGACY", migrated.orders)
        with sqlite3.connect(self.db_path) as connection:
            version_row = connection.execute(
                "SELECT value FROM metadata WHERE key = 'schema_version'"
            ).fetchone()
            files_table = connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'files'"
            ).fetchone()
            invoices_table = connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'invoices'"
            ).fetchone()
        del migrated
        self.assertEqual(int(version_row[0]), CURRENT_SCHEMA_VERSION)
        self.assertIsNotNone(files_table)
        self.assertIsNotNone(invoices_table)

    def test_sqlite_upgrade_creates_pre_migration_backup_metadata(self) -> None:
        with sqlite3.connect(self.db_path) as connection:
            connection.executescript(
                """
                CREATE TABLE metadata (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );
                CREATE TABLE orders (
                    order_id TEXT PRIMARY KEY,
                    trip_no TEXT NOT NULL,
                    plant_id TEXT NOT NULL,
                    business_unit TEXT NOT NULL,
                    route_id TEXT NOT NULL,
                    supplier_id TEXT NOT NULL,
                    requested_currency TEXT NOT NULL,
                    planned_quantity INTEGER NOT NULL,
                    status TEXT NOT NULL,
                    audit_version INTEGER NOT NULL,
                    snapshot_contract_id TEXT NOT NULL,
                    snapshot_contract_version INTEGER NOT NULL,
                    snapshot_contract_effective_date TEXT NOT NULL,
                    snapshot_supplier_id TEXT NOT NULL,
                    snapshot_supplier_version INTEGER NOT NULL,
                    snapshot_supplier_effective_date TEXT NOT NULL,
                    snapshot_currency_basis TEXT NOT NULL,
                    snapshot_rate_basis TEXT NOT NULL,
                    snapshot_route_id TEXT NOT NULL,
                    snapshot_plant_id TEXT NOT NULL,
                    snapshot_business_unit TEXT NOT NULL
                );
                CREATE TABLE approvals (
                    approval_id TEXT PRIMARY KEY,
                    invoice_id TEXT NOT NULL,
                    status TEXT NOT NULL,
                    route_group_key TEXT NOT NULL,
                    route_data_scope_basis TEXT NOT NULL,
                    route_candidate_approvers TEXT NOT NULL,
                    current_step_key TEXT,
                    current_step_group_key TEXT,
                    current_step_owner_id TEXT,
                    current_step_candidate_approvers TEXT,
                    current_step_status TEXT,
                    current_step_entered_at TEXT,
                    current_owner TEXT,
                    version INTEGER NOT NULL
                );
                CREATE TABLE approval_history (
                    approval_id TEXT NOT NULL,
                    sequence_no INTEGER NOT NULL,
                    action TEXT NOT NULL,
                    actor_id TEXT NOT NULL,
                    at TEXT NOT NULL,
                    step_key TEXT NOT NULL,
                    status_after TEXT NOT NULL,
                    from_owner TEXT,
                    to_owner TEXT,
                    note TEXT,
                    PRIMARY KEY (approval_id, sequence_no)
                );
                CREATE TABLE audit_events (
                    event_id TEXT PRIMARY KEY,
                    entity_type TEXT NOT NULL,
                    entity_id TEXT NOT NULL,
                    action TEXT NOT NULL,
                    actor_id TEXT NOT NULL,
                    detail_json TEXT NOT NULL,
                    at TEXT NOT NULL
                );
                """
            )
            connection.execute(
                "INSERT INTO metadata (key, value) VALUES ('schema_version', '1')"
            )
            connection.execute(
                """
                INSERT INTO orders (
                    order_id, trip_no, plant_id, business_unit, route_id, supplier_id,
                    requested_currency, planned_quantity, status, audit_version,
                    snapshot_contract_id, snapshot_contract_version, snapshot_contract_effective_date,
                    snapshot_supplier_id, snapshot_supplier_version, snapshot_supplier_effective_date,
                    snapshot_currency_basis, snapshot_rate_basis, snapshot_route_id,
                    snapshot_plant_id, snapshot_business_unit
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    "ORD-BACKUP",
                    "TRIP-BACKUP",
                    "PLANT-001",
                    "BU-001",
                    "ROUTE-001",
                    "SUP-001",
                    "USD",
                    100,
                    "created",
                    1,
                    "CTR-001",
                    3,
                    "2026-03-01",
                    "SUP-001",
                    7,
                    "2026-02-15",
                    "USD",
                    "per_trip",
                    "ROUTE-001",
                    "PLANT-001",
                    "BU-001",
                ),
            )
            connection.commit()

        migrated = self._build_service()
        self.assertIn("ORD-BACKUP", migrated.orders)
        with sqlite3.connect(self.db_path) as connection:
            backup_path_row = connection.execute(
                "SELECT value FROM metadata WHERE key = 'last_pre_migration_backup_path'"
            ).fetchone()
            backup_version_row = connection.execute(
                "SELECT value FROM metadata WHERE key = 'last_pre_migration_backup_from_version'"
            ).fetchone()
        del migrated
        self.assertIsNotNone(backup_path_row)
        self.assertIsNotNone(backup_version_row)
        backup_path = json.loads(backup_path_row[0])
        backup_version = json.loads(backup_version_row[0])
        self.assertTrue(os.path.exists(backup_path), backup_path)
        self.assertEqual(backup_version, 1)

    def test_sqlite_migrates_version_3_reference_state_entries_to_tables(self) -> None:
        legacy_contract = {
            "contract_id": "CTR-LEGACY",
            "version": 5,
            "route_id": "ROUTE-LEGACY",
            "supplier_id": "SUP-LEGACY",
            "plant_id": "PLANT-001",
            "business_unit": "BU-001",
            "effective_date": "2026-03-01",
            "currency_basis": "USD",
            "rate_basis": "per_trip",
        }
        legacy_supplier = {
            "supplier_id": "SUP-LEGACY",
            "version": 9,
            "effective_date": "2026-02-15",
            "quality_status": "approved",
            "default_currency": "USD",
        }
        legacy_rule = {
            "rule_id": "TOL-LEGACY",
            "scope": "route",
            "scope_value": "ROUTE-LEGACY",
            "tolerance_type": "percentage",
            "threshold_value": 12,
            "priority": 2,
        }
        legacy_user = {
            "user_id": "user-legacy",
            "role": "finance",
            "allowed_plants": ["PLANT-001"],
            "allowed_suppliers": ["SUP-LEGACY"],
            "allowed_bu": ["BU-001"],
            "approval_groups": ["finance"],
        }
        with sqlite3.connect(self.db_path) as connection:
            connection.executescript(
                """
                CREATE TABLE metadata (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );
                CREATE TABLE state_entries (
                    collection TEXT NOT NULL,
                    entity_id TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    PRIMARY KEY (collection, entity_id)
                );
                """
            )
            connection.execute(
                "INSERT INTO metadata (key, value) VALUES ('schema_version', '3')"
            )
            connection.executemany(
                "INSERT INTO state_entries (collection, entity_id, payload) VALUES (?, ?, ?)",
                [
                    ("contracts", "CTR-LEGACY", json.dumps(legacy_contract, sort_keys=True)),
                    ("suppliers", "SUP-LEGACY", json.dumps(legacy_supplier, sort_keys=True)),
                    ("tolerance_rules", "TOL-LEGACY", json.dumps(legacy_rule, sort_keys=True)),
                    ("users", "user-legacy", json.dumps(legacy_user, sort_keys=True)),
                ],
            )
            connection.commit()

        migrated = self._build_service()
        self.assertIn("CTR-LEGACY", migrated.contracts)
        self.assertIn("SUP-LEGACY", migrated.suppliers)
        self.assertIn("TOL-LEGACY", migrated.tolerance_rules)
        self.assertIn("user-legacy", migrated.users)
        with sqlite3.connect(self.db_path) as connection:
            version_row = connection.execute(
                "SELECT value FROM metadata WHERE key = 'schema_version'"
            ).fetchone()
            contract_row = connection.execute(
                "SELECT contract_id, version FROM contracts WHERE contract_id = 'CTR-LEGACY'"
            ).fetchone()
            user_row = connection.execute(
                "SELECT user_id, role FROM users WHERE user_id = 'user-legacy'"
            ).fetchone()
            legacy_ref_count = connection.execute(
                """
                SELECT COUNT(*) FROM state_entries
                WHERE collection IN ('contracts', 'suppliers', 'tolerance_rules', 'users')
                """
            ).fetchone()[0]
        del migrated
        self.assertEqual(int(version_row[0]), CURRENT_SCHEMA_VERSION)
        self.assertEqual(contract_row, ("CTR-LEGACY", 5))
        self.assertEqual(user_row, ("user-legacy", "finance"))
        self.assertEqual(legacy_ref_count, 0)


if __name__ == "__main__":
    unittest.main()


