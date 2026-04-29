from __future__ import annotations

import os
import sys
import unittest
from copy import deepcopy


PROJECT_ROOT = os.path.dirname(os.path.dirname(__file__))
SRC_ROOT = os.path.join(PROJECT_ROOT, "src")
if SRC_ROOT not in sys.path:
    sys.path.insert(0, SRC_ROOT)

from gtms_api.seed import default_ai_business_board_workspace, default_ai_prediction_workspace
from gtms_loading_ai.ai_business_board import build_ai_business_board_result


class AiBusinessBoardAiTests(unittest.TestCase):
    def _missing_config_path(self) -> str:
        return os.path.join(PROJECT_ROOT, "tests", "missing-ai-business-board-config-do-not-create.json")

    def _write_config_with_deployment(self, deployment: str) -> str:
        config_path = os.path.join(PROJECT_ROOT, "tests", "fixtures-ai-business-board-config.json")
        with open(config_path, "w", encoding="utf-8") as handle:
            handle.write(f'{{"endpoint":"https://example.internal","api_key":"secret","deployment":"{deployment}"}}')
        return config_path

    def test_business_board_llm_path_overrides_fallback_plan(self) -> None:
        config_path = self._write_config_with_deployment("gpt-5.4_yfi")
        fake_client = lambda **_: {
            "templateKey": "executive-overview",
            "templateReason": "用户强调管理层阅读与总览优先。",
            "boardTitle": "上海工厂 3 月成本异常管理看板",
            "boardSummary": "请优先关注高成本线路、异常趋势和管理层需要的关键解释。",
            "boardLayout": {
                "canvasVariant": "single-column",
                "density": "compact",
                "sectionPlan": [
                    {"group": "总览", "zone": "hero", "order": 1, "columnSpan": 2, "emphasis": "high", "aboveFold": True, "defaultCollapsed": False},
                    {"group": "趋势与结构", "zone": "main", "order": 2, "columnSpan": 2, "emphasis": "medium", "aboveFold": True, "defaultCollapsed": False},
                    {"group": "明细", "zone": "support", "order": 3, "columnSpan": 1, "emphasis": "low", "aboveFold": False, "defaultCollapsed": True},
                    {"group": "解释", "zone": "main", "order": 4, "columnSpan": 1, "emphasis": "medium", "aboveFold": False, "defaultCollapsed": False},
                ],
            },
            "modulePlan": [
                {"type": "metric_group", "title": "管理层关键指标", "whyThisExists": "先看总览指标。", "layoutSpan": 2, "group": "总览", "visualPriority": "hero", "renderVariant": "spotlight", "description": "优先展示高层最关心的核心指标。", "badge": "Hero", "order": 1},
                {"type": "chart", "title": "趋势优先", "whyThisExists": "先解释趋势。", "layoutSpan": 2, "group": "趋势与结构", "visualPriority": "primary", "renderVariant": "default", "order": 1},
                {"type": "table", "title": "TOP2 线路明细", "whyThisExists": "聚焦线路。", "layoutSpan": 2, "group": "明细", "visualPriority": "primary", "renderVariant": "dense", "defaultCollapsed": True, "order": 3},
                {"type": "ai_summary", "title": "AI 业务解释", "whyThisExists": "总结成可读说明。", "layoutSpan": 1, "group": "解释", "visualPriority": "secondary", "renderVariant": "compact", "order": 2},
            ],
            "insightBullets": ["上海→上海线路仍是最主要拖累。", "单均运费上升快于装载率改善。"],
            "followupQuestions": ["继续看 top2 线路原因", "补充环比解释"],
            "tableRowLimit": 2,
            "provider": "azure-gpt-5.4",
            "modelVersion": "gpt-4",
        }
        try:
            result = build_ai_business_board_result(
                question="帮我看 3 月上海工厂的运输成本异常，并做一个便于管理层查看的看板。",
                filters={"period": "2026-03", "plantId": "PLANT-001", "domain": "cost-insight"},
                board_workspace=default_ai_business_board_workspace(),
                ai_prediction_workspace=default_ai_prediction_workspace(),
                config_path=config_path,
                client=fake_client,
            )
        finally:
            os.remove(config_path)

        self.assertEqual(result["source"], "llm")
        self.assertEqual(result["provider"], "example.internal")
        self.assertEqual(result["modelVersion"], "gpt-5.4_yfi")
        self.assertEqual(result["board"]["template"]["key"], "executive-overview")
        self.assertIn("管理层", result["board"]["template"]["reason"])
        self.assertEqual(result["board"]["title"], "上海工厂 3 月成本异常管理看板")
        self.assertEqual(result["board"]["layout"]["canvasVariant"], "single-column")
        self.assertEqual(result["board"]["layout"]["density"], "compact")
        self.assertEqual(result["board"]["layout"]["sections"][0]["group"], "总览")
        self.assertEqual(result["board"]["layout"]["sections"][0]["zone"], "hero")
        self.assertEqual(result["board"]["layout"]["sections"][2]["emphasis"], "low")
        self.assertTrue(result["board"]["layout"]["sections"][0]["aboveFold"])
        self.assertTrue(result["board"]["layout"]["sections"][2]["defaultCollapsed"])
        self.assertEqual(result["board"]["modules"][1]["title"], "管理层关键指标")
        self.assertEqual(result["board"]["modules"][1]["visualPriority"], "hero")
        self.assertEqual(result["board"]["modules"][1]["renderVariant"], "spotlight")
        table_module = next(item for item in result["board"]["modules"] if item["type"] == "table")
        self.assertEqual(len(table_module["rows"]), 2)
        self.assertTrue(table_module["defaultCollapsed"])
        insight_module = next(item for item in result["board"]["modules"] if item["type"] == "insight_list")
        self.assertIn("上海→上海线路仍是最主要拖累。", [item["value"] for item in insight_module["items"]])

    def test_business_board_llm_plan_can_repeat_module_type_with_unique_module_ids(self) -> None:
        config_path = self._write_config_with_deployment("gpt-5.4_yfi")
        fake_client = lambda **_: {
            "boardTitle": "重复图表编排测试",
            "boardSummary": "同类型模块允许多次出现，但必须有不同 moduleId。",
            "modulePlan": [
                {"type": "chart", "title": "趋势图 A", "whyThisExists": "先看趋势。", "layoutSpan": 2},
                {"type": "chart", "title": "趋势图 B", "whyThisExists": "再看结构。", "layoutSpan": 2},
                {"type": "metric_group", "title": "指标", "whyThisExists": "总览。", "layoutSpan": 2},
                {"type": "table", "title": "明细", "whyThisExists": "明细。", "layoutSpan": 2},
                {"type": "ai_summary", "title": "解释", "whyThisExists": "解释。", "layoutSpan": 1},
            ],
            "provider": "azure-gpt-5.4",
            "modelVersion": "gpt-5.4_yfi",
        }
        try:
            result = build_ai_business_board_result(
                question="请把趋势和结构拆成两个图表模块。",
                filters={"period": "2026-03", "plantId": "PLANT-001", "domain": "cost-insight"},
                board_workspace=default_ai_business_board_workspace(),
                ai_prediction_workspace=default_ai_prediction_workspace(),
                config_path=config_path,
                client=fake_client,
            )
        finally:
            os.remove(config_path)

        chart_ids = [item["moduleId"] for item in result["board"]["modules"] if item["type"] == "chart"]
        self.assertEqual(len(chart_ids), 2)
        self.assertEqual(len(set(chart_ids)), 2)

    def test_business_board_first_query_returns_required_module_mix(self) -> None:
        result = build_ai_business_board_result(
            question="帮我看 3 月上海工厂的运输成本异常，并做一个便于管理层查看的看板。",
            filters={"period": "2026-03", "plantId": "PLANT-001", "domain": "cost-insight"},
            board_workspace=default_ai_business_board_workspace(),
            ai_prediction_workspace=default_ai_prediction_workspace(),
            config_path=self._missing_config_path(),
        )

        self.assertEqual(result["source"], "fallback")
        self.assertEqual(result["board"]["template"]["key"], "executive-overview")
        module_types = {item["type"] for item in result["board"]["modules"]}
        self.assertTrue({"metric_group", "table", "chart", "ai_summary"}.issubset(module_types))
        self.assertTrue(all(item.get("moduleId") for item in result["board"]["modules"]))
        self.assertTrue(result["patchOps"])

    def test_business_board_fallback_can_choose_comparison_template(self) -> None:
        result = build_ai_business_board_result(
            question="对比上海工厂和其他工厂的运输成本差异，并总结原因。",
            filters={"period": "2026-03", "plantId": "PLANT-001", "domain": "cost-insight"},
            board_workspace=default_ai_business_board_workspace(),
            ai_prediction_workspace=default_ai_prediction_workspace(),
            config_path=self._missing_config_path(),
        )

        self.assertEqual(result["board"]["template"]["key"], "comparison-board")
        self.assertEqual(result["board"]["layout"]["density"], "compact")

    def test_business_board_follow_up_keeps_stable_module_ids_and_returns_patch_ops(self) -> None:
        first = build_ai_business_board_result(
            question="帮我做一个运输成本异常看板。",
            filters={"period": "2026-03", "plantId": "PLANT-001", "domain": "cost-insight"},
            board_workspace=default_ai_business_board_workspace(),
            ai_prediction_workspace=default_ai_prediction_workspace(),
            config_path=self._missing_config_path(),
        )
        second = build_ai_business_board_result(
            question="再加一个按线路排序的 top2 明细表。",
            filters={"period": "2026-03", "plantId": "PLANT-001", "domain": "cost-insight"},
            board_workspace=default_ai_business_board_workspace(),
            ai_prediction_workspace=default_ai_prediction_workspace(),
            current_session={"board": first["board"]},
            config_path=self._missing_config_path(),
        )

        first_ids = {item["moduleId"] for item in first["board"]["modules"]}
        second_ids = {item["moduleId"] for item in second["board"]["modules"]}
        self.assertEqual(first_ids, second_ids)
        self.assertTrue(second["patchOps"])
        self.assertTrue(any(item["op"] in {"update_board_meta", "upsert_module"} for item in second["patchOps"]))
        table_module = next(item for item in second["board"]["modules"] if item["type"] == "table")
        self.assertEqual(len(table_module["rows"]), 2)

    def test_business_board_guardrail_when_visual_evidence_is_missing(self) -> None:
        ai_prediction_workspace = deepcopy(default_ai_prediction_workspace())
        target = (
            ai_prediction_workspace["periodData"]["2026-03"]["viewsByAgent"]["insight"]["PLANT-001"]["centerPane"]
        )
        target["metricCards"] = []
        target["charts"] = []

        result = build_ai_business_board_result(
            question="帮我看 3 月上海工厂的运输成本异常。",
            filters={"period": "2026-03", "plantId": "PLANT-001", "domain": "cost-insight"},
            board_workspace=default_ai_business_board_workspace(),
            ai_prediction_workspace=ai_prediction_workspace,
            config_path=self._missing_config_path(),
        )

        self.assertEqual(result["source"], "guardrail")
        self.assertEqual(result["guardrailStatus"], "insufficient_context")
        module_types = {item["type"] for item in result["board"]["modules"]}
        self.assertEqual(module_types, {"scope_notice", "ai_summary"})


if __name__ == "__main__":
    unittest.main()
