from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest

from fastapi.testclient import TestClient


PROJECT_ROOT = os.path.dirname(os.path.dirname(__file__))
SRC_ROOT = os.path.join(PROJECT_ROOT, "src")
if SRC_ROOT not in sys.path:
    sys.path.insert(0, SRC_ROOT)

from gtms_api.app import build_app


class ApiAppTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tempdir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tempdir.name, "gtms.db")
        self.state_path = os.path.join(self.tempdir.name, "gtms-state.json")
        self.app = build_app(
            db_path=self.db_path,
            state_path=self.state_path,
            client_dir=os.path.join(PROJECT_ROOT, "client"),
        )
        self.client = TestClient(self.app)

    def tearDown(self) -> None:
        self.tempdir.cleanup()

    def _route_merge_order_ids(self) -> list[str]:
        items = self.client.get("/api/orders").json()["items"]
        grouped: dict[tuple[str, str], list[str]] = {}
        for item in items:
            key = (item["snapshot"]["route_id"], item["supplierId"])
            grouped.setdefault(key, []).append(item["orderId"])
        for order_ids in grouped.values():
            if len(order_ids) >= 2:
                return order_ids[:2]
        return [item["orderId"] for item in items[:2]]

    def _fake_image_data_url(self, token: str, *, repeat: int = 120) -> str:
        payload = (token * repeat).encode("utf-8").hex()
        return f"data:image/png;base64,{payload}"

    def test_login_and_bootstrap(self) -> None:
        response = self.client.post(
            "/api/session/login",
            json={"username": "john.doe@yanfeng.com", "password": "gtms123"},
        )
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["user"]["userId"], "planner-1")

        bootstrap = self.client.get(
            "/api/bootstrap",
            headers={"X-GTMS-User": "planner-1"},
        )
        self.assertEqual(bootstrap.status_code, 200)
        data = bootstrap.json()
        self.assertEqual(data["app"]["name"], "GTMS运输管理系统")
        self.assertTrue(any(item["path"] == "/orders" for item in data["routes"]))
        self.assertIn("i18n", data)
        self.assertEqual(data["i18n"]["defaultLanguage"], "zh-CN")
        self.assertIn("en-US", data["i18n"]["languages"])
        self.assertIn("首页概览", data["i18n"]["translations"]["zh-CN"])

    def test_health_exposes_expected_ai_deployment(self) -> None:
        response = self.client.get("/api/health")
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["aiDeployment"], "gpt-5.4_yfi")
        self.assertTrue(payload["aiDeploymentValid"])

    def test_build_app_rejects_non_yfi_ai_deployment(self) -> None:
        ai_config_path = os.path.join(self.tempdir.name, "bad-ai-config.json")
        with open(ai_config_path, "w", encoding="utf-8") as handle:
            handle.write('{"endpoint":"https://example.internal","api_key":"secret","deployment":"gpt-5.4"}')
        with self.assertRaisesRegex(ValueError, "gpt-5.4_yfi"):
            build_app(
                db_path=self.db_path,
                state_path=self.state_path,
                client_dir=os.path.join(PROJECT_ROOT, "client"),
                ai_config_path=ai_config_path,
            )

    def test_dashboard_and_orders_are_seeded(self) -> None:
        dashboard = self.client.get("/api/dashboard")
        self.assertEqual(dashboard.status_code, 200)
        payload = dashboard.json()
        self.assertIn("overview", payload)
        self.assertIn("recentData", payload)
        self.assertIn("trend", payload)
        self.assertGreaterEqual(len(payload["overview"]), 4)
        self.assertGreaterEqual(len(payload["recentData"]["items"]), 3)
        self.assertGreaterEqual(len(payload["trend"]["series"]), 1)

        orders = self.client.get("/api/orders")
        self.assertEqual(orders.status_code, 200)
        self.assertGreaterEqual(len(orders.json()["items"]), 5)

    def test_dashboard_frontend_assets_reflect_homepage_alignment(self) -> None:
        app_js = self.client.get("/app.js")
        self.assertEqual(app_js.status_code, 200)
        self.assertIn("概览", app_js.text)
        self.assertIn("最近数据", app_js.text)
        self.assertIn("趋势图", app_js.text)
        self.assertIn("sidebar-toggle", app_js.text)

        styles = self.client.get("/styles.css")
        self.assertEqual(styles.status_code, 200)
        self.assertIn(".sidebar.collapsed", styles.text)

    def test_create_order_through_api(self) -> None:
        created = self.client.post(
            "/api/orders",
            headers={"X-GTMS-User": "planner-1"},
            json={
                "tripNo": "TRIP-API-001",
                "contractId": "CTR-2026-001",
                "supplierId": "9080123",
                "carrierName": "DOSG Rentals S.A.de C.V.",
                "routeDesc": "Adient Derrama",
                "plannedQty": 120,
                "currency": "USD",
                "businessUnit": "BU01",
                "plantId": "PLANT-001",
                "routeId": "ROUTE-DET-MTR",
                "direction": "Outbound",
                "pickupDate": "2026-04-10",
                "fromCity": "Detroit",
                "toCity": "Monterrey",
                "packagingType": "Pallets",
                "trailerType": "53ft",
            },
        )
        self.assertEqual(created.status_code, 200)
        payload = created.json()["item"]
        self.assertEqual(payload["tripNo"], "TRIP-API-001")
        self.assertEqual(payload["supplierId"], "9080123")

    def test_orders_support_status_and_direction_filters(self) -> None:
        filtered = self.client.get("/api/orders", params={"status": "Completed"})
        self.assertEqual(filtered.status_code, 200)
        self.assertTrue(all(item["statusLabel"] == "Completed" for item in filtered.json()["items"]))

        directional = self.client.get("/api/orders", params={"direction": "Inbound"})
        self.assertEqual(directional.status_code, 200)
        self.assertTrue(all(item["direction"] == "Inbound" for item in directional.json()["items"]))

        payload = directional.json()
        self.assertIn("meta", payload)
        self.assertIn("statuses", payload["meta"]["filters"])
        self.assertIn("directions", payload["meta"]["filters"])

    def test_loading_rate_upload_and_confirm(self) -> None:
        orders = self.client.get("/api/orders").json()["items"]
        created_only = next(item for item in orders if item["tripNo"] == "8160202602180005D")
        uploaded = self.client.post(
            "/api/loading-rates/upload",
            headers={"X-GTMS-User": "plant-1"},
            json={
                "orderId": created_only["orderId"],
                "imageDataUrl": self._fake_image_data_url("high-confidence"),
                "filename": "loading-high.png",
            },
        )
        self.assertEqual(uploaded.status_code, 200)
        record = uploaded.json()["item"]
        self.assertEqual(record["status"], "recognized")
        self.assertIsNotNone(record["aiResult"])
        self.assertGreaterEqual(record["confidence"], 0.8)
        self.assertIn("visualEvidence", record)

        confirmed = self.client.post(
            f"/api/loading-rates/{record['id']}/confirm",
            headers={"X-GTMS-User": "plant-1"},
            json={"confirmedResult": 82, "expectedVersion": record["version"]},
        )
        self.assertEqual(confirmed.status_code, 200)
        self.assertEqual(confirmed.json()["item"]["status"], "confirmed")

    def test_loading_rate_upload_abstains_under_low_confidence(self) -> None:
        orders = self.client.get("/api/orders").json()["items"]
        created_only = next(item for item in orders if item["tripNo"] == "8160202602180005D")
        uploaded = self.client.post(
            "/api/loading-rates/upload",
            headers={"X-GTMS-User": "plant-1"},
            json={
                "orderId": created_only["orderId"],
                "imageDataUrl": self._fake_image_data_url("low-confidence", repeat=6),
                "filename": "loading-low.png",
            },
        )
        self.assertEqual(uploaded.status_code, 200)
        record = uploaded.json()["item"]
        self.assertEqual(record["status"], "manual_review_required")
        self.assertIsNone(record["aiResult"])
        self.assertLess(record["confidence"], 0.8)
        self.assertIn("manualReviewReason", record)
        self.assertIn("visualEvidence", record)

    def test_loading_rates_support_filters_and_meta(self) -> None:
        filtered = self.client.get("/api/loading-rates", params={"status": "confirmed"})
        self.assertEqual(filtered.status_code, 200)
        self.assertTrue(all(item["status"] == "confirmed" for item in filtered.json()["items"]))

        payload = filtered.json()
        self.assertIn("meta", payload)
        self.assertIn("statuses", payload["meta"]["filters"])
        self.assertIn("orders", payload["meta"]["filters"])

    def test_invoice_and_approval_flow(self) -> None:
        orders = self.client.get("/api/orders").json()["items"]
        loading_confirmed = next(item for item in orders if item["tripNo"] == "8160202602190006C")
        uploaded = self.client.post(
            "/api/invoices/upload",
            headers={"X-GTMS-User": "finance-1"},
            json={"orderId": loading_confirmed["orderId"], "amountTotal": 240.5, "currency": "EUR"},
        )
        self.assertEqual(uploaded.status_code, 200)
        invoice = uploaded.json()["item"]
        self.assertEqual(invoice["ocrStatus"], "tolerance_checked")

        approval_response = self.client.post(
            f"/api/invoices/{invoice['invoiceId']}/submit-approval",
            headers={"X-GTMS-User": "finance-1"},
        )
        self.assertEqual(approval_response.status_code, 200)
        approval = approval_response.json()["item"]

        approved = self.client.post(
            f"/api/approvals/{approval['id']}/actions",
            headers={"X-GTMS-User": "finance-1"},
            json={"action": "approve", "expectedVersion": approval["version"], "note": "approved in api test"},
        )
        self.assertEqual(approved.status_code, 200)
        self.assertEqual(approved.json()["item"]["status"], "approved")

    def test_invoices_support_filters_and_meta(self) -> None:
        filtered = self.client.get("/api/invoices", params={"ocrStatus": "tolerance_checked"})
        self.assertEqual(filtered.status_code, 200)
        self.assertTrue(all(item["ocrStatus"] == "tolerance_checked" for item in filtered.json()["items"]))

        payload = filtered.json()
        self.assertIn("meta", payload)
        self.assertIn("ocrStatuses", payload["meta"]["filters"])
        self.assertIn("verifyStatuses", payload["meta"]["filters"])

    def test_language_settings_persist(self) -> None:
        current = self.client.get("/api/settings/language")
        self.assertEqual(current.status_code, 200)
        items = current.json()["items"]
        items[0]["value"] = "Dashboard Updated"
        saved = self.client.put("/api/settings/language", json={"items": items})
        self.assertEqual(saved.status_code, 200)
        reread = self.client.get("/api/settings/language")
        self.assertEqual(reread.json()["items"][0]["value"], "Dashboard Updated")

    def test_contracts_support_search_create_update_and_export(self) -> None:
        searched = self.client.get("/api/contracts", params={"q": "Regional"})
        self.assertEqual(searched.status_code, 200)
        self.assertTrue(any("Regional" in item["description"] for item in searched.json()["items"]))

        created = self.client.post(
            "/api/contracts",
            json={
                "contractId": "CTR-2026-099",
                "routeId": "ROUTE-CN-DET",
                "routeDesc": "Shanghai → Detroit",
                "supplierId": "9080097",
                "logisticsStatus": "50",
                "purchasingGroup": "CO8",
                "description": "Prototype parity contract",
                "budgetStartDate": "2026-05-01",
                "budgetEndDate": "2026-12-31",
                "currency": "USD",
                "totalAmount": 300000,
                "bu": "BU03",
                "region": "Asia",
                "plantId": "PLANT-003",
                "rateBasis": "per_trip",
                "details": [],
            },
        )
        self.assertEqual(created.status_code, 200)
        self.assertEqual(created.json()["item"]["contractId"], "CTR-2026-099")

        updated = self.client.put(
            "/api/contracts/CTR-2026-099",
            json={
                "description": "Prototype parity contract updated",
                "currency": "EUR",
                "region": "Europe",
            },
        )
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.json()["item"]["currency"], "EUR")

        exported = self.client.get("/api/contracts/export", params={"q": "updated"})
        self.assertEqual(exported.status_code, 200)
        self.assertIn("text/csv", exported.headers["content-type"])
        self.assertIn("CTR-2026-099", exported.text)

    def test_suppliers_support_search_create_update_and_export(self) -> None:
        searched = self.client.get("/api/suppliers", params={"q": "Logistics"})
        self.assertEqual(searched.status_code, 200)
        self.assertTrue(any("Logistics" in item["descriptionEn"] for item in searched.json()["items"]))

        created = self.client.post(
            "/api/suppliers",
            json={
                "supplierId": "9080999",
                "name": "Prototype Supplier Ltd.",
                "address": "1 Demo Street",
                "city": "Shanghai",
                "province": "Shanghai",
                "companyCode": "CN001",
                "country": "China",
                "effectiveDate": "2026-04-01",
                "currency": "CNY",
                "descriptionEn": "Prototype supplier entry",
            },
        )
        self.assertEqual(created.status_code, 200)
        self.assertEqual(created.json()["item"]["supplierId"], "9080999")

        updated = self.client.put(
            "/api/suppliers/9080999",
            json={"city": "Suzhou", "descriptionEn": "Prototype supplier updated"},
        )
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.json()["item"]["city"], "Suzhou")

        exported = self.client.get("/api/suppliers/export", params={"q": "updated"})
        self.assertEqual(exported.status_code, 200)
        self.assertIn("9080999", exported.text)

    def test_users_support_search_create_update_and_export(self) -> None:
        searched = self.client.get("/api/users", params={"q": "john.doe"})
        self.assertEqual(searched.status_code, 200)
        self.assertTrue(any(item["userId"] == "planner-1" for item in searched.json()["items"]))

        created = self.client.post(
            "/api/users",
            json={
                "userId": "planner-2",
                "name": "Planner Two",
                "email": "planner.two@yanfeng.com",
                "role": "logistics_planner",
                "status": "active",
                "department": "Logistics Planning",
                "password": "gtms123",
            },
        )
        self.assertEqual(created.status_code, 200)
        self.assertEqual(created.json()["item"]["userId"], "planner-2")

        updated = self.client.put(
            "/api/users/planner-2",
            json={"department": "Network Planning", "status": "inactive"},
        )
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.json()["item"]["department"], "Network Planning")

        exported = self.client.get("/api/users/export", params={"q": "planner.two"})
        self.assertEqual(exported.status_code, 200)
        self.assertIn("planner-2", exported.text)

    def test_language_entries_support_search_create_update_and_export(self) -> None:
        searched = self.client.get("/api/settings/language", params={"q": "dashboard", "language": "zh-CN"})
        self.assertEqual(searched.status_code, 200)
        self.assertTrue(all(item["language"] == "zh-CN" for item in searched.json()["items"]))

        created = self.client.post(
            "/api/settings/language",
            json={
                "key": "dashboard.subtitle",
                "language": "zh-CN",
                "description": "首页副标题",
                "value": "运输管理协同中心",
            },
        )
        self.assertEqual(created.status_code, 200)
        entry_id = created.json()["item"]["id"]

        updated = self.client.put(
            f"/api/settings/language/{entry_id}",
            json={"value": "运输管理中枢"},
        )
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.json()["item"]["value"], "运输管理中枢")

        exported = self.client.get("/api/settings/language/export", params={"q": "subtitle"})
        self.assertEqual(exported.status_code, 200)
        self.assertIn("dashboard.subtitle", exported.text)

    def test_tolerance_rules_support_search_create_update_and_export(self) -> None:
        searched = self.client.get("/api/settings/tolerance-rules", params={"q": "ROUTE"})
        self.assertEqual(searched.status_code, 200)
        self.assertGreaterEqual(len(searched.json()["items"]), 1)

        created = self.client.post(
            "/api/settings/tolerance-rules",
            json={
                "ruleId": "TOL-NEW-001",
                "scope": "route",
                "scopeValue": "ROUTE-CN-DET",
                "thresholdValue": 12.5,
                "thresholdType": "percent",
                "priority": 3,
            },
        )
        self.assertEqual(created.status_code, 200)
        self.assertEqual(created.json()["item"]["ruleId"], "TOL-NEW-001")

        updated = self.client.put(
            "/api/settings/tolerance-rules/TOL-NEW-001",
            json={"thresholdValue": 15.0, "priority": 4},
        )
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.json()["item"]["thresholdValue"], 15.0)

        exported = self.client.get("/api/settings/tolerance-rules/export", params={"q": "CN-DET"})
        self.assertEqual(exported.status_code, 200)
        self.assertIn("TOL-NEW-001", exported.text)

    def test_master_data_frontend_assets_reflect_maintenance_shell(self) -> None:
        app_js = self.client.get("/app.js")
        self.assertEqual(app_js.status_code, 200)
        self.assertIn("导出当前结果", app_js.text)
        self.assertIn("新增记录", app_js.text)
        self.assertIn("renderMasterDataPage", app_js.text)
        self.assertIn("data-master-edit", app_js.text)
        self.assertIn("drawer-panel", app_js.text)
        self.assertIn("data-master-more", app_js.text)
        self.assertIn("管理列表", app_js.text)
        self.assertIn("master-page-summary", app_js.text)
        self.assertIn("cell-wrap", app_js.text)

        styles = self.client.get("/styles.css")
        self.assertEqual(styles.status_code, 200)
        self.assertIn(".drawer-panel", styles.text)
        self.assertIn(".master-page-header", styles.text)
        self.assertIn(".cell-wrap", styles.text)

    def test_contract_page_visual_copy_and_structure_are_aligned(self) -> None:
        app_js = self.client.get("/app.js")
        self.assertEqual(app_js.status_code, 200)
        text = app_js.text
        self.assertIn('title: "合同管理"', text)
        self.assertIn('subtitle: "维护合同主数据与结算基础信息。"', text)
        self.assertIn('label: "合同编号"', text)
        self.assertIn('label: "描述"', text)
        self.assertIn('label: "路线"', text)
        self.assertIn('label: "供应商"', text)
        self.assertIn('label: "区域"', text)
        self.assertIn('label: "币种"', text)
        self.assertIn('label: "生效期间"', text)
        self.assertIn("新增合同", text)
        self.assertIn("导出结果", text)
        self.assertIn("基础信息", text)
        self.assertIn("路线与供应商", text)
        self.assertIn("财务与期间", text)

    def test_remaining_master_data_pages_visual_copy_and_structure_are_aligned(self) -> None:
        app_js = self.client.get("/app.js")
        self.assertEqual(app_js.status_code, 200)
        text = app_js.text

        self.assertIn('title: "供应商管理"', text)
        self.assertIn('subtitle: "维护供应商主数据与合作基础信息。"', text)
        self.assertIn("新增供应商", text)
        self.assertIn('label: "生效日期"', text)
        self.assertIn("地域与结算", text)
        self.assertIn("说明信息", text)

        self.assertIn('title: "用户管理"', text)
        self.assertIn('subtitle: "维护账号主数据与角色分配信息。"', text)
        self.assertIn("新增用户", text)
        self.assertIn("账号与角色", text)
        self.assertIn("状态与组织", text)

        self.assertIn('title: "语言管理"', text)
        self.assertIn('subtitle: "维护多语言文案与界面翻译项。"', text)
        self.assertIn("新增语言项", text)
        self.assertIn("文案内容", text)

        self.assertIn('title: "容差规则管理"', text)
        self.assertIn('subtitle: "维护容差规则与例外判定基础配置。"', text)
        self.assertIn("新增规则", text)
        self.assertIn("阈值配置", text)

    def test_order_pages_visual_copy_and_structure_are_aligned(self) -> None:
        app_js = self.client.get("/app.js")
        self.assertEqual(app_js.status_code, 200)
        text = app_js.text

        self.assertIn('title: "运单管理"', text)
        self.assertIn('subtitle: "维护运单主任务、执行状态与运输计划。"', text)
        self.assertIn("新建运单", text)
        self.assertIn("业务状态", text)
        self.assertIn("运输方向", text)
        self.assertIn("运单列表", text)

        self.assertIn("运单创建", text)
        self.assertIn("基础信息", text)
        self.assertIn("合同与承运", text)
        self.assertIn("路线与时间", text)
        self.assertIn("装运信息", text)

        self.assertIn("运单详情", text)
        self.assertIn("业务快照", text)
        self.assertIn("活动轨迹", text)

    def test_loading_rate_page_visual_copy_and_structure_are_aligned(self) -> None:
        app_js = self.client.get("/app.js")
        self.assertEqual(app_js.status_code, 200)
        text = app_js.text

        self.assertIn("装载率管理", text)
        self.assertIn("维护识别记录、装载确认与人工复核进度。", text)
        self.assertIn("识别上传", text)
        self.assertIn("记录列表", text)
        self.assertIn("业务状态", text)
        self.assertIn("关联运单", text)
        self.assertIn("置信度", text)
        self.assertIn("可视化证据", text)
        self.assertIn("请人工处理", text)

    def test_invoice_pages_visual_copy_and_structure_are_aligned(self) -> None:
        app_js = self.client.get("/app.js")
        self.assertEqual(app_js.status_code, 200)
        text = app_js.text

        self.assertIn("发票管理", text)
        self.assertIn("维护发票识别结果、校验状态与审批提交进度。", text)
        self.assertIn("发票上传", text)
        self.assertIn("发票列表", text)
        self.assertIn("OCR状态", text)
        self.assertIn("校验状态", text)

        self.assertIn("发票详情", text)
        self.assertIn("识别摘要", text)
        self.assertIn("校验与审批", text)

    def test_approvals_support_filters_and_meta(self) -> None:
        filtered = self.client.get("/api/approvals", params={"status": "approved"})
        self.assertEqual(filtered.status_code, 200)
        self.assertTrue(all(item["status"] == "approved" for item in filtered.json()["items"]))

        payload = filtered.json()
        self.assertIn("meta", payload)
        self.assertIn("statuses", payload["meta"]["filters"])
        self.assertIn("steps", payload["meta"]["filters"])

    def test_approvals_page_visual_copy_and_structure_are_aligned(self) -> None:
        app_js = self.client.get("/app.js")
        self.assertEqual(app_js.status_code, 200)
        text = app_js.text

        self.assertIn("审批管理", text)
        self.assertIn("维护审批流转、异常差异与处理动作进度。", text)
        self.assertIn("审批列表", text)
        self.assertIn("当前环节", text)
        self.assertIn("审批状态", text)
        self.assertIn("差异金额", text)

    def test_ai_tasks_support_filters_and_meta(self) -> None:
        filtered = self.client.get("/api/ai-tasks", params={"status": "completed"})
        self.assertEqual(filtered.status_code, 200)
        self.assertTrue(all(item["status"] == "completed" for item in filtered.json()["items"]))

        payload = filtered.json()
        self.assertIn("meta", payload)
        self.assertIn("statuses", payload["meta"]["filters"])
        self.assertIn("owners", payload["meta"]["filters"])

    def test_ai_tasks_page_visual_copy_and_structure_are_aligned(self) -> None:
        app_js = self.client.get("/app.js")
        self.assertEqual(app_js.status_code, 200)
        text = app_js.text

        self.assertIn("AI任务管理", text)
        self.assertIn("维护任务状态、负责人分配与执行摘要。", text)
        self.assertIn("任务筛选", text)
        self.assertIn("任务列表", text)
        self.assertIn("负责人", text)
        self.assertIn("任务状态", text)

    def test_bootstrap_exposes_routing_recommendations_menu(self) -> None:
        response = self.client.get("/api/bootstrap", headers={"X-GTMS-User": "planner-1"})
        self.assertEqual(response.status_code, 200)
        routes = response.json()["routes"]
        self.assertTrue(any(item["path"] == "/routing-recommendations" for item in routes))

    def test_bootstrap_exposes_ai_prediction_menu(self) -> None:
        response = self.client.get("/api/bootstrap", headers={"X-GTMS-User": "planner-1"})
        self.assertEqual(response.status_code, 200)
        routes = response.json()["routes"]
        self.assertTrue(any(item["path"] == "/ai-prediction" for item in routes))

    def test_bootstrap_exposes_ai_business_board_menu(self) -> None:
        response = self.client.get("/api/bootstrap", headers={"X-GTMS-User": "planner-1"})
        self.assertEqual(response.status_code, 200)
        routes = response.json()["routes"]
        self.assertTrue(any(item["path"] == "/ai-business-board" for item in routes))

    def test_ai_business_board_workspace_returns_scope_shell(self) -> None:
        response = self.client.get(
            "/api/ai-business-board",
            params={"period": "2026-03", "plantId": "PLANT-001", "domain": "cost-insight"},
            headers={"X-GTMS-User": "planner-1"},
        )
        self.assertEqual(response.status_code, 200)
        payload = response.json()

        self.assertEqual(payload["filters"]["period"], "2026-03")
        self.assertEqual(payload["filters"]["plantId"], "PLANT-001")
        self.assertEqual(payload["filters"]["domain"], "cost-insight")
        self.assertIn("domains", payload["meta"]["filterOptions"])
        self.assertIn("sessionId", payload["session"])
        self.assertIn("boardRevision", payload["session"])
        self.assertIn("leftPane", payload)
        self.assertIn("centerPane", payload)
        self.assertIn("rightPane", payload)
        self.assertEqual(payload["centerPane"]["board"]["title"], "")
        self.assertEqual(payload["centerPane"]["board"]["summary"], "")
        self.assertEqual(payload["centerPane"]["board"]["modules"], [])
        self.assertEqual(payload["leftPane"]["outline"], [])
        self.assertEqual(payload["leftPane"]["recentChanges"], [])
        self.assertEqual(payload["rightPane"]["conversation"], [])

    def test_ai_business_board_query_returns_board_contract(self) -> None:
        response = self.client.post(
            "/api/ai-business-board/query",
            headers={"X-GTMS-User": "planner-1"},
            json={
                "question": "帮我看 3 月上海工厂的运输成本异常，并做一个便于管理层查看的看板。",
                "filters": {"period": "2026-03", "plantId": "PLANT-001", "domain": "cost-insight"},
            },
        )
        self.assertEqual(response.status_code, 200)
        payload = response.json()

        self.assertIn("session", payload)
        self.assertEqual(payload["session"]["boardRevision"], 1)
        self.assertIn("board", payload)
        self.assertIn("patchOps", payload)
        self.assertIn("conversationItem", payload)
        self.assertIn("telemetry", payload)
        self.assertIn("layout", payload["board"])
        self.assertIn("template", payload["board"])
        self.assertIn("key", payload["board"]["template"])
        module_types = {item["type"] for item in payload["board"]["modules"]}
        self.assertTrue({"metric_group", "table", "chart", "ai_summary"}.issubset(module_types))
        self.assertTrue(all(item.get("moduleId") for item in payload["board"]["modules"]))
        self.assertEqual(payload["telemetry"]["period"], "2026-03")
        self.assertEqual(payload["telemetry"]["plantId"], "PLANT-001")
        self.assertEqual(payload["telemetry"]["domain"], "cost-insight")

    def test_ai_business_board_accepts_workspace_preview_session_id_on_first_post(self) -> None:
        workspace = self.client.get(
            "/api/ai-business-board",
            params={"period": "2026-03", "plantId": "PLANT-001", "domain": "cost-insight"},
            headers={"X-GTMS-User": "planner-1"},
        )
        self.assertEqual(workspace.status_code, 200)
        preview_session_id = workspace.json()["session"]["sessionId"]
        self.assertTrue(preview_session_id)

        response = self.client.post(
            "/api/ai-business-board/query",
            headers={"X-GTMS-User": "planner-1"},
            json={
                "sessionId": preview_session_id,
                "question": "帮我做一个上海工厂运输成本异常看板。",
                "filters": {"period": "2026-03", "plantId": "PLANT-001", "domain": "cost-insight"},
            },
        )
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["session"]["sessionId"], preview_session_id)
        self.assertEqual(payload["session"]["boardRevision"], 1)

    def test_ai_business_board_follow_up_increments_revision_and_preserves_session(self) -> None:
        first = self.client.post(
            "/api/ai-business-board/query",
            headers={"X-GTMS-User": "planner-1"},
            json={
                "question": "帮我做一个上海工厂运输成本异常看板。",
                "filters": {"period": "2026-03", "plantId": "PLANT-001", "domain": "cost-insight"},
            },
        )
        self.assertEqual(first.status_code, 200)
        first_payload = first.json()

        second = self.client.post(
            "/api/ai-business-board/query",
            headers={"X-GTMS-User": "planner-1"},
            json={
                "sessionId": first_payload["session"]["sessionId"],
                "question": "再加一个按线路排序的 top2 明细表。",
                "filters": {"period": "2026-03", "plantId": "PLANT-001", "domain": "cost-insight"},
            },
        )
        self.assertEqual(second.status_code, 200)
        second_payload = second.json()

        self.assertEqual(second_payload["session"]["sessionId"], first_payload["session"]["sessionId"])
        self.assertGreater(second_payload["session"]["boardRevision"], first_payload["session"]["boardRevision"])
        self.assertTrue(second_payload["patchOps"])
        first_ids = {item["moduleId"] for item in first_payload["board"]["modules"]}
        second_ids = {item["moduleId"] for item in second_payload["board"]["modules"]}
        self.assertTrue(first_ids & second_ids)
        workspace = self.client.get(
            "/api/ai-business-board",
            params={
                "sessionId": first_payload["session"]["sessionId"],
                "period": "2026-03",
                "plantId": "PLANT-001",
                "domain": "cost-insight",
            },
            headers={"X-GTMS-User": "planner-1"},
        )
        self.assertEqual(workspace.status_code, 200)
        self.assertEqual(workspace.json()["session"]["boardRevision"], second_payload["session"]["boardRevision"])

    def test_ai_business_board_scope_change_does_not_overwrite_existing_session(self) -> None:
        first = self.client.post(
            "/api/ai-business-board/query",
            headers={"X-GTMS-User": "planner-1"},
            json={
                "question": "帮我做一个上海工厂运输成本异常看板。",
                "filters": {"period": "2026-03", "plantId": "PLANT-001", "domain": "cost-insight"},
            },
        )
        self.assertEqual(first.status_code, 200)
        first_payload = first.json()

        second = self.client.post(
            "/api/ai-business-board/query",
            headers={"X-GTMS-User": "planner-1"},
            json={
                "sessionId": first_payload["session"]["sessionId"],
                "question": "帮我看长沙工厂的异常运单并生成看板。",
                "filters": {"period": "2026-03", "plantId": "PLANT-002", "domain": "exception-alerts"},
            },
        )
        self.assertEqual(second.status_code, 200)
        second_payload = second.json()

        self.assertNotEqual(second_payload["session"]["sessionId"], first_payload["session"]["sessionId"])
        original_session = self.client.get(
            "/api/ai-business-board",
            params={
                "sessionId": first_payload["session"]["sessionId"],
                "period": "2026-03",
                "plantId": "PLANT-001",
                "domain": "cost-insight",
            },
            headers={"X-GTMS-User": "planner-1"},
        )
        self.assertEqual(original_session.status_code, 200)
        self.assertEqual(original_session.json()["session"]["boardRevision"], 1)

    def test_ai_business_board_workspace_does_not_auto_restore_previous_session_without_session_id(self) -> None:
        first = self.client.post(
            "/api/ai-business-board/query",
            headers={"X-GTMS-User": "planner-1"},
            json={
                "question": "帮我做一个上海工厂运输成本异常看板。",
                "filters": {"period": "2026-03", "plantId": "PLANT-001", "domain": "cost-insight"},
            },
        )
        self.assertEqual(first.status_code, 200)

        workspace = self.client.get(
            "/api/ai-business-board",
            params={"period": "2026-03", "plantId": "PLANT-001", "domain": "cost-insight"},
            headers={"X-GTMS-User": "planner-1"},
        )
        self.assertEqual(workspace.status_code, 200)
        payload = workspace.json()
        self.assertEqual(payload["centerPane"]["board"]["modules"], [])
        self.assertEqual(payload["rightPane"]["conversation"], [])

    def test_ai_prediction_workspace_api_returns_three_agent_contract(self) -> None:
        response = self.client.get("/api/ai-prediction", params={"agent": "insight"})
        self.assertEqual(response.status_code, 200)
        payload = response.json()

        self.assertEqual(payload["agent"]["key"], "insight")
        self.assertEqual(len(payload["agents"]), 3)
        self.assertGreaterEqual(len(payload["meta"]["filterOptions"]["plants"]), 5)
        self.assertTrue(any(item["label"] == "上海座椅总成工厂" for item in payload["meta"]["filterOptions"]["plants"]))
        self.assertTrue(any(item["label"] == "广州华南制造工厂" for item in payload["meta"]["filterOptions"]["plants"]))
        self.assertGreaterEqual(len(payload["meta"]["filterOptions"]["routes"]), 6)
        self.assertGreaterEqual(len(payload["meta"]["filterOptions"]["suppliers"]), 4)
        self.assertIn("leftPane", payload)
        self.assertIn("centerPane", payload)
        self.assertIn("rightPane", payload)
        self.assertIn("quickPrompts", payload["rightPane"])
        self.assertTrue(payload["rightPane"]["quickPrompts"])
        self.assertGreaterEqual(len(payload["leftPane"]["items"]), 5)
        self.assertIn("metricCards", payload["centerPane"])
        self.assertIn("charts", payload["centerPane"])
        self.assertIn("detailSections", payload["centerPane"])
        self.assertIn("drawerPayload", payload["leftPane"]["items"][0])
        self.assertIn("drawerPayload", payload["centerPane"]["metricCards"][0])
        self.assertIn("drawerPayload", payload["centerPane"]["charts"][0])
        self.assertIn("drawerPayload", payload["centerPane"]["detailSections"][0])
        self.assertNotIn("recommendedAgent", payload)
        self.assertNotIn("autoSelectAgent", payload)

    def test_ai_prediction_workspace_changes_with_period_filter(self) -> None:
        feb = self.client.get("/api/ai-prediction", params={"agent": "insight", "period": "2026-02", "plantId": "PLANT-001"})
        mar = self.client.get("/api/ai-prediction", params={"agent": "insight", "period": "2026-03", "plantId": "PLANT-001"})
        self.assertEqual(feb.status_code, 200)
        self.assertEqual(mar.status_code, 200)

        feb_payload = feb.json()
        mar_payload = mar.json()
        self.assertEqual(feb_payload["filters"]["period"], "2026-02")
        self.assertEqual(mar_payload["filters"]["period"], "2026-03")
        self.assertNotEqual(
            feb_payload["centerPane"]["metricCards"][0]["value"],
            mar_payload["centerPane"]["metricCards"][0]["value"],
        )

    def test_ai_prediction_query_returns_evidence_backed_answer(self) -> None:
        response = self.client.post(
            "/api/ai-prediction/query",
            json={
                "agent": "insight",
                "question": "为什么本月某工厂运输成本突然升高？",
                "selectedRecordId": "REC-001",
                "filters": {"period": "2026-03", "plantId": "PLANT-001"},
            },
        )
        self.assertEqual(response.status_code, 200)
        payload = response.json()

        self.assertIn("answer", payload)
        self.assertTrue(payload["answer"]["summary"])
        self.assertTrue(payload["answer"]["metricComparisons"])
        self.assertTrue(payload["answer"]["locationFindings"])
        self.assertTrue(payload["answer"]["trendEvidence"])
        self.assertTrue(payload["answer"]["causeBreakdown"])
        self.assertIn("provider", payload["answer"])
        self.assertIn("modelVersion", payload["answer"])
        self.assertIn("source", payload["answer"])
        self.assertIn("guardrailStatus", payload["answer"])
        self.assertIn("guardrailReason", payload["answer"])
        self.assertIn("telemetry", payload)
        self.assertEqual(payload["telemetry"]["agent"], "insight")
        self.assertIn("latencyMs", payload["telemetry"])
        self.assertEqual(payload["conversationItem"]["role"], "assistant")

    def test_ai_prediction_telemetry_records_recent_queries(self) -> None:
        response = self.client.post(
            "/api/ai-prediction/query",
            json={
                "agent": "alert",
                "question": "今天有哪些高风险异常运单？",
                "selectedRecordId": "ALT-001",
                "filters": {"period": "2026-03", "plantId": "PLANT-002"},
            },
        )
        self.assertEqual(response.status_code, 200)

        telemetry = self.client.get("/api/ai-prediction/telemetry", params={"limit": 5})
        self.assertEqual(telemetry.status_code, 200)
        payload = telemetry.json()
        self.assertIn("items", payload)
        self.assertTrue(payload["items"])
        self.assertEqual(payload["items"][0]["agent"], "alert")
        self.assertIn("source", payload["items"][0])
        self.assertIn("latencyMs", payload["items"][0])

    def test_ai_prediction_workspace_restores_current_user_history(self) -> None:
        question = "为什么本月某工厂运输成本突然升高？"
        response = self.client.post(
            "/api/ai-prediction/query",
            headers={"X-GTMS-User": "planner-1"},
            json={
                "agent": "insight",
                "question": question,
                "selectedRecordId": "REC-001",
                "filters": {"period": "2026-03", "plantId": "PLANT-001"},
            },
        )
        self.assertEqual(response.status_code, 200)

        workspace = self.client.get(
            "/api/ai-prediction",
            params={"agent": "insight", "period": "2026-03", "plantId": "PLANT-001"},
            headers={"X-GTMS-User": "planner-1"},
        )
        self.assertEqual(workspace.status_code, 200)
        conversation = workspace.json()["rightPane"]["conversation"]

        self.assertTrue(any(item["role"] == "user" and item["content"] == question for item in conversation))
        self.assertTrue(any(item["role"] == "assistant" and item.get("modelVersion") == "gpt-5.4_yfi" for item in conversation))

    def test_ai_prediction_history_is_scoped_per_user(self) -> None:
        question = "哪些承运商绩效下降最快？"
        response = self.client.post(
            "/api/ai-prediction/query",
            headers={"X-GTMS-User": "planner-1"},
            json={
                "agent": "carrier-performance",
                "question": question,
                "selectedRecordId": "CAR-GZ-001",
                "filters": {"period": "2026-03", "plantId": "PLANT-005"},
            },
        )
        self.assertEqual(response.status_code, 200)

        planner_workspace = self.client.get(
            "/api/ai-prediction",
            params={"agent": "carrier-performance", "period": "2026-03", "plantId": "PLANT-005"},
            headers={"X-GTMS-User": "planner-1"},
        )
        finance_workspace = self.client.get(
            "/api/ai-prediction",
            params={"agent": "carrier-performance", "period": "2026-03", "plantId": "PLANT-005"},
            headers={"X-GTMS-User": "finance-1"},
        )
        self.assertEqual(planner_workspace.status_code, 200)
        self.assertEqual(finance_workspace.status_code, 200)

        planner_conversation = planner_workspace.json()["rightPane"]["conversation"]
        finance_conversation = finance_workspace.json()["rightPane"]["conversation"]
        self.assertTrue(any(item["role"] == "user" and item["content"] == question for item in planner_conversation))
        self.assertFalse(any(item["role"] == "user" and item["content"] == question for item in finance_conversation))

    def test_ai_prediction_query_supports_skill_override_and_telemetry_fields(self) -> None:
        response = self.client.post(
            "/api/ai-prediction/query",
            json={
                "agent": "insight",
                "skill": "trend_forecast",
                "question": "下个月运输成本会怎么变化？",
                "selectedRecordId": "REC-001",
                "filters": {"period": "2026-03", "plantId": "PLANT-001"},
            },
        )
        self.assertEqual(response.status_code, 200)
        payload = response.json()

        self.assertEqual(payload["answer"].get("skill"), "trend_forecast")
        self.assertEqual(payload["answer"].get("skillRouteMode"), "manual")
        self.assertEqual(payload["telemetry"].get("skill"), "trend_forecast")
        self.assertEqual(payload["telemetry"].get("skillRouteMode"), "manual")
        self.assertEqual(payload["conversationItem"].get("skill"), "trend_forecast")

    def test_ai_prediction_page_visual_copy_and_structure_are_aligned(self) -> None:
        app_js = self.client.get("/app.js")
        self.assertEqual(app_js.status_code, 200)
        text = app_js.text

        self.assertIn("function t(", text)
        self.assertIn("language-switch", text)
        self.assertIn("topbar-control-group", text)
        self.assertIn("topbar-language-card", text)
        self.assertIn("topbar-control-strip", text)
        self.assertIn("topbar-language-inline", text)
        self.assertIn("topbar-tool-chip", text)
        self.assertIn("topbar-logout-chip", text)
        self.assertIn("user-chip-copy", text)
        self.assertIn("AI辅助预测", text)
        self.assertIn("数据洞察 Agent", text)
        self.assertIn("异常预警 Agent", text)
        self.assertIn("承运商绩效 Agent", text)
        self.assertIn("ai-prediction-inline-note", text)
        self.assertIn("ai-prediction-filter-actions", text)
        self.assertIn("ai-prediction-select", text)
        self.assertIn("/ai-prediction", text)
        self.assertIn("renderAiPredictionPage", text)
        self.assertIn("aiPredictionApplyCurrentFilters", text)
        self.assertIn("event.key === \"Escape\"", text)
        self.assertNotIn("ai-prediction-apply-btn", text)
        self.assertNotIn("应用筛选", text)
        self.assertIn("LLM来源", text)
        self.assertIn("当前Skill", text)
        self.assertIn("自动路由", text)
        self.assertIn("agent-message-title", text)
        self.assertIn("agent-skill-badge", text)
        self.assertIn("root-cause-analysis", text)
        self.assertIn("modelVersion", text)
        self.assertIn("source", text)
        self.assertIn("当前为降级回答", text)
        self.assertIn("正在分析", text)
        self.assertIn("分析中...", text)
        self.assertIn("byAgent", text)
        self.assertIn("isLoading", text)
        self.assertIn("lastData", text)
        self.assertIn("node.disabled = true", text)
        self.assertIn("aiPredictionModal", text)
        self.assertIn("drawerPayload", text)
        self.assertIn("suggestedQuestions", text)
        self.assertIn("继续分析", text)
        self.assertIn("ai-prediction-modal-close", text)
        self.assertIn("ai-prediction-modal-ask", text)
        self.assertIn("ai-prediction-modal-tab-summary", text)
        self.assertIn("ai-prediction-modal-tab-detail", text)
        self.assertNotIn("ai-prediction-modal-close-btn", text)
        self.assertIn("renderAiPredictionDetailTable", text)
        self.assertNotIn("系统自动推荐 Agent", text)
        self.assertNotIn("自动审批", text)
        self.assertNotIn("自动派单", text)

        styles = self.client.get("/styles.css")
        self.assertEqual(styles.status_code, 200)
        self.assertIn(".agent-workbench", styles.text)
        self.assertIn(".ai-prediction-inline-note", styles.text)
        self.assertIn(".ai-prediction-filter-actions", styles.text)
        self.assertIn(".ai-prediction-select", styles.text)
        self.assertIn(".topbar-control-group", styles.text)
        self.assertIn(".topbar-language-card", styles.text)
        self.assertIn(".topbar-control-strip", styles.text)
        self.assertIn(".topbar-language-inline", styles.text)
        self.assertIn(".topbar-tool-chip", styles.text)
        self.assertIn(".topbar-logout-chip", styles.text)
        self.assertIn(".user-chip-copy", styles.text)
        self.assertIn(".agent-sidebar-list", styles.text)
        self.assertIn(".agent-main-panel", styles.text)
        self.assertIn(".agent-chat-panel", styles.text)
        self.assertIn(".agent-message-meta", styles.text)
        self.assertIn(".agent-message-title", styles.text)
        self.assertIn(".agent-skill-badge", styles.text)
        self.assertIn(".agent-skill-badge.root-cause-analysis", styles.text)
        self.assertIn(".agent-main-panel .dashboard-overview", styles.text)
        self.assertIn("overflow-wrap: anywhere", styles.text)
        self.assertIn("button:disabled", styles.text)
        self.assertIn(".btn.primary:disabled", styles.text)
        self.assertIn(".ai-prediction-modal", styles.text)
        self.assertIn(".ai-prediction-modal-backdrop", styles.text)
        self.assertIn(".ai-prediction-modal-footer", styles.text)
        self.assertIn(".ai-prediction-modal-tabs-shell", styles.text)
        self.assertIn(".ai-prediction-modal-tab.active::after", styles.text)
        self.assertIn(".ai-prediction-summary-grid", styles.text)
        self.assertIn(".ai-prediction-summary-card", styles.text)
        self.assertIn(".ai-prediction-detail-table", styles.text)
        self.assertIn(".ai-prediction-detail-table-wrap", styles.text)
        self.assertIn(".ai-prediction-detail-table td.is-numeric", styles.text)
        self.assertIn(".ai-prediction-status-chip", styles.text)
        self.assertIn(".ai-prediction-detail-table td.is-currency", styles.text)
        self.assertIn(".ai-prediction-detail-table td.is-percentage", styles.text)
        self.assertIn(".ai-prediction-status-chip.danger", styles.text)

    def test_ai_business_board_page_visual_copy_and_structure_are_aligned(self) -> None:
        app_js = self.client.get("/app.js")
        self.assertEqual(app_js.status_code, 200)
        text = app_js.text

        self.assertIn("AI业务看板", text)
        self.assertIn("/ai-business-board", text)
        self.assertIn("renderAiBusinessBoardPage", text)
        self.assertIn("ai-business-board-question-input", text)
        self.assertIn("ai-business-board-domain-filter", text)
        self.assertIn("Business Board", text)
        self.assertIn("AI 看板助手", text)
        self.assertIn("business-board-module-grid", text)
        self.assertIn("groupAiBusinessBoardModules", text)
        self.assertIn("business-board-group", text)
        self.assertIn("business-board-section-grid", text)
        self.assertIn("zone-", text)
        self.assertIn("section-span-", text)
        self.assertIn("aboveFold", text)
        self.assertIn("defaultCollapsed", text)
        self.assertIn("priority-", text)
        self.assertIn("variant-", text)
        self.assertIn("business-board-collapsible", text)
        self.assertIn("business-board-group-collapsible", text)
        self.assertIn("business-board-template-chip", text)
        self.assertIn("business-board-empty-state", text)
        self.assertIn("business-board-empty-canvas", text)
        self.assertIn("data-ai-business-board-prompt", text)
        self.assertIn("sendAiBusinessBoardQuestion", text)
        self.assertNotIn("保存看板", text)
        self.assertNotIn("自动派单", text)

        styles = self.client.get("/styles.css")
        self.assertEqual(styles.status_code, 200)
        self.assertIn(".ai-business-board-filter-grid", styles.text)
        self.assertIn(".business-board-module-grid", styles.text)
        self.assertIn(".business-board-group", styles.text)
        self.assertIn(".business-board-section-grid", styles.text)
        self.assertIn(".business-board-group.section-span-2", styles.text)
        self.assertIn(".business-board-group.zone-hero", styles.text)
        self.assertIn(".business-board-group-collapsible", styles.text)
        self.assertIn(".business-board-template-chip", styles.text)
        self.assertIn(".business-board-module.priority-hero", styles.text)
        self.assertIn(".business-board-module-grid.is-single-column", styles.text)
        self.assertIn(".business-board-collapsible", styles.text)
        self.assertIn(".business-board-empty-state", styles.text)
        self.assertIn(".business-board-empty-canvas", styles.text)
        self.assertIn(".business-board-summary-section", styles.text)
        self.assertIn(".business-board-chart-stack", styles.text)
        self.assertIn(".business-board-module.span-2", styles.text)

    def test_routing_recommendations_page_visual_copy_and_structure_are_aligned(self) -> None:
        app_js = self.client.get("/app.js")
        self.assertEqual(app_js.status_code, 200)
        text = app_js.text

        self.assertIn("路径推荐", text)
        self.assertIn("多运单拼车排线推荐", text)
        self.assertIn("候选方案", text)
        self.assertIn("动态参数", text)
        self.assertIn("trafficIndex", text)
        self.assertIn("carrierAvailableCapacity", text)
        self.assertIn("selectedOrderIds", text)
        self.assertIn("/api/routing/recommendations", text)

    def test_execution_documents_api_and_page_visual_copy_are_aligned(self) -> None:
        recommendation = self.client.post(
            "/api/routing/recommendations",
            headers={"X-GTMS-User": "planner-1"},
            json={"orderIds": self._route_merge_order_ids()},
        ).json()["item"]
        valid_candidate = next(item for item in recommendation["candidates"] if item["status"] == "valid")
        accepted = self.client.post(
            f"/api/routing/recommendations/{recommendation['recommendationId']}/decision",
            headers={"X-GTMS-User": "planner-1"},
            json={"action": "accept", "selectedCandidateId": valid_candidate["candidateId"], "note": "accept for execution document"},
        )
        self.assertEqual(accepted.status_code, 200)
        execution_document_id = accepted.json()["item"].get("executionDocumentId")
        self.assertTrue(execution_document_id)

        listing = self.client.get("/api/execution-documents")
        self.assertEqual(listing.status_code, 200)
        self.assertTrue(any(item["executionDocumentId"] == execution_document_id for item in listing.json()["items"]))

        detail = self.client.get(f"/api/execution-documents/{execution_document_id}")
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.json()["item"]["executionDocumentId"], execution_document_id)

        app_js = self.client.get("/app.js")
        self.assertEqual(app_js.status_code, 200)
        text = app_js.text
        self.assertIn("执行单", text)
        self.assertIn("/execution-documents", text)
        self.assertIn("执行单详情", text)

    def test_frontend_contains_chinese_display_mappings(self) -> None:
        app_js = self.client.get("/app.js")
        self.assertEqual(app_js.status_code, 200)
        text = app_js.text
        self.assertIn("已完成", text)
        self.assertIn("审批中", text)
        self.assertIn("待处理", text)
        self.assertIn("物流计划员", text)
        self.assertIn("财务", text)
        self.assertIn("采购", text)
        self.assertIn("出厂", text)
        self.assertIn("入厂", text)
        self.assertIn("容差内", text)
        self.assertIn("超出容差", text)

    def test_root_shims_removed_for_pure_src_layout(self) -> None:
        self.assertFalse(os.path.exists(os.path.join(PROJECT_ROOT, "gtms_backbone")))
        self.assertFalse(os.path.exists(os.path.join(PROJECT_ROOT, "gtms_api")))

    def test_frontend_app_js_has_valid_javascript_syntax(self) -> None:
        completed = subprocess.run(
            ["node", "--check", os.path.join(PROJECT_ROOT, "client", "app.js")],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr or completed.stdout)

    def test_loading_rate_ai_template_exists_and_local_config_is_gitignored(self) -> None:
        self.assertTrue(os.path.exists(os.path.join(PROJECT_ROOT, "config", "loading-rate-ai.template.json")))
        with open(os.path.join(PROJECT_ROOT, ".gitignore"), "r", encoding="utf-8") as handle:
            contents = handle.read()
        self.assertIn("config/loading-rate-ai.local.json", contents)

    def test_spa_routes_serve_index_shell(self) -> None:
        for route in (
            "/",
            "/dashboard",
            "/orders",
            "/orders/new",
            "/loading-rate",
            "/invoices",
            "/approvals",
            "/contracts",
            "/suppliers",
            "/users",
            "/settings/language",
            "/settings/tolerance-rules",
            "/ai-tasks",
            "/ai-business-board",
            "/ai-prediction",
            "/routing-recommendations",
            "/execution-documents",
        ):
            response = self.client.get(route)
            self.assertEqual(response.status_code, 200, route)
            self.assertIn("GTMS运输管理系统", response.text)
            self.assertIn("app.js", response.text)

    def test_ai_prediction_workspace_migrates_old_runtime_state(self) -> None:
        with open(self.state_path, "w", encoding="utf-8") as handle:
            handle.write(
                """
                {
                  "app_info": {"name": "GTMS运输管理系统", "subtitle": "legacy", "description": "legacy"},
                  "contracts": [],
                  "suppliers": [],
                  "user_profiles": [],
                  "order_extras": {},
                  "language_entries": [],
                  "ai_tasks": [],
                  "ai_prediction_workspace": {
                    "filterOptions": {
                      "periods": ["2026-03"],
                      "plants": [
                        {"value": "PLANT-001", "label": "上海工厂"},
                        {"value": "PLANT-002", "label": "长沙工厂"},
                        {"value": "PLANT-003", "label": "武汉工厂"}
                      ]
                    },
                    "agents": [
                      {"key": "insight", "label": "数据洞察 Agent", "description": "legacy", "leftPane": {}, "centerPane": {}, "quickPrompts": []}
                    ]
                  }
                }
                """
            )
        app = build_app(
            db_path=self.db_path,
            state_path=self.state_path,
            client_dir=os.path.join(PROJECT_ROOT, "client"),
        )
        client = TestClient(app)
        payload = client.get("/api/ai-prediction", params={"agent": "insight"}).json()
        self.assertGreaterEqual(len(payload["meta"]["filterOptions"]["plants"]), 5)
        self.assertEqual(payload["currentPlant"]["label"], "上海座椅总成工厂")
        self.assertIn("drawerPayload", payload["leftPane"]["items"][0])


if __name__ == "__main__":
    unittest.main()
