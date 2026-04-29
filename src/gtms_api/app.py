from __future__ import annotations

import csv
from copy import deepcopy
from dataclasses import asdict
from datetime import datetime, timedelta, timezone
from io import StringIO
from pathlib import Path
from time import perf_counter
from typing import Any
from uuid import uuid4

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse, JSONResponse, Response

from gtms_backbone import (
    ApprovalAction,
    ApprovalStatus,
    AuthorizationError,
    BackboneService,
    ConflictError,
    ContractReference,
    FileKind,
    InvoiceInput,
    NotFoundError,
    OrderInput,
    OrderStatus,
    Role,
    RoutingCandidateStatus,
    RoutingDecisionAction,
    RoutingOrderSnapshot,
    SupplierReference,
    ToleranceRule,
    ToleranceScope,
    ToleranceType,
    UserContext,
    ValidationError,
)

from .seed import ensure_seeded, user_profile_map
from .state import SupplementalStateStore
from gtms_routing import (
    StubAiRoutingPlanner,
    build_dynamic_snapshot,
    build_order_baseline_summary,
    build_shadow_report,
    estimate_transit_hours,
    rank_candidates,
    validate_candidates,
)
from gtms_loading_ai import build_loading_rate_ai_result
from gtms_loading_ai import build_ai_prediction_answer
from gtms_loading_ai import build_ai_business_board_result
from gtms_loading_ai.config import get_ai_service_config_status, validate_ai_service_deployment, ai_service_config_exists


ROOT_DIR = Path(__file__).resolve().parents[2]
CLIENT_DIR = ROOT_DIR / "client"
RUNTIME_DIR = ROOT_DIR / ".omx" / "runtime"
DEFAULT_DB_PATH = str(RUNTIME_DIR / "gtms-backbone.db")
DEFAULT_STATE_PATH = str(RUNTIME_DIR / "gtms-api-state.json")


def _utc_now() -> datetime:
    return datetime.now(tz=timezone.utc)


def _iso(dt: datetime | None) -> str | None:
    return dt.isoformat() if dt else None


class ApiEnvironment:
    def __init__(self, db_path: str | None = None, state_path: str | None = None, ai_config_path: str | None = None) -> None:
        RUNTIME_DIR.mkdir(parents=True, exist_ok=True)
        self.service = BackboneService(db_path=db_path or DEFAULT_DB_PATH)
        self.store = SupplementalStateStore(state_path or DEFAULT_STATE_PATH)
        self.ai_config_path = ai_config_path
        ensure_seeded(self.service, self.store)

    @property
    def profiles(self) -> dict[str, dict[str, Any]]:
        return user_profile_map(self.store)

    def profile(self, user_id: str) -> dict[str, Any]:
        profile = self.profiles.get(user_id)
        if profile is None:
            raise HTTPException(status_code=404, detail=f"user profile {user_id} not found")
        return profile

    def user_context(self, user_id: str):
        context = self.service.users.get(user_id)
        if context is None:
            raise HTTPException(status_code=404, detail=f"user {user_id} not found")
        return context

    def activity_feed(self, limit: int = 20) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        profiles = self.profiles
        for event in reversed(self.service.audit_log[-limit * 4 :]):
            actor = profiles.get(event.actor_id, {})
            items.append(
                {
                    "id": event.event_id,
                    "timestamp": event.at.isoformat(),
                    "time": event.at.strftime("%Y-%m-%d %H:%M:%S"),
                    "user": actor.get("name", event.actor_id),
                    "entityType": event.entity_type,
                    "entityId": event.entity_id,
                    "action": event.action,
                    "detail": event.detail,
                    "type": "audit",
                }
            )
        return items[:limit]

    def translations_by_language(self) -> dict[str, dict[str, str]]:
        catalog: dict[str, dict[str, str]] = {}
        for item in self.store.get_language_entries():
            language = str(item.get("language") or "")
            key = str(item.get("key") or "")
            value = str(item.get("value") or "")
            if not language or not key:
                continue
            catalog.setdefault(language, {})[key] = value
        return catalog

    def ai_prediction_workspace_view(
        self,
        *,
        user_id: str,
        agent_key: str | None = None,
        filters: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        workspace = self.store.get_ai_prediction_workspace()
        agents = workspace.get("agents", [])
        if not agents:
            raise HTTPException(status_code=404, detail="AI prediction workspace not configured")
        agent = next((item for item in agents if item["key"] == agent_key), agents[0])
        default_plants = workspace.get("defaultPlantByAgent", {})
        selected_filters = {
            "period": filters.get("period") if filters else None,
            "plantId": filters.get("plantId") if filters else None,
            "routeId": filters.get("routeId") if filters else None,
            "supplierId": filters.get("supplierId") if filters else None,
        }
        filter_options = workspace.get("filterOptions", {})
        if not selected_filters["period"] and filter_options.get("periods"):
            selected_filters["period"] = filter_options["periods"][-1]
        selected_period = str(selected_filters["period"] or workspace.get("defaultPeriod") or "")
        period_bundle = (workspace.get("periodData") or {}).get(selected_period) or {}
        if not selected_filters["plantId"]:
            selected_filters["plantId"] = default_plants.get(agent["key"])
        if not selected_filters["plantId"] and filter_options.get("plants"):
            selected_filters["plantId"] = filter_options["plants"][0]["value"]
        selected_filters["routeId"] = selected_filters["routeId"] or ""
        selected_filters["supplierId"] = selected_filters["supplierId"] or ""
        plant_id = str(selected_filters["plantId"] or "")
        plant_meta = next((item for item in workspace.get("plants", []) if item["value"] == plant_id), None)
        views_by_plant = (period_bundle.get("viewsByAgent", {}) or {}).get(agent["key"]) or agent.get("viewsByPlant", {})
        plant_view = deepcopy(views_by_plant.get(plant_id) or next(iter(views_by_plant.values()), {}))
        merged_filter_options = {
            **filter_options,
            "routes": deepcopy(filter_options.get("routesByPlant", {}).get(plant_id, [])),
            "suppliers": deepcopy(filter_options.get("suppliersByPlant", {}).get(plant_id, [])),
        }
        history = self.store.get_ai_prediction_history(user_id, agent["key"])
        return {
            "agent": {
                "key": agent["key"],
                "label": agent["label"],
                "description": agent["description"],
            },
            "agents": [
                {"key": item["key"], "label": item["label"], "description": item["description"]}
                for item in agents
            ],
            "filters": selected_filters,
            "meta": {"filterOptions": merged_filter_options},
            "currentPlant": deepcopy(plant_meta) if plant_meta else None,
            "leftPane": plant_view.get("leftPane", {}),
            "centerPane": plant_view.get("centerPane", {}),
            "rightPane": {
                "intro": agent["intro"],
                "quickPrompts": list(plant_view.get("quickPrompts", [])),
                "conversation": [
                    {
                        "role": "assistant",
                        "content": f"您好，我是 {agent['label']}，当前上下文为 {plant_meta['label'] if plant_meta else '当前工厂'}。",
                    },
                    *history,
                ],
            },
        }

    def _normalize_ai_business_board_filters(
        self,
        workspace: dict[str, Any],
        filters: dict[str, Any] | None = None,
        *,
        strict: bool = False,
    ) -> dict[str, str]:
        filter_options = workspace.get("filterOptions", {})
        periods = [str(item) for item in filter_options.get("periods", [])]
        plants = [str(item.get("value") or "") for item in filter_options.get("plants", [])]
        domains = [str(item.get("value") or "") for item in filter_options.get("domains", [])]
        incoming = {
            "period": str((filters or {}).get("period") or ""),
            "plantId": str((filters or {}).get("plantId") or ""),
            "domain": str((filters or {}).get("domain") or ""),
        }

        def _select(value: str, options: list[str], default: str, label: str) -> str:
            if value:
                if value in options:
                    return value
                if strict:
                    raise HTTPException(status_code=400, detail=f"AI business board {label} not supported")
            return default

        return {
            "period": _select(incoming["period"], periods, str(workspace.get("defaultPeriod") or periods[-1]), "period"),
            "plantId": _select(incoming["plantId"], plants, plants[0], "plant"),
            "domain": _select(incoming["domain"], domains, str(workspace.get("defaultDomain") or domains[0]), "domain"),
        }

    def _build_ai_business_board_shell(
        self,
        *,
        workspace: dict[str, Any],
        filters: dict[str, str],
        session: dict[str, Any] | None,
    ) -> dict[str, Any]:
        plant_meta = next((item for item in workspace.get("filterOptions", {}).get("plants", []) if item.get("value") == filters["plantId"]), None)
        domain_meta = next((item for item in workspace.get("domains", []) if item.get("value") == filters["domain"]), None) or {}
        board = deepcopy((session or {}).get("board") or {})
        if not board:
            board = {
                "title": "",
                "summary": "",
                "scope": {
                    "period": filters["period"],
                    "plantId": filters["plantId"],
                    "plantLabel": str((plant_meta or {}).get("label") or filters["plantId"]),
                    "domain": filters["domain"],
                    "domainLabel": str(domain_meta.get("label") or filters["domain"]),
                },
                "modules": [],
                "suggestedQuestions": [],
            }
        conversation = list((session or {}).get("conversation") or [])
        return {
            "page": deepcopy(workspace.get("page") or {}),
            "filters": filters,
            "meta": {"filterOptions": deepcopy(workspace.get("filterOptions") or {})},
            "currentPlant": deepcopy(plant_meta) if plant_meta else None,
            "session": {
                "sessionId": str((session or {}).get("sessionId") or f"AIB-{uuid4().hex[:8]}"),
                "boardRevision": int((session or {}).get("boardRevision") or 0),
            },
            "leftPane": {
                "title": "当前看板上下文",
                "scopeItems": [
                    {"label": "时间范围", "value": filters["period"]},
                    {"label": "工厂", "value": str((plant_meta or {}).get("label") or filters["plantId"])},
                    {"label": "业务域", "value": str(domain_meta.get("label") or filters["domain"])},
                ],
                "outline": [
                    {
                        "moduleId": item.get("moduleId"),
                        "title": item.get("title"),
                        "type": item.get("type"),
                    }
                    for item in board.get("modules", [])
                ],
                "recentChanges": list((session or {}).get("lastPatchOps") or []),
                "recommendedQuestions": list(board.get("suggestedQuestions") or (workspace.get("starterPromptsByDomain") or {}).get(filters["domain"]) or []),
            },
            "centerPane": {"board": board},
            "rightPane": {
                "intro": str(domain_meta.get("description") or "请用自然语言描述想查看的业务看板。"),
                "quickPrompts": list((workspace.get("starterPromptsByDomain") or {}).get(filters["domain"]) or []),
                "conversation": conversation,
            },
        }

    def ai_business_board_workspace_view(
        self,
        *,
        user_id: str,
        session_id: str | None = None,
        filters: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        workspace = self.store.get_ai_business_board_workspace()
        if not workspace:
            raise HTTPException(status_code=404, detail="AI business board workspace not configured")
        selected_filters = self._normalize_ai_business_board_filters(workspace, filters, strict=False)
        session = None
        if session_id:
            session = self.store.get_ai_business_board_session(session_id)
            if session is None or session.get("userId") != user_id:
                raise HTTPException(status_code=404, detail="AI business board session not found")
        return self._build_ai_business_board_shell(workspace=workspace, filters=selected_filters, session=session)

    def ai_business_board_query_result(self, payload: dict[str, Any], *, user_id: str) -> dict[str, Any]:
        workspace = self.store.get_ai_business_board_workspace()
        if not workspace:
            raise HTTPException(status_code=404, detail="AI business board workspace not configured")
        question = str(payload.get("question") or "").strip()
        if not question:
            raise HTTPException(status_code=400, detail="AI business board question is required")
        filters = self._normalize_ai_business_board_filters(
            workspace,
            payload.get("filters") if isinstance(payload.get("filters"), dict) else {},
            strict=True,
        )
        session_id = str(payload.get("sessionId") or "").strip()
        current_session = None
        if session_id:
            current_session = self.store.get_ai_business_board_session(session_id)
            if current_session is not None and current_session.get("userId") != user_id:
                raise HTTPException(status_code=404, detail="AI business board session not found")
            if current_session is not None and any(
                str((current_session.get("filters") or {}).get(key) or "") != filters[key] for key in ("period", "plantId", "domain")
            ):
                current_session = None
                session_id = ""

        started = perf_counter()
        result = build_ai_business_board_result(
            question=question,
            filters=filters,
            board_workspace=workspace,
            ai_prediction_workspace=self.store.get_ai_prediction_workspace(),
            current_session=current_session,
            config_path=self.ai_config_path,
        )
        latency_ms = int((perf_counter() - started) * 1000)
        board_revision = int((current_session or {}).get("boardRevision") or 0) + 1
        effective_session_id = session_id or f"AIB-{uuid4().hex[:8]}"
        conversation_item = {
            "role": "assistant",
            "content": result["assistantMessage"],
            "source": result.get("source"),
            "provider": result.get("provider"),
            "modelVersion": result.get("modelVersion"),
            "guardrailStatus": result.get("guardrailStatus"),
            "guardrailReason": result.get("guardrailReason"),
        }
        telemetry = {
            "eventId": f"AIB-{uuid4().hex[:8]}",
            "at": _utc_now().isoformat(),
            "sessionId": effective_session_id,
            "period": filters["period"],
            "plantId": filters["plantId"],
            "domain": filters["domain"],
            "source": result.get("source"),
            "provider": result.get("provider"),
            "modelVersion": result.get("modelVersion"),
            "guardrailStatus": result.get("guardrailStatus"),
            "guardrailReason": result.get("guardrailReason"),
            "latencyMs": latency_ms,
            "question": question,
        }
        self.store.append_ai_business_board_telemetry(telemetry)
        session_payload = {
            "sessionId": effective_session_id,
            "userId": user_id,
            "filters": filters,
            "boardRevision": board_revision,
            "board": result["board"],
            "conversation": [
                *((current_session or {}).get("conversation") or []),
                {"role": "user", "content": question},
                conversation_item,
            ],
            "lastPatchOps": deepcopy(result.get("patchOps") or []),
            "createdAt": str((current_session or {}).get("createdAt") or _utc_now().isoformat()),
            "updatedAt": _utc_now().isoformat(),
        }
        self.store.upsert_ai_business_board_session(session_payload)
        return {
            "session": {"sessionId": effective_session_id, "boardRevision": board_revision},
            "board": result["board"],
            "patchOps": result.get("patchOps") or [],
            "conversationItem": conversation_item,
            "telemetry": telemetry,
        }


    def ai_prediction_query_result(self, payload: dict[str, Any], *, user_id: str) -> dict[str, Any]:
        workspace = self.store.get_ai_prediction_workspace()
        agent_key = str(payload.get("agent") or "insight")
        agents = workspace.get("agents", [])
        agent = next((item for item in agents if item["key"] == agent_key), None)
        if agent is None:
            raise HTTPException(status_code=404, detail="AI prediction agent not found")
        started = perf_counter()
        answer = build_ai_prediction_answer(
            question=str(payload.get("question") or ""),
            agent_key=agent_key,
            workspace=workspace,
            skill=str(payload.get("skill") or "") or None,
            selected_record_id=str(payload.get("selectedRecordId") or "") or None,
            filters=payload.get("filters") if isinstance(payload.get("filters"), dict) else {},
            config_path=self.ai_config_path,
        )
        latency_ms = int((perf_counter() - started) * 1000)
        content_parts = [
            answer["summary"],
            "关键指标对比：" + "；".join(answer["metricComparisons"]),
            "异常定位：" + "；".join(answer["locationFindings"]),
            "趋势依据：" + "；".join(answer["trendEvidence"]),
            "原因拆解：" + "；".join(answer["causeBreakdown"]),
        ]
        telemetry = {
            "eventId": f"AIP-{uuid4().hex[:8]}",
            "at": _utc_now().isoformat(),
            "agent": agent["key"],
            "skill": answer.get("skill"),
            "skillRouteMode": answer.get("skillRouteMode"),
            "plantId": (payload.get("filters") or {}).get("plantId") if isinstance(payload.get("filters"), dict) else None,
            "source": answer.get("source"),
            "provider": answer.get("provider"),
            "modelVersion": answer.get("modelVersion"),
            "guardrailStatus": answer.get("guardrailStatus"),
            "guardrailReason": answer.get("guardrailReason"),
            "latencyMs": latency_ms,
            "selectedRecordId": payload.get("selectedRecordId"),
            "question": str(payload.get("question") or ""),
        }
        self.store.append_ai_prediction_telemetry(telemetry)
        conversation_item = {
            "role": "assistant",
            "content": "\n".join(part for part in content_parts if part),
            "agent": agent["key"],
            "skill": answer.get("skill"),
            "skillRouteMode": answer.get("skillRouteMode"),
            "question": str(payload.get("question") or ""),
            "selectedRecordId": payload.get("selectedRecordId"),
            "provider": answer.get("provider"),
            "modelVersion": answer.get("modelVersion"),
            "source": answer.get("source"),
            "guardrailStatus": answer.get("guardrailStatus"),
            "guardrailReason": answer.get("guardrailReason"),
        }
        self.store.append_ai_prediction_history(
            user_id=user_id,
            agent_key=agent["key"],
            entries=[
                {"role": "user", "content": str(payload.get("question") or "")},
                conversation_item,
            ],
        )
        return {
            "skill": answer.get("skill"),
            "skillRouteMode": answer.get("skillRouteMode"),
            "answer": answer,
            "telemetry": telemetry,
            "conversationItem": conversation_item,
        }

    def ai_prediction_telemetry(self, limit: int = 20) -> dict[str, Any]:
        items = list(reversed(self.store.get_ai_prediction_telemetry()))
        safe_limit = max(1, min(int(limit or 20), 200))
        return {"items": items[:safe_limit]}

    def approval_by_invoice(self, invoice_id: str) -> dict[str, Any] | None:
        for approval in self.service.approvals.values():
            if approval.invoice_id == invoice_id:
                return self.serialize_approval(approval)
        return None

    def order_status_view(self, order_id: str) -> tuple[str, str]:
        for approval in self.service.approvals.values():
            if self.service.invoices[approval.invoice_id].order_id != order_id:
                continue
            if approval.status is ApprovalStatus.APPROVED:
                return "OS006", "Completed"
            if approval.status is ApprovalStatus.REJECTED:
                return "OS008", "Exception"
            return "OS002", "In Approval"
        order = self.service.orders[order_id]
        if order.status is OrderStatus.APPROVAL_READY:
            return "OS007", "For Settlement"
        if order.status is OrderStatus.INVOICE_MATCHED:
            return "OS009", "Pending Review"
        if order.status is OrderStatus.LOADING_CONFIRMED:
            return "OS004", "Accepted"
        return "OS003", "Pending"

    def serialize_order(self, order_id: str) -> dict[str, Any]:
        order = self.service.orders[order_id]
        extras = self.store.get_order_extra(order_id)
        status_code, status_label = self.order_status_view(order_id)
        loading_records = [record for record in self.service.loading_rates.values() if record.order_id == order_id]
        confirmed_loading = loading_records[-1].confirmed_result if loading_records else None
        contract_meta = next(
            (item for item in self.store.get_contracts() if item["contractId"] == order.snapshot.contract_id),
            None,
        )
        supplier_meta = next(
            (item for item in self.store.get_suppliers() if item["supplierId"] == order.snapshot.supplier_id),
            None,
        )
        return {
            "orderId": order.order_id,
            "tripNo": order.trip_no,
            "status": status_code,
            "statusLabel": status_label,
            "requestedCurrency": order.requested_currency,
            "plannedQty": order.planned_quantity,
            "confirmedLoadingRate": confirmed_loading,
            "orderType": extras.get("orderType", "OUT"),
            "carrierId": extras.get("carrierId", order.supplier_id),
            "carrierName": extras.get("carrierName", supplier_meta["name"] if supplier_meta else order.supplier_id),
            "requesterEmail": extras.get("requesterEmail", self.profile("planner-1")["email"]),
            "routeDesc": extras.get("routeDesc", contract_meta["routeDesc"] if contract_meta else order.route_id),
            "fromCity": extras.get("fromCity", ""),
            "toCity": extras.get("toCity", ""),
            "trailerType": extras.get("trailerType", ""),
            "direction": extras.get("direction", "Outbound"),
            "pickupDate": extras.get("pickupDate", ""),
            "createTime": extras.get("createTime", ""),
            "deliveryQty": extras.get("deliveryQty", 0),
            "packagingType": extras.get("packagingType", ""),
            "contractId": order.snapshot.contract_id,
            "supplierId": order.snapshot.supplier_id,
            "snapshot": asdict(order.snapshot),
            "contract": contract_meta,
            "supplier": supplier_meta,
        }

    def serialize_loading_rate(self, record_id: str) -> dict[str, Any]:
        record = self.service.loading_rates[record_id]
        file_record = self.service.files[record.file_id]
        return {
            "id": record.record_id,
            "orderId": record.order_id,
            "photoUrl": file_record.filename,
            "aiResult": record.ai_result,
            "confidence": record.ai_confidence,
            "visualEvidence": record.visual_evidence,
            "provider": record.ai_provider,
            "modelVersion": record.ai_model_version,
            "manualReviewReason": record.manual_review_reason,
            "confirmedResult": record.confirmed_result,
            "createdAt": _iso(record.history[0].at if record.history else None),
            "confirmedAt": _iso(record.confirmed_at),
            "confirmedBy": record.confirmed_by,
            "status": record.status.value,
            "version": record.version,
            "history": [
                {
                    "action": item.action,
                    "status": item.status.value,
                    "actorId": item.actor_id,
                    "at": _iso(item.at),
                    "detail": item.detail,
                }
                for item in record.history
            ],
        }

    def serialize_invoice(self, invoice_id: str) -> dict[str, Any]:
        invoice = self.service.invoices[invoice_id]
        order = self.serialize_order(invoice.order_id)
        decision = invoice.tolerance_decision
        return {
            "invoiceId": invoice.invoice_id,
            "orderId": invoice.order_id,
            "totalAmount": invoice.amount_total,
            "currency": invoice.currency,
            "ocrStatus": invoice.status.value,
            "verifyStatus": decision.status.value if decision else "pending",
            "parsedPayload": invoice.parsed_payload,
            "match": asdict(invoice.match) if invoice.match else None,
            "toleranceDecision": asdict(decision) if decision else None,
            "approval": self.approval_by_invoice(invoice.invoice_id),
            "order": order,
            "version": invoice.version,
        }

    def serialize_approval(self, approval) -> dict[str, Any]:
        invoice = self.service.invoices[approval.invoice_id]
        order = self.serialize_order(invoice.order_id)
        current_owner_profile = self.profiles.get(approval.current_owner or "", {})
        current_role = current_owner_profile.get("role", "finance")
        step_map = {
            Role.FINANCE.value: "finance",
            Role.PROCUREMENT.value: "procurement",
            Role.LOGISTICS_PLANNER.value: "material_manager",
            Role.PLANT_LOGISTICS.value: "material_manager",
        }
        current_step = step_map.get(current_role, "finance")
        return {
            "id": approval.approval_id,
            "orderId": invoice.order_id,
            "invoiceId": invoice.invoice_id,
            "carrierName": order["carrierName"],
            "routeDesc": order["routeDesc"],
            "amount": invoice.amount_total,
            "currency": invoice.currency,
            "toleranceStatus": invoice.tolerance_decision.status.value if invoice.tolerance_decision else "pending",
            "toleranceDiff": invoice.tolerance_decision.difference_amount if invoice.tolerance_decision else 0,
            "currentStep": current_step,
            "currentOwner": approval.current_owner,
            "submitTime": approval.current_step.entered_at.strftime("%Y-%m-%d %H:%M:%S"),
            "submitter": order["requesterEmail"],
            "status": approval.status.value,
            "version": approval.version,
            "history": [
                {
                    "step": item.step_key,
                    "approver": self.profiles.get(item.actor_id, {}).get("email", item.actor_id),
                    "action": item.action.value,
                    "comment": item.note or "",
                    "time": item.at.strftime("%Y-%m-%d %H:%M:%S"),
                    "fromOwner": item.from_owner,
                    "toOwner": item.to_owner,
                }
                for item in approval.history
            ],
        }

    def build_routing_order_snapshots(self, order_ids: list[str]) -> list[RoutingOrderSnapshot]:
        snapshots: list[RoutingOrderSnapshot] = []
        for order_id in order_ids:
            item = self.serialize_order(order_id)
            pickup_date = item["pickupDate"] or _utc_now().date().isoformat()
            pickup_at = datetime.fromisoformat(f"{pickup_date}T08:00:00+00:00")
            snapshot = RoutingOrderSnapshot(
                order_id=item["orderId"],
                trip_no=item["tripNo"],
                route_id=item["snapshot"]["route_id"],
                supplier_id=item["supplierId"],
                plant_id=item["snapshot"]["plant_id"],
                business_unit=item["snapshot"]["business_unit"],
                requested_currency=item["requestedCurrency"],
                planned_quantity=int(item["plannedQty"]),
                pickup_at=pickup_at,
                due_at=pickup_at,
                from_city=item["fromCity"] or "Origin",
                to_city=item["toCity"] or "Destination",
                direction=item["direction"] or "Outbound",
                trailer_type=item["trailerType"] or "53ft",
                carrier_id=item["carrierId"] or item["supplierId"],
            )
            snapshots.append(
                RoutingOrderSnapshot(
                    **{
                        **asdict(snapshot),
                        "pickup_at": snapshot.pickup_at,
                        "due_at": snapshot.pickup_at + timedelta(hours=estimate_transit_hours(snapshot) + 6.0),
                    }
                )
            )
        return snapshots

    def serialize_routing_recommendation(self, recommendation) -> dict[str, Any]:
        shadow_report = build_shadow_report(
            self.build_routing_order_snapshots(list(recommendation.order_ids)),
            recommendation.dynamic_snapshot,
            recommendation,
        )
        return {
            "recommendationId": recommendation.recommendation_id,
            "status": recommendation.status.value,
            "batchKey": recommendation.batch_key,
            "createdAt": recommendation.created_at.isoformat(),
            "createdBy": recommendation.created_by,
            "orderIds": list(recommendation.order_ids),
            "objectivePriority": list(recommendation.objective_priority),
            "aiProvider": recommendation.ai_provider,
            "modelVersion": recommendation.model_version,
            "promptVersion": recommendation.prompt_version,
            "dynamicSnapshot": asdict(recommendation.dynamic_snapshot),
            "baselineSummary": recommendation.baseline_summary,
            "selectedCandidateId": recommendation.selected_candidate_id,
            "executionDocumentId": recommendation.execution_document_id,
            "errorMessage": recommendation.error_message,
            "candidates": [
                {
                    "candidateId": candidate.candidate_id,
                    "status": candidate.status.value,
                    "projectedTotalCost": candidate.projected_total_cost,
                    "projectedUnitCost": candidate.projected_unit_cost,
                    "utilizationScore": candidate.utilization_score,
                    "onTimeScore": candidate.on_time_score,
                    "constraintSummary": asdict(candidate.constraint_summary),
                    "explanationSummary": candidate.explanation_summary,
                    "generatedBy": candidate.generated_by,
                    "metadata": candidate.metadata,
                    "legs": [
                        {
                            "legId": leg.leg_id,
                            "mergedOrderIds": list(leg.merged_order_ids),
                            "routeId": leg.route_id,
                            "supplierId": leg.supplier_id,
                            "vehicleType": leg.vehicle_type,
                            "stopSequence": list(leg.stop_sequence),
                            "projectedDepartureAt": leg.projected_departure_at.isoformat(),
                            "projectedArrivalAt": leg.projected_arrival_at.isoformat(),
                            "projectedTotalCost": leg.projected_total_cost,
                            "capacityUsed": leg.capacity_used,
                            "capacityLimit": leg.capacity_limit,
                        }
                        for leg in candidate.legs
                    ],
                }
                for candidate in recommendation.candidates
            ],
            "decisions": [
                {
                    "action": decision.action.value,
                    "actorId": decision.actor_id,
                    "at": decision.at.isoformat(),
                    "selectedCandidateId": decision.selected_candidate_id,
                    "note": decision.note,
                    "overridePayload": decision.override_payload,
                }
                for decision in recommendation.decisions
            ],
            "shadowReport": shadow_report,
        }

    def routing_audit(self, recommendation_id: str) -> list[dict[str, Any]]:
        entries: list[dict[str, Any]] = []
        for event in self.service.audit_log:
            if event.entity_type == "routing_recommendation" and event.entity_id == recommendation_id:
                entries.append(
                    {
                        "eventId": event.event_id,
                        "action": event.action,
                        "actorId": event.actor_id,
                        "detail": event.detail,
                        "at": event.at.isoformat(),
                    }
                )
        return entries

    def serialize_execution_document(self, execution_document) -> dict[str, Any]:
        return {
            "executionDocumentId": execution_document.execution_document_id,
            "status": execution_document.status.value,
            "recommendationId": execution_document.recommendation_id,
            "candidateId": execution_document.candidate_id,
            "createdAt": execution_document.created_at.isoformat(),
            "createdBy": execution_document.created_by,
            "note": execution_document.note,
            "orderIds": [link.order_id for link in execution_document.order_links],
            "orders": [self.serialize_order(link.order_id) for link in execution_document.order_links if link.order_id in self.service.orders],
            "legs": [
                {
                    "legId": leg.leg_id,
                    "sourceCandidateId": leg.source_candidate_id,
                    "routeId": leg.route_id,
                    "supplierId": leg.supplier_id,
                    "vehicleType": leg.vehicle_type,
                    "stopSequence": list(leg.stop_sequence),
                    "projectedDepartureAt": leg.projected_departure_at.isoformat(),
                    "projectedArrivalAt": leg.projected_arrival_at.isoformat(),
                    "projectedTotalCost": leg.projected_total_cost,
                    "capacityUsed": leg.capacity_used,
                    "capacityLimit": leg.capacity_limit,
                }
                for leg in execution_document.legs
            ],
        }

    def dashboard_summary(self) -> dict[str, Any]:
        orders = [self.serialize_order(order_id) for order_id in self.service.orders]
        invoices = [self.serialize_invoice(invoice_id) for invoice_id in self.service.invoices]
        approvals = [self.serialize_approval(item) for item in self.service.approvals.values()]
        loading_records = [self.serialize_loading_rate(record_id) for record_id in self.service.loading_rates]
        pending_approvals = [item for item in approvals if item["status"] not in {"approved", "rejected"}]
        confirmed_loading = [item for item in loading_records if item["status"] == "confirmed"]

        overview = [
            {
                "key": "orders",
                "label": "运单总览",
                "value": len(orders),
                "helper": "当前可追踪业务单据",
                "delta": f"{len([item for item in orders if item['statusLabel'] == 'Completed'])} 已完成",
                "tone": "primary",
            },
            {
                "key": "approvals",
                "label": "待办审批",
                "value": len(pending_approvals),
                "helper": "需要人工处理",
                "delta": f"{len(approvals)} 总审批单",
                "tone": "warning",
            },
            {
                "key": "invoices",
                "label": "发票记录",
                "value": len(invoices),
                "helper": "已进入首页摘要视图",
                "delta": f"{len([item for item in invoices if item['verifyStatus'] != 'pending'])} 已校验",
                "tone": "success",
            },
            {
                "key": "loadingRate",
                "label": "装载确认",
                "value": f"{len(confirmed_loading)}/{len(loading_records) or 0}",
                "helper": "装载率人工确认进度",
                "delta": f"{len(loading_records)} 条识别记录",
                "tone": "neutral",
            },
        ]

        recent_orders = sorted(
            orders,
            key=lambda item: (item["pickupDate"] or "", item["createTime"] or ""),
            reverse=True,
        )[:6]
        recent_data = {
            "title": "最近数据",
            "description": "按最近提货日期展示首页重点业务。",
            "items": [
                {
                    "id": item["orderId"],
                    "eyebrow": item["pickupDate"] or item["createTime"] or "待排期",
                    "title": item["tripNo"],
                    "meta": f"{item['routeDesc']} · {item['carrierName']}",
                    "detail": f"{item['direction']} · 计划量 {item['plannedQty']}",
                    "statusLabel": item["statusLabel"],
                    "route": f"/orders/{item['orderId']}",
                    "value": item["requestedCurrency"],
                }
                for item in recent_orders
            ],
        }

        def bucket_from_order(order_item: dict[str, Any]) -> str:
            return order_item["pickupDate"] or (order_item["createTime"][:10] if order_item["createTime"] else "未排期")

        labels = sorted({bucket_from_order(item) for item in orders if bucket_from_order(item)})[-5:]
        if not labels:
            labels = ["暂无数据"]

        invoice_order_ids = {item["orderId"] for item in invoices}
        approval_order_ids = {item["orderId"] for item in approvals}

        def points_for(order_filter) -> list[int]:
            return [
                len(
                    [
                        item
                        for item in orders
                        if bucket_from_order(item) == label and order_filter(item)
                    ]
                )
                for label in labels
            ]

        trend_series = [
            {"name": "运单", "points": points_for(lambda _: True), "color": "#1842b4"},
            {"name": "发票", "points": points_for(lambda item: item["orderId"] in invoice_order_ids), "color": "#1f8f55"},
            {"name": "审批", "points": points_for(lambda item: item["orderId"] in approval_order_ids), "color": "#d08410"},
        ]
        trend_peak_label = labels[0]
        trend_peak_value = -1
        for label, total in zip(labels, [sum(values) for values in zip(*(series["points"] for series in trend_series))]):
            if total > trend_peak_value:
                trend_peak_label = label
                trend_peak_value = total
        trend = {
            "title": "趋势图",
            "description": "按首页关键节点聚合运单、发票与审批数量。",
            "labels": labels,
            "series": trend_series,
            "summary": {
                "highlight": trend_peak_label,
                "total": trend_peak_value if trend_peak_value >= 0 else 0,
            },
        }
        return {
            "overview": overview,
            "recentData": recent_data,
            "trend": trend,
            "cards": [
                {"key": item["key"], "label": item["label"], "value": item["value"]}
                for item in overview
            ],
            "statusBreakdown": _group_counts(item["statusLabel"] for item in orders),
            "recentOrders": recent_orders[:5],
            "recentActivities": self.activity_feed(),
            "aiTasks": self.store.get_ai_tasks(),
        }

    def list_contracts(self, q: str | None = None, region: str | None = None, currency: str | None = None) -> list[dict[str, Any]]:
        items = self.store.get_contracts()
        if q:
            items = [item for item in items if _contains_query(item, q, ["contractId", "description", "routeDesc", "supplierId"])]
        if region:
            items = [item for item in items if item.get("region") == region]
        if currency:
            items = [item for item in items if item.get("currency") == currency]
        return items

    def list_suppliers(self, q: str | None = None, country: str | None = None, currency: str | None = None) -> list[dict[str, Any]]:
        items = self.store.get_suppliers()
        if q:
            items = [item for item in items if _contains_query(item, q, ["supplierId", "name", "city", "descriptionEn"])]
        if country:
            items = [item for item in items if item.get("country") == country]
        if currency:
            items = [item for item in items if item.get("currency") == currency]
        return items

    def list_users(self, q: str | None = None, role: str | None = None, status: str | None = None) -> list[dict[str, Any]]:
        items = self.store.get_user_profiles()
        if q:
            items = [item for item in items if _contains_query(item, q, ["userId", "name", "email", "department"])]
        if role:
            items = [item for item in items if item.get("role") == role]
        if status:
            items = [item for item in items if item.get("status") == status]
        return items

    def list_language_entries(self, q: str | None = None, language: str | None = None) -> list[dict[str, Any]]:
        items = self.store.get_language_entries()
        if q:
            items = [item for item in items if _contains_query(item, q, ["key", "description", "value"])]
        if language:
            items = [item for item in items if item.get("language") == language]
        return items

    def list_tolerance_rules(self, q: str | None = None, scope: str | None = None, threshold_type: str | None = None) -> list[dict[str, Any]]:
        items = [
            {
                "ruleId": rule.rule_id,
                "scope": rule.scope.value,
                "scopeValue": rule.scope_value,
                "thresholdValue": rule.threshold_value,
                "thresholdType": rule.tolerance_type.value,
                "priority": rule.priority,
            }
            for rule in self.service.tolerance_rules.values()
        ]
        if q:
            items = [item for item in items if _contains_query(item, q, ["ruleId", "scopeValue", "scope", "thresholdType"])]
        if scope:
            items = [item for item in items if item.get("scope") == scope]
        if threshold_type:
            items = [item for item in items if item.get("thresholdType") == threshold_type]
        return sorted(items, key=lambda item: item["ruleId"])

    def _next_entry_id(self, entries: list[dict[str, Any]], field: str = "id") -> str:
        max_value = 0
        for item in entries:
            try:
                max_value = max(max_value, int(str(item.get(field, 0))))
            except ValueError:
                continue
        return str(max_value + 1)

    def _sync_supplier_reference(self, supplier: dict[str, Any]) -> None:
        self.service.register_supplier_reference(
            SupplierReference(
                supplier_id=supplier["supplierId"],
                version=1,
                effective_date=supplier["effectiveDate"],
                quality_status=supplier.get("status", "approved"),
                default_currency=supplier["currency"],
            )
        )

    def _sync_contract_reference(self, contract: dict[str, Any]) -> None:
        self.service.register_contract_reference(
            ContractReference(
                contract_id=contract["contractId"],
                version=1,
                route_id=contract["routeId"],
                supplier_id=contract["supplierId"],
                plant_id=contract["plantId"],
                business_unit=contract["bu"],
                effective_date=contract["budgetStartDate"],
                currency_basis=contract["currency"],
                rate_basis=contract["rateBasis"],
            )
        )

    def _sync_user_context(self, profile: dict[str, Any]) -> None:
        role = Role(profile["role"])
        kwargs: dict[str, Any] = {"user_id": profile["userId"], "role": role}
        if role is Role.ADMIN:
            self.service.register_user_context(UserContext(**kwargs))
            return
        approval_groups = frozenset()
        if role is Role.FINANCE:
            approval_groups = frozenset({"finance"})
        elif role is Role.PROCUREMENT:
            approval_groups = frozenset({"procurement"})
        self.service.register_user_context(
            UserContext(
                **kwargs,
                allowed_plants=frozenset({"PLANT-001", "PLANT-002", "PLANT-003"}),
                allowed_bu=frozenset({"BU01", "BU02", "BU03"}),
                allowed_suppliers=frozenset({supplier["supplierId"] for supplier in self.store.get_suppliers()}),
                approval_groups=approval_groups,
            )
        )


def _group_counts(values):
    counts: dict[str, int] = {}
    for value in values:
        counts[value] = counts.get(value, 0) + 1
    return counts


def _contains_query(item: dict[str, Any], query: str, fields: list[str]) -> bool:
    query_value = query.lower()
    for field in fields:
        raw = item.get(field, "")
        if query_value in str(raw).lower():
            return True
    return False


def _csv_response(filename: str, rows: list[dict[str, Any]], columns: list[tuple[str, str]]) -> Response:
    buffer = StringIO()
    writer = csv.writer(buffer)
    writer.writerow([label for _, label in columns])
    for row in rows:
        writer.writerow([row.get(key, "") for key, _ in columns])
    return Response(
        content=buffer.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


def _normalize_tolerance_type(value: str) -> str:
    return "percentage" if value == "percent" else value


def _request_user(env: ApiEnvironment, x_gtms_user: str | None) -> tuple[str, Any]:
    user_id = x_gtms_user or "planner-1"
    return user_id, env.user_context(user_id)


def _handle_domain_error(exc: Exception) -> None:
    if isinstance(exc, NotFoundError):
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    if isinstance(exc, ConflictError):
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    if isinstance(exc, AuthorizationError):
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    if isinstance(exc, ValidationError):
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    raise exc


def build_app(
    *,
    db_path: str | None = None,
    state_path: str | None = None,
    client_dir: str | None = None,
    ai_config_path: str | None = None,
) -> FastAPI:
    env = ApiEnvironment(db_path=db_path, state_path=state_path, ai_config_path=ai_config_path)
    web_root = Path(client_dir) if client_dir else CLIENT_DIR

    app = FastAPI(title="GTMS Prototype Parity API")
    app.state.env = env
    app.state.ai_service_status = (
        validate_ai_service_deployment(ai_config_path)
        if ai_service_config_exists(ai_config_path)
        else {
            "configured": False,
            "configPath": None,
            "deployment": None,
            "expectedDeployment": "gpt-5.4_yfi",
            "validDeployment": False,
        }
    )

    @app.get("/api/health")
    def health() -> dict[str, Any]:
        status = app.state.ai_service_status
        return {
            "ok": True,
            "time": _utc_now().isoformat(),
            "aiDeployment": status.get("deployment"),
            "aiDeploymentValid": status.get("validDeployment"),
            "aiConfigPath": status.get("configPath"),
        }

    @app.post("/api/session/login")
    async def login(payload: dict[str, Any]) -> dict[str, Any]:
        username = str(payload.get("username", "")).strip().lower()
        password = str(payload.get("password", "")).strip()
        for profile in env.store.get_user_profiles():
            if username in {profile["userId"].lower(), profile["email"].lower()} and password == profile["password"]:
                return {
                    "user": {
                        "userId": profile["userId"],
                        "name": profile["name"],
                        "email": profile["email"],
                        "role": profile["role"],
                    }
                }
        raise HTTPException(status_code=401, detail="Invalid credentials")

    @app.get("/api/bootstrap")
    def bootstrap(x_gtms_user: str | None = Header(default=None)) -> dict[str, Any]:
        user_id, _ = _request_user(env, x_gtms_user)
        profile = env.profile(user_id)
        translations = env.translations_by_language()
        return {
            "app": env.store.data["app_info"],
            "currentUser": {
                "userId": profile["userId"],
                "name": profile["name"],
                "email": profile["email"],
                "role": profile["role"],
                "department": profile["department"],
            },
            "routes": [
                {"path": "/dashboard", "label": "Dashboard"},
                {"path": "/orders", "label": "Orders"},
                {"path": "/loading-rate", "label": "Loading Rate"},
                {"path": "/invoices", "label": "Invoices"},
                {"path": "/approvals", "label": "Approvals"},
                {"path": "/contracts", "label": "Contracts"},
                {"path": "/suppliers", "label": "Suppliers"},
                {"path": "/users", "label": "Users"},
                {"path": "/settings/language", "label": "Language"},
                {"path": "/settings/tolerance-rules", "label": "Tolerance Rules"},
                {"path": "/ai-tasks", "label": "AI Tasks"},
                {"path": "/ai-business-board", "label": "AI Business Board"},
                {"path": "/ai-prediction", "label": "AI Prediction"},
                {"path": "/routing-recommendations", "label": "Routing Recommendations"},
                {"path": "/execution-documents", "label": "Execution Documents"},
            ],
            "i18n": {
                "defaultLanguage": "zh-CN",
                "languages": sorted(translations.keys()),
                "translations": translations,
            },
        }

    @app.get("/api/dashboard")
    def dashboard() -> dict[str, Any]:
        return env.dashboard_summary()

    @app.get("/api/activities")
    def activities() -> dict[str, Any]:
        return {"items": env.activity_feed()}

    @app.get("/api/orders")
    def orders(q: str | None = None, status: str | None = None, direction: str | None = None) -> dict[str, Any]:
        items = [env.serialize_order(order_id) for order_id in env.service.orders]
        if q:
            query = q.lower()
            items = [
                item
                for item in items
                if query in item["tripNo"].lower()
                or query in item["carrierName"].lower()
                or query in item["routeDesc"].lower()
            ]
        if status:
            items = [item for item in items if item["statusLabel"] == status]
        if direction:
            items = [item for item in items if item["direction"] == direction]
        all_items = [env.serialize_order(order_id) for order_id in env.service.orders]
        return {
            "items": items,
            "meta": {
                "filters": {
                    "statuses": sorted({item["statusLabel"] for item in all_items}),
                    "directions": sorted({item["direction"] for item in all_items}),
                }
            },
        }

    @app.get("/api/orders/meta")
    def order_meta() -> dict[str, Any]:
        suppliers = env.store.get_suppliers()
        contracts = env.store.get_contracts()
        return {
            "suppliers": suppliers,
            "contracts": contracts,
            "routes": [{"routeId": item["routeId"], "routeDesc": item["routeDesc"]} for item in contracts],
            "trailerTypes": ["53ft", "48ft", "40ft", "20ft"],
            "directions": ["Outbound", "Inbound"],
            "packagingTypes": ["Pallets", "Cartons", "Rolls", "Bulk"],
        }

    @app.post("/api/orders")
    async def create_order(payload: dict[str, Any], x_gtms_user: str | None = Header(default=None)) -> dict[str, Any]:
        user_id, user = _request_user(env, x_gtms_user)
        try:
            order = env.service.create_order(
                user,
                OrderInput(
                    order_id=str(payload["tripNo"]),
                    trip_no=str(payload["tripNo"]),
                    plant_id=str(payload["plantId"]),
                    business_unit=str(payload["businessUnit"]),
                    route_id=str(payload["routeId"]),
                    supplier_id=str(payload["supplierId"]),
                    requested_currency=str(payload["currency"]),
                    planned_quantity=int(payload["plannedQty"]),
                ),
                contract_id=str(payload["contractId"]),
                supplier_id=str(payload["supplierId"]),
            )
        except Exception as exc:  # pragma: no cover - centralized
            _handle_domain_error(exc)
        env.store.set_order_extra(
            order.order_id,
            {
                "orderType": payload.get("orderType", "OUT"),
                "carrierId": payload.get("carrierId", payload["supplierId"]),
                "carrierName": payload.get("carrierName", ""),
                "requesterEmail": env.profile(user_id)["email"],
                "routeDesc": payload.get("routeDesc", ""),
                "fromCity": payload.get("fromCity", ""),
                "toCity": payload.get("toCity", ""),
                "trailerType": payload.get("trailerType", ""),
                "direction": payload.get("direction", "Outbound"),
                "pickupDate": payload.get("pickupDate", ""),
                "createTime": _utc_now().strftime("%Y-%m-%d %H:%M:%S"),
                "deliveryQty": 0,
                "packagingType": payload.get("packagingType", ""),
            },
        )
        return {"item": env.serialize_order(order.order_id)}

    @app.get("/api/orders/{order_id}")
    def order_detail(order_id: str) -> dict[str, Any]:
        if order_id not in env.service.orders:
            raise HTTPException(status_code=404, detail="Order not found")
        return {"item": env.serialize_order(order_id)}

    @app.get("/api/orders/{order_id}/activities")
    def order_activities(order_id: str) -> dict[str, Any]:
        items = [
            item
            for item in env.activity_feed(limit=100)
            if item["entityId"] == order_id
            or (item["entityType"] in {"loading_rate", "invoice", "approval"} and order_id in item["detail"].get("order_id", order_id))
        ]
        return {"items": items}

    @app.get("/api/loading-rates")
    def loading_rates(status: str | None = None, orderId: str | None = None) -> dict[str, Any]:
        items = [env.serialize_loading_rate(record_id) for record_id in env.service.loading_rates]
        if status:
            items = [item for item in items if item["status"] == status]
        if orderId:
            items = [item for item in items if item["orderId"] == orderId]
        all_items = [env.serialize_loading_rate(record_id) for record_id in env.service.loading_rates]
        return {
            "items": items,
            "meta": {
                "filters": {
                    "statuses": sorted({item["status"] for item in all_items}),
                    "orders": sorted({item["orderId"] for item in all_items}),
                }
            },
        }

    @app.post("/api/loading-rates/upload")
    async def loading_rate_upload(payload: dict[str, Any], x_gtms_user: str | None = Header(default=None)) -> dict[str, Any]:
        _, user = _request_user(env, x_gtms_user)
        order_id = str(payload["orderId"])
        image_data_url = str(payload.get("imageDataUrl") or "")
        filename = str(payload.get("filename") or f"{order_id}-loading-upload.png")
        if not image_data_url:
            raise HTTPException(status_code=400, detail="imageDataUrl is required")
        try:
            file_record, job = env.service.create_file_and_job(
                user,
                kind=FileKind.LOADING_RATE,
                owner_entity_id=order_id,
                filename=filename,
                provider="loading-ai-local-v1",
                callback_key=f"cb-load-upload-{order_id}",
            )
            record = env.service.begin_loading_rate_record(order_id, file_record.file_id, job.job_id)
            ai_result = build_loading_rate_ai_result(
                image_data_url=image_data_url,
                filename=filename,
                order_snapshot=env.build_routing_order_snapshots([order_id])[0],
            )
            env.service.complete_loading_rate_job(
                record.record_id,
                ai_result=ai_result["percentage"],
                ai_confidence=ai_result["confidence"],
                visual_evidence=ai_result["visualEvidence"],
                ai_provider=ai_result["provider"],
                ai_model_version=ai_result["modelVersion"],
                manual_review_reason=ai_result["manualReviewReason"],
                callback_key=f"cb-load-upload-{order_id}",
            )
        except Exception as exc:
            _handle_domain_error(exc)
        return {"item": env.serialize_loading_rate(record.record_id)}

    @app.post("/api/loading-rates/{record_id}/confirm")
    async def confirm_loading_rate(record_id: str, payload: dict[str, Any], x_gtms_user: str | None = Header(default=None)) -> dict[str, Any]:
        _, user = _request_user(env, x_gtms_user)
        record = env.service.loading_rates.get(record_id)
        if record is None:
            raise HTTPException(status_code=404, detail="Loading rate not found")
        try:
            updated = env.service.confirm_loading_rate(
                user,
                record_id,
                confirmed_result=int(payload["confirmedResult"]),
                expected_version=int(payload.get("expectedVersion", record.version)),
            )
        except Exception as exc:
            _handle_domain_error(exc)
        return {"item": env.serialize_loading_rate(updated.record_id)}

    @app.get("/api/invoices")
    def invoices(ocrStatus: str | None = None, verifyStatus: str | None = None) -> dict[str, Any]:
        items = [env.serialize_invoice(invoice_id) for invoice_id in env.service.invoices]
        if ocrStatus:
            items = [item for item in items if item["ocrStatus"] == ocrStatus]
        if verifyStatus:
            items = [item for item in items if item["verifyStatus"] == verifyStatus]
        all_items = [env.serialize_invoice(invoice_id) for invoice_id in env.service.invoices]
        return {
            "items": items,
            "meta": {
                "filters": {
                    "ocrStatuses": sorted({item["ocrStatus"] for item in all_items}),
                    "verifyStatuses": sorted({item["verifyStatus"] for item in all_items}),
                }
            },
        }

    @app.post("/api/invoices/upload")
    async def upload_invoice(payload: dict[str, Any], x_gtms_user: str | None = Header(default=None)) -> dict[str, Any]:
        _, user = _request_user(env, x_gtms_user)
        order_id = str(payload["orderId"])
        amount_total = float(payload["amountTotal"])
        currency = str(payload.get("currency") or env.service.orders[order_id].requested_currency)
        try:
            file_record, job = env.service.create_file_and_job(
                user,
                kind=FileKind.INVOICE,
                owner_entity_id=order_id,
                filename=f"{order_id}-invoice-upload.pdf",
                provider="ocr-stub",
                callback_key=f"cb-invoice-upload-{order_id}",
            )
            invoice = env.service.begin_invoice(
                InvoiceInput(
                    invoice_id=f"INV-{order_id[-5:]}-{len(env.service.invoices)+1}",
                    order_id=order_id,
                    amount_total=amount_total,
                    currency=currency,
                ),
                file_record.file_id,
                job.job_id,
            )
            env.service.parse_invoice_job(
                invoice.invoice_id,
                parsed_payload={
                    "invoiceNo": invoice.invoice_id,
                    "invoiceDate": payload.get("invoiceDate", _utc_now().strftime("%Y-%m-%d")),
                    "vendorName": payload.get("vendorName", env.serialize_order(order_id)["carrierName"]),
                    "currency": currency,
                    "totalAmount": amount_total,
                },
                callback_key=f"cb-invoice-upload-{order_id}",
            )
            env.service.match_invoice(invoice.invoice_id)
            env.service.evaluate_tolerance(invoice.invoice_id)
        except Exception as exc:
            _handle_domain_error(exc)
        return {"item": env.serialize_invoice(invoice.invoice_id)}

    @app.get("/api/invoices/{invoice_id}")
    def invoice_detail(invoice_id: str) -> dict[str, Any]:
        if invoice_id not in env.service.invoices:
            raise HTTPException(status_code=404, detail="Invoice not found")
        return {"item": env.serialize_invoice(invoice_id)}

    @app.post("/api/invoices/{invoice_id}/submit-approval")
    async def invoice_submit_approval(invoice_id: str, x_gtms_user: str | None = Header(default=None)) -> dict[str, Any]:
        _, user = _request_user(env, x_gtms_user)
        try:
            approval = env.service.submit_approval(user, invoice_id)
        except Exception as exc:
            _handle_domain_error(exc)
        return {"item": env.serialize_approval(approval)}

    @app.get("/api/approvals")
    def approvals(status: str | None = None, step: str | None = None) -> dict[str, Any]:
        items = [env.serialize_approval(item) for item in env.service.approvals.values()]
        if status:
            items = [item for item in items if item["status"] == status]
        if step:
            items = [item for item in items if item["currentStep"] == step]
        all_items = [env.serialize_approval(item) for item in env.service.approvals.values()]
        return {
            "items": items,
            "meta": {
                "filters": {
                    "statuses": sorted({item["status"] for item in all_items}),
                    "steps": sorted({item["currentStep"] for item in all_items}),
                }
            },
        }

    @app.post("/api/approvals/{approval_id}/actions")
    async def approval_action(approval_id: str, payload: dict[str, Any], x_gtms_user: str | None = Header(default=None)) -> dict[str, Any]:
        _, user = _request_user(env, x_gtms_user)
        approval = env.service.approvals.get(approval_id)
        if approval is None:
            raise HTTPException(status_code=404, detail="Approval not found")
        try:
            updated = env.service.decide_approval(
                user,
                approval_id,
                action=ApprovalAction(str(payload["action"])),
                expected_version=int(payload.get("expectedVersion", approval.version)),
                note=payload.get("note"),
                transfer_to=payload.get("transferTo"),
            )
        except Exception as exc:
            _handle_domain_error(exc)
        return {"item": env.serialize_approval(updated)}

    @app.get("/api/contracts")
    def contracts(q: str | None = None, region: str | None = None, currency: str | None = None) -> dict[str, Any]:
        items = env.list_contracts(q=q, region=region, currency=currency)
        all_items = env.store.get_contracts()
        return {
            "items": items,
            "meta": {
                "filters": {
                    "regions": sorted({item["region"] for item in all_items}),
                    "currencies": sorted({item["currency"] for item in all_items}),
                }
            },
        }

    @app.get("/api/contracts/export")
    def export_contracts(q: str | None = None, region: str | None = None, currency: str | None = None) -> Response:
        items = env.list_contracts(q=q, region=region, currency=currency)
        return _csv_response(
            "contracts.csv",
            items,
            [
                ("contractId", "合同编号"),
                ("description", "描述"),
                ("routeDesc", "路线"),
                ("supplierId", "供应商"),
                ("currency", "币种"),
                ("region", "区域"),
            ],
        )

    @app.post("/api/contracts")
    async def create_contract(payload: dict[str, Any]) -> dict[str, Any]:
        items = env.store.get_contracts()
        contract_id = str(payload["contractId"])
        if any(item["contractId"] == contract_id for item in items):
            raise HTTPException(status_code=409, detail="Contract already exists")
        item = {
            "contractId": contract_id,
            "routeId": str(payload["routeId"]),
            "routeDesc": str(payload["routeDesc"]),
            "supplierId": str(payload["supplierId"]),
            "logisticsStatus": str(payload.get("logisticsStatus", "50")),
            "purchasingGroup": str(payload.get("purchasingGroup", "CO8")),
            "description": str(payload["description"]),
            "budgetStartDate": str(payload["budgetStartDate"]),
            "budgetEndDate": str(payload["budgetEndDate"]),
            "currency": str(payload["currency"]),
            "totalAmount": float(payload.get("totalAmount", 0)),
            "bu": str(payload.get("bu", "BU01")),
            "region": str(payload.get("region", "Global")),
            "plantId": str(payload.get("plantId", "PLANT-001")),
            "rateBasis": str(payload.get("rateBasis", "per_trip")),
            "details": payload.get("details", []),
        }
        items.append(item)
        env.store.upsert_contracts(items)
        env._sync_contract_reference(item)
        return {"item": item}

    @app.put("/api/contracts/{contract_id}")
    async def update_contract(contract_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        items = env.store.get_contracts()
        for index, item in enumerate(items):
            if item["contractId"] != contract_id:
                continue
            updated = {**item, **payload, "contractId": contract_id}
            if "totalAmount" in updated:
                updated["totalAmount"] = float(updated["totalAmount"])
            items[index] = updated
            env.store.upsert_contracts(items)
            env._sync_contract_reference(updated)
            return {"item": updated}
        raise HTTPException(status_code=404, detail="Contract not found")

    @app.get("/api/suppliers")
    def suppliers(q: str | None = None, country: str | None = None, currency: str | None = None) -> dict[str, Any]:
        items = env.list_suppliers(q=q, country=country, currency=currency)
        all_items = env.store.get_suppliers()
        return {
            "items": items,
            "meta": {
                "filters": {
                    "countries": sorted({item["country"] for item in all_items}),
                    "currencies": sorted({item["currency"] for item in all_items}),
                }
            },
        }

    @app.get("/api/suppliers/export")
    def export_suppliers(q: str | None = None, country: str | None = None, currency: str | None = None) -> Response:
        items = env.list_suppliers(q=q, country=country, currency=currency)
        return _csv_response(
            "suppliers.csv",
            items,
            [
                ("supplierId", "供应商编号"),
                ("name", "名称"),
                ("city", "城市"),
                ("country", "国家"),
                ("currency", "币种"),
                ("descriptionEn", "描述"),
            ],
        )

    @app.post("/api/suppliers")
    async def create_supplier(payload: dict[str, Any]) -> dict[str, Any]:
        items = env.store.get_suppliers()
        supplier_id = str(payload["supplierId"])
        if any(item["supplierId"] == supplier_id for item in items):
            raise HTTPException(status_code=409, detail="Supplier already exists")
        item = {
            "supplierId": supplier_id,
            "name": str(payload["name"]),
            "address": str(payload.get("address", "")),
            "city": str(payload.get("city", "")),
            "province": str(payload.get("province", "")),
            "companyCode": str(payload.get("companyCode", "")),
            "country": str(payload.get("country", "")),
            "effectiveDate": str(payload.get("effectiveDate", _utc_now().date().isoformat())),
            "currency": str(payload.get("currency", "USD")),
            "descriptionEn": str(payload.get("descriptionEn", "")),
        }
        items.append(item)
        env.store.upsert_suppliers(items)
        env._sync_supplier_reference(item)
        return {"item": item}

    @app.put("/api/suppliers/{supplier_id}")
    async def update_supplier(supplier_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        items = env.store.get_suppliers()
        for index, item in enumerate(items):
            if item["supplierId"] != supplier_id:
                continue
            updated = {**item, **payload, "supplierId": supplier_id}
            items[index] = updated
            env.store.upsert_suppliers(items)
            env._sync_supplier_reference(updated)
            return {"item": updated}
        raise HTTPException(status_code=404, detail="Supplier not found")

    @app.get("/api/users")
    def users(q: str | None = None, role: str | None = None, status: str | None = None) -> dict[str, Any]:
        items = env.list_users(q=q, role=role, status=status)
        all_items = env.store.get_user_profiles()
        return {
            "items": items,
            "meta": {
                "filters": {
                    "roles": sorted({item["role"] for item in all_items}),
                    "statuses": sorted({item.get("status", "active") for item in all_items}),
                }
            },
        }

    @app.get("/api/users/export")
    def export_users(q: str | None = None, role: str | None = None, status: str | None = None) -> Response:
        items = env.list_users(q=q, role=role, status=status)
        sanitized = [{key: value for key, value in item.items() if key != "password"} for item in items]
        return _csv_response(
            "users.csv",
            sanitized,
            [
                ("userId", "用户编号"),
                ("name", "姓名"),
                ("email", "邮箱"),
                ("role", "角色"),
                ("status", "状态"),
                ("department", "部门"),
            ],
        )

    @app.post("/api/users")
    async def create_user(payload: dict[str, Any]) -> dict[str, Any]:
        items = env.store.get_user_profiles()
        user_id = str(payload["userId"])
        if any(item["userId"] == user_id for item in items):
            raise HTTPException(status_code=409, detail="User already exists")
        item = {
            "userId": user_id,
            "name": str(payload["name"]),
            "email": str(payload["email"]),
            "role": str(payload["role"]),
            "password": str(payload.get("password", "gtms123")),
            "status": str(payload.get("status", "active")),
            "department": str(payload.get("department", "")),
        }
        items.append(item)
        env.store.upsert_user_profiles(items)
        env._sync_user_context(item)
        return {"item": {key: value for key, value in item.items() if key != "password"}}

    @app.put("/api/users/{user_id}")
    async def update_user(user_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        items = env.store.get_user_profiles()
        for index, item in enumerate(items):
            if item["userId"] != user_id:
                continue
            updated = {**item, **payload, "userId": user_id}
            items[index] = updated
            env.store.upsert_user_profiles(items)
            env._sync_user_context(updated)
            return {"item": {key: value for key, value in updated.items() if key != "password"}}
        raise HTTPException(status_code=404, detail="User not found")

    @app.post("/api/users/{user_id}/reset-password")
    async def reset_password(user_id: str) -> dict[str, Any]:
        profiles = env.store.get_user_profiles()
        for profile in profiles:
            if profile["userId"] == user_id:
                profile["password"] = "reset-123"
                env.store.upsert_user_profiles(profiles)
                return {"ok": True, "userId": user_id, "temporaryPassword": "reset-123"}
        raise HTTPException(status_code=404, detail="User not found")

    @app.get("/api/settings/language")
    def language_settings(q: str | None = None, language: str | None = None) -> dict[str, Any]:
        items = env.list_language_entries(q=q, language=language)
        all_items = env.store.get_language_entries()
        return {
            "items": items,
            "meta": {"filters": {"languages": sorted({item["language"] for item in all_items})}},
        }

    @app.get("/api/settings/language/export")
    def export_language_settings(q: str | None = None, language: str | None = None) -> Response:
        items = env.list_language_entries(q=q, language=language)
        return _csv_response(
            "language-entries.csv",
            items,
            [
                ("id", "编号"),
                ("key", "键"),
                ("language", "语言"),
                ("description", "描述"),
                ("value", "值"),
            ],
        )

    @app.post("/api/settings/language")
    async def create_language_entry(payload: dict[str, Any]) -> dict[str, Any]:
        items = env.store.get_language_entries()
        item = {
            "id": env._next_entry_id(items),
            "key": str(payload["key"]),
            "language": str(payload["language"]),
            "description": str(payload.get("description", "")),
            "value": str(payload.get("value", "")),
        }
        items.append(item)
        env.store.upsert_language_entries(items)
        return {"item": item}

    @app.put("/api/settings/language/{entry_id}")
    async def update_language_entry(entry_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        items = env.store.get_language_entries()
        for index, item in enumerate(items):
            if str(item["id"]) != entry_id:
                continue
            updated = {**item, **payload, "id": entry_id}
            items[index] = updated
            env.store.upsert_language_entries(items)
            return {"item": updated}
        raise HTTPException(status_code=404, detail="Language entry not found")

    @app.put("/api/settings/language")
    async def save_language_settings(payload: dict[str, Any]) -> dict[str, Any]:
        entries = payload.get("items", [])
        env.store.upsert_language_entries(entries)
        return {"items": entries}

    @app.get("/api/settings/tolerance-rules")
    def tolerance_rules(
        q: str | None = None,
        scope: str | None = None,
        thresholdType: str | None = None,
    ) -> dict[str, Any]:
        items = env.list_tolerance_rules(q=q, scope=scope, threshold_type=thresholdType)
        all_items = env.list_tolerance_rules()
        return {
            "items": items,
            "meta": {
                "filters": {
                    "scopes": sorted({item["scope"] for item in all_items}),
                    "thresholdTypes": sorted({item["thresholdType"] for item in all_items}),
                }
            },
        }

    @app.get("/api/settings/tolerance-rules/export")
    def export_tolerance_rules(
        q: str | None = None,
        scope: str | None = None,
        thresholdType: str | None = None,
    ) -> Response:
        items = env.list_tolerance_rules(q=q, scope=scope, threshold_type=thresholdType)
        return _csv_response(
            "tolerance-rules.csv",
            items,
            [
                ("ruleId", "规则编号"),
                ("scope", "作用域"),
                ("scopeValue", "作用对象"),
                ("thresholdValue", "阈值"),
                ("thresholdType", "阈值类型"),
                ("priority", "优先级"),
            ],
        )

    @app.post("/api/settings/tolerance-rules")
    async def create_tolerance_rule(payload: dict[str, Any]) -> dict[str, Any]:
        rule = ToleranceRule(
            rule_id=str(payload["ruleId"]),
            scope=ToleranceScope(str(payload["scope"])),
            scope_value=str(payload["scopeValue"]),
            tolerance_type=ToleranceType(_normalize_tolerance_type(str(payload["thresholdType"]))),
            threshold_value=float(payload["thresholdValue"]),
            priority=int(payload.get("priority", 1)),
        )
        env.service.register_tolerance_rule(rule)
        return {
            "item": {
                "ruleId": rule.rule_id,
                "scope": rule.scope.value,
                "scopeValue": rule.scope_value,
                "thresholdValue": rule.threshold_value,
                "thresholdType": rule.tolerance_type.value,
                "priority": rule.priority,
            }
        }

    @app.put("/api/settings/tolerance-rules/{rule_id}")
    async def update_tolerance_rule(rule_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        existing = env.service.tolerance_rules.get(rule_id)
        if existing is None:
            raise HTTPException(status_code=404, detail="Tolerance rule not found")
        rule = ToleranceRule(
            rule_id=rule_id,
            scope=ToleranceScope(str(payload.get("scope", existing.scope.value))),
            scope_value=str(payload.get("scopeValue", existing.scope_value)),
            tolerance_type=ToleranceType(_normalize_tolerance_type(str(payload.get("thresholdType", existing.tolerance_type.value)))),
            threshold_value=float(payload.get("thresholdValue", existing.threshold_value)),
            priority=int(payload.get("priority", existing.priority)),
        )
        env.service.register_tolerance_rule(rule)
        return {
            "item": {
                "ruleId": rule.rule_id,
                "scope": rule.scope.value,
                "scopeValue": rule.scope_value,
                "thresholdValue": rule.threshold_value,
                "thresholdType": rule.tolerance_type.value,
                "priority": rule.priority,
            }
        }

    @app.put("/api/settings/tolerance-rules")
    async def save_tolerance_rules(payload: dict[str, Any]) -> dict[str, Any]:
        items = []
        for item in payload.get("items", []):
            rule = ToleranceRule(
                rule_id=str(item["ruleId"]),
                scope=ToleranceScope(str(item["scope"])),
                scope_value=str(item["scopeValue"]),
                tolerance_type=ToleranceType(_normalize_tolerance_type(str(item["thresholdType"]))),
                threshold_value=float(item["thresholdValue"]),
                priority=int(item.get("priority", 1)),
            )
            env.service.register_tolerance_rule(rule)
            items.append(
                {
                    "ruleId": rule.rule_id,
                    "scope": rule.scope.value,
                    "scopeValue": rule.scope_value,
                    "thresholdValue": rule.threshold_value,
                    "thresholdType": rule.tolerance_type.value,
                    "priority": rule.priority,
                }
            )
        return {"items": items}

    @app.post("/api/routing/recommendations")
    async def create_routing_recommendation(
        payload: dict[str, Any],
        x_gtms_user: str | None = Header(default=None),
    ) -> dict[str, Any]:
        _, user = _request_user(env, x_gtms_user)
        order_ids = [str(item) for item in payload.get("orderIds", [])]
        snapshots = env.build_routing_order_snapshots(order_ids)
        dynamic_snapshot = build_dynamic_snapshot(payload.get("dynamicSnapshot"), snapshots)
        baseline_summary = build_order_baseline_summary(snapshots, dynamic_snapshot)
        planner = StubAiRoutingPlanner()
        candidates = planner.generate(snapshots, dynamic_snapshot)
        candidates = rank_candidates(validate_candidates(candidates, snapshots, dynamic_snapshot))
        try:
            recommendation = env.service.request_routing_recommendation(
                user,
                order_snapshots=snapshots,
                dynamic_snapshot=dynamic_snapshot,
                candidates=candidates,
                ai_provider=planner.provider,
                model_version=planner.model_version,
                prompt_version=planner.prompt_version,
                baseline_summary=baseline_summary,
            )
        except Exception as exc:
            _handle_domain_error(exc)
        return {"item": env.serialize_routing_recommendation(recommendation)}

    @app.get("/api/routing/recommendations/{recommendation_id}")
    def routing_recommendation_detail(recommendation_id: str) -> dict[str, Any]:
        recommendation = env.service.routing_recommendations.get(recommendation_id)
        if recommendation is None:
            raise HTTPException(status_code=404, detail="Routing recommendation not found")
        return {"item": env.serialize_routing_recommendation(recommendation)}

    @app.post("/api/routing/recommendations/{recommendation_id}/decision")
    async def routing_recommendation_decision(
        recommendation_id: str,
        payload: dict[str, Any],
        x_gtms_user: str | None = Header(default=None),
    ) -> dict[str, Any]:
        _, user = _request_user(env, x_gtms_user)
        try:
            recommendation = env.service.decide_routing_recommendation(
                user,
                recommendation_id,
                action=RoutingDecisionAction(str(payload["action"])),
                selected_candidate_id=payload.get("selectedCandidateId"),
                note=payload.get("note"),
                override_payload=payload.get("overridePayload"),
            )
        except Exception as exc:
            _handle_domain_error(exc)
        return {"item": env.serialize_routing_recommendation(recommendation)}

    @app.get("/api/routing/recommendations/{recommendation_id}/audit")
    def routing_recommendation_audit(recommendation_id: str) -> dict[str, Any]:
        recommendation = env.service.routing_recommendations.get(recommendation_id)
        if recommendation is None:
            raise HTTPException(status_code=404, detail="Routing recommendation not found")
        return {
            "item": env.serialize_routing_recommendation(recommendation),
            "audit": env.routing_audit(recommendation_id),
        }

    @app.get("/api/execution-documents")
    def execution_documents() -> dict[str, Any]:
        items = [
            env.serialize_execution_document(item)
            for item in env.service.execution_documents.values()
        ]
        items.sort(key=lambda item: item["createdAt"], reverse=True)
        return {"items": items}

    @app.get("/api/execution-documents/{execution_document_id}")
    def execution_document_detail(execution_document_id: str) -> dict[str, Any]:
        execution_document = env.service.execution_documents.get(execution_document_id)
        if execution_document is None:
            raise HTTPException(status_code=404, detail="Execution document not found")
        return {"item": env.serialize_execution_document(execution_document)}

    @app.get("/api/ai-tasks")
    def ai_tasks(status: str | None = None, owner: str | None = None) -> dict[str, Any]:
        items = env.store.get_ai_tasks()
        if status:
            items = [item for item in items if item["status"] == status]
        if owner:
            items = [item for item in items if item["owner"] == owner]
        all_items = env.store.get_ai_tasks()
        return {
            "items": items,
            "meta": {
                "filters": {
                    "statuses": sorted({item["status"] for item in all_items}),
                    "owners": sorted({item["owner"] for item in all_items}),
                }
            },
        }

    @app.get("/api/ai-prediction")
    def ai_prediction_workspace(
        agent: str | None = None,
        period: str | None = None,
        plantId: str | None = None,
        routeId: str | None = None,
        supplierId: str | None = None,
        x_gtms_user: str | None = Header(default=None),
    ) -> dict[str, Any]:
        user_id, _ = _request_user(env, x_gtms_user)
        return env.ai_prediction_workspace_view(
            user_id=user_id,
            agent_key=agent,
            filters={
                "period": period,
                "plantId": plantId,
                "routeId": routeId,
                "supplierId": supplierId,
            },
        )

    @app.post("/api/ai-prediction/query")
    def ai_prediction_query(payload: dict[str, Any], x_gtms_user: str | None = Header(default=None)) -> dict[str, Any]:
        user_id, _ = _request_user(env, x_gtms_user)
        return env.ai_prediction_query_result(payload, user_id=user_id)

    @app.get("/api/ai-business-board")
    def ai_business_board_workspace(
        sessionId: str | None = None,
        period: str | None = None,
        plantId: str | None = None,
        domain: str | None = None,
        x_gtms_user: str | None = Header(default=None),
    ) -> dict[str, Any]:
        user_id, _ = _request_user(env, x_gtms_user)
        return env.ai_business_board_workspace_view(
            user_id=user_id,
            session_id=sessionId,
            filters={"period": period, "plantId": plantId, "domain": domain},
        )

    @app.post("/api/ai-business-board/query")
    def ai_business_board_query(payload: dict[str, Any], x_gtms_user: str | None = Header(default=None)) -> dict[str, Any]:
        user_id, _ = _request_user(env, x_gtms_user)
        return env.ai_business_board_query_result(payload, user_id=user_id)

    @app.get("/api/ai-prediction/telemetry")
    def ai_prediction_telemetry(limit: int = 20) -> dict[str, Any]:
        return env.ai_prediction_telemetry(limit=limit)

    @app.get("/styles.css")
    def styles() -> FileResponse:
        return FileResponse(web_root / "styles.css", headers={"Cache-Control": "no-store"})

    @app.get("/app.js")
    def script() -> FileResponse:
        return FileResponse(web_root / "app.js", headers={"Cache-Control": "no-store"})

    @app.get("/")
    @app.get("/{full_path:path}")
    def spa(full_path: str = ""):
        if full_path.startswith("api/"):
            return JSONResponse({"detail": "Not found"}, status_code=404)
        return FileResponse(web_root / "index.html", headers={"Cache-Control": "no-store"})

    return app
