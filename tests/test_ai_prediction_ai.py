from __future__ import annotations

import os
import sys
import unittest
from copy import deepcopy


PROJECT_ROOT = os.path.dirname(os.path.dirname(__file__))
SRC_ROOT = os.path.join(PROJECT_ROOT, "src")
if SRC_ROOT not in sys.path:
    sys.path.insert(0, SRC_ROOT)

from gtms_loading_ai.ai_prediction import build_ai_prediction_answer
from gtms_api.seed import default_ai_prediction_workspace


class AiPredictionAiTests(unittest.TestCase):
    def _missing_config_path(self) -> str:
        return os.path.join(PROJECT_ROOT, "tests", "missing-ai-prediction-config-do-not-create.json")

    def _write_config(self) -> str:
        return self._write_config_with_deployment("gpt-5.4")

    def _write_config_with_deployment(self, deployment: str) -> str:
        config_path = os.path.join(PROJECT_ROOT, "tests", "fixtures-ai-prediction-config.json")
        with open(config_path, "w", encoding="utf-8") as handle:
            handle.write(f'{{"endpoint":"https://example.internal","api_key":"secret","deployment":"{deployment}"}}')
        return config_path

    def test_ai_prediction_fake_llm_returns_structured_answer(self) -> None:
        config_path = self._write_config()
        fake_client = lambda **_: {
            "summary": "本月成本升高主要由异常线路和单均运费上升导致。",
            "metricComparisons": ["单均运费环比上涨 30.8%。"],
            "locationFindings": ["上海工厂与上海→上海线路贡献了主要异常。"],
            "trendEvidence": ["月度运费趋势在 06 月达到高点。"],
            "causeBreakdown": ["异常线路费用上浮。", "工厂出货波动。"],
            "provider": "azure-gpt-5.4",
            "modelVersion": "gpt-5.4",
        }
        try:
            result = build_ai_prediction_answer(
                question="为什么本月某工厂运输成本突然升高？",
                agent_key="insight",
                workspace=default_ai_prediction_workspace(),
                selected_record_id="REC-001",
                filters={"period": "2026-03", "plantId": "PLANT-001"},
                config_path=config_path,
                client=fake_client,
            )
        finally:
            os.remove(config_path)
        self.assertEqual(result["source"], "llm")
        self.assertEqual(result["provider"], "example.internal")
        self.assertEqual(result["modelVersion"], "gpt-5.4")
        self.assertTrue(result["metricComparisons"])
        self.assertTrue(result["locationFindings"])
        self.assertTrue(result["trendEvidence"])
        self.assertTrue(result["causeBreakdown"])

    def test_ai_prediction_falls_back_without_config(self) -> None:
        result = build_ai_prediction_answer(
            question="为什么本月某工厂运输成本突然升高？",
            agent_key="insight",
            workspace=default_ai_prediction_workspace(),
            selected_record_id="REC-001",
            filters={"period": "2026-03", "plantId": "PLANT-001"},
            config_path=self._missing_config_path(),
        )
        self.assertEqual(result["source"], "fallback")
        self.assertTrue(result["summary"])
        self.assertTrue(result["metricComparisons"])
        self.assertTrue(result["locationFindings"])
        self.assertTrue(result["trendEvidence"])
        self.assertTrue(result["causeBreakdown"])

    def test_ai_prediction_passes_agent_specific_prompt_profile_to_transport(self) -> None:
        config_path = self._write_config()
        captured: dict[str, object] = {}

        def fake_client(**kwargs):
            captured.update(kwargs)
            return {
                "summary": "承运商绩效下降与异常率抬升相关。",
                "metricComparisons": ["异常率高于基线。"],
                "locationFindings": ["主要集中在线路波动较大的承运商。"],
                "trendEvidence": ["月度趋势在高峰月份出现波峰。"],
                "causeBreakdown": ["异常率上升。"],
                "provider": "azure-gpt-5.4",
                "modelVersion": "gpt-5.4",
            }

        try:
            result = build_ai_prediction_answer(
                question="哪些承运商绩效下降最快？",
                agent_key="carrier-performance",
                workspace=default_ai_prediction_workspace(),
                selected_record_id="CAR-GZ-001",
                filters={"period": "2026-03", "plantId": "PLANT-005", "supplierId": "9080123"},
                config_path=config_path,
                client=fake_client,
            )
        finally:
            os.remove(config_path)

        self.assertEqual(result["source"], "llm")
        self.assertEqual(captured["agent_label"], "承运商绩效 Agent")
        self.assertEqual(captured["prompt_profile"], "carrier-performance")
        self.assertIn("承运商", str(captured["system_prompt"]))

    def test_ai_prediction_narrows_context_payload_for_alert_agent(self) -> None:
        config_path = self._write_config()
        captured: dict[str, object] = {}

        def fake_client(**kwargs):
            captured.update(kwargs)
            return {
                "summary": "异常风险集中在高倍率超标运单。",
                "metricComparisons": ["实际费率显著高于线路均价。"],
                "locationFindings": ["长沙工厂相关异常最突出。"],
                "trendEvidence": ["07 月均价出现异常尖峰。"],
                "causeBreakdown": ["计费口径异常。"],
                "provider": "azure-gpt-5.4",
                "modelVersion": "gpt-5.4",
            }

        try:
            result = build_ai_prediction_answer(
                question="今天有哪些高风险异常运单？",
                agent_key="alert",
                workspace=default_ai_prediction_workspace(),
                selected_record_id="ALT-CS-001",
                filters={"period": "2026-03", "plantId": "PLANT-002"},
                config_path=config_path,
                client=fake_client,
            )
        finally:
            os.remove(config_path)

        self.assertEqual(result["source"], "llm")
        payload = captured["context_payload"]
        self.assertEqual(payload["focusLens"], "anomaly-risk-localization")
        self.assertIn("selectedAnomaly", payload)
        self.assertIn("riskMetrics", payload)
        self.assertIn("historyTrend", payload)
        self.assertNotIn("carrierLeaderboard", payload)
        self.assertNotIn("costDistribution", payload)

    def test_ai_prediction_system_prompt_contains_agent_specific_few_shot(self) -> None:
        config_path = self._write_config()
        captured: dict[str, object] = {}

        def fake_client(**kwargs):
            captured.update(kwargs)
            return {
                "summary": "成本上升主要来自结构性线路涨价。",
                "metricComparisons": ["单均运费高于运单量增速。"],
                "locationFindings": ["上海相关线路贡献最大。"],
                "trendEvidence": ["近三个月趋势持续抬升。"],
                "causeBreakdown": ["高成本线路占比提升。"],
                "provider": "azure-gpt-5.4",
                "modelVersion": "gpt-5.4",
            }

        try:
            build_ai_prediction_answer(
                question="为什么本月某工厂运输成本突然升高？",
                agent_key="insight",
                workspace=default_ai_prediction_workspace(),
                selected_record_id="REC-001",
                filters={"period": "2026-03"},
                config_path=config_path,
                client=fake_client,
            )
        finally:
            os.remove(config_path)

        self.assertIn("Few-shot examples", str(captured["system_prompt"]))
        self.assertIn("为什么本月某工厂运输成本突然升高", str(captured["system_prompt"]))

    def test_ai_prediction_default_context_does_not_include_cross_plant_compare(self) -> None:
        config_path = self._write_config()
        captured: dict[str, object] = {}

        def fake_client(**kwargs):
            captured.update(kwargs)
            return {
                "summary": "当前工厂成本高于自身基线。",
                "metricComparisons": ["单均运费高于本工厂基线。"],
                "locationFindings": ["异常集中在线路层。"],
                "trendEvidence": ["本工厂环比持续走高。"],
                "causeBreakdown": ["高成本线路占比提升。"],
                "provider": "azure-gpt-5.4",
                "modelVersion": "gpt-5.4",
            }

        try:
            result = build_ai_prediction_answer(
                question="为什么本月某工厂运输成本突然升高？",
                agent_key="insight",
                workspace=default_ai_prediction_workspace(),
                selected_record_id="REC-001",
                filters={"period": "2026-03", "plantId": "PLANT-001"},
                config_path=config_path,
                client=fake_client,
            )
        finally:
            os.remove(config_path)

        self.assertEqual(result["source"], "llm")
        payload = captured["context_payload"]
        self.assertNotIn("comparePlants", payload)
        self.assertEqual(payload["focusScope"], "current-plant-only")

    def test_ai_prediction_explicit_compare_question_includes_cross_plant_context(self) -> None:
        config_path = self._write_config()
        captured: dict[str, object] = {}

        def fake_client(**kwargs):
            captured.update(kwargs)
            return {
                "summary": "当前工厂高于其他工厂的主要原因来自高成本线路。",
                "metricComparisons": ["高于其他工厂均值。"],
                "locationFindings": ["上海工厂更突出。"],
                "trendEvidence": ["同比和环比都高于其他工厂。"],
                "causeBreakdown": ["结构性线路差异。"],
                "provider": "azure-gpt-5.4",
                "modelVersion": "gpt-5.4",
            }

        try:
            result = build_ai_prediction_answer(
                question="和其他工厂对比，为什么上海座椅总成工厂本月运输成本更高？",
                agent_key="insight",
                workspace=default_ai_prediction_workspace(),
                selected_record_id="REC-001",
                filters={"period": "2026-03", "plantId": "PLANT-001"},
                config_path=config_path,
                client=fake_client,
            )
        finally:
            os.remove(config_path)

        self.assertEqual(result["source"], "llm")
        payload = captured["context_payload"]
        self.assertIn("comparePlants", payload)
        self.assertEqual(payload["focusScope"], "cross-plant-compare")
        self.assertGreaterEqual(len(payload["comparePlants"]), 2)

    def test_ai_prediction_auto_routes_question_to_root_cause_skill(self) -> None:
        config_path = self._write_config()
        captured: dict[str, object] = {}

        def fake_client(**kwargs):
            captured.update(kwargs)
            return {
                "summary": "主要由高成本线路和单均运费抬升驱动。",
                "metricComparisons": ["单均运费高于基线。"],
                "locationFindings": ["上海→上海线路贡献最高。"],
                "trendEvidence": ["趋势在本月出现抬升。"],
                "causeBreakdown": ["高成本线路占比提升。"],
                "provider": "azure-gpt-5.4",
                "modelVersion": "gpt-5.4",
            }

        try:
            result = build_ai_prediction_answer(
                question="为什么本月某工厂运输成本突然升高？",
                agent_key="insight",
                workspace=default_ai_prediction_workspace(),
                selected_record_id="REC-001",
                filters={"period": "2026-03", "plantId": "PLANT-001"},
                config_path=config_path,
                client=fake_client,
            )
        finally:
            os.remove(config_path)

        self.assertEqual(result.get("skill"), "root_cause_analysis")
        self.assertEqual(result.get("skillRouteMode"), "auto")
        self.assertEqual(captured.get("skill"), "root_cause_analysis")
        self.assertIn("根因分析", str(captured.get("system_prompt")))

    def test_ai_prediction_trend_forecast_skill_uses_skill_specific_context(self) -> None:
        config_path = self._write_config()
        captured: dict[str, object] = {}

        def fake_client(**kwargs):
            captured.update(kwargs)
            return {
                "summary": "下个月运输成本可能继续高位波动。",
                "metricComparisons": ["当前单均运费高于历史均值。"],
                "locationFindings": ["核心风险仍集中在上海工厂。"],
                "trendEvidence": ["过去三个月趋势持续上行。"],
                "causeBreakdown": ["高成本线路占比仍在抬升。"],
                "provider": "azure-gpt-5.4",
                "modelVersion": "gpt-5.4",
            }

        try:
            result = build_ai_prediction_answer(
                question="下个月运输成本会怎么变化？",
                agent_key="insight",
                workspace=default_ai_prediction_workspace(),
                selected_record_id="REC-001",
                filters={"period": "2026-03", "plantId": "PLANT-001"},
                config_path=config_path,
                client=fake_client,
            )
        finally:
            os.remove(config_path)

        self.assertEqual(result.get("skill"), "trend_forecast")
        payload = captured.get("context_payload") or {}
        self.assertEqual(payload.get("focusLens"), "cost-trend-forecast")
        self.assertIn("forecastSignals", payload)
        self.assertNotIn("costDistribution", payload)

    def test_ai_prediction_guardrail_returns_information_gap_when_context_insufficient(self) -> None:
        config_path = self._write_config()
        workspace = deepcopy(default_ai_prediction_workspace())
        target = next(item for item in workspace["agents"] if item["key"] == "carrier-performance")
        target["viewsByPlant"]["PLANT-005"]["centerPane"]["metricCards"] = []
        target["viewsByPlant"]["PLANT-005"]["centerPane"]["charts"] = []
        target["viewsByPlant"]["PLANT-005"]["centerPane"]["detailSections"] = []

        fake_client = lambda **_: {
            "summary": "承运商绩效下降很明显，问题很严重。",
            "metricComparisons": ["某承运商显著变差。"],
            "locationFindings": ["多个承运商都在下降。"],
            "trendEvidence": ["趋势明显恶化。"],
            "causeBreakdown": ["综合服务能力下降。"],
            "provider": "azure-gpt-5.4",
            "modelVersion": "gpt-5.4",
        }
        try:
            result = build_ai_prediction_answer(
                question="哪些承运商绩效下降最快？",
                agent_key="carrier-performance",
                workspace=workspace,
                selected_record_id="CAR-GZ-001",
                filters={"period": "2026-03", "plantId": "PLANT-005"},
                config_path=config_path,
                client=fake_client,
            )
        finally:
            os.remove(config_path)

        self.assertEqual(result["source"], "guardrail")
        self.assertEqual(result["guardrailStatus"], "insufficient_context")
        self.assertIn("信息不足", result["summary"])

    def test_ai_prediction_llm_model_version_uses_configured_deployment_not_model_self_report(self) -> None:
        config_path = self._write_config_with_deployment("gpt-5.4_yfi")
        fake_client = lambda **_: {
            "summary": "本月成本升高主要由异常线路和单均运费上升导致。",
            "metricComparisons": ["单均运费环比上涨 30.8%。"],
            "locationFindings": ["上海工厂与上海→上海线路贡献了主要异常。"],
            "trendEvidence": ["月度运费趋势在 06 月达到高点。"],
            "causeBreakdown": ["异常线路费用上浮。", "工厂出货波动。"],
            "provider": "azure-gpt-5.4",
            "modelVersion": "gpt-4",
        }
        try:
            result = build_ai_prediction_answer(
                question="为什么本月某工厂运输成本突然升高？",
                agent_key="insight",
                workspace=default_ai_prediction_workspace(),
                selected_record_id="REC-001",
                filters={"period": "2026-03", "plantId": "PLANT-001"},
                config_path=config_path,
                client=fake_client,
            )
        finally:
            os.remove(config_path)

        self.assertEqual(result["source"], "llm")
        self.assertEqual(result["modelVersion"], "gpt-5.4_yfi")

    def test_ai_prediction_llm_provider_uses_configured_endpoint_not_model_self_report(self) -> None:
        config_path = self._write_config_with_deployment("gpt-5.4_yfi")
        fake_client = lambda **_: {
            "summary": "本月成本升高主要由异常线路和单均运费上升导致。",
            "metricComparisons": ["单均运费环比上涨 30.8%。"],
            "locationFindings": ["上海工厂与上海→上海线路贡献了主要异常。"],
            "trendEvidence": ["月度运费趋势在 06 月达到高点。"],
            "causeBreakdown": ["异常线路费用上浮。", "工厂出货波动。"],
            "provider": "gpt-5.1",
            "modelVersion": "gpt-5.1",
        }
        try:
            result = build_ai_prediction_answer(
                question="为什么本月某工厂运输成本突然升高？",
                agent_key="insight",
                workspace=default_ai_prediction_workspace(),
                selected_record_id="REC-001",
                filters={"period": "2026-03", "plantId": "PLANT-001"},
                config_path=config_path,
                client=fake_client,
            )
        finally:
            os.remove(config_path)

        self.assertEqual(result["source"], "llm")
        self.assertEqual(result["provider"], "example.internal")


if __name__ == "__main__":
    unittest.main()
