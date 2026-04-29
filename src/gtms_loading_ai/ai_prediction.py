from __future__ import annotations

from copy import deepcopy
import json
from typing import Any, Callable
from urllib import request
from urllib.parse import urlparse

from .config import ai_service_config_exists, load_ai_service_config

LOCAL_PROVIDER = "ai-prediction-local-v1"
LOCAL_MODEL_VERSION = "ai-prediction-local-v1"
SUPPORTED_SKILLS = (
    "root_cause_analysis",
    "trend_forecast",
    "anomaly_drilldown",
    "kpi_review",
)
AGENT_SKILL_CANDIDATES = {
    "insight": ("root_cause_analysis", "trend_forecast"),
    "alert": ("anomaly_drilldown", "root_cause_analysis"),
    "carrier-performance": ("kpi_review", "root_cause_analysis"),
}
DEFAULT_SKILL_BY_AGENT = {
    "insight": "root_cause_analysis",
    "alert": "anomaly_drilldown",
    "carrier-performance": "kpi_review",
}
PROMPT_PROFILES = {
    "insight": (
        "You are 数据洞察 Agent for GTMS. Focus on cost drivers, KPI comparison, route mix changes, "
        "and trend-based business explanation. Prefer factory, route, and cost-structure analysis."
    ),
    "alert": (
        "You are 异常预警 Agent for GTMS. Focus on anomaly detection, outlier severity, exception ranking, "
        "and historical deviation signals. Prefer urgent risk localization and probable anomaly causes."
    ),
    "carrier-performance": (
        "You are 承运商绩效 Agent for GTMS. Focus on carrier ranking, KPI deterioration, service quality trends, "
        "and route-level performance drag. Prefer supplier comparison and performance root-cause analysis."
    ),
}
AGENT_FEW_SHOT_EXAMPLES = {
    "insight": [
        {
            "question": "为什么本月某工厂运输成本突然升高？",
            "answer_style": "先比较总运费、单均运费、运单量，再定位高成本工厂与线路，最后解释结构性成本原因。",
        },
        {
            "question": "哪些线路拉高了整体成本？",
            "answer_style": "优先引用成本分布和趋势图，指出 TOP 高成本线路及其相对差距。",
        },
    ],
    "alert": [
        {
            "question": "今天有哪些高风险异常运单？",
            "answer_style": "优先按超标幅度和异常金额排序，指出最需要立即排查的异常对象。",
        },
        {
            "question": "某条线路异常的主要原因是什么？",
            "answer_style": "结合历史趋势与均价偏离程度，解释为什么该异常不像正常波动。",
        },
    ],
    "carrier-performance": [
        {
            "question": "哪些承运商绩效下降最快？",
            "answer_style": "优先比较排名、异常率、对账准确率和核心线路表现，再给出下滑原因。",
        },
        {
            "question": "哪些线路拖累了承运商表现？",
            "answer_style": "说明主干线路对 KPI 的放大效应，并指出最拖累评分的路线。",
        },
    ],
}
SKILL_PROMPT_GUIDANCE = {
    "root_cause_analysis": (
        "当前任务是根因分析。请以根因分析方式回答：先做关键指标对比，再定位问题对象，随后引用趋势依据，"
        "最后拆解造成变化的关键原因。不要跳成预测。"
    ),
    "trend_forecast": (
        "当前任务是趋势预测。请以趋势预测方式回答：先说明走势判断，再给出风险区间和影响因子，"
        "优先引用连续趋势和历史变化，不要把回答写成纯复盘。"
    ),
    "anomaly_drilldown": (
        "当前任务是异常钻取。请以异常钻取方式回答：优先排序高风险对象、说明偏离程度和定位依据，"
        "最后给出最值得优先处理的异常点。"
    ),
    "kpi_review": (
        "当前任务是KPI复盘。请以KPI复盘方式回答：优先比较排名、评分、异常率、准时率等绩效指标，"
        "指出拖累项和排名变化。"
    ),
}
SKILL_FEW_SHOT_EXAMPLES = {
    "root_cause_analysis": [
        {
            "question": "为什么本月某工厂运输成本突然升高？",
            "answer_style": "根因分析应先比较指标，再定位高成本工厂/线路，最后拆解结构性原因。",
        }
    ],
    "trend_forecast": [
        {
            "question": "下个月运输成本会怎么变化？",
            "answer_style": "趋势预测应先说明走势，再给出风险区间和影响因子。",
        }
    ],
    "anomaly_drilldown": [
        {
            "question": "今天有哪些高风险异常运单？",
            "answer_style": "异常钻取应先排序异常对象，再说明偏离依据和优先级。",
        }
    ],
    "kpi_review": [
        {
            "question": "哪些承运商绩效下降最快？",
            "answer_style": "KPI复盘应比较评分、异常率、准时率和关键拖累项。",
        }
    ],
}
SKILL_KEYWORDS = {
    "root_cause_analysis": ("为什么", "原因", "造成", "导致", "根因"),
    "trend_forecast": ("趋势", "下个月", "预测", "变化", "走势", "接下来"),
    "anomaly_drilldown": ("异常", "高风险", "偏离", "超标", "告警", "风险"),
    "kpi_review": ("绩效", "kpi", "排名", "表现", "评分"),
}
COMPARE_KEYWORDS = ("对比", "相比", "和其他工厂", "与其他工厂", "其他工厂", "哪个工厂", "高于其他工厂", "低于其他工厂")


class AiPredictionClient:
    def __init__(
        self,
        *,
        endpoint: str,
        api_key: str,
        deployment: str,
        transport: Callable[..., dict[str, Any]] | None = None,
    ) -> None:
        self.endpoint = endpoint.rstrip("/")
        self.api_key = api_key
        self.deployment = deployment
        self.transport = transport

    def _responses_url(self) -> str:
        endpoint = self.endpoint.rstrip("/")
        if endpoint.endswith("/v1/responses"):
            return endpoint
        if endpoint.endswith("/v1"):
            return f"{endpoint}/responses"
        return f"{endpoint}/v1/responses"

    def _extract_text(self, raw: dict[str, Any]) -> str:
        candidates: list[str] = []
        if raw.get("output_text"):
            candidates.append(str(raw["output_text"]))
        for item in raw.get("output", []) or []:
            for content in item.get("content", []) or []:
                if isinstance(content, dict) and content.get("text"):
                    candidates.append(str(content["text"]))
        for text in reversed(candidates):
            stripped = text.strip()
            if stripped.startswith("{") and stripped.endswith("}"):
                return stripped
        return candidates[-1].strip() if candidates else ""

    def query(
        self,
        *,
        prompt_profile: str,
        skill: str,
        agent_label: str,
        system_prompt: str,
        question: str,
        context_payload: dict[str, Any],
    ) -> dict[str, Any]:
        if self.transport is not None:
            return self.transport(
                endpoint=self.endpoint,
                api_key=self.api_key,
                deployment=self.deployment,
                prompt_profile=prompt_profile,
                skill=skill,
                agent_label=agent_label,
                system_prompt=system_prompt,
                question=question,
                context_payload=context_payload,
            )

        url = self._responses_url()
        payload = {
            "model": self.deployment,
            "input": [
                {
                    "role": "system",
                    "content": [
                        {
                            "type": "input_text",
                            "text": (
                                "You are a logistics analytics agent. "
                                "Read the supplied GTMS context and answer in strict JSON. "
                                "Return keys: summary, metricComparisons, locationFindings, trendEvidence, causeBreakdown, provider, modelVersion. "
                                "summary must be a short Chinese paragraph. "
                                "All four evidence lists must be arrays of short Chinese strings with concrete data-backed reasoning. "
                                "Do not mention unsupported automation actions."
                                f" Specialized role guidance: {system_prompt}"
                            ),
                        }
                    ],
                },
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "input_text",
                            "text": json.dumps(
                                {
                                    "agent": agent_label,
                                    "skill": skill,
                                    "question": question,
                                    "context": context_payload,
                                },
                                ensure_ascii=False,
                            ),
                        }
                    ],
                },
            ],
        }
        req = request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
            },
            method="POST",
        )
        with request.urlopen(req, timeout=60) as response:
            raw = json.loads(response.read().decode("utf-8"))
        text = self._extract_text(raw)
        return json.loads(text)


def route_skill(*, agent_key: str, question: str, requested_skill: str | None = None) -> tuple[str, str]:
    if requested_skill in SUPPORTED_SKILLS:
        return str(requested_skill), "manual"
    text = str(question or "").lower()
    candidates = AGENT_SKILL_CANDIDATES.get(agent_key, SUPPORTED_SKILLS)
    scored = [
        (sum(1 for keyword in SKILL_KEYWORDS.get(skill, ()) if keyword.lower() in text), skill)
        for skill in candidates
    ]
    scored.sort(key=lambda item: (-item[0], candidates.index(item[1])))
    best_score, best_skill = scored[0]
    if best_score > 0:
        return best_skill, "auto"
    return DEFAULT_SKILL_BY_AGENT.get(agent_key, "root_cause_analysis"), "auto"


def _fallback_answer(
    *,
    agent: dict[str, Any],
    question: str,
    selected_record_id: str | None,
    skill: str,
    skill_route_mode: str,
) -> dict[str, Any]:
    template = (agent.get("answerTemplates") or {}).get("default", {})
    summary = str(template.get("summary") or f"已基于 {agent.get('label', 'Agent')} 提供问题分析：{question}")
    if selected_record_id:
        summary = f"{summary} 当前分析对象：{selected_record_id}。"
    return {
        "summary": summary,
        "metricComparisons": list(template.get("metricComparisons", [])),
        "locationFindings": list(template.get("locationFindings", [])),
        "trendEvidence": list(template.get("trendEvidence", [])),
        "causeBreakdown": list(template.get("causeBreakdown", [])),
        "provider": LOCAL_PROVIDER,
        "modelVersion": LOCAL_MODEL_VERSION,
        "source": "fallback",
        "skill": skill,
        "skillRouteMode": skill_route_mode,
        "guardrailStatus": "passed",
        "guardrailReason": None,
    }


def _build_system_prompt(agent_key: str, skill: str) -> str:
    base = PROMPT_PROFILES.get(
        agent_key,
        "You are a GTMS analytics agent. Focus on concrete data evidence, scoped findings, and business-safe recommendations.",
    )
    skill_guidance = SKILL_PROMPT_GUIDANCE.get(skill, "")
    examples = [
        *AGENT_FEW_SHOT_EXAMPLES.get(agent_key, []),
        *SKILL_FEW_SHOT_EXAMPLES.get(skill, []),
    ]
    if not examples:
        return f"{base} {skill_guidance}".strip()
    formatted = " ".join(
        f'Q: "{item["question"]}" | Expected style: {item["answer_style"]}'
        for item in examples
    )
    return f"{base} {skill_guidance} Few-shot examples: {formatted}".strip()


def _should_include_compare(question: str) -> bool:
    text = str(question or "")
    return any(keyword in text for keyword in COMPARE_KEYWORDS)


def _guardrail_answer(
    *,
    agent: dict[str, Any],
    reason: str,
    selected_record_id: str | None,
    skill: str,
    skill_route_mode: str,
) -> dict[str, Any]:
    label = str(agent.get("label") or "Agent")
    object_hint = f"当前对象：{selected_record_id}。" if selected_record_id else ""
    return {
        "summary": f"信息不足：{label} 当前缺少支撑结论所需的关键指标或历史依据，无法可靠判断。{object_hint}",
        "metricComparisons": ["缺少足够的关键指标对比数据，暂不应给出确定性判断。"],
        "locationFindings": ["缺少足够的对象级明细或定位证据，无法可靠锁定问题范围。"],
        "trendEvidence": ["缺少连续趋势或历史对比数据，无法证明当前变化是否异常。"],
        "causeBreakdown": ["建议补充更完整的明细、趋势和对象级数据后再分析。"],
        "provider": LOCAL_PROVIDER,
        "modelVersion": LOCAL_MODEL_VERSION,
        "source": "guardrail",
        "skill": skill,
        "skillRouteMode": skill_route_mode,
        "guardrailStatus": "insufficient_context",
        "guardrailReason": reason,
    }


def _build_context_payload(
    *,
    agent_key: str,
    skill: str,
    plant_benchmarks: list[dict[str, Any]],
    agent: dict[str, Any],
    question: str,
    filters: dict[str, Any] | None,
    selected_record_id: str | None,
) -> dict[str, Any]:
    selected_item = next(
        (item for item in agent.get("leftPane", {}).get("items", []) if item.get("id") == selected_record_id),
        None,
    )
    charts = agent.get("centerPane", {}).get("charts", [])
    detail_sections = agent.get("centerPane", {}).get("detailSections", [])
    metric_cards = agent.get("centerPane", {}).get("metricCards", [])
    plant_id = str((filters or {}).get("plantId") or "")
    current_plant = next((item for item in plant_benchmarks if item.get("plantId") == plant_id), plant_benchmarks[0] if plant_benchmarks else None)
    compare_enabled = _should_include_compare(question)
    compare_plants = [
        {
            "plantId": item["plantId"],
            "label": item["label"],
            "monthlyFreight": item["monthlyFreight"],
            "yoy": item["yoy"],
            "mom": item["mom"],
            "avgFreight": item["avgFreight"],
            "anomalyLevel": item["anomalyLevel"],
        }
        for item in plant_benchmarks
        if current_plant and item.get("plantId") != current_plant.get("plantId")
    ][:4]
    focus_scope = "cross-plant-compare" if compare_enabled else "current-plant-only"
    forecast_signals = {
        "monthlyFreight": current_plant.get("monthlyFreight") if current_plant else None,
        "yoy": current_plant.get("yoy") if current_plant else None,
        "mom": current_plant.get("mom") if current_plant else None,
        "orderVolume": current_plant.get("orderVolume") if current_plant else None,
        "loadRate": current_plant.get("loadRate") if current_plant else None,
        "anomalyLevel": current_plant.get("anomalyLevel") if current_plant else None,
    }
    prioritized_items = agent.get("leftPane", {}).get("items", [])[:5]
    carrier_leaderboard = agent.get("leftPane", {}).get("items", [])[:5]

    if agent_key == "insight":
        if skill == "trend_forecast":
            payload = {
                "focusLens": "cost-trend-forecast",
                "focusScope": focus_scope,
                "filters": filters or {},
                "selectedRecordId": selected_record_id,
                "currentPlantSummary": current_plant,
                "selectedInsight": selected_item,
                "coreMetrics": metric_cards,
                "trendCharts": charts[:1],
                "forecastSignals": forecast_signals,
                "quickPrompts": agent.get("quickPrompts", []),
            }
            if compare_enabled:
                payload["comparePlants"] = compare_plants
            return payload
        if skill == "anomaly_drilldown":
            payload = {
                "focusLens": "cost-anomaly-drilldown",
                "focusScope": focus_scope,
                "filters": filters or {},
                "selectedRecordId": selected_record_id,
                "currentPlantSummary": current_plant,
                "selectedInsight": selected_item,
                "coreMetrics": metric_cards,
                "trendCharts": charts[:1],
                "prioritizedInsights": prioritized_items,
                "detailSections": detail_sections,
                "quickPrompts": agent.get("quickPrompts", []),
            }
            if compare_enabled:
                payload["comparePlants"] = compare_plants
            return payload
        if skill == "kpi_review":
            payload = {
                "focusLens": "cost-kpi-review",
                "focusScope": focus_scope,
                "filters": filters or {},
                "selectedRecordId": selected_record_id,
                "currentPlantSummary": current_plant,
                "selectedInsight": selected_item,
                "coreMetrics": metric_cards,
                "kpiReviewMetrics": metric_cards[:3],
                "trendCharts": charts[:1],
                "detailSections": detail_sections,
                "quickPrompts": agent.get("quickPrompts", []),
            }
            if compare_enabled:
                payload["comparePlants"] = compare_plants
            return payload
        payload = {
            "focusLens": "cost-trend-diagnosis",
            "focusScope": focus_scope,
            "filters": filters or {},
            "selectedRecordId": selected_record_id,
            "currentPlantSummary": current_plant,
            "selectedInsight": selected_item,
            "coreMetrics": metric_cards,
            "trendCharts": charts[:1],
            "costDistribution": charts[1:2],
            "insightSections": detail_sections,
            "quickPrompts": agent.get("quickPrompts", []),
        }
        if compare_enabled:
            payload["comparePlants"] = compare_plants
        return payload
    if agent_key == "alert":
        if skill == "root_cause_analysis":
            payload = {
                "focusLens": "anomaly-root-cause-analysis",
                "focusScope": focus_scope,
                "filters": filters or {},
                "selectedRecordId": selected_record_id,
                "currentPlantSummary": current_plant,
                "selectedAnomaly": selected_item,
                "riskMetrics": metric_cards,
                "historyTrend": charts[:1],
                "causeSignals": detail_sections,
                "quickPrompts": agent.get("quickPrompts", []),
            }
            if compare_enabled:
                payload["comparePlants"] = compare_plants
            return payload
        if skill == "trend_forecast":
            payload = {
                "focusLens": "anomaly-trend-forecast",
                "focusScope": focus_scope,
                "filters": filters or {},
                "selectedRecordId": selected_record_id,
                "currentPlantSummary": current_plant,
                "selectedAnomaly": selected_item,
                "riskMetrics": metric_cards,
                "historyTrend": charts[:1],
                "forecastSignals": forecast_signals,
                "quickPrompts": agent.get("quickPrompts", []),
            }
            if compare_enabled:
                payload["comparePlants"] = compare_plants
            return payload
        if skill == "kpi_review":
            payload = {
                "focusLens": "anomaly-kpi-review",
                "focusScope": focus_scope,
                "filters": filters or {},
                "selectedRecordId": selected_record_id,
                "currentPlantSummary": current_plant,
                "selectedAnomaly": selected_item,
                "riskMetrics": metric_cards,
                "prioritizedAlerts": prioritized_items,
                "historyTrend": charts[:1],
                "quickPrompts": agent.get("quickPrompts", []),
            }
            if compare_enabled:
                payload["comparePlants"] = compare_plants
            return payload
        payload = {
            "focusLens": "anomaly-risk-localization",
            "focusScope": focus_scope,
            "filters": filters or {},
            "selectedRecordId": selected_record_id,
            "currentPlantSummary": current_plant,
            "selectedAnomaly": selected_item,
            "riskMetrics": metric_cards,
            "historyTrend": charts[:1],
            "detailSections": detail_sections,
            "prioritizedAlerts": prioritized_items,
            "quickPrompts": agent.get("quickPrompts", []),
        }
        if compare_enabled:
            payload["comparePlants"] = compare_plants
        return payload
    if agent_key == "carrier-performance":
        if skill == "root_cause_analysis":
            payload = {
                "focusLens": "carrier-root-cause-analysis",
                "focusScope": focus_scope,
                "filters": filters or {},
                "selectedRecordId": selected_record_id,
                "currentPlantSummary": current_plant,
                "selectedCarrier": selected_item,
                "kpiMetrics": metric_cards,
                "carrierTrend": charts[:1],
                "carrierLeaderboard": carrier_leaderboard,
                "causeSignals": detail_sections,
                "quickPrompts": agent.get("quickPrompts", []),
            }
            if compare_enabled:
                payload["comparePlants"] = compare_plants
            return payload
        if skill == "trend_forecast":
            payload = {
                "focusLens": "carrier-kpi-forecast",
                "focusScope": focus_scope,
                "filters": filters or {},
                "selectedRecordId": selected_record_id,
                "currentPlantSummary": current_plant,
                "selectedCarrier": selected_item,
                "kpiMetrics": metric_cards,
                "carrierTrend": charts[:1],
                "forecastSignals": forecast_signals,
                "quickPrompts": agent.get("quickPrompts", []),
            }
            if compare_enabled:
                payload["comparePlants"] = compare_plants
            return payload
        if skill == "anomaly_drilldown":
            payload = {
                "focusLens": "carrier-anomaly-drilldown",
                "focusScope": focus_scope,
                "filters": filters or {},
                "selectedRecordId": selected_record_id,
                "currentPlantSummary": current_plant,
                "selectedCarrier": selected_item,
                "kpiMetrics": metric_cards,
                "carrierTrend": charts[:1],
                "carrierLeaderboard": carrier_leaderboard,
                "detailSections": detail_sections,
                "quickPrompts": agent.get("quickPrompts", []),
            }
            if compare_enabled:
                payload["comparePlants"] = compare_plants
            return payload
        payload = {
            "focusLens": "carrier-kpi-review",
            "focusScope": focus_scope,
            "filters": filters or {},
            "selectedRecordId": selected_record_id,
            "currentPlantSummary": current_plant,
            "selectedCarrier": selected_item,
            "kpiMetrics": metric_cards,
            "carrierTrend": charts[:1],
            "carrierLeaderboard": carrier_leaderboard,
            "kpiBreakdown": detail_sections,
            "quickPrompts": agent.get("quickPrompts", []),
        }
        if compare_enabled:
            payload["comparePlants"] = compare_plants
        return payload
    payload = {
        "focusLens": "general-logistics-analysis",
        "focusScope": focus_scope,
        "filters": filters or {},
        "selectedRecordId": selected_record_id,
        "currentPlantSummary": current_plant,
        "selectedItem": selected_item,
        "metricCards": metric_cards,
        "charts": charts,
        "detailSections": detail_sections,
        "quickPrompts": agent.get("quickPrompts", []),
    }
    if compare_enabled:
        payload["comparePlants"] = compare_plants
    return payload


def _context_guardrail_status(agent_key: str, skill: str, payload: dict[str, Any]) -> tuple[bool, str | None]:
    if skill == "trend_forecast":
        if not payload.get("forecastSignals") or not (payload.get("trendCharts") or payload.get("carrierTrend") or payload.get("historyTrend")):
            return False, "missing_forecast_evidence"
        return True, None
    if skill == "anomaly_drilldown":
        if not (payload.get("selectedAnomaly") or payload.get("prioritizedAlerts") or payload.get("prioritizedInsights")):
            return False, "missing_anomaly_evidence"
        return True, None
    if skill == "kpi_review":
        if not (payload.get("kpiMetrics") or payload.get("kpiReviewMetrics")):
            return False, "missing_kpi_evidence"
        return True, None
    if agent_key == "insight":
        if not payload.get("coreMetrics") or not payload.get("trendCharts") or not payload.get("costDistribution"):
            return False, "missing_cost_or_trend_evidence"
        return True, None
    if agent_key == "alert":
        if not payload.get("selectedAnomaly") or not payload.get("riskMetrics") or not payload.get("historyTrend"):
            return False, "missing_anomaly_evidence"
        return True, None
    if agent_key == "carrier-performance":
        if not payload.get("selectedCarrier") or not payload.get("kpiMetrics") or not payload.get("carrierTrend") or not payload.get("kpiBreakdown"):
            return False, "missing_carrier_kpi_history"
        return True, None
    return True, None


def _trusted_provider_label(endpoint: str | None) -> str | None:
    if not endpoint:
        return None
    parsed = urlparse(str(endpoint))
    return parsed.netloc or parsed.path or None


def _normalize_answer(
    raw: dict[str, Any],
    fallback: dict[str, Any],
    *,
    deployment: str | None = None,
    endpoint: str | None = None,
) -> dict[str, Any]:
    def _string_list(value: Any, key: str) -> list[str]:
        if isinstance(value, list):
            cleaned = [str(item).strip() for item in value if str(item).strip()]
            if cleaned:
                return cleaned
        return list(fallback[key])

    summary = str(raw.get("summary") or fallback["summary"]).strip()
    return {
        "summary": summary or fallback["summary"],
        "metricComparisons": _string_list(raw.get("metricComparisons"), "metricComparisons"),
        "locationFindings": _string_list(raw.get("locationFindings"), "locationFindings"),
        "trendEvidence": _string_list(raw.get("trendEvidence"), "trendEvidence"),
        "causeBreakdown": _string_list(raw.get("causeBreakdown"), "causeBreakdown"),
        "provider": str(_trusted_provider_label(endpoint) or raw.get("provider") or "azure-gpt-5.4"),
        "modelVersion": str(deployment or raw.get("modelVersion") or "azure-gpt-5.4"),
        "source": "llm",
        "skill": fallback["skill"],
        "skillRouteMode": fallback["skillRouteMode"],
        "guardrailStatus": "passed",
        "guardrailReason": None,
    }


def build_ai_prediction_answer(
    *,
    question: str,
    agent_key: str,
    workspace: dict[str, Any],
    skill: str | None = None,
    selected_record_id: str | None = None,
    filters: dict[str, Any] | None = None,
    config_path: str | None = None,
    client: Callable[..., dict[str, Any]] | None = None,
) -> dict[str, Any]:
    agents = workspace.get("agents", [])
    agent_definition = next((item for item in agents if item["key"] == agent_key), None)
    if agent_definition is None:
        raise ValueError(f"unknown AI prediction agent: {agent_key}")
    plant_id = str((filters or {}).get("plantId") or workspace.get("defaultPlantByAgent", {}).get(agent_key) or "")
    selected_period = str((filters or {}).get("period") or workspace.get("defaultPeriod") or "")
    period_bundle = (workspace.get("periodData") or {}).get(selected_period) or {}
    period_benchmarks = list(period_bundle.get("plantBenchmarks") or workspace.get("plantBenchmarks", []))
    views_by_plant = (period_bundle.get("viewsByAgent", {}) or {}).get(agent_key) or agent_definition.get("viewsByPlant", {})
    agent_view = deepcopy(views_by_plant.get(plant_id) or next(iter(views_by_plant.values()), {}))
    agent = {**agent_definition, **agent_view}
    selected_record_id = selected_record_id or agent.get("leftPane", {}).get("selectedId")
    skill_key, skill_route_mode = route_skill(agent_key=agent_key, question=question, requested_skill=skill)

    fallback = _fallback_answer(
        agent=agent,
        question=question,
        selected_record_id=selected_record_id,
        skill=skill_key,
        skill_route_mode=skill_route_mode,
    )
    if client is None and not ai_service_config_exists(config_path):
        return fallback

    prompt_profile = str(agent_key)
    system_prompt = _build_system_prompt(agent_key, skill_key)
    context_payload = _build_context_payload(
        agent_key=agent_key,
        skill=skill_key,
        plant_benchmarks=period_benchmarks,
        agent=agent,
        question=question,
        filters=filters,
        selected_record_id=selected_record_id,
    )
    context_ok, guardrail_reason = _context_guardrail_status(agent_key, skill_key, context_payload)
    if not context_ok:
        return _guardrail_answer(
            agent=agent,
            reason=str(guardrail_reason or "insufficient_context"),
            selected_record_id=selected_record_id,
            skill=skill_key,
            skill_route_mode=skill_route_mode,
        )
    try:
        config = load_ai_service_config(config_path)
        ai_client = AiPredictionClient(
            endpoint=config["endpoint"],
            api_key=config["api_key"],
            deployment=config["deployment"],
            transport=client,
        )
        raw = ai_client.query(
            prompt_profile=prompt_profile,
            skill=skill_key,
            agent_label=str(agent.get("label") or agent_key),
            system_prompt=system_prompt,
            question=question,
            context_payload=context_payload,
        )
        return _normalize_answer(
            raw,
            fallback,
            deployment=config["deployment"],
            endpoint=config["endpoint"],
        )
    except Exception:
        return fallback
